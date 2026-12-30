"""Optional integration check after installing the local CC0 pack."""
import json
from pathlib import Path
from unittest import TestCase, skipUnless

import numpy as np
import soundfile as sf

from backend.post.score import RATE

KIT = Path(__file__).resolve().parents[1] / "frontend/public/sfx"


@skipUnless((KIT / "index.json").is_file(), "Run python3 setup-sfx.py first")
class KitTests(TestCase):
    def test_signal_and_catalogue(self):
        records = json.loads((KIT / "index.json").read_text())
        self.assertEqual(len(records), 320)
        self.assertEqual(len({item["id"] for item in records}), len(records))
        self.assertEqual(len({item["group"] for item in records}), 28)
        for item in records:
            with self.subTest(sound=item["id"]):
                path = KIT / (item["id"] + ".wav")
                self.assertEqual(sf.info(path).subtype, "PCM_24")
                x, rate = sf.read(path, always_2d=True)
                self.assertEqual(rate, RATE)
                self.assertIn(x.shape[1], (1, 2))
                self.assertTrue(0 < np.max(np.abs(x)) <= 1)
                self.assertAlmostEqual(len(x)/rate, item["duration"], delta=.001)
                self.assertTrue(0 <= item["sync"] < item["duration"])
                self.assertTrue(-24 <= item["duck"] <= 0)
