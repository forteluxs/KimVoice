"""Local-only ACE Flash process adapter. One private CPU server per take."""
import json
import os
from pathlib import Path
import signal
import subprocess
import time

from .failures import EngineFailure
from .monitor import Usage, critical_memory


def status(folder):
    path = folder / "status.json"
    return json.loads(path.read_text()) if path.is_file() else {"stage": "startup", "frames": 0}


class Flash:
    def __init__(self, runtime, weights):
        self.python = runtime/"venv/bin/python"
        self.binary = runtime/"audio-server"
        self.weights = weights
        self.worker = Path(__file__).with_name("worker.py")
        self.launcher = self.worker.with_name("ace-server.sh")

    def available(self):
        return self.weights.is_file() and all(
            p.is_file() and os.access(p,os.X_OK) for p in (self.python,self.binary,self.launcher))

    def identity(self):
        if not self.available():
            raise ValueError("ACE Flash Q4 belum terpasang / Install ACE Flash Q4")
        paths = (self.binary,self.weights,self.worker,self.python,self.launcher)
        return [(str(p),p.stat().st_size,p.stat().st_mtime_ns) for p in paths]

    def render(self, request, folder, cores, progress):
        self.identity()
        options = request["options"]
        seconds = options["duration_sec"]
        env = dict(PATH=os.environ["PATH"],HOME=str(folder),TMPDIR=str(folder),
                   KIMVOICE_ACE_BINARY=str(self.binary),
                   HF_HUB_OFFLINE="1",OMP_NUM_THREADS=str(cores),OPENBLAS_NUM_THREADS="1")
        args = [self.python,"-I",self.worker,self.launcher,self.weights,str(cores)]
        # A private process group lets cancellation stop the native engine even
        # when Python is blocked reading the next chunk from its Unix socket.
        with subprocess.Popen(args,env=env,cwd=folder,stdin=subprocess.PIPE,
                              stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                              start_new_session=True) as proc:
            try:
                deadline = time.monotonic()+max(900,seconds*180)
                progress(0)
                usage = Usage(proc.pid)
                next_report = time.monotonic() + 1
                data = json.dumps(request).encode()
                while True:
                    try:
                        proc.communicate(input=data,timeout=.25)
                        break
                    except subprocess.TimeoutExpired:
                        data = None
                        if critical_memory():
                            raise EngineFailure("low_memory", status(folder)["stage"], -signal.SIGKILL)
                        now = time.monotonic()
                        if now < next_report:
                            continue
                        next_report = now + 1
                        info = status(folder)
                        if now > deadline:
                            raise EngineFailure("timeout", info["stage"], -signal.SIGKILL)
                        frames = info["frames"]
                        progress(min(99,frames*100//(seconds*48000)),
                                 stage=info["stage"], frames=frames, **usage.sample())
                if proc.returncode:
                    info = status(folder)
                    code = info.get("failure") or "worker"
                    exit_code = info.get("native") or proc.returncode
                    if exit_code == -signal.SIGKILL:
                        code = "killed"
                    raise EngineFailure(code, info["stage"], exit_code)
            finally:
                try:
                    os.killpg(proc.pid,signal.SIGKILL)
                except ProcessLookupError:
                    pass
        return folder/"take.wav"
