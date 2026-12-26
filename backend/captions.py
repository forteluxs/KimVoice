"""Timed speech contracts and subtitle serialization in milliseconds."""
from typing import Literal
from pydantic import Field, model_validator
from .domain import Record, Key, Name, Text


class Cue(Record):
    start: int = Field(ge=0)
    end: int = Field(gt=0)
    text: Text


class Sheet(Record):
    cues: list[Cue] = Field(min_length=1,max_length=2000)

    @model_validator(mode="after")
    def ordered(self):
        last = 0
        for cue in self.cues:
            if cue.start < last or cue.end <= cue.start:
                raise ValueError("Periksa urutan dan durasi / Fix overlapping or empty cues")
            last = cue.end
        return self

    def check_length(self, duration):
        if self.cues[-1].end > duration:
            raise ValueError("Subtitle melewati durasi / Captions exceed duration")

    def serialize(self, fmt):
        if fmt=="txt":
            return "\n".join(c.text for c in self.cues)+"\n"
        vtt = fmt=="vtt"
        lines = ["WEBVTT",""] if vtt else []
        for i,c in enumerate(self.cues,1):
            span = f"{timestamp(c.start)} --> {timestamp(c.end)}"
            if not vtt:
                lines.append(str(i))
            text = "\n".join(s.strip() for s in c.text.splitlines() if s.strip())
            if vtt:
                text = text.replace("&","&amp;").replace("<","&lt;").replace(">","&gt;")
            lines.extend([span.replace(",",".") if vtt else span,text,""])
        return "\n".join(lines)


def timestamp(ms):
    seconds, frac = divmod(ms,1000)
    minutes, s = divmod(seconds,60)
    h, m = divmod(minutes,60)
    return f"{h:02}:{m:02}:{s:02},{frac:03}"


def timed_chunks(chunks, duration):
    cues = []
    for chunk in chunks:
        text = chunk["text"].strip()
        a,b = chunk["timestamp"]
        previous = cues[-1].end if cues else 0
        start = max(previous,round((a or 0)*1000))
        end = min(duration,round(b*1000) if b is not None else duration)
        if text and end>start:
            cues.append(Cue(text=text,start=start,end=end))
    if not cues:
        raise ValueError("Ucapan tidak ditemukan / No speech detected")
    return Sheet(cues=cues)


class AssetEdit(Record):
    name: Name
    category: Literal["recording","music","effect","production"] = "recording"
    favorite: bool = False
    archived: bool = False


class ToolRequest(Record):
    source: Key
    action: Literal["transcribe","isolate","enhance","change","dub","convert","voiceswap","inspect","repair"]
    repair_starts: list[int] = Field(default_factory=list,max_length=300)
    isolate: bool = False
    keep_background: bool = False
    preserve_pitch: bool = True
    restoration: Literal["off","click","soft"] = "off"
    language: Literal["id","en","auto"] = "id"
    voice: Key | None = None
    verify_speech: bool = False
    steps: int = Field(default=16,ge=4,le=64)
    semitones: float = Field(default=0,ge=-9,le=9)
    preserve_formants: bool = True
    adaptive: bool = False
    reduction: int = Field(default=12,ge=1,le=30)
    format: Literal["mp3","wav","flac","aac","ogg"] = "mp3"
    revision: int | None = Field(None,ge=1)

    @model_validator(mode="after")
    def valid_action(self):
        if self.action=="repair" and (not self.repair_starts or min(self.repair_starts)<0):
            raise ValueError("Pilih titik perbaikan / Choose a repair marker")
        if self.repair_starts and self.action!="repair":
            raise ValueError("Unexpected repair selection")
        if self.action=="voiceswap":
            if not self.voice:
                raise ValueError("Pilih profil tujuan / Select a target voice")
            if self.keep_background and not self.isolate:
                raise ValueError("Aktifkan isolasi / Enable isolation first")
        if self.action=="dub" and (not self.voice or not self.revision):
            raise ValueError("Pilih profil dan simpan subtitle / Select voice and save subtitles")
        if self.action=="change" and not self.semitones:
            raise ValueError("Pilih perubahan nada / Select a nonzero pitch shift")
        return self
