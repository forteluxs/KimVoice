"""Opt-in CPU smoke test using an isolated adapter and a generated voice sample."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import numpy as np

from backend.domain import Training
from backend.engine import OmniEngine
from backend.config import checkpoint


@unittest.skipUnless(os.getenv("KV_REAL"),"set KV_REAL=1 to run the CPU test")
class Adapter(unittest.TestCase):
    def test_train_and_load(self):
        engine = OmniEngine(checkpoint())
        with TemporaryDirectory() as directory:
            prompt = Path(directory)/"test.pt"
            adapter = Path(directory)/"adapter"
            engine.encode((Path(__file__).parent/"fixtures/tes-omnivoice-laki.wav"),"Selamat pagi, ini tes suara.",prompt)
            spec = Training(name="test",samples=["a"*32],steps=1)
            steps = []
            loss = engine.train(spec,[prompt],adapter,lambda i,total: steps.append((i,total)))
            self.assertEqual(steps,[(0,1),(1,1)])
            self.assertTrue(np.isfinite(loss))
            self.assertFalse(engine.loaded)
            audio, rate = engine.synthesize(dict(text="Selamat pagi.",language="id",num_step=4),prompt,adapter)
            self.assertTrue(rate==24000 and np.isfinite(audio).all() and np.any(audio))
            engine.release()
