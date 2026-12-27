"""Bounded screening of mono speech. Frame positions use 10 ms units."""
import numpy as np
import soundfile as sf

from ..audio import RATE

FRAME = RATE//100
MAX_WINDOWS = 48


def windows(power):
    i = 0
    while i<len(power):
        if power[i]<.005:
            i += 1
            continue
        stop = min(len(power),i+1000)
        quiet = (power[i:stop]<.005).astype(int)
        # A long break is a stronger boundary than a brief stop inside a word.
        edges = np.diff(np.r_[0,quiet,0])
        pauses = [(a,b) for a,b in zip(np.flatnonzero(edges==1),np.flatnonzero(edges==-1))
                  if b>=300 and b-a>=10]
        strong = next((a for a,b in pauses if b-a>=45),None)
        if strong is not None:
            stop = min(stop,i+max(300,int(strong)+10))
        elif stop<len(power):
            if pauses:
                a,b = min(pauses,key=lambda pair:abs(pair[0]-700))
                stop = i+max(300,int(a)+5)
            else:
                stop = i+800+int(np.argmin(power[i+800:stop]))
        start = max(0,i-10,stop-1000) if i==0 or power[i-1]<.005 else i
        if stop-start>=300 and np.sum(power[i:stop]>=.005)>=150:
            yield start,stop
        i = stop


def shortlist(path,check):
    levels = []
    with sf.SoundFile(path) as stream:
        if stream.samplerate!=RATE or stream.channels!=1:
            raise ValueError("Expected mono 24 kHz")
        for block in stream.blocks(blocksize=RATE*30,dtype="float32"):
            check()
            frames = block[:len(block)//FRAME*FRAME].reshape(-1,FRAME)
            levels.append(np.sqrt(np.mean(frames**2,axis=1)))
    spans = list(windows(np.concatenate(levels)))
    if not spans:
        raise ValueError("Butuh ucapan jelas minimal 3 detik / Need at least 3 s of clear speech")
    # Distribute the expensive speaker probes across the entire recording.
    indices = np.linspace(0,len(spans)-1,min(len(spans),MAX_WINDOWS),dtype=int)
    return [(spans[i][0]*FRAME,spans[i][1]*FRAME) for i in indices]
