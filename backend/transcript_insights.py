"""Topic boundaries and clip suggestions on the original millisecond timeline."""
from collections import Counter
from math import log
import re

from .transcription import STOP


def terms(text):
    return [w for w in re.findall(r"\w+",text.casefold()) if len(w)>2 and w not in STOP]


def passage(group, text):
    return dict(start=group[0].start,end=group[-1].end,text=text)


def split_sections(cues):
    # Compare adjacent 30-second vocabularies. Long pauses also signal a transition.
    blocks = []
    for cue in cues:
        if not blocks or cue.start-blocks[-1][0].start>=30000 or cue.start-blocks[-1][-1].end>=5000:
            blocks.append([])
        blocks[-1].append(cue)
    current,previous = [],set()
    for block in blocks:
        words = set(terms(" ".join(c.text for c in block)))
        if current:
            elapsed = block[0].start-current[0].start
            gap = block[0].start-current[-1].end
            overlap = len(previous & words)/max(1,min(len(words),len(previous)))
            if elapsed>=300000 or gap>=5000 or (elapsed>=60000 and overlap<.14):
                yield current
                current = []
        current.extend(block)
        previous = words
    if current:
        yield current


def clips(group,weights):
    window = []
    for cue in group:
        if window and (cue.end-window[0].start>60000 or cue.start-window[-1].end>3000):
            window = []
        window.append(cue)
        length = cue.end-window[0].start
        complete = length>=18000 and (cue.text.endswith((".","?","!")) or length>42000)
        if complete or cue is group[-1]:
            text = " ".join(c.text for c in window)
            score = sum(weights[w] for w in set(terms(text)))/max(1,len(text)**.5)
            if "?" in text or re.search(r"\d",text):
                score *= 1.3
            yield score*min(1,length/18000),passage(window,text)
            window = []


def insights(cues):
    sections = list(split_sections(cues))
    counts = [Counter(terms(" ".join(c.text for c in group))) for group in sections]
    frequency = Counter(word for count in counts for word in count)
    chapters,candidates = [],[]
    for group,count in zip(sections,counts):
        weights = {w:n*(1+log(len(sections)/frequency[w])) for w,n in count.items()}
        keywords = sorted(weights,key=weights.get,reverse=True)[:3]
        title = " · ".join(keywords).capitalize() or group[0].text[:75]
        chapters.append(passage(group,title))
        candidates.extend(clips(group,weights))
    selected = sorted(candidates,key=lambda x:-x[0])[:5]
    return dict(chapters=chapters,highlights=sorted([x[1] for x in selected],key=lambda c:c["start"]))
