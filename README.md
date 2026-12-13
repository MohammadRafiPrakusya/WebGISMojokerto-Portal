# Mini Geoportal WebGIS Fasilitas Publik — Kota Mojokerto

Proyek **WebGIS berbasis Python** untuk tugas besar mata kuliah **Infrastruktur Informasi Geospasial (IIG)** dengan tema **Geoportal Fasilitas Publik & Infrastruktur Kota (Tema A)**.

Sistem ini mengimplementasikan arsitektur **Spatial Data Infrastructure (SDI)** lokal dengan prinsip ***dua jalur layanan dari database PostGIS yang sama***:
1. **Jalur Portal Web Interaktif**: Python + Streamlit + Folium terhubung langsung ke PostgreSQL/PostGIS (`http://localhost:8501`).
2. **Jalur Layanan Standar OGC**: GeoServer 2.28.6 mempublikasikan layer PostGIS melalui **WMS, WMTS, dan WFS** (`http://localhost:8080/geoserver`) dan diuji langsung menggunakan **QGIS 3.44**.

---

## Wilayah Studi & Dataset Nyata

Wilayah studi dibatasi pada **tiga kecamatan di Kota Mojokerto, Jawa Timur** (`KDPKAB = 35.76`, luas total `20,48 km²`): **Magersari**, **Kranggan**, dan **Prajurit Kulon**. Seluruh dataset telah dipotong ke batas wilayah studi, diperbaiki geometrinya (`0` geometri tidak valid), dikonversi poligon titik fasilitas menjadi centroid, diseragamkan ke **CRS `EPSG:4326`**, dan dirapikan atributnya dalam format `snake_case`.

| Tabel PostGIS | Dataset | Sumber Resmi / Terbuka | Tipe Geometri | Jumlah Fitur | Lisensi |
|---|---|---|---:|---:|---|
| `batas_kecamatan` | Batas Administrasi 3 Kecamatan | BIG Geoservices RBI (`BATAS_KECAMATAN_AR`) | `MULTIPOLYGON` | 3 | Data Pemerintah RI / BIG |
| `jaringan_jalan` | Jaringan Jalan Kota Mojokerto | OpenStreetMap (Overpass API) | `LINESTRING` | 2.302 (314,20 km) | ODbL 1.0 |
| `sekolah` | Sekolah SD/SMP/SMA/SMK | OpenStreetMap (Overpass API) | `POINT` (13 centroid poligon) | 29 | ODbL 1.0 |
| `faskes` | Rumah Sakit, Puskesmas, Klinik | OpenStreetMap (Overpass API) | `POINT` (3 centroid poligon) | 10 | ODbL 1.0 |
| `metadata_dataset` | Katalog 7 Elemen Metadata | Dihasilkan otomatis dari audit data | Nonspasial | 4 | Dokumentasi Proyek |

> **Catatan Metodologis:** Jumlah fasilitas dan analisis radius pelayanan (`ST_DWithin`) menggambarkan keterjangkauan spasial awal, namun belum mencukupi untuk menilai kecukupan layanan secara menyeluruh tanpa data jumlah/kepadatan penduduk dan kapasitas fasilitas.

---

## Struktur Repository

