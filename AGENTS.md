# KimVoice — aturan engineering proyek

Berlaku untuk seluruh repositori KimVoice. Baca aturan ini dan bagian terkait di README sebelum mengubah kode. Saat melanjutkan pekerjaan lintas sesi, baca HANDOFF.md jika tersedia lalu cek keadaan file dan hasil tes terkini.

## Cara kerja

- Pahami masalah pengguna, reproduksi kegagalan dan telusuri aliran data sebelum memilih solusi. Bila pengguna meminta diskusi, tunggu keputusan sebelum implementasi.
- Periksa kode, dokumentasi versi terpasang, dan bukti lokal. Jika tujuan, kontrak publik, migrasi data atau keputusan yang sulit dibatalkan masih ambigu, tanyakan ke pengguna. Nyatakan asumsi kecil dan dampaknya.
- Buat perubahan kecil yang menyelesaikan satu masalah. Pisahkan refactor, perubahan perilaku dan migrasi agar mudah ditinjau. Hindari abstraksi spekulatif, dependensi tanpa manfaat terukur, dan perubahan di luar lingkup.
- Jaga perubahan pengguna. Jangan menghapus, menimpa, memindahkan data asli atau melakukan reset destruktif tanpa izin. Jangan mengirim rekaman, teks, kredensial atau model ke layanan eksternal tanpa izin.

## Arsitektur dan kompatibilitas

- Separation of Concerns. Domain memiliki aturan naskah, pelafalan, jeda dan validasi. Layanan aplikasi mengatur proses. Adapter menangani HTTP, SQLite, filesystem, audio dan inferensi. UI mengurus interaksi dan presentasi.
- DIP. Domain tidak mengimpor framework, database atau SDK model. Definisikan kontrak kecil di sisi pemakai. Rangkai implementasi konkret di titik masuk aplikasi. Pertahankan kemampuan menguji layanan tanpa memuat model.
- DRY dan KISS. Tetapkan satu pemilik untuk tiap aturan. Turunkan tipe atau default lintas bahasa dari kontrak bersama bila praktis. Jika kontrak ditulis terpisah, uji kompatibilitas keduanya. Pilih solusi paling sederhana yang memenuhi kebutuhan saat ini.
- Terapkan SOLID secara pragmatis. Gunakan komposisi, API kecil dan tanggung jawab yang jelas. Hindari lapisan yang hanya meneruskan panggilan.
- KimVoice harus dapat berjalan mandiri. Akses KimvidGen melalui adapter API dengan kontrak berversi. Jangan bergantung pada direktori kerja, modul internal atau database privat aplikasi lain. Gunakan konfigurasi untuk lokasi data, model dan port.
- Jaga kompatibilitas proyek tersimpan, audio, prompt, antrean dan ekspor. Perubahan skema harus punya jalur migrasi, uji data lama, backup dan cara pemulihan. Simpan lockfile dependensi. Jangan commit cache, rekaman pribadi, token atau bobot model.

## Produksi suara

- Utamakan penggunaan lokal. Batasi akses jaringan server ke loopback secara default. Validasi unggahan dari isi audio, batasi ukuran dan durasi, serta gunakan ID internal untuk jalur file.
- Pertahankan teks asli untuk subtitle. Ubah pelafalan hanya pada teks sintesis. Gunakan waktu berbasis sampel untuk audio dan konversi satuan di batas sistem.
- Pisahkan cache sintesis dari mixing. Perubahan model, adapter, suara, teks efektif, tempo, parameter inferensi atau take wajib memengaruhi kunci sintesis. Perubahan jeda atau gain cukup memperbarui mix jika audio dasar sama.
- Serialkan akses ke model CPU. Uji pembatalan dan pemulihan setelah interupsi. Isolasi adapter training dari bobot dasar. Jangan menimpa model asli.
- Jaga UI Indonesia dan Inggris tetap setara. Tampilkan kegagalan dengan tindakan pemulihan. Hormati navigasi keyboard dan preferensi pengurangan animasi.

## Verifikasi dan serah terima

- Tambahkan tes regresi untuk bug dan uji batas untuk aturan baru. Jalankan tes relevan, pemeriksaan tipe dan build untuk bagian yang berubah. Periksa alur UI di browser bila tersedia.
- Untuk perubahan suara, periksa audio nyata, durasi, clipping dan kecocokan subtitle sesuai lingkup. Bedakan validasi teknis, penilaian pendengaran dan pengukuran kualitas.
- Laporkan hasil dan kegagalan secara jujur. Sebutkan apa yang belum diuji, lokasi file lengkap, perintah reproduksi dan risiko tersisa. Jangan mengklaim siap pakai hanya karena kode lolos pemeriksaan sintaks.
- Saat pekerjaan berpindah sesi, perbarui HANDOFF.md dengan keputusan, status, bukti uji dan langkah berikutnya. Simpan aturan jangka panjang di AGENTS.md dan status sementara di HANDOFF.md.
