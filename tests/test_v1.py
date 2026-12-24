import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import httpx
from backend.main import create_app
from backend.providers import local_url
from backend.developer import Developer
from backend.store import SQLite
from backend.requests_v1 import Speech
from integrations.studio import align
from fastapi import HTTPException
from .http_case import LocalAPI
from .test_flow import Stub


class Public(LocalAPI):
    async def asyncSetUp(self):
        await super().asyncSetUp()
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        self.engine = Stub()
        self.laras = Stub()
        self.laras.url = "http://127.0.0.1:8080"
        self.laras.version = "fake"
        app = create_app(self.path,self.engine,"base",providers={"laras":self.laras})
        await self.enterAsyncContext(app.router.lifespan_context(app))
        self.client = await self.enterAsyncContext(httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),base_url="http://localhost"))
        self.admin = {"X-Studio":"1"}
        self.dashboard = "/voice/api/developer"
        self.key = (await self.client.post(self.dashboard+"/keys",headers=self.admin,json={"name":"test"})).json()
        self.auth = {"Authorization":"Bearer "+self.key["token"]}

    async def wait(self,key):
        for _ in range(100):
            data = (await self.client.get("/api/v1/jobs/"+key,headers=self.auth)).json()
            if data["status"] in ("done","failed","cancelled"):
                return data
            await asyncio.sleep(.03)
        self.fail("timeout")

    async def test_token_and_audit(self):
        url="/api/v1/voices"
        self.assertEqual((await self.client.get(url)).status_code,401)
        self.assertEqual((await self.client.get(url,headers=self.auth)).status_code,200)
        self.assertEqual((await self.client.get(self.dashboard,headers=self.auth)).status_code,403)
        r=await self.client.post("/api/v1/speech",headers=self.auth,json={"text":"private script","voice_id":"missing"})
        self.assertEqual(r.status_code,422)
        stats=await self.client.get(self.dashboard,headers=self.admin)
        self.assertNotIn("private script",stats.text)
        self.assertNotIn(self.key["token"],stats.text)
        self.assertTrue(stats.json()["keys"][0]["last"])
        await self.client.delete(self.dashboard+"/keys/"+self.key["id"],headers=self.admin)
        self.assertEqual((await self.client.get(url,headers=self.auth)).status_code,401)

    async def test_batch_and_provider_cache(self):
        body=dict(chapters=[dict(title="First",text="Halo."),dict(title="Second",text="Halo.")],enhance=False)
        for model in ("omnivoice","laras","omnivoice"):
            r=await self.client.post("/api/v1/speech/batch",headers=self.auth,json=dict(**body,model=model))
            self.assertEqual(r.status_code,202,r.text)
            job=await self.wait(r.json()["job_id"])
            self.assertEqual(job["status"],"done")
            for fmt,link in job["files"].items():
                res=await self.client.get(link,headers=self.auth)
                self.assertEqual(res.status_code,200)
                if fmt=="json":
                    self.assertEqual([x["chapter"] for x in res.json()["cues"]],["First","Second"])
                    self.assertEqual(res.json()["duration"],4500)
        self.assertEqual((self.engine.count,self.laras.count),(1,1))
        for bad in (dict(text=" "),dict(text="x",model="laras",language="en"),dict(text="x",model="remote")):
            res=await self.client.post("/api/v1/speech",json=bad,headers=self.auth)
            self.assertEqual(res.status_code,422,res.text)
        self.assertEqual([s.text for s in Speech(text="Dr. Ali. Apa?").plan(None).scenes],["Dr. Ali.","Apa?"])

    async def test_delivery_and_retry(self):
        for url in ("https://example.com","http://127.0.0.1:82@evil.com","file:///tmp/test"):
            with self.assertRaises(ValueError):
                local_url(url)
        await self.client.post(self.dashboard+"/hooks",headers=self.admin,json={"url":"http://127.0.0.1:19999/hook"})
        dev=Developer(SQLite(self.path/"kimvoice.sqlite3"))
        calls=[]
        async def remote(req):
            calls.append(req)
            return httpx.Response(503 if len(calls)==1 else 204)
        client=httpx.AsyncClient(transport=httpx.MockTransport(remote))
        with patch("backend.developer.httpx.AsyncClient",return_value=client):
            task=asyncio.create_task(dev.deliver())
            try:
                for i in range(2):
                    await dev.events.put(dict(event_id=str(i),job_id="a",kind="render",status="done"))
                await asyncio.wait_for(dev.events.join(),3)
            finally:
                task.cancel()
                await asyncio.gather(task,return_exceptions=True)
        self.assertEqual([x.headers["X-KimVoice-Event"] for x in calls],["0","0","1"])
        self.assertEqual([d["status"] for d in dev.delivery],[204,204])

    def test_revision_alignment(self):
        spec={"chapters":[dict(id=k,cues=[dict(text=k,visual="art")]) for k in ("a","b")]}
        rows=[dict(chapter=k,text=k,start=i*1250,end=i*1250+1000,gap=250) for i,k in enumerate("ab")]
        out=align(spec,{"cues":rows},"voice")
        self.assertEqual(out["chapters"][1]["cues"][0],dict(text="b",visual="art",start=0,end=1000))
        self.assertEqual(out["chapters"][0]["duration"],1250)
        with self.assertRaises(HTTPException):
            align(spec,{"cues":rows[::-1]},"voice")

    async def test_laras_offline_then_retry(self):
        project = Speech(text="Tes.",model="laras").plan(None)
        response = await self.client.post("/voice/api/takes",headers=self.admin,
            json=dict(project=project.model_dump(mode="json"),only=0))
        self.assertEqual(response.status_code,422)
        self.assertIn("OmniVoice",response.text)
        with patch.object(self.laras,"synthesize",side_effect=ValueError("offline")):
            ticket = await self.client.post("/api/v1/speech",headers=self.auth,
                json=dict(text="Tes.",model="laras",enhance=False))
            key = ticket.json()["job_id"]
            self.assertEqual((await self.wait(key))["status"],"failed")
        retry = await self.client.post(f"/api/v1/jobs/{key}/retry",headers=self.auth)
        new = retry.json()["job_id"]
        self.assertNotEqual(key,new)
        self.assertEqual((await self.wait(new))["status"],"done")
        self.assertEqual(self.engine.count,0)
        self.assertEqual((await self.client.post(f"/api/v1/jobs/{new}/retry",headers=self.auth)).status_code,409)

    async def test_video_offline(self):
        from fastapi import FastAPI
        from backend.video import bridge

        def offline(request):
            raise httpx.ConnectError("offline",request=request)

        app = FastAPI()
        app.include_router(bridge("http://127.0.0.1:8765",httpx.MockTransport(offline)))
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url="http://localhost") as client:
            response = await client.get("/voice/api/v1/video/projects")
        self.assertEqual(response.status_code,503)

    async def test_upload_boundaries(self):
        consumed = False
        async def must_not_read():
            nonlocal consumed
            consumed = True
            yield b"untrusted"
        response = await self.client.post("/api/v1/voices/clone",content=must_not_read(),
            headers={"content-type":"multipart/form-data; boundary=test"})
        self.assertEqual(response.status_code,401)
        self.assertFalse(consumed)

        async def chunks():
            yield b"--test\r\n"
            yield b"a"*100
        with patch("backend.http_limits.BODY_LIMIT",32):
            app = create_app(self.path,self.engine,"base")
            limited = await self.enterAsyncContext(httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app),base_url="http://localhost"))
            for route in ("reference","analyze","assets"):
                for body in (b"x"*64,chunks()):
                    res=await limited.post("/voice/api/"+route,content=body,
                        headers={**self.admin,"content-type":"multipart/form-data; boundary=test"})
                    self.assertEqual(res.status_code,413,res.text)
        with patch("backend.http_limits.FILE_LIMIT",16):
            res=await self.client.post("/api/v1/voices/clone",headers=self.auth,data={"name":"Check"},
                files={"file":("test.wav",b"x"*17)})
            self.assertEqual(res.status_code,413,res.text)
        self.assertEqual(list(self.path.glob("*.wav")),[])

    def test_sentence_boundaries_match_editor(self):
        import json
        from backend.requests_v1 import sentences
        fixtures = Path(__file__).resolve().parents[1]/"frontend"/"segmentation.json"
        for text, expected in json.loads(fixtures.read_text()):
            self.assertEqual(list(sentences(text)),expected)
