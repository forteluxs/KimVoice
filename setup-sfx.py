"""Install a pinned, verified CC0 kit for offline Vite builds."""
from hashlib import sha256
from pathlib import Path
import json
import sys
import tarfile
import tempfile
import urllib.request

REV = "92780e7ab0cdfb557497a988089c47f46e8c7412"
DIGEST = "b8e5d7c65b72fc25d84b38a1f9df53f87eb59fb66f2583fbd4af6fa200776054"
ROOT = Path(__file__).resolve().parent / "frontend/public"


def install(archive):
    if sha256(archive.read_bytes()).hexdigest() != DIGEST:
        raise ValueError("Unexpected SFX Kit archive checksum")
    ROOT.mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive) as kit, tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        def read(name):
            return kit.extractfile(f"sfx-kit-{REV}/{name}").read()

        catalog = json.loads(read("sounds.json"))
        stage = Path(tmp)
        (stage / "LICENSE").write_bytes(read("LICENSE"))
        records = []
        for row in catalog["sounds"]:
            data = read(row["file"])
            if sha256(data).hexdigest() != row["sha256"]:
                raise ValueError(row["file"])
            (stage / (row["id"] + ".wav")).write_bytes(data)
            records.append(dict(id=row["id"], name=row["name"], group=row["category"],
                                tags=row["tags"] + row["use_for"], sync=row["sync"]["at"],
                                duration=row["duration"], duck=row["under_voiceover_db"]))
        (stage / "index.json").write_text(json.dumps(records))
        dest = ROOT / "sfx"
        dest.mkdir(exist_ok=True)
        for item in stage.iterdir():
            item.replace(dest / item.name)
        print(f"Installed {len(records)} Wyzowl SFX Kit effects (CC0) in {dest}")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        install(Path(sys.argv[1]))
    else:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "kit.tar.gz"
            urllib.request.urlretrieve(f"https://codeload.github.com/wyzowl/sfx-kit/tar.gz/{REV}", path)
            install(path)
