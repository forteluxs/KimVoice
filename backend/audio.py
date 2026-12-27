"""Local media conversion and sample-accurate timeline assembly."""
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from .prosody import apply_contour
from .captions import timestamp

import numpy as np
import soundfile as sf

RATE = 24000
DECLICK = "adeclick=t=6:m=s"


def fixed_length(filters,frames):
    return f"{filters},aresample={RATE},apad,atrim=end_sample={frames}"


def apply_gain(samples,db):
    # A single gain for the entire segment avoids flattening peaks after pitch shaping.
    peak = float(np.max(abs(samples)))
    gain = 10**(db/20)
    return samples*(min(gain,.99/peak) if peak else gain)


def ffmpeg(*args):
    proc = subprocess.run(["ffmpeg","-nostdin","-y","-loglevel","error",*map(str,args)],
                          capture_output=True, timeout=600, start_new_session=True)
    if proc.returncode:
        raise ValueError(proc.stderr.decode(errors="replace")[:400])


def reference(data, start, duration, path, minimum=1):
    # Untrusted uploads can only read stdin, including if disguised as playlists.
    raw = subprocess.run(["ffmpeg","-v","error","-protocol_whitelist","pipe","-i","pipe:0",
                          "-ss",str(start),"-t",str(duration),"-map","0:a:0","-ac","1",
                          "-ar",str(RATE),"-f","f32le","pipe:1"],
                         input=data,capture_output=True,timeout=90)
    x = np.frombuffer(raw.stdout, dtype="<f4")
    if raw.returncode or len(x)<minimum*RATE or not np.isfinite(x).all() or np.max(abs(x)) < .001:
        raise ValueError("Periksa format, posisi dan durasi audio / Check format, offset and duration")
    save(path, x, RATE)


def prepare(samples, rate):
    x = np.asarray(samples).reshape(-1)
    if rate!=RATE or not len(x) or not np.isfinite(x).all() or not np.any(x):
        raise ValueError("Invalid audio")
    return x/max(1,float(np.max(abs(x)))/.97)


def save(path, samples, rate):
    tmp = path.with_suffix(".tmp.wav")
    sf.write(tmp,prepare(samples,rate),rate)
    tmp.replace(path)


def mix(project, tracks, base):
    timeline = []
    subtitles = []
    frames = 0
    with TemporaryDirectory(dir=base.parent) as d:
        raw = Path(d)/"mix.wav"
        with sf.SoundFile(raw,"w",RATE,1) as output:
            for i,path in tracks:
                scene = project.scenes[i]
                x,rate = sf.read(path)
                raw_ms = len(x) * 1000 // rate
                start_frame = scene.trim_start * RATE // 1000
                stop_frame = max(0, len(x) - scene.trim_end * RATE // 1000)
                x = x[start_frame:stop_frame]
                if rate!=RATE or len(x)<240:
                    raise ValueError(f"Segmen {i+1} terlalu pendek / Check trim")
                curve = project.intonation(scene)
                if curve:
                    x = apply_contour(x, rate, curve)
                fade = min(120,len(x)//2)
                x[:fade] *= np.linspace(0,1,fade)
                x[-fade:] *= np.linspace(1,0,fade)
                output.write(apply_gain(x,scene.gain))
                start = round(frames*1000/RATE)
                frames += len(x)
                end = round(frames*1000/RATE)
                gap = project.gap(i)
                silence = gap * RATE // 1000
                output.write(np.zeros(silence))
                frames += silence
                timeline.append(dict(index=i,start=start,end=end,gap=gap,clip=path.stem,raw_ms=raw_ms))
                subtitles.append(f"{len(timeline)}\n{timestamp(start)} --> {timestamp(end)}\n{scene.text}\n")
        wav = base.with_suffix(".wav")
        if project.enhance:
            filters = "highpass=f=65,afftdn=nr=8:nf=-45,loudnorm=I=-16:TP=-1.5:LRA=11"
            if project.natural:
                filters = DECLICK+","+filters
            ffmpeg("-i",raw,"-af",fixed_length(filters,frames),wav)
        else:
            raw.replace(wav)
        ffmpeg("-i",wav,"-b:a","160k",base.with_suffix(".mp3"))
        base.with_suffix(".srt").write_text("\n".join(subtitles))
    return dict(timeline=timeline, duration=round(frames*1000/RATE))
