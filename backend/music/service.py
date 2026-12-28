"""Queued song takes and singing conversion, separate from arrangement edits."""
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Protocol

from . import audio
from .plan import Music, SingingSwap, signature


class Generator(Protocol):
    def available(self) -> bool: ...
    def identity(self): ...
    def render(self, request, folder, cores, progress) -> Path: ...


class MusicStudio:
    def __init__(self, studio, generator: Generator, swap, release):
        self.studio = studio
        self.generator = generator
        self.swap = swap
        self.release = release

    def generate(self, payload, tick):
        spec = Music(**payload)
        db = self.studio.db
        cores = spec.cores
        total = spec.takes*100
        results = []
        released = False
        for i in range(spec.takes):
            request = spec.request(i)
            options = request["options"]
            seconds = options["duration_sec"]
            identity = signature(self.generator.identity(),request,cores)
            key = db.cached(identity)
            tick(i*100,total)
            cached = False
            if key:
                try:
                    asset = db.get("post_asset",key)
                    cached = "quality" in asset and audio.usable_cache(
                        self.studio.root/f"{key}.wav", seconds)
                except KeyError:
                    pass
            if not cached:
                if not released:
                    self.release()
                    released = True
                with TemporaryDirectory(dir=self.studio.root) as tmp:
                    path = self.generator.render(request,Path(tmp),cores,
                                                 lambda pct:tick(i*100+pct,total))
                    report = audio.prepare(path,seconds)
                    tick(i*100+99,total)
                    name = f"Flash · {spec.brand or spec.style[:45]} · {seconds}s · {options['seed']}"
                    asset = self.studio.save(path,name,None,quality=report)
                    db.cache(identity,asset["id"])
            results.append(dict(id=asset["id"],seed=options["seed"],cached=cached,
                                quality=asset["quality"]))
            tick((i+1)*100,total)
        best = max(results,key=lambda take:take["quality"]["score"])
        return dict(best=best["id"],takes=results,reading=spec.reading())

    def convert(self,payload,tick):
        spec = SingingSwap(**payload)
        source = self.studio.source(spec.asset)
        reference = self.studio.root/f"{spec.voice}.wav"
        if not reference.is_file():
            raise ValueError("Profil tanpa audio / Choose a profile with audio")
        self.release()
        with TemporaryDirectory(dir=self.studio.root) as tmp:
            path,metrics = audio.convert(self.swap,source,reference,Path(tmp),spec,tick)
            tick(99,100)
            asset = self.studio.save(path,"Singing VoiceSwap · "+spec.asset[:8],None)
            return dict(best=asset["id"],metrics=metrics)
