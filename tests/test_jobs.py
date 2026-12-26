from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
import time
import unittest

from backend.jobs import Queue
from backend.store import SQLite


class Jobs(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = SQLite(Path(tmp.name)/"q.db")

    def wait(self,key,state):
        for _ in range(150):
            item = self.repo.get("job",key)
            if item["state"] == state:
                return item
            time.sleep(.02)
        self.fail(item)

    def test_private_input_not_in_job_errors(self):
        def execute(*args):
            raise RuntimeError("secret transcript")
        queue = Queue(self.repo,execute)
        self.addCleanup(queue.close)
        with self.assertLogs(level="ERROR") as log:
            queue.start()
            job = self.wait(queue.submit("evaluation","Test",{}),"failed")
        self.assertIn("RuntimeError",job["error"])
        self.assertNotIn("secret transcript",job["error"]+str(log.output))

    def test_serial_and_cancel(self):
        first = Event()
        unblock = Event()
        calls = []
        def execute(kind,key,payload,tick):
            calls.append(key)
            first.set()
            unblock.wait(2)
            tick(1,1)
            return {"ok": True}

        queue = Queue(self.repo,execute)
        queue.start()
        self.addCleanup(queue.close)
        self.addCleanup(unblock.set)
        a,b,c = [queue.submit("render",str(i),{}) for i in range(3)]
        self.assertTrue(first.wait(2))
        queue.cancel(b)
        queue.cancel(a)
        unblock.set()
        self.wait(a,"cancelled")
        self.wait(b,"cancelled")
        self.assertEqual(self.wait(c,"done")["result"],{"ok":True})
        self.assertEqual(calls,[a,c])

    def test_restart(self):
        old = Queue(self.repo,None)
        lost = old.submit("render","A",{})
        old.next()
        saved = old.submit("render","B",{})
        queue = Queue(self.repo,lambda *a: {})
        queue.start()
        self.addCleanup(queue.close)
        self.wait(lost,"done")
        self.wait(saved,"done")

    def test_stop_at_checkpoint_and_recover(self):
        entered, resume = Event(), Event()
        def execute(kind,key,payload,tick):
            entered.set()
            resume.wait(3)
            tick(1,2)
        queue = Queue(self.repo,execute)
        queue.start()
        key = queue.submit("render","A",{})
        self.assertTrue(entered.wait(2))
        queue.request_stop()
        resume.set()
        queue.close()
        self.assertFalse(queue.thread.is_alive())
        self.wait(key,"queued")
        retry = Queue(self.repo,lambda *args: {})
        retry.start()
        self.addCleanup(retry.close)
        self.wait(key,"done")

    def test_never_replay_cancelled_or_unsafe_jobs(self):
        old = Queue(self.repo,None)
        for kind in ("training","takes","render","voice"):
            key = old.submit(kind,"X",{"force":True})
            old.next()
        old.cancel(key)
        queue = Queue(self.repo,None)
        queue.start()
        self.addCleanup(queue.close)
        self.assertEqual([j["state"] for j in self.repo.items("job")],
                         ["cancelled","failed","failed","failed"])

    def test_cancel_after_last_tick(self):
        entered, release = Event(), Event()
        def execute(kind,key,payload,tick):
            tick(1,1)
            entered.set()
            release.wait(3)
            return {"ok":True}
        queue = Queue(self.repo,execute)
        events = []
        queue.on_terminal = events.append
        queue.start()
        self.addCleanup(queue.close)
        self.addCleanup(release.set)
        key = queue.submit("render","Late",{})
        self.assertTrue(entered.wait(2))
        queue.cancel(key)
        release.set()
        self.assertNotIn("result",self.wait(key,"cancelled"))
        queue.close()
        self.assertEqual([event["status"] for event in events],["cancelled"])

    def test_summary_privacy_and_old_history(self):
        queue = Queue(self.repo,None)
        keys = [queue.submit("render",str(i),{"project":{"scenes":[{"text":"private"}]}}) for i in range(3)]
        queue.update(keys[0],state="done",elapsed_ms=400,result={"duration":1300,"timeline":[{},{}]})
        self.assertEqual(self.repo.queued_ids(),keys[1:])
        self.assertEqual(self.repo.queued_ids(1),keys[1:2])
        self.assertEqual(self.repo.render_totals(),(1,1300,400))
        self.assertEqual(self.repo.render_history("omnivoice","off"),[(400,2)])
        self.assertEqual(self.repo.render_history("omnivoice","asr"),[])
        self.assertEqual(self.repo.render_history("laras","off"),[])
        summaries=self.repo.job_summaries()
        self.assertEqual([row["id"] for row in summaries],keys[::-1])
        for row in summaries:
            self.assertNotIn("payload",row)
            self.assertNotIn("result",row)
