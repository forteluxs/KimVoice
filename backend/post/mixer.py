"""Offline stereo bus. Stems include track processing, before master gain."""
import json
import subprocess
from zipfile import ZipFile

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

from ..audio import ffmpeg
from ..mastering import envelope
from . import adaptive
from .score import RATE, EQ_HZ, Mix

COMPRESSOR = "acompressor=threshold=0.12:ratio=3:attack=9:release=140:makeup=1.4"
VOCAL = ("highpass=f=85,agate=threshold=0.009:ratio=2:range=0.2,"
         "equalizer=f=3200:t=q:w=1:g=2,deesser=i=0.35:m=0.45,"
         + COMPRESSOR)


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
    if track.compress and not track.fx:
        filters.append(COMPRESSOR)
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


def active_tracks(spec):
    solo = any(t.solo for t in spec.tracks)
    active = [(i,t) for i,t in enumerate(spec.tracks) if t.clips and not t.mute and (not solo or t.solo)]
    active.sort(key=lambda item:item[1].role not in ("vo","sing"))
    return active


def combine(spec, active, resolve, folder, progress, observe):
    n = spec.seconds*RATE
    mix = np.zeros((n,2),dtype="float32")
    control = np.zeros(n,dtype="float32")
    follower = None
    for step,(i,t) in enumerate(active):
        progress(step)
        bus = channel(t,n,resolve,folder)
        if t.role in ("vo","sing"):
            np.maximum(control,np.abs(bus).max(axis=1),out=control)
        depth = {"music": spec.duck, "sfx": spec.sfx_duck}.get(t.role, 0)
        if depth:
            if follower is None:
                follower = envelope(control, 0, RATE)[0]
            bus *= (10**(-depth*follower/20))[:, None]
        mix += bus
        observe(i,t,bus)
    return mix


def reference_profile(path, folder):
    with sf.SoundFile(path) as stream:
        rate = stream.samplerate
        if len(stream) < rate or stream.channels not in (1,2):
            raise ValueError("Gunakan referensi mono/stereo ≥1 s / Use a mono or stereo reference ≥1 s")
        x = stream.read(rate*60, dtype="float32", always_2d=True)
    if rate != RATE:
        x = resample_poly(x, RATE, rate, axis=0)
    if x.shape[1] == 1:
        x = x.repeat(2, axis=1)
    result = adaptive.profile(x, adaptive.bands(x))
    excerpt = folder/"reference.wav"
    sf.write(excerpt,x,RATE,subtype="FLOAT")
    loud, _ = meter(excerpt)
    if not np.isfinite(loud):
        raise ValueError("Referensi terlalu pelan / Reference too quiet")
    return dict(**result, lufs=loud)


def render(spec: Mix, resolve, folder, tick, observe=None):
    active = active_tracks(spec)
    total = len(active)+4
    with ZipFile(folder/"stems.zip","w") as stems:
        def save(i,t,bus):
            if observe:
                observe(t,bus)
            write_stem(stems, folder, f"{i+1:02d}-{t.role}.wav", bus)
        mix = combine(spec, active, resolve, folder, lambda n: tick(n,total), save)
    settings = spec.mastering
    if not settings:
        return finish(mix, spec.lufs, folder, tick, total)
    tick(total-4,total)
    ref = reference_profile(resolve(settings.reference),folder) if settings.reference else None
    mix, info = adaptive.process(mix, settings.preset, ref)
    report = finish(mix, spec.lufs, folder, tick, total, info)
    return dict(**report, mastering=info)


def write_stem(stems, folder, name, bus):
    sf.write(folder/name,bus,RATE,subtype="FLOAT")
    stems.write(folder/name,name)
    (folder/name).unlink()


def normalize(mix, lufs, path, progress, info=None):
    sf.write(path,mix,RATE,subtype="FLOAT")
    loud,peak = meter(path)
    if not np.isfinite([loud,peak]).all():
        raise ValueError("Mix hening. Periksa solo dan mute / Silent mix. Check solo and mute")
    cap = adaptive.CEILING
    # Limit the amount of peak reduction even when the target is unreachable.
    gain = min(lufs-loud, cap-peak+(4 if info is not None else 0))
    mix *= 10**(gain/20)
    if info is not None:
        info["limiter"] = adaptive.limit(mix)
    progress()
    for attempt in range(3):
        sf.write(path,mix,RATE,subtype="PCM_24")
        loud,peak = meter(path)
        if not np.isfinite([loud,peak]).all():
            raise ValueError("Level tidak valid / Invalid master level")
        if info is None or (peak <= cap and (abs(loud-lufs) <= .15 or attempt or peak >= cap-.05)):
            break
        trim = min(lufs-loud, cap-peak-.05)
        mix *= 10**(trim/20)
    else:
        raise ValueError("Turunkan target LUFS / Lower LUFS target")
    return dict(lufs=loud,true_peak=peak,rms=round(float(10*np.log10(np.mean(mix**2))),2),
                limited=loud<lufs-.5,hot_end=bool(np.max(np.abs(mix[-48:]))>.02))


def finish(mix, lufs, folder, tick, total, info=None):
    if info is None:
        tick(total-4,total)
    path = folder/"master.wav"
    report = normalize(mix, lufs, path, lambda: tick(total-3,total), info)
    for i,(ext,args) in enumerate([("mp3",["-b:a","256k"]),("flac",[])]):
        tick(total-2+i,total)
        ffmpeg("-i",path,*args,folder/("master."+ext))
    tick(total,total)
    return report
