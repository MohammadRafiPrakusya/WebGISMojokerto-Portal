-- =============================================================================
-- Skema Database PostgreSQL / PostGIS - Proyek WebGIS IIG Kota Mojokerto
-- Database : iig_mojokerto
-- Wilayah  : Kota Mojokerto (Kecamatan Magersari, Kranggan, Prajurit Kulon)
-- CRS      : EPSG:4326 (WGS 84)
-- =============================================================================

-- 1. Aktifkan ekstensi spasial PostGIS
CREATE EXTENSION IF NOT EXISTS postgis;

-- 2. Bersihkan tabel lama agar skrip bersifat idempoten saat dijalankan ulang
DROP TABLE IF EXISTS faskes CASCADE;
DROP TABLE IF EXISTS sekolah CASCADE;
DROP TABLE IF EXISTS jaringan_jalan CASCADE;
DROP TABLE IF EXISTS batas_kecamatan CASCADE;
DROP TABLE IF EXISTS metadata_dataset CASCADE;

-- =============================================================================
-- 3. Tabel Spasial Utama 1: batas_kecamatan (Poligon)
-- =============================================================================
CREATE TABLE batas_kecamatan (
    id              SERIAL PRIMARY KEY,
    kode_kecamatan  VARCHAR(20) NOT NULL UNIQUE,
    nama_kecamatan  VARCHAR(100) NOT NULL UNIQUE,
    kota            VARCHAR(100) NOT NULL,
    provinsi        VARCHAR(100) NOT NULL,
    luas_km2        NUMERIC(10, 4) NOT NULL CHECK (luas_km2 > 0),
    sumber          VARCHAR(150) NOT NULL,
    geom            geometry(MultiPolygon, 4326) NOT NULL,
    CONSTRAINT chk_batas_kecamatan_valid CHECK (ST_IsValid(geom))
);

CREATE INDEX idx_batas_kecamatan_geom
    ON batas_kecamatan USING GIST (geom);

COMMENT ON TABLE batas_kecamatan IS
    'Batas administrasi tiga kecamatan di Kota Mojokerto (BIG Geoservices RBI, EPSG:4326).';

-- =============================================================================
-- 4. Tabel Spasial Utama 2: jaringan_jalan (Garis)
-- =============================================================================
CREATE TABLE jaringan_jalan (
    id              SERIAL PRIMARY KEY,
    osm_id          BIGINT,
    nama_jalan      VARCHAR(200) NOT NULL,
    kelas_jalan     VARCHAR(50) NOT NULL
                    CHECK (kelas_jalan IN ('arteri', 'kolektor', 'lokal', 'lingkungan', 'lainnya')),
    tipe_highway    VARCHAR(50) NOT NULL,
    permukaan       VARCHAR(50) NOT NULL DEFAULT 'tidak_diketahui',
    satu_arah       VARCHAR(15) NOT NULL DEFAULT 'no',
    panjang_m       NUMERIC(12, 2) NOT NULL CHECK (panjang_m >= 0),
    kecamatan_id    INTEGER REFERENCES batas_kecamatan(id)
                    ON UPDATE CASCADE ON DELETE RESTRICT,
    kecamatan       VARCHAR(100) NOT NULL,
    sumber          VARCHAR(150) NOT NULL,
    geom            geometry(LineString, 4326) NOT NULL,
    CONSTRAINT chk_jaringan_jalan_valid CHECK (ST_IsValid(geom))
);

CREATE INDEX idx_jaringan_jalan_geom
    ON jaringan_jalan USING GIST (geom);
CREATE INDEX idx_jaringan_jalan_kecamatan_id
    ON jaringan_jalan (kecamatan_id);
CREATE INDEX idx_jaringan_jalan_kelas
    ON jaringan_jalan (kelas_jalan);

COMMENT ON TABLE jaringan_jalan IS
    'Jaringan jalan Kota Mojokerto bersumber dari OpenStreetMap yang dipotong ke wilayah studi (EPSG:4326).';

