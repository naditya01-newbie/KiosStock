# KiosStok — Sistem Pencatatan dan Monitoring Stok Barang

KiosStok adalah buku catatan stok digital untuk **satu kios UMKM**. Pengguna yang sudah memiliki akun masuk melalui browser untuk mengelola produk dan varian, mencatat perubahan stok, memantau stok minimum, serta menelusuri riwayat perubahan.

> KiosStok **bukan aplikasi kasir**. Tidak ada checkout, pembayaran, data pelanggan, nota, transaksi penjualan, omzet, atau laporan pendapatan. Ketika barang terjual, pengelola hanya mencatat jumlahnya sebagai pengurangan persediaan (`SOLD`).

## Fitur

- Sign Up tanpa batas jumlah akun, Sign In, Sign Out, Remember me, serta password hashing.
- Semua akun memakai **inventaris kios yang sama**. `products` dan `product_variants` tidak dimiliki oleh akun tertentu.
- Dashboard: Total Products, Total Variants, Low Stock, Changes Today, Stock Items to Review, dan Recent Activity.
- Products & Variants: tambah, lihat, ubah, cari, filter, serta hapus produk jika belum memiliki riwayat stok.
- Add Product: satu produk dapat memiliki beberapa varian. Stok awal positif otomatis dicatat sebagai `INITIAL`; varian dengan stok awal 0 dapat menerima pencatatan `INITIAL` pertama nanti.
- Record Stock Change: `INITIAL`, `STOCK_IN`, `SOLD`, dan `ADJUSTMENT`.
- Stock History: tanggal, produk/varian, jenis, perubahan, saldo sebelum/sesudah, pengguna, dan catatan.
- Light Mode dan Dark Mode pada seluruh halaman; pilihan tema disimpan di browser.
- Layout responsif untuk desktop dan ponsel.
- Validasi agar stok tidak menjadi negatif. Saldo dan riwayat stok disimpan dalam satu transaksi database.

## Teknologi

- Python + Flask
- Supabase PostgreSQL
- HTML, CSS, JavaScript
- Bootstrap 5
- Flask-SQLAlchemy / SQLAlchemy
- Flask-Login untuk sesi pengguna
- Flask-WTF untuk perlindungan CSRF
- Psycopg 3 untuk koneksi PostgreSQL

## Struktur proyek

```text
D:\KiosStok
│  config.py
│  run.py
│  requirements.txt
│  .env
│  .env.example
│  .gitignore
│  README.md
└─ app
   │  __init__.py
   │  models.py
   │  extensions.py
   ├─ auth
   │  ├─ __init__.py
   │  └─ auth_routes.py
   ├─ products
   │  ├─ __init__.py
   │  └─ product_routes.py
   ├─ inventory
   │  ├─ __init__.py
   │  └─ inventory_routes.py
   ├─ dashboard
   │  ├─ __init__.py
   │  └─ dashboard_routes.py
   ├─ services
   │  ├─ __init__.py
   │  └─ stock_service.py
   ├─ templates
   │  ├─ base.html
   │  ├─ partials
   │  │  ├─ sidebar.html
   │  │  └─ navbar.html
   │  ├─ auth
   │  │  ├─ sign_in.html
   │  │  └─ sign_up.html
   │  ├─ dashboard
   │  │  └─ index.html
   │  ├─ products
   │  │  ├─ index.html
   │  │  └─ form.html
   │  └─ inventory
   │     ├─ record.html
   │     └─ history.html
   └─ static
      ├─ css/style.css
      ├─ js/app.js
      └─ images/.gitkeep
```

## 1. Persiapan perangkat

Gunakan Python 3.11 atau yang lebih baru (Python 3.12 direkomendasikan). Buka folder proyek `D:\KiosStok` di VS Code. Pilih **Terminal → New Terminal**, pastikan terminal yang digunakan adalah PowerShell, lalu jalankan:

```powershell
Set-Location "D:\KiosStok"
py --version
```

Buat virtual environment:

```powershell
py -m venv .venv
```

Aktifkan virtual environment. Jika PowerShell memblokir skrip aktivasi, jalankan perintah `Set-ExecutionPolicy` berikut pada terminal yang sama:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

Jika aktivasi berhasil, nama `(.venv)` akan muncul di depan baris terminal. Instal seluruh library:

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## 2. Membuat database Supabase

