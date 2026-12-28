from fastapi import APIRouter, HTTPException, Response, UploadFile

from ..domain import Key, Record, Text
from ..post.score import Song
from . import midi
from .plan import Request


class Lyrics(Record):
    text: Text | None = None


def routes(queue, get):
    api = APIRouter(prefix="/post/vocals")

    @api.post("/render")
    def render(req: Request):
        if req.score.voice:
            get("voice", req.score.voice)
        if req.parent:
            get("post_asset", req.parent)
        return queue.submit("vocal", "WORLD · AI Singing", req.model_dump())

    @api.post("/review/{key}")
    def review(key: Key, lyrics: Lyrics = Lyrics()):
        get("post_asset", key)
        return queue.submit("vocal_review", "ASR · Lyrics", dict(asset=key, text=lyrics.text))

    @api.post("/import")
    def upload(file: UploadFile):
        try:
            return midi.decode(file.file.read(65537))
        except Exception as exc:
            raise HTTPException(
                422,
                "Periksa MIDI / Check MIDI · 64 KiB · 1 melody · 60–180 BPM · 40–79 · ½–4 beats · max 32",
            ) from exc

    @api.post("/midi")
    def download(score: Song):
        return Response(midi.encode(score), media_type="audio/midi")

    return api
