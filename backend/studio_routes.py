"""Studio tools for reference measurements and multi-track exports."""
from pathlib import Path
from tempfile import TemporaryDirectory
from fastapi import APIRouter, File, Form, HTTPException, UploadFile
import soundfile as sf

from . import audio
from .analysis_audio import reference_stats
from .domain import Key, Project, uid
from .intelligence import breath_groups
from .mastering import Master


def decode(file, path, seconds, minimum):
    limit = 64*1024*1024
    data = file.file.read(limit+1)
    if len(data)>limit:
        raise HTTPException(413,"Maximum 64 MiB")
    try:
        audio.reference(data,0,seconds+1,path,minimum=minimum)
    except ValueError as exc:
        raise HTTPException(422,str(exc)) from exc
    duration = round(sf.info(path).duration*1000)
    if duration>seconds*1000:
        path.unlink()
        raise HTTPException(422,f"Maximum {seconds} s")
    return duration


def routes(root, db, get, queue):
    api = APIRouter()

    @api.post("/analyze")
    def analyze(file: UploadFile=File(), transcript: str=Form("",max_length=5000)):
        with TemporaryDirectory(dir=root) as temp:
            path = Path(temp)/"reference.wav"
            decode(file,path,120,1)
            return reference_stats(path,transcript)

    @api.post("/breaths")
    def breathe(project: Project):
        scenes = []
        for scene in project.scenes:
            if scene.reading or scene.take or scene.trim_start or scene.trim_end:
                scenes.append(scene)
                continue
            groups = breath_groups(scene.text)
            for text in groups[:-1]:
                scenes.append(scene.model_copy(update=dict(text=text,pause=project.pauses.comma,paragraph=False)))
            scenes.append(scene.model_copy(update=dict(text=groups[-1])))
        if len(scenes)>2000:
            raise HTTPException(422,"Maximum 2000 segments")
        return scenes

    @api.post("/assets")
    def upload(file: UploadFile=File()):
        key = uid()
        duration = decode(file,root/f"{key}.wav",600,.05)
        asset = dict(name=Path(file.filename or "Audio").name[:120],duration=duration)
        db.put("asset",key,asset)
        return dict(id=key,**asset)

    @api.get("/assets")
    def assets():
        return db.items("asset")

    @api.post("/jobs/{key}/master")
    def export(key: Key, settings: Master):
        source = get("job",key)
        if source["kind"]!="render" or source["state"]!="done":
            raise HTTPException(409,"Render not ready")
        base = source["payload"].get("master_source",key)
        original = get("job",base)
        lengths = {x.asset:get("asset",x.asset)["duration"] for x in settings.layers}
        try:
            settings.validate_duration(original["result"]["duration"],lengths)
        except ValueError as error:
            raise HTTPException(422,str(error)) from error
        return queue.submit("render",original["title"]+" · Master",
            dict(project=original["payload"]["project"],only=original["payload"].get("only"),
                 master_source=base,master=settings.model_dump()))

    return api
