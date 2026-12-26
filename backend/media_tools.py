"""FFmpeg boundary for validated local assets. External media can only read its descriptor."""
import json
import shutil
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np
import soundfile as sf

from .audio import RATE, ffmpeg

MAX_SECONDS = 600
FORMATS = {"mp3":"libmp3lame","wav":"pcm_s16le","flac":"flac","aac":"aac","ogg":"libvorbis"}


def external(program, file, *args, timeout=180):
    file.seek(0)
    process = subprocess.run([program,"-v","error","-protocol_whitelist","fd","-i","fd:",*map(str,args)],
                             stdin=file,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
                             timeout=timeout,start_new_session=True)
    if process.returncode:
        raise ValueError("Media tidak dapat dibaca / Check the audio or video format")
    return process.stdout


def ingest(file, base):
    probe = json.loads(external("ffprobe",file,"-show_entries",
        "stream=codec_type,width,height,duration:stream_disposition=attached_pic:format=duration","-of","json"))
    streams = probe.get("streams",[])
    video = next((s for s in streams if s.get("codec_type")=="video"
                  and not s.get("disposition",{}).get("attached_pic")),None)
    if not any(s.get("codec_type")=="audio" for s in streams):
        raise ValueError("Tidak ada trek audio / Missing audio track")
    if video and video.get("width",0)*video.get("height",0)>3840*2160:
        raise ValueError("Maximum 4K")
    duration = float(probe.get("format",{}).get("duration",0))
    if duration>MAX_SECONDS+.1:
        raise ValueError("Maksimum 10 menit / Maximum 10 minutes")
    with TemporaryDirectory(dir=base.parent) as tmp:
        wav = Path(tmp)/"audio.wav"
        # Retain leading offsets and silent tails when the video outlasts its audio.
        filters = ["-af",f"aresample=async=1:first_pts=0,apad=whole_dur={duration}"] if video and duration else []
        external("ffmpeg",file,"-map","0:a:0",*filters,"-t",MAX_SECONDS+1,"-ac",1,"-ar",RATE,"-map_metadata",-1,wav)
        info = sf.info(wav)
        if not .05<=info.duration<=MAX_SECONDS:
            raise ValueError("Audio 0.05–600 s")
        if video:
            file.seek(0)
            raw = Path(tmp)/"video"
            with raw.open("wb") as dst:
                shutil.copyfileobj(file,dst)
            raw.replace(base.with_suffix(".video"))
        wav.replace(base.with_suffix(".wav"))
    return dict(duration=round(info.duration*1000),video=video is not None)


def mux(raw, wav, output, duration):
    with raw.open("rb") as file:
        # Use only the first real video stream. Decode the untrusted input with fd access only.
        external("ffmpeg",file,"-i",wav,"-map","0:V:0","-map","1:a:0","-map_metadata",-1,
                 "-map_chapters",-1,"-c:v","libx264","-preset","veryfast","-threads","4",
                 "-vf","scale=trunc(iw/2)*2:trunc(ih/2)*2,format=yuv420p,tpad=stop_mode=clone:stop_duration=1",
                 "-c:a","aac","-b:a","128k","-movflags","+faststart","-t",duration/1000,output,timeout=1800)


def process(source, output, request):
    if request.action=="convert":
        ffmpeg("-i",source,"-map_metadata",-1,"-c:a",FORMATS[request.format],output)
        return
    if request.action=="enhance":
        cleanup = "adeclick=t=6:m=s," if request.adaptive else ""
        tracking = ":tn=1:gs=5" if request.adaptive else ""
        filters = (f"{cleanup}highpass=f=70,afftdn=nr={request.reduction}:nf=-40{tracking},"
                   "loudnorm=I=-16:TP=-1.5:LRA=11")
    else:
        ratio = 2**(request.semitones/12)
        formant = "preserved" if request.preserve_formants else "shifted"
        filters = f"rubberband=pitch={ratio}:formant={formant},alimiter=limit=0.95:level=0:latency=1"
    count = sf.info(source).frames
    ffmpeg("-i",source,"-af",f"{filters},aresample={RATE},apad,atrim=end_sample={count}",output)


def fit(source, dest, frames):
    samples, rate = sf.read(source,dtype="float32")
    if rate != RATE or samples.ndim != 1 or frames <= 0:
        raise ValueError("Expected mono 24 kHz speech and a positive duration")
    # Remove only excess quiet margins. Preserve consonants around the active region.
    if len(samples)>frames:
        active = np.flatnonzero(abs(samples)>.002)
        if len(active):
            margin = rate//20
            samples = samples[max(0,active[0]-margin):active[-1]+1+margin]
    ratio = len(samples)/frames
    if ratio>1.15:
        minimum = int(np.ceil(len(samples)*1000/(rate*1.15)))
        raise ValueError(f"Perpanjang waktu atau ringkas teks / Extend cue to ≥ {minimum} ms or shorten text")
    if ratio>1:
        trimmed = dest.with_suffix(".trim.wav")
        sf.write(trimmed,samples,rate,subtype="FLOAT")
        ffmpeg("-i",trimmed,"-af",f"rubberband=tempo={ratio}:pitchq=quality","-c:a","pcm_f32le",dest)
        samples, _ = sf.read(dest,dtype="float32")
        if np.any(abs(samples[frames:])>.002):
            raise ValueError("Perpanjang waktu / Extend cue to keep the last syllable")
        samples = samples[:frames]
    fade = min(120,len(samples)//2)
    if fade:
        samples[:fade] *= np.linspace(0,1,fade)
        samples[-fade:] *= np.linspace(1,0,fade)
    samples /= max(1.,float(np.max(abs(samples)))/.94)
    return np.pad(samples,(0,frames-len(samples)))
