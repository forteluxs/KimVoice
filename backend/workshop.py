"""Application orchestration for local audio jobs. One worker owns all model access."""
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Protocol

import numpy as np
import soundfile as sf

from . import media_tools, inspector
from .audio import RATE
from .captions import Cue, Sheet, ToolRequest, timed_chunks
from .reviewer import Reviewer
from .domain import Project, Scene, uid


class Recognizer(Protocol):
    def segments(self, samples, rate, language) -> list[dict]: ...


class Separator(Protocol):
    def separate(self, source, voice, background, tick): ...


def recognize(source, engine: Recognizer, language, tick):
    cues = []
    with sf.SoundFile(source) as stream:
        size = 25*stream.samplerate
        total = (len(stream)+size-1)//size
        for i,x in enumerate(stream.blocks(blocksize=size,dtype="float32")):
            tick(i,total)
            if np.max(np.abs(x))<.001:
                continue
            chunks = engine.segments(x,stream.samplerate,language)
            offset = round(i*size*1000/stream.samplerate)
            end = round(len(x)*1000/stream.samplerate)
            if not any(c["text"].strip() for c in chunks):
                continue
            for c in timed_chunks(chunks,end).cues:
                cues.append(Cue(text=c.text,start=offset+c.start,end=offset+c.end))
        tick(total,total)
    if not cues:
        raise ValueError("Ucapan tidak ditemukan / No speech detected")
    return Sheet(cues=cues)


def dub(sheet, request, frames, clip, output, tick, engine: Recognizer):
    project = Project(title="Dub",language=request.language,steps=request.steps,
                      quality="asr" if request.verify_speech else "off",repair=request.verify_speech,
                      scenes=[Scene(text=c.text,voice=request.voice) for c in sheet.cues])
    def transcribe(path):
        samples, rate = sf.read(path,dtype="float32")
        return " ".join(c["text"].strip() for c in engine.segments(samples,rate,request.language))

    reviewer = Reviewer(project,transcribe)
    with sf.SoundFile(output,"w",RATE,1) as track:
        for i,(cue,scene) in enumerate(zip(sheet.cues,project.scenes)):
            tick(i,len(sheet.cues)+1)
            count = (cue.end-cue.start)*RATE//1000
            if count < RATE//5:
                raise ValueError(f"Cue {i+1} terlalu pendek / Minimum 200 ms")
            raw = clip(project,scene)
            if request.verify_speech:
                def retry(candidate):
                    tick(i,len(sheet.cues)+1)
                    return clip(project,candidate)
                raw = reviewer.select(i,raw,retry)
                if set(reviewer.checks[-1]["flags"]) - {"drift"}:
                    raise ValueError(f"Cue {i+1}: periksa teks atau ubah langkah / Check wording or change steps")
            try:
                data = media_tools.fit(raw,output.parent/"fit.wav",count)
            except ValueError as error:
                raise ValueError(f"Cue {i+1}: {error}") from error
            track.seek(cue.start*RATE//1000)
            track.write(data[:frames-track.tell()])
        if track.tell()<frames:
            track.seek(frames-1)
            track.write([0.])


class Workshop:
    def __init__(self, root, repo, engine: Recognizer, separator: Separator, clip, swap):
        self.root, self.repo, self.engine = root, repo, engine
        self.separator, self.clip, self.swap = separator, clip, swap

    def execute(self, key, payload, tick):
        req = ToolRequest.model_validate(payload["request"])
        item = self.repo.get("asset",req.source)
        source = self.root/f"{req.source}.wav"
        if req.action=="transcribe":
            return recognize(source,self.engine,req.language,tick).model_dump()
        tick(0,1)
        with TemporaryDirectory(dir=self.root) as temp:
            stage = Path(temp)
            wav = stage/"result.wav"
            meta = dict(duration=item["duration"],category="production",source=req.source,
                        name=f"{req.action} · {item['name']}"[:150],format="wav")
            extra = {}
            if req.action=="inspect":
                return {"inspection":inspector.process(source,stage,tick)}
            if req.action=="repair":
                meta["name"] = f"Auto Repair · {item['name']}"[:150]
                report = inspector.process(source,stage,lambda i,n:tick(i,n*2),wav,set(req.repair_starts))
                meta["repair"] = dict(changed=report["changed"],starts=req.repair_starts,rate=report["rate"])
                extra["inspection"] = inspector.process(wav,stage,lambda i,n:tick(n+i,n*2))
            elif req.action=="isolate":
                self.separator.separate(source,wav,stage/"bed.wav",tick)
            elif req.action=="voiceswap":
                meta["name"] = f"VoiceSwap · {item['name']}"[:150]
                meta["swap"] = self.swap.run(source,self.root/f"{req.voice}.wav",wav,req,tick)
                meta["target_voice"] = req.voice
            elif req.action=="dub":
                sheet = Sheet.model_validate(payload["sheet"])
                dub(sheet,req,sf.info(source).frames,self.clip,wav,tick,self.engine)
            else:
                ext = req.format if req.action=="convert" else "wav"
                media_tools.process(source,stage/("result."+ext),req)
                if ext!="wav":
                    shutil.copyfile(source,wav)
                meta["format"]=ext
            if req.action in ("dub","voiceswap","repair") and item.get("video"):
                tick(98,100)
                media_tools.mux(source.with_suffix(".video"),wav,stage/"result.mp4",item["duration"])
                meta["format"]="mp4"
            tick(1,1)
            outputs = []
            records = []
            if req.action=="isolate":
                bed = uid()
                (stage/"bed.wav").replace(self.root/f"{bed}.wav")
                records.append(("asset",bed,{**meta,"name":f"BG · {item['name']}"[:150],"category":"music"}))
                outputs.append(bed)
            for path in stage.glob("result.*"):
                path.replace(self.root/(key+path.suffix))
            records.append(("asset",key,meta))
            if "sheet" in payload:
                records.append(("sheet",key,payload["sheet"]))
            self.repo.insert_group(records)
            return {"assets":[key,*outputs],**extra}
