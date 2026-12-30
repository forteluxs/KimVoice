from typing import Literal

from fastapi import APIRouter, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse

from ..domain import Key
from ..http_limits import FILE_LIMIT
from .adaptive import STYLES
from .score import Mix, Song, EQ_HZ, EQ_LIMIT, MAX_POINTS, MIN_TRIM, MAX_TRIM


def routes(studio, queue, get):
    api = APIRouter(prefix="/post")

    @api.get("/mixer")
    def mixer():
        return dict(sfx_duck=True, presets=list(STYLES), assist=True, hz=EQ_HZ, eqLimit=EQ_LIMIT, maxPoints=MAX_POINTS, minimum=MIN_TRIM, maximum=MAX_TRIM)

    @api.get("/assets")
    def assets():
        return studio.db.items("post_asset")

    @api.post("/assets")
    def upload(file: UploadFile=File()):
        if file.size is None or file.size>FILE_LIMIT:
            raise HTTPException(413,"Max 64 MiB")
        try:
            return studio.upload(file.file,(file.filename or "Audio")[:150])
        except ValueError as exc:
            raise HTTPException(422,str(exc)) from exc

    @api.post("/loop/{style}")
    def loop(style: Literal["pulse","soft","spark"], bpm: int=Query(120,ge=60,le=180)):
        return studio.loop(style,bpm)

    @api.post("/sing")
    def vocal(score: Song):
        if score.voice:
            get("voice",score.voice)
        return queue.submit("sing","AI Singing",score.model_dump())

    @api.post("/mix")
    def mix(spec: Mix):
        return queue.submit("post_mix",spec.title,spec.model_dump())

    @api.post("/assist")
    def assisted(spec: Mix):
        return queue.submit("post_assist",spec.title,spec.model_dump())

    @api.get("/comparisons/{key}")
    def comparison(key: Key):
        job = get("job",key)
        path = studio.root/f"{key}.before.wav"
        if job["kind"]!="post_assist" or job["state"]!="done" or not path.is_file():
            raise HTTPException(404)
        return FileResponse(path,media_type="audio/wav")

    @api.get("/exports/{key}.{ext}")
    def export(key: Key, ext: Literal["wav","mp3","flac","zip"]):
        job = get("job",key)
        path = studio.root/f"{key}.{ext}"
        if job["kind"] not in ("post_mix", "post_assist", "pitch_master") or job["state"]!="done" or not path.is_file():
            raise HTTPException(404)
        return FileResponse(path,filename=f"jingle-{key[:8]}.{ext}")

    return api
