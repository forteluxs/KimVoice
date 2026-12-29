"""Queued song takes and singing conversion, separate from arrangement edits."""
import logging
from time import monotonic
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Protocol

from . import audio
from .plan import Music, SingingSwap, signature, lighter, estimate
from .failures import EngineFailure


class Generator(Protocol):
    def available(self) -> bool: ...
    def identity(self): ...
    def render(self, request, folder, cores, progress) -> Path: ...


def estimate_request(request, cores):
    options = request["options"]
    return estimate(options["duration_sec"], cores, options["num_inference_steps"], options["loop_depth"])


def reporter(tick, observe, spec, index, request, attempt, previous, later):
    started = monotonic()
    budget = estimate_request(request, spec.cores)
    steps = request["options"]["num_inference_steps"]

    def progress(pct, stage="startup", **metrics):
        tick(index * 100 + pct, spec.takes * 100)
        remaining = budget - int(monotonic() - started)
        observe(dict(stage=stage, take=index+1, attempt=attempt, cores=spec.cores, steps=steps,
                     previous_error=previous, eta=remaining+later if remaining>0 else None, **metrics))

    return progress


class MusicStudio:
    def __init__(self, studio, generator: Generator, swap, release):
        self.studio = studio
        self.generator = generator
        self.swap = swap
        self.release = release

    def generate(self, payload, tick, observe=lambda data: None):
        spec = Music(**payload)
        released = False

        def release_once():
            nonlocal released
            if not released:
                self.release()
                released = True

        try:
            results = []
            for index in range(spec.takes):
                results.append(self._take(spec, index, tick, observe, release_once))
                tick((index + 1) * 100, spec.takes * 100)
            best = max(results, key=lambda take: take["quality"]["score"])
            return dict(best=best["id"], takes=results, reading=spec.reading())
        finally:
            observe(None)

    def _take(self, spec, index, tick, observe, release_once):
        request = spec.request(index)
        previous = None
        later = estimate_request(request, spec.cores) * (spec.takes - index - 1)
        for attempt in (1, 2):
            progress = reporter(tick, observe, spec, index, request, attempt, previous, later)
            progress(0, "checking")
            identity = signature(self.generator.identity(), request, spec.cores)
            options = request["options"]
            asset = self._cached(identity, options["duration_sec"])
            cached = asset is not None
            if not cached:
                release_once()
                try:
                    asset = self._render(spec, request, progress)
                except EngineFailure as exc:
                    # Honor a pending stop before scheduling another native process.
                    progress(0, "checking")
                    logging.warning("ACE take=%d attempt=%d stage=%s code=%s exit=%d",
                                    index+1, attempt, exc.stage, exc.code, exc.exit_code)
                    if attempt == 2 or not exc.transient:
                        raise ValueError(f"{exc.message()} · {attempt}/2") from None
                    previous = exc.code
                    request = lighter(request)
                    continue
                self.studio.db.cache(identity, asset["id"])
            return dict(id=asset["id"], seed=options["seed"], cached=cached,
                        quality=asset["quality"], attempt=attempt, steps=options["num_inference_steps"],
                        previous_error=previous)

    def _cached(self, identity, seconds):
        key = self.studio.db.cached(identity)
        if key:
            try:
                asset = self.studio.db.get("post_asset", key)
            except KeyError:
                return None
            if "quality" in asset and audio.usable_cache(self.studio.root/f"{key}.wav", seconds):
                return asset
        return None

    def _render(self, spec, request, progress):
        options = request["options"]
        seconds = options["duration_sec"]
        with TemporaryDirectory(dir=self.studio.root) as tmp:
            path = self.generator.render(request, Path(tmp), spec.cores, progress)
            progress(99, "finishing")
            report = audio.prepare(path, seconds)
            progress(99, "finishing")
            name = f"Flash · {spec.brand or spec.style[:45]} · {seconds}s · {options['seed']}"
            # Each completed ACE take is reusable while later takes remain cancellable.
            return self.studio.save(path, name, None, quality=report, intermediate=True)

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
            asset = self.studio.save(path,"Singing VoiceSwap · "+spec.asset[:8],None,
                                     backing=None if spec.isolate else self.studio.backing(spec.asset))
            return dict(best=asset["id"],metrics=metrics)
