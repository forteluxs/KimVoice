"""Shared speech boundaries for public synthesis and benchmarks."""
import re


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
            if tail.endswith((".", "?", "؟", "؛", "!", "…", ":", ";")) or (tail.endswith("—") and current!=["—"]):
                yield " ".join(current)
                current = []
        if current:
            yield " ".join(current)
