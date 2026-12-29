"""Coordinate vocal takes, independent backing files and optional ASR observations."""

import re
from pathlib import Path
from tempfile import TemporaryDirectory
import numpy as np
import soundfile as sf

from ..publication import begin_publication
from ..audio import ffmpeg
from ..domain import Project, Scene, uid
from ..evaluation.alignment import align
from ..post.score import RATE, Song
from .plan import Request, pronunciation


def load(path, cleanup):
    if sf.info(path).duration > 60:
        raise ValueError("Potong audio hingga 60 dtk / Trim audio to 60 s")
    with TemporaryDirectory() as folder:
        if cleanup:
            out = Path(folder) / "clean.wav"
            ffmpeg("-i", path, "-af", "afftdn=nf=-38,deesser=i=0.35:m=0.45", "-c:a", "pcm_f32le", out)
            path = out
        x, rate = sf.read(path, always_2d=True)
        return x.mean(axis=1), rate


class VocalStudio:
    def __init__(self, studio, synth, recognize):
        self.studio, self.synth, self.recognize = studio, synth, recognize

    def take(self, key):
        item = self.studio.db.get("post_asset", key)
        if not item.get("vocal"):
            raise ValueError("Pilih vokal WORLD / Choose a WORLD lead")
        return item

    def render(self, payload, tick):
        req = Request(**payload)
        score, settings = req.score, req.settings
        frames = list(score.frames())
        total = len(frames) + 2
        tick(0, total)
        parent = self.take(req.parent) if req.parent else None
        if parent:
            req.validate_edit(parent)
        text = " ".join(score.words)
        spoken = [pronunciation(n, score.language) for n in score.notes if n.lyric != "-"]
        if settings.source:
            path = self.studio.source(settings.source)
        else:
            scene = Scene(
                text=text,
                reading=" ".join(spoken),
                voice=score.voice,
                take=uid() if req.fresh else None,
            )
            project = Project(title="Jingle", language=score.language, scenes=[scene], enhance=False)
            path = self.studio.speech(project, scene, check=lambda: tick(0, total))
        tick(1, total)
        parts = iter(self.synth.analyze(*load(path, settings.cleanup), len(spoken)))
        size = sum(n for _, n in frames)

        def stem(key):
            return sf.read(self.studio.source(key))[0] if key else np.zeros((size, 2))

        lead = stem(req.parent)
        backing = stem(parent["vocal"]["backing"] if parent else None) if settings.harmony else None
        rows, start = [], 0
        for i, (note, length) in enumerate(frames):
            tick(i + 2, total)
            end = start + length
            unit = next(parts) if note.lyric != "-" else None
            row = dict(start=start, end=end)
            if parent and i != req.index:
                row = parent["vocal"]["rows"][i]
            elif unit is not None:
                y = self.synth.render(unit, length, note.midi, score.vibrato, settings)
                lead[start:end] = y[:, None]
                row.update(source_ms=unit[-2:], **self.synth.measure(y, note.midi))
                if backing is not None:
                    harmony = self.synth.render(
                        unit, length, note.midi + settings.harmony, score.vibrato, settings
                    )
                    backing[start:end] = 0.45 * harmony[:, None]
            rows.append(row)
            start = end
        tick(total, total)
        errors = [abs(r["cents"]) for r in rows if r.get("cents") is not None]
        report = dict(
            settings=settings.model_dump(),
            parent=req.parent,
            index=req.index,
            rows=rows,
            rate=RATE,
            spoken=spoken,
            backing=uid() if backing is not None else None,
            mae=round(sum(errors) / len(errors), 1) if errors else None,
            detected=len(errors),
        )
        begin_publication()
        return self.publish(text, score, report, lead, backing)

    def publish(self, text, score, report, lead, backing):
        duration = round(len(lead) * 1000 / RATE)
        key = uid()
        info = dict(name=text, duration=duration, bpm=score.bpm, score=score.model_dump(), vocal=report)
        records = [("post_asset", key, info)]
        if backing is not None:
            records.insert(
                0,
                (
                    "post_asset",
                    report["backing"],
                    dict(name="Harmony · " + text, bpm=score.bpm, duration=duration),
                ),
            )
        paths = []
        try:
            for _, asset, _ in records:
                path = self.studio.root / f"{asset}.wav"
                with path.open("xb") as stream:
                    paths.append(path)
                    sf.write(
                        stream, lead if asset == key else backing, RATE, format="WAV", subtype="FLOAT"
                    )
            self.studio.db.insert_group(records)
        except Exception:
            for path in paths:
                path.unlink(missing_ok=True)
            raise
        return dict(id=key, **info)

    def review(self, key, tick, text=None):
        score = Song(**self.take(key)["score"])
        tick(0, 2)
        samples, rate = load(self.studio.source(key), False)
        chunks = self.recognize(samples.astype("float32"), rate, score.language)
        tick(1, 2)

        def ms(value):
            return None if value is None else round(value * 1000)

        observed = [
            dict(text=c["text"], start=ms(c["timestamp"][0]), end=ms(c["timestamp"][1])) for c in chunks
        ]
        if any(re.search(r"(.)\1{10}", c["text"]) for c in observed):
            raise ValueError("ASR berulang. Coba take lain / Repetitive ASR. Try another take")
        expected = text or " ".join(score.words)
        return dict(asset=key, expected=expected, **align(expected, observed, score.language))
