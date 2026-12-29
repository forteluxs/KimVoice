"""Bounded YAMNet observations from the local 16 kHz transcript recording."""
import csv
import numpy as np
import soundfile as sf
from .evaluation.acoustic import session


def classifier(folder):
    if not all((folder/name).is_file() for name in ("yamnet.onnx","yamnet_class_map.csv")):
        return None
    with (folder/"yamnet_class_map.csv").open(encoding="utf8") as file:
        labels = [item["display_name"] for item in csv.DictReader(file)]
    model = session(folder/"yamnet.onnx")

    def detect(x):
        values = model.run(["output_0"],{"waveform":x})[0].max(axis=0)
        return [labels[k] for k in values.argsort()[::-1][:3] if values[k]>=.25]
    return detect


def sound_events(folder,path,tick):
    detect = classifier(folder)
    if detect is None:
        raise ValueError("YAMNet · bash setup-evaluation.sh")
    events = []
    with sf.SoundFile(path) as stream:
        rate = stream.samplerate
        if rate!=16000 or stream.channels!=1:
            raise ValueError("Expected mono 16 kHz")
        width = rate*5
        starts = np.linspace(0,max(0,len(stream)-width),min(36,(len(stream)+width-1)//width),dtype=int)
        for i,start in enumerate(starts):
            tick(i,len(starts))
            stream.seek(int(start))
            x = stream.read(width,dtype="float32")
            top = detect(x)
            if top:
                events.append(dict(start=int(start)//16,end=int(start+len(x))//16,text=", ".join(top)))
    return events
