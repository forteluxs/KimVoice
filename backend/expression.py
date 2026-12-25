"""Expression affects synthesis pace and the ending contour independently."""
import re
from typing import Literal

from .intelligence import intent

Tone = Literal["neutral","calm","bright","sigh","laugh","auto","sad","happy",
               "angry","moved","serious","curious","gentle"]

# Tempo multiplier, pitch excursion and final pitch in semitones, final stretch.
EXPRESSIONS = {
    "sad": (.89, -.4, -1.6, 1.22),
    "happy": (1.05, 1.9, .65, 1.06),
    "angry": (1.03, 1.3, -1.4, .96),
    "moved": (.92, 1.1, -.65, 1.26),
    "serious": (.96, -.2, -1.25, 1.08),
    "curious": (.98, 1.7, 1.5, 1.25),
    "gentle": (.94, .4, -.5, 1.14),
}


def resolve(tone, text):
    if tone != "auto":
        return tone
    if intent(text)=="question":
        return "curious"
    for pattern, label in (
        (r"marah|geram|kesal|angry|furious","angry"),
        (r"sedih|duka|kehilangan|sad|grief","sad"),
        (r"haru|terharu|bersyukur|grateful|touched","moved"),
        (r"bahagia|senang|gembira|asyik|hore|happy|hooray","happy"),
        (r"penting|waspada|perhatian|important|warning","serious"),
    ):
        if re.search(r"\b(?:"+pattern+r")\b",text,re.I):
            return label
    return {"reflective":"gentle","upbeat":"happy","emphasis":"serious"}.get(intent(text),"neutral")


def expression_curve(tone, question):
    _, peak, end, stretch = EXPRESSIONS[tone]
    if question:
        end = max(.85,end)
        stretch = max(1.16,stretch)
    return ((0,0,1),(.63,peak,1),(1,end,stretch))
