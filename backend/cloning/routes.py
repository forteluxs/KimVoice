"""Studio-only, local long recording intake and single-speaker approval."""
from subprocess import TimeoutExpired

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from ..audio import RATE
from ..domain import uid
from ..pronunciation import SpeechLanguage
from ..transcript_sources import MAX_BYTES, normalize
from .policy import Build


def routes(root,queue,get):
    api = APIRouter(prefix="/cloning")

    @api.post("/scan",status_code=202,max_body_size=MAX_BYTES+1024**2)
    def scan(file: UploadFile=File(),language: SpeechLanguage=Form("auto"),
             speakers: int=Form(0,ge=0,le=12),isolate: bool=Form(False)):
        if not file.size or file.size>MAX_BYTES:
            raise HTTPException(413,"Maximum 1 GiB")
        key = uid()
        path = root/(key+".wav")
        try:
            normalize(file.file,path,rate=RATE)
        except (ValueError,TimeoutExpired,OSError) as exc:
            raise HTTPException(422,"Cek audio dan durasi / Check audio, up to 4 h") from exc
        try:
            return queue.submit("clone_scan","Multi-reference · "+key[:6],
                                dict(source=key,isolate=isolate,speakers=speakers,language=language))
        except Exception:
            path.unlink(missing_ok=True)
            raise

    @api.post("/build",status_code=202)
    def build(spec: Build):
        job = get("job",spec.scan)
        if job["kind"]!="clone_scan" or job["state"]!="done":
            raise HTTPException(409,"Tunggu analisis selesai / Wait for the scan")
        try:
            spec.selected(job["result"]["clips"])
        except ValueError as exc:
            raise HTTPException(422,str(exc)) from exc
        return queue.submit("clone_build",spec.name,spec.model_dump())

    return api
