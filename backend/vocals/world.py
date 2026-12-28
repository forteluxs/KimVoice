"""WORLD analysis and synthesis on a 5 ms grid. Audio edits stay in 48 kHz samples."""

import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.signal import find_peaks, resample_poly
from ..post.score import RATE

SR = 24000
HOP = SR // 200


def pitch(x, rate):
    import pyworld as pw

    f, t = pw.dio(x, rate, f0_floor=65, f0_ceil=1000, frame_period=5)
    return pw.stonemask(x, f, t, rate), t


def boundaries(x, f, count):
    energy = np.pad(x, (0, len(f) * HOP - len(x))).reshape(-1, HOP)
    rms = gaussian_filter1d(np.sqrt(np.mean(energy**2, axis=1)), 1.3)
    activity = np.flatnonzero(rms > max(0.0001, rms.max() * 0.035))
    if len(activity) < count * 5 or np.count_nonzero(f) < count * 3:
        raise ValueError("Vokal tidak jelas / Use clearer isolated vocals")
    start, end = max(0, activity[0] - 6), min(len(f), activity[-1] + 7)
    level = np.log1p(100 * rms / rms.max()) * gaussian_filter1d((f > 0).astype(float), 1.5)
    peaks, props = find_peaks(level, distance=10, prominence=0.03)
    if len(peaks) < count:
        raise ValueError(
            "Suku kata kurang jelas. Coba frasa pendek / Separate syllables or shorten phrase"
        )
    peaks = np.sort(peaks[np.argsort(props["prominences"])[-count:]])
    cuts = [start]
    for a, b in zip(peaks, peaks[1:]):
        region = rms[a + 2 : b - 1]
        cuts.append(a + 2 + int(np.argmin(region)))
    cuts.append(end)
    return list(map(int, cuts))


def analyze(samples, rate, count):
    import pyworld as pw

    x = np.ascontiguousarray(resample_poly(samples, SR, rate), dtype=np.float64)
    if len(x) < SR // 10 or not np.all(np.isfinite(x)):
        raise ValueError("Audio tidak valid / Invalid audio")
    f, t = pitch(x, SR)
    cuts = boundaries(x, f, count)
    sp = pw.cheaptrick(x, f, t, SR)
    ap = pw.d4c(x, f, t, SR, threshold=0.5)
    return [(f[a:b], sp[a:b], ap[a:b], a * 5, b * 5) for a, b in zip(cuts, cuts[1:])]


def render(unit, length, midi, vibrato, settings):
    import pyworld as pw

    f, sp, ap, _, _ = unit
    voiced = np.flatnonzero(f)
    if len(voiced) < 3:
        raise ValueError("Nada tak terdeteksi / Retry with clearer vowels")
    size = int(np.ceil(length / (2 * HOP))) + 1
    # Stretch the vowel nucleus, keeping initial and final consonants short.
    runs = np.split(voiced, np.flatnonzero(np.diff(voiced) > 1) + 1)
    nucleus = max(runs, key=len)
    a, b = nucleus[[0, -1]]
    left, right = min(a + 1, size // 4), min(len(f) - b, size // 4)
    pos = np.interp(np.arange(size), [0, left, size - 1 - right, size - 1], [0, a, b, len(f) - 1])
    lo = np.floor(pos).astype(int)
    w = (pos - lo)[:, None]

    def warp(matrix):
        return matrix[lo] * (1 - w) + matrix[np.minimum(lo + 1, len(f) - 1)] * w

    base = f[np.rint(pos).astype(int)]
    target = 440 * 2 ** ((midi - 69) / 12)
    seconds = np.arange(size) / 200
    attack, depth, gain = {
        "clear": (0.04, 10, 0.16),
        "soft": (0.09, 30, 0.125),
        "bold": (0.025, 50, 0.19),
    }[settings.expression]
    cents = vibrato * np.sin(2 * np.pi * 5.2 * seconds) * np.clip((seconds - 0.06) / 0.16, 0, 1)
    cents -= depth * np.maximum(0, 1 - seconds / attack)
    curve = (
        target * (np.maximum(base, 1) / target) ** (1 - settings.correction / 100) * 2 ** (cents / 1200)
    )
    y = pw.synthesize(np.where(base > 0, curve, 0.0), warp(sp), warp(ap), SR, frame_period=5)
    y = resample_poly(y, 2, 1)[:length]
    y *= np.minimum(1, np.arange(length) / (attack * RATE)) * np.minimum(
        1, np.arange(length)[::-1] / (0.026 * RATE)
    )
    if not np.all(np.isfinite(y)) or np.max(abs(y)) < 1e-6:
        raise ValueError("Vokal kosong / Empty vocal")
    return y * min(gain / np.sqrt(np.mean(y * y)), 0.88 / np.max(abs(y)))


def measure(y, midi):
    f, _ = pitch(np.ascontiguousarray(y, dtype=np.float64), RATE)
    voiced = f[f > 0]
    cents = 1200 * np.log2(voiced / 440) - 100 * (midi - 69)
    return dict(
        cents=round(float(np.median(cents)), 1) if len(voiced) else None,
        voiced=round(100 * len(voiced) / len(f), 1),
    )
