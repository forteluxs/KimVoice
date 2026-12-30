"""Jingle score and edit boundaries. Timeline integers are milliseconds."""
from typing import Annotated, Literal

from pydantic import Field, model_validator

from ..domain import Key, Name, Record

RATE = 48000


class Note(Record):
    lyric: str = Field(min_length=1, max_length=32, pattern=r"^\S+$")
    reading: str = Field("", max_length=32, pattern=r"^\S*$")
    midi: int = Field(ge=40, le=79)
    beats: float = Field(ge=.5, le=4)


class Song(Record):
    notes: list[Note] = Field(min_length=1, max_length=32)
    bpm: int = Field(ge=60, le=180)
    voice: Key | None = None
    language: Literal["id","en","ar"] = "id"
    vibrato: int = Field(ge=0, le=70, default=24)

    @model_validator(mode="after")
    def check(self):
        if not self.words or sum(n.beats for n in self.notes)*60 > 60*self.bpm:
            raise ValueError("Isi lirik, maksimal 60 s / Enter lyrics, maximum 60 s")
        return self

    @property
    def words(self):
        return [n.lyric for n in self.notes if n.lyric != "-"]

    def frames(self):
        beats, start = 0., 0
        for note in self.notes:
            beats += note.beats
            end = round(beats*RATE*60/self.bpm)
            yield note, end-start
            start = end


class Clip(Record):
    asset: Key
    start: int = Field(ge=0, lt=60000)
    offset: int = Field(ge=0, le=600000, default=0)
    length: int = Field(ge=10, le=60000)
    attack: int = Field(ge=0, default=5)
    release: int = Field(ge=0, default=5)
    loop: bool = False

    @model_validator(mode="after")
    def bounds(self):
        if self.attack+self.release > self.length:
            raise ValueError("Fade > clip")
        return self


EQ_HZ = (120, 1200, 8000)
EQ_LIMIT = 12
MAX_POINTS = 128
MIN_TRIM, MAX_TRIM = -60, 12
Band = Annotated[float, Field(ge=-EQ_LIMIT, le=EQ_LIMIT, allow_inf_nan=False, strict=True)]


class GainPoint(Record):
    ms: int = Field(ge=0, le=60000, strict=True)
    db: float = Field(ge=MIN_TRIM, le=MAX_TRIM, allow_inf_nan=False, strict=True)


class Track(Record):
    eq: tuple[Band, Band, Band] = (0, 0, 0)
    automation: list[GainPoint] = Field(default_factory=list, max_length=MAX_POINTS)
    role: Literal["vo","sing","music","sfx"]
    gain: float = Field(ge=MIN_TRIM, le=MAX_TRIM, default=0)
    pan: float = Field(ge=-1, le=1, default=0)
    solo: bool = False
    mute: bool = False
    fx: bool = False
    compress: bool = False
    clips: list[Clip] = Field(max_length=64)


class Mastering(Record):
    preset: Literal["Natural","Warm","Punchy","Commercial"] = "Natural"
    reference: Key | None = None


class Mix(Record):
    mastering: Mastering | None = None
    title: Name
    seconds: Literal[15,30,60]
    tracks: list[Track] = Field(min_length=1, max_length=12)
    sfx_duck: float = Field(ge=0, le=24, default=0)
    duck: float = Field(ge=0, le=24, default=8)
    lufs: int = Field(ge=-24, le=-10, default=-16)

    @model_validator(mode="after")
    def bounds(self):
        for track in self.tracks:
            points = track.automation
            if any(a.ms >= b.ms for a, b in zip(points, points[1:])):
                raise ValueError("Urutkan titik tanpa duplikat / Use increasing automation times")
            if points and points[-1].ms > self.seconds*1000:
                raise ValueError("Titik melewati batas / Automation exceeds timeline")
        clips = [c for t in self.tracks for c in t.clips]
        if any(c.start+c.length > self.seconds*1000 for c in clips):
            raise ValueError("Klip melewati batas / Clip exceeds timeline")
        if sum(c.length for c in clips)>self.seconds*24000:
            raise ValueError("Terlalu banyak lapisan / Too many layers")
        return self
