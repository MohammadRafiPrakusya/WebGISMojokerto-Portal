## 1. Informasi Server & Konfigurasi Koneksi

| Komponen | Nilai Konfigurasi |
|---|---|
| **GeoServer Base URL** | `http://localhost:8080/geoserver` |
| **Web Admin Console** | `http://localhost:8080/geoserver/web/` |
| **Versi GeoServer / Runtime** | GeoServer `2.28.6` (GeoTools `34.6`, GeoWebCache `1.28.6`) · Eclipse Temurin JRE `17.0.21.1` |
| **Workspace** | `mojokerto_iig` (`http://iig.mojokerto.local/mojokerto_iig`) |
| **Data Store** | `iig_mojokerto` (Tipe: **PostGIS**) |
| **Parameter Koneksi PostGIS** | Host: `localhost`, Port: `5434` (sesuai `.env`), Database: `iig_mojokerto`, Schema: `public`, Expose primary keys: `true` |
| **Sistem Koordinat (CRS)** | `EPSG:4326` (WGS 84) |
| **Skrip Peluncur Lokal** | `geoserver/start_geoserver.bat` |
| **Skrip Otomatisasi REST API** | `scripts/04_configure_geoserver.py` |

> **Catatan Keamanan:** Kredensial database dan admin GeoServer disimpan di file `.env` lokal (terdaftar di `.gitignore`) dan tidak ditulis langsung ke dalam skrip atau panduan publik.

---

## 2. Daftar Layer Terpublikasi & Style SLD

Seluruh empat tabel spasial utama dari database PostGIS `iig_mojokerto` telah dipublikasikan (melampaui ketentuan minimal rubrik: ≥ 1 layer pada slide resmi dan ≥ 2 layer `faskes` & `batas_kecamatan` pada spesifikasi tugas):

| Layer Name (Global) | Layer Name (Workspace) | Tipe Geometri | Jumlah Fitur | Style SLD Default | File SLD |
|---|---|---|---:|---|---|
| `mojokerto_iig:batas_kecamatan` | `batas_kecamatan` | `MultiPolygon` | 3 | `mojokerto_iig:mojokerto_batas_kecamatan` | `geoserver/styles/mojokerto_batas_kecamatan.sld` |
| `mojokerto_iig:faskes` | `faskes` | `Point` | 10 | `mojokerto_iig:mojokerto_faskes` | `geoserver/styles/mojokerto_faskes.sld` |
| `mojokerto_iig:sekolah` | `sekolah` | `Point` | 29 | `mojokerto_iig:mojokerto_sekolah` | `geoserver/styles/mojokerto_sekolah.sld` |
| `mojokerto_iig:jaringan_jalan` | `jaringan_jalan` | `LineString` | 2.302 | `mojokerto_iig:mojokerto_jaringan_jalan` | `geoserver/styles/mojokerto_jaringan_jalan.sld` |

---

## 3. URL Endpoint Layanan OGC (WMS, WMTS, WFS)

### A. Web Map Service (WMS 1.1.1 / 1.3.0)
- **URL Koneksi QGIS (Workspace-scoped):**
  `http://localhost:8080/geoserver/mojokerto_iig/wms`
- **WMS GetCapabilities (1.3.0):**
  `http://localhost:8080/geoserver/mojokerto_iig/wms?service=WMS&version=1.3.0&request=GetCapabilities`
- **Contoh WMS GetMap Komposit 4 Layer (PNG):**
  `http://localhost:8080/geoserver/mojokerto_iig/wms?service=WMS&version=1.1.1&request=GetMap&layers=mojokerto_iig:batas_kecamatan,mojokerto_iig:jaringan_jalan,mojokerto_iig:sekolah,mojokerto_iig:faskes&bbox=112.400,-7.500,112.478,-7.445&width=1200&height=850&srs=EPSG:4326&format=image/png`

