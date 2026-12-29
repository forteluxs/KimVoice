from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from unittest import TestCase

import numpy as np
import soundfile as sf

from backend.jobs import Queue
from backend.pitch.enhance import process
from backend.post.studio import Studio
from backend.store import SQLite


class PublicationTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.db = SQLite(self.root/"db")
        self.studio = Studio(self.root, self.db, None)
        source = self.root/"source.wav"
        sf.write(source, .1*np.sin(np.arange(48000)*.03), 48000)
        self.asset = self.studio.save(source, "original", None)["id"]

    def race(self, kind, publish_first):
        ready, resume, terminal = Event(), Event(), Event()

        def barrier():
            ready.set()
            if not resume.wait(10):
                raise TimeoutError()

        def execute(name, key, payload, tick):
            def checkpoint(i, total):
                tick(i, total)
                if not publish_first and i == (4 if kind == "pitch_enhance" else total):
                    barrier()

            if kind in ("post_mix","post_assist"):
                clip = dict(asset=self.asset, start=0, length=1000)
                mix = dict(title="test", seconds=15, tracks=[dict(role="sing", clips=[clip])])
                result = self.studio.export(key, mix, checkpoint, assisted=kind=="post_assist")
            else:
                result = process(self.studio, self.root/"unused", dict(asset=self.asset, presence=1), checkpoint)
            if publish_first:
                barrier()
            return result

        queue = Queue(self.db, execute, lambda event: terminal.set())
        queue.start()
        try:
            key = queue.submit(kind, "Test", {})
            self.assertTrue(ready.wait(15))
            queue.cancel(key)
            resume.set()
            self.assertTrue(terminal.wait(10))
            job = self.db.get("job", key)
            self.assertEqual(job["state"], "done" if publish_first else "cancelled")
            self.assertEqual("result" in job, publish_first)
            if publish_first:
                self.assertEqual(job["progress"], job["total"])
            self.assertTrue(self.studio.source(self.asset).is_file())
            self.assertEqual(len(self.db.items("post_asset")), 1+int(publish_first and kind=="pitch_enhance"))
            self.assertEqual(len(list(self.root.glob(key+".*"))), {"post_mix":4,"post_assist":5}.get(kind,0) if publish_first else 0)
        finally:
            resume.set()
            queue.close()

    def test_cancel_before_asset(self):
        self.race("pitch_enhance", False)

    def test_assist_publication(self):
        self.race("post_assist", False)
        self.race("post_assist", True)

    def test_cancel_before_export(self):
        self.race("post_mix", False)

    def test_cancel_after_asset(self):
        self.race("pitch_enhance", True)

    def test_cancel_after_export(self):
        self.race("post_mix", True)

    def test_only_success_finishes_progress(self):
        queue = Queue(self.db, None)
        for state in ("done", "failed", "cancelled"):
            key = queue.submit("music_swap","Swap",{})
            queue.update(key,state="running",progress=99,total=100)
            queue.update(key,state=state)
            self.assertEqual(self.db.get("job",key)["progress"], 100 if state=="done" else 99)
