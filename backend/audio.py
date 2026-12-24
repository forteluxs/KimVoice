"""Local media conversion and sample-accurate timeline assembly."""
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from .prosody import apply_contour

import numpy as np
import soundfile as sf

RATE = 24000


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


def save(path, samples, rate):
    x = np.asarray(samples).reshape(-1)
    if rate!=RATE or not len(x) or not np.isfinite(x).all() or not np.any(x):
        raise ValueError("Invalid audio")
    tmp = path.with_suffix(".tmp.wav")
    sf.write(tmp, x/max(1,float(np.max(abs(x)))/.97),rate)
    tmp.replace(path)


def timestamp(ms):
    seconds, frac = divmod(ms,1000)
    minutes, s = divmod(seconds,60)
    h, m = divmod(minutes,60)
    return f"{h:02}:{m:02}:{s:02},{frac:03}"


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
                output.write(np.clip(x*10**(scene.gain/20),-.99,.99))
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
            ffmpeg("-i",raw,"-af","highpass=f=65,afftdn=nr=8:nf=-45,loudnorm=I=-16:TP=-1.5:LRA=11",
                   "-ar",RATE,wav)
        else:
            raw.replace(wav)
        ffmpeg("-i",wav,"-b:a","160k",base.with_suffix(".mp3"))
        base.with_suffix(".srt").write_text("\n".join(subtitles))
    return dict(timeline=timeline, duration=round(frames*1000/RATE))
