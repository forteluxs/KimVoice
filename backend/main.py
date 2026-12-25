"""Standalone KimVoice composition root."""
import os
from fastapi import FastAPI, Request
from fastapi.responses import PlainTextResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
import uvicorn

from .api import install
from . import http_limits
from .config import ROOT, checkpoint, directory
from .engine import OmniEngine
from .video import bridge
from .providers import Laras
from .voxcpm2 import VoxCPM2


def create_app(storage, engine, version, web=ROOT/"frontend/dist", video_url=None, providers=None):
    app = FastAPI(max_body_size=http_limits.BODY_LIMIT, title="KimVoice", version="1.0", docs_url="/docs", redoc_url=None)

    @app.middleware("http")
    async def local_only(request: Request, call_next):
        if request.url.hostname not in {"localhost", "127.0.0.1", "::1"}:
            return PlainTextResponse("Loopback only",403)
        if request.method not in ("GET","HEAD") and not request.url.path.startswith("/api/v1/") and request.headers.get("X-Studio")!="1":
            return PlainTextResponse("X-Studio required",403)
        return await call_next(request)

    @app.get("/health")
    def health():
        return {"ok":True,"model":version,"loaded":engine.loaded,"ui":(web/"index.html").is_file(),
                "video":video_url}

    @app.get("/")
    def index():
        return RedirectResponse("/voice/")

    install(app, storage, engine, version, providers)
    if video_url:
        app.include_router(bridge(video_url))
    if (web/"index.html").is_file():
        app.mount("/voice",StaticFiles(directory=web,html=True))
    else:
        @app.get("/voice/")
        def missing_ui():
            return PlainTextResponse(f"Run bash {ROOT}/build.sh to build the UI.",503)
    return app


class StudioServer(uvicorn.Server):
    async def shutdown(self, sockets=None):
        # ASGI lifespan shutdown comes after Uvicorn waits for streams to finish.
        self.config.app.state.begin_shutdown()
        await super().shutdown(sockets=sockets)


def main():
    path = checkpoint()
    laras = os.getenv("KIMVOICE_LARAS_URL","http://127.0.0.1:8080")
    providers = {"laras":Laras(laras)} if laras else {}
    vox = VoxCPM2()
    if vox.available():
        providers["voxcpm2"] = vox
    app = create_app(directory("KIMVOICE_DATA","storage"), OmniEngine(path),path.name,
                     providers=providers,
                     video_url=os.getenv("KIMVIDGEN_URL","http://127.0.0.1:8765"))
    config = uvicorn.Config(app, host="127.0.0.1", port=int(os.getenv("KIMVOICE_PORT","7863")),
                            timeout_graceful_shutdown=10)
    StudioServer(config).run()


if __name__=="__main__":
    main()
