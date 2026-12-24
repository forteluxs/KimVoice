#!/usr/bin/env bash
# Optional Gradio demo uses the same offline model as KimVoice.
set -euo pipefail
cd "$(dirname "$0")"
export PATH="$HOME/.local/bin:$PATH"
export GRADIO_ANALYTICS_ENABLED=False
export NO_PROXY=localhost,127.0.0.1 no_proxy=localhost,127.0.0.1
exec .venv/bin/python - "$@" <<'PY'
from backend.config import checkpoint
import os
path = checkpoint()
from omnivoice.cli.demo import main
raise SystemExit(main(["--model",str(path),"--device","cpu","--ip","127.0.0.1",
                       "--port",os.getenv("OMNIVOICE_PORT","7862"),"--no-asr"]))
PY
