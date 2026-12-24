import json
from pathlib import Path
from tempfile import TemporaryDirectory
from .http_case import LocalAPI
import httpx
from fastapi import FastAPI
from backend.main import create_app
from backend.video import bridge
from .test_flow import Stub


class Standalone(LocalAPI):
    async def test_independent_service(self):
        with TemporaryDirectory() as directory:
            path = Path(directory)
            app = create_app(path/"data", Stub(), "test",web=path)
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                         base_url="http://127.0.0.1:7863") as c:
                self.assertFalse((await c.get("/health")).json()["ui"])
                self.assertEqual((await c.get("/")).headers["location"],"/voice/")
                self.assertEqual((await c.get("/voice/api/library")).json()["projects"],[])
                self.assertEqual((await c.post("/voice/api/load")).status_code,403)
                self.assertEqual((await c.get("/health",headers={"Host":"external.test"})).status_code,403)
                self.assertEqual((await c.get("/voice/api/v1/video/projects")).status_code,404)

    async def test_web_mount_does_not_hide_api(self):
        with TemporaryDirectory() as directory:
            web = Path(directory)/"frontend"
            web.mkdir()
            (web/"index.html").write_text("test index")
            app = create_app(Path(directory)/"storage", Stub(), "test",web=web)
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                         base_url="http://localhost:7863") as c:
                self.assertEqual((await c.get("/voice/")).text,"test index")
                self.assertTrue((await c.get("/health")).json()["ui"])
                self.assertEqual((await c.get("/voice/api/library")).json()["model"],"test")

    async def test_video_boundary(self):
        with self.assertRaises(ValueError):
            bridge("http://external.test")
        project = {"title":"Example","chapters":[]}
        def remote(req):
            self.assertEqual(req.headers["X-Studio"],"1")
            self.assertEqual(req.url.path, "/api/projects")
            if req.method=="POST":
                self.assertEqual(json.loads(req.content),project)
                return httpx.Response(200,json={"id":"test"})
            return httpx.Response(200,json=[project])
        app = FastAPI()
        app.include_router(bridge("http://localhost:8765",httpx.MockTransport(remote)))
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                     base_url="http://localhost/voice/api/v1/video/") as c:
            self.assertEqual((await c.get("projects")).json(),[project])
            result = await c.post("projects",json={**project,"audio_job":"local"})
            self.assertEqual(result.json(),{"id":"test"})
