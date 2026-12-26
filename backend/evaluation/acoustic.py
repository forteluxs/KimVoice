"""Non-intrusive signal diagnostics for normalized mono Studio assets."""
from functools import lru_cache
import numpy as np
from scipy.signal import resample_poly


@lru_cache(maxsize=4)
def session(path):
    import onnxruntime as ort
    ort.disable_telemetry_events()
    options = ort.SessionOptions()
    options.intra_op_num_threads = 3
    return ort.InferenceSession(str(path),options,providers=["CPUExecutionProvider"])


def dnsmos(path,samples,rate):
    """DNSMOS P.835 non-personalized OVRL, sampled at up to 12 evenly spaced windows."""
    if not path.is_file() or not np.any(samples):
        return None
    model = session(path)
    x = resample_poly(samples,16000,rate).astype(np.float32)
    size = 144160
    if len(x)<size:
        x = np.resize(x,size)
    offsets = np.linspace(0,len(x)-size,min(12,1+(len(x)-size)//16000),dtype=int)
    scores = []
    for start in offsets:
        raw = model.run(None,{model.get_inputs()[0].name:x[None,start:start+size]})[0][0,2]
        scores.append(np.polyval([-.06766283,1.11546468,.04602535],float(raw)))
    return round(float(np.mean(scores)),3)


def signal_stats(x,rms,active):
    power = rms**2
    ambient = power[~active]
    snr = None
    if active.any() and len(ambient)>=10 and np.mean(ambient)>1e-10:
        snr = round(float(10*np.log10(power[active].mean()/ambient.mean())),1)
    indices = np.flatnonzero(active)
    return dict(snr=snr,tail_ms=int(len(power)-1-indices[-1])*10 if len(indices) else None,
                peak_db=round(float(20*np.log10(max(1e-8,np.max(abs(x))))),2))


# Alibaba DAMO emotion2vec+ base (FunASR model license 1.1), yj000018 ONNX conversion.
EMOTIONS = ("angry","disgusted","fearful","happy","neutral","other","sad","surprised","unknown")


def delivery(path,samples,rate):
    if not path.is_file() or np.max(abs(samples))<.001:
        return None
    x = resample_poly(samples,16000,rate).astype(np.float32)
    size = 64000
    model = session(path)
    values = []
    for start in np.linspace(0,max(0,len(x)-size),min(8,1+len(x)//size),dtype=int):
        block = x[start:start+size]
        if np.max(abs(block))>.001:
            values.append(model.run(None,{"wav":np.pad(block,(0,size-len(block)))[None]})[0][0])
    if not values:
        return None
    probabilities = np.mean(values,axis=0)
    return dict(label=EMOTIONS[np.argmax(probabilities)],score=round(float(probabilities.max()),3))
