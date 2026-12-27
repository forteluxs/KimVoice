"""Project contracts and deterministic speech planning. No model or I/O."""
from .speech import normalize
from .pronunciation import SpeechLanguage
from .expression import Tone, EXPRESSIONS, resolve, expression_curve
from .intelligence import intent, PACE
from .narration import Narration, STYLES, CURIOUS, contour
from typing import Annotated, Literal, Protocol
from pathlib import Path
from uuid import uuid4


def uid():
    return uuid4().hex

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Key = Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{32}$")]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=150)]
Delay = Annotated[int, Field(ge=0, le=15000)]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ProfileEdit(Record):
    name: Name
    category: str = Field("", max_length=50)
    notes: str = Field("", max_length=500)
    favorite: bool = False
    archived: bool = False


class Voice(Record):
    name: Name
    design: str = Field("", max_length=160)
    transcript: str = Field("", max_length=1500)
    adapter: Key | None = None
    reference: Key | None = None

    @model_validator(mode="after")
    def check_reference(self):
        if self.reference and (not self.adapter or self.design):
            raise ValueError("Select an adapter without a design")
        return self


class MixSettings(Record):
    pause: Delay | None = None
    gain: float = Field(0, ge=-24, le=6)
    trim_start: Delay = 0
    trim_end: Delay = 0


class Scene(MixSettings):
    visual: str = ""
    direction: str = ""
    rule: str = ""
    text: Text
    reading: Text | None = None
    language: SpeechLanguage | None = None
    voice: Key | None = None
    chapter: Name = "01"
    speed: float = Field(1.0, ge=.6, le=1.5)
    tone: Tone = "neutral"
    speaker: Name | None = None
    take: Key | None = None
    paragraph: bool = False


class Pauses(Record):
    comma: Delay = 250
    period: Delay = 700
    question: Delay = 1200
    exclamation: Delay = 900
    paragraph: Delay = 1500
    chapter: Delay = 2500


SpeechModel = Literal["omnivoice","laras","voxcpm2"]


class Project(Record):
    provider: SpeechModel = "omnivoice"
    title: Name
    language: SpeechLanguage = "id"
    steps: int = Field(16, ge=4, le=64)
    enhance: bool = True
    narration: Narration = Narration.ORIGINAL
    natural: bool = False
    quality: Literal["off","audio","asr"] = "off"
    repair: bool = False
    retry_limit: int = Field(1, ge=1, le=3)
    contextual: bool = False
    curious_questions: bool = False
    pauses: Pauses = Field(default_factory=Pauses)
    dictionary: dict[Name, Name] = Field(default_factory=dict, max_length=300)
    scenes: list[Scene] = Field(min_length=1, max_length=2000)

    @model_validator(mode="after")
    def check_provider(self):
        if self.provider!="omnivoice" and (self.language=="ar" or any(s.language for s in self.scenes)):
            raise ValueError("Gunakan OmniVoice untuk bahasa per segmen / Select OmniVoice for Arabic or segment languages")
        if self.provider=="voxcpm2" and any(s.tone in ("sigh","laugh") for s in self.scenes):
            raise ValueError("VoxCPM2 · Pilih ekspresi lain / Sigh and laugh require OmniVoice")
        if self.provider == "laras" and (self.language != "id" or any(
                s.voice or s.take or s.tone != "neutral" for s in self.scenes)):
            raise ValueError("Laras requires Indonesian, default voice and neutral expression")
        return self

    def gap(self, index):
        scene = self.scenes[index]
        p = self.pauses
        if scene.pause is not None:
            return scene.pause
        if index + 1 == len(self.scenes):
            return min(180,p.question) if self.natural and ending(scene)=="?" else 0
        if scene.chapter != self.scenes[index+1].chapter:
            return p.chapter
        if scene.paragraph:
            return p.paragraph
        gap = self.sentence_gap(index)
        following = self.scenes[index+1]
        if scene.speaker and following.speaker and scene.speaker != following.speaker and gap:
            # Dialogue keeps a shorter turn boundary than standalone narration.
            return min(gap, round(p.period*.9 if ending(scene)=="?" else p.period*.7))
        if self.natural and gap and ending(scene) not in (",",";",":","—"):
            if short_question(self.scenes[index+1]):
                gap = max(gap,p.question)
            elif intent(scene.text)=="reflective":
                gap = round(gap*1.2)
        style = STYLES.get(self.narration)
        return min(15000, round(gap * style.pause) if style else gap)

    def sentence_gap(self, index):
        scene = self.scenes[index]
        p = self.pauses
        end = ending(scene)
        gap = {"?": p.question, "!": p.exclamation, ",": p.comma}.get(end, p.period)
        if not gap or not (self.contextual or self.narration in STYLES):
            return gap
        if end in (",", ";", ":") or (end == "—" and self.narration in STYLES):
            return p.comma if end == "," else (p.comma+p.period)//2
        if scene.text.rstrip(CLOSERS).endswith(("...", "…")):
            return max(gap, p.paragraph)
        if self.contextual and short_question(self.scenes[index+1]):
            return max(gap, p.question)
        return gap

    def use_curious(self, scene):
        return self.curious_questions and (scene.language or self.language) == "id" and short_question(scene)

    def intonation(self, scene):
        tone = resolve(scene.tone,scene.text)
        if tone in EXPRESSIONS:
            return expression_curve(tone,ending(scene)=="?")
        if self.use_curious(scene):
            return CURIOUS
        style = STYLES.get(self.narration)
        if self.natural and tone=="neutral":
            mood = intent(scene.text)
            mark = {"question":"?","emphasis":"!","reflective":"…","upbeat":":"}.get(mood,ending(scene))
            if mark=="?" and short_question(scene):
                return CURIOUS
            return contour(style or STYLES[Narration.STORY],mark)
        if style is None:
            return None
        mark = ending(scene)
        if mark == "?" and not self.curious_questions:
            mark = ""
        if scene.text.rstrip(CLOSERS).endswith("..."):
            mark = "…"
        return contour(style, mark)

    def speech(self, scene):
        language = scene.language or self.language
        text = scene.reading or normalize(scene.text, self.dictionary, language, self.natural)
        question_speed = .86 if self.contextual and short_question(scene) else .92
        tone = resolve(scene.tone,scene.text)
        prefix, ratio = {
            "neutral": ("", 1), "calm": ("", .9), "bright": ("", 1.08),
            "sigh": ("[sigh] ", 1), "laugh": ("[laughter] ", 1),
        }.get(tone, ("", 1))
        if tone in EXPRESSIONS:
            ratio = EXPRESSIONS[tone][0]
        if self.natural and tone=="neutral":
            ratio *= PACE[intent(scene.text)]
        return dict(text=prefix+text, speed=round(scene.speed*ratio*(question_speed if ending(scene)=="?" else 1), 3),
                    language=None if language=="auto" else language, num_step=self.steps)


