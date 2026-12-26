"""Local question answering with seekable evidence, selected by the application."""
from collections import Counter
from math import log
from .transcript_insights import terms
from .transcription import recognize
from .captions import Cue
from .intelligence import words


def reply_to_quoted_question(question,rows):
    """Prefer the actual reply when a user quotes a recorded question verbatim."""
    query = words(question)
    if len(query)<3:
        return None
    for row,following in zip(rows,rows[1:]):
        if (row["text"].rstrip().endswith("?") and words(row["text"])==query
                and not following["text"].rstrip().endswith("?")
                and following["start"]-row["end"]<4500
                and row.get("speaker") and following.get("speaker")
                and row["speaker"]!=following["speaker"]):
            return following["text"]
    return None


def retrieve(question,rows,limit=6):
    query = set(terms(question))
    vocabulary = [set(terms(row["text"])) for row in rows]
    freq = Counter(w for entry in vocabulary for w in entry)
    scores = [sum(1+log(len(rows)/freq[w]) for w in query & entry) for entry in vocabulary]
    ranked = sorted((i for i,s in enumerate(scores) if s),key=lambda i:-scores[i])
    if len(rows)<=limit:
        return rows
    if ranked:
        selected = list(dict.fromkeys(j for i in ranked for j in (i,i+1,i-1) if 0<=j<len(rows)))[:limit]
    else:
        selected = sorted({round(i*(len(rows)-1)/(limit-1)) for i in range(limit)})
    return [rows[i] for i in sorted(selected)]


class AudioChat:
    def __init__(self,root,recognizer,writer,events,speak):
        self.root,self.recognizer,self.writer,self.events,self.speak = root,recognizer,writer,events,speak

    def run(self,doc,spec,previous,tick):
        question = spec.get("question","").strip()
        if spec.get("recording"):
            path = self.root/(spec["recording"]+".wav")
            speech = recognize(path,self.recognizer,"auto",tick)
            question = " ".join(c.text for c in speech.cues)[:500]
        events = self.events(self.root/(doc["source"]+".wav"),tick)
        rows = doc["cues"]
        if spec["action"]=="describe":
            sources = events
            context = retrieve("",rows)
        else:
            if not question:
                raise ValueError("Masukkan pertanyaan / Enter a question")
            sources = retrieve(question+" "+previous[:180],rows)
            if any(word in question.lower() for word in ("suara","bunyi","sound","noise","background","latar","terdengar")):
                sources = sources + events[:4]
            context = sources
        cues = [Cue(start=r["start"],end=r["end"],
                    text=(str(r.get("speaker") or "")+" "+r["text"]).strip()[:900]) for r in context]
        lang = spec["language"]
        direct = reply_to_quoted_question(question,rows) if spec["action"]=="chat" else None
        if direct and doc.get("language")==lang:
            response = dict(text=direct)
        else:
            response = self.writer(spec["action"],cues,lang,tick,question=question,previous=previous[:400])
            if spec["action"]=="chat" and words(question)==words(response["text"])[-len(words(question)):]:
                response["text"] = direct or ("Coba perjelas pertanyaan." if lang=="id" else "Please clarify the question.")
        if spec["action"]=="describe" and events:
            labels = list(dict.fromkeys(label for row in events for label in row["text"].split(", ")))
            localized = {"Speech":"percakapan","Silence":"jeda hening","Music":"musik",
                         "Conversation":"dialog","Laughter":"tawa","Noise":"derau"}
            if lang=="id":
                labels = [localized.get(label,label) for label in labels]
            prefix = "Terdeteksi" if lang=="id" else "Detected"
            response["text"] = f"{prefix} · {', '.join(labels[:8])}.\n"+response["text"]
        if spec.get("speak"):
            tick(0,1)
            response["voice"] = self.speak(response["text"],lang)
            tick(1,1)
        return dict(**response,question=question,sources=sources,events=events)
