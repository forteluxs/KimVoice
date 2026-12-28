from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock

import numpy as np
import soundfile as sf
from pydantic import ValidationError

from backend.domain import uid
from backend.jobs import Cancelled
from backend.pitch.service import PitchRequest, process
from backend.pitch.synkopa import Synkopa


class PitchTests(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.asset = uid()
        self.source = self.root/"source.wav"
        sf.write(self.source, np.sin(np.arange(48000)*.05)*.1, 48000)
        self.studio = Mock(root=self.root)
        self.studio.source.return_value = self.source
        self.engine = Mock()
        self.engine.analyze.return_value = {
            "base":"v1", "backend":"yin", "frames":{"rate":200,"f0":[60,None]},
            "notes":[dict(i=0,start=0,end=.5,sung=60,cents=0,nearest="C4",confidence=.9,kind="stable")],
        }
        self.body = {"asset":self.asset}
        self.report = process(self.studio,self.engine,self.body,Mock())
        self.body.update(base=self.report["base"],edits=[dict(i=0,shift=-10)])

    def test_reference_requires_a_distinct_asset_and_analysis(self):
        for change in [dict(reference=uid()), dict(reference=self.asset, edits=[]),
                       dict(reference=uid(), edits=[], base=None)]:
            with self.assertRaises(ValidationError):
                PitchRequest(**(self.body | change))

    def test_compare_only_trusted_single_matches(self):
        spec = self.body | dict(reference=uid(), edits=[])
        note = dict(i=0, relation="match", diffCents=-28, confidence=.91)
        comparison = dict(base="v1", related=True, aligned=True, ambiguousInterval=False,
                          notes=[note, note | dict(relation="merged"), note | dict(confidence=.2)])
        self.engine.compare.return_value = comparison
        result = process(self.studio, self.engine, spec, Mock())
        self.assertEqual(result["pairs"], [dict(i=0, difference=-28, confidence=.91)])
        for patch in [dict(related=False), dict(aligned=False), dict(ambiguousInterval=True)]:
            self.engine.compare.return_value = comparison | patch
            self.assertFalse(process(self.studio, self.engine, spec, Mock())["pairs"])
        self.engine.compare.return_value = comparison | dict(base="stale")
        with self.assertRaisesRegex(ValueError, "Analyze"):
            process(self.studio, self.engine, spec, Mock())
        self.engine.render.assert_not_called()
        self.studio.save.assert_not_called()

    def test_invalid_edits(self):
        for fields in [dict(asset="../a"),dict(edits=[]),dict(base=None),
                       dict(edits=self.body["edits"]*2),dict(edits=[dict(i=0,shift=201)])]:
            with self.assertRaises(ValidationError):
                PitchRequest(**(self.body|fields))

    def test_expression_bounds_and_legacy_payload(self):
        self.assertEqual(PitchRequest(**self.body).edits[0].model_dump(exclude_defaults=True),
                         self.body["edits"][0])
        for patch in (dict(drift=-0.1), dict(drift=1.1), dict(drift=float("nan")),
                      dict(formant=201), dict(formant=True)):
            with self.assertRaises(ValidationError):
                PitchRequest(**(self.body | dict(edits=[dict(i=8, shift=0, **patch)])))
        payload = self.body | dict(edits=[dict(i=0, shift=0, drift=.65, formant=-80)])
        self.engine.render.return_value = self.source
        process(self.studio, self.engine, payload, Mock())
        self.assertEqual(self.engine.render.call_args.args[2], payload["edits"])

    def test_stale_source_and_missing_segment(self):
        with self.assertRaisesRegex(ValueError,"Analyze"):
            process(self.studio,self.engine,self.body|dict(edits=[dict(i=3,shift=-9)]),Mock())
        sf.write(self.source,np.ones(48000)*.15,48000)
        with self.assertRaisesRegex(ValueError,"Analyze"):
            process(self.studio,self.engine,self.body,Mock())
        self.engine.render.assert_not_called()

    def test_validate_output_before_save(self):
        out=self.root/"out.wav"
        self.engine.render.return_value=out
        for data in (np.zeros(48000),np.ones(48000),np.full(24000,.5)):
            sf.write(out,data,48000,subtype="FLOAT")
            with self.assertRaisesRegex(ValueError,"level"):
                process(self.studio,self.engine,self.body,Mock())
        self.studio.save.assert_not_called()
        sf.write(out,np.full(48000,.2),48000)
        process(self.studio,self.engine,self.body,Mock())
        self.studio.save.assert_called_once()

    def test_cancellation_cleans_temp_and_allows_retry(self):
        cli=self.root/"cli"
        cli.write_text("#!/bin/sh\nexec sleep 10\n")
        cli.chmod(0o700)
        with self.assertRaises(Cancelled):
            process(self.studio,Synkopa(cli),self.body,Mock(side_effect=[None,Cancelled()]))
        self.assertFalse(any(p.is_dir() for p in self.root.iterdir()))
        self.assertEqual(process(self.studio,self.engine,dict(asset=self.asset),Mock()),self.report)
