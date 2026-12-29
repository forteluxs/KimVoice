"""Offline, sample-aligned cleanup of a solo take."""
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import soundfile as sf
from pydantic import Field, model_validator
from scipy.ndimage import gaussian_filter1d, uniform_filter1d
from scipy.signal import butter, sosfiltfilt

from ..audio import DECLICK, ffmpeg
from ..post.score import RATE
from .production import Source
from .service import read_track


class Enhance(Source):
    denoise: int = Field(default=0, ge=0, le=100, strict=True)
    declick: bool = Field(default=False, strict=True)
    deess: int = Field(default=0, ge=0, le=12, strict=True)
    breath: int = Field(default=0, ge=0, le=12, strict=True)
    presence: int = Field(default=0, ge=-4, le=4, strict=True)

    @model_validator(mode="after")
    def has_effect(self):
        if not any((self.denoise, self.declick, self.deess, self.breath, self.presence)):
            raise ValueError("Pilih minimal satu efek / Enable at least one effect")
        return self


def clean(source, data, spec, folder, model, tick):
    if spec.declick:
        source_out = folder/"click.wav"
        ffmpeg("-i", source, "-af", DECLICK, "-c:a", "pcm_f32le", source_out)
        data, _ = sf.read(source_out, dtype="float32", always_2d=True)
        source = source_out
    tick(1, 5)
    if spec.denoise:
        if not model.is_file():
            raise ValueError("RNNoise · bash setup-enhance.sh")
        # Avoid inserting arbitrary configured path characters into an FFmpeg filter.
        with TemporaryDirectory(dir="/tmp") as tmp:
            alias = Path(tmp)/"model.rnnn"
            alias.symlink_to(model.resolve())
            # arnndn adds one 10 ms frame. Flush the tail before aligning wet and dry.
            delay = RATE//100
            out = folder/"noise.wav"
            try:
                ffmpeg("-i", source, "-af", f"apad=pad_len={delay*2},arnndn=m={alias}",
                       "-c:a", "pcm_f32le", out)
            except ValueError as exc:
                raise ValueError("Periksa model dan filter FFmpeg / Check RNNoise model and FFmpeg arnndn") from exc
        wet, _ = sf.read(out, start=delay, frames=len(data), dtype="float32", always_2d=True)
        if wet.shape != data.shape:
            raise ValueError("RNNoise · Invalid length")
        data += (wet-data)*(spec.denoise/100)
    return data


def band(data, freq, kind):
    sos = butter(2, freq, btype=kind, fs=RATE, output="sos")
    return sosfiltfilt(sos, data, axis=0).astype("float32")


def envelope(data):
    # Link stereo gain at 10 ms intervals, including an incomplete final frame.
    frame = RATE//100
    power = np.mean(data*data, axis=1)
    power = np.pad(power, (0, -len(power)%frame), mode="edge")
    return np.sqrt(power.reshape(-1, frame).mean(axis=1))


def attenuation(db, length):
    frame = RATE//100
    centers = (np.arange(len(db))+.5)*frame
    curve = np.interp(np.arange(length), centers, gaussian_filter1d(db, 1))
    return (10**(-curve/20)).astype("float32")[:, None]


def shape(data, spec):
    if spec.deess or spec.breath:
        high = band(data, 4800, "highpass")
        level = envelope(data)
        ratio = envelope(high)/np.maximum(level, 1e-6)
        relative = 20*np.log10(np.maximum(level, 1e-7)/max(np.percentile(level, 95), 1e-6))
        if spec.deess:
            hiss = np.clip((ratio-.24)/.46, 0, 1)*np.clip((relative+45)/15, 0, 1)
            data += high*(attenuation(spec.deess*hiss, len(data))-1)
        if spec.breath:
            # Favor sustained, quiet, airy regions over brief fricatives.
            airy = np.clip((ratio-.16)/.4, 0, 1)*np.clip((-relative-14)/12, 0, 1)
            sustained = np.clip((uniform_filter1d(airy, 12)-.45)/.45, 0, 1)
            data *= attenuation(spec.breath*airy*sustained, len(data))
    if spec.presence:
        data += band(data, [1800, 4400], "bandpass")*(10**(spec.presence/20)-1)
    return data


def process(studio, model, payload, tick):
    spec = Enhance(**payload)
    source = studio.source(spec.asset)
    tick(0, 5)
    data, rate = read_track(source)
    shape_in = data.shape
    with TemporaryDirectory(dir=studio.root) as tmp:
        folder = Path(tmp)
        data = clean(source, data, spec, folder, model, tick)
        tick(2, 5)
        data = shape(data, spec)
        tick(3, 5)
        peak = float(np.abs(data).max())
        if data.shape != shape_in or not np.isfinite(peak) or peak < .0001:
            raise ValueError("Periksa vokal dan kurangi efek / Check vocal and reduce effects")
        data *= .98/max(.98, peak)
        out = folder/"enhanced.wav"
        sf.write(out, data, rate, subtype="FLOAT")
        tick(4, 5)
        return studio.save(out, "Enhanced · "+spec.asset[:8], None, backing=studio.backing(spec.asset))
