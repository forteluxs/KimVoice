"""Offline listening test on a short, isolated question."""
import argparse
from pathlib import Path

import numpy as np
import parselmouth as pm
from backend.prosody import CURIOUS, reshape

from backend.audio import RATE, ffmpeg, save

# Relative position within voiced speech, pitch shift (semitones), local stretch.
CURVES = {
    "01-santai": [(0,0,1), (.5,0,1), (1,0,1.28)],
    "02-hangat": [(0,0,1), (.45,0,1), (.73,1.8,1.17), (.90,-1,1.3), (1,-2,1.35)],
    "03-reflektif": [(0,0,1), (.35,-.5,1), (.72,2.5,1.22), (.9,-1,1.35), (1,-4,1.42)],
    "04-penasaran": CURIOUS,
    "05-mengalun": [(0,0,1), (.28,1,1), (.53,-.5,1.16), (.79,2,1.37), (.91,0,1.48), (1,-1.5,1.48)],
}


def render(source, output):
    sound = pm.Sound(str(source))
    if sound.sampling_frequency != RATE:
        raise ValueError(f"Gunakan WAV {RATE} Hz")
    output.mkdir(parents=True, exist_ok=False)
    clips = []
    for name, curve in CURVES.items():
        samples = reshape(sound, curve)
        path = output / name
        save(path.with_suffix(".wav"), samples, RATE)
        ffmpeg("-i", path.with_suffix(".wav"), "-b:a", "160k", path.with_suffix(".mp3"))
        clips.append(samples)
    pause = np.zeros(round(RATE*.8))
    combined = np.concatenate([x for clip in clips for x in (pause, clip)][1:])
    save(output/"compare.wav", combined, RATE)
    ffmpeg("-i", output/"compare.wav", "-b:a", "160k", output/"compare.mp3")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    render(args.source, args.output)
