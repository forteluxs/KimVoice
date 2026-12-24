import unittest
import numpy as np

from backend.audio import RATE
from backend.domain import Project
from backend.narration import CURIOUS, Narration, STYLES
from backend.prosody import apply_contour


class NarrationTests(unittest.TestCase):
    def test_rules_and_compatibility(self):
        p = Project(title="Test", scenes=[{"text":"Coba"+m} for m in
                                         (".", ",", "?", "!", "...", ":", "—", "…")])
        self.assertIsNone(p.intonation(p.scenes[0]))
        self.assertEqual(set(STYLES), set(Narration)-{Narration.ORIGINAL})
        original = [p.speech(scene) for scene in p.scenes]
        p.curious_questions = True
        for style in STYLES:
            p.narration = style
            curves = [p.intonation(s) for s in p.scenes]
            self.assertEqual(len(set(map(tuple, curves))), 7)
            self.assertEqual(curves[4], curves[-1])
            self.assertEqual(curves[2], CURIOUS)
            self.assertEqual([p.speech(s) for s in p.scenes], original)
            self.assertGreater(p.gap(4), p.gap(0))
            self.assertLess(p.gap(1), p.gap(5))
            self.assertEqual(p.gap(5), p.gap(6))
            self.assertEqual(p.gap(7), 0)
            self.assertEqual(Project.model_validate_json(p.model_dump_json()).narration, style)
        p.scenes[0].pause = 499
        self.assertEqual(p.gap(0), 499)
        p.scenes[1].paragraph = True
        self.assertEqual(p.gap(1), p.pauses.paragraph)

    def test_long_voice_and_different_rates(self):
        samples = .1*np.sin(2*np.pi*185*np.arange(RATE*7)/RATE)
        p = Project(title="Test", scenes=[{"text":"Akhir."}])
        for style in (Narration.DAKWAH, Narration.PODCAST):
            p.narration = style
            x = apply_contour(samples, RATE, p.intonation(p.scenes[0]))
            self.assertTrue(np.isfinite(x).all())
            self.assertEqual(len(x)>len(samples), style==Narration.DAKWAH)
