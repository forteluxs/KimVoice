"""Offline stereo bus. Stems include track processing, before master gain."""
import json
import subprocess
from zipfile import ZipFile

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

from ..audio import ffmpeg
from ..mastering import envelope
from .score import RATE, EQ_HZ, Mix

VOCAL = ("highpass=f=85,agate=threshold=0.009:ratio=2:range=0.2,"
         "equalizer=f=3200:t=q:w=1:g=2,deesser=i=0.35:m=0.45,"
         "acompressor=threshold=0.12:ratio=3:attack=9:release=140:makeup=1.4")


def segment(path, clip):
    with sf.SoundFile(path) as stream:
        start = round(clip.offset*stream.samplerate/1000)
        size = round(clip.length*stream.samplerate/1000)
        if start>=len(stream) or (not clip.loop and start+size>len(stream)+stream.samplerate//1000):
            raise ValueError("Pangkas sesuai panjang aset / Trim to available source")
        stream.seek(start)
        x = stream.read(size,dtype="float32",always_2d=True)
        if stream.samplerate != RATE:
            x = resample_poly(x,RATE,stream.samplerate,axis=0)
    n = clip.length*48
    if len(x)<n:
        x = np.pad(x,((0,n-len(x)),(0,0)),mode="wrap" if clip.loop else "constant")
    x = x[:n]
    for data,ms in [(x,clip.attack),(x[::-1],clip.release)]:
        data[:ms*48] *= np.linspace(0,1,ms*48)[:,None]
    return x


def automate(bus, points):
    """Interpolate dB on the project clock and hold the first and last values."""
    if not points:
        return
    times = [p.ms*RATE//1000 for p in points]
    levels = [p.db for p in points]
    for start in range(0, len(bus), RATE):
        block = bus[start:start+RATE]
        db = np.interp(np.arange(start, start+len(block)), times, levels)
        block *= (10**(db/20))[:, None]


def channel(track, n, resolve, folder):
    bus = np.zeros((n,2),dtype="float32")
    for clip in track.clips:
        start = clip.start*48
        bus[start:start+clip.length*48] += segment(resolve(clip.asset),clip)
    filters = [VOCAL] if track.fx else []
    filters.extend(f"equalizer=f={hz}:t=q:w=1:g={gain}" for hz, gain in zip(EQ_HZ, track.eq) if gain)
    if filters:
        sf.write(folder/"dry.wav",bus,RATE,subtype="FLOAT")
        ffmpeg("-i",folder/"dry.wav","-af",",".join(filters),"-c:a","pcm_f32le",folder/"wet.wav")
        bus,_ = sf.read(folder/"wet.wav",dtype="float32")
    automate(bus, track.automation)
    bus *= 10**(track.gain/20)*np.sqrt([1-track.pan,1+track.pan])
    return bus


def meter(path):
    proc = subprocess.run(["ffmpeg","-hide_banner","-nostdin","-i",str(path),"-af",
        "loudnorm=print_format=json","-f","null","-"],capture_output=True,timeout=90,check=True)
    log = proc.stderr.decode(errors="replace")
    stats = json.loads(log[log.rindex("{"):log.rindex("}")+1])
    return float(stats["input_i"]),float(stats["input_tp"])


def render(spec: Mix, resolve, folder, tick):
    n = spec.seconds*RATE
    solo = any(t.solo for t in spec.tracks)
    active = [(i,t) for i,t in enumerate(spec.tracks) if t.clips and not t.mute and (not solo or t.solo)]
    active.sort(key=lambda item:item[1].role not in ("vo","sing"))
    mix = np.zeros((n,2),dtype="float32")
    control = np.zeros(n,dtype="float32")
    duck = None
    total = len(active)+4
    with ZipFile(folder/"stems.zip","w") as stems:
        for step,(i,t) in enumerate(active):
            tick(step,total)
            bus = channel(t,n,resolve,folder)
            if t.role in ("vo","sing"):
                np.maximum(control,np.abs(bus).max(axis=1),out=control)
            if t.role=="music" and spec.duck:
                if duck is None:
                    duck = 10**(-spec.duck*envelope(control,0,RATE)[0]/20)
                bus *= duck[:,None]
            mix += bus
            name = f"{i+1:02d}-{t.role}.wav"
            write_stem(stems, folder, name, bus)
    return finish(mix, spec.lufs, folder, tick, total)


def write_stem(stems, folder, name, bus):
    sf.write(folder/name,bus,RATE,subtype="FLOAT")
    stems.write(folder/name,name)
    (folder/name).unlink()


def finish(mix, lufs, folder, tick, total):
    tick(total-4,total)
    path = folder/"master.wav"
    sf.write(path,mix,RATE,subtype="FLOAT")
    loud,peak = meter(path)
    if not np.isfinite([loud,peak]).all():
        raise ValueError("Mix hening. Periksa solo dan mute / Silent mix. Check solo and mute")
    # Static gain preserves the arrangement and avoids pumping on short ads.
    gain = min(lufs-loud,-1.6-peak)
    mix *= 10**(gain/20)
    sf.write(path,mix,RATE,subtype="PCM_24")
    tick(total-3,total)
    loud,peak = meter(path)
    for i,(ext,args) in enumerate([("mp3",["-b:a","256k"]),("flac",[])]):
        tick(total-2+i,total)
        ffmpeg("-i",path,*args,folder/("master."+ext))
    tick(total,total)
    return dict(lufs=loud,true_peak=peak,rms=round(float(10*np.log10(np.mean(mix**2))),2),
                limited=loud<lufs-.5,hot_end=bool(np.max(np.abs(mix[-48:]))>.02))
