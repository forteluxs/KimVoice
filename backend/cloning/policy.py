"""Pure selection policy for immutable, single-speaker reference sets."""
from typing import Literal

from pydantic import Field, model_validator

from ..domain import Key, Name, Record, Text, ending
from ..expression import resolve
from ..intelligence import intent
from ..pronunciation import SpeechLanguage

MAX_REFERENCES = 12
Style = Literal["neutral","question","happy","sad","angry","serious","gentle","moved"]


class Choice(Record):
    id: Key
    transcript: Text
    language: SpeechLanguage
    style: Style


class Build(Record):
    scan: Key
    name: Name
    choices: list[Choice] = Field(min_length=1,max_length=MAX_REFERENCES)
    test: str = Field(default="",max_length=180)
    language: Literal["id","en","ar"] = "id"

    @model_validator(mode="after")
    def distinct(self):
        if len({item.id for item in self.choices})!=len(self.choices):
            raise ValueError("Duplicate reference")
        return self

    def selected(self, rows):
        by_id = {r["id"]:r for r in rows}
        if any(c.id not in by_id for c in self.choices):
            raise ValueError("Referensi tidak ditemukan / Unknown reference")
        selected = [by_id[c.id]|c.model_dump() for c in self.choices]
        if len({r["speaker"] for r in selected})!=1:
            raise ValueError("Pilih satu pembicara / Choose one speaker")
        return sorted(selected,key=lambda r:-r["score"])


def style_for(text,emotion):
    if intent(text)=="question":
        return "question"
    label = emotion["label"] if emotion else ""
    if label in ("happy","sad","angry"):
        return label
    return resolve("auto",text)


def select_reference(rows, language, scene):
    tone = resolve(scene.tone,scene.text)
    if tone=="neutral":
        tone = resolve("auto",scene.text)
    if ending(scene)=="?" or tone=="curious":
        tone = "question"
    tone = {"bright":"happy","calm":"gentle","laugh":"happy","sigh":"sad"}.get(tone,tone)
    # Rows are ordered by the listening comparison. Keep its winner on ties.
    return max(rows,key=lambda r:(
        language!="auto" and r["language"]==language,
        r["style"]==tone, r["style"]=="neutral"))


def quality(stats,active,mos,consistency):
    """0–100 screening heuristic, not a calibrated probability or human MOS."""
    noise = stats["snr"]
    level = min(1,stats["peak"]/.15)
    score = (25*active + 10*level + 15*min(1,stats["speech_ms"]/4000)
             + 20*max(0,min(1,consistency)) + 15*(.5 if noise is None else max(0,min(1,noise/30)))
             + 15*(.5 if mos is None else max(0,min(1,(mos-1)/4))))
    return round(max(0,score-min(30,stats["clipped"])),1)


def representatives(rows):
    """Give each speaker a turn. Spread equal-quality choices across the timeline."""
    groups = {}
    for row in sorted(rows,key=lambda r:-r["score"]):
        groups.setdefault(row["speaker"],[]).append(row)
    chosen = []
    while len(chosen)<MAX_REFERENCES:
        for speaker,group in groups.items():
            if not group:
                continue
            starts = [r["start"] for r in chosen if r["speaker"]==speaker]
            def priority(r):
                distance = min((abs(r["start"]-s) for s in starts),default=0)
                return r["score"],distance
            pick = max(group,key=priority)
            chosen.append(pick)
            group.remove(pick)
            if len(chosen)==MAX_REFERENCES:
                break
        if not any(groups.values()):
            break
    return chosen