class Render(Record):
    project: Project
    only: int | None = Field(None, ge=0)
    force: bool = False

    @model_validator(mode="after")
    def check_index(self):
        if self.only is not None and self.only >= len(self.project.scenes):
            raise ValueError("Invalid segment")
        return self


class MixEdit(MixSettings):
    index: int = Field(ge=0)


class Remix(Record):
    edits: list[MixEdit] = Field(min_length=1, max_length=2000)

    def prepare(self, job):
        if job["kind"] != "render" or job["state"] != "done":
            raise ValueError("Pilih hasil selesai / Select a completed render")
        timeline = job["result"]["timeline"]
        if not all("clip" in t and "raw_ms" in t for t in timeline):
            raise ValueError("Buat ulang audio lama / Render legacy audio first")
        tracks = {t["index"]: t for t in timeline}
        project = Project.model_validate(job["payload"]["project"])
        seen = set()
        for change in self.edits:
            i = change.index
            if i not in tracks or i in seen:
                raise ValueError("Invalid or duplicate segment")
            seen.add(i)
            if change.trim_start + change.trim_end > tracks[i]["raw_ms"] - 10:
                raise ValueError(f"Segmen {i+1} terlalu pendek / Check trim")
            for field, value in change.model_dump(exclude_unset=True, exclude={"index"}).items():
                setattr(project.scenes[i], field, value)
        return Render(project=project, only=job["payload"].get("only"))


class Dataset(Record):
    samples: list[Key] = Field(min_length=1, max_length=100)
    transcripts: dict[Key, Text] = Field(default_factory=dict)

    @model_validator(mode="after")
    def unique_samples(self):
        ids = set(self.samples)
        if len(ids) != len(self.samples) or not ids.issuperset(self.transcripts):
            raise ValueError("Duplicate sample or unrelated transcript")
        return self


class Training(Dataset):
    name: Name
    steps: int = Field(ge=1, le=1000)
    rank: Literal[2,4,8,16] = 4
    learning_rate: float = Field(1e-4, ge=1e-6, le=1e-3)
    seed: int = Field(42, ge=0, le=2147483647)
    language: Literal["id","en","ar"] = "id"

    @model_validator(mode="after")
    def coverage(self):
        if self.steps < len(self.samples):
            raise ValueError("Minimal satu langkah per sampel / At least one step per sample")
        return self


class Comparison(Record):
    adapter: Key
    reference: Key
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]
    seed: int = Field(42, ge=0, le=2147483647)
    steps: int = Field(12, ge=4, le=64)
    language: Literal["id","en","ar"] = "id"


class Engine(Protocol):
    @property
    def loaded(self) -> bool: ...
    def load(self): ...
    def release(self): ...
    def encode(self, audio: Path, transcript: str, dest: Path) -> str: ...
    def transcribe(self, path: Path) -> str: ...
    def synthesize(self, request: dict, prompt: Path | None, adapter: Path | None): ...
    def train(self, spec: Training, samples: list[Path], dest: Path, tick): ...


class Selection(Render):
    only: int = Field(ge=0)


class Alternatives(Selection):
    count: int = Field(2, ge=2, le=4)


CLOSERS = " ”\"’')»]"


def ending(scene):
    mark = scene.text.rstrip(CLOSERS)[-1:]
    return {"؟":"?", "،":",", "؛":";"}.get(mark,mark)


def short_question(scene):
    return ending(scene) == "?" and len(scene.text.split()) <= 5
