from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless

import numpy as np
import soundfile as sf
from scipy.signal import correlate

from backend.domain import uid
from backend.jobs import Cancelled
from backend.pitch.enhance import Enhance, process, shape
from backend.post.studio import Studio
from backend.store import SQLite

MODEL = Path(__file__).resolve().parents[1]/"models"/"bd.rnnn"


class EnhancementTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.studio = Studio(self.root, SQLite(self.root/"db"), None)
        self.t = np.arange(72001)/48000
        self.wave = .15*np.sin(2*np.pi*223*self.t)
        self.wave[29000:33000] *= .05
        self.wave[40000:42000] *= .2
        self.raw = self.root/"test.wav"
        sf.write(self.raw, np.column_stack((self.wave, self.wave*.6)), 48000, subtype="FLOAT")
        self.asset = self.studio.save(self.raw, "Test", None, split_from=uid())

    def run_effects(self, **params):
        result = process(self.studio, MODEL, dict(asset=self.asset["id"], **params), lambda i,n:None)
        self.assertEqual(result["backing"], self.asset["backing"])
        data, rate = sf.read(self.studio.source(result["id"]))
        self.assertEqual((rate, data.shape), (48000, (72001, 2)))
        self.assertLess(np.abs(data).max(), 1)
        return data

    def test_bounded_controls(self):
        for values in ({}, dict(denoise=-1), dict(denoise=101), dict(deess=13), dict(breath=-1),
                       dict(presence=5), dict(declick="yes"), dict(breath=1, model="file")):
            with self.assertRaises(ValueError):
                Enhance(asset=uid(), **values)

    def test_deess_attenuates_high_band_more_than_low(self):
        spec = Enhance(asset=uid(), deess=6)
        for hz, low, high in [(220, .99, 1.01), (9000, .45, .65)]:
            data = np.sin(2*np.pi*hz*self.t)[:, None]
            ratio = np.std(shape(data.copy(), spec))/np.std(data)
            self.assertTrue(low<ratio<high, ratio)

    def test_breath_reduces_quiet_noise_preserving_loud_section(self):
        x = self.wave.copy()
        x[20000:40000] = np.random.default_rng(11).normal(0,.004,20000)
        y = shape(x[:,None].copy(), Enhance(asset=uid(), breath=8))[:,0]
        self.assertLess(np.std(y[26000:34000]), .55*np.std(x[26000:34000]))
        np.testing.assert_allclose(y[1000:12000], x[1000:12000])

    def test_cancel_and_missing_model_do_not_create_asset(self):
        before = set(self.root.iterdir())
        def stop(i,n):
            if i:
                raise Cancelled()
        for tick, error in ((stop, Cancelled), (lambda i,n:None, ValueError)):
            with self.assertRaises(error):
                process(self.studio, self.root/"missing", dict(asset=self.asset["id"],denoise=50),tick)
            self.assertEqual(set(self.root.iterdir()),before)

    def test_declick_retains_odd_length_and_channel_balance(self):
        y = self.run_effects(declick=True, deess=3, presence=2, breath=4)
        np.testing.assert_allclose(y[:,0]*.6, y[:,1], atol=.0001)

    @skipUnless(MODEL.is_file(), "Run bash setup-enhance.sh for the optional model")
    def test_neural_filter_compensates_delay(self):
        y = self.run_effects(denoise=100)
        lag = np.argmax(correlate(y[:,0], self.wave))-len(y)+1
        # Filtering changes the phase of a single sinusoid. Allow 0.25 ms,
        # well below the uncompensated 10 ms frame, and check a broadband sweep.
        self.assertLessEqual(abs(lag), 12)
        phase = 2*np.pi*(165*self.t+25*self.t**2)
        sweep = sum(.16*np.sin(k*phase)/k for k in range(1, 13))
        sf.write(self.raw, np.column_stack((sweep, sweep)), 48000, subtype="FLOAT")
        self.asset = self.studio.save(self.raw, "Sweep", None, split_from=uid())
        y = self.run_effects(denoise=100)
        lag = np.argmax(correlate(y[:,0], sweep))-len(y)+1
        self.assertLessEqual(abs(lag), 2)
