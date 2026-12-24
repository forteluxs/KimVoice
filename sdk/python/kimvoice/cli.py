"""Folder export using only the versioned HTTP API."""
import argparse
from itertools import groupby
import json
from pathlib import Path
import re
import sys
import wave

import httpx

from . import KimVoice


def timestamp(ms):
    seconds,ms = divmod(ms,1000)
    minutes,s = divmod(seconds,60)
    h,m = divmod(minutes,60)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def export(client,key,folder,merge):
    folder.mkdir(parents=True,exist_ok=False)
    report = client.timeline(key)
    (folder/"timeline.json").write_text(json.dumps(report,indent=2,ensure_ascii=False))
    raw = client.audio(key).save(folder/"full-narration.wav")
    for name in ("audio","subtitles"):
        (folder/name).mkdir()
    with wave.open(str(raw),"rb") as stream:
        for i,(chapter,items) in enumerate(groupby(report["cues"],key=lambda x:x["chapter"]),1):
            cues=list(items)
            start,end=cues[0]["start"],cues[-1]["end"]
            name=f"{i:02}-"+re.sub(r"[^\w.-]+","-",chapter)[:55]
            with wave.open(str(folder/"audio"/(name+".wav")),"wb") as out:
                out.setparams(stream.getparams())
                rate=stream.getframerate()
                frame=round(rate*start/1000)
                stream.setpos(frame)
                out.writeframes(stream.readframes(round(rate*end/1000)-frame))
            srt="\n".join(f"{n}\n{timestamp(c['start']-start)} --> {timestamp(c['end']-start)}\n{c['text']}\n"
                          for n,c in enumerate(cues,1))
            (folder/"subtitles"/(name+".srt")).write_text(srt)
    if merge:
        for ext in ("mp3","srt"):
            client.audio(key).save(folder/("full-narration."+ext))
    else:
        raw.unlink()


def main():
    parser=argparse.ArgumentParser(prog="kimvoice")
    sub=parser.add_subparsers(dest="command",required=True)
    for name in ("voices","models"):
        sub.add_parser(name)
    for name in ("status","cancel","retry","resume","batch","speak"):
        p=sub.add_parser(name)
        p.add_argument("value")
        if name in ("batch","speak","resume"):
            p.add_argument("--output",type=Path)
            p.add_argument("--merge",action="store_true")
            p.add_argument("--subtitle",action="store_true",help="SRT is included by default")
            p.add_argument("--timeout",type=int,default=86400)
        if name in ("batch","speak"):
            p.add_argument("--voice")
            p.add_argument("--model",default="omnivoice")
            p.add_argument("--style",default="original")
            p.add_argument("--language",default="id")
            p.add_argument("--steps",type=int,default=16)
    args=parser.parse_args()
    try:
        with KimVoice() as client:
            if args.command in ("voices","models","status","cancel","retry"):
                result=getattr(client,args.command)(*([args.value] if hasattr(args,"value") else []))
                print(json.dumps(result,ensure_ascii=False,indent=2))
                return
            if args.command=="resume":
                key=args.value
            else:
                options=dict(style=args.style,language=args.language,model=args.model,
                             voice_id=args.voice,steps=args.steps)
                if args.command=="batch":
                    root=Path(args.value)
                    files=sorted((p for p in root.glob("*.txt") if p.is_file() and not p.is_symlink()),
                                 key=lambda p:re.sub(r"\d+",lambda m:m[0].zfill(12),p.name))
                    if not files:
                        raise ValueError("No .txt files found")
                    chapters=[dict(title=p.stem,text=p.read_text(encoding="utf-8-sig")) for p in files]
                    key=client.speech.batch(chapters,title=root.resolve().name,**options)["job_id"]
                else:
                    key=client.speech.submit(args.value,**options)["job_id"]
            print(key,flush=True)
            client.wait(key,args.timeout)
            folder=args.output or Path("output")/key
            export(client,key,folder,args.merge or args.command=="speak")
            print(folder.resolve())
    except (httpx.HTTPError,ValueError,OSError,RuntimeError) as exc:
        print(str(exc),file=sys.stderr)
        return 1


if __name__=="__main__":
    sys.exit(main())
