from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock

import mido
import numpy as np
import soundfile as sf

from backend.domain import uid
from backend.jobs import Cancelled
from backend.post.score import RATE, Song
from backend.post.studio import Studio
from backend.store import SQLite
from backend.vocals import midi, world
from backend.vocals.plan import Request
from backend.vocals.studio import VocalStudio


def score():
    return Song(
        bpm=117,
        notes=[
            dict(lyric="me", reading="mê", midi=60, beats=1),
            dict(lyric="-", midi=60, beats=0.5),
            dict(lyric="ja", midi=64, beats=1.5),
        ],
    )


class VocalTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        time = np.arange(9600) / 24000
        wave = 0.35 * np.sin(time * 220 * np.pi * 2) * np.hanning(len(time))
        clip = root / "speech.wav"
        sf.write(clip, np.r_[wave, np.zeros(2400), wave], 24000)
        self.post = Studio(root, SQLite(root / "test.db"), Mock(return_value=clip))
        self.asr = Mock(return_value=[dict(text="Meja", timestamp=(0.04, 0.91))])
        self.app = VocalStudio(self.post, world, self.asr)
        self.req = dict(score=score().model_dump(), settings=dict(harmony=7, cleanup=False))

    def test_roundtrip(self):
        song = score()
        song.notes[0].lyric = "mé"
        song.notes.append(song.notes[1])
        parsed = midi.decode(midi.encode(song))
        self.assertEqual(parsed.bpm, song.bpm)
        self.assertEqual(
            [(n.lyric, n.midi, n.beats) for n in parsed.notes],
            [(n.lyric, n.midi, n.beats) for n in song.notes],
        )
        with self.assertRaises(ValueError):
            midi.decode(b"x" * 65537)

    def test_reject_chord_or_tempo_change(self):
        for extra in [mido.Message("note_on", note=65), mido.MetaMessage("set_tempo", tempo=410000)]:
            file = mido.MidiFile()
            track = file.add_track()
            track.extend(
                [
                    mido.MetaMessage("set_tempo", tempo=500000),
                    mido.Message("note_on", note=60),
                    extra,
                    mido.Message("note_off", note=60, time=480),
                ]
            )
            stream = BytesIO()
            file.save(file=stream)
            with self.assertRaises(ValueError):
                midi.decode(stream.getvalue())

    def test_pitch_rest_clone_review_and_partial(self):
        voice = uid()
        self.req["score"]["voice"] = voice
        first = self.app.render(self.req, Mock())
        scene = self.post.speech.call_args.args[1]
        self.assertEqual((scene.text, scene.reading, scene.voice), ("me ja", "mê ja", voice))
        self.assertEqual(first["vocal"]["detected"], 2)
        self.assertLess(first["vocal"]["mae"], 15)
        self.req.update(index=2, parent=first["id"])
        self.req["score"]["notes"][2]["midi"] = 67
        second = self.app.render(self.req, Mock())
        rows = second["vocal"]["rows"]
        for a, b in [
            (first["id"], second["id"]),
            (first["vocal"]["backing"], second["vocal"]["backing"]),
        ]:
            x, r = sf.read(self.post.source(a))
            y, _ = sf.read(self.post.source(b))
            self.assertEqual((r, len(x)), (RATE, round(3 * 60 * RATE / 117)))
            self.assertLess(np.max(abs(y)), 0.9)
            self.assertFalse(y[rows[1]["start"] : rows[1]["end"]].any())
            end = rows[2]["start"]
            np.testing.assert_array_equal(x[:end], y[:end])
            self.assertFalse(np.array_equal(x[end:], y[end:]))
        review = self.app.review(second["id"], Mock(), "meja")
        self.assertEqual((review["wer"], review["alignment"][0]["start"]), (0, 40))
        self.req["score"]["notes"][0]["beats"] = 2
        with self.assertRaisesRegex(ValueError, "Settings changed"):
            self.app.render(self.req, Mock())

    def test_source_and_cancellation(self):
        key = uid()
        self.post.db.put("asset", key, {})
        (self.post.root / "speech.wav").rename(self.post.root / f"{key}.wav")
        self.req.update(settings=dict(source=key))
        self.app.render(self.req, Mock())
        self.post.speech.assert_not_called()

        def stop(i, total):
            if i == 2:
                raise Cancelled()

        with self.assertRaises(Cancelled):
            self.app.render(self.req, stop)
        self.assertEqual(len(self.post.db.items("post_asset")), 1)
        with self.assertRaises(ValueError):
            Request(**self.req, fresh=True)
        with self.assertRaises(ValueError):
            world.analyze(np.zeros(24000), 24000, 1)

    def test_no_orphan_on_failure(self):
        self.post.db.insert_group = Mock(side_effect=RuntimeError())
        with self.assertRaises(RuntimeError):
            self.app.render(self.req, Mock())
        self.assertEqual([p.name for p in self.post.root.glob("*.wav")], ["speech.wav"])

    def test_bad_recognition_is_visible(self):
        item = self.app.render(self.req, Mock())
        self.asr.return_value = [dict(text="w" * 50, timestamp=(0, None))]
        with self.assertRaisesRegex(ValueError, "Repetitive ASR"):
            self.app.review(item["id"], Mock())
