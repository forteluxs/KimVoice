from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from zipfile import ZipFile

import numpy as np
import soundfile as sf

from backend.domain import uid
from backend.jobs import Cancelled
from backend.pitch.production import Master, master, split
from backend.post.studio import Studio
from backend.store import SQLite


class HalfMix:
    def separate(self, source, voice, bed, tick):
        data, rate = sf.read(source)
        sf.write(voice, data*.5, rate, subtype="FLOAT")
        tick(1, 1)


class ProductionTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.studio = Studio(self.root, SQLite(self.root/"db"), None)
        t = np.arange(48001)/48000
        self.song = np.column_stack((.2*np.sin(1200*t), .1*np.sin(2100*t)))
        self.original = self.save(self.song)
        self.dry = split(self.studio, HalfMix(), dict(asset=self.original), self.tick)

    def save(self, data, backing=None):
        src = self.root/"input.wav"
        sf.write(src, data, 48000, subtype="FLOAT")
        return self.studio.save(src, "Test", None, backing=backing)["id"]

    @staticmethod
    def tick(i, n):
        pass

    def test_edited_stem_preserves_original_residual_and_odd_length(self):
        pair = self.dry["backing"]
        dry, _ = sf.read(self.studio.source(pair["vocal"]))
        self.assertEqual(dry.shape, self.song.shape)
        edited = self.save(dry*.7, pair)
        key = uid()
        report = master(self.studio, key, dict(asset=edited, backing=True, gain=-3), self.tick)
        self.assertLess(report["true_peak"], 0)
        with ZipFile(self.root/f"{key}.zip") as z:
            vocal, bed = [sf.read(BytesIO(z.read(n)))[0] for n in z.namelist()]
        np.testing.assert_allclose(bed+dry, self.song, atol=1e-7)
        np.testing.assert_allclose(vocal, dry*.7*10**(-3/20), atol=1e-7)
        self.assertEqual(sf.info(self.root/f"{key}.wav").frames, len(dry))

    def test_missing_pair_or_length_mismatch_never_publishes(self):
        short = self.save(self.song[:-1], self.dry["backing"])
        for asset in (self.original, short):
            key = uid()
            with self.assertRaises(ValueError):
                master(self.studio, key, dict(asset=asset, backing=True), self.tick)
            self.assertFalse(list(self.root.glob(key+".*")))

    def test_cancel_then_retry_without_backing(self):
        def stop(i, n):
            if i:
                raise Cancelled()
        key = uid()
        payload = dict(asset=self.dry["id"])
        before = set(self.root.iterdir())
        with self.assertRaises(Cancelled):
            master(self.studio, key, payload, stop)
        self.assertEqual(before, set(self.root.iterdir()))
        master(self.studio, key, payload, self.tick)
        with ZipFile(self.root/f"{key}.zip") as z:
            self.assertEqual(z.namelist(), ["01-sing.wav"])

    def test_limits(self):
        for options in (dict(gain=13), dict(gain=float("nan")), dict(lufs=-9), dict(lufs=-25)):
            with self.assertRaises(ValueError):
                Master(asset=self.original, **options)
