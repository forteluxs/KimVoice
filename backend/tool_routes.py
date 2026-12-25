"""Asset management, versioned captions and enqueueing audio tools."""
import shutil
import subprocess
from typing import Literal
from fastapi import APIRouter, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, Response
from . import http_limits, media_tools
from .captions import AssetEdit, Sheet, ToolRequest
from .domain import Key, uid
from .store import Conflict


def routes(root, db, get, queue, weights, swap_available):
    api = APIRouter()

    @api.get("/tools")
    def available():
        return dict(voiceswap=swap_available(),isolate=weights.is_file(),formats=list(media_tools.FORMATS))

    @api.post("/assets")
    def upload(file: UploadFile=File()):
        if file.size is None or file.size>http_limits.FILE_LIMIT:
            raise HTTPException(413,"Maximum 64 MiB")
        key = uid()
        try:
            info = media_tools.ingest(file.file,root/key)
        except (ValueError,subprocess.TimeoutExpired) as exc:
            raise HTTPException(422,"Periksa media, durasi dan format / Check media, duration and format") from exc
        name = (file.filename or "Audio").replace("\\","/").split("/")[-1].strip()[:150] or "Audio"
        asset = dict(**AssetEdit(name=name).model_dump(),**info,format="wav")
        db.put("asset",key,asset)
        return get("asset",key)

    @api.get("/assets")
    def assets():
        return db.items("asset")

    @api.put("/assets/{key}")
    def update(key: Key, revision: int, changes: AssetEdit):
        asset = get("asset",key)
        for field in ("id","revision"):
            asset.pop(field)
        db.put("asset",key,asset|changes.model_dump(),revision)
        return get("asset",key)

    @api.get("/assets/{key}/download")
    def download(key: Key):
        item = get("asset",key)
        ext = item.get("format","wav")
        file = root/f"{key}.{ext}"
        if not file.is_file():
            raise HTTPException(404,"Output unavailable")
        return FileResponse(file,filename=f"KimVoice-{key[:8]}.{ext}")

    @api.post("/assets/render/{key}")
    def collect(key: Key):
        job = get("job",key)
        if job["kind"]!="render" or job["state"]!="done":
            raise HTTPException(409,"Render not ready")
        scenes = job["payload"]["project"]["scenes"]
        result = job["result"]
        asset = uid()
        sheet = Sheet(cues=[dict(start=row["start"],end=row["end"],text=scenes[row["index"]]["text"])
                            for row in result["timeline"]])
        shutil.copyfile(root/f"{key}.wav",root/f"{asset}.wav")
        metadata = dict(name=job["title"][:150],duration=result["duration"],category="production")
        db.insert_group([("asset",asset,metadata),("sheet",asset,sheet.model_dump())])
        return get("asset",asset)

    @api.get("/assets/{key}/captions")
    def captions(key: Key):
        get("asset",key)
        try:
            return db.get("sheet",key)
        except KeyError:
            return dict(cues=[],revision=0)

    @api.put("/assets/{key}/captions")
    def save(key: Key, sheet: Sheet, revision: int=Query(ge=0)):
        try:
            sheet.check_length(get("asset",key)["duration"])
        except ValueError as exc:
            raise HTTPException(422,str(exc)) from exc
        db.put("sheet",key,sheet.model_dump(),revision or None)
        return get("sheet",key)

    @api.get("/assets/{key}/captions/{fmt}")
    def export(key: Key, fmt: Literal["srt","vtt","txt"]):
        sheet = Sheet(cues=get("sheet",key)["cues"])
        return Response(sheet.serialize(fmt),media_type="text/vtt" if fmt=="vtt" else "text/plain",
            headers={"Content-Disposition":f'attachment; filename="KimVoice-{key[:8]}.{fmt}"'})

    @api.post("/tools",status_code=202)
    def enqueue(spec: ToolRequest):
        item = get("asset",spec.source)
        if item.get("archived"):
            raise HTTPException(409,"Pulihkan aset / Restore asset first")
        payload = dict(request=spec.model_dump())
        if spec.action=="repair":
            saved = captions(spec.source)
            if saved["cues"]:
                payload["sheet"] = dict(cues=saved["cues"])
        if spec.action=="dub":
            sheet = get("sheet",spec.source)
            if sheet["revision"]!=spec.revision:
                raise Conflict("Muat ulang subtitle / Reload captions")
            payload["sheet"] = dict(cues=sheet["cues"])
        if spec.action in ("dub","voiceswap"):
            if get("voice",spec.voice).get("archived"):
                raise HTTPException(422,"Profil diarsipkan / Archived voice")
        if spec.action=="voiceswap":
            if not swap_available():
                raise HTTPException(409,"Run bash setup-voiceswap.sh")
            if not (root/f"{spec.voice}.wav").is_file():
                raise HTTPException(422,"Rekaman profil hilang / Missing reference recording")
            if item["duration"]<500:
                raise HTTPException(422,"VoiceSwap · minimum 0.5 s")
        if (spec.action=="isolate" or (spec.action=="voiceswap" and spec.isolate)) and not weights.is_file():
            raise HTTPException(409,"Run bash setup-isolation.sh")
        return queue.submit("tool",f"{spec.action} · {item['name']}",payload)

    return api
