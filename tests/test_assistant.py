from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import numpy as np
import soundfile as sf

from backend.domain import uid
from backend.post.assistant import assist, recommend
from backend.post.score import Mix, RATE


class AssistantTests(TestCase):
    def setUp(self):
        clip = dict(asset=uid(), start=0, length=1000)
        self.spec = Mix(title="A/B", seconds=15, duck=0, tracks=[
            dict(role="sing", clips=[clip], eq=(-12, 0, 0)),
            dict(role="music", clips=[clip], automation=[dict(ms=0, db=0)]),
            dict(role="sfx", clips=[clip], mute=True)])
        self.rows = [dict(index=i, speech=False, rms=-22, peak=-3, crest=19, low=.6, high=.3)
                     for i in range(2)]

    def test_limits_and_source_preservation(self):
        self.spec.tracks[1].gain = -59
        before = self.spec.model_dump()
        b, gap = recommend(self.spec, self.rows, np.array([[.001]*5, [.1]*5]))
        self.assertEqual(gap, dict(gap=-20, target=2))
        self.assertEqual(b.tracks[1].gain, -60)
        self.assertEqual(b.tracks[0], self.spec.tracks[0])
        self.assertEqual(b.mastering.preset, "Natural")
        self.assertEqual(self.spec.model_dump(), before)
        self.assertEqual(b, Mix(**b.model_dump()))

    def test_disjoint_and_existing_fx(self):
        self.spec.tracks[0].fx = True
        b, gap = recommend(self.spec, self.rows, np.array([[1,1,0,0], [0,0,1,1]]))
        self.assertIsNone(gap)
        self.assertFalse(b.tracks[0].compress)
        self.assertEqual(b.tracks[1], self.spec.tracks[1])

    def test_detect_and_replay(self):
        def speech(x):
            self.assertEqual(x.shape, (80000,))
            return ["Speech"]

        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            path = folder/"test.wav"
            sf.write(path, np.sin(np.arange(RATE)*.2)*.1, RATE)
            steps = []
            result = assist(self.spec, lambda _:path, folder, lambda *args:steps.append(args), speech)
            self.assertEqual(result["balance"]["target"], 5)
            self.assertAlmostEqual(result["balance"]["actual"], 5, delta=.25)  # half a fader step
            self.assertEqual(result["suggested"]["tracks"][1]["gain"], -5)
            self.assertEqual(len(result["observations"]), 2)
            self.assertEqual(steps, [(i,10) for i in range(11)])
            for name in ("before.wav","master.wav"):
                self.assertEqual(sf.info(folder/name).frames, 15*RATE)
            self.spec.tracks[1].solo = True
            sf.write(path, np.zeros(RATE), RATE)
            with self.assertRaisesRegex(ValueError, "Silent mix"):
                assist(self.spec, lambda _:path, folder, lambda *_:None)
