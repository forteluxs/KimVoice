"""Revisioned transcript copies and queued analysis of saved text."""
from typing import Literal, Protocol
from pydantic import Field

from .captions import Cue
from .domain import Record, Text, Key
from .transcription import summarize
from .transcript_insights import insights


class Line(Record):
    text: Text
    speaker: str = Field(default="",max_length=60,pattern=r"^[^\x00-\x1f]*$")


class Edit(Record):
    revision: int = Field(ge=0)
    lines: list[Line] = Field(min_length=1,max_length=50000)


class Analysis(Record):
    revision: int = Field(ge=0)
    action: Literal["speakers","summary","translate","article","caption","voiceover","chat","describe"]
    question: str = Field("",max_length=500)
    recording: Key|None = None
    previous: Key|None = None
    speak: bool = False
    language: Literal["id","en"] = "id"
    speakers: int = Field(default=0,ge=0,le=12)


class Repository(Protocol):
    def get(self,kind,key) -> dict: ...
    def put(self,kind,key,body,revision=None) -> int: ...


def timed_cues(doc):
    return [Cue(start=c["start"],end=c["end"],text=c["text"]) for c in doc["cues"]]


class Review:
    def __init__(self,db: Repository,root,identify,writer,chat=None):
        self.chat = chat
        self.db,self.root,self.identify,self.writer = db,root,identify,writer

    def original(self,key):
        job = self.db.get("job",key)
        if job["kind"]!="transcript" or job["state"]!="done":
            raise ValueError("Transcript unavailable")
        return job

    def load(self,key):
        job = self.original(key)
        rows = job["result"]["cues"]
        try:
            saved = self.db.get("review",key)
            rows = [row|edit for row,edit in zip(rows,saved["lines"],strict=True)]
            revision = saved["revision"]
        except KeyError:
            revision = 0
        return dict(revision=revision,cues=rows,source=job["payload"]["source"],language=job["payload"].get("language","auto"))

    def save(self,key,edit):
        if len(edit.lines)!=len(self.original(key)["result"]["cues"]):
            raise ValueError("Jumlah segmen berubah / Segment count changed")
        return self.db.put("review",key,edit.model_dump(include={"lines"}),edit.revision or None)

    def read(self,key):
        doc = self.load(key)
        cues = timed_cues(doc)
        return dict(**doc,summary=summarize(cues),**insights(cues))

    def run(self,spec,tick):
        doc = self.load(spec["parent"])
        if spec["revision"]!=doc["revision"]:
            raise ValueError("Versi berubah, jalankan lagi / Transcript changed, run again")
        cues = timed_cues(doc)
        if spec["action"] in ("chat","describe"):
            previous = ""
            if spec.get("previous"):
                job = self.db.get("job",spec["previous"])
                if (job["kind"]!="analysis" or job["state"]!="done" or job["payload"]["parent"]!=spec["parent"]
                    or job["payload"]["revision"]!=spec["revision"] or job["payload"]["action"]!="chat"):
                    raise ValueError("Pilih percakapan versi ini / Select a chat from this revision")
                previous = job["result"]["question"]+" "+job["result"]["text"]
            return self.chat.run(doc,spec,previous,tick)
        if spec["action"]=="speakers":
            path = self.root/(doc["source"]+".wav")
            return dict(labels=self.identify(path,cues,spec["speakers"],tick))
        return self.writer(spec["action"],cues,spec["language"],tick)
