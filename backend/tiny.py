"""Local TinyASR boundary. One subprocess per recording, one request per block."""
import base64
import json
import shutil
import subprocess
from pathlib import Path
from selectors import DefaultSelector, EVENT_READ
from time import monotonic


def available(home):
    names = ['kajian-engine.simd.wasm','vad.gz','id.gz','ar.gz','en.gz',
             'quran-simple.txt','indonesian_affairs_v1.0.1.csv','english_saheeh_v1.1.2.csv']
    return bool(shutil.which('node')) and all((home/name).is_file() for name in names)


class Tiny:
    def __init__(self, home, languages):
        if not available(home):
            raise ValueError('Jalankan / Run .venv/bin/python setup-kajian.py')
        self.command = ['node',Path(__file__).with_suffix('.mjs'),home,*languages]

    def __enter__(self):
        self.proc = subprocess.Popen(self.command, stdin=subprocess.PIPE,stdout=subprocess.PIPE)
        return self

    def __exit__(self,*args):
        self.proc.kill()
        self.proc.wait()
        self.proc.stdin.close()
        self.proc.stdout.close()

    def listen(self, samples, check):
        self.proc.stdin.write(base64.b64encode(samples.astype('<f4').tobytes())+b'\n')
        self.proc.stdin.flush()
        with DefaultSelector() as selector:
            selector.register(self.proc.stdout,EVENT_READ)
            deadline = monotonic()+180
            while not selector.select(.25):
                check()
                if monotonic()>deadline:
                    raise TimeoutError('TinyASR timeout')
        line = self.proc.stdout.readline()
        if not line:
            raise ValueError('TinyASR berhenti / Check Node, memory and model files')
        return json.loads(line)
