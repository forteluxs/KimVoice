from typing import Literal
from pydantic import Field, model_validator

from ..domain import Key, Record
from ..post.score import Song
from ..speech import normalize


class Settings(Record):
    source: Key | None = None
    expression: Literal["clear", "soft", "bold"] = "clear"
    harmony: Literal[0, 7, -12] = 0
    correction: int = Field(100, ge=0, le=100)
    cleanup: bool = True


class Request(Record):
    score: Song
    settings: Settings = Settings()
    parent: Key | None = None
    index: int | None = Field(None, ge=0)
    fresh: bool = False

    @model_validator(mode="after")
    def check(self):
        if (self.parent is None) != (self.index is None) or (
            self.index is not None and self.index >= len(self.score.notes)
        ):
            raise ValueError("Pilih nada / Select a note")
        if self.settings.source and (self.score.voice or self.fresh):
            raise ValueError("Pilih audio atau profil / Choose audio or voice profile")
        return self

    def validate_edit(self, previous):
        old = Song(**previous["score"])
        if (
            Settings(**previous["vocal"]["settings"]) != self.settings
            or old.model_dump(exclude={"notes"}) != self.score.model_dump(exclude={"notes"})
            or len(old.notes) != len(self.score.notes)
            or any(
                a != b
                and (i != self.index or a.beats != b.beats or (a.lyric == "-") != (b.lyric == "-"))
                for i, (a, b) in enumerate(zip(old.notes, self.score.notes))
            )
        ):
            raise ValueError("Pengaturan berubah. Render penuh / Settings changed. Render all notes")


def pronunciation(note, language):
    return note.reading or normalize(note.lyric, {}, language, True)
