"""Speech recognition in bounded blocks and timestamped extractive summaries."""
from collections import Counter
from math import log1p
import re
from typing import Protocol

import numpy as np
import soundfile as sf
from pydantic import Field

from .captions import Cue, Sheet, timed_chunks


class Recognizer(Protocol):
    def segments(self, samples, rate, language) -> list[dict]: ...


class Transcript(Sheet):
    cues: list[Cue] = Field(min_length=1,max_length=50000)


def ranges(stream, adapt):
    """Use fixed time anchors to bound drift. Prefer 120 ms of quiet before each cut."""
    rate = stream.samplerate
    size, frame = 25*rate,rate//100
    start = 0
    for anchor in range(size,len(stream),size):
        end = anchor
        if adapt:
            stream.seek(anchor-2*rate)
            tail = stream.read(2*rate,dtype="float32").reshape(200,frame)
            quiet = np.mean(tail**2,axis=1)<.003**2
            if not quiet[-6:].all():
                pauses = np.flatnonzero(np.convolve(quiet.astype(int),np.ones(12),"valid")==12)
                if len(pauses):
                    end = anchor-2*rate+int(pauses[-1]+6)*frame
        yield start,end
        start = end
    yield start,len(stream)


def recognize(source, engine: Recognizer, language, tick, *, long=False, checkpoint=None):
    cues = []
    with sf.SoundFile(source) as stream:
        total = (len(stream)-1)//(25*stream.samplerate)+1
        for i,(start,end) in enumerate(ranges(stream,long)):
            tick(i,total)
            saved = checkpoint/f"{start}-{end}" if checkpoint else None
            if saved and saved.is_file():
                if saved.stat().st_size:
                    cues.extend(Sheet.model_validate_json(saved.read_bytes()).cues)
                continue
            stream.seek(start)
            x = stream.read(end-start,dtype="float32")
            block = None
            if np.max(np.abs(x))>=.001:
                chunks = engine.segments(x,stream.samplerate,language)
                if any(c["text"].strip() for c in chunks):
                    offset = round(start*1000/stream.samplerate)
                    block = timed_chunks(chunks,round(len(x)*1000/stream.samplerate))
                    for c in block.cues:
                        c.start += offset
                        c.end += offset
                    cues.extend(block.cues)
            if saved:
                tmp = saved.with_suffix(".tmp")
                tmp.write_text(block.model_dump_json() if block else "")
                tmp.replace(saved)
        tick(total,total)
    if not cues:
        raise ValueError("Ucapan tidak ditemukan / No speech detected")
    return (Transcript if long else Sheet)(cues=cues)


STOP = set("""ada adalah akan atau bahwa bisa dalam dan dari dengan di dia ini itu jadi juga karena
ke kita mereka pada saya sudah sebagai secara untuk yang ya tidak kamu gue lo kalau
a an and are as at be by for from have i in is it of on or that the this to was we with you""".split())


def sentences(cues):
    parts = []
    start = end = length = 0
    for cue in cues:
        for text in re.split(r"(?<=[.!?…])\s+",cue.text.strip()):
            if parts and (length+len(text)>320 or cue.start-end>1800):
                yield Cue(start=start,end=end,text=" ".join(parts))
                parts = []
            if not parts:
                start,length = cue.start,0
            parts.append(text)
            length += len(text)+1
            end = cue.end
            if text.endswith((".","?","!","…")):
                yield Cue(start=start,end=end,text=" ".join(parts))
                parts = []
    if parts:
        yield Cue(start=start,end=end,text=" ".join(parts))


def summarize(cues):
    """Rank informative passages, sampling across the recording without repeating lines."""
    entries = []
    frequencies = Counter()
    seen = set()
    for cue in sentences(cues):
        tokens = re.findall(r"\w+",cue.text.casefold())
        key = " ".join(tokens)
        if not key or key in seen:
            continue
        seen.add(key)
        terms = set(tokens)-STOP or set(tokens)
        entries.append((cue,terms))
        frequencies.update(terms)
    if not entries:
        return []
    count = min(7,max(1,round(len(entries)**.5)))
    result,used = [],set()
    for i in range(count):
        window = entries[i*len(entries)//count:(i+1)*len(entries)//count]
        def score(item):
            cue,terms = item
            relevance = sum(log1p(frequencies[w]) for w in terms-used)
            return relevance/(len(terms)**.55)/(1+max(0,len(cue.text)-200)/150)
        cue,terms = max(window,key=score)
        if not result or len(terms-used)>.2*len(terms):
            used.update(terms)
            result.append(cue.model_dump())
    return result


class Transcriber:
    def __init__(self, root, engine: Recognizer, download, kajian=None):
        self.kajian = kajian
        self.root, self.engine, self.download = root, engine, download

    def run(self, payload, tick):
        key = payload["source"]
        source = self.root/f"{key}.wav"
        tick(0,1)
        if not source.exists() and payload.get("video"):
            self.download(payload["video"],source,lambda:tick(0,1))
        checkpoint = self.root/"transcript-progress"/key
        checkpoint.mkdir(parents=True,exist_ok=True)
        mode = payload.get('mode','whisper')
        if mode!='whisper':
            worker,catalog = self.kajian(mode)
            with worker:
                return word_transcript(source,worker,catalog,checkpoint,mode,tick)
        sheet = recognize(source,self.engine,payload["language"],tick,long=True,checkpoint=checkpoint)
        return dict(**sheet.model_dump(),summary=summarize(sheet.cues))


def word_transcript(source, worker, catalog, checkpoint, mode, tick):
    import json
    from .kajian import groups, merge

    words = []
    with sf.SoundFile(source) as stream:
        total = (len(stream)-1)//(25*stream.samplerate)+1
        for i,(start,end) in enumerate(ranges(stream,True)):
            tick(i,total)
            saved = checkpoint/f'{mode}-v1-{start}-{end}.json'
            if saved.exists():
                words.extend(json.loads(saved.read_text()))
                continue
            stream.seek(start)
            samples = stream.read(end-start,dtype='float32')
            tracks = worker.listen(samples,lambda:tick(i,total)) if np.max(np.abs(samples))>=.001 else {}
            a,b = (round(n*1000/stream.samplerate) for n in (start,end))
            block = merge(tracks,a,b-a)
            tmp = saved.with_suffix('.tmp')
            tmp.write_text(json.dumps(block,ensure_ascii=False))
            tmp.replace(saved)
            words.extend(block)
        tick(total,total)
    if not words:
        raise ValueError('Ucapan tidak ditemukan / No speech detected')
    hits = list(catalog.detect(words))
    # Preserve verse boundaries even across ASR blocks.
    cuts = sorted({0,len(words),*(i for h in hits for i in (h['first'],h['first']+h['count']))})
    rows = [g for a,b in zip(cuts,cuts[1:]) for g in groups(words[a:b])]
    sheet = Transcript(cues=[dict(start=g[0]['start'],end=g[-1]['end'],text=' '.join(w['text'] for w in g))
                             for g in rows])
    return dict(**sheet.model_dump(),summary=summarize(sheet.cues),words=words,
                counts=[len(g) for g in rows],verses=hits)