-- =============================================================================
-- 5. Tabel Spasial Utama 3: sekolah (Titik)
-- =============================================================================
CREATE TABLE sekolah (
    id              SERIAL PRIMARY KEY,
    osm_id          BIGINT,
    nama            VARCHAR(200) NOT NULL,
    jenjang         VARCHAR(20) NOT NULL
                    CHECK (jenjang IN ('SD', 'SMP', 'SMA', 'SMK')),
    status_sekolah  VARCHAR(30) NOT NULL DEFAULT 'Tidak Diketahui',
    alamat          TEXT NOT NULL DEFAULT '-',
    kecamatan_id    INTEGER NOT NULL REFERENCES batas_kecamatan(id)
                    ON UPDATE CASCADE ON DELETE RESTRICT,
    kecamatan       VARCHAR(100) NOT NULL,
    asal_geometri   VARCHAR(30) NOT NULL DEFAULT 'node',
    sumber          VARCHAR(150) NOT NULL,
    geom            geometry(Point, 4326) NOT NULL,
    CONSTRAINT chk_sekolah_valid CHECK (ST_IsValid(geom))
);

CREATE INDEX idx_sekolah_geom
    ON sekolah USING GIST (geom);
CREATE INDEX idx_sekolah_kecamatan_id
    ON sekolah (kecamatan_id);
CREATE INDEX idx_sekolah_jenjang
    ON sekolah (jenjang);

COMMENT ON TABLE sekolah IS
    'Lokasi sekolah jenjang SD/SMP/SMA/SMK di Kota Mojokerto (OpenStreetMap, EPSG:4326).';

-- =============================================================================
-- 6. Tabel Spasial Utama 4: faskes (Titik)
-- =============================================================================
CREATE TABLE faskes (
    id              SERIAL PRIMARY KEY,
    osm_id          BIGINT,
    nama            VARCHAR(200) NOT NULL,
    jenis_faskes    VARCHAR(40) NOT NULL
                    CHECK (jenis_faskes IN ('Rumah Sakit', 'Puskesmas', 'Klinik')),
    operator        VARCHAR(150) NOT NULL DEFAULT '-',
    alamat          TEXT NOT NULL DEFAULT '-',
    kecamatan_id    INTEGER NOT NULL REFERENCES batas_kecamatan(id)
                    ON UPDATE CASCADE ON DELETE RESTRICT,
    kecamatan       VARCHAR(100) NOT NULL,
    asal_geometri   VARCHAR(30) NOT NULL DEFAULT 'node',
    sumber          VARCHAR(150) NOT NULL,
    geom            geometry(Point, 4326) NOT NULL,
    CONSTRAINT chk_faskes_valid CHECK (ST_IsValid(geom))
);

CREATE INDEX idx_faskes_geom
    ON faskes USING GIST (geom);
CREATE INDEX idx_faskes_kecamatan_id
    ON faskes (kecamatan_id);
CREATE INDEX idx_faskes_jenis
    ON faskes (jenis_faskes);

COMMENT ON TABLE faskes IS
    'Lokasi fasilitas kesehatan (Rumah Sakit, Puskesmas, Klinik) di Kota Mojokerto (OpenStreetMap, EPSG:4326).';

-- =============================================================================
-- 7. Tabel Nonspasial: metadata_dataset
-- =============================================================================
CREATE TABLE metadata_dataset (
    id                  SERIAL PRIMARY KEY,
    nama_dataset        VARCHAR(200) NOT NULL,
    nama_tabel          VARCHAR(100) NOT NULL UNIQUE,
    sumber_produsen     TEXT NOT NULL,
    tahun_pengambilan   VARCHAR(100) NOT NULL,
    crs                 VARCHAR(50) NOT NULL,
    tipe_geometri       VARCHAR(50) NOT NULL,
    kualitas_batasan    TEXT NOT NULL,
    lisensi             TEXT NOT NULL,
    jumlah_fitur        INTEGER NOT NULL DEFAULT 0 CHECK (jumlah_fitur >= 0),
    url_sumber          TEXT NOT NULL DEFAULT '-',
    dibuat_pada         TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

COMMENT ON TABLE metadata_dataset IS
    'Katalog metadata tujuh elemen wajib seluruh dataset spasial yang dibaca langsung oleh aplikasi WebGIS.';
