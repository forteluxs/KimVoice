"""Indonesian reading hypotheses and an independent acoustic CTC observation."""
import json
import re
from functools import lru_cache
from itertools import groupby

import numpy as np
from rapidfuzz.distance import Levenshtein
from scipy.signal import resample_poly
from ..speech import normalize

# Keep the explicit accents from the contextual speech dictionary.
PHONES = {"ny":"ɲ","ng":"ŋ","sy":"ʃ","kh":"x","c":"tʃ","j":"dʒ","g":"ɡ",
          "y":"j","é":"e","è":"ɛ","ê":"ə","e":"ə","x":"k s"}
LOANS = {"software":"s ɔ f t w ɛ r","podcast":"p ɔ d k a s t","youtube":"j u t u b",
         "online":"ɔ n l aɪ n","email":"i m eɪ l","browser":"b r aʊ z ə r"}

# Reading hints change spelling for synthesis. Preserve the target loan phonemes.
LOANS.update({normalize(word,{},"id",True).lower():ipa for word,ipa in LOANS.items()})


def g2p(text):
    result = []
    for word in re.findall("[a-zéèê]+",normalize(text,{},"id",True).lower()):
        if word in LOANS:
            result.extend(LOANS[word].split())
        else:
            for unit in re.findall("ny|ng|sy|kh|.",word):
                result.extend(PHONES.get(unit,unit).split())
    return result


@lru_cache(maxsize=1)
def load(path):
    from transformers import Wav2Vec2ForCTC
    model = Wav2Vec2ForCTC.from_pretrained(str(path),local_files_only=True,
                                         weights_only=True,use_safetensors=False)
    vocab = json.loads((path/"vocab.json").read_text())
    return model.eval(),{i:s for s,i in vocab.items() if not s.startswith("<")}


def evaluate(path,text,samples,rate,check):
    expected = g2p(text)
    result = dict(target_ipa=" ".join(expected),audio_ipa=None,per=None)
    if not expected or not (path/"pytorch_model.bin").is_file():
        return result
    import torch
    model,vocab = load(path)
    heard = []
    x = resample_poly(samples,16000,rate).astype(np.float32)
    for start in range(0,len(x),16000*12):
        check()
        block = x[start:start+16000*12]
        if len(block)<400 or np.max(abs(block))<.001:
            continue
        tensor = torch.from_numpy((block-block.mean())/np.sqrt(block.var()+1e-7))
        with torch.inference_mode():
            ids = model(tensor[None]).logits[0].argmax(-1).tolist()
        heard.extend(vocab[i] for i,_ in groupby(ids) if i in vocab)
    result.update(audio_ipa=" ".join(heard),per=round(100*Levenshtein.distance(expected,heard)/len(expected),2))
    return result
