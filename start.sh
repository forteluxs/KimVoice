#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export PATH="$HOME/.local/bin:$PATH"
case ${1:-} in
  --api-only) ;;
  '') if [[ ! -s frontend/dist/index.html ]] ||
         [[ -n $(find frontend frontend/post frontend/motion frontend/sfx -maxdepth 1 -type f -newer frontend/dist/index.html -print -quit) ]] ||
         [[ frontend/public/sfx/index.json -nt frontend/dist/index.html ]]; then
        bash build.sh
      fi ;;
  *) echo "Usage: bash start.sh [--api-only]" >&2; exit 2 ;;
esac
exec .venv/bin/python -m backend.main
