import unittest
import numpy as np
from backend.evaluation.contracts import CASES, Candidate
from backend.evaluation.alignment import align, tokens
from backend.evaluation.acoustic import signal_stats
from backend.evaluation.prosody import contour
from backend.evaluation.ranking import rank
from backend.speech import inverse,normalize


class Regression(unittest.TestCase):
    def test_benchmark_cases(self):
        self.assertGreaterEqual(len(CASES),15)
        for text in CASES.values():
            result = align(text,[dict(start=100,end=200,text=text)])
            self.assertEqual((result["wer"],result["cer"]),(0,0))
            self.assertEqual(result["alignment"][-1]["end"],200)

    def test_deleted_words_affect_selection(self):
        text = CASES["ending"]
        reports = [align(text,[dict(text=" ".join(text.split()[:-n]),start=0,end=400)]) for n in (1,3)]
        self.assertEqual([r["wer"] for r in reports],[12.5,37.5])
        self.assertLess(rank(reports[0]),rank(reports[1]))
        self.assertIsNone(reports[0]["alignment"][-1]["start"])
        self.assertEqual(align(text,[])["wer"],100)

    def test_indonesian_forms(self):
        self.assertEqual(inverse(normalize("Rp25.000,50 pada 17/08/2026",{},"id")),"Rp25000,50 pada 17/08/2026")
        self.assertEqual(tokens("3 kg"),tokens("tiga kilogram"))
        self.assertEqual(tokens("Rp10.000"),tokens("sepuluh ribu rupiah"))
        self.assertEqual(tokens("17-08-2026"),tokens("tujuh belas Agustus dua ribu dua puluh enam"))

    def test_titles_and_invalid_date(self):
        self.assertEqual(tokens("dr. Sari dan Dr. Ali"),tokens("dokter Sari dan doktor Ali"))
        self.assertEqual(normalize("dr.",{"dr.":"custom"},"id"),"custom")
        self.assertEqual(normalize("31/02/2025 3 kg",{},"id"),"31/02/2025 tiga kilogram")

    def test_split_currency_in_asr(self):
        chunks = [dict(text=t,start=i*100,end=i*100+100) for i,t in enumerate(["Rp","25.000","saja"])]
        report = align("dua puluh lima ribu rupiah saja",chunks)
        self.assertEqual(report["wer"],0)
        self.assertEqual(report["alignment"][0]["end"],200)
        self.assertEqual(report["alignment"][-1]["start"],200)
        self.assertEqual(align("Rp saja",chunks[::2])["wer"],0)

    def test_candidate_source(self):
        with self.assertRaises(ValueError):
            Candidate(model="demo")
        with self.assertRaises(ValueError):
            Candidate(model="demo",source="0"*32,provider="omnivoice")

    def test_fixed_tone_and_tail(self):
        rate = 24000
        x = .4*np.sin(2*np.pi*175*np.arange(rate)/rate)
        from backend.analysis_audio import measurements
        padded = np.r_[x,np.zeros(4800)]
        _,rms,active,pitch = measurements(padded,rate)
        result = signal_stats(padded,rms,active)
        self.assertIsNone(result["snr"])
        self.assertEqual(result["tail_ms"],200)
        stats = contour(x,rate,"Mengapa demikian?",dict(gaps=[],tail_ms=0),[],pitch)
        self.assertIn("flat_question",stats["risks"])
        self.assertIn("abrupt_end",stats["risks"])

    def test_stream_timing(self):
        from backend.evaluation.performance import timing
        result = timing([(1,24000),(2.5,24000)],24000)
        self.assertEqual(result["ttfa_ms"],1000)
        self.assertEqual(result["stalls_ms"],500)
        self.assertEqual(result["rtf"],1.25)

    def test_phonetic_minimal_pair(self):
        from backend.evaluation.phonemes import g2p
        self.assertEqual(g2p("bola mental")[-5],"ə")
        self.assertEqual(g2p("kesehatan mental")[-5],"e")
        self.assertEqual(g2p("podcast"),["p","ɔ","d","k","a","s","t"])

    def test_aggregate_errors(self):
        original = "Hari ini kita makan."
        result = align(original,[dict(start=0,end=200,text="Hari ini kita minum susu.")])
        self.assertEqual(result["wer"],50)
        self.assertEqual((result["extra"],result["substitutions"]),(1,1))
        self.assertGreater(result["cer"],0)

    def test_chat_includes_adjacent_response(self):
        from backend.audio_chat import retrieve,reply_to_quoted_question
        question = "Kenapa kita menunggu?"
        rows = [dict(text=question,start=0,end=1400,speaker="A"),
                dict(text="Menanti kereta.",start=1500,end=3200,speaker="B")]
        self.assertEqual(reply_to_quoted_question(question,rows),"Menanti kereta.")
        self.assertIsNone(reply_to_quoted_question("Jam berapa kita pulang?",rows))
        rows.extend(dict(text="Setelah itu.",start=i*1000,end=(i+1)*1000) for i in range(4,19))
        self.assertIn(rows[1],retrieve(question,rows))

    def test_timing_fails_on_no_samples(self):
        from backend.audio import prepare
        with self.assertRaises(ValueError):
            prepare(np.zeros(10),24000)

    def test_reproducible_pitch_baseline(self):
        from backend.analysis_audio import measurements
        wave = .3*np.sin(2*np.pi*200*np.arange(24000)/24000)
        stats,*_ = measurements(wave,24000)
        self.assertAlmostEqual(stats['pitch'],200,delta=2)
        self.assertEqual(stats['clipped'],0)
        self.assertAlmostEqual(stats['speech_ms'],1000,delta=10)

    def test_cancelled_comparison_removes_only_generated_audio(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from backend.evaluation.runner import Evaluator
        from backend.jobs import Cancelled
        import soundfile as sf
        class Cancel:
            def word_segments(self,*args):
                raise Cancelled()
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root/("a"*32+".wav")
            generated = root/("b"*32+".wav")
            for path in (source,generated):
                sf.write(path,np.full(24000,.1),24000)
            task = Evaluator(root,Cancel(),None,None,lambda *_:(generated,{}))
            with self.assertRaises(Cancelled):
                task.run(dict(text="Tes.",candidates=[dict(model="A",provider="omnivoice")]),lambda *_:None)
            self.assertTrue(source.exists())
            self.assertFalse(generated.exists())
