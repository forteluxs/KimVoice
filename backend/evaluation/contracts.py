"""Versioned stimulus set and requests for evaluating comparable recordings."""
import json
from pathlib import Path
from typing import Protocol
from pydantic import Field, model_validator
from ..domain import Key, Name, Record, SpeechModel, Text
from .alignment import tokens

VERSION = "id-v1"
CASES = dict(json.loads(Path(__file__).with_name(VERSION+".json").read_text()))


class Candidate(Record):
    source: Key|None = None
    provider: SpeechModel|None = None
    model: Name

    @model_validator(mode="after")
    def one_input(self):
        if bool(self.source)==bool(self.provider):
            raise ValueError("Choose a recording or TTS provider")
        return self


class Experiment(Record):
    text: Text
    reference: Key|None = None
    candidates: list[Candidate] = Field(min_length=1,max_length=8)

    @model_validator(mode="after")
    def spoken_script(self):
        if self.reference and any(c.source==self.reference for c in self.candidates):
            raise ValueError("Gunakan acuan terpisah / Use a separate speaker reference")
        if not tokens(self.text):
            raise ValueError("Masukkan kata / Enter a script with words")
        return self


class Recognizer(Protocol):
    def word_segments(self,samples,rate,language) -> list[dict]: ...
