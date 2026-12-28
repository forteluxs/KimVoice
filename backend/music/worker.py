"""Private child process. Runs with the optional ACE Music interpreter."""
import errno
import json
import os
from pathlib import Path
import sys


def notify(stage, frames=0, failure=None, native=None):
    path = Path("status.tmp")
    path.write_text(json.dumps(dict(stage=stage, frames=frames, failure=failure, native=native)))
    path.replace("status.json")


def classify(exc):
    if isinstance(exc, MemoryError) or getattr(exc, "errno", None) == errno.ENOMEM:
        return "memory"
    if getattr(exc, "errno", None) == errno.ENOSPC:
        return "disk"
    if isinstance(exc, TimeoutError):
        return "timeout"
    if isinstance(exc, ConnectionError):
        return "connection"
    if isinstance(exc, (ImportError, FileNotFoundError, PermissionError)):
        return "setup"
    if isinstance(exc, ValueError):
        return "invalid"
    message = str(exc).lower()
    if "out of memory" in message or "bad_alloc" in message:
        return "memory"
    if message.startswith(("audio.cpp http 503", "audio.cpp http 429")):
        return "server_busy"
    if message.startswith("audio.cpp stream closed"):
        return "stream"
    if message.startswith("audio.cpp http "):
        return "http"
    return "engine"


def main():
    stage, server, frames = "startup", None, 0
    try:
        request = json.load(sys.stdin)
        binary, weights, cores = sys.argv[1:]
        available = sorted(os.sched_getaffinity(0))
        os.sched_setaffinity(0, available[:int(cores)])
        os.nice(5)
        import soundfile as sf
        from acemusic.backend.audiocpp import Server

        server = Server(dict(family="ace_music", kind="music", backend="cpu",
                             path=weights, mode="streaming"), binary)
        stage = "loading"
        notify(stage)
        params = server.start()
        if not request["options"].keys() <= params.keys():
            raise ValueError("Incompatible Flash parameters")
        with sf.SoundFile("take.wav","w",48000,2,subtype="FLOAT") as out:
            stage = "inference"
            notify(stage)
            for chunk in server.audio(request, streaming=True):
                stage = "streaming"
                out.write(chunk)
                frames = out.tell()
                notify(stage, frames)
        stage = "finishing"
        notify(stage, frames)
    except Exception as exc:
        child = getattr(server, "child", None)
        notify(stage, frames, classify(exc), child.poll() if child else None)
        return 1
    finally:
        if server is not None:
            server.close()
    return 0


if __name__=="__main__":
    sys.exit(main())
