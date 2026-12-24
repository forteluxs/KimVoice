"""Public speech contract. Translate once into the existing studio project."""
import re
from typing import Literal
from pydantic import Field, model_validator
from .domain import Name, Project, Record, Scene
from .narration import Narration


def sentences(text):
    for line in text.splitlines():
        if not line.strip():
            continue
        current = []
        for word in re.split(r"\s+|(?<=—)(?=\S)",line.strip()):
            current.append(word)
            tail = word.rstrip('”"’\')»]')
            if re.fullmatch(r"(?:dr|prof|mr|mrs|ms|ust|qs|no|jl|drs|sdr|h|hj|[a-z]|(?:[a-z]\.)+[a-z])\.",tail,re.I):
                continue
            if tail.endswith((".", "?", "!", "…", ":", ";")) or (tail.endswith("—") and current!=["—"]):
                yield " ".join(current)
                current = []
        if current:
            yield " ".join(current)


class Options(Record):
    title: Name = "KimVoice"
    model: Literal["omnivoice","laras"] = "omnivoice"
    voice_id: Name | None = None
    language: Literal["id","en","auto"] = "id"
    style: Narration = Narration.ORIGINAL
    speed: float = Field(1,ge=.6,le=1.5)
    steps: int = Field(16,ge=4,le=64)
    natural: bool = False
    quality: Literal["off","audio","asr"] = "off"
    repair: bool = False
    smart_pause: bool = True
    question_intonation: bool = True
    enhance: bool = True
    dictionary: dict[Name,Name] = Field(default_factory=dict,max_length=300)
    output: list[Literal["wav","mp3","srt","json"]] = Field(default_factory=lambda:["wav","mp3","srt","json"],min_length=1,max_length=4)

    def project(self, chapters, voice):
        scenes = [Scene(text=text,chapter=name,voice=voice,speed=self.speed)
                  for name,script in chapters for text in sentences(script)]
        return Project(natural=self.natural,quality=self.quality,repair=self.repair,title=self.title,provider=self.model,language=self.language,steps=self.steps,
                       narration=self.style,contextual=self.smart_pause,curious_questions=self.question_intonation,
                       enhance=self.enhance,dictionary=self.dictionary,scenes=scenes)


class Speech(Options):
    text: str = Field(min_length=1,max_length=50000)

    def plan(self, voice):
        return self.project([("01",self.text)],voice)


class Chapter(Record):
    title: Name
    text: str = Field(min_length=1,max_length=50000)


class Batch(Options):
    chapters: list[Chapter] = Field(min_length=1,max_length=200)

    @model_validator(mode="after")
    def distinct(self):
        if len({ch.title for ch in self.chapters}) != len(self.chapters):
            raise ValueError("Chapter titles must be unique")
        if sum(len(ch.text) for ch in self.chapters)>500000 or any(not ch.text.strip() for ch in self.chapters):
            raise ValueError("Empty chapter or batch exceeds 500000 characters")
        return self

    def plan(self, voice):
        return self.project([(ch.title,ch.text) for ch in self.chapters],voice)
