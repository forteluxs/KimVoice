"""Private child process. Runs with the optional ACE Music interpreter."""
import json
import os
from pathlib import Path
import sys


def main():
    request = json.load(sys.stdin)
    binary, weights, cores = sys.argv[1:]
    available = sorted(os.sched_getaffinity(0))
    os.sched_setaffinity(0, available[:int(cores)])
    os.nice(5)
    # Keep the ACE Python package and its dependencies out of the web process.
    import soundfile as sf
    from acemusic.backend.audiocpp import Server

    server = Server(dict(family="ace_music", kind="music", backend="cpu",
                         path=weights, mode="streaming"), binary)
    try:
        params = server.start()
        if not request["options"].keys() <= params.keys():
            raise RuntimeError("Incompatible Flash parameters")
        with sf.SoundFile("take.wav","w",48000,2,subtype="FLOAT") as out:
            for chunk in server.audio(request, streaming=True):
                out.write(chunk)
                Path("frames").write_text(str(out.tell()))
    finally:
        server.close()


if __name__=="__main__":
    main()
