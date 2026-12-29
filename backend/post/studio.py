"""Coordinate immutable post assets and queued renders with the existing speech cache."""
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import soundfile as sf

from ..publication import begin_publication
from ..domain import Project, Scene, uid
from .assets import import_audio, instrumental
from .mixer import render
from .assistant import assist
from .score import Mix, RATE, Song
from .singing import sing


class Studio:
    def __init__(self, root, db, speech):
        self.root, self.db, self.speech = root, db, speech

    def source(self, asset):
        try:
            self.db.get("post_asset",asset)
        except KeyError:
            try:
                self.db.get("asset",asset)
            except KeyError:
                raise ValueError("Aset tidak ditemukan / Missing asset") from None
        path = self.root/f"{asset}.wav"
        if not path.is_file():
            raise ValueError("Impor ulang audio / Import audio again")
        return path

    def backing(self, asset):
        try:
            return self.db.get("post_asset", asset).get("backing")
        except KeyError:
            return None

    def save(self, path, name, bpm, score=None, quality=None, *, split_from=None, backing=None, intermediate=False):
        key = uid()
        data = dict(name=name,duration=round(sf.info(path).duration*1000),bpm=bpm,score=score)
        if split_from:
            backing = dict(mix=split_from, vocal=key)
        if backing:
            data["backing"] = backing
        if quality is not None:
            data["quality"] = quality
        dest = self.root/f"{key}.wav"
        if not intermediate:
            begin_publication()
        path.replace(dest)
        try:
            self.db.put("post_asset",key,data)
        except Exception:
            dest.unlink(missing_ok=True)
            raise
        return dict(id=key,**data)

    def upload(self, file, name):
        with TemporaryDirectory(dir=self.root) as tmp:
            path = Path(tmp)/"src.wav"
            return self.save(path,name,import_audio(file,path))

    def loop(self, style, bpm):
        with TemporaryDirectory(dir=self.root) as tmp:
            path = Path(tmp)/"loop.wav"
            sf.write(path,instrumental(style,bpm),RATE,subtype="FLOAT")
            return self.save(path,style.title(),None if style=="spark" else bpm)

    def vocal(self, payload, tick):
        score = Song(**payload)
        text = " ".join(score.words)
        scene = Scene(text=text,reading=text,voice=score.voice)
        project = Project(title="Jingle",language=score.language,scenes=[scene],enhance=False)
        total = len(score.notes)+2
        tick(0,total)
        path = self.speech(project,scene,check=lambda:tick(0,total))
        steps = iter(range(1,total))
        y = sing(*sf.read(path),score,lambda:tick(next(steps),total))
        tick(total-1,total)
        with TemporaryDirectory(dir=self.root) as tmp:
            path = Path(tmp)/"voice.wav"
            sf.write(path,np.column_stack((y,y)),RATE,subtype="FLOAT")
            return self.save(path,text,score.bpm,payload)

    def export(self, key, payload, tick, *, assisted=False, detect=None):
        spec = Mix(**payload)
        with TemporaryDirectory(dir=self.root) as tmp:
            folder = Path(tmp)
            if assisted:
                report = assist(spec,self.source,folder,tick,detect)
            else:
                report = render(spec,self.source,folder,tick)
            self.publish(key, folder, comparison=assisted)
            return report

    def publish(self, key, folder, *, comparison=False):
        begin_publication()
        published = []
        try:
            files = {"wav":"master.wav","mp3":"master.mp3","flac":"master.flac","zip":"stems.zip"}
            if comparison:
                files["before.wav"] = "before.wav"
            for suffix,name in files.items():
                dest = self.root/f"{key}.{suffix}"
                # Temp folder and exports share a filesystem. Never overwrite a prior export.
                dest.hardlink_to(folder/name)
                published.append(dest)
        except OSError:
            for dest in published:
                dest.unlink(missing_ok=True)
            raise
