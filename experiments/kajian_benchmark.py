"""Run with python -m experiments.kajian_benchmark FILE [--reference FILE]."""
import argparse
import json
import re
import tempfile
from pathlib import Path
from time import perf_counter

import soundfile as sf

from backend.config import checkpoint, configure
from backend.engine import OmniEngine
from backend.kajian import merge
from backend.tiny import Tiny
from backend.transcript_sources import normalize
from backend.transcription import ranges


def wer(reference, actual):
    def tokens(text):
        return re.findall(r'\w+',text.casefold())
    target = tokens(actual)
    source = tokens(reference)
    if not source:
        raise ValueError('Empty reference')
    costs = list(range(len(target)+1))
    for i,a in enumerate(source,1):
        row = [i]
        for j,b in enumerate(target,1):
            row.append(min(costs[j]+1,row[-1]+1,costs[j-1]+(a!=b)))
        costs = row
    return costs[-1]/len(source)


def benchmark(file,reference):
    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp)/'clip.wav'
        with file.open('rb') as source:
            normalize(source,wav)
        for mode in ['tiny-id','mixed','whisper']:
            start = perf_counter()
            text = []
            with sf.SoundFile(wav) as stream:
                duration = stream.frames/stream.samplerate
                if mode=='whisper':
                    engine = OmniEngine(checkpoint())
                    for a,b in ranges(stream,True):
                        stream.seek(a)
                        text.extend(c['text'] for c in engine.segments(stream.read(b-a,dtype='float32'),16000,'auto'))
                else:
                    with Tiny(configure()/'kajian',['id'] if mode=='tiny-id' else ['id','ar','en']) as tiny:
                        for a,b in ranges(stream,True):
                            stream.seek(a)
                            tracks = tiny.listen(stream.read(b-a,dtype='float32'),lambda:None)
                            text.extend(w['text'] for w in merge(tracks,0,round((b-a)/16)))
            elapsed = perf_counter()-start
            print(json.dumps(dict(engine=mode,audio_s=duration,seconds=round(elapsed,3),
                                  wer=wer(reference,' '.join(text)) if reference else None)),flush=True)


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('file',type=Path)
    parser.add_argument('--reference',type=Path)
    args = parser.parse_args()
    benchmark(args.file,args.reference.read_text() if args.reference else None)
