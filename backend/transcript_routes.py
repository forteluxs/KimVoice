"""Studio transport for long transcripts. Editing and dubbing keep their own limits."""
import shutil
import subprocess
from typing import Literal

from fastapi import Body, Query, APIRouter, File, HTTPException, UploadFile
from fastapi.responses import Response
from pydantic import Field

from .captions import Sheet, timestamp
from .domain import Key, Record, uid
from .transcript_sources import MAX_BYTES, MAX_SECONDS, normalize, video_id
from .transcription import Transcript, summarize

from . import tiny, verses

Language = Literal["id","en","ar","auto"]
Mode = Literal["whisper","tiny-id","mixed","murottal"]


class Video(Record):
    mode: Mode = "whisper"
    url: str = Field(max_length=2048)
    language: Language = "auto"


def routes(root, queue, get, home):
    api = APIRouter(prefix="/transcripts")

    @api.get("")
    def capabilities():
        return dict(kajian=tiny.available(home),youtube=bool(shutil.which("yt-dlp")),max_bytes=MAX_BYTES,max_seconds=MAX_SECONDS)

    def ready(mode):
        if mode!="whisper" and not tiny.available(home):
            raise HTTPException(409,"Jalankan / Run .venv/bin/python setup-kajian.py")

    @api.post("/verses")
    def lookup(q: str=Body(embed=True,min_length=1,max_length=300)):
        ready("murottal")
        return verses.corpus(home).find(q.strip()) if q.strip() else []

    @api.get("/{key}/clip.wav")
    def clip(key: Key,start: int=Query(ge=0),end: int=Query(gt=0)):
        import io
        import soundfile as sf
        job = get("job",key)
        if job["state"]!="done" or job["kind"]!="transcript" or not 500<=end-start<=60000:
            raise HTTPException(422,"Choose 0.5–60 seconds")
        path = root/(job["payload"]["source"]+".wav")
        if not path.is_file():
            raise HTTPException(404,"Audio tidak tersedia / Missing audio")
        with sf.SoundFile(path) as audio:
            a,b = (round(ms*audio.samplerate/1000) for ms in (start,end))
            if b>audio.frames+audio.samplerate//1000:
                raise HTTPException(422,"Clip outside audio")
            audio.seek(a)
            data = io.BytesIO()
            sf.write(data,audio.read(b-a,dtype="int16"),audio.samplerate,format="WAV")
            return Response(data.getvalue(),media_type="audio/wav")

    @api.post("/summary")
    def summary(sheet: Sheet):
        return summarize(sheet.cues)

    @api.post("/youtube",status_code=202)
    def submit(video: Video):
        ready(video.mode)
        try:
            key = video_id(video.url)
        except ValueError as exc:
            raise HTTPException(422,"Periksa tautan YouTube / Check the YouTube URL") from exc
        if not shutil.which("yt-dlp"):
            raise HTTPException(409,"Install yt-dlp")
        return queue.submit("transcript","YouTube · "+key,dict(source=uid(),video=key,language=video.language,mode=video.mode))

    @api.post("/file",status_code=202,max_body_size=MAX_BYTES+1024**2)
    def upload(file: UploadFile=File(), language: Language="auto",mode: Mode="whisper"):
        ready(mode)
        if not file.size or file.size>MAX_BYTES:
            raise HTTPException(413,"Maximum 1 GiB")
        source = uid()
        path = root/f"{source}.wav"
        try:
            normalize(file.file,path)
        except (ValueError,subprocess.TimeoutExpired,OSError) as exc:
            raise HTTPException(422,"Periksa format, durasi (maks. 4 jam) dan ruang disk / "
                                "Check media format, duration (max 4 h) and disk space") from exc
        name = (file.filename or "Audio").replace(chr(92),"/").split("/")[-1][:120]
        try:
            return queue.submit("transcript",mode.title()+" · "+name,dict(source=source,language=language,mode=mode))
        except Exception:
            path.unlink(missing_ok=True)
            raise

    @api.get("/{key}/{fmt}")
    def export(key: Key,fmt: Literal["txt","srt","vtt","summary"]):
        job = get("job",key)
        if job["state"]!="done" or job["kind"]!="transcript":
            raise HTTPException(409,"Transcript unavailable")
        data = job["result"]
        if fmt=="summary":
            body = "\n".join(f'{timestamp(c["start"])}  {c["text"]}' for c in data["summary"])
        else:
            body = Transcript(cues=data["cues"]).serialize(fmt)
        suffix = "summary.txt" if fmt=="summary" else fmt
        return Response(body,media_type="text/plain",headers={
            "Content-Disposition":f'attachment; filename="KimVoice-{key[:8]}.{suffix}"'})
    return api
