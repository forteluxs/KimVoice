"""Synkopa CLI adapter. All projects and command files are private to one job."""
import json
import os
from pathlib import Path
import subprocess
from time import monotonic


class Synkopa:
    def __init__(self, executable):
        self.executable = Path(executable).expanduser().resolve() if executable else None

    def available(self):
        return bool(self.executable and self.executable.is_file() and os.access(self.executable, os.X_OK))

    def _call(self, folder, tick, step, *args):
        tick(step-1)
        if not self.available():
            raise ValueError("Set KIMVOICE_SYNKOPA_CLI · docs/P19.md")
        with subprocess.Popen([self.executable, *args], cwd=folder, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL) as child:
            deadline = monotonic()+90
            try:
                while True:
                    try:
                        stdout, _ = child.communicate(timeout=.35)
                        break
                    except subprocess.TimeoutExpired:
                        tick(step-1)
                        if monotonic() > deadline:
                            raise ValueError("Synkopa timeout · 90 s")
            finally:
                if child.poll() is None:
                    child.kill()
                    child.wait()
        tick(step)
        if child.returncode:
            raise ValueError("Synkopa gagal / Check Synkopa CLI · docs/P19.md")
        try:
            return json.loads(stdout)
        except ValueError:
            raise ValueError("Incompatible Synkopa CLI · docs/P19.md") from None

    def analyze(self, folder, tick):
        self._call(folder, tick, 1, "new", "voice.synkopa")
        imported = self._call(folder, tick, 2, "-p", "voice.synkopa", "import",
                              str(folder/"solo.wav"), "--track", "1", "--beat", "0")
        if not imported.get("clipIds"):
            raise ValueError("Impor gagal / Cannot import vocal")
        return self._call(folder, tick, 3, "-p", "voice.synkopa", "pitch", "inspect",
                          "--clip", str(imported["clipIds"][0]), "--full", "--all")

    def compare(self, folder, analysis, tick):
        imported = self._call(folder, tick, 4, "-p", "voice.synkopa", "import",
                              str(folder/"reference.wav"), "--track", "2", "--beat", "0")
        if not imported.get("sourceIds"):
            raise ValueError("Impor referensi gagal / Cannot import reference")
        return self._call(folder, tick, 5, "-p", "voice.synkopa", "pitch", "compare",
                          "--clip", str(analysis["clipId"]), "--source", str(imported["sourceIds"][0]))

    def render(self, folder, analysis, edits, tick):
        clip = str(analysis["clipId"])
        (folder/"edit.json").write_text(json.dumps(dict(base=analysis["base"], notes=edits)))
        self._call(folder, tick, 4, "-p", "voice.synkopa", "pitch", "edit",
                   "--clip", clip, "--file", "edit.json")
        out = folder/"edited.wav"
        self._call(folder, tick, 5, "-p", "voice.synkopa", "pitch", "render",
                   "--clip", clip, "--out", str(out))
        return out
