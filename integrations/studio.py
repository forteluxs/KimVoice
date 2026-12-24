"""Loopback HTTP gateway for the unmodified KimvidGen Studio and KimVoice v1."""
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, Response, StreamingResponse
from starlette.background import BackgroundTask
from pydantic import BaseModel, Field

from backend.providers import local_url
from backend.http_limits import BODY_LIMIT

HERE=Path(__file__).resolve().parent
ID=r"[0-9a-f]{32}"


class Choice(BaseModel):
    project: str = Field(pattern=f"^{ID}$")
    voice: str | None = None
    style: str = "original"
    model: str = "omnivoice"
    language: str = "id"
    speed: float = Field(1,ge=.6,le=1.5)
    contextual: bool = True
    preview: bool = False


class Sync(BaseModel):
    project: str = Field(pattern=f"^{ID}$")
    revision: int
    job: str = Field(pattern=f"^{ID}$")


def cues(spec):
    return [cue for ch in spec["chapters"] for cue in ch["cues"]]


def align(spec, result, job):
    rows=result["cues"]
    if [(x["text"],x["chapter"]) for x in rows] != [
            (cue["text"].strip(),ch["id"]) for ch in spec["chapters"] for cue in ch["cues"]]:
        raise HTTPException(409,"Naskah berubah / Script changed")
    i=0
    for ch in spec["chapters"]:
        offset=rows[i]["start"]
        for cue in ch["cues"]:
            row=rows[i]
            cue.update(start=row["start"]-offset,end=row["end"]-offset)
            i+=1
        ch["duration"]=row["end"]+row["gap"]-offset
    spec["audio_job"]=job
    return spec


def create(video,voice,key,folder):
    app=FastAPI(max_body_size=BODY_LIMIT,docs_url=None,redoc_url=None,openapi_url=None)
    video,voice=local_url(video),local_url(voice)+"/api/v1"
    folder.mkdir(exist_ok=True,parents=True,mode=0o700)
    auth={"Authorization":"Bearer "+key}
    studio={"X-Studio":"1"}

    @app.middleware("http")
    async def guard(request:Request,call_next):
        if request.url.hostname not in ("localhost","127.0.0.1") or (
            request.method not in ("GET","HEAD") and request.headers.get("x-studio")!="1"):
            return Response(status_code=403)
        try:
            return await call_next(request)
        except httpx.HTTPError:
            return Response('{"detail":"KimVoice / KimvidGen offline"}',503,media_type="application/json")

    async def api(path,body=None,method="GET",kv=False):
        async with httpx.AsyncClient(trust_env=False,timeout=20) as client:
            r=await client.request(method,(voice if kv else video)+path,headers=auth if kv else studio,json=body)
            if not r.is_success:
                raise HTTPException(r.status_code,"Periksa koneksi, kunci API, teks atau revisi / Check service, key, script or revision")
            return r.json()

    @app.get("/kv/options")
    async def options():
        return dict(voices=await api("/voices",kv=True),models=await api("/models",kv=True),
                    projects=await api("/api/projects"))

    @app.post("/kv/render")
    async def render(req:Choice):
        project=await api("/api/projects/"+req.project)
        spec=project["spec"]
        if project["archived"] or any(not c["text"].strip() or len(c["text"])>2000 for c in cues(spec)):
            raise HTTPException(422,"Gunakan proyek aktif dan cue 1–2000 karakter / Check project and cue lengths")
        scenes=[dict(text=c["text"],chapter=ch["id"],voice=req.voice,speed=req.speed,
                     visual=c.get("visual",""),direction=c.get("voice",""),rule=ch.get("rule",""))
                for ch in spec["chapters"] for c in ch["cues"]]
        body=dict(title=spec["title"],scenes=scenes[:1] if req.preview else scenes,
                  language=req.language,narration=req.style,provider=req.model,
                  contextual=req.contextual,curious_questions=True)
        return dict(**await api("/speech/project",body,"POST",True),revision=project["revision"])

    @app.get("/kv/jobs/{job}")
    async def status(job:str):
        if not re.fullmatch(ID,job):
            raise HTTPException(404)
        return await api("/jobs/"+job,kv=True)

    async def audio(job):
        dest=folder/(job+".wav")
        if not dest.exists():
            async with httpx.AsyncClient(trust_env=False,timeout=60) as client:
                async with client.stream("GET",voice+"/audio/"+job,headers=auth) as r:
                    if r.status_code!=200:
                        raise HTTPException(r.status_code,"Audio unavailable")
                    with NamedTemporaryFile(dir=folder,delete=False) as f:
                        tmp=Path(f.name)
                        try:
                            async for block in r.aiter_bytes():
                                f.write(block)
                            f.close()
                            tmp.replace(dest)
                        finally:
                            tmp.unlink(missing_ok=True)
        return dest

    @app.get("/voice/api/files/{job}.wav")
    async def wav(job:str):
        if not re.fullmatch(ID,job):
            raise HTTPException(404)
        return FileResponse(await audio(job))

    @app.post("/kv/sync")
    async def sync(req:Sync):
        path="/api/projects/"+req.project
        project=await api(path)
        if project["revision"]!=req.revision or project["archived"]:
            raise HTTPException(409,"Revisi berubah / Revision changed")
        spec=align(project["spec"],await api("/timeline/"+req.job,kv=True),req.job)
        await audio(req.job)
        return await api(path+"?revision="+str(req.revision),spec,"PUT")

    @app.get("/kimvoice.js")
    def controls():
        return FileResponse(HERE/"studio.js",media_type="text/javascript")

    @app.api_route("/{path:path}",methods=["GET","HEAD","POST","PUT"])
    async def proxy(path:str,request:Request):
        if not re.fullmatch(r"(?:|index\.html|app\.js|style\.css|movie|art/[a-z]+|api/material|api/projects(?:/"+ID+r"(?:/(?:duplicate|archive|restore))?)?)",path):
            raise HTTPException(404)
        headers=dict(studio)
        for h in ("range","content-type"):
            if h in request.headers:
                headers[h]=request.headers[h]
        client=httpx.AsyncClient(trust_env=False,timeout=30)
        try:
            req=client.build_request(request.method,video+"/"+path,params=request.query_params,
                                     headers=headers,content=await request.body())
            result=await client.send(req,stream=True)
            if path in ("","index.html"):
                html=(await result.aread()).decode()
                return HTMLResponse(html.replace("</head>",'<script defer src="/kimvoice.js"></script></head>'),
                                    status_code=result.status_code)
            headers={k:v for k,v in result.headers.items() if k in
                     ("content-range","accept-ranges","content-type","content-length","content-encoding")}
            return StreamingResponse(result.aiter_raw(),status_code=result.status_code,headers=headers,
                                     background=BackgroundTask(client.aclose))
        except BaseException:
            await client.aclose()
            raise
        finally:
            if path in ("","index.html"):
                await client.aclose()
    return app


if __name__=="__main__":
    import uvicorn
    app=create(os.getenv("KIMVIDGEN_URL","http://127.0.0.1:8765"),
               os.getenv("KIMVOICE_URL","http://127.0.0.1:7863"),os.environ["KIMVOICE_API_KEY"],
               Path(os.getenv("KIMVOICE_VIDEO_DATA",HERE.parent/"storage"/"video-cache")))
    uvicorn.run(app,host="127.0.0.1",port=int(os.getenv("KIMVOICE_VIDEO_PORT","8766")))
