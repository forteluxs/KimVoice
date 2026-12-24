import tempfile
import unittest
from pathlib import Path

import numpy as np
import soundfile as sf

from backend.audio import RATE
from backend.domain import Dataset, Project, Training, uid
from backend.jobs import Cancelled
from backend.service import Production
from backend.store import SQLite


class FakeEngine:
    def __init__(self):
        self.calls = []

    def synthesize(self, request, prompt, adapter):
        self.calls.append((request,prompt,adapter))
        return np.sin(np.arange(RATE)*.05)*(.2 if adapter else .1),RATE

    def train(self, spec, samples, dest, tick):
        dest.mkdir()
        (dest/"weights").write_bytes(b"test")
        tick(1,1)
        return .7


class TrainingTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.db = SQLite(self.root/"studio.db")
        self.engine = FakeEngine()
        self.prod = Production(self.root,self.db,self.engine,"m1")
        self.studio = self.prod.training
        self.key = self.voice()
        self.spec = Training(name="Test",samples=[self.key],steps=1,transcripts={self.key:"Correction."})

    def voice(self):
        key = uid()
        self.db.put("voice",key,dict(transcript="Original.",adapter=None))
        sf.write(self.root/f"{key}.wav",.005*np.sin(np.arange(RATE)*.05),RATE)
        (self.root/f"{key}.pt").write_bytes(b"prompt")
        return key

    def run_job(self, kind, body):
        key = uid()
        result = self.prod.execute(kind,key,body,lambda *_:None)
        return key,result

    def test_dataset(self):
        other = self.voice()
        report = self.studio.inspect(self.spec)
        self.assertEqual(report["samples"][0]["warnings"],["length","quiet"])
        with self.assertRaisesRegex(ValueError,"Duplicate recording"):
            self.studio.inspect(Dataset(samples=[self.key,other]))
        with self.assertRaises(ValueError):
            Dataset(samples=[self.key,self.key])
        with self.assertRaises(ValueError):
            Dataset(samples=[self.key],transcripts={other:"other"})
        for change in ({"rank":3},{"learning_rate":0},{"seed":-1},{"samples":[self.key,other]}):
            with self.assertRaises(ValueError):
                Training.model_validate(self.spec.model_dump()|change)
        sf.write(self.root/f"{self.key}.wav",np.zeros(RATE),RATE)
        with self.assertRaisesRegex(ValueError,"Silent"):
            self.studio.inspect(self.spec)

    def test_cancel_cleans_staging(self):
        def cancel(i,n):
            if i: raise Cancelled()
        files = set(self.root.iterdir())
        with self.assertRaises(Cancelled):
            self.studio.train(uid(),self.spec,cancel)
        self.assertEqual(set(self.root.iterdir()),files)
        self.assertFalse(self.db.items("adapter"))

    def test_compare_and_use_reference(self):
        adapter,_ = self.run_job("training",self.spec.model_dump())
        args = dict(adapter=adapter,reference=self.key)
        _,pair = self.run_job("comparison",dict(**args,text="Usia 40 tahun?"))
        self.assertFalse(pair["identical"])
        a,b = self.engine.calls
        self.assertEqual(a[:2],b[:2])
        self.assertEqual(a[0]["prompt_text"],"Correction.")
        self.assertEqual(a[0]["text"],"Usia empat puluh tahun?")
        self.assertIsNone(a[2])
        self.assertEqual(b[2],self.root/adapter)
        voice,_ = self.run_job("voice",dict(**args,name="Tuned"))
        self.assertEqual(self.db.get("voice",self.key)["transcript"],"Original.")
        self.assertEqual(self.db.get("voice",voice)["transcript"],"Correction.")
        self.assertEqual((self.root/f"{voice}.pt").read_bytes(), b"prompt")
        p = Project(title="P",scenes=[dict(text="Mengapa?",voice=voice)])
        self.prod.clip(p,p.scenes[0])
        self.assertEqual(self.engine.calls[-1][2],self.root/adapter)
        self.assertEqual(self.engine.calls[-1][0]["prompt_text"],"Correction.")
        self.studio.version = "m2"
        with self.assertRaisesRegex(ValueError,"base model"):
            self.run_job("comparison",dict(**args,text="Hello"))

    def test_identical_pair_and_cancelled_comparison(self):
        from backend.domain import Comparison
        adapter,_ = self.run_job("training",self.spec.model_dump())
        spec = Comparison(adapter=adapter,reference=self.key,text="Test")
        original = self.engine.synthesize
        self.engine.synthesize = lambda request,prompt,weights: original(request,prompt,None)
        before = set(self.root.iterdir())
        def cancel(i,total):
            if i == 1:
                raise Cancelled()
        with self.assertRaises(Cancelled):
            self.studio.compare(spec,cancel)
        self.assertEqual(set(self.root.iterdir()),before)
        self.assertTrue(self.studio.compare(spec,lambda *_:None)["identical"])
