"""Choose a non-overlapping path of words through competing ASR hypotheses."""
from bisect import bisect_right
from math import exp


def merge(tracks, offset, duration):
    # Weighted interval scheduling. Reward covered speech, discourage isolated switches.
    candidates = []
    for lang, rows in tracks.items():
        for row in rows:
            start = max(0,round(row['start']*1000))
            end = min(duration,round(row['end']*1000))
            text = row['text'].strip()
            if text and start<end:
                candidates.append(dict(start=start+offset,end=end+offset,text=text,lang=lang,
                                       confidence=round(exp(min(0,row['conf'])),4)))
    if not candidates:
        return []
    candidates.sort(key=lambda w:w['end'])
    ends = [w['end'] for w in candidates]
    best = {lang:[(0,None)] for lang in tracks}
    for i,w in enumerate(candidates):
        j = bisect_right(ends,w['start'],0,i)
        lang = w['lang']
        options = [(0,None)]
        for other,path in best.items():
            score,prev = path[j]
            penalty = 230 if other!=lang and prev is not None and w['start']-ends[prev]<450 else 0
            options.append((score-penalty,prev))
        score,prev = max(options,key=lambda p:p[0])
        w['prev'] = prev
        # Bound duration bias: two recognizers can place very different ends on the same word.
        score += (150+min(600,w['end']-w['start'])*.25)*w['confidence']**2
        for key,path in best.items():
            path.append((score,i) if key==lang and score>path[-1][0] else path[-1])
    result = []
    _,index = max((path[-1] for path in best.values()),key=lambda p:p[0])
    while index is not None:
        word = candidates[index]
        index = word.pop('prev')
        result.append(word)
    return result[::-1]


def groups(words):
    group = []
    for word in words:
        if group and (len(group)>=10 or word['start']-group[-1]['end']>650
                      or word['lang']!=group[-1]['lang'] or group[-1]['text'].endswith(('.','!','؟','?'))):
            yield group
            group = []
        group.append(word)
    if group:
        yield group
