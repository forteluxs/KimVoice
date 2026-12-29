from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import numpy as np
import soundfile as sf

from backend.domain import uid
from backend.post.mixer import automate, channel
from backend.post.score import GainPoint, Mix, RATE, Track


class MultitrackTests(TestCase):
    def test_old_projects_are_unity_and_flat(self):
        mix = Mix(title="Legacy", seconds=15, tracks=[dict(role="sing", clips=[])])
        track = mix.tracks[0]
        self.assertEqual(track.eq, (0, 0, 0))
        bus = np.ones((RATE, 2))
        automate(bus, track.automation)
        self.assertTrue((bus == 1).all())

    def test_rejects_invalid_timing_and_levels(self):
        start = dict(ms=0, db=0)
        end = dict(ms=15000, db=1)
        for settings in (dict(automation=[end, start]), dict(automation=[start, start]),
                         dict(automation=[dict(ms=15001, db=0)]), dict(automation=[dict(ms=1, db=-61)]),
                         dict(automation=[dict(ms=i, db=0) for i in range(129)]),
                         dict(eq=[0, 0]), dict(eq=[0, 13, 0]), dict(eq=[0, np.nan, 1])):
            with self.subTest(settings=settings), self.assertRaises(ValueError):
                Mix(title="Invalid", seconds=15, tracks=[dict(role="music", clips=[], **settings)])
        Mix(title="OK", seconds=15, tracks=[dict(role="music", clips=[], automation=[start,end])])

    def test_interpolates_db_across_second_and_holds_edges(self):
        bus = np.ones((RATE*2, 2), dtype="float32")
        automate(bus, [GainPoint(ms=500, db=-12), GainPoint(ms=1500, db=0)])
        for ms, db in [(0,-12), (500,-12), (999,-6.012), (1000,-6), (1250,-3), (1500,0), (1999,0)]:
            np.testing.assert_allclose(bus[ms*48], 10**(db/20), atol=1e-6)

    def test_eq_gain_pan_and_single_point_compose(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            signal = .1*np.sin(2*np.pi*1200*np.arange(RATE)/RATE)
            src = folder/"tone.wav"
            sf.write(src, signal, RATE, subtype="FLOAT")
            track = Track(role="sing", gain=-1, pan=.5, eq=[0, 6, 0], automation=[dict(ms=500, db=-2)],
                          clips=[dict(asset=uid(), start=0, length=1000)])
            result = channel(track, RATE, lambda _:src, folder)
            self.assertEqual(result.shape, (RATE, 2))
            gain = np.std(result[4800:-4800],axis=0)/np.std(signal)
            np.testing.assert_allclose(gain, np.sqrt([.5,1.5])*10**(3/20), rtol=.001)
