"""Optional loopback bridge to the KimvidGen HTTP API."""
from urllib.parse import urlsplit
import httpx
from fastapi import APIRouter, HTTPException
from .domain import Key


def bridge(url, transport=None):
    parsed = urlsplit(url)
    if parsed.scheme != "http" or parsed.hostname not in {"localhost","127.0.0.1","::1"}:
        raise ValueError("KIMVIDGEN_URL requires an HTTP loopback address")
    router = APIRouter(prefix="/voice/api/v1/video")

    async def relay(path="", body=None):
        try:
            async with httpx.AsyncClient(transport=transport, timeout=5, trust_env=False) as client:
                res = await client.request("GET" if body is None else "POST",
                    url.rstrip("/")+"/api/projects"+path, json=body, headers={"X-Studio":"1"})
                if res.is_error:
                    raise HTTPException(res.status_code, "KimvidGen rejected the request")
                return res.json()
        except (httpx.HTTPError, ValueError) as error:
            raise HTTPException(503,"KimvidGen tidak tersedia / KimvidGen unavailable") from error

    @router.get("/projects")
    async def projects():
        return await relay()

    @router.get("/projects/{key}")
    async def read(key: Key):
        return await relay("/"+key)

    @router.post("/projects")
    async def create(spec: dict):
        # The old Studio resolves audio_job against its own disk, not this server.
        spec.pop("audio_job", None)
        return await relay(body=spec)

    @router.post("/publish/{key}")
    async def publish(key: Key, spec: dict):
        # The gateway resolves audio_job through KimVoice v1 on its own origin.
        return await relay(body={**spec,"audio_job":key})

    return router
