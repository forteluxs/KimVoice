# Kajian Studio · P26–P31

## Instalasi lokal

Dari root KimVoice gunakan Python proyek, Node 22.12+ dan FFmpeg. Pertahankan nilai `KIMVOICE_MODELS` yang sama saat memasang dan menjalankan.

```sh
.venv/bin/python setup-kajian.py
bash start.sh
```

Instalasi mengunduh sekitar 98 MiB ke `models/kajian`. Versi dan checksum terkunci pada `setup-kajian.py` dan `kajian-assets.json`. Berkas lama dengan checksum berbeda ditolak. Untuk memasang dari salinan lokal, arahkan `KAJIAN_CHECKOUT` ke checkout Kajian Transcriber 62c54a3 yang sudah memiliki model di public/models. Setelah terpasang, transkripsi berkas lokal dan pencarian ayat berjalan tanpa jaringan. Sumber YouTube tetap membutuhkan jaringan. Tidak ada perubahan skema SQLite. Pilih Whisper untuk kembali ke alur lama.

## Menggunakan editor

1. Buka **Menu → Transkripsi → Mesin transkripsi**. Pilih TinyASR Indonesia untuk satu bahasa, Kajian untuk Indonesia, Arab dan Inggris sekaligus, atau Murottal untuk bacaan Arab. Pilih file dan klik **Transkripsikan**.
2. Gunakan nomor segmen atau tombol panah. Klik kata untuk mendengar dan memeriksa skor asli. Garis titik menandai skor di bawah 65%. Skor adalah eksponensial rata-rata log probabilitas model dan belum dikalibrasi sebagai peluang benar.
3. Koreksi satu kata atau waktu dalam milidetik di dalam batas segmen. Klik **Terapkan**, lalu **Simpan** untuk membuat revisi. **Batal edit** membuang perubahan yang belum disimpan. Bila jumlah kata di editor segmen berubah, pemetaan per kata dinonaktifkan sampai jumlahnya sesuai lagi. Periksa keselarasan setelah mengubah urutan kata.
4. Buka **Cari ayat**. Klik nomor usulan untuk memutar rentang asli atau cari lewat nomor seperti `1:1`, teks Arab atau penggalan terjemahan. Tersedia hingga 20 hasil. Periksa ayat, terjemahan dan bacaan. Pilih kata awal dan tinjau teks pengganti sebelum menyetujui. Penggantian manual memakai sebanyak jumlah kata ayat dan dapat melintasi segmen. Terjemahan tampil sebagai referensi. Simpan revisi untuk ekspor TXT, SRT, VTT atau JSON. Usulan ayat selalu mengacu ke pengenalan awal.
5. Pilih rentang segmen 0,5–60 detik, lalu **Motion Studio**. Klip mengikuti batas segmen. Teks menggunakan suntingan yang tampil. Simpan dahulu agar revisinya bertahan saat memuat ulang halaman. Gaya Kajian menyorot kata aktif dan membiarkan jeda tanpa sorotan. Pilih rasio, tinjau dan ekspor MP4. Atur ulang mengikuti beat akan mengganti waktu asli.

## Batas metode dan pengujian

KimVoice menjalankan satu proses Node untuk satu pekerjaan dalam antrean CPU. Modul WASM menerima PCM mono 16 kHz per blok sekitar 25 detik. Checkpoint per blok mendukung pengulangan setelah pembatalan. Pemilihan kata memakai penjadwalan interval berbobot dengan skor keyakinan, durasi terbatas dan penalti perpindahan bahasa. Ini implementasi KimVoice sendiri. Kutipan otomatis memerlukan kecocokan satu ayat utuh minimal dua kata setelah normalisasi Arab. Potongan ayat, pengulangan, variasi ejaan dan ucapan berderau dapat terlewat. Waktu mengikuti kata ASR dan koreksi manual. Belum ada penyelarasan fonem khusus tajwid. Jangan mengandalkan hasil otomatis untuk verifikasi keagamaan.

Untuk membandingkan waktu proses termasuk pemuatan model dan angka kesalahan kata (WER), siapkan audio dan teks acuan UTF-8. Gunakan ejaan konsisten dan teks Arab tanpa harakat. Pengukuran seri ini menjalankan TinyASR Indonesia, gabungan tiga model dan Whisper auto pada berkas yang sama. Biarkan antrean studio kosong selama pengukuran.

```sh
.venv/bin/python -m experiments.kajian_benchmark rekaman.wav --reference acuan.txt
.venv/bin/python -m unittest discover
bash build.sh
```

## Sumber

- [Kajian Transcriber 1.2](https://github.com/ghozysamudra/kajian-transcriber/tree/62c54a317dc11726f2c198b432a6cf34ee816f1c/engine) menyediakan mesin WASM berlisensi Apache-2.0. Model [TinyASR](https://huggingface.co/TelegramMessenger/TinyASR) berlisensi Apache-2.0. Silero VAD berlisensi MIT.
- Teks Simple 1.1 © 2007–2026 [Tanzil Project](https://tanzil.net), CC BY 3.0. Pertahankan teks persis, atribusi, tautan dan pemberitahuan hak cipta. Periksa [pembaruan](https://tanzil.net/updates/).
- Terjemahan [Kementerian Agama RI 1.0.1](https://quranenc.com/en/browse/indonesian_affairs) dan [Saheeh International 1.1.2](https://quranenc.com/en/browse/english_saheeh) dari QuranEnc.com. Periksa versi terkini dan syarat penerbitan sebelum membagikan. Pemberitahuan sumber terpasang di direktori model dalam tanzil.txt, quranenc.txt, tinyasr.txt dan silero-vad.txt.
