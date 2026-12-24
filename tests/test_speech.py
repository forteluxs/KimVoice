import json
from pathlib import Path
import tempfile
import unittest

from backend.domain import Project, Render, normalize, uid
from backend.service import Production
from backend.store import SQLite
from .test_flow import Stub


class Speech(unittest.TestCase):
    def test_numbers(self):
        self.assertEqual(normalize('Rp25.000,50 · 10% · ke-3',{},'id'),
                         'dua puluh lima ribu koma lima nol rupiah · sepuluh persen · ketiga')
        self.assertEqual(normalize('001, 12.35 dan 40.',{},'id'),'nol nol satu, 12.35 dan empat puluh.')
        self.assertEqual(normalize('40% test',{},'en'),'40% test')

    def test_dictionary(self):
        self.assertEqual(normalize("buah apel, apel",{"apel":"apèl", "BUAH APEL":"apél merah"},'id'),
                         "apél merah, apèl")
        self.assertEqual(normalize('أهل البيت ﷺ',{},'id'),'Ahlul Bait sallallahu alaihi wasallam')

    def test_pauses(self):
        p=Project(title='A', scenes=[{'text':'Pertama.'},{'text':'“Kok bisa?”'},{'text':'Coba…'},{'text':'Ya.'}])
        self.assertEqual(p.gap(0),700)
        p.contextual=True
        self.assertEqual([p.gap(i) for i in range(4)],[1200,1200,1500,0])
        self.assertEqual(p.speech(p.scenes[1])['speed'],.86)
        p.scenes[1].chapter='02'
        self.assertEqual(p.gap(0),2500)
        p.scenes[0].pause=0
        self.assertEqual(p.gap(0),0)

    def test_selection_and_legacy(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            db=SQLite(root/'test.db')
            engine=Stub()
            service=Production(root,db,engine,"test")
            p=Project(title="T",enhance=False,scenes=[dict(text="40 tahun.",reading="Empat puluh tahun.")])
            s=p.scenes[0]
            request=p.speech(s)
            request["speed"]=1
            key=uid()
            db.cache(json.dumps([1,"test",request,None,None],sort_keys=True),key)
            (root/f'{key}.wav').touch()
            self.assertEqual(service.clip(p,s).stem,key)
            self.assertEqual(engine.count,0)
            variants=service.execute('takes',uid(),dict(project=p.model_dump(),only=0,count=2),lambda *_:None)
            self.assertEqual(len(service.preview(p,0)['takes']),3)
            s.take=variants['takes'][1]['take']
            s.pause=850
            s.gain=-2
            result=service.render('out',Render(project=p),lambda *_:None)
            self.assertEqual(result['duration'],1850)
            self.assertEqual(engine.count,2)
            self.assertIn("40 tahun.",(root/'out.srt').read_text())
            s.reading="Lain."
            self.assertEqual(service.preview(p,0)['takes'],[])
