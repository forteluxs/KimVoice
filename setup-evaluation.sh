#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
folder="${KIMVOICE_MODELS:-models}/evaluation"
mkdir -p "$folder"
.venv/bin/python -m pip install -r <(grep -E '^(rapidfuzz|onnxruntime)==' requirements.lock requirements-transcripts.lock -h)
while read -r digest name url; do
    file="$folder/$name"
    if [[ -e "$file" ]]; then
        echo "$digest  $file" | sha256sum -c -
        continue
    fi
    curl -fsSL --retry 3 --proto '=https' -C - "$url" -o "$file.part"
    echo "$digest  $file.part" | sha256sum -c -
    mv -n "$file.part" "$file"
done < backend/evaluation/models.lock
