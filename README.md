# Folder Organizer (Pengatur Folder)

Aplikasi desktop lokal berbasis web untuk merapikan folder unduhan (Downloads) Anda secara otomatis ke dalam kategori yang rapi dan teratur (seperti Dokumen, Gambar, Video, Musik, Aplikasi, dll.).

Aplikasi ini dibuat menggunakan **NiceGUI** dan **Python**.

---

## Fitur Utama

- **Kategori Otomatis**: Memindahkan berkas secara otomatis berdasarkan ekstensi (format) berkas ke folder masing-masing.
- **Sistem Prioritas**: Menentukan aturan kategori mana yang didahulukan jika ada format yang mirip.
- **Mode Jalankan Sekali (Run Once)**: Merapikan seluruh isi folder Downloads Anda secara instan saat tombol diklik.
- **Mode Pemantau (Watcher)**: Berjalan di latar belakang dan langsung merapikan berkas baru begitu selesai diunduh.
- **Dukungan IDM**: Berfungsi sangat baik bersama Internet Download Manager (IDM).
- **Manajemen Preset**: Simpan, muat, dan ganti konfigurasi kategori dengan cepat.
- **Cadangan & Pulihkan (Backup & Restore)**: Membuat cadangan pengaturan secara otomatis sebelum melakukan perubahan.
- **Tema Gelap & Terang**: Tampilan antarmuka yang nyaman dipandang mata.
- **Aman & Privat**: Berjalan sepenuhnya di komputer lokal Anda (Localhost), tidak mengirimkan data apa pun ke luar.

---

## Cara Instalasi & Menjalankan

Aplikasi ini membutuhkan **Python 3.10 ke atas**. 

### Windows (Mudah & Cepat)
1. Cukup klik ganda berkas `scripts\run_windows.bat`.
2. Script ini akan membuat lingkungan virtual (`.venv`), memasang semua kebutuhan, dan langsung membuka aplikasi di browser Anda.

### Cara Manual (Semua Sistem Operasi)
1. Buka Terminal/Command Prompt di folder ini.
2. Buat Virtual Environment:
   ```bash
   python -m venv .venv
   ```
3. Aktifkan Virtual Environment:
   - Windows: `.venv\Scripts\activate`
   - Mac/Linux: `source .venv/bin/activate`
4. Pasang pustaka pendukung:
   ```bash
   pip install -r requirements.txt
   ```
5. Jalankan aplikasi:
   ```bash
   python -m ui.dashboard
   ```
6. Buka alamat berikut di browser Anda: `http://127.0.0.1:8080`

---

## Cara Penggunaan

1. Buka aplikasi di web browser Anda.
2. Di halaman **Settings**, tentukan folder yang ingin dirapikan (secara default akan menggunakan folder **Downloads** komputer Anda).
3. Sesuaikan kategori dan format berkas di tab **Categories** jika diperlukan.
4. Klik **Run Once** untuk merapikan berkas yang sudah ada, atau klik **Start Watcher** agar aplikasi memantau dan merapikan folder secara otomatis di latar belakang.

---

## Keamanan

- **Lokal Penuh**: Berjalan hanya di alamat `127.0.0.1` (localhost), sehingga aman dari akses orang lain di jaringan Anda.
- **Pencegahan Duplikasi Berkas**: Jika ada berkas dengan nama yang sama, aplikasi tidak akan menimpa berkas lama melainkan menambahkan angka pelacak secara otomatis (misalnya `berkas (1).txt`).
- **Aman dari Modifikasi Pintasan (Symlink)**: Aplikasi tidak akan mengikuti symbolic link untuk mencegah pemindahan berkas ke lokasi yang salah secara tidak sengaja.
- **Validasi Ketat**: Nama folder disaring agar aman dan tidak merusak struktur penyimpanan sistem Anda.
