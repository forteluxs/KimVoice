"""Signal checks and rate conversion at the music / speech boundary."""
from pathlib import Path
import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

from ..audio import RATE as SPEECH_RATE
from ..post.score import RATE


def usable_cache(path: Path, seconds: int):
    """Flash stores exact-length PCM masters. Reject partial and silent files."""
    try:
        with sf.SoundFile(path) as src:
            if (src.samplerate, src.channels, len(src)) != (RATE, 2, seconds * RATE):
                return False
            if src.format != "WAV" or src.subtype != "PCM_24":
                return False
            return any(np.std(block) > .00001 for block in
                       src.blocks(blocksize=RATE, dtype="float32"))
    except (OSError, sf.LibsndfileError):
        return False


def evaluate(path: Path, seconds: int):
    info = sf.info(path)
    expected = RATE*seconds
    if info.channels!=2 or info.samplerate!=RATE or abs(info.frames-expected)>RATE//4:
        raise ValueError("Durasi ACE tidak sesuai / Unexpected Flash duration")
    x,_ = sf.read(path,dtype="float32",frames=expected)
    if not np.isfinite(x).all() or np.std(x)<.0001:
        raise ValueError("Hasil hening atau rusak / Silent or invalid audio")
    x = np.pad(x,((0,expected-len(x)),(0,0)))
    peaks = np.max(np.abs(x))
    clipped = float(np.mean(np.abs(x)>=.999))
    windows = np.sqrt(np.mean(x.reshape(-1,RATE//20,2)**2,axis=(1,2)))
    quiet = float(np.mean(windows<.003))
    rms = float(20*np.log10(np.std(x)))
    # Technical ranking only, independent of language and musical preference.
    penalty = min(50,clipped*5000)+30*quiet+min(15,abs(rms+18)*.65)
    penalty += 5 if np.max(np.abs(x[-48:]))>.05 else 0
    return dict(score=round(100-penalty,2),rms=round(rms,2),quiet=round(quiet,4),
                clipped=round(clipped,6),peak=round(float(peaks),4))


def prepare(path, seconds):
    report = evaluate(path,seconds)
    x,_ = sf.read(path,dtype="float32",frames=seconds*RATE)
    x *= .94/max(.94,report["peak"])
    x[-480:] *= np.linspace(1,0,480)[:,None]
    x = np.pad(x,((0,seconds*RATE-len(x)),(0,0)))
    sf.write(path,x,RATE,subtype="PCM_24")
    return report


def convert(swap, path, reference, folder, spec, tick):
    info = sf.info(path)
    if not .5<=info.duration<=60 or info.channels not in (1,2):
        raise ValueError("Gunakan audio 0,5–60 s / Use 0.5–60 s audio")
    x,rate = sf.read(path,always_2d=True,dtype="float32")
    stereo = resample_poly(x,RATE,rate,axis=0)
    mono = resample_poly(stereo.mean(axis=1),SPEECH_RATE,RATE)
    source = folder/"source.wav"
    sf.write(source,mono,SPEECH_RATE,subtype="FLOAT")
    output = folder/"swap.wav"
    # Request a dry conversion. Reconstruct the bed at the original stereo rate.
    metrics = swap.run(source,reference,output,spec.model_copy(update={"keep_background":False}),tick)
    vocal = resample_poly(sf.read(output)[0],RATE,SPEECH_RATE)[:len(stereo),None]
    if spec.isolate and spec.keep_background:
        original = sf.read(folder/"vocal.wav")[0]
        vocal = stereo+vocal-resample_poly(original,RATE,SPEECH_RATE)[:len(stereo),None]
    if vocal.shape[1]==1:
        vocal = np.repeat(vocal,2,axis=1)
    peak = np.abs(vocal).max()
    if not np.isfinite(peak) or peak<.0001:
        raise ValueError("VoiceSwap · Invalid audio")
    sf.write(output,vocal*(.94/max(.94,peak)),RATE,subtype="PCM_24")
    return output,metrics
