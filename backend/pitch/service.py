"""Queued analysis and non-destructive edits of a solo vocal."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Protocol

import numpy as np
import soundfile as sf
from pydantic import Field, model_validator

from ..domain import Key, Record


class Shift(Record):
    i: int = Field(ge=0, le=4095, strict=True)
    shift: int = Field(ge=-200, le=200, strict=True)
    drift: float = Field(default=0, ge=0, le=1, strict=True, allow_inf_nan=False)
    formant: int = Field(default=0, ge=-200, le=200, strict=True)


class PitchRequest(Record):
    asset: Key
    reference: Key | None = None
    base: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    edits: list[Shift] = Field(default_factory=list, max_length=512)

    @model_validator(mode="after")
    def check(self):
        if self.reference and (self.asset == self.reference or self.edits):
            raise ValueError("Select a different reference and compare before editing")
        if bool(self.base) != bool(self.edits or self.reference) or len({e.i for e in self.edits}) != len(self.edits):
            raise ValueError("Invalid pitch edits")
        return self


class Engine(Protocol):
    def available(self) -> bool: ...
    def analyze(self, folder: Path, tick) -> dict: ...
    def compare(self, folder: Path, analysis: dict, tick) -> dict: ...
    def render(self, folder: Path, analysis: dict, edits: list[dict], tick) -> Path: ...


def read_track(source):
    meta = sf.info(source)
    if not .5 <= meta.duration <= 60 or meta.channels > 2 or meta.samplerate != 48000:
        raise ValueError("Impor vokal solo 0,5–60 dtk / Import a 0.5–60 s solo vocal")
    samples, rate = sf.read(source, dtype="float32", always_2d=True)
    if not np.isfinite(samples).all():
        raise ValueError("Audio tidak valid / Invalid audio")
    return samples, rate


def read_vocal(source):
    samples, rate = read_track(source)
    mono = samples.mean(axis=1)
    if np.max(np.abs(mono)) < .0001:
        raise ValueError("Vokal hening / Silent vocal")
    return mono, rate


def process(studio, engine: Engine, payload, tick):
    spec = PitchRequest(**payload)
    mono, rate = read_vocal(studio.source(spec.asset))
    with TemporaryDirectory(dir=studio.root) as tmp:
        folder = Path(tmp)
        sf.write(folder/"solo.wav", mono, rate, subtype="FLOAT")
        total = 5 if spec.base else 3
        report = engine.analyze(folder, lambda n: tick(n, total))
        fingerprint = sha256(mono.tobytes() + report["base"].encode()).hexdigest()
        notes = report["notes"]
        if not notes:
            raise ValueError("Nada tidak terdeteksi / Try a clearer solo vocal")
        if spec.base and spec.base != fingerprint:
            raise ValueError("Analisis ulang vokal / Analyze the vocal again")
        if spec.reference:
            reference, sr = read_vocal(studio.source(spec.reference))
            sf.write(folder/"reference.wav", reference, sr, subtype="FLOAT")
            match = engine.compare(folder, report, lambda n: tick(n, total))
            if match["base"] != report["base"]:
                raise ValueError("Segmentasi berubah / Analyze the vocal again")
            trusted = match["related"] and match["aligned"] and not match["ambiguousInterval"]
            pairs = [dict(i=n["i"], difference=n["diffCents"], confidence=n["confidence"])
                     for n in match["notes"] if n["relation"] == "match"
                     and n.get("diffCents") is not None and n.get("confidence", 0) >= .7] if trusted else []
            return dict(reference=spec.reference, base=fingerprint, trusted=trusted,
                        ambiguous=match["ambiguousInterval"], pairs=pairs)
        if not spec.edits:
            fields = ("i", "start", "end", "sung", "cents", "nearest", "confidence", "kind")
            return dict(asset=spec.asset, base=fingerprint, seconds=len(mono)/rate,
                        detector=report["backend"], rate=report["frames"]["rate"],
                        curve=report["frames"]["f0"],
                        notes=[dict(stepCents=note.get("stepCents"), **{k: note[k] for k in fields}) for note in notes])
        valid = {note["i"] for note in notes}
        if any(e.i not in valid for e in spec.edits):
            raise ValueError("Analisis ulang vokal / Analyze the vocal again")
        out = engine.render(folder, report, [e.model_dump(exclude_defaults=True) for e in spec.edits],
                            lambda n: tick(n, total))
        data, sr = sf.read(out, dtype="float32", always_2d=True)
        if (sr != rate or len(data) != len(mono) or not np.isfinite(data).all()
                or not .0001 < np.max(np.abs(data)) < 1):
            raise ValueError("Periksa level dan durasi / Check vocal level and length")
        return studio.save(out, "Pitch · "+spec.asset[:8], None, backing=studio.backing(spec.asset))
