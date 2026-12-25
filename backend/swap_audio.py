"""Signal processing for VoiceSwap, using mono floats at KimVoice's working rate."""
import numpy as np
import parselmouth as pm
from parselmouth.praat import call
from scipy.ndimage import uniform_filter1d

from .audio import RATE, ffmpeg


def pitch_frames(samples):
    pitch = pm.Sound(samples,RATE).to_pitch(.01,65,500)
    return pitch.xs(),pitch.selected_array["frequency"]


def follow_pitch(source, converted):
    # Keep the converted speaker's unvoiced consonants and original time axis.
    times,hz = pitch_frames(source)
    voiced = hz>0
    if voiced.sum()<8:
        return converted
    obj = call(pm.Sound(converted,RATE),"To Manipulation",.01,65,500)
    tier = call(obj,"Extract pitch tier")
    count = call(tier,"Get number of points")
    if count<8:
        return converted
    points = []
    for i in range(1,count+1):
        t = call(tier,"Get time from index",i)
        j = int(np.clip(round((t-times[0])/.01),0,len(times)-1))
        points.append((t,float(hz[j]) if voiced[j] else call(tier,"Get value at index",i)))
    call(tier,"Remove points between",0,len(converted)/RATE)
    for t,value in points:
        call(tier,"Add point",t,value)
    call([tier,obj],"Replace pitch tier")
    y = call(obj,"Get resynthesis (overlap-add)").values[0]
    return y[:len(source)]


def envelope(x):
    # Smooth across phonemes so gain changes do not track individual cycles.
    power = uniform_filter1d(np.square(x,dtype=np.float64),size=RATE//12)
    return np.sqrt(np.maximum(power,0))


def dynamics(source, converted):
    a,b = envelope(source),envelope(converted)
    gain = np.clip(a/(b+.0001),.35,3)
    gate = np.clip(a/.001,0,1)
    return converted*uniform_filter1d(gain*gate,size=RATE//40)


def pitch_distance(source, output):
    _,a = pitch_frames(source)
    _,b = pitch_frames(output)
    valid = (a>0)&(b>0)
    if valid.sum()<8:
        return None
    return round(float(np.median(np.abs(12*np.log2(a[valid]/b[valid])))),2)


def restore(source, output, mode):
    filters = "adeclick=t=6:m=s"
    if mode=="soft":
        filters += ",highshelf=f=5800:g=-5,lowpass=f=8900"
    ffmpeg("-i",source,"-af",filters,"-c:a","pcm_f32le",output)
