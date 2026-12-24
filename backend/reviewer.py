"""Per-render clip selection. Never overwrite the original or a pinned take."""
from .analysis_audio import measure
from .intelligence import penalty, review


class Reviewer:
    def __init__(self, project, transcribe):
        self.project = project
        self.transcribe = transcribe
        self.baselines = {}
        self.checks = []

    def inspect(self, scene, path):
        stats = measure(path)
        heard = self.transcribe(path) if self.project.quality=="asr" else None
        expected = self.project.speech(scene)["text"].removeprefix("[sigh] ").removeprefix("[laughter] ")
        flags = review(stats, expected, heard, self.baselines.get(scene.voice))
        return dict(flags=flags, heard=heard, pitch=stats["pitch"], peak=stats["peak"])

    def select(self, index, path, retry):
        scene = self.project.scenes[index]
        report = self.inspect(scene,path)
        if self.project.repair and report["flags"] and not scene.take and self.project.provider=="omnivoice":
            # Bind the retry to this immutable source clip so a re-mix reuses it.
            candidate = retry(scene.model_copy(update={"take":path.stem}))
            alternative = self.inspect(scene,candidate)
            improved = penalty(alternative["flags"]) < penalty(report["flags"])
            before = report["flags"]
            if improved:
                path, report = candidate, alternative
            report.update(replaced=improved, original_flags=before)
        if report["pitch"] and (scene.voice or self.project.provider=="laras") and "silence" not in report["flags"]:
            self.baselines.setdefault(scene.voice,report["pitch"])
        self.checks.append(dict(index=index,**report))
        return path
