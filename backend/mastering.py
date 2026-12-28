"""Mix background clips onto an immutable narration without changing cue times."""
from contextlib import ExitStack
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from typing import Literal
import numpy as np
from pydantic import Field
import soundfile as sf

from .audio import RATE, ffmpeg
from .domain import Key, Record


class Layer(Record):
    asset: Key
    kind: Literal["music","effect"]
    start: int = Field(ge=0)
    length: int = Field(gt=0)
    gain: float = Field(ge=-60,le=6)
    fade_in: int = Field(ge=0)
    fade_out: int = Field(ge=0)
    loop: bool


class Master(Record):
    voice_gain: float = Field(ge=-24,le=6)
    duck: float = Field(ge=0,le=30)
    layers: list[Layer] = Field(min_length=1,max_length=16)

    def validate_duration(self, duration, assets):
        for layer in self.layers:
            if layer.start+layer.length>duration or layer.fade_in+layer.fade_out>layer.length:
                raise ValueError("Periksa durasi dan fade / Check duration and fades")
            if not layer.loop and layer.length>assets[layer.asset]:
                raise ValueError("Aktifkan ulang atau persingkat klip / Loop or shorten clip")


def frames(ms):
    return ms*RATE//1000


def envelope(voice, previous, rate=RATE):
    """Follow speech in 10 ms windows with faster attack than release."""
    window = rate//100
    padded = np.pad(voice,(0,(-len(voice))%window))
    level = np.sqrt(np.mean(padded.reshape(-1,window)**2,axis=1))
    points = [previous]
    for rms in level:
        target = float(rms>.014)
        previous += (target-previous)*(.35 if target>previous else .035)
        points.append(previous)
    return np.interp(np.arange(len(voice)),np.arange(len(points))*window,points), previous


def read_layer(stream, layer, offset, size):
    stream.seek(offset%len(stream))
    data = stream.read(size)
    if len(data)<size:
        if layer.loop:
            stream.seek(0)
            data = np.concatenate([data,np.resize(stream.read(min(size,len(stream))),size-len(data))])
        else:
            data = np.pad(data,(0,size-len(data)))
    pos = np.arange(offset,offset+size)
    fade = np.ones(size)
    if layer.fade_in:
        fade = np.minimum(fade,pos/frames(layer.fade_in))
    if layer.fade_out:
        fade = np.minimum(fade,(frames(layer.length)-1-pos)/frames(layer.fade_out))
    return data * fade * 10**(layer.gain/20)


def master(source, dest, spec, tick):
    with TemporaryDirectory(dir=dest.parent) as temp, ExitStack() as stack:
        raw = Path(temp)/"mix.wav"
        sources = [stack.enter_context(sf.SoundFile(dest.parent/f"{x.asset}.wav")) for x in spec.layers]
        with sf.SoundFile(source.with_suffix(".wav")) as voice, sf.SoundFile(raw,"w",RATE,1,subtype="FLOAT") as out:
            if voice.samplerate!=RATE or voice.channels!=1:
                raise ValueError("Expected 24 kHz mono narration")
            total = (len(voice)+RATE-1)//RATE
            state, peak = 0, 0
            for n, block in enumerate(voice.blocks(blocksize=RATE)):
                tick(n,total+1)
                sidechain,state = envelope(block,state)
                mix = block*10**(spec.voice_gain/20)
                for layer,stream in zip(spec.layers,sources):
                    start = frames(layer.start)-n*RATE
                    left,right = max(start,0),min(len(block),start+frames(layer.length))
                    if left>=right:
                        continue
                    data = read_layer(stream,layer,left-start,right-left)
                    if layer.kind=="music":
                        data *= 10**(-spec.duck*sidechain[left:right]/20)
                    mix[left:right] += data
                peak = max(peak,float(np.max(abs(mix))))
                out.write(mix)
        tick(total,total+1)
        scale = min(1,.88/max(peak,1e-9))
        ffmpeg("-i",raw,"-af",f"volume={scale}",dest.with_suffix(".wav"))
        ffmpeg("-i",dest.with_suffix(".wav"),"-b:a","160k",dest.with_suffix(".mp3"))
        shutil.copyfile(source.with_suffix(".srt"),dest.with_suffix(".srt"))
        tick(total+1,total+1)
        return scale
