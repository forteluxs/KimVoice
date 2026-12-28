from fastapi import APIRouter, HTTPException
from .plan import Music, SingingSwap


def routes(music, queue, get, swap_available, isolation):
    api = APIRouter(prefix="/post/music")

    @api.get("")
    def status():
        return dict(flash=music.generator.available(),swap=swap_available(),isolation=isolation.is_file())

    @api.post("/plan")
    def plan(spec: Music):
        return spec.request(0)

    @api.post("/render")
    def render(spec: Music):
        if not music.generator.available():
            raise HTTPException(503,"ACE Flash Q4 · docs/P16.md")
        return queue.submit("music","Flash · "+(spec.brand or spec.style[:48]),spec.model_dump())

    @api.post("/swap")
    def swap(spec: SingingSwap):
        get("voice",spec.voice)
        if not swap_available() or (spec.isolate and not isolation.is_file()):
            raise HTTPException(503,"VoiceSwap / Demucs · docs/P16.md")
        return queue.submit("music_swap","Singing VoiceSwap",spec.model_dump())

    return api
