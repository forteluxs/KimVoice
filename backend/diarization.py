"""Local WeSpeaker embeddings, one speaker assignment per Whisper interval."""
import numpy as np
import soundfile as sf


def cluster(vectors, speakers):
    from sklearn.cluster import AgglomerativeClustering, MiniBatchKMeans
    if speakers>len(vectors):
        raise ValueError("Kurangi jumlah pembicara / Reduce speaker count")
    if len(vectors)==1 or speakers==1:
        return [1]*len(vectors)
    x = np.asarray(vectors)
    x = x/np.maximum(1e-8,np.linalg.norm(x,axis=1,keepdims=True))
    # Keep hierarchical clustering bounded for recordings with thousands of cues.
    if len(x)>512:
        index = np.linspace(0,len(x)-1,512,dtype=int)
        sample = x[index]
    else:
        sample = x
    groups = AgglomerativeClustering(n_clusters=speakers or None,metric="cosine",linkage="average",
                                    distance_threshold=None if speakers else .55).fit_predict(sample)
    count = min(12,len(set(groups)))
    if len(x)>512 or count<len(set(groups)):
        groups = MiniBatchKMeans(n_clusters=count,random_state=0,n_init=3).fit_predict(x)
    names = {}
    return [names.setdefault(label,len(names)+1) for label in groups]


class WeSpeaker:
    def __init__(self,path):
        self.path = path

    def embedding(self,x,rate):
        if not self.path.is_file():
            raise ValueError("WeSpeaker · bash setup-transcripts.sh")
        from .evaluation.acoustic import session
        from scipy.signal import resample_poly
        import torch
        from torchaudio.compliance.kaldi import fbank
        if not len(x):
            raise ValueError("Check audio duration")
        if rate!=16000:
            x = resample_poly(x,16000,rate)
        if len(x)<16000:
            x = np.resize(x,16000)
        feats = fbank(torch.from_numpy(x.astype("float32"))[None,:]*32768,num_mel_bins=80,
                      sample_frequency=16000,dither=0)
        feats -= feats.mean(0)
        return session(self.path).run(None,{"feats":feats.numpy()[None]})[0][0]

    def signature(self,x,rate):
        width = min(len(x),6*rate)
        spans = np.linspace(0,len(x)-width,min(8,1+(len(x)-width)//rate),dtype=int)
        vectors = []
        for start in spans:
            sample = x[start:start+width]
            if np.max(abs(sample))>.001:
                value = self.embedding(sample,rate)
                vectors.append(value/max(1e-9,np.linalg.norm(value)))
        if not vectors:
            raise ValueError("Tidak ada suara / No audio for comparison")
        mean = np.mean(vectors,axis=0)
        return mean/max(1e-9,np.linalg.norm(mean))

    def __call__(self,path,cues,speakers,tick):
        vectors = []
        with sf.SoundFile(path) as stream:
            if stream.samplerate!=16000 or stream.channels!=1:
                raise ValueError("Expected mono 16 kHz")
            for i,cue in enumerate(cues):
                if i%10==0:
                    tick(i,len(cues))
                stream.seek(cue.start*16)
                x = stream.read(min(96000,(cue.end-cue.start)*16),dtype="float32")
                vectors.append(self.embedding(x,stream.samplerate))
        labels = cluster(vectors,speakers)
        tick(len(cues),len(cues))
        return labels
