"""Offline OpenVoice V2 adapter. Only the tone converter is loaded."""
import json
from pathlib import Path
import sys

import numpy as np
from scipy.signal import resample_poly

from .audio import RATE


class OpenVoice:
    def __init__(self, code: Path, weights: Path):
        self.code = code
        self.weights = weights

    def available(self):
        return all(p.is_file() for p in (
            self.code/"openvoice/models.py", self.weights/"config.json",
            self.weights/"checkpoint.pth"))

    def load(self):
        if not self.available():
            raise ValueError("VoiceSwap · bash setup-voiceswap.sh")
        if str(self.code) not in sys.path:
            sys.path.append(str(self.code))
        return Converter(self.weights)


class Converter:
    def __init__(self, weights):
        import torch
        from openvoice.models import SynthesizerTrn
        cfg = json.loads((weights/"config.json").read_text())
        self.spec = cfg["data"]
        self.rate = self.spec["sampling_rate"]
        self.model = SynthesizerTrn(0,self.spec["filter_length"]//2+1,
                                    n_speakers=self.spec["n_speakers"],**cfg["model"])
        state = torch.load(weights/"checkpoint.pth",map_location="cpu",weights_only=True)
        self.model.load_state_dict(state["model"])
        self.model.eval()

    def spectrum(self, samples, pad=False):
        import torch
        from openvoice.mel_processing import spectrogram_torch
        x = resample_poly(samples.astype(np.float32),self.rate,RATE)
        hop = self.spec["hop_length"]
        if pad:
            # The decoder emits whole hops. Pad before conversion to keep the last syllable.
            x = np.pad(x,(0,(-len(x))%hop))
        return spectrogram_torch(torch.from_numpy(x)[None,:],self.spec["filter_length"],
                                 self.rate,hop,self.spec["win_length"])

    def embedding(self, samples):
        import torch
        with torch.inference_mode():
            return self.model.ref_enc(self.spectrum(samples).transpose(1,2)).unsqueeze(-1)

    def convert(self, samples, source, target):
        import torch
        with torch.inference_mode(), torch.random.fork_rng(devices=[]):
            torch.random.default_generator.manual_seed(7)
            spec = self.spectrum(samples,pad=True)
            length = torch.tensor([spec.shape[-1]])
            y = self.model.voice_conversion(spec,length,source,target,tau=.3)[0][0,0]
            return resample_poly(y.numpy(),RATE,self.rate)[:len(samples)]

    def similarity(self, a, b):
        import torch
        return float(torch.cosine_similarity(a.flatten(),b.flatten(),dim=0))
