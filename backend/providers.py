"""Explicit local providers. Only Laras requests use its loopback HTTP service."""
from io import BytesIO
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

import httpx
import soundfile as sf

from .audio import RATE, ffmpeg


def local_url(value, *, require_port=True):
    url = urlsplit(value)
    if (url.scheme != "http" or url.hostname not in {"localhost","127.0.0.1","::1"}
            or url.username is not None or url.query or url.fragment or (require_port and not url.port) or url.port==0
            or any(c in value for c in ("\\","\n","\r","\t"))):
        raise ValueError("Use http://127.0.0.1:PORT/path")
    return value.rstrip("/")


class Laras:
    def __init__(self, url):
        self.url = local_url(url)
        self.version = os.getenv("KIMVOICE_LARAS_VERSION", "0.2.1-default")
        token = os.getenv("LARAS_TOKEN")
        self.headers = {"Authorization":f"Bearer {token}"} if token else {}

    def synthesize(self, request, prompt, adapter):
        if prompt or adapter or request["language"] != "id":
            raise ValueError("Laras requires Indonesian and its default voice")
        try:
            response = httpx.post(self.url+"/tts", json={"text":request["text"],"takes":1},
                                  headers=self.headers,timeout=300,trust_env=False)
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise ValueError("Laras offline or unavailable / Periksa server Laras") from exc
        buf = BytesIO(response.content)
        info = sf.info(buf)
        if info.format != "WAV" or info.channels != 1 or info.samplerate != RATE:
            raise ValueError("Expected mono 24 kHz WAV from Laras")
        buf.seek(0)
        if request["speed"] == 1:
            return sf.read(buf)
        with TemporaryDirectory() as tmp:
            src, dst = Path(tmp)/"in.wav", Path(tmp)/"out.wav"
            src.write_bytes(response.content)
            speed = request["speed"]
            tempo = f"atempo={speed}" if speed>=.5 else f"atempo=0.5,atempo={2*speed}"
            ffmpeg("-i",src,"-af",tempo,dst)
            return sf.read(dst)
