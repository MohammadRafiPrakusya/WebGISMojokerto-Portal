# Geoportal WebGIS Fasilitas Publik — Kota Mojokerto
Tugas besar mata kuliah **Infrastruktur Informasi Geospasial (IIG)** dengan tema **Geoportal Fasilitas Publik & Infrastruktur Kota (Tema A)**.


1. **Web Lokal**: (`http://localhost:8501`).
2. **Geoserver**: **WMS, WMTS, dan WFS** (`http://localhost:8080/geoserver`) .

---

## Wilayah Studi & Dataset Nyata

Wilayah studi dibatasi pada **tiga kecamatan di Kota Mojokerto, Jawa Timur** (`KDPKAB = 35.76`, luas total `20,48 km²`): **Magersari**, **Kranggan**, dan **Prajurit Kulon**.

| Tabel PostGIS | Dataset | Sumber Resmi / Terbuka | Tipe Geometri | Jumlah Fitur | Lisensi |
|---|---|---|---:|---:|---|
| `batas_kecamatan` | Batas Administrasi 3 Kecamatan | BIG Geoservices RBI (`BATAS_KECAMATAN_AR`) | `MULTIPOLYGON` | 3 | Data Pemerintah RI / BIG |
| `jaringan_jalan` | Jaringan Jalan Kota Mojokerto | OpenStreetMap (Overpass API) | `LINESTRING` | 2.302 (314,20 km) | ODbL 1.0 |
| `sekolah` | Sekolah SD/SMP/SMA/SMK | OpenStreetMap (Overpass API) | `POINT` (13 centroid poligon) | 29 | ODbL 1.0 |
| `faskes` | Rumah Sakit, Puskesmas, Klinik | OpenStreetMap (Overpass API) | `POINT` (3 centroid poligon) | 10 | ODbL 1.0 |
| `metadata_dataset` | Katalog 7 Elemen Metadata | Dihasilkan otomatis dari audit data | Nonspasial | 4 | Dokumentasi Proyek |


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
├── .env.example                     
├── .gitignore
└── README.md
```

## Langkah Menjalankan Proyek dari Awal

### 1.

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

### 3. Restore Database dari Backup 
```powershell
$env:PGPASSWORD = "password_postgres"
$pgBin = "C:\Program Files\PostgreSQL\19\bin"

# 1. Buat database baru
& "$pgBin\psql.exe" -h localhost -p 5434 -U postgres -c "CREATE DATABASE iig_mojokerto;"

# 2. Pulihkan seluruh skema, ekstensi PostGIS, tabel, indeks GiST, dan data
& "$pgBin\pg_restore.exe" -h localhost -p 5434 -U postgres -d iig_mojokerto --no-owner --no-acl database\backup.dump
```
### 4. Menjalankan Aplikasi WebGIS Streamlit

```powershell
.\.venv\Scripts\streamlit.exe run app\app.py --server.port 8501
```

Buka browser dan akses **`http://localhost:8501`**.

### 5. Menjalankan GeoServer Lokal & Uji Layanan di QGIS

1. Jalankan GeoServer lokal (port `8080`):
   ```powershell
   .\geoserver\start_geoserver.bat
   ```
   **`http://localhost:8080/geoserver/web/`**.
   ```
2. **Pengujian melalui QGIS Desktop**:
   - **Cara cepat**: Buka file proyek **`geoserver/uji_layanan_mojokerto.qgz`** di QGIS 3.44.
---