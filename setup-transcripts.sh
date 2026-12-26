#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
folder="${KIMVOICE_MODELS:-models}/transcripts"
mkdir -p "$folder"
export CMAKE_BUILD_PARALLEL_LEVEL="${CMAKE_BUILD_PARALLEL_LEVEL:-4}"
export CMAKE_ARGS="${CMAKE_ARGS:--DGGML_NATIVE=OFF -DGGML_AVX2=ON -DGGML_AVX512=OFF -DGGML_CCACHE=OFF}"
.venv/bin/python -m pip install --no-binary llama-cpp-python -r requirements-transcripts.lock
.venv/bin/python -c 'import llama_cpp, onnxruntime, reportlab, docx'
fetch_model() {
    local file="$folder/$1" url="https://huggingface.co/$2/resolve/$3/$1" hash="$4"
    if [[ -e "$file" ]]; then
        echo "$hash  $file" | sha256sum -c -
        return
    fi
    curl -fL --retry 3 -C - "$url" -o "$file.part"
    echo "$hash  $file.part" | sha256sum -c -
    mv -n "$file.part" "$file"
}
fetch_model voxceleb_resnet34.onnx Wespeaker/wespeaker-voxceleb-resnet34 ff1ac5bca8ef11e90662b879aa923979e0bd277b 9fea6516d7ad6bf0a76c7689f5a49b65d330fad6dde96c91bb4435ffbfe056a1
fetch_model Qwen3-1.7B-Q8_0.gguf Qwen/Qwen3-1.7B-GGUF 90862c4b9d2787eaed51d12237eafdfe7c5f6077 061b54daade076b5d3362dac252678d17da8c68f07560be70818cace6590cb1a
