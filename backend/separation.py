"""Offline vocal isolation with the TorchAudio Hybrid Demucs checkpoint."""
from pathlib import Path
import numpy as np
import soundfile as sf
from .audio import RATE


class VocalSeparator:
    def __init__(self, weights: Path):
        self.weights = weights

    def separate(self, source, voice, background, tick):
        if not self.weights.is_file():
            raise ValueError("Model Demucs belum tersedia / Run bash setup-isolation.sh")
        import torch
        from torchaudio.functional import resample
        from torchaudio.models import hdemucs_high

        model = hdemucs_high(sources=["drums","bass","other","vocals"])
        model.load_state_dict(torch.load(self.weights,map_location="cpu",weights_only=True))
        model.eval()
        # Read overlapping context for each block, discarding the context at output.
        step, context = RATE*6, RATE
        with torch.inference_mode(), sf.SoundFile(source) as src, \
             sf.SoundFile(voice,"w",RATE,1) as dst, sf.SoundFile(background,"w",RATE,1) as other:
            total = (len(src)+step-1)//step
            for i,start in enumerate(range(0,len(src),step)):
                tick(i,total)
                left = max(0,start-context)
                src.seek(left)
                samples = src.read(min(start+step+context,len(src))-left,dtype="float32")
                audio = torch.from_numpy(samples)
                if len(audio)<RATE:
                    audio = torch.nn.functional.pad(audio,(0,RATE-len(audio)))
                mix = resample(audio,RATE,44100).repeat(2,1)
                std = mix.std().clamp(min=1e-6)
                stems = model(((mix-mix.mean())/std).unsqueeze(0))[0]
                vocal = resample(stems[3].mean(0)*std,44100,RATE).numpy()
                region = slice(start-left,start-left+min(step,len(src)-start))
                dst.write(np.clip(vocal[region],-.99,.99))
                other.write(np.clip(samples[region]-vocal[region],-.99,.99))
            tick(total,total)
