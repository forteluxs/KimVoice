"""Per-render clip selection. Never overwrite the original or a pinned take."""
from statistics import median

from .analysis_audio import measure
from .intelligence import review_tokens, words
from .evaluation.alignment import accuracy, tokens
from .evaluation.ranking import rank


class Reviewer:
    def __init__(self, project, transcribe, reference_pitch=lambda voice: None):
        self.project = project
        self.transcribe = transcribe
        self.reference_pitch = reference_pitch
        self.baselines = {}
        self.checks = []

    def baseline(self, voice):
        if voice not in self.baselines:
            pitch = self.reference_pitch(voice) if voice else None
            self.baselines[voice] = [pitch] if pitch else []
        samples = self.baselines[voice]
        return median(samples) if samples else None

    def inspect(self, scene, path):
        stats = measure(path)
        heard = self.transcribe(path) if self.project.quality=="asr" else None
        expected = self.project.speech(scene)["text"].removeprefix("[sigh] ").removeprefix("[laughter] ")
        baseline = self.baseline(scene.voice)
        tokenize = tokens if self.project.language=="id" else words
        target = tokenize(expected)
        actual = tokenize(heard) if heard is not None else None
        flags = review_tokens(stats,target,actual,baseline)
        metrics = accuracy(target,actual) if actual is not None else {}
        return dict(**metrics,flags=flags, heard=heard, pitch=stats["pitch"], peak=stats["peak"],
                    baseline=baseline)

    def select(self, index, path, retry):
        scene = self.project.scenes[index]
        report = self.inspect(scene,path)
        if self.project.repair and report["flags"] and not scene.take and self.project.provider!="laras":
            original, before = path, report["flags"]
            # Each candidate keys the next take. Re-running the job reuses the same chain.
            candidate = path
            for attempt in range(1, self.project.retry_limit+1):
                candidate = retry(scene.model_copy(update={"take":candidate.stem}))
                alternative = self.inspect(scene,candidate)
                if rank(alternative) < rank(report):
                    path, report = candidate, alternative
                if not report["flags"]:
                    break
            report.update(replaced=path!=original, original_flags=before, retries=attempt)
        if report["pitch"] and (scene.voice or self.project.provider=="laras") and not report["flags"]:
            self.baselines[scene.voice].append(report["pitch"])
        self.checks.append(dict(index=index,**report))
        return path