1. Buka [Supabase](https://supabase.com/) dan masuk ke akunmu.
2. Buat project baru. Tentukan nama project, password database, dan region.
3. Simpan **database password** di tempat aman. Password ini berbeda dari password akun Supabase.
4. Setelah project aktif, buka tombol **Connect** pada halaman project.
5. Pilih metode **Session pooler**. Untuk pengembangan lokal, pilihan ini cocok ketika jaringan komputer menggunakan IPv4; port session pooler adalah `5432`.
6. Salin connection string yang ditampilkan Supabase. Jangan menebak nama host atau username pooler; gunakan nilai persis dari dashboard.

Dokumentasi resmi: [Supabase — Connect to your database](https://supabase.com/docs/guides/database/connecting-to-postgres).

### Memasukkan connection string ke `.env`

Di folder `D:\KiosStok`, buka file `.env`. Ganti nilai `DATABASE_URL` dengan URL yang kamu salin dari Supabase.

Bentuk URL untuk library Psycopg yang dipakai aplikasi ini:

```text
postgresql+psycopg://postgres.PROJECT_REF:YOUR_DATABASE_PASSWORD@YOUR_POOLER_HOST:5432/postgres?sslmode=require
```

Yang perlu diperhatikan:

- Pertahankan username, host, port, dan nama database dari URL resmi Supabase. Pada shared Session pooler, username biasanya berbentuk `postgres.PROJECT_REF`.
- Aplikasi menerima URL PostgreSQL standar dari Supabase (`postgresql://...`) dan mengubah skema drivernya ke `postgresql+psycopg://` secara otomatis. Kamu juga boleh menggunakan bentuk Psycopg di atas.
- Password yang mengandung karakter khusus perlu di-URL-encode. Contoh: `@` menjadi `%40`, `#` menjadi `%23`, `&` menjadi `%26`, `?` menjadi `%3F`, dan spasi menjadi `%20`.
- Jangan menempelkan URL database ke kode HTML atau JavaScript.
- Jangan mengunggah `.env` ke GitHub. File `.gitignore` sudah mengabaikannya.

Contoh isi `.env` (gunakan kredensial milikmu sendiri, jangan menyalin nilai contoh):

```dotenv
FLASK_SECRET_KEY=GANTI_DENGAN_SECRET_RANDOM
FLASK_DEBUG=true
APP_TIMEZONE=Asia/Makassar
COOKIE_SECURE=false
DATABASE_URL=postgresql+psycopg://postgres.PROJECT_REF:PASSWORD@HOST_POOLER:5432/postgres?sslmode=require
```

Buat secret key acak dengan perintah:

```powershell
python -c "import secrets; print(secrets.token_hex(32))"
```

Salin hasilnya ke `FLASK_SECRET_KEY` pada `.env`. Untuk penggunaan lokal, `COOKIE_SECURE=false` diperlukan karena aplikasi diakses melalui HTTP lokal. Situs yang sudah memakai HTTPS harus menggunakan `COOKIE_SECURE=true`.

### Memilih jenis koneksi Supabase

- **Session pooler (port 5432):** pilihan awal yang disarankan untuk menjalankan Flask dari komputer lokal yang hanya memiliki IPv4.
- **Direct connection (umumnya port 5432):** cocok untuk backend persisten yang memiliki konektivitas IPv6 atau IPv4 add-on.
- **Transaction pooler (port 6543):** lebih ditujukan bagi fungsi serverless/edge yang membuat koneksi singkat; bukan pilihan awal untuk aplikasi Flask lokal ini.

Lihat panduan resmi Supabase sebelum mengganti jenis koneksi: [Connection methods and pooler](https://supabase.com/docs/guides/database/connecting-to-postgres).

## 3. Menguji koneksi dan membuat empat tabel database

Pastikan `.env` sudah berisi `DATABASE_URL` yang valid dan terminal masih berada di `D:\KiosStok` dengan virtual environment aktif. Uji koneksi terlebih dahulu:

```powershell
flask --app run.py check-db
```

Jika berhasil, terminal menampilkan `Database connection is working.`. Setelah itu buat empat tabel:

```powershell
flask --app run.py init-db
```

Jika koneksi berhasil, terminal menampilkan:

```text
Database tables are ready (users, products, product_variants, stock_updates).
```

Perintah tersebut membuat empat tabel utama: `users`, `products`, `product_variants`, dan `stock_updates`. Perintah ini tidak menghapus tabel maupun data yang sudah ada.

## 4. Menjalankan website pertama kali

Jalankan:

```powershell
flask --app run.py run --debug
```

Buka browser dan kunjungi:

```text
http://127.0.0.1:5000/auth/sign-up
```

Buat akun pertama. Pendaftaran tidak memiliki batas maksimal akun. Setelah berhasil, masuk melalui halaman Sign In.

Untuk menghentikan server, kembali ke terminal dan tekan `Ctrl + C`.

## 5. Memasukkan data contoh (opsional)

Jika ingin dashboard tidak kosong, jalankan perintah berikut setelah membuat setidaknya satu akun:

```powershell
flask --app run.py seed-demo
```

Perintah ini membuat enam contoh produk dan sejumlah varian, termasuk dua varian yang sengaja berada pada batas stok minimum/menipis agar panel monitoring dapat langsung didemonstrasikan. Catatan stok awal setiap varian tersimpan sebagai `INITIAL` dan dicatat atas nama akun pengguna pertama yang ditemukan.

Untuk memilih akun pencatat secara eksplisit:

```powershell
flask --app run.py seed-demo --username NAMA_USERNAME
```

Perintah tidak memasukkan sampel jika tabel produk sudah berisi data. Jumlah contoh hanya ilustrasi. Periksa stok fisik kios dan sesuaikan sebelum dipakai dalam kegiatan sebenarnya.

Setelah itu, jalankan website kembali:

```powershell
flask --app run.py run --debug
```

## 6. Cara menggunakan KiosStok

1. **Sign In:** masuk dengan username dan password.
2. **Dashboard:** lihat jumlah produk, varian, stok menipis, perubahan hari ini, daftar stok yang perlu diperiksa, dan aktivitas terbaru.
3. **Products & Variants:** cari/filter barang, buka Add Product untuk menambah barang, atau Edit untuk mengubah informasi produk/varian.
4. **Add Product:** isi nama produk, kategori, deskripsi (opsional), lalu tambahkan minimal satu varian. Isi nama varian, satuan, stok awal, dan batas minimum. Stok awal positif otomatis dicatat sebagai `INITIAL`; jika nilainya 0, catatan pertama dapat dimasukkan kemudian melalui `INITIAL`.
5. **Record Stock Change:** pilih varian, jenis perubahan, dan jumlah. Untuk `ADJUSTMENT`, pilih arah penambahan/pengurangan dan tulis alasan.
6. **Stock History:** periksa tanggal, perubahan, saldo sebelum/sesudah, dan pengguna yang mencatat.
7. **Theme:** gunakan pilihan Light/Dark di sidebar pada desktop, atau ikon bulan/matahari pada header ponsel. Pilihan tema tersimpan pada browser yang sedang digunakan.

### Arti jenis perubahan stok

| Jenis | Kegunaan | Pengaruh saldo |
|---|---|---|
| `INITIAL` | Stok awal pertama untuk varian yang belum memiliki riwayat | Bertambah |
| `STOCK_IN` | Barang baru diterima | Bertambah |
| `SOLD` | Jumlah barang yang terjual dimasukkan manual | Berkurang |
| `ADJUSTMENT` | Koreksi karena stok fisik berbeda, barang rusak, atau hilang | Bertambah/berkurang |

Rumus: `stock_after = stock_before + quantity_change`.

**Catatan penting:** menghapus produk/varian yang sudah memiliki riwayat stok ditolak agar catatan audit tidak hilang. Perubahan saldo varian yang sudah ada harus dilakukan melalui Record Stock Change, bukan dengan mengedit angka stok pada formulir produk.

## 7. Jika muncul masalah koneksi

Periksa hal-hal berikut secara berurutan:

1. Pastikan file bernama `.env`, bukan `.env.txt`.
2. Pastikan `DATABASE_URL` lengkap dan tidak masih mengandung `PROJECT_REF`, `YOUR_DATABASE_PASSWORD`, atau `YOUR_POOLER_HOST`.
3. Pastikan password database benar dan karakter khusus sudah di-URL-encode.
4. Pastikan host dan username diambil dari **Connect → Session pooler** pada project Supabase yang sama.
5. Pastikan port session pooler adalah `5432` dan `sslmode=require` tersedia.
6. Pastikan komputer terhubung ke internet dan project Supabase tidak sedang paused.
7. Jika password database sudah di-reset, perbarui kembali URL di `.env`.

Jangan kirim atau unggah file `.env` ke percakapan publik atau GitHub. Jika meminta bantuan troubleshooting, samarkan password dan host sensitif terlebih dahulu.

## 8. Mengunggah source code ke GitHub

GitHub digunakan untuk menyimpan source code. **GitHub Pages tidak menjalankan backend Flask.** Deployment aplikasi Flask memerlukan hosting yang mendukung Python; hal ini dapat disiapkan setelah pengembangan lokal stabil.

Periksa dulu file yang akan dikirim:

```powershell
git status
```

Kemudian:

```powershell
git init
git add .
git status
git commit -m "Initial KiosStok application"
```

Pastikan `.env` tidak muncul pada daftar file yang akan di-commit. Setelah membuat repository kosong di GitHub, sambungkan remote repository (ganti URL berikut dengan URL repository milikmu):

```powershell
git branch -M main
git remote add origin https://github.com/USERNAME/REPOSITORY.git
git push -u origin main
```

## Catatan teknis

- Aplikasi ini menggunakan `db.create_all()` melalui perintah `init-db` agar setup awal mudah diikuti. Jika struktur tabel perlu diubah setelah ada data penting, lakukan perubahan database secara terencana; jangan menghapus tabel untuk mengatasi error.
- Jangan menjalankan `seed-demo` berulang dengan harapan memperbarui angka contoh. Perintah akan berhenti jika sudah ada produk.
- Aplikasi menyimpan waktu perubahan stok sebagai timestamp dengan zona waktu dan menampilkan waktu sesuai `Asia/Makassar`.
- Semua akun memiliki akses yang sama ke inventaris kios. Tidak ada pembagian role admin/staff pada versi ini.
