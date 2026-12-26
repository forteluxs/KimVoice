"""Audible cues for review, not claims about a speaker's emotional state."""
import numpy as np
from ..intelligence import intent


def contour(x,rate,text,stats,alignment,pitch):
    change = spread = None
    expression = "unknown"
    if len(pitch)>=12:
        end = min(16,len(pitch)//3)
        change = round(float(12*np.log2(np.median(pitch[-end:])/np.median(pitch[-2*end:-end]))),2)
        low,high = np.percentile(pitch,[10,90])
        spread = round(float(12*np.log2(high/low)),2)
        expression = "animated" if spread>=7 else "steady" if spread<3 else "moderate"
    last = next((r for r in reversed(alignment) if r["expected"]),None)
    risks = []
    if last and last["op"]=="delete":
        risks.append("missing_end")
    if stats["tail_ms"]==0 and np.max(abs(x[-rate//200:]))>.03:
        risks.append("abrupt_end")
    if intent(text)=="question" and change is not None and abs(change)<.6:
        risks.append("flat_question")
    if max(stats["gaps"],default=0)>1800:
        risks.append("long_pause")
    return dict(intent=intent(text),expression=expression,ending_st=change,range_st=spread,risks=risks)
