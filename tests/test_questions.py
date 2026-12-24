import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import soundfile as sf

from backend.audio import RATE


class QuestionExperiment(unittest.TestCase):
    def test_variations(self):
        from experiments.questions import render
        with TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "input.wav"
            output = root / "clips"
            sf.write(source, .2*np.sin(2*np.pi*175*np.arange(RATE)/RATE), RATE)
            original = source.read_bytes()
            render(source, output)
            self.assertEqual(source.read_bytes(), original)
            clips = sorted(output.glob("0*.wav"))
            self.assertEqual(len(clips), 5)
            self.assertEqual(len({f.read_bytes() for f in clips}), 5)
            for path in clips:
                x, rate = sf.read(path.with_suffix(".mp3"))
                self.assertEqual(rate, RATE)
                self.assertTrue(1 < len(x)/rate < 1.6)
                self.assertTrue(0 < np.max(np.abs(x)) < 1)
            with self.assertRaises(FileExistsError):
                render(source, output)

    def test_reject_silence_and_stereo(self):
        from experiments.questions import reshape, pm
        for shape in [(RATE,), (2,RATE)]:
            with self.assertRaises(ValueError):
                reshape(pm.Sound(np.zeros(shape), RATE), [(0,0,1),(1,0,1)])

    def test_question_mix_reuses_take_and_retimes_subtitles(self):
        from backend.domain import Project, Render
        from backend.service import Production
        from backend.store import SQLite
        from .test_flow import Stub

        with TemporaryDirectory() as directory:
            root = Path(directory)
            engine = Stub()
            service = Production(root, SQLite(root/"test.db"), engine, "test")
            project = Project(title="A", enhance=False, scenes=[
                dict(text="Mengapa demikian?"), dict(text="Begini.")])

            def export(name):
                return service.render(name, Render(project=project), lambda *_: None)["timeline"]

            old = export("old")
            self.assertEqual(old[0]["end"], 1000)
            project.curious_questions = True
            new = export("new")
            self.assertGreater(new[0]["end"], old[0]["end"])
            self.assertEqual(new[1]["start"], new[0]["end"]+1200)
            self.assertEqual(new[1]["end"]-new[1]["start"], 1000)
            self.assertIn("Mengapa demikian?", (root/"new.srt").read_text())
            self.assertEqual(engine.count, 2)
            project.language = "en"
            self.assertFalse(project.use_curious(project.scenes[0]))
            project.language = "id"
            project.scenes[0].text = "Apa yang sebenarnya terjadi hari ini?"
            self.assertFalse(project.use_curious(project.scenes[0]))

    def test_preserve_unvoiced_audio(self):
        from backend.prosody import apply_contour, CURIOUS
        for n in (RATE//4, RATE, 7*RATE):
            x = np.zeros(n)
            self.assertIs(apply_contour(x, RATE, CURIOUS), x)
