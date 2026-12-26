"""Lexicographic comparison. Missing speech takes priority over cosmetic differences."""
from ..intelligence import penalty


def rank(row):
    flags = row.get("flags",[])
    return (int("silence" in flags or row.get("speech_ms",100)<100),
            row.get("errors",0), row.get("cer") or 0, penalty(flags),
            int(bool(row.get("clipped"))),len(row.get("risks",[])),
            -(row.get("similarity") or 0),-(row.get("mos") or 0),row.get("artifacts",0))
