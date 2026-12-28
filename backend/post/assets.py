"""Local stereo import, tempo estimate and original instrumental loops."""
import numpy as np
import soundfile as sf
from scipy.signal import correlate

from ..media_tools import external
from .score import RATE


def tempo(x):
    if len(x)<RATE*3:
        return None
    env = np.std(x[:len(x)//480*480].reshape(-1,480,2),axis=(1,2))
    onset = np.maximum(np.diff(env),0)
    corr = correlate(onset,onset)[len(onset)-1:]
    lag = 33+np.argmax(corr[33:101])
    if corr[lag]>max(1e-8,.16*corr[0]):
        return round(6000/lag)


def import_audio(file, path):
    external("ffmpeg",file,"-map","0:a:0","-t",601,"-ac",2,"-ar",RATE,
             "-map_metadata",-1,"-c:a","pcm_f32le",path)
    info = sf.info(path)
    if not .05<=info.duration<=600:
        raise ValueError("Audio 0.05–600 s")
    with sf.SoundFile(path) as src:
        for x in src.blocks(blocksize=RATE*10):
            if not np.isfinite(x).all() or np.max(np.abs(x))>16:
                raise ValueError("Level audio tidak valid / Invalid signal")
    return tempo(sf.read(path,frames=RATE*20,dtype="float32")[0])


def instrumental(style, bpm):
    beat = 60/bpm
    bell = style=="spark"
    t = np.arange(round(RATE*(1 if bell else beat*8)))/RATE
    out = np.zeros((len(t),2))
    chords = [(50,57,64),(53,60,65),(48,55,64),(55,62,69)]
    for i in range(1 if bell else 8):
        u = t-i*beat
        v = np.maximum(0,u)
        env = np.minimum(1,v*100)*np.exp(-v*(5 if bell else 2.8))
        for j,note in enumerate((76,83,90) if bell else chords[i//2]):
            wave = np.sin(2*np.pi*440*2**((note-69)/12)*u)
            out += (.08*env*wave)[:,None]*[1.3-j*.3,.7+j*.3]
        if style=="pulse":
            kick = np.sin(2*np.pi*(50*v-2*np.exp(-35*v)))*np.exp(-14*v)
            out += (.23*kick)[:,None]
    out[-480:] *= np.linspace(1,0,480)[:,None]
    return out
