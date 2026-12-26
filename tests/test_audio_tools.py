import asyncio
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import httpx
import numpy as np
import soundfile as sf
from pydantic import ValidationError

from backend import audio
from backend.captions import Sheet, timed_chunks
from backend.main import create_app
from backend.store import SQLite, Conflict
from backend.workshop import recognize
from .http_case import LocalAPI
from .test_flow import Stub


class TimedEngine(Stub):
    def segments(self, samples, rate, language):
        return [{"text":" Tes.","timestamp":(0,None)}]


class Tools(LocalAPI):
    async def asyncSetUp(self):
        await super().asyncSetUp()
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.engine = TimedEngine()
        with patch("backend.api.OpenVoice") as provider:
            self.swap = provider.return_value
            self.swap.available.return_value = False
            with patch("backend.api.directory",return_value=self.root):
                app = create_app(self.root,self.engine,"test")
        await self.enterAsyncContext(app.router.lifespan_context(app))
        self.c = await self.enterAsyncContext(httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),base_url="http://localhost/voice/api/",
            headers={"X-Studio":"1"}))
        buf = BytesIO()
        sf.write(buf,.2*np.sin(np.arange(24000)*.08),audio.RATE,format="WAV")
        r = await self.c.post("assets",files={"file":("../../audio.bin",buf.getvalue())})
        self.assertEqual(r.status_code,200,r.text)
        self.item = r.json()
        self.key = self.item["id"]
        self.base = "assets/"+self.key
        self.route = self.base+"/captions"

    async def wait(self, ticket):
        self.assertTrue(ticket.is_success,ticket.text)
        for _ in range(200):
            job = (await self.c.get("jobs/"+ticket.json())).json()
            if job["state"]=="done":
                return job["result"]
            self.assertNotEqual(job["state"],"failed",job.get("error"))
            await asyncio.sleep(.025)
        self.fail("timeout")

    async def run_tool(self, action, **params):
        return await self.wait(await self.c.post("tools",json=dict(action=action,source=self.key,**params)))

    async def test_long_transcript_and_summary(self):
        data = (self.root/f"{self.key}.wav").read_bytes()
        ticket = await self.c.post("transcripts/file?language=id",files={"file":("test.bin",data)})
        result = await self.wait(ticket)
        self.assertEqual(result["summary"][0]["text"],"Tes.")
        summary = await self.c.post("transcripts/summary",json={"cues":result["cues"]})
        self.assertEqual(summary.json(),result["summary"])
        for fmt in ("txt","vtt","srt","summary"):
            response = await self.c.get(f"transcripts/{ticket.json()}/{fmt}")
            self.assertEqual(response.status_code,200)
            self.assertIn("Tes.",response.text)

    async def test_revisioned_review_and_exports(self):
        data = (self.root/f"{self.key}.wav").read_bytes()
        ticket = await self.c.post("transcripts/file",files={"file":("test.wav",data)})
        original = await self.wait(ticket)
        path = "reviews/"+ticket.json()
        self.assertEqual((await self.c.get(path)).json()["revision"],0)
        edit = dict(revision=0,lines=[dict(text="Baru.",speaker="Dian")])
        self.assertEqual((await self.c.put(path,json=edit)).json(),1)
        self.assertEqual((await self.c.put(path,json=edit)).status_code,409)
        self.assertEqual((await self.c.get("jobs/"+ticket.json())).json()["result"],original)
        spec = dict(action="translate",language="en",revision=1)
        with patch("backend.local_writer.LocalWriter.__call__",return_value={"translations":["New."]}):
            analysis = await self.c.post(path+"/analysis",json=spec)
            await self.wait(analysis)
        link = path+"/export/srt?analysis="+analysis.json()
        self.assertIn("Dian: New.",(await self.c.get(link)).text)
        self.assertIn("Dian: Baru.",(await self.c.get(path+"/export/md")).text)
        self.assertEqual((await self.c.get(path+"/export/json")).json()["revision"],1)
        pinned = path+"/export/md?revision=1"
        self.assertEqual((await self.c.get(pinned)).status_code,200)
        self.assertEqual((await self.c.put(path,json=edit|{"revision":1})).json(),2)
        self.assertEqual((await self.c.post(path+"/analysis",json=spec)).status_code,409)
        self.assertEqual((await self.c.get(link)).status_code,409)
        self.assertEqual((await self.c.get(pinned)).status_code,409)
        self.assertEqual((await self.c.get(path+"/export/md")).status_code,200)

    async def test_release_evaluation_models(self):
        with patch("backend.api.session.cache_clear") as sessions, patch("backend.api.phonemes.load.cache_clear") as models:
            await self.wait(await self.c.post("release"))
            sessions.assert_called_once()
            models.assert_called_once()

    async def test_evaluation_pipeline(self):
        self.engine.word_segments = self.engine.segments
        spec = {"text":"Tes.","candidates":[{"model":"A","source":self.key},{"model":"B","provider":"omnivoice"}]}
        biased = await self.c.post("evaluation",json=spec|{"reference":self.key})
        self.assertEqual(biased.status_code,422)
        result = await self.wait(await self.c.post("evaluation",json=spec))
        self.assertEqual([r["wer"] for r in result["rows"]],[0,0])
        self.assertIsNone(result["rows"][0]["performance"])
        self.assertEqual(result["rows"][1]["performance"]["chunks"],1)
        self.assertIn(result["best"],(0,1))
        self.assertEqual((await self.c.post("evaluation",json={"text":"Tes.","candidates":[]})).status_code,422)

    async def test_restoration_preserves_samples(self):
        source = self.root/(self.key+".wav")
        original = source.read_bytes()
        result = await self.run_tool("enhance",adaptive=True)
        target = self.root/(result["assets"][0]+".wav")
        self.assertEqual(sf.info(target).frames,sf.info(source).frames)
        self.assertEqual(source.read_bytes(),original)

    async def test_invalid_transcript_inputs(self):
        link = await self.c.post("transcripts/youtube",json={"url":"https://example.com/"})
        self.assertEqual(link.status_code,422)
        for data,status in ((b"",413),(b"invalid",422)):
            response = await self.c.post("transcripts/file",files={"file":("test.wav",data)})
            self.assertEqual(response.status_code,status)

    async def test_voiceswap_requirements(self):
        spec = dict(action="voiceswap",source=self.key)
        self.assertEqual((await self.c.post("tools",json=spec)).status_code,422)
        spec["voice"] = (await self.wait(await self.c.post("design",json={
            "name":"Reference","design":"female"})))["voice"]
        for params in ({"keep_background":True},{"restoration":"unknown"}):
            self.assertEqual((await self.c.post("tools",json={**spec,**params})).status_code,422)
        self.assertFalse((await self.c.get("tools")).json()["voiceswap"])
        self.assertEqual((await self.c.post("tools",json=spec)).status_code,409)
        self.swap.available.return_value = True
        converter = self.swap.load.return_value
        converter.convert.side_effect = lambda x,a,b:x
        converter.similarity.return_value = .8
        result = await self.wait(await self.c.post("tools",json=spec))
        assets = (await self.c.get("assets")).json()
        item = next(a for a in assets if a["id"]==result["assets"][0])
        self.assertEqual(item["source"],self.key)
        self.assertEqual(item["target_voice"],spec["voice"])
        self.assertEqual(item["swap"]["after"],.8)
        self.assertEqual(item["duration"],self.item["duration"])

    async def test_inspect_and_repair_with_captions(self):
        source = self.root/(self.key+".wav")
        x,rate = sf.read(source)
        x[10000] = .95
        sf.write(source,x,rate)
        sheet = dict(cues=[dict(start=0,end=800,text="Tes")])
        self.assertTrue((await self.c.put(self.route+"?revision=0",json=sheet)).is_success)
        invalid = await self.c.post("tools",json=dict(action="repair",source=self.key))
        self.assertEqual(invalid.status_code,422)
        before = (await self.run_tool("inspect"))["inspection"]
        starts = [m["start"] for m in before["markers"] if m["fixable"]]
        self.assertTrue(starts)
        result = await self.run_tool("repair",repair_starts=starts)
        output = result["assets"][0]
        self.assertNotEqual(output,self.key)
        self.assertEqual(result["inspection"]["frames"],len(x))
        copied = await self.c.get("assets/"+output+"/captions")
        self.assertEqual(copied.json()["cues"],sheet["cues"])

    def test_caption_validation(self):
        sheet = timed_chunks([dict(text=" A & B ",timestamp=(.21,1.3)),
                              dict(text="C",timestamp=(1.2,None))],2000)
        self.assertEqual(sheet.cues[1].start,1300)
        self.assertIn("00:00:00,210 --> 00:00:01,300",sheet.serialize("srt"))
        self.assertIn("A &amp; B",sheet.serialize("vtt"))
        self.assertEqual(sheet.serialize("txt"),"A & B\nC\n")
        with self.assertRaises(ValidationError):
            Sheet(cues=[dict(start=0,end=800,text="a"),dict(start=700,end=900,text="b")])
        with self.assertRaises(ValueError):
            timed_chunks([],2000)

    def test_long_transcript_offsets(self):
        path = self.root/"test.wav"
        sf.write(path,np.ones(26*audio.RATE)*.1,audio.RATE)
        sheet=recognize(path,self.engine,"id",lambda *_:None)
        self.assertEqual([(c.start,c.end) for c in sheet.cues],[(0,25000),(25000,26000)])

    async def test_revision_and_dub(self):
        text = await self.run_tool("transcribe")
        self.assertEqual(text["cues"][0]["text"],"Tes.")
        for status in [200,409]:
            self.assertEqual((await self.c.put(self.route+"?revision=0",json=text)).status_code,status)
        for fmt in ["txt","srt","vtt"]:
            export = await self.c.get(self.route+"/"+fmt)
            self.assertEqual(export.status_code,200)
            self.assertIn("Tes.",export.text)
        text["cues"][0]["end"]=1100
        self.assertEqual((await self.c.put(self.route+"?revision=1",json=text)).status_code,422)
        voice=(await self.wait(await self.c.post("design",json={"name":"Test","design":"female"})))["voice"]
        req=dict(source=self.key,action="dub",voice=voice,revision=2)
        self.assertEqual((await self.c.post("tools",json=req)).status_code,409)
        result=await self.run_tool("dub",voice=voice,revision=1)
        key=result["assets"][0]
        self.assertEqual(sf.info(self.root/(key+".wav")).frames,audio.RATE)
        self.assertEqual((await self.c.get("assets/"+key+"/captions")).json()["cues"][0]["text"],"Tes.")

    async def test_asset_metadata_and_formats(self):
        self.assertEqual(self.item["name"],"audio.bin")
        original=(self.root/(self.key+".wav")).read_bytes()
        for action in ("change","enhance"):
            result=await self.run_tool(action,semitones=-3)
            wav=self.root/(result["assets"][0]+".wav")
            self.assertEqual(sf.info(wav).frames,audio.RATE)
            self.assertNotEqual(wav.read_bytes(),original)
        for fmt in ("wav","mp3","flac","ogg","aac"):
            result=await self.run_tool("convert",format=fmt)
            download=await self.c.get("assets/"+result["assets"][0]+"/download")
            self.assertIn("."+fmt,download.headers["content-disposition"])
            self.assertGreater(len(download.content),500)
        self.assertEqual(original,(self.root/(self.key+".wav")).read_bytes())
        edit=dict(name="Saved",category="music",favorite=True,archived=True)
        for status in [200,409]:
            self.assertEqual((await self.c.put(self.base+"?revision=1",json=edit)).status_code,status)
        self.assertEqual((await self.c.post("tools",json=dict(action="transcribe",source=self.key))).status_code,409)

    async def test_atomic_pair_and_unavailable_model(self):
        db=SQLite(self.root/"test.sqlite3")
        db.put("asset","existing",{})
        with self.assertRaises(Conflict):
            db.insert_group([("asset","new",{}),("asset","existing",{})])
        self.assertEqual(len(db.items("asset")),1)
        with patch.object(Path,"is_file",return_value=False):
            r=await self.c.post("tools",json=dict(source=self.key,action="isolate"))
            self.assertEqual(r.status_code,409)
        for req in [dict(action="change"),dict(action="convert",format="../file"),dict(action="dub")]:
            r=await self.c.post("tools",json=dict(source=self.key,**req))
            self.assertEqual(r.status_code,422)

    async def test_copy_render(self):
        job=await self.c.post("render",json=dict(project=dict(title="P0",enhance=False,
            scenes=[dict(text="Tes.") ])))
        await self.wait(job)
        asset=(await self.c.post("assets/render/"+job.json())).json()
        self.assertEqual(asset["category"],"production")
        saved=(await self.c.get("assets/"+asset["id"]+"/captions")).json()
        self.assertEqual(saved["cues"][0]["text"],"Tes.")

    async def test_video_preserves_silent_tail(self):
        video = self.root/"source.mp4"
        audio.ffmpeg("-f","lavfi","-i","color=s=160x90:r=12:d=2",
                     "-i",self.root/f"{self.key}.wav","-c:v","libx264","-c:a","aac",video)
        response = await self.c.post("assets",files={"file":("test.bin",video.read_bytes())})
        self.assertEqual(response.status_code,200,response.text)
        item = response.json()
        self.assertTrue(item["video"])
        self.assertEqual(item["duration"],2000)

    def test_fit_preserves_short_speech_and_rejects_excess_speed(self):
        from backend.media_tools import fit
        src = self.root/f"{self.key}.wav"
        dest = self.root/"fit.wav"
        original,_ = sf.read(src)
        padded = fit(src,dest,2*audio.RATE)
        np.testing.assert_allclose(padded[120:audio.RATE-120],original[120:-120])
        self.assertFalse(padded[audio.RATE:].any())
        with self.assertRaisesRegex(ValueError,"Extend cue"):
            fit(src,dest,audio.RATE//2)
        self.assertEqual(len(fit(src,dest,22000)),22000)

    async def test_dub_retries_wrong_words_once(self):
        voice=(await self.wait(await self.c.post("design",json={"name":"Test","design":"female"})))["voice"]
        sheet={"cues":[{"text":"Tes.","start":0,"end":1000}]}
        self.assertEqual((await self.c.put(self.route+"?revision=0",json=sheet)).status_code,200)
        with patch.object(self.engine,"segments",side_effect=[[{"text":"Salah"}],[{"text":"Tes."}]]) as asr:
            await self.run_tool("dub",voice=voice,revision=1,verify_speech=True)
            self.assertEqual(asr.call_count,2)

    def test_unresolved_mismatch_stops_dub(self):
        from backend.captions import ToolRequest
        from backend.workshop import dub
        from unittest.mock import Mock

        req=ToolRequest(action="dub",source=self.key,voice=self.key,revision=1,verify_speech=True)
        sheet=Sheet(cues=[dict(text="Kalimat berbeda.",start=0,end=1000)])
        clip=Mock(return_value=self.root/f"{self.key}.wav")
        with self.assertRaisesRegex(ValueError,"Cue 1"):
            dub(sheet,req,audio.RATE,clip,self.root/"output.wav",lambda *_:None,self.engine)
        self.assertEqual(clip.call_count,2)
