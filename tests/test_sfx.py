from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import numpy as np
import soundfile as sf

from backend.domain import uid
from backend.post.mixer import active_tracks, combine
from backend.post.score import Mix, RATE


class EffectTests(TestCase):
    def test_sidechain_only_uses_active_vocals_and_preserves_legacy_mix(self):
        clip = dict(asset=uid(), start=0, length=500)
        spec = Mix(title="SFX", seconds=15, duck=6,
                   tracks=[dict(role=role, clips=[clip]) for role in ("sfx", "music", "vo")])
        with TemporaryDirectory() as folder:
            path = Path(folder) / "fx.wav"
            sf.write(path, np.full((RATE//2, 2), .25), RATE)

            def levels():
                buses = {}
                combine(spec, active_tracks(spec), lambda _: path, Path(folder),
                        lambda _: None, lambda _, t, x: buses.update({t.role: x[RATE//4, 0]}))
                return buses

            old = levels()
            self.assertAlmostEqual(old["sfx"], .25)
            self.assertAlmostEqual(old["music"], .1253, places=3)
            spec.sfx_duck = 12
            new = levels()
            self.assertAlmostEqual(new["sfx"], .0628, places=3)
            self.assertEqual(old["music"], new["music"])
            spec.tracks[-1].mute = True
            self.assertEqual(levels()["sfx"], .25)
            for bad in (-1, 25, float("nan")):
                with self.assertRaises(ValueError):
                    Mix(**{**spec.model_dump(), "sfx_duck": bad})
