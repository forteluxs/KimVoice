#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
dir=${KIMVOICE_MODELS:-models}
mkdir -p "$dir"
file="$dir/bd.rnnn"
hash=ae3f7411e1e6a884f839a4a145c394408398f09854dbc1216ee02faafc98a17b
verify() { printf '%s  %s\n' "$hash" "$1" | sha256sum -c -; }
if [[ -e "$file" ]]; then
    verify "$file"
    exit
fi
temp=$(mktemp "$dir/.rnnoise.XXXXXXXX")
trap 'rm -f "$temp"' EXIT
curl --fail --location --retry 2 --proto '=https' https://raw.githubusercontent.com/GregorR/rnnoise-models/3eee541a283fd3b8f81b85b1748e3b9ccbefa04d/beguiling-drafter-2018-08-30/bd.rnnn -o "$temp"
verify "$temp"
ln "$temp" "$file"
