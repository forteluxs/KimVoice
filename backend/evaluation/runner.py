"""Batch comparison of immutable recordings against one common script."""
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
import soundfile as sf

from .alignment import align
from .contracts import VERSION, Experiment, Recognizer
from .acoustic import signal_stats
from .prosody import contour
from .ranking import rank
from ..analysis_audio import measurements
from ..speech import normalize, inverse
from ..transcription import ranges
from .. import inspector


def observe(path,recognizer,check):
    words = []
    with sf.SoundFile(path) as stream:
        rate = stream.samplerate
        for start,end in ranges(stream,True):
            check()
            stream.seek(start)
            x = stream.read(end-start,dtype="float32")
            if abs(x).max()<.001:
                continue
            for chunk in recognizer.word_segments(x,rate,"id"):
                a,b = chunk["timestamp"]
                offset = round(start*1000/rate)
                limit = round(end*1000/rate)
                begin = min(limit,max(offset,offset+round((a or 0)*1000)))
                finish = limit if b is None else min(limit,max(begin,offset+round(b*1000)))
                words.append(dict(text=chunk["text"],start=begin,end=finish))
    return words


class Evaluator:
    def __init__(self,root,recognizer: Recognizer,mos,signature,synthesize=None,phonemes=None,emotion=None):
        self.emotion = emotion
        self.phonemes = phonemes
        self.synthesize = synthesize
        self.root,self.recognizer,self.mos,self.signature = root,recognizer,mos,signature

    def run(self,payload,tick):
        spec = Experiment.model_validate(payload)
        ref = None
        if spec.reference:
            ref = self.signature(*sf.read(self.root/f"{spec.reference}.wav",dtype="float32"))
        with ExitStack() as cleanup:
            result = self.compare(spec,ref,tick,cleanup)
            cleanup.pop_all()
            return result

    def compare(self,spec,ref,tick,cleanup):
        rows = []
        for i,item in enumerate(spec.candidates):
            performance = None
            def check():
                tick(i,len(spec.candidates))
            check()
            if item.provider:
                path,performance = self.synthesize(item.provider,spec.text,check)
                cleanup.callback(path.unlink,missing_ok=True)
            else:
                path = self.root/f"{item.source}.wav"
            observed = observe(path,self.recognizer,check)
            report = align(spec.text,observed)
            samples,rate = sf.read(path,dtype="float32")
            stats,rms,active,pitch = measurements(samples,rate)
            stats.update(signal_stats(samples,rms,active))
            stats.update(contour(samples,rate,spec.text,stats,report["alignment"],pitch))
            check()
            similarity = None if ref is None else round(float(ref@self.signature(samples,rate)),4)
            mos = self.mos(samples,rate)
            if self.emotion:
                report["emotion"] = self.emotion(samples,rate)
            if self.phonemes:
                report.update(self.phonemes(spec.text,samples,rate,check))
            with TemporaryDirectory(dir=self.root) as tmp:
                found = inspector.process(path,Path(tmp),lambda *_:check())
            rows.append(dict(source=path.stem,model=item.model,provider=item.provider,performance=performance,**report,**stats,similarity=similarity,mos=mos,
                             artifacts=found["count"],markers=found["markers"],rate=rate,
                             display=inverse(report["heard"])))
        tick(len(rows),len(rows))
        return dict(version=VERSION,text=spec.text,spoken=normalize(spec.text,{},"id",True),
                    rows=rows,best=min(range(len(rows)),key=lambda n:rank(rows[n])))
