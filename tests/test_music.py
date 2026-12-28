import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import httpx
import numpy as np
import soundfile as sf

from backend.domain import uid
from backend.jobs import Cancelled
from backend.main import create_app
from backend.music.flash import Flash
from backend.music.plan import Music, SingingSwap, signature
from backend.music.service import MusicStudio
from backend.post.studio import Studio
from backend.store import SQLite
from .http_case import LocalAPI
from .test_flow import Stub


class Synth:
    def __init__(self):
        self.calls = []
        self.fail = False

    def identity(self):
        return "stub"

    def available(self):
        return True

    def render(self,request,folder,cores,progress):
        n = request["options"]["seed"]
        self.calls.append(n)
        progress(35)
        if n==929 and self.fail:
            raise Cancelled()
        t = np.arange(48000*request["options"]["duration_sec"])/48000
        x = np.sin(t*2*np.pi*220)*(.2 if n==929 else .01)
        sf.write(folder/"fake.wav",np.column_stack([x,x]),48000)
        return folder/"fake.wav"


class MusicTests(LocalAPI):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.db = SQLite(self.root/"db")
        self.studio = Studio(self.root,self.db,None)
        self.synth = Synth()
        self.music = MusicStudio(self.studio,self.synth,None,lambda:None)

    def test_plan(self):
        spec = Music(mode="jingle",style="pop",brand="KimVoice",diction={"KimVoice":"Kim vois"},
                     lyrics="KimVoice 2\n[End]")
        self.assertEqual(spec.reading(),"Kim vois dua\n[End]")
        self.assertEqual(spec.lyrics,"KimVoice 2\n[End]")
        self.assertIn("KimVoice",Music(mode="jingle",style="pop",brand="KimVoice").reading())
        req = Music(mode="instrumental",style="pop",lyrics="ignored").request(0)
        self.assertEqual(req["options"]["language"],"zxx")
        self.assertEqual(req["options"]["lyrics"],"")
        for bad in [dict(mode="jingle"),dict(mode="song"),dict(mode="instrumental",takes=4),
                    dict(mode="instrumental",preview=True,takes=2),dict(mode="instrumental",cores=9)]:
            with self.assertRaises(ValueError):
                Music(style="acoustic",**bad)

    def test_recovery_and_best(self):
        data = dict(style="indie",mode="instrumental",takes=2)
        self.synth.fail = True
        with self.assertRaises(Cancelled):
            self.music.generate(data,lambda *a:None)
        self.synth.fail = False
        result = self.music.generate(data,lambda *a:None)
        self.assertEqual(self.synth.calls,[928,929,929])
        self.assertTrue(result["takes"][0]["cached"])
        self.assertEqual(result["takes"][1]["id"],result["best"])
        self.studio.source(result["best"]).unlink()
        self.music.generate(data,lambda *a:None)
        self.assertEqual(self.synth.calls,[928,929,929,929])

    def test_cache_boundaries(self):
        spec = Music(mode="song",lyrics="halo",style="pop")
        base = spec.request(0)
        digest = signature("a",base,4)
        for change in [dict(seed=22),dict(eco=False),dict(seconds=60),dict(vocal="male"),
                       dict(diction={"halo":"hallo"}),dict(preview=True),dict(language="en")]:
            req = spec.model_copy(update=change).request(0)
            self.assertNotEqual(digest,signature("a",req,4))
        self.assertNotEqual(digest,signature("b",base,4))
        self.assertNotEqual(digest,signature("a",base,2))

    def test_swap_stereo(self):
        class Convert:
            def run(self,source,ref,out,req,tick):
                self.assertions = (req.preserve_pitch,req.keep_background)
                x,r = sf.read(source)
                sf.write(out.parent/"vocal.wav",x,r)
                sf.write(out,x*.5,r)
                return {"pitch_error":0}
        swap = Convert()
        self.music.swap = swap
        ref = uid()
        x = np.sin(np.arange(24000)*.1)*.2
        sf.write(self.root/(ref+".wav"),x,24000)
        sf.write(self.root/"input.wav",np.column_stack([x,x*.4]),24000)
        asset = self.studio.save(self.root/"input.wav","Test",None)
        result = self.music.convert(dict(asset=asset["id"],voice=ref),lambda *a:None)
        y,r = sf.read(self.studio.source(result["best"]))
        self.assertEqual((y.shape,r),((48000,2),48000))
        self.assertGreater(np.std(y[:,0]-y[:,1]),.05)
        self.assertEqual(swap.assertions,(True,False))
        with self.assertRaises(ValueError):
            SingingSwap(voice=ref,asset="../file")

    def test_child_cancellation(self):
        import sys
        flash = Flash(self.root,self.root/"weights")
        flash.python = Path(sys.executable)
        flash.binary = flash.python
        flash.weights.touch()
        flash.worker = self.root/"slow.py"
        flash.worker.write_text("import time\ntime.sleep(30)\n")
        def cancel(_):
            raise Cancelled()
        with self.assertRaises(Cancelled):
            flash.render({"options":{"duration_sec":5}},self.root,2,cancel)

    async def test_http(self):
        with patch("backend.api.Flash",return_value=self.synth):
            app = create_app(self.root,Stub(),"fake")
        async with app.router.lifespan_context(app),httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app),base_url="http://127.0.0.1/voice/api/",
                headers={"X-Studio":"1"}) as client:
            spec = dict(mode="song",style="pop",lyrics="halo",preview=True)
            self.assertTrue((await client.get("post/music")).json()["flash"])
            self.assertEqual((await client.post("post/music/plan",json=spec)).json()["options"]["duration_sec"],5)
            self.assertEqual((await client.post("post/music/render",json=dict(spec,seed=-1))).status_code,422)
            key = (await client.post("post/music/render",json=spec)).json()
            for _ in range(100):
                job = (await client.get("jobs/"+key)).json()
                if job["state"]=="done":
                    break
                await asyncio.sleep(.05)
            self.assertEqual(job["state"],"done")
            asset = (await client.get("post/assets")).json()[0]
            self.assertEqual(asset["id"],job["result"]["best"])
            self.assertEqual(asset["duration"],5000)

    def test_truncated_cached_take_is_regenerated(self):
        payload = dict(mode="instrumental", style="guitar", preview=True)
        first = self.music.generate(payload, lambda *_: None)
        damaged = self.studio.source(first["best"])
        damaged.write_bytes(b"RIFF")
        new = self.music.generate(payload, lambda *_: None)
        self.assertNotEqual(new["best"], first["best"])
        self.assertFalse(new["takes"][0]["cached"])
        self.assertEqual(damaged.read_bytes(), b"RIFF")
