# KimVoice Studio

[Instalasi dari clone baru](docs/INSTALL.md) · [Audit engineering P0–P5](docs/ENGINEERING_AUDIT.md)

[Panduan P9 VoxCPM2, Voice Inspector dan Auto Repair](docs/P9.md)

[Panduan P8 VoiceSwap untuk mengganti suara dari audio atau video](docs/P8.md)

[Panduan P7 untuk ekspresi, dialog dan pemeriksaan suara](docs/P7.md)

[Panduan P6 untuk Studio audio, subtitle dan dubbing lokal](docs/P6.md)

[Panduan P4 dan P5 untuk narasi natural, pemeriksaan suara dan studio multitrack](docs/P4-P5.md)

[Panduan P3 untuk API, KimvidGen, batch, SDK, MCP, webhook, dashboard dan mesin suara](docs/P3.md)

Aplikasi suara lokal untuk Linux. Semua perintah berikut bisa dijalankan dari direktori mana saja.

## Buka aplikasi

```bash
bash /home/kim/KimVoice/start.sh
```

Buka [KimVoice Studio](http://127.0.0.1:7863/voice/) setelah server aktif. Pertama kali, launcher menggunakan Node dan npm sistem untuk memasang dependensi, menjalankan Vitest, memeriksa tipe, dan membangun frontend. Instalasi awal butuh internet atau cache npm lengkap. Setelah build berhasil, launcher menggunakan berkas lokal. Gunakan Ctrl+C untuk berhenti.

- `bash /home/kim/KimVoice/build.sh` mengulang tes dan build. Simpan frontend/package-lock.json yang dibuat saat npm install pertama.
- `bash /home/kim/KimVoice/start.sh --api-only` melewati build. Periksa [kesehatan server](http://127.0.0.1:7863/health). Jika frontend belum dibangun, /voice/ mengembalikan 503. API tersedia di /voice/api/. Operasi tulis perlu header X-Studio bernilai 1.
- `bash /home/kim/KimVoice/omnivoice.sh` menjalankan [demo Gradio](http://127.0.0.1:7862/) tanpa npm. Hentikan Gradio lama jika port tersebut sedang digunakan. Gradio tidak menggunakan antrean atau riwayat KimVoice.

## Alur kerja

Di Beranda buka proyek Dua Cinta atau putar hasil yang telah disalin. Pilih profil dari Pustaka suara. Saat mengunggah suara berizin, pilih potongan bersih 3–10 detik. Kosongkan transkrip untuk memakai Whisper lokal. Untuk desain suara, aplikasi menyimpan contoh audio dan prompt yang bisa dipakai ulang.

1. Pilih **Pisah per kalimat**. Di **Jeda otomatis**, aktifkan **Ikuti konteks** untuk proyek lama. Proyek baru mengaktifkannya sejak awal. Pertanyaan pendek dibaca lebih lambat dan memengaruhi jeda segmen sebelumnya. Jeda manual tetap diutamakan.
2. Pilih segmen dan cek **Teks yang dibaca**, tempo serta jedanya. Bahasa Indonesia mendukung angka, rupiah, persen dan beberapa istilah Arab. Tambahkan frasa di **Kamus pelafalan** untuk seluruh proyek. Gunakan **Koreksi cara baca** untuk mengganti ejaan satu segmen, termasuk e, é, è dan ê. Koreksi manual menggantikan kamus di segmen itu. Mengedit naskah asli mereset koreksi segmen. Subtitle tetap memakai naskah asli. Dengarkan hasil untuk memastikan pelafalan.
3. Di **Bandingkan take**, pilih 2–4 versi lalu klik **＋ Buat**. Putar audio mentah tiap versi dan klik **Pilih**. Simpan proyek dan klik **Buat semua** untuk mendengar hasil dengan jeda serta volume akhir. Audio yang cocok dipakai kembali. Mengubah gain, trim dan jeda saja cukup memicu mixing. Unduh WAV, MP3 dan SRT.
4. Di **Pustaka suara**, cari profil, ubah nama, kategori dan catatan, atau tandai sebagai favorit. Arsipkan profil untuk menyembunyikannya dari daftar aktif. Proyek lama tetap bisa memakainya. Pilih **Arsip** lalu **Pulihkan** untuk menampilkannya kembali.

Simpan proyek ke SQLite sebelum berganti perangkat atau peramban. Draf yang belum disimpan dan preset berada di penyimpanan peramban yang terikat alamat dan port. Draf di port lama tidak ikut tersalin. Ekspresi berbasis tempo dan tag masih eksperimental. LoRA melatih adapter CPU terpisah dari bobot dasar. Uji dengar perlu dilakukan sebelum memilih adapter.

## Latih suara lokal dengan LoRA

1. Tambahkan potongan rekaman berizin melalui **Pustaka suara → Kloning**. Simpan tiap potongan sebagai profil tersendiri. Gunakan satu pembicara, rekaman bersih dan kalimat yang bervariasi. Siapkan kalimat terpisah untuk evaluasi.
2. Buka **LoRA**, beri nama adapter dan pilih profil sumber. Putar tiap klip dan cocokkan transkrip dengan ucapan. Koreksi di sini hanya digunakan untuk adapter dan profil turunannya.
3. Pilih **Periksa audio**. Pemeriksaan menolak sampel identik, hening, prompt hilang dan transkrip kosong. Durasi di luar 3–10 detik, level rendah dan puncak tinggi memunculkan peringatan. Pemeriksaan dilakukan pada WAV yang sudah diproses. Identitas pembicara, adanya noise dan ketepatan bacaan tetap perlu dicek sendiri.
4. Pilih bahasa dan jumlah langkah. Sampel dipakai bergiliran. Atur minimal satu langkah per sampel. Nilai awal rank 4, learning rate 0,0001 dan seed 42 adalah titik awal eksperimen. Gunakan **Mulai training** dan lihat progres di **Antrean & riwayat**. Training lokal menggunakan CPU dan berjalan bergantian dengan sintesis. Pembatalan diperiksa di batas langkah. Training yang terputus perlu diulangi.
5. Di kartu adapter, pilih rekaman acuan dan tulis kalimat uji. Klik **Bandingkan A/B** lalu **Dengar A/B** di riwayat. A memakai model dasar dan B memakai adapter. Keduanya menerima acuan, transkrip acuan, bahasa, teks, seed dan langkah inferensi yang sama. Dengarkan beberapa kalimat yang tidak masuk training untuk memeriksa lafal, tempo dan karakter suara. Loss langkah terakhir dan perbedaan file saja tidak menunjukkan kualitas suara.
6. Klik **Buat profil dari adapter**, lalu **Pakai di naskah**. Profil menyimpan salinan rekaman dan prompt acuan. Audionya di pustaka adalah rekaman sumber. Efek adapter terdengar saat sintesis. Pilih lagi profil asal untuk kembali ke suara tanpa adapter.

Adapter berada di direktori data lokal dalam subfolder ID adapter. Model dasar tidak ditimpa. Simpan folder data beserta SQLite dan versi model dasar yang sama saat membuat cadangan. Hasil perbandingan disimpan sebagai WAV lokal.

## Edit audio

Buka hasil render dari **Antrean & riwayat**, lalu pilih **Edit audio** di pemutar. Pilih segmen dari gelombang suara, bilah angka atau daftar teks. Gunakan zoom 1–16× dan aktifkan **Ulang segmen** lalu **Putar** untuk mendengarkan bagian terpilih. **Ringkas** menghentikan pengulangan dan menyimpan perubahan sementara selama pemutar yang sama masih terbuka.

Atur jumlah milidetik yang dibuang dari awal dan akhir klip mentah, volume dalam dB serta jeda setelah segmen. Sisakan minimal 10 ms. Kosongkan jeda untuk kembali ke otomatis. Gunakan **Urung** dan **Ulang** untuk meninjau perubahan. Pemutar dan tautan unduh masih menggunakan versi awal sampai hasil baru selesai.

Pilih **Buat versi baru** sebelum menutup atau mengganti pemutar. Hasil baru memakai klip asli tanpa inferensi ulang dan disimpan di riwayat bersama WAV, MP3 dan SRT. Proyek aktif tetap utuh. Untuk melanjutkan dari versi tersebut di editor naskah, pilih **Salin naskah** di riwayat. Untuk hasil lama yang belum memiliki referensi klip, gunakan **Salin naskah → Buat semua** dahulu.

## Gaya narasi

Pilih **Gaya narasi** di Pengaturan suara, lalu **Pisah per kalimat**. Aktifkan **Termasuk koma** jika perlu. Pilih **Dengar** untuk satu segmen atau **Buat semua** untuk hasil lengkap. Pemutar take tetap menggunakan audio mentah. Gaya Asli mempertahankan pengaturan sebelumnya, termasuk 04 bila aktif.

| Gaya | Karakter yang dituju |
| --- | --- |
| Dakwah | Tempo tenang dan jeda lebih panjang |
| Bercerita | Perubahan nada lebih lebar |
| Dokumenter | Penekanan ringan |
| Podcast | Tempo percakapan dan jeda ringkas |
| Motivasi | Penekanan kuat dan tempo cepat |
| Buku audio | Tempo stabil dan perubahan nada kecil |

Gaya diterapkan saat mixing setelah trim. Mengganti gaya saja memakai kembali klip yang cocok. Akhir segmen mengikuti titik, koma, tanda tanya, tanda seru, elipsis, titik dua dan tanda pisah panjang. Pada pertanyaan pendek bahasa Indonesia, opsi 04 diprioritaskan. Jeda manual, bab dan paragraf dipertahankan. Perubahan nada menggunakan bagian bersuara yang terdeteksi. Rekaman tanpa cukup titik nada tetap memakai audio asli. Ini pengolahan sinyal, sehingga karakter tetap dipengaruhi take awal.

## Menghentikan server

Tekan Ctrl+C satu kali di terminal start.sh. Server menutup aliran status, menunggu proses CPU mencapai batas segmen atau langkah training, lalu melepas model. Ekspor FFmpeg yang sedang berjalan dapat menyelesaikan tugasnya terlebih dahulu. Tunggu terminal kembali sebelum memulai server baru.

Saat dimulai ulang, tugas dalam antrean tetap diproses. Render biasa yang terinterupsi diproses kembali dari awal dengan penggunaan ulang cache. Pembatalan pengguna dipertahankan. Periksa tugas lain yang terputus seperti training, pembuatan profil, variasi take atau render paksa di Antrean dan pilih Ulangi bila perlu.

## Konfigurasi

| Variabel lingkungan | Default |
| --- | --- |
| KIMVOICE_PORT | 7863 |
| KIMVOICE_DATA | storage |
| KIMVOICE_MODELS | models |
| KIMVIDGEN_URL | http://127.0.0.1:8765 |
| OMNIVOICE_PORT | 7862 |
| OMP_NUM_THREADS dan MKL_NUM_THREADS | 4 |

Path relatif dihitung dari root KimVoice. Model menggunakan struktur cache Hugging Face di models/hub. Inferensi offline mengandalkan snapshot OmniVoice dan Whisper. FFmpeg harus tersedia di PATH atau ~/.local/bin. Gunakan satu proses per direktori data.

KimvidGen bersifat opsional. Untuk menonaktifkan integrasi, jalankan `KIMVIDGEN_URL='' bash /home/kim/KimVoice/start.sh`. Adapter /voice/api/v1/video/projects hanya menghubungi alamat HTTP loopback yang dikonfigurasi. Impor dan ekspor membuat salinan naskah serta storyboard dengan waktu relatif per bab. Audio tetap lokal. KimvidGen lama tidak dapat memutar WAV baru dari server lain melalui ID internal.

## Struktur dan pemulihan

- backend/ memuat domain, layanan produksi, antrean, repository SQLite, adapter model dan HTTP. frontend/ berisi React, TypeScript, Vite, Motion dan WaveSurfer.
- .runtime/python dan .venv adalah runtime Python 3.12.16 dan paket lokal. requirements.lock mencatat versi paket terpasang selain OmniVoice editable. vendor/OmniVoice adalah salinan kerja lokal dari e3c7218c3b4ed7271d712a47f88085bda802bada dengan penyesuaian demo dan pembaca audio. Dependensi runtime dan model berukuran besar tidak termasuk Git.
- storage/ menyimpan riwayat, SQLite, prompt, adapter dan media privat. backups/before-split/ menyimpan snapshot awal. Hentikan server sebelum mencadangkan seluruh storage/. Untuk memeriksa cadangan, salin ke folder baru lalu gunakan KIMVOICE_DATA yang menunjuk salinan itu. Jangan jalankan aplikasi pada cadangan asli.
- Sebelum membagikan repo, pastikan file privat, fixture audio lokal, runtime dan bobot model dikecualikan. Audit izin penggunaan profil suara.

## Verifikasi

```bash
cd /home/kim/KimVoice
.venv/bin/python -m unittest discover -v
KV_REAL=1 OMP_NUM_THREADS=4 .venv/bin/python -m unittest discover -v
bash build.sh
```

Tes model asli memakai fixture lokal di tests/fixtures dan adapter sementara. Untuk verifikasi manual, coba Beranda, ganti bahasa dan tema, buka contoh, generate ulang satu segmen lalu unduh SRT. Matikan KimvidGen dan pastikan proyek lokal masih bisa dibuka.

## Intonasi pertanyaan

**Jeda otomatis → 04 · Penasaran** aktif untuk proyek baru. Aktifkan sendiri untuk proyek lama. Pilih bahasa Indonesia dan pisahkan pertanyaan bertanda tanya sampai lima kata menjadi satu segmen. Klik **Buat semua** untuk mendengar efek pada hasil akhir. Pemutar take tetap memutar suara mentah. Pengaturan ini diterapkan setelah trim, terpisah dari Ikuti konteks. Audio di luar rentang 0,35–6 detik atau tanpa cukup titik nada dipertahankan. Hasil bergantung pada take asli.

Untuk instalasi lama, pasang versi praat-parselmouth dari requirements.lock di .venv sebelum memulai ulang server.

## Eksperimen intonasi pertanyaan

Dengarkan `/home/kim/KimVoice/storage/previews/p01/compare.mp3` secara berurutan dari 01 sampai 05. Setiap variasi memakai rekaman sumber yang sama. Kurva mengatur nada dan peregangan waktu berdasarkan posisi relatif dalam bagian bersuara. Batas suku kata tidak ditandai. Kurva 04 juga digunakan di editor.

Untuk mengulang percobaan, siapkan WAV mono 24 kHz berisi pertanyaan pendek tanpa musik. Gunakan direktori keluaran baru.

```bash
cd /home/kim/KimVoice
.venv/bin/python -m experiments.questions storage/previews/p01/source.wav storage/previews/ulang-01
.venv/bin/python -m unittest tests.test_questions
```

File contoh dan sumber suara berada di storage lokal dan dikecualikan dari Git.
