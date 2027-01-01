from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock

import numpy as np
import soundfile as sf

from backend.jobs import Cancelled
from backend.kajian import merge
from backend.transcript_review import Review, Edit
from backend.transcription import word_transcript
from backend.verses import Corpus
from experiments.kajian_benchmark import wer


def hypothesis(text,start,end,conf=0):
    return dict(text=text,start=start,end=end,conf=conf)


class Kajian(TestCase):
    def test_languages_and_clipping(self):
        tracks = dict(id=[hypothesis('halo',-.1,.45),hypothesis('salah',.45,1,-2)],
                      en=[hypothesis('hello',0,.45,-2),hypothesis('world',.45,1.5)])
        words = merge(tracks,500,1000)
        self.assertEqual([(w['text'],w['start'],w['end']) for w in words],
                         [('halo',500,950),('world',950,1500)])
        self.assertEqual(merge({},0,100),[])
        self.assertEqual(wer('Halo, dunia!', 'halo bumi'),.5)

    def test_language_switch_does_not_duplicate_a_delayed_word(self):
        tracks = dict(id=[hypothesis('hello',0,.3,-1),hypothesis('you',.3,.5),hypothesis('there',.5,.9,-2)],
                      en=[hypothesis('hello',.15,.25),hypothesis('you',.55,.7),hypothesis('there',.7,.91)])
        self.assertEqual([w['lang'] for w in merge(tracks,0,1000)],['en']*3)

    def test_ambiguous_verses_and_unchanged_display(self):
        arabic = 'الرَّحْمَٰنِ الرَّحِيمِ'
        data = Corpus({k:dict(ref=k,arabic=arabic,id='Pengasih',en='Merciful') for k in ['1:3','x']})
        self.assertEqual(data.find('1:3')[0]['arabic'],arabic)
        self.assertEqual(len(data.find('pengasih')),2)
        words = [dict(text=t) for t in ['awal','الرحمن','الرحيم.']]
        self.assertEqual(list(data.detect(words)),[dict(first=1,count=2,refs=['1:3','x'])])
        self.assertFalse(list(data.detect(words[:-1])))

    def test_retry_and_silence(self):
        with TemporaryDirectory() as d:
            root = Path(d)
            path = root/'sample.wav'
            sf.write(path,np.full(16000*26,.1),16000)
            worker = Mock()
            worker.listen.return_value = {'id':[hypothesis('Tes',0,.4)]}
            def run(tick):
                return word_transcript(path,worker,Corpus({}),root,'mixed',tick)
            def cancel(i,total):
                if i==1:
                    raise Cancelled()
            with self.assertRaises(Cancelled):
                run(cancel)
            result = run(lambda *_:None)
            self.assertEqual(worker.listen.call_count,2)
            self.assertEqual(result['counts'],[1,1])
            self.assertEqual(result['cues'][1]['start'],25000)
            sf.write(path,np.zeros(16000),16000)
            with self.assertRaisesRegex(ValueError,'No speech'):
                run(lambda *_:None)

    def test_timing_edits_preserve_source(self):
        db = Mock()
        words = merge(dict(id=[hypothesis('A',0,.5),hypothesis('B',.5,1)]),0,1000)
        result = dict(words=words,counts=[2],verses=[],cues=[dict(start=0,end=1000,text='A B')])
        db.get.return_value = dict(kind='transcript',state='done',result=result,payload=dict(source='s',mode='mixed'))
        review = Review(db,None,None,None)
        def save(timing):
            review.save('key',Edit(revision=0,lines=[dict(text='A C',timing=timing)]))
        for bad in [[(0,555),(500,1000)],[(0,500)],[(0,500),(500,1001)]]:
            with self.assertRaises(ValueError):
                save(bad)
        save([(0,400),(500,1000)])
        db.get.side_effect = [db.get.return_value,dict(revision=1,**db.put.call_args.args[2])]
        row = review.load('key')['cues'][0]
        self.assertEqual(row['text'],'A C')
        self.assertEqual(row['words'][1]['text'],'C')
        self.assertEqual(row['words'][0]['end'],400)
        self.assertEqual(words[0]['end'],500)
