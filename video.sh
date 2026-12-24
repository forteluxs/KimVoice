#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")"
if [[ -z "${KIMVOICE_API_KEY:-}" && -t 0 ]]; then
  read -rs -p "KimVoice API key (Developer): " KIMVOICE_API_KEY
  echo
  export KIMVOICE_API_KEY
fi
: "${KIMVOICE_API_KEY:?Set KIMVOICE_API_KEY from the Developer page}"
exec .venv/bin/python -m integrations.studio
