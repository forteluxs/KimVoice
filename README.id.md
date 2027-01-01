# KimVoice Studio

[English](README.md) · **Bahasa Indonesia** · [Mulai](#mulai) · [Narasi](#teks-ke-suara-dan-kloning) · [Transkripsi](#transkripsi-dan-analisis-audio) · [Musik](#buat-jingle-dengan-ace-music) · [Lirik dan karaoke](#p18) · [Vocal Editor](#vocal-editor) · [API](#api-dan-integrasi)

KimVoice Studio adalah aplikasi produksi audio lokal untuk Linux. **OmniVoice** membacakan naskah, mengkloning suara, dan membuat profil suara dari deskripsi. **Whisper** mengubah rekaman menjadi teks. **ACE Music** membuat lagu, jingle, dan musik instrumental.

Studio berjalan di CPU dan bisa dibuka lewat peramban dalam bahasa Indonesia atau Inggris. OmniVoice adalah satu-satunya model yang wajib dipasang untuk narasi dasar. Tambahkan model lain sesuai kebutuhan. Setelah model tersimpan di perangkat, berkas lokal bisa diproses tanpa internet.

![Beranda dengan OmniVoice terpilih, contoh naskah, dan proyek terbaru](docs/images/studio-id.png)

*Tangkapan layar menggunakan data demo. Ruang kerja baru dimulai dalam keadaan kosong.*

## Fitur utama

| Tujuan | Mulai dari |
| --- | --- |
| Membuat narasi atau dialog | **Editor suara → Pisah per kalimat → Buat semua**. Unduh WAV, MP3, dan SRT. |
| [Transkripsi YouTube dan audio panjang](docs/P10.md) | **Studio audio → YouTube & audio panjang**. Unggah berkas hingga 1 GiB dan 4 jam atau masukkan URL YouTube berizin. Klik **Transkripsikan** untuk mencari teks, mendengarkan kutipan dan mengunduh ringkasan otomatis. |
| Mengubah audio atau video menjadi teks | **Studio audio → Impor audio atau video → Transkripsi**. Pilih bahasa dan klik **Proses**. Pilih **Gunakan transkrip**, periksa teks dan waktu, lalu **Simpan subtitle**. Unduh TXT, SRT, atau VTT. |
| Membuat profil suara | **Pustaka suara → Kloning** untuk rekaman berizin atau **Desain** untuk membuat suara dari atribut. |
| Mengganti suara | **Studio audio → VoiceSwap**. Pilih profil tujuan, lalu bandingkan sumber dan hasil. |
| [Jingle Studio](docs/P15.md) | **Menu → Jingle Studio**. Susun klip narasi dan musik, lalu ekspor mix dan stem per trek. |
| [Motion Studio](docs/motion-studio.md) | Animasikan jingle atau rekaman lokal, atur teks dan waktu adegan, lalu ekspor MP4. |
| [Smart SFX](docs/P25.md) | Pasang 320 efek CC0 opsional, sinkronkan ke adegan atau trek Jingle dan atur ducking. |
| **[Vocal Editor](docs/P19.md)** | Pisahkan vokal dengan Demucs, ganti suara dengan VoiceSwap, koreksi nada dengan Synkopa CLI opsional, lalu mastering bersama pengiring stereo asli. |
| [ACE Music](docs/P16.md) | **Menu → Jingle Studio → ACE Music**. Buat jingle, lagu atau musik latar dengan ACE Flash Q4 lokal. Bandingkan take dan coba Singing VoiceSwap. |
| Memeriksa bunyi klik | **Studio audio → Voice Inspector**. Dengarkan titik yang ditandai lalu gunakan **Auto Repair** untuk menyimpan salinan. Clipping dan desis perlu ditinjau manual. |

Batas unggahan untuk penyuntingan dan dubbing di Studio audio adalah 64 MiB dan 10 menit. Rekaman contoh di tangkapan layar tidak disertakan dalam repositori.

## Model dan panduan

Antarmuka React dan TypeScript terhubung ke server FastAPI lokal. SQLite menyimpan proyek dan riwayat tugas. Antrean menjalankan tugas inferensi CPU satu per satu. Berkas audio tetap berada di direktori data yang dikonfigurasi.

OmniVoice diperlukan saat server mulai. Whisper digunakan untuk transkripsi dan pemeriksaan ucapan. Mesin lain bersifat opsional. Hentikan server sebelum memasang mesin tambahan dan jalankan lagi setelah selesai.

| Fitur | Panduan |
| --- | --- |
| Musik, lagu, dan jingle | [ACE Music Flash](docs/P16.md) · `bash setup-flash.sh` |
| Kloning rekaman panjang dan seleksi referensi | [Panduan P14](docs/P14.md) · Pustaka suara → Multi-referensi |
| Narasi Indonesia, Arab dan Inggris | [Pelafalan per segmen dan pembersihan audio](docs/P13.md) |
| Evaluasi suara, benchmark TTS dan tanya audio | [Panduan](docs/P12.md) · `bash setup-evaluation.sh` setelah setup transkrip · [Audit](docs/AUDIT-P12.md) |
| Analisis transkrip, pembicara, terjemahan dan draf konten | [Panduan](docs/P11.md) · `bash setup-transcripts.sh` |
| VoxCPM2, Voice Inspector dan Auto Repair | [Panduan](docs/P9.md) · `bash setup-voxcpm2.sh` untuk VoxCPM2 |
| VoiceSwap dengan OpenVoice V2 | [Panduan](docs/P8.md) · `bash setup-voiceswap.sh` |
| Dialog dan pemeriksaan suara | [Panduan](docs/P7.md) |
| Transkripsi, dubbing dan isolasi vokal | [Panduan](docs/P6.md) · `bash setup-isolation.sh` untuk Demucs |
| Narasi dan pencampuran multitrack | [Panduan](docs/P4-P5.md) |
| REST API, SDK, MCP, Laras dan KimvidGen | [Panduan](docs/P3.md) |

Gunakan suara sendiri atau suara yang diizinkan pemiliknya. Biarkan server di alamat loopback. Siapa pun yang bisa menjangkau antarmuka Studio dapat mengakses fungsi administrasinya.

## Teks ke suara dan kloning

OmniVoice adalah model bawaan di **Editor suara**. Untuk mencoba satu naskah, ketik teks di Beranda lalu klik **Buat suara**. Buka editor lengkap untuk mengatur pembicara, pelafalan, dan jeda tiap segmen.

Di Beranda buka proyek tersimpan atau mulai naskah baru. Pilih profil dari Pustaka suara. Saat mengunggah suara berizin, pilih potongan bersih 3–10 detik. Kosongkan transkrip untuk memakai Whisper lokal. Untuk desain suara, aplikasi menyimpan contoh audio dan prompt yang bisa dipakai ulang.

1. Pilih **Pisah per kalimat**. Di **Jeda otomatis**, aktifkan **Ikuti konteks** untuk proyek lama. Proyek baru mengaktifkannya sejak awal. Pertanyaan pendek dibaca lebih lambat dan memengaruhi jeda segmen sebelumnya. Jeda manual tetap diutamakan.
2. Pilih segmen dan cek **Teks yang dibaca**, tempo serta jedanya. Bahasa Indonesia mendukung angka, rupiah, persen dan beberapa istilah Arab. Tambahkan frasa di **Kamus pelafalan** untuk seluruh proyek. Gunakan **Koreksi cara baca** untuk mengganti ejaan satu segmen, termasuk e, é, è dan ê. Koreksi manual menggantikan kamus di segmen itu. Mengedit naskah asli mereset koreksi segmen. Subtitle tetap memakai naskah asli. Dengarkan hasil untuk memastikan pelafalan.
3. Di **Bandingkan take**, pilih 2–4 versi lalu klik **＋ Buat**. Putar audio mentah tiap versi dan klik **Pilih**. Simpan proyek dan klik **Buat semua** untuk mendengar hasil dengan jeda serta volume akhir. Audio yang cocok dipakai kembali. Mengubah gain, trim dan jeda saja cukup memicu mixing. Unduh WAV, MP3 dan SRT.
4. Di **Pustaka suara**, cari profil, ubah nama, kategori dan catatan, atau tandai sebagai favorit. Arsipkan profil untuk menyembunyikannya dari daftar aktif. Proyek lama tetap bisa memakainya. Pilih **Arsip** lalu **Pulihkan** untuk menampilkannya kembali.

Simpan proyek ke SQLite sebelum berganti perangkat atau peramban. Draf yang belum disimpan dan preset berada di penyimpanan peramban yang terikat alamat dan port. Draf di port lama tidak ikut tersalin. Ekspresi berbasis tempo dan tag masih eksperimental. LoRA melatih adapter CPU terpisah dari bobot dasar. Uji dengar perlu dilakukan sebelum memilih adapter.

### Latih suara lokal dengan LoRA

1. Tambahkan potongan rekaman berizin melalui **Pustaka suara → Kloning**. Simpan tiap potongan sebagai profil tersendiri. Gunakan satu pembicara, rekaman bersih dan kalimat yang bervariasi. Siapkan kalimat terpisah untuk evaluasi.
2. Buka **LoRA**, beri nama adapter dan pilih profil sumber. Putar tiap klip dan cocokkan transkrip dengan ucapan. Koreksi di sini hanya digunakan untuk adapter dan profil turunannya.
3. Pilih **Periksa audio**. Pemeriksaan menolak sampel identik, hening, prompt hilang dan transkrip kosong. Durasi di luar 3–10 detik, level rendah dan puncak tinggi memunculkan peringatan. Pemeriksaan dilakukan pada WAV yang sudah diproses. Identitas pembicara, adanya noise dan ketepatan bacaan tetap perlu dicek sendiri.
4. Pilih bahasa dan jumlah langkah. Sampel dipakai bergiliran. Atur minimal satu langkah per sampel. Nilai awal rank 4, learning rate 0,0001 dan seed 42 adalah titik awal eksperimen. Gunakan **Mulai training** dan lihat progres di **Antrean & riwayat**. Training lokal menggunakan CPU dan berjalan bergantian dengan sintesis. Pembatalan diperiksa di batas langkah. Training yang terputus perlu diulangi.
5. Di kartu adapter, pilih rekaman acuan dan tulis kalimat uji. Klik **Bandingkan A/B** lalu **Dengar A/B** di riwayat. A memakai model dasar dan B memakai adapter. Keduanya menerima acuan, transkrip acuan, bahasa, teks, seed dan langkah inferensi yang sama. Dengarkan beberapa kalimat yang tidak masuk training untuk memeriksa lafal, tempo dan karakter suara. Loss langkah terakhir dan perbedaan file saja tidak menunjukkan kualitas suara.
6. Klik **Buat profil dari adapter**, lalu **Pakai di naskah**. Profil menyimpan salinan rekaman dan prompt acuan. Audionya di pustaka adalah rekaman sumber. Efek adapter terdengar saat sintesis. Pilih lagi profil asal untuk kembali ke suara tanpa adapter.

Adapter berada di direktori data lokal dalam subfolder ID adapter. Model dasar tidak ditimpa. Simpan folder data beserta SQLite dan versi model dasar yang sama saat membuat cadangan. Hasil perbandingan disimpan sebagai WAV lokal.

### Gaya narasi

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

## Transkripsi dan analisis audio

Untuk waktu per kata, kajian campuran Indonesia, Arab dan Inggris, atau murottal, jalankan `.venv/bin/python setup-kajian.py` lalu buka **Menu → Transkripsi**. Lihat [panduan Kajian Studio](docs/kajian.md).

Buka **Studio audio → Impor audio atau video** untuk rekaman pendek. Pilih **Transkripsi**, tentukan bahasa, lalu pilih **Proses**. Periksa waktu dan teks di **Gunakan transkrip**, simpan subtitle, lalu unduh TXT, SRT, atau VTT.

Untuk rekaman hingga empat jam atau video YouTube publik yang diizinkan, pilih **YouTube & audio panjang**. Klik penanda waktu untuk memeriksa ucapan atau unduh ringkasan. [Panduan transkripsi](docs/P10.md) dan [analisis transkrip lokal](docs/P11.md) menjelaskan kebutuhan model dan batasannya.

## Produksi musik dan jingle

![Jingle Studio dengan ACE Music, lirik bahasa Indonesia, dan pratinjau lima detik](docs/images/jingle-id.png)

### Buat jingle dengan ACE Music

KimVoice menggunakan ACE Music V1 Flash Q4 untuk membuat jingle, lagu, dan musik instrumental. Pasang model ini secara terpisah setelah instalasi dasar. Siapkan Linux x86-64 dengan AVX2, BMI2, FMA, dan F16C serta ruang sekitar **4,9 GB** untuk bobot model, di luar kebutuhan aplikasi dan audio.

Hentikan server, lalu jalankan dari direktori utama repositori.

```bash
bash setup-flash.sh
bash start.sh
```

1. Buka [Jingle Studio](http://127.0.0.1:7863/voice/#jingle). Pilih **Jingle iklan**, **Lirik ke lagu**, atau **Instrumental**.
2. Untuk jingle pertama, coba gaya acoustic pop, bahasa Indonesia, dan tempo 108 BPM. Isi lirik dengan `KimVoice, suaramu jadi istimewa`. Masukkan `KimVoice = Kim vois` di **Pelafalan**, lalu pilih **Cek teks**.
3. Pilih **Coba 5 dtk** untuk mendengar contoh gaya musik. Model membuat pratinjau secara terpisah sehingga melodi versi panjang bisa berbeda.
4. Atur durasi 15, 30, atau 60 detik lalu pilih **Buat musik**. Bandingkan hingga tiga take. Tanda bintang menilai level sinyal, bagian hening, dan clipping. Dengarkan pelafalan dan alunan vokalnya sebelum memilih.
5. Masukkan hasil pilihan ke trek musik jika belum terpasang otomatis. Tambahkan narasi di trek lain lalu pilih **Ekspor mix & stem**. Setiap stem mewakili satu trek di linimasa. Lagu dari ACE masuk sebagai satu berkas stereo.

Lihat [panduan ACE Music](docs/P16.md) untuk pemasangan, ketentuan model, dan Singing VoiceSwap eksperimental. Untuk membuka proyek MIDI atau WORLD, pilih **Proyek lama** di bawah linimasa. [Panduan editor lama](docs/P17.md).

<a id="rencana-p18"></a>

<a id="p18"></a>

## Penulisan lagu dan karaoke

**Jingle Studio → Penulis lagu** menyediakan templat lirik lokal Indonesia dan Inggris, struktur lagu, arahan vokal, 20 preset pribadi di browser, serta estimasi waktu CPU. Pilih **Ganti lirik dengan draf** untuk menerapkan templat. Cek hasil lewat **Cek teks**.

Pilih **Master Warm · -16 LUFS** untuk mengekspor langsung take stereo ACE berdurasi 15, 30, atau 60 detik. Jingle baru memakai Warm pada −16 LUFS. Pengaturan proyek lama tetap berlaku. VoiceSwap dan koreksi nada bersifat opsional. Pilih **Ekspor aset · volume saja** untuk membandingkan hasil tanpa pemrosesan adaptif.

Klik **Motion Studio →** di samping pemutar master untuk memakai WAV tersebut di video. Mix Assist mengikuti pilihan A atau B. Tempel naskah untuk master atau buka take ACE asli untuk memuat lirik otomatis. Aktifkan **Karaoke**, koreksi waktu setiap baris dan hapus bagian yang tidak dinyanyikan sebelum mengunduh LRC atau mengekspor MP4. Sorotan bergerak merata di setiap baris. ACE Flash lokal belum mendukung perpanjangan audio atau regenerasi sebagian. Lihat [P18](docs/P18.md).

## Vocal Editor

Buka **Menu → Vocal Editor** untuk mengolah klip **0,5–60 detik**. Pemisahan vokal, penggantian suara, dan render koreksi masing-masing menghasilkan aset baru.

1. **Mulai dari lagu atau vokal solo.** Pilih **Impor lagu dan pisahkan** untuk lagu lengkap atau **Impor dan analisis** untuk vokal tanpa musik.
2. **Ganti suara bila perlu.** Pilih profil rekaman yang diizinkan, jalankan **VoiceSwap β** pada vokal solo, lalu analisis ulang hasilnya.
3. **Koreksi nada.** Geser nada di piano roll, coba Auto-Tune, atau bandingkan dua rekaman dengan melodi yang sama lewat **Tune to Reference**. Render koreksi dan dengarkan perbandingan A/B.
4. **Buat master.** Aktifkan **Sertakan pengiring** jika vokal dipisahkan di sini. Atur gain vokal dan target kenyaringan, lalu ekspor WAV, MP3, FLAC, atau ZIP berisi trek terpisah. Buka kembali hasil ekspor lewat **Riwayat master**.

**[Vocal Enhance](docs/P21.md)** · Jernihkan vokal solo dengan RNNoise lokal opsional, peredam klik, desis dan napas, serta EQ. Bandingkan A/B dan periksa pilihan di **Sumber master**. Pasang model dengan `bash setup-enhance.sh`.

**[Edit beberapa nada](docs/P20.md)** · Pilih rentang dengan Shift + klik, geser nada bersama, putar ulang A/B, atau batalkan satu gerakan sekaligus. Simpan draf di browser untuk melanjutkan setelah menganalisis ulang vokal yang sama.

Koreksi nada memerlukan Synkopa CLI yang dipasang terpisah. Isi `KIMVOICE_SYNKOPA_CLI` dengan path absolut program sebelum menjalankan KimVoice. Demucs menangani pemisahan vokal dan OpenVoice V2 menangani konversi suara. Simpan lagu asli dan vokal hasil pemisahan pertama agar pengiring bisa dipasang kembali. Dengarkan apakah masih ada sisa vokal pada pengiring sebelum publikasi. [Panduan instalasi, kontrol, dan batasan](docs/P19.md).

## Pascaproduksi audio

**[Multitrack Mixer](docs/P22.md)** · Di **Jingle Studio → Mixer ↓**, atur hingga 12 trek, pantau level saat pratinjau, sesuaikan tiga band EQ per trek, lalu gambar kurva volume. Ekspor hasil mix dan setiap trek secara terpisah.

### Edit audio

Buka hasil render dari **Antrean & riwayat**, lalu pilih **Edit audio** di pemutar. Pilih segmen dari gelombang suara, bilah angka atau daftar teks. Gunakan zoom 1–16× dan aktifkan **Ulang segmen** lalu **Putar** untuk mendengarkan bagian terpilih. **Ringkas** menghentikan pengulangan dan menyimpan perubahan sementara selama pemutar yang sama masih terbuka.

Atur jumlah milidetik yang dibuang dari awal dan akhir klip mentah, volume dalam dB serta jeda setelah segmen. Sisakan minimal 10 ms. Kosongkan jeda untuk kembali ke otomatis. Gunakan **Urung** dan **Ulang** untuk meninjau perubahan. Pemutar dan tautan unduh masih menggunakan versi awal sampai hasil baru selesai.

Pilih **Buat versi baru** sebelum menutup atau mengganti pemutar. Hasil baru memakai klip asli tanpa inferensi ulang dan disimpan di riwayat bersama WAV, MP3 dan SRT. Proyek aktif tetap utuh. Untuk melanjutkan dari versi tersebut di editor naskah, pilih **Salin naskah** di riwayat. Untuk hasil lama yang belum memiliki referensi klip, gunakan **Salin naskah → Buat semua** dahulu.

Di [Jingle Studio](docs/P15.md), tempatkan narasi dan musik pada trek terpisah. Atur **Ducking** untuk menurunkan volume musik saat narasi terdengar, lalu ekspor hasil akhir dan stem.

## Mulai

Ikuti [panduan instalasi](docs/INSTALL.md) untuk memasang dependensi dan mengunduh model. Jika sudah terpasang, jalankan perintah berikut dari root repositori.

```bash
bash start.sh
```

Buka [KimVoice Studio](http://127.0.0.1:7863/voice/). Klik **ID** jika antarmuka tampil dalam bahasa Inggris.

## Perangkat dan performa

Lingkungan uji menggunakan Linux x86-64, Python 3.12, Node.js 22.12+, FFmpeg, prosesor Intel Core i7-6820HQ, dan RAM yang dapat digunakan sekitar 30 GiB. Kebutuhan RAM minimum belum diukur.

Pada dua uji terpisah di i7-6820HQ dengan pengaturan empat inti CPU tanpa cache, pratinjau lima detik memerlukan **2 menit 44 detik** dan jingle 15 detik memerlukan **7 menit 31 detik**. Waktu di perangkat lain bisa berbeda.

## API dan integrasi

Buat kunci di **Developer → Keys & apps**. Gunakan [SDK Python](sdk/python), [CLI](kimvoice), atau [server MCP](integrations/mcp_server.py) untuk menghubungkan aplikasi lokal. Lihat [panduan integrasi](docs/P3.md) dan [skema API lokal](http://127.0.0.1:7863/docs).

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
| KIMVOICE_LARAS_URL | http://127.0.0.1:8080 |
| OMP_NUM_THREADS dan MKL_NUM_THREADS | 4 |

Path relatif dihitung dari root KimVoice. Model menggunakan struktur cache Hugging Face di models/hub. Inferensi offline mengandalkan snapshot OmniVoice dan Whisper. FFmpeg harus tersedia di PATH atau ~/.local/bin. Gunakan satu proses per direktori data.

KimvidGen bersifat opsional. Untuk menonaktifkan integrasi, jalankan `KIMVIDGEN_URL='' bash start.sh`. Adapter /voice/api/v1/video/projects hanya menghubungi alamat HTTP loopback yang dikonfigurasi. Impor dan ekspor membuat salinan naskah serta storyboard dengan waktu relatif per bab. Audio tetap lokal. KimvidGen lama tidak dapat memutar WAV baru dari server lain melalui ID internal.

## Struktur dan pemulihan

- backend/ memuat domain, layanan produksi, antrean, repository SQLite, adapter model dan HTTP. frontend/ berisi React, TypeScript, Vite, Motion dan WaveSurfer.
- `requirements.lock` mencatat dependensi Python. Ikuti panduan instalasi untuk memasang OmniVoice dan model yang tidak disertakan dalam Git.
- storage/ menyimpan riwayat, SQLite, prompt, adapter dan media privat. Hentikan server sebelum mencadangkan seluruh storage/. Untuk memeriksa cadangan, salin ke folder baru lalu gunakan KIMVOICE_DATA yang menunjuk salinan itu. Jangan jalankan aplikasi pada cadangan asli.
- Sebelum membagikan repo, pastikan file privat, fixture audio lokal, runtime dan bobot model dikecualikan. Audit izin penggunaan profil suara.

## Verifikasi

```bash
.venv/bin/python -m unittest discover -v
KV_REAL=1 OMP_NUM_THREADS=4 .venv/bin/python -m unittest discover -v
bash build.sh
```

Tes model asli memakai fixture lokal di tests/fixtures dan adapter sementara. Untuk verifikasi manual, coba Beranda, ganti bahasa dan tema, buka contoh, generate ulang satu segmen lalu unduh SRT. Matikan KimvidGen dan pastikan proyek lokal masih bisa dibuka.

<details>
<summary>Pengaturan lanjutan dan eksperimen intonasi pertanyaan</summary>

## Intonasi pertanyaan

**Jeda otomatis → 04 · Penasaran** aktif untuk proyek baru. Aktifkan sendiri untuk proyek lama. Pilih bahasa Indonesia dan pisahkan pertanyaan bertanda tanya sampai lima kata menjadi satu segmen. Klik **Buat semua** untuk mendengar efek pada hasil akhir. Pemutar take tetap memutar suara mentah. Pengaturan ini diterapkan setelah trim, terpisah dari Ikuti konteks. Audio di luar rentang 0,35–6 detik atau tanpa cukup titik nada dipertahankan. Hasil bergantung pada take asli.

Untuk instalasi lama, pasang versi praat-parselmouth dari requirements.lock di .venv sebelum memulai ulang server.

## Eksperimen intonasi pertanyaan

Untuk membandingkan lima variasi intonasi, siapkan WAV mono 24 kHz berisi pertanyaan pendek tanpa musik. Ganti `pertanyaan.wav` dengan jalur berkas dan gunakan direktori keluaran baru.

```bash
.venv/bin/python -m experiments.questions pertanyaan.wav storage/previews/uji-intonasi
.venv/bin/python -m unittest tests.test_questions
```

Dengarkan `compare.mp3` di direktori keluaran. Kurva 04 juga digunakan di editor.

</details>
