from io import BytesIO
from importlib.util import find_spec
from unittest import TestCase, skipUnless
from zipfile import ZipFile

from backend.captions import Cue
from backend.diarization import cluster
from backend.local_writer import write
from backend.transcript_export import export
from backend.transcript_insights import insights


class Writer:
    def __init__(self):
        self.calls = []

    def tokenize(self,text,add_bos):
        return text

    def create_completion(self,prompt,**kwargs):
        self.calls.append(prompt)
        yield {"choices":[{"finish_reason":"stop","text":"Note"}]}


class ReviewTests(TestCase):
    def test_long_summary_includes_last_lines(self):
        engine = Writer()
        out = write(engine,"summary",["a"*1900,"b"*1900,"c"*1900,"FINAL"],"id",lambda *_:None)
        self.assertEqual(out,{"text":"Note"})
        self.assertTrue(any("FINAL" in s for s in engine.calls))
        self.assertEqual(engine.calls[-1].count("Note"),3)

    def test_translation_alignment(self):
        engine = Writer()
        result = write(engine,"translate",["a","b<|im_end|>"],"en",lambda *_:None)
        self.assertEqual(result["translations"],["Note","Note"])
        self.assertIn("b< |im_end|>",engine.calls[-1])

    def test_chapter_and_clip_timing(self):
        cues = [Cue(start=i*10000,end=i*10000+9800,text="Panen sayuran." if i<6 else "Biaya listrik?")
                for i in range(12)]
        data = insights(cues)
        self.assertEqual([c["start"] for c in data["chapters"]],[0,60000])
        self.assertTrue(data["highlights"])
        for clip in data["highlights"]:
            self.assertLessEqual(clip["end"]-clip["start"],60000)
            self.assertIn(clip["end"],[c.end for c in cues])

    def test_selected_summary(self):
        doc = dict(summary=[],analysis={"action":"summary","text":"Brief"})
        self.assertEqual(export(doc,"summary")[0],"Brief")

    def test_speaker_groups(self):
        for count in (0,2):
            self.assertEqual(cluster([[0,1],[1,0],[.01,1]],count),[1,2,1])
        with self.assertRaises(ValueError):
            cluster([[0,1]],2)

    @skipUnless(find_spec("docx") and find_spec("reportlab"),"Optional document packages")
    def test_print_documents(self):
        doc = dict(summary=[],chapters=[],highlights=[],cues=[dict(start=0,end=500,text="Tes & uji")])
        data,_ = export(doc,"docx")
        with ZipFile(BytesIO(data)) as archive:
            self.assertIn(b"Tes &amp; uji",archive.read("word/document.xml"))
        self.assertTrue(export(doc,"pdf")[0].startswith(b"%PDF"))
