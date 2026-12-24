"""Mix policy for narration. Pitch offsets are in semitones, duration is a ratio."""
from dataclasses import dataclass
from enum import Enum


@dataclass(frozen=True)
class Style:
    length: float
    emphasis: float
    pause: float


class Narration(str, Enum):
    ORIGINAL = "original"
    DAKWAH = "dakwah"
    STORY = "storytelling"
    DOCUMENTARY = "documentary"
    PODCAST = "podcast"
    MOTIVATION = "motivation"
    AUDIOBOOK = "audiobook"


STYLES = {
    Narration.DAKWAH: Style(1.06, .85, 1.15),
    Narration.STORY: Style(1, 1.3, 1.05),
    Narration.DOCUMENTARY: Style(1.02, .75, 1),
    Narration.PODCAST: Style(.97, .95, .85),
    Narration.MOTIVATION: Style(.96, 1.45, .9),
    Narration.AUDIOBOOK: Style(1.03, .65, 1.08),
}

# Relative position, pitch shift, time stretch.
CURIOUS = ((0,0,1), (.55,0,1), (.82,1.7,1.12), (1,1.5,1.32))
ENDINGS = {
    ".": ((0,0,1), (.55,.15,1.02), (1,-1,1.16)),
    ",": ((0,0,1), (.7,.75,1), (1,1,1.05)),
    "?": CURIOUS,
    "!": ((0,0,1), (.6,1.7,.96), (1,-.4,1.09)),
    "…": ((0,0,1), (.55,.5,1.12), (1,-.8,1.35)),
    ":": ((0,0,1), (.72,1.1,1), (1,.25,1.16)),
    "—": ((0,0,1), (.5,-.5,1), (1,1.25,1.18)),
}


def contour(style, mark):
    base = ENDINGS.get(mark, ((0,0,1), (1,0,1)))
    return [(pos, shift*style.emphasis, stretch*style.length)
            for pos, shift, stretch in base]
