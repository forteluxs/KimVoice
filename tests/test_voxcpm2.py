from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock,patch

import numpy as np
import soundfile as sf

from backend.domain import Project
from backend.service import Production
from backend.store import SQLite
from backend.voxcpm2 import VoxCPM2


class VoxTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.vox = VoxCPM2(self.root/"cli",self.root)
        self.req = dict(text="Mengapa?",num_step=4,seed=42,speed=.92)

    def test_missing_install_reference_adapter(self):
        self.assertFalse(self.vox.available())
        for args in [(None,None),(self.root/"missing.wav",None),(None,self.root/"adapter")]:
            with self.assertRaises(ValueError):
                self.vox.synthesize(self.req,*args)

    def test_cancellation_stops_cli(self):
        with patch.object(self.vox,"available",return_value=True),patch("backend.voxcpm2.subprocess.Popen") as launch:
            child = launch.return_value.__enter__.return_value
            child.poll.return_value = None
            with self.assertRaises(InterruptedError):
                self.vox.synthesize(self.req,None,None,check=Mock(side_effect=InterruptedError))
            child.kill.assert_called_once()

    def test_provider_cache_and_reference(self):
        db = SQLite(self.root/"test.sqlite3")
        key = "b"*32
        db.put("voice",key,dict(adapter=None))
        ref = self.root/f"{key}.wav"
        samples = .1*np.sin(np.arange(24000)*.08)
        sf.write(ref,samples,24000)
        project = Project(provider="voxcpm2",title="T",scenes=[dict(text="Halo",voice=key)])
        production = Production(self.root,db,Mock(),"base",{"voxcpm2":self.vox})
        scene = project.scenes[0]
        with patch.object(self.vox,"synthesize",return_value=(samples,24000)) as synth:
            first = production.clip(project,scene)
            self.assertEqual(synth.call_args.args[1],ref)
            self.assertEqual(synth.call_args.args[0]["seed"],42)
            self.assertEqual(first,production.clip(project,scene.model_copy(update={"gain":-2})))
            self.assertNotEqual(first,production.clip(project,scene.model_copy(update={"take":"f"*32})))
            self.assertNotEqual(synth.call_args.args[0]["seed"],42)
            self.assertEqual(synth.call_count,2)