```text
.
├── .streamlit/
│   └── config.toml                   # Konfigurasi tema warna Material 3 Civic (#00288E / #FBF8FF)
├── app/
│   ├── app.py                        # Aplikasi WebGIS Streamlit + Folium (dinamis dari PostGIS)
│   ├── db.py                         # Modul koneksi SQLAlchemy/psycopg2 & seluruh query spasial
│   ├── style.css                     # Stylesheet CSS terpisah (Material 3 Civic Design System)
│   ├── assets/
│   │   ├── bg_mojokerto.jpg          # Foto latar Tugu Alun-Alun Wiraraja Kota Mojokerto (Public Domain)
│   │   └── logo_mojokerto.png        # Logo resmi Kota Mojokerto untuk header geoportal
│   └── requirements.txt              # Referensi ke ../requirements.txt (sesuai slide penyerahan)
├── data/
│   ├── raw/                          # Dataset mentah hasil unduhan BIG RBI & OSM Overpass
│   ├── processed/                    # 4 dataset bersih & tervalidasi (GeoJSON EPSG:4326)
│   ├── sumber_data.csv               # Pencatatan sumber, metode akuisisi, file, dan lisensi
│   └── metadata.csv                  # Katalog 7 elemen metadata wajib
├── database/
│   ├── create_tables.sql             # DDL lengkap (PostGIS, PK, FK, GiST index, CHECK valid)
│   ├── queries.sql                   # 4 kelompok query spasial (COUNT+ST_Intersects, Filter, ST_DWithin, KNN)
│   ├── backup.dump                   # Backup biner pg_dump (-Fc) yang teruji pg_restore
│   └── validation_results.json       # Bukti eksekusi & validasi integritas tabel serta query
├── geoserver/
│   ├── styles/                       # 4 file style kartografis SLD 1.0
│   ├── panduan_layanan.md            # Dokumentasi endpoint WMS/WMTS/WFS & panduan uji QGIS
│   ├── start_geoserver.bat           # Skrip peluncur GeoServer lokal (port 8080)
│   ├── uji_layanan_mojokerto.qgz     # Proyek QGIS siap buka (layer WMS, WMTS, dan WFS aktif)
│   ├── wms_preview_mojokerto.png     # Bukti render komposit WMS GetMap GeoServer
│   ├── ogc_verification.json         # Bukti pengujian HTTP WMS, WMTS, dan WFS
│   └── qgis_verification.json        # Bukti pengujian aktual provider QGIS 3.44
├── docs/
│   ├── erd_database.png              # Diagram ERD database PostGIS iig_mojokerto
│   ├── arsitektur_sistem.png         # Diagram arsitektur sistem (2 jalur dari PostGIS)
│   ├── laporan_akhir.pdf             # Laporan akhir akademik lengkap siap cetak
│   └── screenshots/                  # Bukti tangkapan layar WebGIS, GeoServer, dan QGIS
├── scripts/
│   ├── 01_fetch_and_clean_data.py    # Akuisisi data BIG & OSM, clip, validasi, metadata
│   ├── 02_load_postgis_and_validate.py # Buat DB, jalankan DDL, impor data, uji queries.sql
│   ├── 03_generate_diagrams.py       # Pembangkit diagram ERD & arsitektur sistem
│   ├── 04_configure_geoserver.py     # Konfigurasi otomatis GeoServer via REST API + uji OGC
│   ├── 05_test_qgis_wms_wfs.py       # Uji aktual WMS/WMTS/WFS di mesin QGIS 3.44 (PyQGIS)
│   └── 06_generate_report_pdf.py     # Pembangkit otomatis docs/laporan_akhir.pdf
├── .env.example                      # Contoh variabel lingkungan (tanpa password sungguhan)
├── .gitignore
├── requirements.txt                  # Dependensi Python utama
└── README.md
```

---

## Prasyarat Perangkat Lunak

- **Python 3.12** (disarankan; misalnya Python 3.12 bawaan QGIS atau instalasi standar)
- **PostgreSQL + ekstensi PostGIS** (pada lingkungan pengembangan: PostgreSQL 19 + PostGIS 3.7.0 pada port `5434`)
- **Java 17 (JRE/JDK)** dan **GeoServer 2.28.6** (terpasang lokal di `D:\Tools\jre17` dan `D:\Tools\geoserver`)
- **QGIS 3.44** (atau versi 3.x/4.x) untuk pengujian klien WMS/WMTS/WFS

---

## Langkah Menjalankan Proyek dari Awal

### 1. Persiapan Virtual Environment & Instalasi Dependensi

Buka Windows PowerShell pada root folder proyek:

```powershell
# Buat virtual environment (gunakan Python 3.12)
& "C:\Program Files\QGIS 3.44.10\apps\Python312\python.exe" -m venv .venv

# Aktifkan virtual environment
.\.venv\Scripts\Activate.ps1

# Instal seluruh dependensi Python
pip install -r requirements.txt
```

### 2. Konfigurasi Koneksi (`.env`)

Salin `.env.example` menjadi `.env`, lalu isi kredensial lokal Anda (file `.env` otomatis diabaikan Git):

```powershell
Copy-Item .env.example .env
notepad .env
```

Pastikan variabel berikut sesuai dengan instalasi PostgreSQL/PostGIS lokal Anda:
```env
PGHOST=localhost
PGPORT=5434
PGDATABASE=iig_mojokerto
PGUSER=postgres
PGPASSWORD=<password_postgres_anda>

GEOSERVER_URL=http://localhost:8080/geoserver
GEOSERVER_WORKSPACE=mojokerto_iig
GEOSERVER_USER=admin
GEOSERVER_PASSWORD=geoserver
```

### 3. Restore Database dari Backup (`database/backup.dump`)

**Opsi A — Restore langsung dari `database/backup.dump` (Paling Cepat):**

```powershell
$env:PGPASSWORD = "<password_postgres_anda>"
$pgBin = "C:\Program Files\PostgreSQL\19\bin"

# 1. Buat database baru
& "$pgBin\psql.exe" -h localhost -p 5434 -U postgres -c "CREATE DATABASE iig_mojokerto;"

# 2. Pulihkan seluruh skema, ekstensi PostGIS, tabel, indeks GiST, dan data
& "$pgBin\pg_restore.exe" -h localhost -p 5434 -U postgres -d iig_mojokerto --no-owner --no-acl database\backup.dump
```

