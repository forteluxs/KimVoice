# Audit engineering KimVoice P0–P5

24 Desember 2026 · Acuan awal `9de06d5` · Linux x86-64, Intel Core i7-6820HQ, RAM 30 GiB, Python 3.12.16, Node 22.22.1, npm 9.2.0.

## Temuan dan tindakan

| Prioritas | Bukti | Perubahan dan verifikasi |
|---|---|---|
| Tinggi | Pada versi awal, pembatalan render yang diterima setelah tick terakhir berakhir sebagai done. | Antrean memutuskan status akhir di dalam lock. Pembatalan tersebut sekarang menghasilkan satu event cancelled tanpa menyertakan hasil. Tes mencakup restart dan FIFO. |
| Tinggi | Batas file 64 MiB sebelumnya diperiksa setelah pemrosesan multipart. FastAPI bisa membaca body sebelum memeriksa kunci API. | API v1 memeriksa Bearer sebelum parsing. KimVoice dan gateway memakai batas permintaan FastAPI 65 MiB termasuk metadata. Semua endpoint audio berbagi pemeriksaan file 64 MiB. Tes memeriksa 401 sebelum pembacaan dan 413 dengan Content-Length serta stream tanpa panjang. Batas diperkecil sementara saat tes. |
| Tinggi | npm audit awal melaporkan dua paket tingkat kritis, satu sedang, satu rendah pada tool pengembangan. | Vite 7.3.8, Vitest 4.1.12 dan esbuild 0.28.2. npm audit akhir nol temuan pada lockfile frontend. Resolusi awal membutuhkan legacy-peer-deps karena error edgesOut. npm ci biasa, npm ls, tes dan build berhasil tanpa flag tersebut. |
| Sedang | Antrean, SSE, dashboard dan perkiraan waktu memuat seluruh payload dan timeline dari SQLite. | Proyeksi dan agregasi SQL, hanya mengambil detail job yang diperlukan. Tidak ada perubahan skema. Kontrak SSE tetap mengecualikan payload dan result. Tes meliputi legacy job, isolasi provider dan mode QC, posisi dan urutan. |
| Sedang | Pemisahan kalimat API dan editor berbeda saat tanda pisah menempel pada kata. | Perilaku diselaraskan dan diuji dari fixture bersama di frontend/segmentation.json. Pemisahan koma manual dan paragraf khusus editor tetap terpisah. |
| Sedang | Developer menawarkan Laras meski dinonaktifkan. Kolom token tetap terisi setelah pencabutan. JSON preset rusak dapat menghentikan editor. | Opsi mengikuti daftar provider. Saat mencabut kunci, kolom uji dan tiket aktif dikosongkan. Preset rusak diabaikan, hanya pengaturan yang disalin. Natural ikut tersimpan. Label dan respons penyimpanan dibenahi dalam dua bahasa. |
| Sedang | Clone Git tidak menyertakan runtime, model atau paket OmniVoice lokal dan petunjuk lama mengasumsikan semua tersedia. | [Instalasi](INSTALL.md) mematok commit OmniVoice upstream. Pesan ketika cache hilang menyebut lokasi konfigurasi. Instalasi terpisah, tes, SDK dan inferensi diperiksa. |
| Rendah | Impor Text tidak terpakai, paket tambahan dan artefak build SDK lokal. | Hapus impor serta pin diffusers, importlib_metadata dan zipp dari lock utama setelah pemeriksaan di lingkungan uji. Paket lama di lingkungan pengguna tetap utuh. Abaikan cache lint dan hasil build SDK. |

## Arsitektur

