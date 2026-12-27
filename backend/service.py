"""Application use cases. Inputs are immutable snapshots, audio is versioned separately."""
import json
import shutil
from pathlib import Path
from typing import Protocol

from . import audio, mastering
from .analysis_audio import measure
from .reviewer import Reviewer
from .cloning.policy import select_reference
from .intelligence import intent
from .expression import resolve
from .domain import Comparison, Engine, Render, Training, Voice
from .domain import Alternatives, uid
from .training import TrainingStudio, Library


class Repository(Library, Protocol):
    def items(self, kind) -> list[dict]: ...
    def variants(self, prefix: str) -> list[tuple[str,str]]: ...
    def cached(self, signature) -> str | None: ...
    def cache(self, signature, key) -> None: ...


CACHE_VERSION = 1


class Production:
    def __init__(self, files: Path, repo: Repository, engine: Engine, version: str, providers=None):
        self.files, self.repo, self.engine, self.version = files, repo, engine, version

        self.providers = providers or {}
        self.training = TrainingStudio(files, repo, engine, version)

    def execute(self, kind, key, payload, tick):
        match kind:
            case "voice":
                return self.profile(key, Voice.model_validate(payload), tick)
            case "training":
                return self.training.train(key, Training.model_validate(payload), tick)
            case "comparison":
                return self.training.compare(Comparison.model_validate(payload),tick)
            case "render":
                if "master_source" in payload:
                    base = payload["master_source"]
                    original = self.repo.get("job",base)["result"]
                    settings = mastering.Master.model_validate(payload["master"])
                    scale = mastering.master(self.files/base,self.files/key,settings,tick)
                    return dict(**original,master_scale=scale)
                spec = dict(payload)
                source = spec.pop("mix_source", None)
                spec.pop("output", None)
                return self.render(key, Render.model_validate(spec), tick, source)
            case "takes":
                spec = Alternatives.model_validate(payload)
                scene = spec.project.scenes[spec.only]
                clips = []
                for n in range(spec.count):
                    tick(n, spec.count)
                    take = uid()
                    clip = self.clip(spec.project, scene.model_copy(update={"take":take}),check=lambda:tick(n,spec.count))
                    clips.append(dict(take=take, file=clip.stem))
                tick(spec.count, spec.count)
                return {"takes":clips}
            case "load":
                self.engine.load()
                return {}
            case "release":
                self.engine.release()
                return {}
            case _:
                raise ValueError("Unknown job")

    def profile(self, key, voice, tick):
        tick(0,1)
        path = self.files/key
        item = self.training.adapter(voice.adapter) if voice.adapter else None
        if voice.reference and item:
            voice.transcript = self.training.transcript(item,voice.reference)
            for suffix in (".wav",".pt"):
                shutil.copyfile(self.files/(voice.reference+suffix), path.with_suffix(suffix))
        elif voice.design or voice.adapter:
            request = dict(text="Selamat datang di studio suara.",language="id",num_step=12)
            if voice.design:
                request["instruct"] = voice.design
            adapter = self.files/voice.adapter if voice.adapter else None
            audio.save(path.with_suffix(".wav"),*self.engine.synthesize(request,None,adapter))
            voice.transcript = request["text"]
        # Freeze a generated design as a prompt so its identity survives a restart.
        if not voice.reference:
            voice.transcript = self.engine.encode(path.with_suffix(".wav"),voice.transcript,
                                                  path.with_suffix(".pt"))
        tick(1,1)
        self.repo.put("voice",key,voice.model_dump())
        return {"voice":key}

    def provider(self, project):
        if project.provider=="omnivoice":
            return self.engine, self.version
        provider = self.providers.get(project.provider)
        if provider is None:
            raise ValueError("Provider disabled")
        return provider, [project.provider, provider.url, provider.version]

    def reference(self,project,scene):
        if not scene.voice or project.provider!="omnivoice":
            return None
        refs = self.repo.get("voice",scene.voice).get("references")
        return select_reference(refs,scene.language or project.language,scene) if refs else None

    def identities(self, project, scene, reference=None):
        _, version = self.provider(project)
        request = project.speech(scene)
        if reference:
            version = [version,reference["id"]]
        def encode(speed):
            return json.dumps([CACHE_VERSION, version, {**request, "speed":speed},
                               scene.voice,scene.take],sort_keys=True)
        speed = float(request["speed"])
        yield encode(speed)
        # Older defaults were integers before a project's first round trip through JSON.
        if speed.is_integer():
            yield encode(int(speed))

    def preview(self, project, index):
        scene = project.scenes[index]
        takes = {}
        reference = self.reference(project,scene)
        for signature in self.identities(project, scene, reference):
            prefix = signature.rsplit(", ", 1)[0]+", "
            for variant, key in self.repo.variants(prefix):
                if (self.files/f"{key}.wav").is_file():
                    take = json.loads(variant)[-1]
                    takes.setdefault(take, dict(take=take, file=key))
        return dict(**project.speech(scene), reference=reference, intent=intent(scene.text), tone=resolve(scene.tone,scene.text), gap=project.gap(index), takes=list(takes.values()))

    def clip(self, project, scene, force=False, check=lambda:None):
        reference = self.reference(project,scene)
        signature, *legacy = self.identities(project, scene, reference)
        if not force:
            for identity in (signature, *legacy):
                cached = self.repo.cached(identity)
                if cached and (self.files/f"{cached}.wav").is_file():
                    return self.files/f"{cached}.wav"
        request = project.speech(scene)
        prompt = adapter = None
        if scene.voice:
            voice = self.repo.get("voice", scene.voice)
            suffix = "wav" if project.provider=="voxcpm2" else "pt"
            selected = reference["id"] if reference else scene.voice
            prompt = self.files/f"{selected}.{suffix}"
            if voice["adapter"]:
                self.training.adapter(voice["adapter"])
                adapter = self.files/voice["adapter"]
                if voice.get("reference"):
                    request["prompt_text"] = voice["transcript"]
        key = uid()
        path = self.files/f"{key}.wav"
        provider, _ = self.provider(project)
        options = {}
        if project.provider=="voxcpm2":
            request["seed"] = int(scene.take[:7],16) if scene.take else 42
            options["check"] = check
        samples, rate = provider.synthesize(request, prompt, adapter, **options)
        check()
        audio.save(path,samples,rate)
        self.repo.cache(signature, key)
        return path

    def render(self, key, spec, tick, source=None):
        # Bind edits to the exact raw clips, even if later regeneration replaced the cache.
        if source:
            timeline = self.repo.get("job", source)["result"]["timeline"]
            clips = {t["index"]: self.files/f"{t['clip']}.wav" for t in timeline}
        project = spec.project
        indices = range(len(project.scenes)) if spec.only is None else [spec.only]
        def reference_pitch(voice):
            reference = self.files/f"{voice}.wav"
            if reference.is_file():
                return measure(reference)["pitch"]
            return None

        reviewer = Reviewer(project, lambda path: self.engine.transcribe(path), reference_pitch)

        def tracks():
            for n, index in enumerate(indices):
                tick(n, len(indices))
                if source:
                    if not clips[index].is_file():
                        raise ValueError(f"Klip {index+1} hilang, buat ulang / Missing clip, render again")
                    yield index, clips[index]
                else:
                    scene = project.scenes[index]
                    path = self.clip(project, scene, spec.force, lambda:tick(n,len(indices)))
                    if project.quality!="off":
                        tick(n,len(indices))
                        def retry(candidate):
                            tick(n,len(indices))
                            return self.clip(project,candidate,check=lambda:tick(n,len(indices)))
                        path = reviewer.select(index,path,retry)
                    yield index, path
            tick(len(indices), len(indices))

        result = audio.mix(project, tracks(), self.files/key)
        if reviewer.checks:
            result["checks"] = reviewer.checks
        return result
