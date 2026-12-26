from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock
import numpy as np
import soundfile as sf

from backend.captions import Cue
from backend.jobs import Cancelled
from backend.transcription import Transcriber, Transcript, recognize, summarize
from backend.transcript_sources import video_id, SAMPLE_RATE


class Transcription(TestCase):
    def setUp(self):
        d = TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = Path(d.name)
        self.audio = self.root/"sample.wav"
        self.engine = Mock()
        self.engine.segments.return_value = [{"timestamp":(0,None),"text":"Tes suara."}]

    def test_canonical_id(self):
        key = "a_b-CdE1234"
        for link in ["youtu.be/"+key+"?si=private","www.youtube.com/watch?v="+key+"&list=other",
                     "m.youtube.com/shorts/"+key,"youtube.com/embed/"+key]:
            self.assertEqual(video_id("https://"+link),key)
        for link in ["file:///tmp/a","https://youtube.com.evil/watch?v="+key,
                     "https://user@youtube.com/watch?v="+key,"http://127.0.0.1/",
                     "https://youtu.be/a/b","https://youtube.com/playlist?list="+key]:
            with self.assertRaises(ValueError):
                video_id(link)

    def test_pause_boundary_and_retry(self):
        x = np.full(SAMPLE_RATE*51,.1)
        x[SAMPLE_RATE*23:SAMPLE_RATE*24] = 0
        sf.write(self.audio,x,SAMPLE_RATE)
        task = Transcriber(self.root,self.engine,Mock())
        spec = dict(source="sample",language="id")
        def stop(i,n):
            if i==1:
                raise Cancelled()
        with self.assertRaises(Cancelled):
            task.run(spec,stop)
        self.assertEqual(self.engine.segments.call_count,1)
        data = task.run(spec,lambda *_:None)
        self.assertEqual(self.engine.segments.call_count,3)
        cues = data["cues"]
        self.assertEqual(cues[0]["end"],23940)
        self.assertEqual(cues[1]["start"],cues[0]["end"])
        self.assertEqual(cues[-1]["end"],51000)
        self.assertEqual(len(data["summary"]),1)

    def test_more_than_2000_cues(self):
        self.engine.segments.return_value=[dict(timestamp=(i/10,(i+1)/10),text="Testing.") for i in range(250)]
        sf.write(self.audio,np.full(SAMPLE_RATE*225,.1),SAMPLE_RATE)
        sheet = recognize(self.audio,self.engine,"en",lambda *_:None,long=True)
        self.assertIsInstance(sheet,Transcript)
        self.assertEqual(len(sheet.cues),2250)
        self.assertIn("00:03:45,000",sheet.serialize("srt"))

    def test_extract_order_and_deduplication(self):
        cues=[Cue(start=i*2000,end=(i+1)*2000,text=s) for i,s in enumerate([
            "Air bersih penting untuk kesehatan.","Air bersih penting untuk kesehatan.",
            "Pengolahan air dimulai dengan penyaringan.","Lalu lakukan pengujian laboratorium.",
            "Hasil pengujian dicatat setiap bulan."])]
        highlights=summarize(cues)
        self.assertEqual(len(highlights),2)
        self.assertLess(highlights[0]["start"],highlights[1]["start"])
        for item in highlights:
            self.assertIn(item,[c.model_dump() for c in cues])