- **Separation of Concerns.** Aturan ucapan dan timing tetap di domain. SQLite menangani proyeksi dan agregasi riwayat. Antrean mengatur transisi dan serialisasi CPU. Parser preset tidak bergantung pada React.
- **DIP dan SOLID.** Queue sekarang hanya memerlukan JobStore dan fungsi eksekusi. Ketergantungan ke Repository milik layanan produksi dihapus. Kontrak Engine dan adapter LoRA tetap dapat diganti dalam tes. Production masih menggunakan modul audio dan mastering secara langsung. Pemisahan lebih jauh akan relevan bila ada implementasi kedua.
- **DRY.** Validasi ukuran unggahan dipusatkan. Adapter video berbagi pemeriksa URL loopback, dengan dukungan port HTTP bawaan untuk kompatibilitas. Kontrak editor dan API diuji bersama. Penentuan batas kalimat tetap tersedia secara lokal dalam dua bahasa pemrograman.
- **Cache dan privasi.** Tes memeriksa pemisahan provider, pengambilan klip lama, perubahan bacaan, pilihan take, remix tanpa inferensi dan master tanpa menimpa VO. SQLite aktif lolos PRAGMA quick_check dalam mode baca-saja. Tidak dilakukan migrasi, penghapusan rekaman atau pembersihan cache pengguna.

## Pengukuran

Perintah tersedia di [panduan instalasi](INSTALL.md). Pengukuran memakai data sementara.

| Operasi | Awal | Setelah perubahan |
|---|---:|---:|
| Cari antrean kosong, median 12 kali | 51,57 ms | 6,11 ms |
| Ambil ringkasan riwayat, median 12 kali | 51,04 ms | 7,64 ms |

Simulasi memakai 500 job selesai dengan teks 24.000 karakter per job. SQLite tetap perlu memindai dokumen. Pada uji terpisah 100 job, 1.000 pembacaan setelah pemanasan mempertahankan lima file descriptor dan RSS sekitar 33,38 MiB. Hasil ini belum mewakili sesi produksi berjam-jam.

**OmniVoice CPU.** Pada clone terpisah, empat thread, delapan langkah, suara otomatis, kalimat “Mengapa demikian?” dan tanpa mixing atau Whisper, render pertama termasuk muat model 10,21 detik. Median lima render paksa berikutnya 4,51 detik untuk klip 1,23–1,30 detik. Proses memakai sekitar 400% CPU atau empat inti logis. Satu cache hit 0,37 ms hanya mengukur pencarian file. RSS proses naik dari 2.470 menjadi 2.491 MiB selama enam inferensi dan turun menjadi 607 MiB setelah release. Sampel singkat ini belum membuktikan ada atau tidaknya kebocoran model. Waktu render tidak boleh diekstrapolasi langsung ke bab panjang.

## Cakupan verifikasi

- Backend biasa 40 lulus, satu tes opt-in dilewati. Dengan KV_REAL=1 pada clone terpisah, 41/41 lulus termasuk sintesis dan LoRA satu langkah. Cache model telah tersedia dan fixture berizin disediakan lokal. Jalur unduh bobot dari nol belum diuji.
- Frontend 11/11 Vitest. Tipe, parameter tidak terpakai, build Vite, kompilasi SDK TypeScript, instalasi CLI Python dan pip check pada lingkungan baru termasuk MCP berhasil. Peringatan directive use client dari Motion masih muncul saat bundling.
- Ruff E9 dan F serta Vulture dengan ambang 90% pada sumber Python yang diperiksa tidak menghasilkan temuan. pip check memeriksa konsistensi dependensi. Pemindaian CVE semua paket Python tidak termasuk hasil ini.
- Chrome headless memeriksa pemulihan dari JSON preset rusak, label nuansa, pembuatan dan pencabutan kunci, Laras nonaktif serta lebar tujuh halaman di 390 piksel dalam ID dan EN. Belum semua pesan error server diterjemahkan. Uji ini tidak mengukur kualitas dengar.

## Risiko tersisa

Gunakan hanya pada komputer pribadi tepercaya. Header X-Studio dipakai untuk membatasi operasi Studio dan tidak memverifikasi identitas pengguna lokal. Kunci API v1 mempunyai hak bersama lintas aplikasi. Server tetap terikat ke loopback. Sebelum penggunaan multiuser, perlu identitas terpisah, pembatasan akses per proyek dan kebijakan retensi. Webhook tetap di RAM. Pembatalan saat encoding belum menghentikan FFmpeg seketika. File yang sudah ditulis sebelum pembatalan bisa tetap ada di disk. Audit ini tidak mencakup uji penetrasi atau jaminan bebas kerentanan.
