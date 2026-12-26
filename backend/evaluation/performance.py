"""Measure time to the first playable sentence and aggregate generation speed."""
from time import perf_counter
from ..segmentation import sentences
import soundfile as sf
from .. import audio
from ..domain import Project,Scene,uid


def timing(events,rate):
    ready = events[0][0]
    stall = 0
    frames = 0
    for elapsed,count in events:
        stall += max(0,elapsed-ready)
        ready = max(ready,elapsed)+count/rate
        frames += count
    return dict(ttfa_ms=round(events[0][0]*1000),elapsed_ms=round(events[-1][0]*1000),
                rtf=round(events[-1][0]*rate/frames,3),stalls_ms=round(stall*1000),
                chunks=len(events))


class Benchmark:
    def __init__(self,root,provider):
        self.root,self.provider = root,provider

    def __call__(self,provider,text,check):
        project = Project(title="EvalKit",provider=provider,natural=True,
                          scenes=[Scene(text=s) for s in sentences(text)])
        engine,version = self.provider(project)
        events = []
        path = self.root/f"{uid()}.wav"
        start = perf_counter()
        try:
            with sf.SoundFile(path,"w",audio.RATE,1) as output:
                for scene in project.scenes:
                    check()
                    request = project.speech(scene)
                    options = {}
                    if provider!="laras":
                        request["seed"] = 42
                    if provider=="voxcpm2":
                        options["check"] = check
                    samples,rate = engine.synthesize(request,None,None,**options)
                    samples = audio.prepare(samples,rate)
                    output.write(samples)
                    output.flush()
                    events.append((perf_counter()-start,len(samples)))
            return path,dict(**timing(events,audio.RATE),version=version if isinstance(version,str) else version[-1])
        except Exception:
            path.unlink(missing_ok=True)
            raise
