"""Only a canonical single YouTube video or a local file descriptor reaches a decoder."""
import re
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
from urllib.parse import parse_qs, urlsplit

import soundfile as sf

from .media_tools import external

MAX_BYTES = 1024**3
MAX_SECONDS = 4*3600
SAMPLE_RATE = 16000


def video_id(url):
    parsed = urlsplit(url.strip())
    host = parsed.netloc.lower()
    key = ""
    if host=="youtu.be":
        key = parsed.path[1:]
    elif host in {"youtube.com","www.youtube.com","m.youtube.com"}:
        if parsed.path=="/watch":
            key = parse_qs(parsed.query).get("v",[""])[0]
        elif parsed.path.startswith(("/shorts/","/live/","/embed/")):
            key = parsed.path.split("/",2)[2]
    if parsed.scheme not in ("http","https") or not re.fullmatch(r"[\w-]{11}",key,re.ASCII):
        raise ValueError("Gunakan URL satu video YouTube / Enter a single YouTube video URL")
    return key


def normalize(file, destination, *, rate=SAMPLE_RATE):
    with TemporaryDirectory(dir=destination.parent) as tmp:
        wav = Path(tmp)/"normalized.wav"
        external("ffmpeg",file,"-map","0:a:0","-vn","-t",MAX_SECONDS+1,"-ac",1,
                 "-ar",rate,"-c:a","pcm_s16le","-map_metadata","-1",wav,timeout=600)
        info = sf.info(wav)
        if not .05<=info.duration<=MAX_SECONDS:
            raise ValueError("Durasi audio / Audio duration 0.05 s – 4 h")
        wav.replace(destination)


def youtube(key, destination, check):
    binary = shutil.which("yt-dlp")
    if not binary:
        raise ValueError("Pasang yt-dlp / Install yt-dlp and restart KimVoice")
    if not re.fullmatch(r"[\w-]{11}",key,re.ASCII):
        raise ValueError("Invalid video ID")
    with TemporaryDirectory(dir=destination.parent) as tmp:
        path = Path(tmp)/"audio"
        args = [binary,"--ignore-config","--no-plugin-dirs","--no-cache-dir","--no-playlist",
                "--no-progress","--socket-timeout","15","--retries","2","--extractor-retries","1",
                "--js-runtimes","node","--max-filesize",str(MAX_BYTES),
                "--match-filters",f"!is_live & duration<={MAX_SECONDS} & !track",
                "-f","bestaudio[protocol=https]","--fixup","never","--no-part","-o",str(path),
                "--","https://www.youtube.com/watch?v="+key]
        with subprocess.Popen(args,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL,start_new_session=True) as proc:
            deadline = monotonic()+1200
            try:
                while proc.poll() is None:
                    check()
                    if monotonic()>deadline or (path.exists() and path.stat().st_size>MAX_BYTES):
                        raise ValueError("Batas unduhan / Download exceeded 20 min or 1 GiB")
                    try:
                        proc.wait(timeout=1)
                    except subprocess.TimeoutExpired:
                        pass
            finally:
                if proc.poll() is None:
                    proc.kill()
        if proc.returncode or not path.is_file() or not 0<path.stat().st_size<=MAX_BYTES:
            raise ValueError("YouTube tidak tersedia. Cek video publik, batas dan yt-dlp, atau unggah file / "
                             "Check public video, limits and yt-dlp, or upload a local file")
        check()
        with path.open("rb") as file:
            normalize(file,destination)
