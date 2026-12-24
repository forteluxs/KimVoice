"""Filesystem and runtime settings for the standalone process."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def directory(key, default):
    path = Path(os.environ.get(key) or default).expanduser()
    return (ROOT / path).resolve()


def configure():
    home = directory("KIMVOICE_MODELS", "models")
    os.environ.update(HF_HOME=str(home), HF_HUB_CACHE=str(home/"hub"), HF_HUB_OFFLINE="1")
    for key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ.setdefault(key, "4")
    return home


def checkpoint():
    cache = configure()/"hub/models--k2-fsa--OmniVoice"
    revision = cache/"refs/main"
    if not revision.is_file():
        raise FileNotFoundError(f"Set KIMVOICE_MODELS to an existing model cache or follow docs/INSTALL.md ({revision})")
    model = cache/"snapshots"/revision.read_text().strip()
    if not (model/"model.safetensors").is_file():
        raise FileNotFoundError(f"Missing checkpoint {model}")
    return model
