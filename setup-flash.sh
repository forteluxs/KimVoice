#!/usr/bin/env bash
# Optional ACE Music v1 Flash CPU runtime for Linux x86-64.
set -euo pipefail
cd "$(dirname "$0")"
for flag in avx2 fma f16c bmi2; do
    grep -qw "$flag" /proc/cpuinfo || { echo "Missing CPU feature $flag" >&2; exit 1; }
done
[[ -x .venv/bin/python ]] || { echo "Install KimVoice first" >&2; exit 1; }
repo=vendor/ACE-Music-V1-Flash
revision=1a47292463b82d1329c7da219e3c8da0ecd96541
runtime=${KIMVOICE_FLASH_RUNTIME:-.runtime/flash}
model=${KIMVOICE_FLASH_MODEL:-${KIMVOICE_MODELS:-models}/ace-flash/flash.gguf}
mkdir -p vendor "$runtime" "$(dirname "$model")"
work=$(mktemp -d "$runtime/.install.XXXXXXXX")
trap 'rm -rf -- "$work"' EXIT
if [[ ! -e "$repo" ]]; then
    git init -q "$work/repo"
    git -C "$work/repo" fetch -q --depth=1 https://github.com/ACE-Music/ACE-Music-V1-Flash.git "$revision"
    git -C "$work/repo" checkout -q --detach FETCH_HEAD
    mv -T "$work/repo" "$repo"
fi
[[ $(git -C "$repo" rev-parse HEAD) == "$revision" ]] || { echo "Check ACE Music revision" >&2; exit 1; }
digest=e1cd1bd1498d71a7360db7a51f318b403b10be748cabb36f7de4c45c220e9359
if [[ ! -e "$runtime/audio-server" ]]; then
    curl -fsSL --proto '=https' --retry 2 "https://github.com/ACE-Music/ACE-Music-V1-Flash/releases/download/v0.4.2/audio-cpu-linux-x64-$digest.gz" -o "$work/server.gz"
    gzip -dc "$work/server.gz" > "$work/audio-server"
    echo "$digest  $work/audio-server" | sha256sum -c -
    chmod +x "$work/audio-server"
    mv -n "$work/audio-server" "$runtime/audio-server"
fi
echo "$digest  $runtime/audio-server" | sha256sum -c -
if [[ ! -f "$runtime/venv/pyvenv.cfg" ]]; then
    .venv/bin/python -m venv --without-pip "$runtime/venv"
fi
if [[ ! -d "$runtime/packages" ]]; then
    .venv/bin/python -m pip install --no-deps --target "$work/packages" loguru==0.8.0 tinytag==2.3.4 py3langid==0.3.0
    mv -T "$work/packages" "$runtime/packages"
fi
site=$("$runtime/venv/bin/python" -c 'import site;print(site.getsitepackages()[0])')
base=$(.venv/bin/python -c 'import site;print(site.getsitepackages()[0])')
printf '%s\n' "$(realpath "$repo")" "$(realpath "$runtime/packages")" "$base" > "$site/ace.pth"
"$runtime/venv/bin/python" -I -c "from acemusic.backend.audiocpp import Server"
weight_hash=6c29a9a25f1f4f4d303f36437f0a7055d4ecffcedb7d6a8885d61370fb66b9b3
if [[ ! -e "$model" ]]; then
    if [[ ! -f "$model.part" || $(stat -c %s "$model.part") -lt 4889678528 ]]; then
        curl -fsSL --proto '=https' --retry 2 --continue-at - \
            https://huggingface.co/audio-cpp/ACE-Music-V1-Flash-GGUF/resolve/992ec990d757354e82d0854ef2a00e7950a8c6c6/ace-music-v1-flash-q4_0.gguf \
            -o "$model.part"
    fi
    echo "$weight_hash  $model.part" | sha256sum -c -
    mv -n "$model.part" "$model"
else
    echo "$weight_hash  $model" | sha256sum -c -
fi
echo "ACE Flash Q4 ready"
