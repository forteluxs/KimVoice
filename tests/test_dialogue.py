import json
import unittest
from pathlib import Path
from typing import get_args
from unittest.mock import Mock, patch

from pydantic import ValidationError

from backend.domain import Project,Scene
from backend.expression import Tone,EXPRESSIONS,resolve
from backend.intelligence import review
from backend.reviewer import Reviewer
from backend.speech import normalize


class Dialogue(unittest.TestCase):
    def test_labels_match_contract(self):
        labels=json.loads((Path(__file__).parents[1]/"frontend/tones.json").read_text())
        self.assertEqual(set(labels),set(get_args(Tone)))
        self.assertTrue(all(len(v)>=2 for v in labels.values()))

    def test_expressions_and_legacy(self):
        p=Project(title="P7",scenes=[dict(text="Halo!")])
        s=p.scenes[0]
        self.assertIsNone(p.intonation(s))
        self.assertEqual(p.speech(s)["speed"],1)
        for tone in EXPRESSIONS:
            scene=Scene(text="Apa kabar?",tone=tone)
            self.assertGreater(p.intonation(scene)[-1][1],0)
            self.assertEqual(p.speech(scene)["text"],scene.text)
        self.assertEqual(resolve("auto","Aku sangat terharu."),"moved")
        self.assertEqual(resolve("auto","Are you happy?"),"curious")
        self.assertEqual(resolve("angry","Senang sekali!"),"angry")
        self.assertEqual(resolve("auto","Aku merasa sedih."),"sad")
        with self.assertRaises(ValidationError):
            Project(title="X",provider="laras",scenes=[dict(text="Halo",tone="sad")])

    def test_turn_timing_and_persistence(self):
        p=Project(title="X",scenes=[dict(text="Mengapa?",speaker="A",voice="a"*32),
                                    dict(text="Karena.",speaker="B",voice="b"*32)])
        self.assertEqual(p.gap(0),630)
        self.assertEqual(p.gap(1),0)
        p.scenes[1].chapter="02"
        self.assertEqual(p.gap(0),2500)
        p.scenes[0].pause=0
        self.assertEqual(p.gap(0),0)
        self.assertEqual(Project.model_validate_json(p.model_dump_json()),p)

    def test_reading_overrides_and_arabic(self):
        self.assertEqual(normalize("Buah apel",{"apel":"X"},"id",True),"Buah X")
        self.assertEqual(normalize("apel sore dan kebun apel",{},"id",True),"apèl soré dan kêbun apél")
        self.assertEqual(normalize("الحمد لله",{},"id",True),"Alhamdulillah")
        self.assertEqual(normalize("الحمد لله",{},"en",True),"الحمد لله")
        s=Scene(text="apel sore",reading="manual")
        self.assertEqual(Project(title="X",natural=True,scenes=[s]).speech(s)["text"],"manual")

    def test_cut_word_is_distinct_from_unrelated_word(self):
        stats=dict(speech_ms=200,pitch=None,clipped=0,gaps=[])
        self.assertIn("truncated",review(stats,"kita bicara","kita bica",None))
        self.assertNotIn("truncated",review(stats,"kita bicara","kita makan",None))

    def test_reference_and_voice_history_stay_separate(self):
        a,b="a"*32,"b"*32
        p=Project(title="X",quality="audio",scenes=[dict(text="Hi",voice=k) for k in [a,b,a]])
        ref=Mock(side_effect=lambda v:100 if v==a else 250)
        reviewer=Reviewer(p,None,ref)
        stats=lambda hz:dict(pitch=hz,peak=.4,speech_ms=500,gaps=[],clipped=0)
        with patch("backend.reviewer.measure",side_effect=[stats(110),stats(250),stats(200)]):
            for i in range(3):
                reviewer.select(i,Path("a.wav"),None)
        self.assertEqual([r["baseline"] for r in reviewer.checks],[100,250,105])
        self.assertEqual(reviewer.checks[-1]["flags"],["drift"])
        self.assertEqual(ref.call_count,2)

    def test_equal_spoken_amount_does_not_retry(self):
        p = Project(title="X",language="id",quality="asr",repair=True,scenes=[dict(text="Rp25.000")])
        reviewer = Reviewer(p,lambda _: "Rp25.000")
        stats = dict(speech_ms=900,gaps=[],clipped=0,pitch=140,peak=.5)
        with patch("backend.reviewer.measure",return_value=stats):
            reviewer.select(0,Path("a.wav"),Mock(side_effect=AssertionError))
        self.assertEqual(reviewer.checks[0]["wer"],0)
        self.assertEqual(reviewer.checks[0]["flags"],[])

    def test_bounded_repair_preserves_best_and_stops_when_clean(self):
        for limit,expected,attempts in [(1,1,1),(2,1,2),(3,3,3)]:
            p=Project(title="X",quality="asr",repair=True,retry_limit=limit,scenes=[dict(text="Hi")])
            rv=Reviewer(p,None)
            rv.inspect=Mock(side_effect=[dict(flags=f,pitch=None) for f in (["missing"],["mismatch"],["repeat"],[])])
            paths=[Path(f"{i:032x}.wav") for i in range(4)]
            retry=Mock(side_effect=paths[1:])
            self.assertEqual(rv.select(0,paths[0],retry),paths[expected])
            self.assertEqual(rv.checks[0]["retries"],attempts)
            self.assertEqual([c.args[0].take for c in retry.call_args_list],[path.stem for path in paths[:attempts]])
        rv.inspect=Mock(side_effect=[dict(flags=["missing"],pitch=None),dict(flags=[],pitch=None)])
        rv.select(0,paths[0],Mock(return_value=paths[1]))
        self.assertEqual(rv.checks[-1]["retries"],1)
        with self.assertRaises(ValidationError):
            Project(title="X",retry_limit=4,scenes=[dict(text="Hi")])
