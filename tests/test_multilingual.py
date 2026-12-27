import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

import numpy as np
import soundfile as sf

from backend import audio
from backend.domain import Project, Scene
from backend.engine import OmniEngine
from backend.evaluation.alignment import tokens
from backend.intelligence import intent
from backend.requests_v1 import Speech
from backend.speech import normalize


class Multilingual(unittest.TestCase):
    def test_mixed_reading_and_acronym_case(self):
        text = "السَّلَامُ عَلَيْكُمْ. Ada api, API, dan podcast."
        self.assertEqual(normalize(text,{},"id",True),
                         "Assalamualaikum. Ada api, ei pi ai, dan podkes.")
        self.assertEqual(normalize("api API",{},"id",False),"api API")
        self.assertEqual(normalize("API",{"API":"custom"},"id",True),"custom")
        self.assertEqual(normalize("كَيْفَ حَالُكَ؟",{},"id",True),"كَيْفَ حَالُكَ؟")
        self.assertEqual(normalize("الحمد لله رب العالمين",{},"id",True),
                         "Alhamdulillahi rabbil alamin")

    def test_segment_overrides_survive_save(self):
        arabic = "كَيْفَ حَالُكَ؟"
        project = Project(title="Demo",natural=True,scenes=[
            dict(text=arabic,language="ar"),dict(text="AI podcast",language="en"),
            dict(text="podcast"),dict(text="AI",language="en",reading="custom")])
        p = Project.model_validate_json(project.model_dump_json())
        plans = [p.speech(s) for s in p.scenes]
        self.assertEqual([r["language"] for r in plans],["ar","en","id","en"])
        self.assertEqual([r["text"] for r in plans],[arabic,"A I podcast","podkes","custom"])
        self.assertEqual(normalize("I saw AI",{"SAW":"custom"},"en",True),"I saw A I")
        self.assertEqual(tokens("AI","en"),tokens("A I","en"))
        self.assertEqual(tokens(arabic,"ar"),tokens("كيف حالك","ar"))
        self.assertEqual(intent(arabic),"question")
        self.assertEqual(p.gap(0),1200)
        self.assertLess(plans[0]["speed"],1)
        self.assertEqual(p.scenes[1].text,"AI podcast")

    def test_v1_language_and_provider(self):
        p = Speech(language="ar",text="مَرْحَبًا، كَيْفَ حَالُكَ؟ بخير.").plan(None)
        self.assertEqual(len(p.scenes),2)
        self.assertEqual(p.speech(p.scenes[0])["language"],"ar")
        self.assertEqual(normalize("ﷺ",{},"en"),"peace and blessings be upon him")
        self.assertEqual(normalize("ﷺ",{},"ar"),"صلى الله عليه وسلم")
        for provider in ("laras","voxcpm2"):
            with self.assertRaises(ValueError):
                Project(provider=provider,title="x",scenes=[dict(text="Hi",language="en")])
            with self.assertRaises(ValueError):
                Speech(model=provider,language="ar",text="أهلا").plan(None)

    def test_engine_maps_standard_arabic_only_at_boundary(self):
        engine = OmniEngine(Path("."))
        model = Mock(sampling_rate=24000)
        model.generate.return_value = [[1]]
        request = dict(text="أهلا",language="ar")
        with patch.dict("sys.modules",omnivoice=Mock()),patch.object(engine,"load",return_value=model):
            engine.synthesize(request,None,None)
        model.generate.assert_called_once_with(text="أهلا",language="arb")
        self.assertEqual(request["language"],"ar")

    def test_question_tail_and_rendered_duration(self):
        s = Scene(text="كيف حالك؟",language="ar")
        p = Project(title="Test",natural=True,scenes=[s])
        self.assertEqual(p.gap(0),180)
        with TemporaryDirectory() as folder:
            root = Path(folder)
            x = .25*np.sin(2*np.pi*170*np.arange(audio.RATE)/audio.RATE)
            sf.write(root/"src.wav",x,audio.RATE)
            timeline = audio.mix(p,[(0,root/"src.wav")],root/"out")
            y,r = sf.read(root/"out.wav")
            self.assertEqual(round(1000*len(y)/r),timeline["duration"])
            self.assertLess(np.max(abs(y)),1)
            self.assertIn(s.text,(root/"out.srt").read_text())
        p.scenes[0].pause = 0
        self.assertEqual(p.gap(0),0)

    def test_declick_on_known_impulse(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            samples = .13*np.sin(2*np.pi*185*np.arange(2*audio.RATE)/audio.RATE)
            samples[audio.RATE] = .94
            sf.write(root/"src.wav",samples,audio.RATE)
            peaks = []
            for enabled in (False,True):
                p = Project(title="Impulse",natural=enabled,scenes=[dict(text="Test.",tone="calm")])
                audio.mix(p,[(0,root/"src.wav")],root/"mix")
                y,_ = sf.read(root/"mix.wav")
                self.assertEqual(len(y),len(samples))
                self.assertGreater(np.std(y),.01)
                peaks.append(np.max(abs(np.diff(y[audio.RATE-1000:audio.RATE+1000]))))
            self.assertLess(peaks[1],peaks[0]/2)

    def test_gain_keeps_peak_shape(self):
        samples = np.array([0,.6,.8,1.,-.7])
        np.testing.assert_allclose(audio.apply_gain(samples,6),samples*.99)
        np.testing.assert_allclose(audio.apply_gain(samples,-6),samples*10**(-6/20))
