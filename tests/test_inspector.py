from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import numpy as np
import soundfile as sf

from backend.audio import RATE
from backend.inspector import BLOCK, events, process


class Inspection(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.src = self.root/"speech.wav"
        self.dst = self.root/"copy.wav"

    def scan(self,*args):
        return process(self.src,self.root,lambda *_:None,*args)

    def test_selected_defect_only(self):
        x = np.sin(np.arange(BLOCK+RATE)*.045)*.12
        x[[RATE//2,BLOCK+RATE//2]] = .91
        sf.write(self.src,x,RATE)
        original = self.src.read_bytes()
        report = self.scan()
        marks = [m for m in report["markers"] if m["fixable"]]
        self.assertEqual(len(marks),2)
        self.assertGreater(marks[1]["start"],BLOCK)
        result = self.scan(self.dst,{marks[1]["start"]})
        edited = sf.read(self.dst,dtype="int16")[0]
        before = sf.read(self.src,dtype="int16")[0]
        self.assertEqual(len(edited),len(before))
        self.assertEqual(self.src.read_bytes(),original)
        changes = np.flatnonzero(edited!=before)
        self.assertGreater(len(changes),0)
        self.assertTrue(changes.min()>=marks[1]["start"] and changes.max()<marks[1]["end"])
        self.assertEqual(result["changed"],len(changes))
        self.assertLess(abs(edited[BLOCK+RATE//2]),5000)

    def test_no_arbitrary_edits(self):
        sf.write(self.src,np.zeros(RATE),RATE)
        self.assertFalse(self.scan()["markers"])
        with self.assertRaises(ValueError):
            self.scan(self.dst,{3})

    def test_clip_and_treble_are_review_only(self):
        x = np.sin(np.arange(RATE)*2*np.pi*9000/RATE)*.01
        x[200:235]=1
        marks = list(events(x,x))
        self.assertEqual({k for k,*_ in marks},{"clip","hiss"})
        self.assertFalse(any(m[-1] for m in marks))

    def test_cluster(self):
        x = np.zeros(RATE)
        x[[200,240,280]]=.7
        self.assertEqual(next(events(x,x*0))[0],"crackle")

    def test_cancel(self):
        sf.write(self.src,np.zeros(RATE),RATE)
        def cancel(*_):
            raise InterruptedError()
        with self.assertRaises(InterruptedError):
            process(self.src,self.root,cancel)
