"""Synchronous KimVoice v1 client for loopback services."""
import os
from pathlib import Path
import re
import time
from urllib.parse import urlsplit

import httpx


def check_id(value):
    if not re.fullmatch("[a-f0-9]{32}",value):
        raise ValueError("Invalid job ID")
    return value


class Audio:
    def __init__(self,client,job_id):
        self.client,self.job_id = client,check_id(job_id)

    def save(self,path):
        dest = Path(path)
        ext = dest.suffix.lower()[1:]
        url = self.client.artifact(self.job_id,ext)
        with self.client.http.stream("GET",url) as response:
            response.raise_for_status()
            with dest.open("xb") as file:
                try:
                    for chunk in response.iter_bytes():
                        file.write(chunk)
                except BaseException:
                    dest.unlink(missing_ok=True)
                    raise
        return dest


class KimVoice:
    def __init__(self,base_url=None,api_key=None):
        base_url = base_url or os.getenv("KIMVOICE_URL","http://127.0.0.1:7863")
        parsed = urlsplit(base_url)
        if (parsed.scheme!="http" or parsed.hostname not in ("localhost","127.0.0.1","::1")
                or parsed.username is not None or parsed.path not in ("","/") or parsed.query or parsed.fragment):
            raise ValueError("Expected a local KimVoice URL")
        key = api_key or os.getenv("KIMVOICE_API_KEY")
        if not key:
            raise ValueError("Set KIMVOICE_API_KEY")
        self.http = httpx.Client(base_url=base_url.rstrip("/")+"/api/v1/",
            headers={"Authorization":"Bearer "+key},timeout=60,trust_env=False,follow_redirects=False)
        self.speech = Speech(self)

    def __enter__(self):
        return self

    def __exit__(self,*args):
        self.http.close()

    def request(self,method,path,**kwargs):
        r = self.http.request(method,path,**kwargs)
        r.raise_for_status()
        return r.json()

    def voices(self):
        return self.request("GET","voices")

    def models(self):
        return self.request("GET","models")

    def clone(self,name,path,transcript="",start=0,duration=10):
        with Path(path).open("rb") as audio:
            return self.request("POST","voices/clone",files={"file":audio},
                      data=dict(name=name,transcript=transcript,start=start,duration=duration))

    def status(self,key):
        return self.request("GET","jobs/"+check_id(key))

    def cancel(self,key):
        return self.request("POST","jobs/"+check_id(key)+"/cancel")

    def retry(self,key):
        return self.request("POST","jobs/"+check_id(key)+"/retry")

    def wait(self,key,timeout=3600):
        deadline = time.monotonic()+timeout
        while True:
            job = self.status(key)
            if job["status"]=="done":
                return job
            if job["status"] in ("failed","cancelled"):
                raise RuntimeError(f"{key} {job['status']}")
            if time.monotonic()>=deadline:
                raise TimeoutError(key)
            time.sleep(.6)

    def artifact(self,key,ext):
        check_id(key)
        routes = {"wav":f"audio/{key}?format=wav","mp3":f"audio/{key}?format=mp3",
                  "srt":f"subtitles/{key}","json":f"timeline/{key}"}
        if ext not in routes:
            raise ValueError("Use WAV, MP3, SRT or JSON")
        return routes[ext]

    def timeline(self,key):
        return self.request("GET",self.artifact(key,"json"))

    def audio(self,key):
        return Audio(self,key)


class Speech:
    def __init__(self,client):
        self.client=client

    def submit(self,text,voice=None,**options):
        if voice is not None:
            options["voice_id"]=voice
        return self.client.request("POST","speech",json=dict(text=text,**options))

    def batch(self,chapters,**options):
        return self.client.request("POST","speech/batch",json=dict(chapters=chapters,**options))

    def generate(self,text,voice=None,timeout=3600,**options):
        key = self.submit(text,voice,**options)["job_id"]
        self.client.wait(key,timeout)
        return self.client.audio(key)
