"""Offline audio inspection and sample-local repairs. Intervals are half-open."""
from contextlib import nullcontext

import numpy as np
import soundfile as sf

from .audio import RATE
from .swap_audio import restore

FRAME = RATE//100
BLOCK = RATE*10
LIMIT = 300


def spans(mask, gap=1):
    indices = np.flatnonzero(mask)
    if indices.size:
        for group in np.split(indices,np.flatnonzero(np.diff(indices)>gap)+1):
            yield int(group[0]),int(group[-1])+1


def events(samples, clean):
    # Require a substantial difference from the predictor, not merely a loud peak.
    delta = abs(samples-clean)
    for start,end in spans(delta>.02,RATE//25):
        runs = sum(1 for _ in spans(delta[start:end]>.01))
        yield ("crackle" if runs>=3 else "click",max(0,start-24),min(len(samples),end+24),True)
    flat = (abs(samples[:-1])>=.9699)&(samples[:-1]==samples[1:])
    for start,end in spans(flat):
        if end-start>=2:
            yield ("clip",start,end+1,False)
    # Mark quiet, treble-heavy bursts for listening only. Fricatives can look similar.
    frames = samples[:len(samples)//FRAME*FRAME].reshape(-1,FRAME)
    if not len(frames):
        return
    power = np.mean(frames**2,axis=1)
    energy = abs(np.fft.rfft(frames*np.hanning(FRAME)))**2
    high = energy[:,75:].sum(axis=1)
    noisy = (power>.000004)&(power<.0009)&(high>.45*energy.sum(axis=1))
    for start,end in spans(noisy,2):
        if end-start>=5:
            yield ("hiss",start*FRAME,end*FRAME,False)


def predict(samples, stage):
    raw, filtered = stage/"inspect.wav",stage/"filtered.wav"
    sf.write(raw,samples,RATE,subtype="FLOAT")
    restore(raw,filtered,"click")
    result = sf.read(filtered,dtype="float32")[0]
    if len(result)!=len(samples) or not np.isfinite(result).all():
        raise ValueError("Inspector · Invalid filter output")
    return result


def repair(samples, prediction, mask, stage):
    # One residual pass, restricted to the original windows. Reject additional
    # smoothing unless an impulse remains and local curvature energy falls.
    original = samples.copy()
    changes = mask & (abs(prediction-samples)>1/32768)
    samples[changes] = np.clip(prediction[changes],-.969,.969)
    second = predict(samples,stage)
    for start,end in spans(mask):
        a,b = max(0,start-2),min(len(samples),end+2)
        candidate = samples[a:b].copy()
        new = mask[a:b] & (abs(second[a:b]-candidate)>1/32768)
        if not np.any(new & (abs(second[a:b]-candidate)>.02)):
            continue
        candidate[new] = np.clip(second[a:b][new],-.969,.969)
        if np.linalg.norm(np.diff(candidate,2))<np.linalg.norm(np.diff(samples[a:b],2)):
            samples[a:b] = candidate
    return int(np.count_nonzero(samples!=original))


def process(source, stage, tick, output=None, selection=None):
    """Repeat detection on immutable input so clients can never supply arbitrary edits."""
    markers, peaks = [],[]
    count = changed = 0
    applied = set()
    destination = sf.SoundFile(output,"w",RATE,1,subtype=sf.info(source).subtype) if output else nullcontext()
    with destination as dst, sf.SoundFile(source) as src:
        if src.channels!=1 or src.samplerate!=RATE:
            raise ValueError("Expected mono 24 kHz")
        total = len(src)
        width = next((n for n in (120,240,480,1200,2400,4800,12000) if total<=2000*n),12000)
        for offset in range(0,total,BLOCK):
            tick(offset,total)
            left = max(0,offset-RATE//4)
            right = min(total,offset+BLOCK+RATE//4)
            src.seek(left)
            x = src.read(right-left,dtype="float32")
            y = predict(x,stage)
            lo,hi = offset-left,min(len(x),offset-left+BLOCK)
            block = x[lo:hi]
            # A compact amplitude overview, at most 2000 bins for a 10-minute asset.
            peaks.extend(np.maximum.reduceat(abs(block),np.arange(0,len(block),width)).tolist())
            mask = np.zeros(len(x),dtype=bool)
            for kind,start,end,can_fix in sorted(events(block,y[lo:hi]),key=lambda event:event[1]):
                count += 1
                if len(markers)>=LIMIT:
                    continue
                markers.append(dict(kind=kind,start=start+offset,end=end+offset,fixable=can_fix))
                if output and can_fix and (selection is None or start+offset in selection):
                    applied.add(start+offset)
                    mask[lo+start:lo+end] = True
            if mask.any():
                changed += repair(x,y,mask,stage)
            if dst is not None:
                dst.write(block)
        tick(total,total)
    if output and selection is not None and applied!=set(selection):
        raise ValueError("Pindai ulang / Rescan before repair")
    if output and not changed:
        raise ValueError("Tidak ada klik yang bisa diperbaiki / No repairable clicks")
    return dict(markers=markers,count=count,peaks=[round(float(p),4) for p in peaks],
                frames=total,rate=RATE,changed=changed)
