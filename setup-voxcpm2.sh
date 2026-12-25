#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
python=.venv/bin/python
if ! command -v cmake >/dev/null; then
    export PATH="$PWD/vendor/build-tools/cmake/data/bin:$PATH"
    if ! command -v cmake >/dev/null; then
        "$python" -m pip install --no-cache-dir --target vendor/build-tools cmake==3.31.6
    fi
fi
src=vendor/llama.cpp-omni
rev=$("$python" -c 'import json;print(json.load(open("backend/voxcpm2.json"))["runtime"])')
if [[ ! -e "$src" ]]; then
    git init -q "$src"
    git -C "$src" fetch --depth=1 https://github.com/tc-mb/llama.cpp-omni.git "$rev"
    git -C "$src" checkout --detach FETCH_HEAD
fi
[[ $(git -C "$src" rev-parse HEAD) == "$rev" ]] || { echo "Check $src revision"; exit 1; }
# The pinned revision instantiates the same array twice (LLAMA_MAX_LAYERS == 512).
loader=src/llama-model-loader.cpp
if grep -q 'get_key_or_arr<std::array<uint32_t, 512>>' "$src/$loader"; then
    git -C "$src" diff --quiet HEAD -- "$loader" || { echo "Local edits in $loader"; exit 1; }
    sed -i '/get_key_or_arr<std::array<uint32_t, 512>>/d' "$src/$loader"
fi
cmake -S "$src" -B "$src/build" -DCMAKE_BUILD_TYPE=Release -DGGML_CUDA=OFF -DGGML_VULKAN=OFF -DLLAMA_CURL=OFF -DLLAMA_BUILD_TESTS=OFF -DLLAMA_BUILD_SERVER=OFF
cmake --build "$src/build" --target voxcpm2-cli -j4
"$python" -m backend.voxcpm2
