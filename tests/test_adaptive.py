from pathlib import Path
from tempfile import TemporaryDirectory
from typing import get_args
from unittest import TestCase

import numpy as np
import soundfile as sf

from backend.post.adaptive import STYLES, bands, process, limit, CEILING
from backend.post.mixer import meter, normalize, reference_profile
from backend.post.score import Mastering, RATE


class AdaptiveTests(TestCase):
    def setUp(self):
        self.x = np.random.default_rng(3).normal(0, .03, (RATE,2)).astype("float32")

    def test_unity_and_preset_contract(self):
        self.assertEqual(tuple(STYLES), get_args(Mastering.model_fields["preset"].annotation))
        np.testing.assert_allclose(sum(bands(self.x)), self.x, atol=1e-7)
        original = self.x.copy()
        results = []
        for name in STYLES:
            y, info = process(self.x, name)
            self.assertEqual(y.shape,self.x.shape)
            self.assertTrue(np.isfinite(y).all())
            self.assertLessEqual(max(info["reduction"]),3)
            self.assertTrue(all(not np.allclose(y, other) for other in results))
            results.append(y)
        np.testing.assert_array_equal(self.x, original)

    def test_linked_detector_and_mono(self):
        self.x[:,1] = self.x[:,0]
        self.x[2000] = 1
        for name in STYLES:
            y, _ = process(self.x, name)
            np.testing.assert_array_equal(y[:,0], y[:,1])
        self.x[:,1] *= .25
        y, _ = process(self.x, "Natural")
        np.testing.assert_allclose(y[:,1],y[:,0]*.25,atol=1e-6)

    def test_intersample_and_boundary(self):
        # A quarter-rate tone with peaks halfway between sample instants.
        t = np.arange(RATE*2)
        wave = np.sin(np.pi*t/2+np.pi/4)
        x = np.column_stack([wave,wave*.3]).astype("float32")
        self.assertLess(np.abs(x).max(), 10**(CEILING/20))
        self.assertGreater(limit(x),1)
        np.testing.assert_allclose(x[:,1],x[:,0]*.3,atol=1e-6)
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"limit.wav"
            sf.write(path,x,RATE,subtype="PCM_24")
            self.assertLessEqual(meter(path)[1], CEILING)
            self.x[RATE//2] = 1
            info = {}
            report = normalize(self.x,-12,path,lambda:None,info)
            self.assertGreater(info["limiter"],0)
            self.assertLessEqual(report["true_peak"], CEILING)
            self.assertTrue(report["limited"])

    def test_reference_and_invalid_input(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            path = folder/"asset.wav"
            sf.write(path,self.x[:22050,0],22050)
            ref = reference_profile(path,folder)
            y, info = process(self.x,"Natural",ref)
            self.assertTrue(np.isfinite(y).all())
            self.assertLess(info["width"],1)
            self.assertLessEqual(max(map(abs,info["tone"])),2)
            self.assertNotEqual(info["tone"],[0,0,0])
            for frames in (30, RATE):
                sf.write(path,np.zeros(frames),RATE)
                with self.assertRaises(ValueError):
                    reference_profile(path,folder)
        with self.assertRaises(ValueError):
            Mastering(reference="../bad")
