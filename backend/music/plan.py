"""Music generation policy. Keep display lyrics separate from the sung text."""
import hashlib
import json
from typing import Literal
from pydantic import Field, model_validator

from ..domain import Name, Record, Key
from ..speech import normalize


class Music(Record):
    mode: Literal["song","jingle","instrumental"]
    style: str = Field(min_length=1,max_length=600)
    mood: str = Field(default="",max_length=100)
    brand: str = Field(default="",max_length=80)
    lyrics: str = Field(default="",max_length=1500)
    diction: dict[Name,Name] = Field(default_factory=dict,max_length=30)
    language: Literal["id","en"] = "id"
    vocal: Literal["female","male","duet","auto"] = "auto"
    bpm: int = Field(default=108,ge=50,le=200)
    seconds: Literal[15,30,60] = 15
    preview: bool = False
    eco: bool = True
    cores: Literal[2,4] = 4
    seed: int = Field(default=928,ge=0,le=4294967293)
    takes: int = Field(default=1,ge=1,le=3)

    @model_validator(mode="after")
    def check(self):
        if not self.style.strip():
            raise ValueError("Isi gaya musik / Enter a style")
        if self.mode=="song" and not self.lyrics.strip():
            raise ValueError("Isi lirik / Enter lyrics")
        if self.mode=="jingle" and not self.brand.strip():
            raise ValueError("Isi merek / Enter brand")
        if self.preview and self.takes!=1:
            raise ValueError("Preview · 1 take")
        if len(self.reading())>3000:
            raise ValueError("Persingkat lirik / Shorten lyrics")
        return self

    def reading(self):
        if self.mode=="instrumental":
            return ""
        lines = self.lyrics.strip().splitlines()
        if self.mode=="jingle" and not lines:
            lines = ([f"{self.brand}, warnai harimu",f"Bersama {self.brand}, langkah baru"] if self.language=="id"
                     else [f"{self.brand}, brighten up your day",f"With {self.brand}, find your way"])
        return "\n".join(line.strip() if line.strip().startswith("[") else
                         normalize(line,self.diction,self.language,True) for line in lines)

    def request(self, index):
        words = self.reading()
        parts = [self.style.strip(),self.mood.strip(),f"{self.bpm} BPM"]
        if self.mode=="jingle":
            parts.append(f"Short commercial jingle for {self.brand}, immediate hook and resolving final chord")
        if words:
            language = "Indonesian" if self.language=="id" else "English"
            singer = "" if self.vocal=="auto" else self.vocal+" "
            parts.append(f"Clear {language} {singer}vocals from the first beat, sing the supplied lyrics")
        else:
            parts.append("Instrumental background music, no vocals")
        return dict(text=", ".join(p for p in parts if p),
                    options=dict(lyrics=words,language=self.language if words else "zxx",
                                 seed=self.seed+index,duration_sec=5 if self.preview else self.seconds,
                                 num_inference_steps=8 if self.eco else 15,loop_depth=1 if self.eco else 2))


class SingingSwap(Record):
    asset: Key
    voice: Key
    isolate: bool = True
    keep_background: bool = True
    preserve_pitch: Literal[True] = True
    restoration: Literal["off"] = "off"


def signature(engine,request,cores):
    blob = json.dumps(["music-v1",engine,request,cores],sort_keys=True)
    return hashlib.sha256(blob.encode()).hexdigest()


def lighter(request):
    """Retry without changing the seed, lyrics or requested length."""
    options = request["options"]
    steps = 8 if options["num_inference_steps"] > 8 else 6
    return dict(request, options=dict(options, loop_depth=1, num_inference_steps=steps))


def estimate(seconds, cores, steps, depth):
    # P50: uncached 5 s and 15 s Eco renders took 164 s and 451 s with four cores.
    # Core scaling and higher quality settings are approximate.
    return round((20 + 29 * seconds) * (4 / cores) * (steps / 8 + depth) / 2)
