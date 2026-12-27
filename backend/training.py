"""Local dataset checks and controlled listening comparisons."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Protocol

import numpy as np
import soundfile as sf

from . import audio
from .domain import Comparison, Dataset, Engine, Training, uid
from .speech import normalize


class Library(Protocol):
    def get(self, kind, key) -> dict: ...
    def put(self, kind, key, body, revision=None) -> int: ...


def inspect_clip(path: Path):
    samples, rate = sf.read(path, dtype="float32")
    if rate != audio.RATE or samples.ndim != 1 or not len(samples) or not np.isfinite(samples).all():
        raise ValueError("Audio tidak valid / Invalid audio")
    peak = float(np.max(np.abs(samples)))
    rms = float(np.std(samples))
    if rms < 1e-5:
        raise ValueError("Rekaman hening / Silent recording")
    duration = len(samples)/rate
    warnings = []
    if not 3 <= duration <= 10:
        warnings.append("length")
    if rms < .01:
        warnings.append("quiet")
    if peak >= .999:
        warnings.append("peak")
    return sha256(samples.tobytes()).digest(), dict(seconds=round(duration,3),
        peak=round(peak,4), db=round(20*np.log10(rms),1), warnings=warnings)


class TrainingStudio:
    def __init__(self, files: Path, repo: Library, engine: Engine, version: str):
        self.files, self.repo, self.engine, self.version = files, repo, engine, version

    def inspect(self, spec: Dataset):
        rows = []
        seen = set()
        for i, key in enumerate(spec.samples, 1):
            try:
                voice = self.repo.get("voice",key)
            except KeyError:
                voice = self.repo.get("sample",key)
            if not spec.transcripts.get(key, voice["transcript"]).strip():
                raise ValueError(f"Transkrip kosong / Missing transcript ({i})")
            if not (self.files/f"{key}.pt").is_file():
                raise ValueError(f"Prompt hilang / Missing prompt ({i})")
            try:
                digest, info = inspect_clip(self.files/f"{key}.wav")
            except (OSError, sf.LibsndfileError) as exc:
                raise ValueError(f"Periksa rekaman / Check recording ({i})") from exc
            if digest in seen:
                raise ValueError(f"Rekaman duplikat / Duplicate recording ({i})")
            seen.add(digest)
            rows.append(dict(id=key, **info))
        return dict(samples=rows, seconds=round(sum(x["seconds"] for x in rows),3))

    def train(self, key, spec: Training, tick):
        tick(0,spec.steps)
        report = self.inspect(spec)
        paths = [self.files/f"{sample}.pt" for sample in spec.samples]
        with TemporaryDirectory(dir=self.files) as tmp:
            staged = Path(tmp)/"adapter"
            loss = self.engine.train(spec, paths, staged, tick)
            tick(spec.steps,spec.steps)
            staged.rename(self.files/key)
        self.repo.put("adapter", key, dict(**spec.model_dump(), loss=loss,
                                          base=self.version, seconds=report["seconds"]))
        return {"loss":loss}

    def adapter(self, key):
        item = self.repo.get("adapter",key)
        if item["base"] != self.version or not (self.files/key).is_dir():
            raise ValueError("Periksa model dasar dan adapter / Check base model and adapter")
        return item

    def transcript(self, adapter, reference):
        voice = self.repo.get("voice",reference)
        return adapter.get("transcripts",{}).get(reference,voice["transcript"])

    def compare(self, spec: Comparison, tick):
        adapter = self.adapter(spec.adapter)
        prompt = self.files/f"{spec.reference}.pt"
        request = dict(text=normalize(spec.text,{},spec.language),language=spec.language,
                       num_step=spec.steps,seed=spec.seed,
                       prompt_text=self.transcript(adapter,spec.reference))
        outputs = {}
        fingerprints = set()
        with TemporaryDirectory(dir=self.files) as tmp:
            for i, label in enumerate(("base","tuned")):
                tick(i,2)
                path = Path(tmp)/f"{uid()}.wav"
                weights = self.files/spec.adapter if i else None
                audio.save(path,*self.engine.synthesize(request.copy(),prompt,weights))
                digest, info = inspect_clip(path)
                fingerprints.add(digest)
                outputs[label] = dict(file=path.stem,seconds=info["seconds"],peak=info["peak"])
            tick(2,2)
            for path in Path(tmp).glob("*.wav"):
                path.rename(self.files/path.name)
        return dict(**outputs, identical=len(fingerprints)==1)
