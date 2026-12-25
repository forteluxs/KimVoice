"""Optional CPU-only VoxCPM2 CLI adapter. Network access only during explicit setup."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from time import monotonic

import soundfile as sf

from .audio import RATE, ffmpeg
from .config import ROOT, directory

SPEC = json.loads(Path(__file__).with_suffix(".json").read_text())
BINARY = ROOT/"vendor/llama.cpp-omni/build/bin/voxcpm2-cli"


def weights():
    return directory("KIMVOICE_MODELS","models")/"voxcpm2"


def install():
    root = weights()
    root.mkdir(parents=True,exist_ok=True)
    for name, expected in SPEC["files"].items():
        dst = root/name
        stage = dst if dst.exists() else root/(name+".part")
        if not stage.exists() or (stage!=dst and stage.stat().st_size<expected["size"]):
            url = f"https://huggingface.co/DennisHuang648/VoxCPM2-GGUF/resolve/{SPEC['revision']}/{name}"
            subprocess.run(["curl","-fL","--proto","=https","--retry","3","-C","-","-o",stage,url],check=True)
        with stage.open("rb") as stream:
            if hashlib.file_digest(stream,"sha256").hexdigest()!=expected["sha256"]:
                raise ValueError(f"SHA256 mismatch: move {stage} aside and retry")
        if stage!=dst:
            stage.rename(dst)
        print(name,"OK")
    (root/"installed").write_text(VoxCPM2.version)


class VoxCPM2:
    url = "local:cpu"
    version = "v1-"+SPEC["revision"]+"-"+SPEC["runtime"]

    def __init__(self, binary=BINARY, root=None):
        self.binary = binary
        self.root = root or weights()

    def available(self):
        marker = self.root/"installed"
        return (os.access(self.binary,os.X_OK) and marker.is_file() and marker.read_text()==self.version
                and all((self.root/name).is_file() and (self.root/name).stat().st_size==meta["size"]
                        for name,meta in SPEC["files"].items()))

    def synthesize(self, request, prompt, adapter, *, check=lambda:None):
        if adapter:
            raise ValueError("VoxCPM2 · LoRA OmniVoice tidak didukung / Unsupported OmniVoice adapter")
        if prompt and not prompt.is_file():
            raise ValueError("VoxCPM2 · Profil tanpa WAV / Missing WAV reference")
        if not self.available():
            raise ValueError("VoxCPM2 · bash setup-voxcpm2.sh")
        if len(request["text"])>300:
            raise ValueError("VoxCPM2 · Pecah teks hingga 300 karakter per segmen / Split into 300-character clips")
        with TemporaryDirectory() as tmp:
            raw = Path(tmp)/"raw.wav"
            output = Path(tmp)/"clip.wav"
            args = [self.binary,"--cpu","--timesteps",str(request["num_step"]),
                    "--steps","600","--seed",str(request["seed"]),"-t",request["text"],"-o",raw]
            if prompt:
                args.extend(["-r",prompt])
            args.extend(self.root/name for name in SPEC["files"])
            # The CLI prints user text. Keep its diagnostics out of shared logs.
            with subprocess.Popen(args,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                                  start_new_session=True) as process:
                deadline = monotonic()+900
                try:
                    while process.poll() is None:
                        check()
                        if monotonic()>deadline:
                            raise ValueError("VoxCPM2 · Waktu habis / Split into shorter clips")
                        try:
                            process.wait(timeout=1)
                        except subprocess.TimeoutExpired:
                            continue
                finally:
                    if process.poll() is None:
                        process.kill()
                if process.returncode or not raw.is_file():
                    raise ValueError("VoxCPM2 · Sintesis gagal / Check installation and reference WAV")
            speed = request["speed"]
            filters = [] if speed==1 else ["-af",f"atempo={speed}" if speed>=.5 else f"atempo=0.5,atempo={2*speed}"]
            ffmpeg("-i",raw,*filters,"-ar",RATE,"-ac",1,"-c:a","pcm_f32le",output)
            return sf.read(output)


if __name__=="__main__":
    install()
