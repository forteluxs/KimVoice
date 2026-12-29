"""Persistent FIFO. A single owner accesses the CPU model at a time."""
from datetime import datetime, timezone
from threading import Event, RLock, Thread
import logging
import traceback
from pathlib import Path
from time import monotonic
from typing import Protocol

from .domain import uid
from .publication import publication_scope


class JobStore(Protocol):
    def get(self, kind, key) -> dict: ...
    def put(self, kind, key, body, revision=None) -> int: ...
    def job_summaries(self) -> list[dict]: ...
    def queued_ids(self, limit=-1) -> list[str]: ...


CANCELLABLE_RESULTS = frozenset({
    "render", "transcript", "analysis", "evaluation", "clone_scan",
    "sing", "vocal", "vocal_review", "post_mix", "post_assist", "music", "music_swap", "pitch", "pitch_master", "pitch_split", "pitch_enhance",
})


class Cancelled(Exception):
    pass


class Queue:
    def __init__(self, repo: JobStore, execute, on_terminal=None):
        self.on_terminal = on_terminal
        self.repo, self.execute = repo, execute
        self.lock, self.wake, self.stop = RLock(), Event(), Event()
        self.thread = Thread(target=self.run,daemon=True)
        self.version = 0
        self.publishing = None

    def start(self):
        for job in self.repo.job_summaries():
            if job["state"] in ("running","stopping"):
                self.interrupt(self.repo.get("job",job["id"]))
        self.thread.start()

    def interrupt(self, job):
        # Renders reuse clips and transcripts resume from completed speech blocks.
        if job["state"] == "stopping":
            self.update(job["id"], state="cancelled")
        elif job["kind"]=="transcript" or (job["kind"]=="render" and not job["payload"].get("force")):
            self.update(job["id"], state="queued", progress=0)
        else:
            self.update(job["id"], state="failed", error="Terhenti, coba lagi / Interrupted, retry")

    def request_stop(self):
        self.stop.set()
        self.wake.set()

    def close(self):
        self.request_stop()
        self.thread.join()

    def submit(self, kind, title, payload, key=None):
        key = key or uid()
        with self.lock:
            context = {}
            if kind=="vocal_review":
                context = dict(parent=payload["asset"])
            if kind=="analysis":
                context = dict(parent=payload["parent"],edition=payload["revision"],
                               action=payload["action"],language=payload["language"])
            self.repo.put("job",key,dict(kind=kind,title=title,payload=payload,**context,
                created=datetime.now(timezone.utc).isoformat(),state="queued",progress=0,total=1))
            self.version += 1
            self.wake.set()
        return key

    def update(self, key, **changes):
        with self.lock:
            job = self.repo.get("job",key)
            # A render may finish encoding after its last cancellation checkpoint.
            if (job["kind"] in CANCELLABLE_RESULTS and job["state"]=="stopping"
                    and changes.get("state") in ("done","failed")):
                changes = {"state":"cancelled"}
            if changes.get("state") == "done":
                changes["progress"] = changes.get("total", job["total"])
            revision = job.pop("revision")
            del job["id"]
            self.repo.put("job",key,job|changes,revision)
            if self.on_terminal and changes.get("state") in ("done","failed","cancelled"):
                self.on_terminal(dict(event_id=uid(),job_id=key,kind=job["kind"],status=changes["state"]))
            self.version += 1

    def begin_publication(self, key):
        # Serialize the decision with cancel(), without holding the queue lock
        # across file writes or SQLite operations in the publisher.
        with self.lock:
            if self.repo.get("job", key)["state"] == "stopping" or self.stop.is_set():
                raise Cancelled()
            self.publishing = key

    def cancel(self, key):
        with self.lock:
            state = self.repo.get("job",key)["state"]
            if key != self.publishing and state in ("queued","running"):
                self.update(key,state="cancelled" if state=="queued" else "stopping")

    def tick(self, key, completed, total):
        with self.lock:
            job = self.repo.get("job",key)
            if job["state"]=="stopping" or self.stop.is_set():
                raise Cancelled()
            if job.get("progress")!=completed or job.get("total")!=total:
                self.update(key,progress=completed,total=total)

    def next(self):
        with self.lock:
            if self.stop.is_set():
                return None
            for key in self.repo.queued_ids(limit=1):
                self.update(key,state="running")
                return self.repo.get("job",key)
            self.wake.clear()

    def run(self):
        while not self.stop.is_set():
            job = self.next()
            if not job:
                if not self.stop.is_set():
                    self.wake.wait()
                continue
            key = job["id"]
            start = monotonic()
            try:
                with publication_scope(lambda: self.begin_publication(key)):
                    result = self.execute(job["kind"],key,job["payload"],lambda n,t:self.tick(key,n,t))
                self.update(key,state="done",result=result,elapsed_ms=round(1000*(monotonic()-start)))
            except Cancelled:
                with self.lock:
                    self.interrupt(self.repo.get("job", key))
            except Exception as e:
                # Model and validator exceptions can contain the entire private input.
                frames = traceback.extract_tb(e.__traceback__)
                origin = frames[-1]
                name = type(e).__name__
                logging.error("KimVoice job %s failed (%s, %s:%s)",key,name,origin.name,origin.lineno)
                message = f"{name} · Periksa input dan model / Check inputs and model setup, then retry"
                if type(e) is ValueError and Path(origin.filename).is_relative_to(Path(__file__).parent):
                    message = str(e)[:500]
                self.update(key,state="failed",error=message)
            finally:
                with self.lock:
                    self.publishing = None
