"""Stage multi-reference analysis and listening tests on the serial worker."""
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Protocol

import numpy as np
import soundfile as sf

from .. import audio
from ..analysis_audio import measurements
from ..domain import Engine, Voice, uid
from ..evaluation.acoustic import signal_stats
from ..evaluation.alignment import accuracy, tokens
from ..evaluation.ranking import rank
from ..speech import normalize
from .policy import Build, MAX_REFERENCES, quality, representatives, style_for
from .segments import shortlist


MAX_TRIALS = 3


class Library(Protocol):
    def get(self,kind,key) -> dict: ...
    def insert_group(self,records): ...


class CloneEngine(Engine, Protocol):
    def identify(self,samples,rate,language) -> tuple[str,str]: ...


TESTS = {"id":"Hari ini kita belajar bersama. Apa kabar?",
         "en":"Today we learn together. How are you?",
         "ar":"اليوم نتعلم معا. كيف حالك؟"}


class CloneStudio:
    def __init__(self,root: Path,repo: Library,engine: CloneEngine,signature,cluster,mos,emotion,separate):
        self.root,self.repo,self.engine = root,repo,engine
        self.signature,self.cluster,self.mos = signature,cluster,mos
        self.emotion,self.separate = emotion,separate

    def publish(self,stage,records):
        with ExitStack() as rollback:
            for path in stage.iterdir():
                dest = self.root/path.name
                dest.hardlink_to(path)
                rollback.callback(dest.unlink,missing_ok=True)
            if records:
                self.repo.insert_group(records)
            rollback.pop_all()

    def scan(self,spec,tick):
        source = self.root/(spec["source"]+".wav")
        with TemporaryDirectory(dir=self.root) as directory:
            tmp = Path(directory)
            if spec["isolate"]:
                self.separate(source,tmp/"voice.wav",tmp/"music.wav",tick)
                source = tmp/"voice.wav"
            spans = shortlist(source,lambda:tick(0,1))
            rows,vectors = [],[]
            total = len(spans)+min(len(spans),MAX_REFERENCES)
            with sf.SoundFile(source) as stream:
                for i,(start,end) in enumerate(spans):
                    tick(i,total)
                    stream.seek(start)
                    x = stream.read(end-start,dtype="float32")
                    vector = self.signature(x,audio.RATE)
                    vectors.append(vector)
                    stats,rms,active,_ = measurements(x,audio.RATE)
                    stats.update(signal_stats(x,rms,active))
                    rows.append(dict(start=start,end=end,stats=stats,active=float(active.mean())))
            labels = self.cluster(vectors,spec["speakers"])
            for i,row in enumerate(rows):
                group = [v for j,v in enumerate(vectors) if labels[j]==labels[i] and i!=j]
                sim = float(np.mean(np.asarray(group)@vectors[i])) if group else None
                row.update(speaker=labels[i],consistency=round(sim,3) if sim is not None else None,
                           score=quality(row["stats"],row["active"],None,sim if sim is not None else .5))
            chosen = representatives(rows)
            stage = tmp/"clips"
            stage.mkdir()
            clips = []
            for i,row in enumerate(chosen):
                tick(len(spans)+i,total)
                count = row["end"]-row["start"]
                key = uid()
                path = stage/(key+".wav")
                filters = f"{audio.DECLICK},highpass=f=65,afftdn=nr=7:nf=-45"
                audio.ffmpeg("-ss",row["start"]/audio.RATE,"-i",source,"-af",
                             f"atrim=end_sample={count},"+audio.fixed_length(filters,count),path)
                x,rate = sf.read(path,dtype="float32")
                if np.max(abs(x))<.001:
                    path.unlink()
                    continue
                text,language = self.engine.identify(x,rate,spec["language"])
                if not text.strip():
                    path.unlink()
                    continue
                emotion = self.emotion(x,rate)
                mos = self.mos(x,rate)
                sim = row["consistency"]
                score = quality(row["stats"],row["active"],mos,sim if sim is not None else .5)
                clips.append(dict(id=key,start=round(row["start"]/rate,2),seconds=round(count/rate,2),
                                  speaker=row["speaker"],score=score,mos=mos,consistency=sim,
                                  transcript=text.strip(),language=language,emotion=emotion,
                                  style=style_for(text,emotion)))
            if not clips:
                raise ValueError("Transkrip kosong / Try a clearer speech recording")
            tick(total,total)
            self.publish(stage,[])
            return dict(clips=sorted(clips,key=lambda r:-r["score"]),screened=len(rows))

    def compare(self,stage,refs,spec,tick,total):
        script = spec.test.strip() or TESTS[spec.language]
        spoken = normalize(script,{},spec.language,True)
        target = tokens(spoken,spec.language)
        if not target:
            raise ValueError("Masukkan kalimat uji / Enter a spoken test sentence")
        # Compare up to three prompts against the same speaker centroid and script.
        vectors = []
        for ref in refs:
            tick(len(refs),total)
            vectors.append(self.signature(*sf.read(stage/(ref["id"]+".wav"),dtype="float32")))
        center = np.mean(vectors,axis=0)
        center /= max(1e-8,np.linalg.norm(center))
        rows = []
        for i,ref in enumerate(refs[:MAX_TRIALS]):
            tick(len(refs)+i,total)
            request = dict(text=spoken,language=spec.language,num_step=12,seed=42)
            x,rate = self.engine.synthesize(request,stage/(ref["id"]+".pt"),None)
            x = audio.prepare(x,rate).astype("float32")
            tick(len(refs)+i,total)
            heard,_ = self.engine.identify(x,rate,spec.language)
            stats = measurements(x,rate)[0]
            key = uid()
            audio.save(stage/(key+".wav"),x,rate)
            rows.append(dict(file=key,reference=ref["id"],heard=heard,
                             **accuracy(target,tokens(heard,spec.language)),**stats,
                             mos=self.mos(x,rate),similarity=round(float(center@self.signature(x,rate)),3)))
        return dict(script=script,rows=rows,best=min(range(len(rows)),key=lambda i:rank(rows[i])))

    def build(self,key,payload,tick):
        spec = Build.model_validate(payload)
        rows = self.repo.get("job",spec.scan)["result"]["clips"]
        selected = spec.selected(rows)
        total = len(selected)+min(MAX_TRIALS,len(selected))
        with TemporaryDirectory(dir=self.root) as directory:
            stage = Path(directory)
            refs = []
            for i,row in enumerate(selected):
                tick(i,total)
                dest = uid()
                wav = stage/(dest+".wav")
                wav.hardlink_to(self.root/(row["id"]+".wav"))
                self.engine.encode(wav,row["transcript"],stage/(dest+".pt"))
                refs.append(row|dict(id=dest))
            report = self.compare(stage,refs,spec,tick,total)
            winner = report["rows"][report["best"]]["reference"]
            refs.sort(key=lambda r:r["id"]!=winner)
            for ext in (".wav",".pt"):
                (stage/(key+ext)).hardlink_to(stage/(winner+ext))
            voice = Voice(name=spec.name,transcript=refs[0]["transcript"]).model_dump()
            records = [("voice",key,dict(**voice,references=refs))]
            records.extend(("sample",r["id"],dict(transcript=r["transcript"],parent=key)) for r in refs)
            tick(total,total)
            self.publish(stage,records)
            return dict(voice=key,**report)
