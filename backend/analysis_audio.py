"""Local acoustic measurements, independent of the speech provider."""
import numpy as np
import parselmouth as pm
import soundfile as sf


def measure(path):
    return measurements(*sf.read(path))[0]


def measurements(samples,rate):
    size = rate // 100
    if samples.ndim != 1 or len(samples) < size:
        raise ValueError("Expected mono speech")
    frames = samples[:len(samples)//size*size].reshape(-1,size)
    rms = np.sqrt(np.mean(frames**2,axis=1))
    active = rms > max(.002, float(np.percentile(rms,95))*.065)
    points = np.flatnonzero(active)
    pauses = (np.diff(points)-1)*10
    gaps = pauses[pauses>=180].tolist()
    pitch = np.array([])
    if len(samples) >= rate//10:
        pitch = pm.Sound(samples,rate).to_pitch(.01,70,440).selected_array["frequency"]
        pitch = pitch[pitch>0]
    # PCM saved by the adapter is peak-limited to .97. Flat runs indicate
    # possible clipping even after normalization. A loud single sample does not.
    high = abs(samples)>=.9699
    flats = high[1:] & high[:-1] & (np.diff(samples)==0)
    stats = dict(duration=round(len(samples)*1000/rate),speech_ms=int(active.sum())*10,
                pitch=round(float(np.median(pitch)),1) if len(pitch) else None,
                peak=round(float(np.max(abs(samples))),4),
                clipped=int(flats.sum()),
                gaps=gaps, pause=int(np.median(gaps)) if gaps else None)

    return stats,rms,active,pitch


def reference_stats(path, transcript):
    stats = measure(path)
    count = len(transcript.split())
    stats["wpm"] = round(count*60000/stats["duration"]) if count else None
    return stats
