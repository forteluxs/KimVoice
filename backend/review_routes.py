from fastapi import APIRouter, HTTPException
from fastapi.responses import Response
from typing import Literal

from .domain import Key
from .transcript_review import Edit, Analysis
from .transcript_export import export


def routes(review,queue,get):
    api = APIRouter(prefix="/reviews")

    def checked(fn,*args):
        try:
            return fn(*args)
        except KeyError as exc:
            raise HTTPException(404,"Transcript not found") from exc
        except ValueError as exc:
            raise HTTPException(422,str(exc)) from exc

    @api.get("/{key}")
    def read(key: Key):
        return checked(review.read,key)

    @api.put("/{key}")
    def save(key: Key,edit: Edit):
        return checked(review.save,key,edit)

    @api.post("/{key}/analysis",status_code=202)
    def analyze(key: Key,spec: Analysis):
        if checked(review.load,key)["revision"]!=spec.revision:
            raise HTTPException(409,"Versi berubah / Reload the transcript")
        if spec.action=="chat" and not (spec.question.strip() or spec.recording):
            raise HTTPException(422,"Masukkan pertanyaan / Enter a question")
        if spec.recording and (spec.action!="chat" or get("asset",spec.recording)["duration"]>30000):
            raise HTTPException(422,"Maximum 30 s")
        return queue.submit("analysis",f"{spec.action} · {spec.language.upper()} · {key[:6]}",
                            dict(parent=key,**spec.model_dump()))

    @api.get("/{key}/export/{fmt}")
    def download(key: Key,fmt: Literal["txt","srt","vtt","summary","md","json","pdf","docx"],
                 analysis: Key|None=None,revision: int|None=None):
        doc = checked(review.read,key)
        if revision is not None and doc["revision"]!=revision:
            raise HTTPException(409,"Versi berubah / Reload the transcript")
        if analysis:
            job = get("job",analysis)
            spec = job["payload"]
            if (job["kind"]!="analysis" or job["state"]!="done" or spec["parent"]!=key
                    or spec["revision"]!=doc["revision"]):
                raise HTTPException(409,"Analysis does not match this transcript revision")
            doc["analysis"] = dict(action=spec["action"],language=spec["language"],**job["result"])
        try:
            data,mime = export(doc,fmt)
        except ImportError as exc:
            raise HTTPException(409,"PDF / DOCX · bash setup-transcripts.sh") from exc
        suffix = "summary.txt" if fmt=="summary" else fmt
        return Response(data,media_type=mime,headers={
            "Content-Disposition":f'attachment; filename="KimVoice-{key[:8]}-r{doc["revision"]}.{suffix}"'})
    return api
