import asyncio
from pathlib import Path
import tempfile
from .http_case import LocalAPI
import os

import httpx
import numpy as np
import soundfile as sf

from backend.main import create_app
from backend.config import checkpoint
from backend.domain import Project, normalize
from backend.engine import OmniEngine


class Stub:
    loaded = False
    count = 0

    def synthesize(self, request, prompt, adapter):
        self.count += 1
        return .1*np.sin(np.arange(24000)*.05),24000

    def encode(self, audio, transcript, dest):
        dest.write_text(transcript)
        return transcript

    def release(self):
        pass


class Tests(LocalAPI):
    def test_text(self):
        self.assertEqual(normalize("40 tahun. Empat",{"empat":"émpat"},"id"),"empat puluh tahun. émpat")
        self.assertEqual(normalize("Buku 12.35",{},"id"),"Buku 12.35")
        self.assertEqual(normalize("apel apelku",{"apel":"apél","apél":"X"},"id"),"apél apelku")
        p = Project(title="T",scenes=[dict(text="Apa?”"),dict(text="Baik"),dict(text="Ya",chapter="02")])
        self.assertEqual([p.gap(i) for i in range(3)],[1200,2500,0])

    async def test_flow(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            engine = Stub()
            if os.getenv("KV_REAL"):
                engine = OmniEngine(checkpoint())
                reference = Path(__file__).parent/"fixtures/tes-omnivoice-laki.wav"
            else:
                reference = root/"reference.wav"
                sf.write(reference, *Stub().synthesize({}, None, None))
            app = create_app(root/"kv",engine,"test")
            async with app.router.lifespan_context(app), httpx.AsyncClient(
                    transport=httpx.ASGITransport(app=app),base_url="http://127.0.0.1/voice/api/",
                    headers={"X-Studio":"1"}) as c:
                async def wait(response):
                    self.assertEqual(response.status_code,200,response.text)
                    key = response.json()
                    for _ in range(2000):
                        job = (await c.get("jobs/"+key)).json()
                        if job["state"] in ("done","failed"):
                            self.assertEqual(job["state"],"done",job)
                            return key
                        await asyncio.sleep(.1)
                    self.fail("job timeout")
                voice = await wait(await c.post("reference",data=dict(name="A",transcript="Selamat pagi, ini tes suara."),
                    files={"file":("a.mp3",reference.read_bytes())}))
                self.assertEqual((await c.get("library")).json()["voices"][0]["id"],voice)
                p = dict(title="T",steps=4,enhance=False,scenes=[dict(text="Selamat pagi.",voice=voice),dict(text="Halo!",voice=voice)])
                snap = (await c.post("projects",json=p)).json()
                url = "projects/"+snap["id"]+"?revision=1"
                self.assertEqual((await c.put(url,json=p)).status_code,200)
                self.assertEqual((await c.put(url,json=p)).status_code,409)
                key = await wait(await c.post("render",json=dict(project=p)))
                for ext in ["wav","mp3","srt"]:
                    self.assertTrue((await c.get(f"files/{key}.{ext}")).is_success)
                meta = (await c.get("jobs/"+key)).json()["result"]
                self.assertLess(abs(meta["duration"]-1000*sf.info(root/"kv"/f"{key}.wav").duration),1)
                self.assertEqual(meta["timeline"][1]["start"]-meta["timeline"][0]["end"],700)
                p["enhance"]=True
                p["scenes"][0]["pause"]=123
                await wait(await c.post("render",json=dict(project=p)))
                if isinstance(engine,Stub):
                    self.assertEqual(engine.count,2)
                    await wait(await c.post("render",json=dict(project=p,only=0,force=True)))
                    self.assertEqual(engine.count,3)
                    route = f"jobs/{key}/mix"
                    for changes in ([dict(index=2)], [dict(index=0,trim_end=991)],
                                    [dict(index=0),dict(index=0)], [dict(index=0,voice=voice)]):
                        self.assertEqual((await c.post(route,json={"edits":changes})).status_code,422)
                    mix = await wait(await c.post(route,json={"edits":[
                        dict(index=0,trim_start=100,pause=350),dict(index=1,gain=-6)]}))
                    after = (await c.get("jobs/"+mix)).json()["result"]["timeline"]
                    self.assertEqual([x["clip"] for x in after],[x["clip"] for x in meta["timeline"]])
                    self.assertEqual(after[1]["start"],1250)
                    self.assertEqual((await c.get("jobs/"+key)).json()["result"],meta)
                    self.assertEqual(engine.count,3)
                    p["steps"]=8
                    await wait(await c.post("render",json=dict(project=p,only=0)))
                    self.assertEqual(engine.count,4)
                    edit = dict(name="Narator",category="VO",favorite=True,archived=True)
                    url = f"voices/{voice}?revision=1"
                    updated = (await c.put(url,json=edit)).json()
                    self.assertTrue(updated["favorite"])
                    self.assertEqual(updated["transcript"],"Selamat pagi, ini tes suara.")
                    self.assertEqual((await c.put(url,json=edit)).status_code,409)
                    self.assertEqual((await c.post("takes",json=dict(project=p,only=0,count=9))).status_code,422)
                    await wait(await c.post("takes",json=dict(project=p,only=0,count=2)))
                    preview=(await c.post("preview",json=dict(project=p,only=0))).json()
                    self.assertEqual(len(preview["takes"]),3)
                    p["scenes"][0]["take"]=preview["takes"][-1]["take"]
                    await wait(await c.post("render",json=dict(project=p,only=0)))
                    self.assertEqual(engine.count,6)
                else:
                    await wait(await c.post("design",json=dict(name="B",design="female, young adult")))
