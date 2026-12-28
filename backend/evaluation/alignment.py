"""Word/character errors against the intended spoken form, with observed times only."""
from collections import Counter
from rapidfuzz.distance import Levenshtein
from ..intelligence import words
from ..speech import normalize, QUANTITY


def accuracy(expected,actual):
    ops = Levenshtein.editops(expected,actual)
    counts = Counter(o.tag for o in ops)
    ref,hyp = "".join(expected),"".join(actual)
    return dict(wer=round(100*len(ops)/len(expected),2) if expected else None,
                cer=round(100*Levenshtein.distance(ref,hyp)/len(ref),2) if ref else None,
                errors=len(ops),words=len(expected),missing=counts["delete"],
                extra=counts["insert"],substitutions=counts["replace"])


def tokens(text,language="id"):
    return words(normalize(text,{},language,True))


def align(text,observations,language="id"):
    expected = tokens(text,language)
    if not expected:
        raise ValueError("Naskah kosong / No words to evaluate")
    heard,times = [],[]
    i = 0
    while i<len(observations):
        chunk = observations[i]
        value, end = chunk["text"], chunk["end"]
        i += 1
        # Whisper can split the currency prefix from the amount.
        if value.strip().casefold() in ("rp","rp.") and i<len(observations):
            following = observations[i]
            combined = value.strip()+" "+following["text"].strip()
            if QUANTITY.fullmatch(combined):
                value, end = combined, following["end"]
                i += 1
        for word in tokens(value,language):
            heard.append(word)
            times.append((chunk["start"],end))
    rows = []
    for op,a,b,c,d in Levenshtein.opcodes(expected,heard):
        for n in range(max(b-a,d-c)):
            start,end = times[c+n] if c+n<d else (None,None)
            rows.append(dict(expected=expected[a+n] if a+n<b else "",
                             heard=heard[c+n] if c+n<d else "",op=op,start=start,end=end))
    return dict(**accuracy(expected,heard),alignment=rows,
                heard=" ".join(c["text"].strip() for c in observations))
