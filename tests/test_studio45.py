import io
import tempfile
from pathlib import Path
from unittest.mock import Mock
import unittest

import httpx
import numpy as np
import soundfile as sf

from backend.audio import RATE
from backend.domain import Project, Scene, Render
from backend.intelligence import intent, review
from backend.main import create_app
from backend.mastering import envelope
from backend.service import Production
from backend.store import SQLite
from .http_case import LocalAPI
from .test_flow import Stub


class Planning(unittest.TestCase):
    def test_intonation_and_manual_override(self):
        scene = Scene(text="Jus apel.",pause=302)
        short = Scene(text="Mengapa demikian?")
        p = Project(title="Test",scenes=[scene,short],natural=True)
        self.assertEqual(p.speech(scene)["text"],"jus apél.")
        self.assertEqual(scene.text,"Jus apel.")
        self.assertEqual(p.gap(0),302)
        scene.pause=None
        self.assertEqual(p.gap(0),1200)
        self.assertEqual(intent(short.text),"question")
        self.assertLess(p.speech(short)["speed"],.92)
        self.assertTrue(p.intonation(short))
        p.dictionary={"apel":"apèl"}
        self.assertEqual(p.speech(scene)["text"],"Jus apèl.")
        scene.reading="Manual"
        self.assertEqual(p.speech(scene)["text"],"Manual")
        self.assertEqual(intent("Semoga kita bersyukur."),"reflective")

    def test_review(self):
        stats = dict(speech_ms=1100,gaps=[],clipped=0,pitch=150)
        self.assertEqual(review(stats,"Saya mau makan","Saya makan",155),["missing"])
        self.assertEqual(review(stats,"Saya makan","Saya saya makan",155),["repeat"])
        self.assertEqual(review(stats,"Apél","apel",155),[])
        stats.update(gaps=[2000],clipped=25)
        self.assertEqual(review(stats,"x",None,240),["drift","peak","silence"])

    def test_one_retry_and_take_lock(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            stub = Stub()
            stub.transcribe=Mock(side_effect=["Hai","Kita semua","Hai"])
            svc = Production(root,SQLite(root/"db"),stub,"test")
            p = Project(title="Retry",quality="asr",repair=True,enhance=False,
                        scenes=[Scene(text="Kita semua"),Scene(text="Halo",take="b"*32)])
            result = svc.render("a"*32,Render(project=p),lambda *_:None)
            self.assertTrue(result["checks"][0]["replaced"])
            self.assertNotIn("replaced",result["checks"][1])
            self.assertEqual(stub.count,3)

    def test_duck_release(self):
        active,state = envelope(np.ones(RATE)*.2,0)
        silent,_ = envelope(np.zeros(RATE),state)
        self.assertGreater(active[-1],.99)
        self.assertAlmostEqual(active[-1],silent[0],places=3)
        self.assertLess(silent[-1],.04)


class Studio(LocalAPI):
    async def asyncSetUp(self):
        await super().asyncSetUp()
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.stub=Stub()
        app=create_app(self.root,self.stub,"base")
        await self.enterAsyncContext(app.router.lifespan_context(app))
        self.c=await self.enterAsyncContext(httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
            base_url="http://localhost/voice/api/",headers={"X-Studio":"1"}))

    async def result(self,key):
        import asyncio
        for _ in range(120):
            job=(await self.c.get("jobs/"+key)).json()
            if job["state"]=="done":
                return job
            self.assertNotEqual(job["state"],"failed",job.get("error"))
            await asyncio.sleep(.03)
        self.fail("Timeout")

    def sound(self):
        buf=io.BytesIO()
        sf.write(buf,np.sin(2*np.pi*200*np.arange(RATE)/RATE)*.4,RATE,format="WAV")
        return {"file":("demo.bin",buf.getvalue())}

    async def test_reference_and_breaths(self):
        r=await self.c.post("analyze",files=self.sound(),data={"transcript":"Baca ini"})
        self.assertEqual(r.json()["wpm"],120)
        self.assertAlmostEqual(r.json()["pitch"],200,delta=1)
        bad=await self.c.post("assets",files={"file":("fake.wav",b"bad")})
        self.assertEqual(bad.status_code,422)
        text="Ketika kita mulai membaca cerita, mari kita dengarkan."
        p=dict(title="Demo",scenes=[dict(text=text,pause=900),dict(text=text,reading="manual")])
        rows=(await self.c.post("breaths",json=p)).json()
        self.assertEqual([x["pause"] for x in rows],[250,900,None])
        self.assertEqual(rows[-1]["text"],text)
        self.assertEqual(" ".join(x["text"] for x in rows[:2]),text)

    async def test_master_preserves_source_and_time(self):
        key=(await self.c.post("render",json=dict(project=dict(title="Demo",enhance=False,
            scenes=[dict(text="Hai"),dict(text="Tes")])))).json()
        source=await self.result(key)
        old=(self.root/f"{key}.wav").read_bytes()
        asset=(await self.c.post("assets",files=self.sound())).json()["id"]
        clip=dict(asset=asset,kind="music",start=0,length=2700,fade_in=300,fade_out=300,loop=True,gain=6)
        body=dict(voice_gain=2,duck=12,layers=[clip])
        url=f"jobs/{key}/master"
        first=await self.result((await self.c.post(url,json=body)).json())
        second=await self.result((await self.c.post(f"jobs/{first['id']}/master",json=body)).json())
        self.assertEqual(second["payload"]["master_source"],key)
        self.assertEqual(second["result"]["timeline"],source["result"]["timeline"])
        self.assertEqual(self.stub.count,2)
        self.assertEqual((self.root/f"{key}.wav").read_bytes(),old)
        a,b=[self.root/(x["id"]+".wav") for x in [first,second]]
        self.assertEqual(a.read_bytes(),b.read_bytes())
        data,sr=sf.read(a)
        self.assertEqual(len(data),round(sr*2.7))
        self.assertLessEqual(np.max(abs(data)),.881)
        self.assertGreater(np.max(abs(data[sr:sr+5000])),.1)
        self.assertEqual(a.with_suffix(".srt").read_bytes(),(self.root/f"{key}.srt").read_bytes())
        for change in (dict(start=1),dict(loop=False),dict(fade_in=2700),dict(asset="../")):
            bad=await self.c.post(url,json={**body,"layers":[{**clip,**change}]})
            self.assertEqual(bad.status_code,422,bad.text)
