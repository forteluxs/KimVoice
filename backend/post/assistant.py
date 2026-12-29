"""Measure rendered tracks, suggest bounded changes and render a separate master."""
import numpy as np
from scipy.signal import resample_poly, welch

from .mixer import active_tracks, combine, normalize, render
from .score import Mastering, MIN_TRIM, MAX_TRIM, RATE


def db(power):
    return round(float(10*np.log10(max(float(power), 1e-12))), 2)


def frame_power(bus):
    return np.mean(bus.reshape(-1, RATE//10, 2)**2, axis=(1, 2))


def measure(bus):
    # 100 ms windows keep pauses out of the balance estimate.
    power = frame_power(bus)
    peak = db(np.max(np.abs(bus))**2)
    active = power[power > max(power.max()/1000, 1e-10)]
    rms = db(active.mean()) if active.size else -120
    start = int(np.argmax(np.convolve(power, np.ones(50), mode="valid")))*(RATE//10)
    excerpt = bus[start:start+5*RATE]
    freq, spectrum = welch(excerpt, RATE, nperseg=2048, axis=0)
    total = max(float(spectrum.sum()), 1e-12)
    low = float(spectrum[freq<200].sum())/total
    high = float(spectrum[freq>5000].sum())/total
    return power, excerpt, dict(rms=rms, peak=peak, crest=round(peak-rms, 2),
                                low=round(low, 3), high=round(high, 3))


def gap_db(energy):
    lead, bed = energy
    overlap = (lead > max(lead.max()/100, 1e-9)) & (bed > max(bed.max()/100, 1e-9))
    if overlap.sum() < 3:
        return None
    return round(db(lead[overlap].sum())-db(bed[overlap].sum()), 2)


def recommend(spec, rows, energy):
    proposal = spec.model_copy(deep=True)
    proposal.mastering = proposal.mastering or Mastering()
    gap = gap_db(energy)
    if gap is None:
        return proposal, None
    target = 5 if any(r["speech"] and r["rms"] > -90 for r in rows) else 2
    # The measured buses already include user effects and ducking. Only change
    # the backing gain so the lead and sidechain detector stay identical.
    if abs(gap-target) > .5:
        adjustment = max(-6, min(6, round((gap-target)*2)/2))
        for row in rows:
            lane = proposal.tracks[row["index"]]
            if row["rms"] > -90 and lane.role == "music":
                lane.gain = max(MIN_TRIM, min(MAX_TRIM, lane.gain+adjustment))
    return proposal, dict(gap=gap, target=target)


def assist(spec, resolve, folder, tick, detect=None):
    active = active_tracks(spec)
    offset = len(active)+2
    total = offset+len(active)+4
    rows = []
    energy = np.zeros((2, spec.seconds*10))

    def observe(i, track, bus):
        power, excerpt, stats = measure(bus)
        labels = []
        if track.role in ("vo", "sing") and stats["rms"] > -90:
            energy[0] += power
            if detect:
                labels = detect(resample_poly(excerpt.mean(axis=1), 1, 3))
        elif track.role == "music":
            energy[1] += power
        speech = track.role == "vo"
        if ("Speech" in labels) != ("Singing" in labels):
            speech = "Speech" in labels
        rows.append(dict(index=i, labels=labels, speech=speech, **stats))

    mix = combine(spec, active, resolve, folder, lambda n: tick(n, total), observe)
    tick(offset-2, total)
    before = normalize(mix, spec.lufs, folder/"before.wav", lambda: tick(offset-1, total))
    del mix
    suggested, balance = recommend(spec, rows, energy)
    measured = np.zeros_like(energy)

    def record(track, bus):
        if track.role != "sfx":
            measured[int(track.role=="music")] += frame_power(bus)

    report = render(suggested, resolve, folder, lambda n, _: tick(offset+n, total), record)
    if balance:
        balance["actual"] = gap_db(measured)
    return dict(**report, before=before, observations=rows, balance=balance,
                suggested=suggested.model_dump(), ai=any(r["labels"] for r in rows))
