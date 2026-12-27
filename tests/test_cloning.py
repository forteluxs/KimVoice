import asyncio
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

import httpx
import numpy as np
import soundfile as sf

from backend.audio import RATE
from backend.cloning.policy import Build, representatives, select_reference
from backend.cloning.segments import windows
from backend.cloning.studio import CloneStudio
from backend.jobs import Cancelled
from backend.domain import Project, Scene
from backend.main import create_app
from .http_case import LocalAPI
from .test_flow import Stub


class Policy(unittest.TestCase):
    def test_clip_boundaries(self):
        self.assertEqual(list(windows(np.zeros(500))),[])
        self.assertEqual(list(windows(np.ones(299))),[])
        spans = list(windows(np.r_[np.ones(410),np.zeros(100),np.ones(440)]))
        self.assertEqual(len(spans),2)
        self.assertLess(spans[0][1],510)
        self.assertTrue(all(300<=b-a<=1000 for a,b in spans))

    def test_cancelled_build_and_database_rollback(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            repo = Mock()
            clip = dict(id="a"*32,transcript="Hai.",language="id",style="neutral")
            source = root/(clip["id"]+".wav")
            source.write_bytes(b"original")
            repo.get.return_value = dict(result=dict(clips=[dict(**clip,speaker=1,score=90)]))
            service = CloneStudio(root,repo,Engine(),None,None,None,None,None)
            def cancel(i,total):
                if i:
                    raise Cancelled()
            with self.assertRaises(Cancelled):
                service.build("b"*32,dict(scan="c"*32,name="X",choices=[clip]),cancel)
            repo.insert_group.assert_not_called()
            self.assertEqual(list(root.iterdir()),[source])
            with TemporaryDirectory(dir=root) as tmp:
                stage = Path(tmp)
                (stage/"out.pt").write_bytes(b"prompt")
                repo.insert_group.side_effect = RuntimeError("database unavailable")
                with self.assertRaises(RuntimeError):
                    service.publish(stage,[("voice","b"*32,{})])
                self.assertFalse((root/"out.pt").exists())
                self.assertEqual(source.read_bytes(),b"original")

    def test_balanced_shortlist(self):
        rows = [dict(speaker=i//24,score=95 if i<24 else 82,start=i) for i in range(48)]
        picks = representatives(rows)
        self.assertEqual(len(picks),12)
        self.assertEqual(sum(r["speaker"]==1 for r in picks),6)
        self.assertEqual([r["start"] for r in picks[:4]],[0,24,23,47])

    def test_language_then_style(self):
        rows = [dict(language="en",style="question"),dict(language="id",style="neutral"),
                dict(language="id",style="question")]
        self.assertIs(select_reference(rows,"id",Scene(text="Mengapa?")),rows[2])
        self.assertIs(select_reference(rows,"en",Scene(text="Hello.")),rows[0])
        self.assertIs(select_reference(rows,"id",Scene(text="Halo.")),rows[1])

    def test_cannot_mix_speakers_or_repeat_ids(self):
        choices = [dict(id=c*32,transcript="Hi.",language="en",style="neutral") for c in "ab"]
        spec = Build(scan="c"*32,name="Test",choices=choices)
        with self.assertRaises(ValueError):
            spec.selected([dict(id=c["id"],speaker=i,score=100) for i,c in enumerate(choices)])
        with self.assertRaises(ValueError):
            Build(scan="c"*32,name="Test",choices=choices[:1]*2)


class Engine(Stub):
    def __init__(self):
        self.prompts = []

    def identify(self,x,rate,language):
        return "Halo.","id"

    def synthesize(self,request,prompt,adapter):
        self.prompts.append(prompt.stem)
        return super().synthesize(request,prompt,adapter)


class Pipeline(LocalAPI):
    async def asyncSetUp(self):
        await super().asyncSetUp()
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.engine = Engine()
        with patch("backend.api.directory",return_value=self.root),patch(
                "backend.api.WeSpeaker") as speaker:
            speaker.return_value.signature.return_value = np.array([1.,0.])
            app = create_app(self.root,self.engine,"test")
        await self.enterAsyncContext(app.router.lifespan_context(app))
        self.c = await self.enterAsyncContext(httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),base_url="http://localhost/voice/api/",
            headers={"X-Studio":"1"}))

    async def wait(self,ticket):
        self.assertTrue(ticket.is_success,ticket.text)
        for _ in range(300):
            job = (await self.c.get("jobs/"+ticket.json())).json()
            if job["state"]=="done":
                return job["result"]
            self.assertNotEqual(job["state"],"failed",job.get("error"))
            await asyncio.sleep(.03)
        self.fail("job timeout")

    async def test_scan_profile_routing_and_training(self):
        buf = BytesIO()
        x = .18*np.sin(np.arange(RATE*4)*.05)
        sf.write(buf,np.r_[x,np.zeros(RATE),x*.7],RATE,format="WAV")
        ticket = await self.c.post("cloning/scan",files={"file":("data.bin",buf.getvalue())},data={"speakers":1})
        scan = await self.wait(ticket)
        self.assertEqual(len(scan["clips"]),2)
        choices = [dict(id=r["id"],language="id",transcript="Halo.",style=style)
                   for r,style in zip(scan["clips"],["neutral","question"])]
        spec = dict(scan=ticket.json(),name="Test",choices=choices,test="Halo.")
        bad = await self.c.post("cloning/build",json=spec|dict(choices=[choices[0]|dict(id="c"*32)]))
        self.assertEqual(bad.status_code,422)
        report = await self.wait(await self.c.post("cloning/build",json=spec))
        self.assertEqual(len(report["rows"]),2)
        voices = (await self.c.get("library")).json()["voices"]
        self.assertEqual(len(voices),1)
        refs = voices[0]["references"]
        self.assertEqual(refs[0]["id"],report["rows"][report["best"]]["reference"])
        samples = [r["id"] for r in refs]
        check = await self.c.post("training/check",json=dict(samples=samples))
        self.assertTrue(check.is_success,check.text)
        self.assertEqual(len(check.json()["samples"]),2)
        source = Scene(text="Apa?",voice=report["voice"],reading="Sama.",speed=1)
        p = Project(title="Test",enhance=False,scenes=[source])
        for text,speed,style in [("Apa?",1,"question"),("Apa.",.92,"neutral")]:
            p.scenes[0].text,p.scenes[0].speed = text,speed
            body = dict(project=p.model_dump(),only=0)
            preview = (await self.c.post("preview",json=body)).json()
            self.assertEqual(preview["reference"]["style"],style)
            await self.wait(await self.c.post("render",json=body))
            self.assertEqual(self.engine.prompts[-1],preview["reference"]["id"])
        self.assertNotEqual(*self.engine.prompts[-2:])

    async def test_invalid_media(self):
        r = await self.c.post("cloning/scan",files={"file":("invalid.wav",b"invalid")})
        self.assertEqual(r.status_code,422)
        self.assertFalse(list(self.root.glob("*.wav")))
