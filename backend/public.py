"""Versioned HTTP entry points. Studio and integrations share the production queue."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import ValidationError

from .domain import Key, Project, Record, Render
from .requests_v1 import Speech, Batch


class Ticket(Record):
    job_id: Key
    status: str
    queue_position: int | None


def public_routes(dev,db,queue,production,reference,media):
    api = APIRouter(prefix="/api/v1",tags=["KimVoice v1"],dependencies=[Depends(dev.authorize)])

    @api.get("/health")
    def health():
        return dict(ok=True,version="v1",loaded=production.engine.loaded)

    @api.get("/models")
    def models():
        return [dict(id="omnivoice",version=production.version,profiles=True)]+[
            dict(id=k,version=v.version,profiles=False) for k,v in production.providers.items()]

    @api.get("/voices")
    def voices():
        return [dict(id=v["id"],name=v["name"],category=v.get("category",""))
                for v in db.items("voice") if not v.get("archived")]

    def job(key):
        try:
            item = db.get("job",key)
        except KeyError:
            raise HTTPException(404,"Job not found")
        if item["kind"] not in ("render","voice"):
            raise HTTPException(404,"Unsupported job type")
        return item

    def ticket(item):
        position = None
        if item["state"]=="queued":
            ids = [j["id"] for j in reversed(db.items("job")) if j["state"]=="queued"]
            position = ids.index(item["id"])+1 if item["id"] in ids else None
        return Ticket(job_id=item["id"],status=item["state"],queue_position=position)

    def submit(spec):
        voice = spec.voice_id
        if voice:
            choices = voices()
            found = [x["id"] for x in choices if x["id"]==voice] or [
                x["id"] for x in choices if x["name"].casefold()==voice.casefold()]
            if len(found)!=1:
                raise HTTPException(422,"Unknown or ambiguous voice. Use a voice ID.")
            voice = found[0]
        try:
            project = spec.plan(voice)
            production.provider(project)
        except ValidationError as error:
            raise HTTPException(422,error.errors(include_input=False,include_context=False))
        except ValueError as error:
            raise HTTPException(422,str(error))
        payload = Render(project=project).model_dump()
        payload["output"] = spec.output
        return ticket(job(queue.submit("render",spec.title,payload)))

    @api.post("/speech",status_code=202)
    def speech(spec: Speech) -> Ticket:
        return submit(spec)

    @api.post("/speech/batch",status_code=202)
    def batch(spec: Batch) -> Ticket:
        return submit(spec)

    @api.post("/speech/project",status_code=202)
    def storyboard(project: Project) -> Ticket:
        """One segment per timed cue. Preserve visual directions and chapter boundaries."""
        active = {v["id"] for v in voices()}
        if any(s.voice and s.voice not in active for s in project.scenes):
            raise HTTPException(422,"Unknown voice")
        if project.provider!="omnivoice" and project.provider not in production.providers:
            raise HTTPException(422,"Provider disabled")
        return ticket(job(queue.submit("render",project.title,Render(project=project).model_dump())))

    # Upload parsing and validation stay identical to the Studio endpoint.
    api.add_api_route("/voices/clone", reference, methods=["POST"],status_code=202,
                      response_model=str,description="Returns the queued voice job ID.")

    @api.get("/jobs/{key}")
    def status(key: Key):
        item = job(key)
        info = ticket(item).model_dump()
        info.update(kind=item["kind"],progress=item["progress"],total=item["total"],
                    elapsed_ms=item.get("elapsed_ms"))
        if item["kind"]=="render" and item["state"] in ("queued","running") and not item["payload"].get("master_source"):
            project = item["payload"]["project"]
            count = 1 if item["payload"].get("only") is not None else len(project["scenes"])
            history = [j for j in db.items("job") if j["kind"]=="render" and j["state"]=="done"
                       and j.get("elapsed_ms") and not j["payload"].get("mix_source")
                       and not j["payload"].get("master_source")
                       and j["payload"]["project"].get("quality","off")==project.get("quality","off")
                       and j["payload"]["project"].get("provider","omnivoice")==project.get("provider","omnivoice")][:20]
            if history:
                rate = sum(j["elapsed_ms"] for j in history)/sum(len(j["result"]["timeline"]) for j in history)
                info["estimated_render_ms"] = round(rate*max(0,count-item["progress"]))
        if item["state"]=="done":
            if item["kind"]=="render":
                info["duration_ms"] = item["result"]["duration"]
                if "checks" in item["result"]:
                    info["checks"] = item["result"]["checks"]
                paths = dict(wav=f"/audio/{key}?format=wav",mp3=f"/audio/{key}?format=mp3",
                             srt=f"/subtitles/{key}",json=f"/timeline/{key}")
                info["files"] = {k:"/api/v1"+paths[k] for k in item["payload"].get("output",paths)}
            else:
                info["voice_id"] = item["result"]["voice"]
        if item["state"]=="failed":
            info["error"] = "Check job details in KimVoice Studio"
        return info

    @api.post("/jobs/{key}/cancel")
    def cancel(key: Key) -> Ticket:
        job(key)
        queue.cancel(key)
        return ticket(job(key))

    @api.post("/jobs/{key}/retry",status_code=202)
    def retry(key: Key) -> Ticket:
        item = job(key)
        if item["state"] not in ("failed","cancelled") or item["kind"]!="render":
            raise HTTPException(409,"Only failed or cancelled renders can be retried")
        return ticket(job(queue.submit("render",item["title"],item["payload"])))

    def completed(key):
        item = job(key)
        if item["kind"]!="render" or item["state"]!="done":
            raise HTTPException(409,"Render not ready")
        return item

    @api.get("/audio/{key}")
    def audio(key: Key,format:Literal["wav","mp3"]="wav"):
        completed(key)
        return media(key,format)

    @api.get("/subtitles/{key}")
    def subtitles(key: Key):
        completed(key)
        return media(key,"srt")

    @api.get("/timeline/{key}")
    def timeline(key: Key):
        item = completed(key)
        scenes = item["payload"]["project"]["scenes"]
        cues = []
        for row in item["result"]["timeline"]:
            scene = scenes[row["index"]]
            cues.append({k:row[k] for k in ("index","start","end","gap")} |
                        dict(text=scene["text"],chapter=scene["chapter"]))
        return dict(job_id=key,unit="ms",duration=item["result"]["duration"],cues=cues)

    return api
