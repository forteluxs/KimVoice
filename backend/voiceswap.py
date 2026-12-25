"""Conversion of a single speaker on the original sample timeline."""
from typing import Protocol

import numpy as np
import soundfile as sf

from .audio import RATE
from . import swap_audio

# Both block and context start on decoder hop boundaries after 24 kHz -> 22.05 kHz.
BLOCK = 245760
CONTEXT = 40960
BLEND = RATE//12


class Converter(Protocol):
    def embedding(self, samples): ...
    def convert(self, samples, source, target): ...
    def similarity(self, a, b) -> float: ...


class Provider(Protocol):
    def available(self) -> bool: ...
    def load(self) -> Converter: ...


def representative(path, tick):
    """Use one energetic window across the whole job, even after long leading silence."""
    best = None
    score = 0
    with sf.SoundFile(path) as stream:
        if stream.channels!=1 or stream.samplerate!=RATE:
            raise ValueError("VoiceSwap requires mono 24 kHz audio")
        for x in stream.blocks(blocksize=BLOCK,dtype="float32"):
            tick()
            energy = float(x@x)
            if len(x)>=RATE//2 and energy>score:
                best = (stream.tell()-len(x),x)
                score = energy
    if best is None or score<.01:
        raise ValueError("Pilih rekaman suara yang jelas / Select a clear speech recording")
    return best


def convert_track(model, path, output, source, target, preserve, tick):
    with sf.SoundFile(path) as stream, sf.SoundFile(output,"w",RATE,1,subtype="FLOAT") as dst:
        tail = None
        total = (len(stream)+BLOCK-1)//BLOCK
        for i,start in enumerate(range(0,len(stream),BLOCK)):
            tick(i,total)
            left = min(start,CONTEXT)
            count = min(BLOCK,len(stream)-start)
            stream.seek(start-left)
            samples = stream.read(left+count+CONTEXT,dtype="float32")
            if np.max(abs(samples))<.0001:
                converted = np.zeros_like(samples)
            else:
                converted = model.convert(samples,source,target)
                if converted.shape!=samples.shape or not np.all(np.isfinite(converted)):
                    raise ValueError("VoiceSwap · Invalid converter output")
                if preserve:
                    converted = swap_audio.follow_pitch(samples,converted)
                converted = swap_audio.dynamics(samples,converted)
            chunk = converted[left:left+count].copy()
            if tail is not None:
                n = min(len(tail),count)
                weight = np.linspace(0,1,n)
                chunk[:n] = tail[:n]*(1-weight)+chunk[:n]*weight
            dst.write(chunk)
            tail = converted[left+count:left+count+BLEND].copy()


def mix_track(vocal, bed, output, tick):
    """Apply a single gain to the sum so that pauses and dynamics stay intact."""
    with sf.SoundFile(vocal) as src, sf.SoundFile(output,"w",RATE,1) as dst:
        if bed and sf.info(bed).frames!=len(src):
            raise ValueError("VoiceSwap · Background duration mismatch")
        def blocks():
            for x in src.blocks(blocksize=BLOCK,dtype="float32"):
                tick()
                if bed:
                    x += sf.read(bed,start=src.tell()-len(x),frames=len(x),dtype="float32")[0]
                yield x
        peak = max(float(abs(x).max()) for x in blocks())
        src.seek(0)
        gain = .94/max(.94,peak)
        for x in blocks():
            dst.write(x*gain)


class VoiceSwap:
    def __init__(self, provider: Provider, separator):
        self.provider = provider
        self.separator = separator

    def run(self, source, reference, output, req, tick):
        stage = output.parent
        bed = None
        if req.isolate:
            vocal = stage/"vocal.wav"
            background = stage/"background.wav"
            self.separator.separate(source,vocal,background,lambda i,n:tick(int(30*i/n),100))
            source = vocal
            if req.keep_background:
                bed = background
        checkpoint = lambda: tick(30,100)
        position, sample = representative(source,checkpoint)
        _, ref = representative(reference,checkpoint)
        model = self.provider.load()
        tick(33,100)
        a,b = model.embedding(sample),model.embedding(ref)
        raw = stage/"converted.wav"
        convert_track(model,source,raw,a,b,req.preserve_pitch,
                      lambda i,n:tick(35+int(50*i/n),100))
        tick(85,100)
        if req.restoration!="off":
            clean = stage/"clean.wav"
            swap_audio.restore(raw,clean,req.restoration)
            raw = clean
        if sf.info(raw).frames!=sf.info(source).frames:
            raise ValueError("VoiceSwap · Duration mismatch")
        result = sf.read(raw,start=position,frames=len(sample),dtype="float32")[0]
        if np.max(abs(result))<.0001:
            raise ValueError("Hasil hening / Silent conversion")
        tick(90,100)
        metrics = dict(before=round(model.similarity(a,b),4),
                       after=round(model.similarity(model.embedding(result),b),4),
                       pitch_error=swap_audio.pitch_distance(sample,result),
                       start_ms=round(position*1000/RATE),length_ms=round(len(sample)*1000/RATE))
        mix_track(raw,bed,output,lambda:tick(95,100))
        return metrics
