"""Reproducible local benchmarks. Production files and databases are never opened."""
import argparse
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter, process_time

import psutil
import soundfile as sf

from backend.config import checkpoint
from backend.domain import Project, Scene
from backend.engine import OmniEngine
from backend.jobs import Queue
from backend.service import Production
from backend.store import SQLite


def history(db):
    queue = Queue(db, None)
    for i in range(500):
        db.put("job",str(i),dict(state="done",kind="render",payload={"text":"x"*24000},
                                result=dict(duration=1),progress=1,total=1))
    for label, operation in [("idle",queue.next),("history",db.job_summaries)]:
        samples = []
        for _ in range(12):
            start = perf_counter()
            operation()
            samples.append((perf_counter()-start)*1000)
        print(label, "median ms", round(median(samples),2))


def inference(root, db):
    proc = psutil.Process()
    model = checkpoint()
    service = Production(root,db,OmniEngine(model),model.name)
    scene = Scene(text="Mengapa demikian?")
    project = Project(title="CPU",scenes=[scene],steps=8)
    print("phase,wall_s,process_cpu_percent,rss_mib,audio_s")
    try:
        for phase in ["cold"]+["warm"]*5+["cache"]:
            start,cpu = perf_counter(),process_time()
            wav = service.clip(project,scene,force=phase!="cache")
            elapsed = perf_counter()-start
            print(phase,round(elapsed,5),round((process_time()-cpu)*100/elapsed),
                  round(proc.memory_info().rss/1048576),round(sf.info(wav).duration,3),
                  sep=",",flush=True)
    finally:
        service.engine.release()
    print("RSS after release (MiB)",round(proc.memory_info().rss/1048576))


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode",choices=["db","tts"])
    args = parser.parse_args()
    with TemporaryDirectory() as directory:
        root = Path(directory)
        database = SQLite(root/"benchmark.sqlite3")
        if args.mode=="db":
            history(database)
        else:
            inference(root,database)
