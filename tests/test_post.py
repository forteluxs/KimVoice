import asyncio
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import httpx
import numpy as np
import parselmouth as pm
import soundfile as sf

from backend.domain import uid
from backend.main import create_app
from backend.post.assets import tempo
from backend.post.mixer import segment
from backend.post.score import Clip, Mix, RATE, Song
from backend.post.singing import sing
from .http_case import LocalAPI
from .test_flow import Stub


class PostTests(LocalAPI):
    def test_bounds_and_rest(self):
        a = dict(lyric="la",midi=57,beats=1)
        rest = dict(a,lyric="-")
        with self.assertRaises(ValueError):
            Song(bpm=100,notes=[rest])
        with self.assertRaises(ValueError):
            Song(bpm=60,notes=[dict(a,beats=4)]*16)
        with self.assertRaises(ValueError):
            Mix(title="Test",seconds=15,tracks=[dict(role="vo",clips=[
                dict(asset=uid(),start=14000,length=1200)])])
        with self.assertRaises(ValueError):
            Clip(asset="../file",start=0,length=200)
        score = Song(notes=[a,rest,a],bpm=127)
        self.assertEqual(sum(n for _,n in score.frames()),round(3*RATE*60/127))
        with self.assertRaisesRegex(ValueError,"Vokal"):
            sing(np.zeros(24000),24000,score,lambda:None)

    def test_pitch_and_silence(self):
        score = Song(bpm=120,notes=[dict(lyric=x,midi=60,beats=1) for x in ["la","-"]])
        x = .2*np.sin(np.arange(12000)*2*np.pi*195/24000)
        y = sing(x,24000,score,lambda:None)
        self.assertEqual(len(y),RATE)
        self.assertEqual(np.max(abs(y[RATE//2:])),0)
        pitch = pm.Sound(y[:RATE//2],RATE).to_pitch().selected_array["frequency"]
        self.assertAlmostEqual(np.median(pitch),261.63,delta=4)

    def test_stereo_trim_loop_and_bpm(self):
        with TemporaryDirectory() as folder:
            path = Path(folder)/"beat.wav"
            x = np.zeros((RATE*4,2))
            x[::RATE//2,1] = .5
            self.assertEqual(tempo(x),120)
            sf.write(path,x,RATE)
            c = Clip(asset=uid(),start=0,offset=3500,length=1000,loop=True,attack=0)
            y = segment(path,c)
            self.assertEqual(y.shape,(RATE,2))
            np.testing.assert_allclose(y[::RATE//2],[[0,.5],[0,.5]])
            with self.assertRaises(ValueError):
                segment(path,c.model_copy(update={"loop":False}))

    async def test_local_pipeline(self):
        with TemporaryDirectory() as folder:
            app = create_app(Path(folder),Stub(),"fake")
            async with app.router.lifespan_context(app), httpx.AsyncClient(
                    transport=httpx.ASGITransport(app=app),base_url="http://127.0.0.1/voice/api/",
                    headers={"X-Studio":"1"}) as client:
                async def wait(key):
                    for _ in range(300):
                        job = (await client.get("jobs/"+key)).json()
                        if job["state"] in ("done","failed"):
                            return job
                        await asyncio.sleep(.05)
                    self.fail("job timed out")

                invalid = await client.post("post/assets",files={"file":("fake.mp3",b"invalid")})
                self.assertEqual(invalid.status_code,422)
                song = {"notes":[dict(lyric="la",beats=1,midi=57)],"bpm":120}
                voice = await wait((await client.post("post/sing",json=song)).json())
                self.assertEqual(voice["state"],"done",voice.get("error"))
                music = (await client.post("post/loop/pulse")).json()
                def track(asset,role,**opts):
                    return dict(role=role,clips=[dict(asset=asset["id"],start=0,
                                length=15000 if role=="music" else 500,loop=role=="music")],**opts)
                mix = dict(title="Test",seconds=15,tracks=[track(music,"music"),
                           track(voice["result"],"sing",fx=True),track(music,"sfx",mute=True)])
                key = (await client.post("post/mix",json=mix)).json()
                job = await wait(key)
                self.assertEqual(job["state"],"done",job.get("error"))
                self.assertLessEqual(job["result"]["true_peak"],-1.49)
                base = "post/exports/"+key+"."
                for ext in ("wav","mp3","flac"):
                    audio = (await client.get(base+ext)).content
                    info = sf.info(BytesIO(audio))
                    self.assertEqual((info.channels,info.samplerate,info.frames),(2,RATE,15*RATE))
                with ZipFile(BytesIO((await client.get(base+"zip")).content)) as z:
                    self.assertEqual(sorted(z.namelist()),["01-music.wav","02-sing.wav"])
                mix["tracks"][0]["solo"]=True
                mix["tracks"][0]["mute"]=True
                failed = await wait((await client.post("post/mix",json=mix)).json())
                self.assertEqual(failed["state"],"failed")
                self.assertEqual((await client.get("post/exports/"+failed["id"]+".wav")).status_code,404)

    def test_cancel_during_last_stage(self):
        from backend.jobs import Queue
        from backend.store import SQLite

        with TemporaryDirectory() as tmp:
            db = SQLite(Path(tmp)/"jobs.db")
            queue = Queue(db, None)
            for kind in ("sing", "post_mix", "music", "music_swap"):
                with self.subTest(kind=kind):
                    key = queue.submit(kind, "test", {})
                    queue.update(key, state="running")
                    queue.cancel(key)
                    queue.update(key, state="done", result={"stale": True})
                    job = db.get("job", key)
                    self.assertEqual(job["state"], "cancelled")
                    self.assertNotIn("result", job)

    def test_export_failure_keeps_existing_files_and_removes_partial_publish(self):
        from unittest.mock import patch
        from backend.post.studio import Studio

        def fake_render(spec, resolve, folder, tick):
            for name in ("master.wav", "master.mp3", "master.flac", "stems.zip"):
                (folder/name).write_bytes(b"new")
            return {}

        with TemporaryDirectory() as tmp, patch("backend.post.studio.render", fake_render):
            root = Path(tmp)
            key = uid()
            saved = root/f"{key}.mp3"
            saved.write_bytes(b"old")
            with self.assertRaises(FileExistsError):
                Studio(root, None, None).export(key, dict(title="Test",seconds=15,
                    tracks=[dict(role="music", clips=[])]), lambda *_: None)
            self.assertEqual(saved.read_bytes(), b"old")
            self.assertEqual(list(root.iterdir()), [saved])