### B. Web Map Tile Service (WMTS 1.0.0 — GeoWebCache)
- **WMTS GetCapabilities:**
  `http://localhost:8080/geoserver/gwc/service/wmts?service=WMTS&version=1.0.0&request=GetCapabilities`
- **Tile Matrix Set Terverifikasi:** `EPSG:4326` (serta `EPSG:900913`)

### C. Web Feature Service (WFS 2.0.0 — Akses Vektor & Atribut)
- **URL Koneksi QGIS:**
  `http://localhost:8080/geoserver/mojokerto_iig/wfs`
- **WFS GetCapabilities (2.0.0):**
  `http://localhost:8080/geoserver/mojokerto_iig/wfs?service=WFS&version=2.0.0&request=GetCapabilities`
- **WFS GetFeature (GeoJSON) — Batas Kecamatan (3 fitur):**
  `http://localhost:8080/geoserver/mojokerto_iig/wfs?service=WFS&version=2.0.0&request=GetFeature&typeNames=mojokerto_iig:batas_kecamatan&outputFormat=application/json`
- **WFS GetFeature (GeoJSON) — Fasilitas Kesehatan (10 fitur):**
  `http://localhost:8080/geoserver/mojokerto_iig/wfs?service=WFS&version=2.0.0&request=GetFeature&typeNames=mojokerto_iig:faskes&outputFormat=application/json`
- **WFS GetFeature (GeoJSON) — Sekolah (29 fitur):**
  `http://localhost:8080/geoserver/mojokerto_iig/wfs?service=WFS&version=2.0.0&request=GetFeature&typeNames=mojokerto_iig:sekolah&outputFormat=application/json`

---

## 4. Langkah Pengujian Layanan di QGIS Desktop

### Cara Cepat (Membuka Proyek Siap Demo)
1. Pastikan PostgreSQL 19 (port `5434`) dan GeoServer (`geoserver/start_geoserver.bat`) sudah aktif.
2. Buka **QGIS 3.44** lalu buka file proyek **`geoserver/uji_layanan_mojokerto.qgz`**.
3. Seluruh layer WMS, WMTS, dan WFS akan langsung termuat secara dinamis dari GeoServer. Klik kanan pada layer **WFS - Fasilitas Kesehatan (Atribut)** → **Open Attribute Table** untuk memeriksa tabel atribut WFS secara langsung.

### Cara Manual (Menambahkan Layer dari Awal di QGIS)
1. **Menambahkan Layer WMS/WMTS:**
   - Buka menu **Layer → Add Layer → Add WMS/WMTS Layer...**
   - Klik **New**, isi Name: `GeoServer Mojokerto WMS`, URL: `http://localhost:8080/geoserver/mojokerto_iig/wms` (atau untuk WMTS gunakan URL `http://localhost:8080/geoserver/gwc/service/wmts?service=WMTS&version=1.0.0&request=GetCapabilities`).
   - Klik **OK** → **Connect**.
   - Pilih layer `batas_kecamatan`, `jaringan_jalan`, `sekolah`, dan `faskes`, pastikan format `PNG` dan CRS `EPSG:4326`, lalu klik **Add**.
2. **Menambahkan Layer WFS & Uji Atribut:**
   - Buka menu **Layer → Add Layer → Add WFS / OGC API - Features Layer...**
   - Klik **New**, isi Name: `GeoServer Mojokerto WFS`, URL: `http://localhost:8080/geoserver/mojokerto_iig/wfs`.
   - Klik **OK** → **Connect**.
   - Pilih `mojokerto_iig:batas_kecamatan`, `mojokerto_iig:faskes`, dan `mojokerto_iig:sekolah`, lalu klik **Add**.
   - Klik kanan layer `mojokerto_iig:faskes` → **Open Attribute Table** (atau gunakan alat **Identify Features**) untuk memverifikasi atribut (`id`, `nama`, `jenis_faskes`, `operator`, `alamat`, `kecamatan`, `asal_geometri`, `sumber`).

---
