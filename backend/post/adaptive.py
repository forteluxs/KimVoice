"""Offline stereo mastering. Filters operate on copies of the summed bus only."""
from dataclasses import dataclass

import numpy as np
from scipy.ndimage import maximum_filter1d, uniform_filter1d
from scipy.signal import butter, resample_poly, sosfiltfilt

from .score import RATE

FRAME = RATE//100  # 10 ms
CEILING = -1.6


@dataclass(frozen=True)
class Style:
    tone: tuple[float, float, float]
    compression: float
    preserve: float
    width: float


STYLES = {
    "Natural": Style((0, 0, 0), .20, .85, 1),
    "Warm": Style((.8, 0, -.7), .27, .72, .98),
    "Punchy": Style((.6, -.2, .4), .35, 1, 1.06),
    "Commercial": Style((.2, .45, .6), .45, .55, 1.04),
}


def bands(x):
    # Residual crossovers sum to the exact input at unity, without phase rotation.
    def lowpass(hz):
        return sosfiltfilt(butter(2, hz, fs=RATE, output="sos"), x, axis=0).astype("float32")
    bass = lowpass(180)
    body = lowpass(4500)
    return bass, body-bass, x-body


def level(power):
    return 10*np.log10(np.maximum(power, 1e-15))


def profile(x, parts):
    power = np.mean(x**2)
    if not np.isfinite(power) or power < 1e-10:
        raise ValueError("Audio hening atau rusak / Silent or invalid audio")
    side = (x[:, 0]-x[:, 1])*.5
    return dict(tone=[round(float(level(np.mean(y**2)/power)), 2) for y in parts],
                width=round(float(level(np.mean(side**2)/power)), 2),
                crest=round(float(level(np.max(np.abs(x))**2/power)), 2))


def frame_power(x):
    return np.mean(x.reshape(-1, FRAME, 2)**2, axis=(1, 2))


def curve(values, size, step):
    # Limit interpolation scratch space on a 60-second stereo timeline.
    for i in range(0, size, RATE):
        end = min(i+RATE, size)
        yield slice(i, end), np.interp(np.arange(i, end), np.arange(len(values))*step+step/2, values)


def process(x, preset, reference=None):
    style = STYLES[preset]
    parts = bands(x)
    source = profile(x, parts)
    tone = np.array(style.tone, dtype=float)
    width = style.width
    depth = style.compression
    if reference:
        tone += np.clip((np.array(reference["tone"])-source["tone"])*.4, -2, 2)
        width *= 10**(np.clip((reference["width"]-source["width"])*.3, -1, 1)/20)
        depth = np.clip(depth+.035*(source["crest"]-reference["crest"]), .08, .5)

    full = frame_power(x)
    active = full > full.max()*1e-4
    onset = np.clip((level(full)-level(np.r_[full[0], full[:-1]])-2)/8, 0, 1)
    output = np.zeros_like(x)
    reductions = []
    for i, part in enumerate(parts):
        power = frame_power(part)
        db = level(power)
        threshold = np.percentile(db[active], 70)
        excess = np.maximum(0, db-threshold)
        # Reduce unusually bass-heavy or bright frames relative to this mix.
        share = db-level(full)
        eq = np.clip((share-np.median(share[active])-4)*.35, 0, 1.5) if i!=1 else 0
        reduction = np.minimum(3, excess*depth+eq)*active
        reduction = uniform_filter1d(reduction, 9)*(1-style.preserve*onset)
        reductions.append(round(float(reduction.max()), 2))
        for section, gain in curve(10**((tone[i]-reduction)/20), len(x), FRAME):
            output[section] += part[section]*gain[:, None]

    # Linked band gains and symmetric side scaling preserve the mono sum.
    side = (output[:, 0]-output[:, 1])*(width-1)*.5
    output[:, 0] += side
    output[:, 1] -= side
    return output, dict(preset=preset, tone=tone.round(2).tolist(), reduction=reductions,
                        width=round(float(width), 3), reference=reference)


def limit(x):
    """4x intersample detector with 3 ms lookahead and linked gain at 48 kHz."""
    step = RATE//1000
    peaks = []
    for start in range(0, len(x), RATE):
        end = min(start+RATE, len(x))
        left = max(0, start-32)
        up = resample_poly(x[left:end+32], 4, 1, axis=0)
        block = up[4*(start-left):4*(end-left)]
        peaks.append(np.abs(block).reshape(-1, step*4, 2).max(axis=(1, 2)))
    detector = level(np.concatenate(peaks)**2)
    # Resamplers differ at hard cuts. Reserve edge headroom for the final meter.
    detector[[0,-1]] += .65
    required = np.maximum(0, detector-CEILING+.1)
    held = maximum_filter1d(required, 7)
    # A linear dB release of 6 dB per 100 ms avoids restoring gain between cycles.
    ramp = np.arange(len(held))*.06
    smooth = uniform_filter1d(np.maximum.accumulate(held+ramp)-ramp, 5)
    for section, gain in curve(10**(-smooth/20), len(x), step):
        x[section] *= gain[:, None]
    return round(float(smooth.max()), 2)
