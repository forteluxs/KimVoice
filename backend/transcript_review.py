"""Revisioned transcript copies and queued analysis of saved text."""
from typing import Literal, Protocol
from pydantic import Field

from .captions import Cue
from .domain import Record, Text, Key
from .transcription import summarize
from .transcript_insights import insights


class Line(Record):
    timing: list[tuple[int,int]] | None = Field(None,max_length=10)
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
        metadata = {}
        result = job["result"]
        if "words" in result:
            cursor = 0
            enriched = []
            for row,count in zip(rows,result["counts"],strict=True):
                words = result["words"][cursor:cursor+count]
                tokens = row["text"].split()
                if len(tokens)==count:
                    words = [w|dict(text=text) for w,text in zip(words,tokens,strict=True)]
                if row.get("timing"):
                    words = [w|dict(start=a,end=b) for w,(a,b) in zip(words,row["timing"],strict=True)]
                enriched.append(row|dict(words=words))
                cursor += count
            rows = enriched
            metadata = dict(verses=result["verses"],mode=job["payload"]["mode"])
        return dict(**metadata,revision=revision,cues=rows,source=job["payload"]["source"],language=job["payload"].get("language","auto"))

    def save(self,key,edit):
        result = self.original(key)["result"]
        if len(edit.lines)!=len(result["cues"]):
            raise ValueError("Jumlah segmen berubah / Segment count changed")
        for i,line in enumerate(edit.lines):
            if line.timing is None:
                continue
            cue = result["cues"][i]
            if "counts" not in result or len(line.timing)!=result["counts"][i]:
                raise ValueError("Invalid word count")
            last = cue["start"]
            for a,b in line.timing:
                if not last<=a<b<=cue["end"]:
                    raise ValueError("Periksa waktu kata / Check word timing")
                last = b
        return self.db.put("review",key,edit.model_dump(include={"lines"},exclude_none=True),edit.revision or None)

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
