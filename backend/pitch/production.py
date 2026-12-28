"""Keep the original stereo residual paired with a chain of dry vocal edits."""
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import numpy as np
import soundfile as sf
from pydantic import Field
from scipy.signal import resample_poly

from ..audio import RATE as SPEECH_RATE
from ..domain import Key, Record
from ..post.mixer import finish, write_stem
from ..post.score import RATE
from .service import read_track, read_vocal


class Source(Record):
    asset: Key


class Master(Source):
    backing: bool = False
    gain: float = Field(default=0, ge=-12, le=12, allow_inf_nan=False)
    lufs: int = Field(default=-16, ge=-24, le=-10)


def split(studio, separator, payload, tick):
    asset = Source(**payload).asset
    mono, rate = read_vocal(studio.source(asset))
    with TemporaryDirectory(dir=studio.root) as tmp:
        folder = Path(tmp)
        source, solo = folder/"source.wav", folder/"solo.wav"
        sf.write(source, resample_poly(mono, SPEECH_RATE, rate), SPEECH_RATE, subtype="FLOAT")
        separator.separate(source, solo, folder/"bed.wav", tick)
        dry, sr = sf.read(solo, dtype="float32")
        if sr != SPEECH_RATE or dry.ndim != 1 or len(dry) != sf.info(source).frames:
            raise ValueError("Durasi vokal berubah / Vocal length changed")
        vocal = resample_poly(dry, rate, sr)[:len(mono)]
        if not np.isfinite(vocal).all() or np.max(np.abs(vocal)) < .0001:
            raise ValueError("Vokal tidak terdeteksi / No vocal detected")
        sf.write(solo, np.column_stack((vocal, vocal)), rate, subtype="FLOAT")
        return studio.save(solo, "Demucs · "+asset[:8], None, split_from=asset)


def master(studio, key, payload, tick):
    spec = Master(**payload)
    tick(0, 6)
    def stereo(asset):
        data, _ = read_track(studio.source(asset))
        return np.repeat(data, 2, axis=1) if data.shape[1] == 1 else data

    mix = stereo(spec.asset) * np.float32(10**(spec.gain/20))
    with TemporaryDirectory(dir=studio.root) as tmp:
        folder = Path(tmp)
        with ZipFile(folder/"stems.zip", "w") as stems:
            write_stem(stems, folder, "01-sing.wav", mix)
            tick(1, 6)
            if spec.backing:
                pair = studio.backing(spec.asset)
                if not pair:
                    raise ValueError("Pisahkan lagu dulu / Split the song first")
                # Subtract the first isolation, never the edited or swapped vocal.
                bed, dry = stereo(pair["mix"]), stereo(pair["vocal"])
                if not len(bed) == len(dry) == len(mix):
                    raise ValueError("Durasi berbeda / Track lengths differ")
                bed -= dry
                write_stem(stems, folder, "02-music.wav", bed)
                mix += bed
        report = finish(mix, spec.lufs, folder, tick, 6)
        studio.publish(key, folder)
        return report
