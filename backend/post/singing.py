"""Map the voiced portions of an OmniVoice line to an original monophonic score."""
import numpy as np
import parselmouth as pm
from parselmouth.praat import call
from scipy.signal import resample_poly

from .score import RATE, Song

RETRY = "Vokal tak terdeteksi. Pisahkan suku kata atau ganti suara / Split syllables or change voice"


def syllables(x, count):
    hop = RATE//100
    level = np.std(x[:len(x)//hop*hop].reshape(-1,hop),axis=1)
    active = np.flatnonzero(level > max(.0001, level.max(initial=0)*.045))
    if not len(active) or active[-1]-active[0] < count*6:
        raise ValueError(RETRY)
    start, end = max(0,active[0]-1), min(len(level),active[-1]+3)
    # Locate quiet transitions in voiced time, excluding pauses between words.
    f0 = pm.Sound(x,RATE).to_pitch(.01,65,550)
    voiced = np.rint(f0.xs()[f0.selected_array["frequency"]>0]*100).astype(int)
    if len(voiced)<count*4:
        raise ValueError(RETRY)
    span = len(voiced)/count
    cuts = [start]
    for i in range(1,count):
        center = i*span
        lo,hi = voiced[int(center-.44*span)],voiced[int(center+.44*span)]
        options = np.arange(lo,hi+1)
        cost = level[options]/level.max()+.28*((np.searchsorted(voiced,options)-center)/span)**2
        cuts.append(options[np.argmin(cost)])
    for a,b in zip(cuts,cuts[1:]+[end]):
        yield x[a*hop:b*hop]


def tune(x, size, midi, cents):
    sound = pm.Sound(x, RATE)
    manip = call(sound,"To Manipulation",.005,65,550)
    pitch = call(manip,"Extract pitch tier")
    duration = call(manip,"Extract duration tier")
    count = call(pitch,"Get number of points")
    if count < 3:
        raise ValueError(RETRY)
    a,b = [call(pitch,"Get time from index",i) for i in (1,count)]
    # Stretch vowels preferentially to preserve the attacks of consonants.
    ratio = size/len(x)
    edge = min(1.,ratio)
    middle = edge+(ratio-edge)*sound.duration/(b-a)
    if middle > 12:
        raise ValueError(RETRY)
    for t,factor in [(a-.001,edge),(a,middle),(b,middle),(b+.001,edge)]:
        call(duration,"Add point",t,factor)
    call(pitch,"Remove points between",0,sound.duration)
    for t in np.linspace(a,b,max(3,round(size/RATE*150))):
        elapsed = (t-a)*middle
        bend = cents*.01*min(1.,elapsed*4)*np.sin(2*np.pi*5.2*elapsed)
        call(pitch,"Add point",t,440*2**((midi+bend-69)/12))
    call([pitch,manip],"Replace pitch tier")
    call([duration,manip],"Replace duration tier")
    y = call(manip,"Get resynthesis (overlap-add)").values[0][:size].copy()
    fade = np.linspace(0,1,min(len(y)//2,RATE//100))
    y[:len(fade)] *= fade
    y[-len(fade):] *= fade[::-1]
    return np.pad(y,(0,size-len(y)))


def sing(source, rate, score: Song, check):
    chunks = syllables(resample_poly(source,RATE,rate),len(score.words))
    audio = []
    for note,size in score.frames():
        check()
        audio.append(np.zeros(size) if note.lyric=="-" else
                     tune(next(chunks),size,note.midi,score.vibrato))
    y = np.concatenate(audio)
    return y*(.78/max(.001,np.max(np.abs(y))))
