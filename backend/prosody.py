"""Pitch and time shaping for speech segments, applied after trimming."""
import numpy as np
import parselmouth as pm
from parselmouth.praat import call

from .narration import CURIOUS


class UnsuitableAudio(ValueError):
    """A short or unvoiced clip must retain its original timing."""


def apply_contour(samples, rate, curve):
    try:
        return reshape(pm.Sound(samples, rate), curve)
    except UnsuitableAudio:
        return samples


def reshape(sound, curve):
    if curve == CURIOUS and sound.duration > 6:
        raise UnsuitableAudio("Question exceeds six seconds")
    if sound.n_channels != 1 or sound.duration < .35:
        raise UnsuitableAudio("Gunakan audio mono minimal 0,35 detik")
    manipulation = call(sound, "To Manipulation", .01, 85, 420)
    pitch = call(manipulation, "Extract pitch tier")
    duration = call(manipulation, "Extract duration tier")
    count = call(pitch, "Get number of points")
    if count < 15:
        raise UnsuitableAudio("Nada suara tidak cukup jelas")
    times = np.array([call(pitch, "Get time from index", i+1) for i in range(count)])
    hz = np.array([call(pitch, "Get value at index", i+1) for i in range(count)])
    positions, shifts, factors = np.array(curve).T
    if curve == CURIOUS:
        # Avoid adding a second strong rise when the speaker already lifted the ending.
        width = min(12,count//3)
        rise = 12*np.log2(np.median(hz[-width:])/np.median(hz[-2*width:-width]))
        shifts = shifts*np.clip(1-max(0,rise)/3,0,1)
    # Keep the contour near the final word on long sentences.
    start = times[0] if curve == CURIOUS else max(times[0], times[-1] - .85)
    anchors = start + positions * (times[-1] - start)
    call(pitch, "Remove points between", 0, sound.duration)
    for time, freq in zip(times, hz * 2**(np.interp(times, anchors, shifts)/12)):
        call(pitch, "Add point", time, freq)
    for time, factor in zip(anchors, factors):
        call(duration, "Add point", time, factor)
    # Return to normal speed in trailing silence.
    if sound.duration - times[-1] > .03:
        call(duration, "Add point", times[-1]+.03, 1)
    call([pitch, manipulation], "Replace pitch tier")
    call([duration, manipulation], "Replace duration tier")
    return call(manipulation, "Get resynthesis (overlap-add)").values[0]
