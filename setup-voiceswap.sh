#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
code=74a1d147b17a8c3092dd5430504bd83ef6c7eb23
weights=f36e7edfe1684461a8343844af60babc2efbb727
dest="${KIMVOICE_MODELS:-models}/openvoice-v2"
mkdir -p vendor "$dest"
work=$(mktemp -d vendor/.voiceswap.XXXXXXXX)
stage=$(mktemp -d "$dest/.install.XXXXXXXX")
trap 'rm -rf -- "$work" "$stage"' EXIT
if [[ ! -e vendor/OpenVoice ]]; then
    git init -q "$work/repo"
    git -C "$work/repo" fetch -q --depth=1 https://github.com/myshell-ai/OpenVoice.git "$code"
    mkdir "$work/src"
    git -C "$work/repo" archive "$code" LICENSE openvoice/{__init__,models,modules,commons,attentions,transforms,mel_processing}.py | tar -xC "$work/src"
    echo "$code" >"$work/src/REVISION"
    mv -T "$work/src" vendor/OpenVoice
fi
if [[ $(cat vendor/OpenVoice/REVISION) != "$code" ]]; then
    echo 'Check vendor/OpenVoice revision before installing.' >&2
    exit 1
fi
fetch(){
    local file="$1" hash="$2"
    if [[ ! -e "$dest/$file" ]]; then
        curl -fsSL --proto '=https' --retry 2 "https://huggingface.co/myshell-ai/OpenVoiceV2/resolve/$weights/converter/$file" -o "$stage/$file"
        printf '%s  %s\n' "$hash" "$stage/$file" | sha256sum -c -
        ln "$stage/$file" "$dest/$file"
    fi
    printf '%s  %s\n' "$hash" "$dest/$file" | sha256sum -c -
}
fetch config.json 9dfff60350b8c63f2c664efd92a61b2516efb22671466960f0e5dfebd881fa47
fetch checkpoint.pth 9652c27e92b6b2a91632590ac9962ef7ae2b712e5c5b7f4c34ec55ee2b37ab9e
