# Instalasi dari clone baru

Lingkungan uji menggunakan Linux x86-64, Python 3.12.16 dengan venv, Git, FFmpeg di PATH, Node 22.22.1 dan npm 9.2.0. Gunakan direktori baru. Jalankan perintah berikut di root hasil clone. Unduhan paket memerlukan jaringan. Jangan menjalankan pip atau npm sebagai root.

```bash
git clone https://github.com/forteluxs/KimVoice.git
cd KimVoice
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock --extra-index-url https://download.pytorch.org/whl/cpu
.venv/bin/python -m pip install --no-deps 'omnivoice @ git+https://github.com/k2-fsa/OmniVoice.git@e3c7218c3b4ed7271d712a47f88085bda802bada'
.venv/bin/python -m pip check
npm --prefix frontend ci --no-fund --no-audit
bash build.sh
.venv/bin/python -m unittest discover -v
```

Paket upstream di atas menyediakan engine untuk Studio. Penyesuaian lokal demo Gradio di vendor tidak ikut dalam clone. Pengujian biasa tidak membutuhkan model atau rekaman pribadi. Bila instalasi npm melaporkan masalah peer, pertahankan package-lock.json dan gunakan npm ci.

## Model

Bila sudah ada cache, arahkan KIMVOICE_MODELS ke direktori yang berisi folder hub. Ini jalur yang diuji untuk clone baru.

```bash
export KIMVOICE_MODELS="$PWD/models"
bash start.sh
```

Untuk mesin tanpa cache, jalankan perintah unduhan berikut saat jaringan tersedia. Whisper dibutuhkan hanya untuk transkripsi dan pemeriksaan ASR. Versi yang disimpan di refs/main harus sesuai dengan direktori snapshots. Periksa lisensi model sebelum penggunaan.

```bash
export KIMVOICE_MODELS="$PWD/models"
HF_HOME="$KIMVOICE_MODELS" HF_HUB_CACHE="$KIMVOICE_MODELS/hub" .venv/bin/python - <<'PYTHON'
from huggingface_hub import snapshot_download
snapshot_download("k2-fsa/OmniVoice")
snapshot_download("openai/whisper-large-v3-turbo")
PYTHON
bash start.sh
```

Buka [KimVoice](http://127.0.0.1:7863/voice/). Gunakan KIMVOICE_PORT lain jika ada server lama. Jangan gunakan direktori data yang sama dari dua proses. Untuk SDK dan MCP, ikuti [panduan P3](P3.md).

## Verifikasi opsional

Tes nyata memerlukan rekaman WAV berizin di `tests/fixtures/tes-omnivoice-laki.wav` dengan ucapan “Selamat pagi, ini tes suara.” Berkas ini diabaikan Git.

```bash
KV_REAL=1 OMP_NUM_THREADS=4 .venv/bin/python -m unittest discover -v
.venv/bin/python -m experiments.benchmark db
OMP_NUM_THREADS=4 MKL_NUM_THREADS=4 .venv/bin/python -m experiments.benchmark tts
```

Benchmark memakai direktori sementara. Mode TTS mencatat waktu pemuatan dan sintesis pertama, lima inferensi hangat, satu pengambilan dari cache serta memori setelah pelepasan model.
