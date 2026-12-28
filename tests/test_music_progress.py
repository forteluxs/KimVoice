import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from unittest.mock import patch
import asyncio
import sys

import httpx

from backend.jobs import Cancelled
from backend.main import create_app
from backend.music.failures import EngineFailure
from backend.music.flash import Flash
from backend.music.monitor import Usage
from backend.music.plan import Music, estimate, lighter, signature
from backend.music.service import MusicStudio
from backend.music.worker import classify
from backend.post.studio import Studio
from backend.store import SQLite
from .http_case import LocalAPI
from .test_flow import Stub
from .test_music import Synth


class MusicProgress(LocalAPI):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.db = SQLite(self.root/"db")
        self.synth = Synth()
        self.music = MusicStudio(Studio(self.root,self.db,None),self.synth,None,lambda:None)
        self.payload = dict(mode="song",lyrics="demo",style="pop",cores=2,preview=True)

    def test_retry_profile(self):
        for eco,steps in [(True,6),(False,8)]:
            original = Music(**self.payload,eco=eco).request(0)
            retry = lighter(original)
            self.assertEqual(retry["options"]["num_inference_steps"],steps)
            self.assertEqual(retry["options"]["loop_depth"],1)
            self.assertNotEqual(signature("engine",original,2),signature("engine",retry,2))
            for field in ("lyrics","seed","duration_sec"):
                self.assertEqual(original["options"][field],retry["options"][field])
        self.assertLess(estimate(15,4,8,1),estimate(15,2,8,1))
        self.assertLess(estimate(5,2,8,1),estimate(15,2,8,1))

    def test_resumes_with_new_cache_identity(self):
        snapshots=[]
        calls=[]
        render=self.synth.render

        def fail_once(request,folder,cores,progress):
            calls.append(folder)
            if len(calls)==1:
                (folder/"take.wav").write_bytes(b"partial")
                raise EngineFailure("timeout","inference",1)
            self.assertFalse(calls[0].exists())
            return render(request,folder,cores,progress)

        self.synth.render=fail_once
        with self.assertLogs(level="WARNING") as logs:
            result=self.music.generate(self.payload,lambda *_:None,snapshots.append)
        self.assertNotIn(self.payload["lyrics"],str(logs.output))
        row=result["takes"][0]
        self.assertEqual((row["attempt"],row["steps"],row["previous_error"]),(2,6,"timeout"))
        self.assertIsNone(snapshots[-1])
        self.assertTrue(any(s["attempt"]==2 for s in snapshots[:-1]))
        self.assertEqual(len(self.db.items("post_asset")),1)
        # The fallback must never satisfy an original-quality request.
        fresh=self.music.generate(self.payload,lambda *_:None)
        self.assertNotEqual(result["best"],fresh["best"])
        self.assertEqual(len(calls),3)

    def test_bounded_failure_and_no_retry_after_cancellation(self):
        for code,attempts in [("connection",2),("setup",1),("disk",1),("invalid",1)]:
            with patch.object(self.synth,"render",side_effect=EngineFailure(code,"loading",1)) as render:
                with self.assertLogs(level="WARNING"), self.assertRaisesRegex(ValueError,code):
                    self.music.generate(self.payload,lambda *_:None)
                self.assertEqual(render.call_count,attempts)
        with patch.object(self.synth,"render",side_effect=Cancelled()) as render:
            with self.assertRaises(Cancelled):
                self.music.generate(self.payload,lambda *_:None)
            self.assertEqual(render.call_count,1)
        self.assertFalse(self.db.items("post_asset"))

    def test_safe_errors_and_metrics(self):
        for exc,code in [(ConnectionResetError(),"connection"),(TimeoutError(),"timeout"),
                         (RuntimeError("audio.cpp HTTP 503: secret"),"server_busy"),
                         (RuntimeError("secret"),"engine"),(MemoryError(),"memory")]:
            self.assertEqual(classify(exc),code)
        usage=Usage(os.getpid())
        usage.sample()
        metrics=usage.sample()
        self.assertGreater(metrics["rss_mb"],0)
        self.assertGreaterEqual(metrics["cpu"],0)

    def test_child_exit_code(self):
        adapter=Flash(self.root,self.root/"weights")
        adapter.weights.touch()
        adapter.worker=self.root/"broken.py"
        adapter.python=adapter.binary=Path(sys.executable)
        info=dict(stage="inference",frames=0,failure="connection",native=-9)
        adapter.worker.write_text("import sys\nprint('private',file=sys.stderr)\n"
                                  f"open('status.json','w').write({json.dumps(info)!r})\n"
                                  "raise SystemExit(1)")
        with self.assertRaises(EngineFailure) as exc:
            adapter.render(Music(**self.payload).request(0),self.root,2,lambda *a,**kw:None)
        self.assertEqual(exc.exception.exit_code,-9)
        self.assertFalse(exc.exception.transient)
        self.assertNotIn("private",exc.exception.message())

    async def test_live_status_clears_after_render(self):
        started=Event()
        resume=Event()
        original=self.synth.render

        def block(req,folder,cores,progress):
            progress(0,stage="inference",cpu=173,rss_mb=512,available_mb=2048)
            started.set()
            resume.wait(5)
            return original(req,folder,cores,progress)

        self.synth.render=block
        with patch("backend.api.Flash",return_value=self.synth):
            app=create_app(self.root,Stub(),"fake")
        async with app.router.lifespan_context(app), httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app),base_url="http://127.0.0.1/voice/api/",
                headers={"X-Studio":"1"}) as client:
            key=(await client.post("post/music/render",json=self.payload)).json()
            self.assertTrue(await asyncio.to_thread(started.wait,3))
            url="post/music/live/"+key
            try:
                data=(await client.get(url)).json()
                self.assertEqual((data["stage"],data["cpu"]),("inference",173))
                self.assertTrue(data["eta"]>0)
                self.assertNotIn("lyrics",data)
                self.assertIsNone((await client.get("post/music/live/"+"0"*32)).json())
            finally:
                resume.set()
            for _ in range(100):
                if (await client.get(url)).json() is None:
                    break
                await asyncio.sleep(.03)
            self.assertIsNone((await client.get(url)).json())

    def test_launcher_forwards_cores_and_private_config(self):
        import subprocess
        binary=self.root/"demo server"
        binary.write_text('#!/bin/sh\nprintf "%s\\n" "$@"\n')
        binary.chmod(0o700)
        adapter=Flash(self.root,self.root/"weights")
        for count in ("2","4"):
            args=["--config","a path/server.json","--no-ui"]
            got=subprocess.check_output([adapter.launcher,*args],text=True,
                env={"KIMVOICE_ACE_BINARY":str(binary),"OMP_NUM_THREADS":count})
            self.assertEqual(got.splitlines(),[*args,"--threads",count])

    def test_critical_memory_stops_only_the_worker_without_retry(self):
        adapter=Flash(self.root,self.root/"weights")
        adapter.weights.touch()
        adapter.python=adapter.binary=Path(sys.executable)
        adapter.worker=self.root/"wait.py"
        adapter.worker.write_text("import time; time.sleep(20)")
        with patch("backend.music.flash.critical_memory",return_value=True):
            with self.assertRaises(EngineFailure) as exc:
                adapter.render(Music(**self.payload).request(0),self.root,2,lambda *a,**kw:None)
        self.assertEqual(exc.exception.code,"low_memory")
        self.assertFalse(exc.exception.transient)

    def test_pressure_requires_low_available_ram_and_low_swap(self):
        from backend.music.monitor import critical_memory
        with patch("backend.music.monitor.psutil") as stats:
            stats.virtual_memory.return_value.available=3*1024**3
            stats.swap_memory.return_value.free=0
            self.assertFalse(critical_memory())
            stats.virtual_memory.return_value.available=512*1024**2
            self.assertTrue(critical_memory())
            stats.swap_memory.return_value.free=1024**3
            self.assertFalse(critical_memory())
