from fastapi import APIRouter, HTTPException
from .service import PitchRequest
from .production import Source, Master


def routes(engine, queue, swap_available, isolation_available):
    api = APIRouter(prefix="/pitch")

    @api.get("")
    def status():
        return {"available": engine.available(), "expression": True, "reference": True,
                "production": dict(swap=swap_available(), isolation=isolation_available())}

    @api.post("/split")
    def split(spec: Source):
        if not isolation_available():
            raise HTTPException(503, "Demucs · bash setup-isolation.sh")
        return queue.submit("pitch_split", "Vocal Editor · Demucs", spec.model_dump())

    @api.post("/master")
    def master(spec: Master):
        return queue.submit("pitch_master", "Vocal Editor · Master", spec.model_dump())

    @api.post("")
    def enqueue(spec: PitchRequest):
        if not engine.available():
            raise HTTPException(503, "Set KIMVOICE_SYNKOPA_CLI · docs/P19.md")
        title = "Pitch · WAV" if spec.edits else "Pitch · F0"
        if spec.reference:
            title = "Pitch · Reference"
        return queue.submit("pitch", title, spec.model_dump())

    return api
