"""Conservative, explainable Indonesian reading and review policies."""
import re
import unicodedata
from difflib import SequenceMatcher


def intent(text):
    value = text.casefold().rstrip(' ”’"\')')
    if value.endswith(("?","؟")):
        return "question"
    if value.endswith("!"):
        return "emphasis"
    if value.endswith(("…","...")) or re.search(r"\b(semoga|renungkan|bayangkan|sungguh|sayangnya|duka)\b",value):
        return "reflective"
    if re.search(r"\b(ayo|mari|semangat|selamat|gembira)\b",value):
        return "upbeat"
    return "neutral"


PACE = {"reflective":.93,"upbeat":1.04,"emphasis":.97,"question":.96,"neutral":1}


def breath_groups(text):
    """Break only at written clauses, preserving short enumerations."""
    groups = []
    start = 0
    if not text.strip():
        return [text]
    for mark in re.finditer(r"[,;:—](?=\s)",text):
        end = mark.end()
        if len(text[start:end].split())>=5 and len(text[end:].split())>=3:
            groups.append(text[start:end].strip())
            start=end
    return groups+[text[start:].strip()]


def words(value):
    value = unicodedata.normalize("NFKD",value.casefold())
    return re.findall(r"\w+", "".join(c for c in value if not unicodedata.combining(c)))


def review(stats, expected, heard, baseline):
    return review_tokens(stats, words(expected), words(heard) if heard is not None else None, baseline)


def review_tokens(stats, target, actual, baseline):
    flags = []
    if stats["speech_ms"]<100 or max(stats["gaps"],default=0)>1800:
        flags.append("silence")
    if stats["clipped"]>=12:
        flags.append("peak")
    if baseline and stats["pitch"] and not .72 <= stats["pitch"]/baseline <= 1.38:
        flags.append("drift")
    if actual is not None:
        if target and actual and len(actual[-1])>=2 and target[-1]!=actual[-1] and target[-1].startswith(actual[-1]):
            flags.append("truncated")
        for tag,i,j,k,l in SequenceMatcher(None,target,actual,autojunk=False).get_opcodes():
            if tag=="delete":
                flags.append("missing")
            if tag=="replace":
                flags.append("mismatch")
            if tag=="insert":
                extra = actual[k:l]
                flags.append("repeat" if actual[max(0,2*k-l):k]==extra or actual[l:2*l-k]==extra else "extra")
    return sorted(set(flags))


def penalty(flags):
    return sum(1 if f in ("drift","mismatch","peak") else 3 for f in flags)