**Opsi B — Bangun ulang database dari file SQL & dataset olahan:**

```powershell
.\.venv\Scripts\python.exe scripts\02_load_postgis_and_validate.py
```

*(Opsional: jika ingin mengambil ulang data mentah terbaru dari BIG & OSM, jalankan `.\.venv\Scripts\python.exe scripts\01_fetch_and_clean_data.py` terlebih dahulu.)*

### 4. Menjalankan Aplikasi WebGIS Streamlit

```powershell
.\.venv\Scripts\streamlit.exe run app\app.py --server.port 8501
```

Buka browser dan akses **`http://localhost:8501`**.

Fitur utama yang dapat langsung didemonstrasikan:
- **Panel Filter Data (Sidebar)**: Dropdown Kecamatan (`Semua Kecamatan`, `Magersari`, `Kranggan`, `Prajurit Kulon`), multiselect Jenjang Sekolah (`SD`, `SMP`, `SMA`, `SMK`), multiselect Kategori Faskes (`Rumah Sakit`, `Puskesmas`, `Klinik`), Slider Radius Pelayanan `500–3.000 meter`, Toggle Layer, dan pilihan Peta Dasar.
- **Peta Interaktif Folium**: Menampilkan batas kecamatan, jaringan jalan, poligon buffer dinamis PostGIS (`ST_Buffer`), titik sekolah & faskes dengan popup atribut lengkap serta legenda.
- **Kartu Statistik Dinamis & Unduhan**: Jumlah fasilitas aktif dan jumlah/persentase sekolah dalam radius faskes (`ST_DWithin`) otomatis berubah mengikuti filter, lengkap dengan tombol unduh **CSV** dan **GeoJSON**.
- **Tab Analisis Spasial PostGIS**: Tabel rekapitulasi per kecamatan, grafik perbandingan, dan analisis konektivitas ke jalan terdekat (`KNN <->`).
- **Tab Metadata Dataset & Layanan OGC**: Membaca langsung isi tabel `metadata_dataset` dari PostGIS beserta daftar endpoint GeoServer.

### 5. Menjalankan GeoServer Lokal & Uji Layanan di QGIS

1. Jalankan GeoServer lokal (port `8080`):
   ```powershell
   .\geoserver\start_geoserver.bat
   ```
   Tunggu hingga halaman Web Admin dapat diakses di **`http://localhost:8080/geoserver/web/`**.

2. *(Jika perlu menerapkan ulang konfigurasi workspace, PostGIS store, 4 layer, dan SLD secara otomatis)*:
   ```powershell
   .\.venv\Scripts\python.exe scripts\04_configure_geoserver.py
   ```

3. **Pengujian melalui QGIS Desktop**:
   - **Cara cepat**: Buka file proyek **`geoserver/uji_layanan_mojokerto.qgz`** di QGIS 3.44.
   - **Cara manual**: Ikuti langkah dan daftar URL endpoint WMS/WMTS/WFS pada [`geoserver/panduan_layanan.md`](geoserver/panduan_layanan.md).
   - **Pengujian otomatis via PyQGIS**:
     ```powershell
     & "C:\Program Files\QGIS 3.44.10\bin\python-qgis-ltr.bat" scripts\05_test_qgis_wms_wfs.py
     ```

---

## Memperbarui Identitas pada Laporan Akhir PDF

Jika ingin menambahkan Nama Mahasiswa / NIM / Nama Kelompok / Dosen Pengampu pada halaman sampul `docs/laporan_akhir.pdf`, cukup ubah kamus `COVER_INFO` di bagian atas [`scripts/06_generate_report_pdf.py`](scripts/06_generate_report_pdf.py), lalu jalankan ulang:

```powershell
.\.venv\Scripts\python.exe scripts\06_generate_report_pdf.py
```

---

## Lisensi & Atribusi Data

- **Batas Administrasi Kecamatan**: Badan Informasi Geospasial (BIG) — Geoservices RBI (`BATAS_KECAMATAN_AR`).
- **Jaringan Jalan, Sekolah, dan Fasilitas Kesehatan**: © OpenStreetMap contributors, tersedia di bawah **Open Database License (ODbL 1.0)**.
- **Perangkat Lunak**: Seluruh komponen stack menggunakan perangkat lunak *free and open source* (PostgreSQL, PostGIS, Python, Streamlit, Folium, GeoPandas, GeoServer, QGIS).
