"""Local-only ACE Flash process adapter. One private CPU server per take."""
import json
import os
from pathlib import Path
import signal
import subprocess
import time


class Flash:
    def __init__(self, runtime, weights):
        self.python = runtime/"venv/bin/python"
        self.binary = runtime/"audio-server"
        self.weights = weights
        self.worker = Path(__file__).with_name("worker.py")

    def available(self):
        return self.weights.is_file() and all(
            p.is_file() and os.access(p,os.X_OK) for p in (self.python,self.binary))

    def identity(self):
        if not self.available():
            raise ValueError("ACE Flash Q4 belum terpasang / Install ACE Flash Q4")
        paths = (self.binary,self.weights,self.worker,self.python)
        return [(str(p),p.stat().st_size,p.stat().st_mtime_ns) for p in paths]

    def render(self, request, folder, cores, progress):
        self.identity()
        options = request["options"]
        seconds = options["duration_sec"]
        env = dict(PATH=os.environ["PATH"],HOME=str(folder),TMPDIR=str(folder),
                   HF_HUB_OFFLINE="1",OMP_NUM_THREADS=str(cores),OPENBLAS_NUM_THREADS="1")
        args = [self.python,"-I",self.worker,self.binary,self.weights,str(cores)]
        # A private process group lets cancellation stop the native engine even
        # when Python is blocked reading the next chunk from its Unix socket.
        with subprocess.Popen(args,env=env,cwd=folder,stdin=subprocess.PIPE,
                              stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                              start_new_session=True) as proc:
            try:
                deadline = time.monotonic()+max(900,seconds*180)
                data = json.dumps(request).encode()
                while True:
                    try:
                        proc.communicate(input=data,timeout=1)
                        break
                    except subprocess.TimeoutExpired:
                        data = None
                        if time.monotonic()>deadline:
                            raise ValueError("ACE timeout · Coba pratinjau / Try preview")
                        path = folder/"frames"
                        n = path.read_text() if path.exists() else ""
                        progress(min(99,int(n)*100//(seconds*48000)) if n.isdigit() else 0)
                if proc.returncode:
                    raise ValueError("ACE Flash gagal. Periksa model dan RAM / Check Flash setup and memory")
            finally:
                try:
                    os.killpg(proc.pid,signal.SIGKILL)
                except ProcessLookupError:
                    pass
        return folder/"take.wav"
