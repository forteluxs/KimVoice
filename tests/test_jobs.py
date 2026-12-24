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
