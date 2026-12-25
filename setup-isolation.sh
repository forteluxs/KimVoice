#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
dir=${KIMVOICE_MODELS:-models}
mkdir -p "$dir"
file="$dir/hdemucs_high_trained.pt"
hash=a004b2790d73ffeaa535db458a1a79b539dfdbafbccc31f275d07e632ebd7816
verify() { printf '%s  %s\n' "$hash" "$1" | sha256sum -c -; }
if [[ -e "$file" ]]; then
    verify "$file"
    exit
fi
temp=$(mktemp "$dir/.demucs.XXXXXXXX")
trap 'rm -f "$temp"' EXIT
curl --fail --location --retry 2 --proto '=https' https://download.pytorch.org/torchaudio/models/hdemucs_high_trained.pt -o "$temp"
verify "$temp"
ln "$temp" "$file"
