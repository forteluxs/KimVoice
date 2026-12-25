from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import numpy as np
import soundfile as sf

from backend.audio import RATE
from backend.swap_audio import follow_pitch, pitch_distance
from backend.voiceswap import BLOCK, convert_track, mix_track, representative


def tone(hz, frames=RATE):
    return .2*np.sin(np.arange(frames)*2*np.pi*hz/RATE)


class Identity:
    def convert(self, samples, source, target):
        return samples


class Conversion(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.source = Path(tmp.name)/"source.wav"
        self.result = Path(tmp.name)/"result.wav"

    def test_last_sample_and_join(self):
        sf.write(self.source,tone(180,BLOCK+1),RATE)
        progress = []
        convert_track(Identity(),self.source,self.result,None,None,False,
                      lambda i,n: progress.append((i,n)))
        self.assertEqual(progress,[(0,2),(1,2)])
        np.testing.assert_allclose(sf.read(self.source)[0],sf.read(self.result)[0],atol=.0002)

    def test_cancel_before_next_block(self):
        sf.write(self.source,tone(180,BLOCK+1),RATE)
        def tick(i,n):
            if i:
                raise InterruptedError()
        with self.assertRaises(InterruptedError):
            convert_track(Identity(),self.source,self.result,None,None,False,tick)
        self.assertEqual(sf.info(self.result).frames,BLOCK)

    def test_silent_and_short_samples(self):
        for x in (np.zeros(RATE),tone(120,100)):
            sf.write(self.source,x,RATE)
            with self.assertRaises(ValueError):
                representative(self.source,lambda: None)

    def test_pitch_and_no_voiced_frames(self):
        a,b = tone(150),tone(225)
        self.assertGreater(pitch_distance(a,b),6)
        self.assertLess(pitch_distance(a,follow_pitch(a,b)),.2)
        self.assertIsNone(pitch_distance(a,a*0))

    def test_background_headroom_and_duration(self):
        bed = self.source.with_name("bed.wav")
        sf.write(self.source,tone(150)*4,RATE)
        sf.write(bed,tone(150)*4,RATE)
        mix_track(self.source,bed,self.result,lambda:None)
        x,_ = sf.read(self.result)
        self.assertAlmostEqual(max(abs(x)),.94,places=4)
        sf.write(bed,tone(150,100),RATE)
        with self.assertRaises(ValueError):
            mix_track(self.source,bed,self.result,lambda:None)
