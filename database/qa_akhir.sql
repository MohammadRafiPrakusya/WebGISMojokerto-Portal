-- =============================================================================
-- Quality Assurance Akhir (qa_akhir.sql) - Proyek WebGIS IIG Kota Mojokerto
-- Database : iig_mojokerto (PostgreSQL + PostGIS)
-- Tujuan   : Verifikasi otomatis versi DB, jumlah baris, SRID 4326, tipe
--            geometri, validitas geometri, PK/FK/CHECK, GiST Index, integritas
--            relasi spasial, dan kelengkapan 7 elemen metadata.
-- =============================================================================

-- 1. Identitas Database & Versi PostgreSQL / PostGIS
SELECT
    current_database() AS database_aktif,
    current_user AS pengguna_db,
    split_part(version(), ' on ', 1) AS versi_postgresql,
    PostGIS_Lib_Version() AS versi_postgis;

-- 2. Audit Kualitas Geometri, SRID, dan Jumlah Fitur 4 Tabel Spasial + Metadata
SELECT
    'batas_kecamatan' AS nama_tabel,
    COUNT(*) AS jumlah_baris,
    COALESCE(STRING_AGG(DISTINCT GeometryType(geom), ', '), '-') AS tipe_geometri,
    COALESCE(MIN(ST_SRID(geom)), 0) AS srid_min,
    COALESCE(MAX(ST_SRID(geom)), 0) AS srid_max,
    COUNT(*) FILTER (WHERE geom IS NULL) AS geom_null,
    COUNT(*) FILTER (WHERE ST_IsEmpty(geom)) AS geom_kosong,
    COUNT(*) FILTER (WHERE NOT ST_IsValid(geom)) AS geom_tidak_valid
FROM batas_kecamatan
UNION ALL
SELECT
    'jaringan_jalan',
    COUNT(*),
    COALESCE(STRING_AGG(DISTINCT GeometryType(geom), ', '), '-'),
    COALESCE(MIN(ST_SRID(geom)), 0),
    COALESCE(MAX(ST_SRID(geom)), 0),
    COUNT(*) FILTER (WHERE geom IS NULL),
    COUNT(*) FILTER (WHERE ST_IsEmpty(geom)),
    COUNT(*) FILTER (WHERE NOT ST_IsValid(geom))
FROM jaringan_jalan
UNION ALL
SELECT
    'sekolah',
    COUNT(*),
    COALESCE(STRING_AGG(DISTINCT GeometryType(geom), ', '), '-'),
    COALESCE(MIN(ST_SRID(geom)), 0),
    COALESCE(MAX(ST_SRID(geom)), 0),
    COUNT(*) FILTER (WHERE geom IS NULL),
    COUNT(*) FILTER (WHERE ST_IsEmpty(geom)),
    COUNT(*) FILTER (WHERE NOT ST_IsValid(geom))
FROM sekolah
UNION ALL
SELECT
    'faskes',
    COUNT(*),
    COALESCE(STRING_AGG(DISTINCT GeometryType(geom), ', '), '-'),
    COALESCE(MIN(ST_SRID(geom)), 0),
    COALESCE(MAX(ST_SRID(geom)), 0),
    COUNT(*) FILTER (WHERE geom IS NULL),
    COUNT(*) FILTER (WHERE ST_IsEmpty(geom)),
    COUNT(*) FILTER (WHERE NOT ST_IsValid(geom))
FROM faskes
UNION ALL
SELECT
    'metadata_dataset',
    COUNT(*),
    'NONSPASIAL',
    0,
    0,
    0,
    0,
    0
FROM metadata_dataset
ORDER BY nama_tabel;

-- 3. Audit Constraint (PRIMARY KEY, FOREIGN KEY, CHECK, UNIQUE)
SELECT
    tc.table_name AS nama_tabel,
    tc.constraint_type AS tipe_constraint,
    tc.constraint_name AS nama_constraint
FROM information_schema.table_constraints tc
WHERE tc.table_schema = 'public'
  AND tc.table_name IN ('batas_kecamatan', 'jaringan_jalan', 'sekolah', 'faskes', 'metadata_dataset')
  AND tc.constraint_type IN ('PRIMARY KEY', 'FOREIGN KEY', 'CHECK', 'UNIQUE')
ORDER BY tc.table_name, tc.constraint_type, tc.constraint_name;

-- 4. Audit Indeks Spasial GiST dan Indeks Pendukung
SELECT
    tablename AS nama_tabel,
    indexname AS nama_indeks,
    CASE WHEN indexdef ILIKE '%USING gist%' THEN 'GiST' ELSE 'B-Tree' END AS metode_indeks
FROM pg_indexes
WHERE schemaname = 'public'
  AND tablename IN ('batas_kecamatan', 'jaringan_jalan', 'sekolah', 'faskes', 'metadata_dataset')
ORDER BY tablename, indexname;

-- 5. Audit Integritas Spasial FK Kecamatan vs ST_Intersects & Kelengkapan Metadata
SELECT
    'sekolah_tanpa_kecamatan_id' AS pemeriksaan,
    COUNT(*) AS jumlah_temuan,
    CASE WHEN COUNT(*) = 0 THEN 'LULUS' ELSE 'GAGAL' END AS status
FROM sekolah WHERE kecamatan_id IS NULL
UNION ALL
SELECT
    'sekolah_di_luar_poligon_kecamatan',
    COUNT(*),
    CASE WHEN COUNT(*) = 0 THEN 'LULUS' ELSE 'GAGAL' END
FROM sekolah s
JOIN batas_kecamatan k ON k.id = s.kecamatan_id
WHERE NOT ST_Intersects(k.geom, s.geom)
UNION ALL
SELECT
    'faskes_tanpa_kecamatan_id',
    COUNT(*),
    CASE WHEN COUNT(*) = 0 THEN 'LULUS' ELSE 'GAGAL' END
FROM faskes WHERE kecamatan_id IS NULL
UNION ALL
SELECT
    'faskes_di_luar_poligon_kecamatan',
    COUNT(*),
    CASE WHEN COUNT(*) = 0 THEN 'LULUS' ELSE 'GAGAL' END
FROM faskes f
JOIN batas_kecamatan k ON k.id = f.kecamatan_id
WHERE NOT ST_Intersects(k.geom, f.geom)
UNION ALL
SELECT
    'metadata_7_elemen_tidak_lengkap',
    COUNT(*),
    CASE WHEN COUNT(*) = 0 THEN 'LULUS' ELSE 'GAGAL' END
FROM metadata_dataset
WHERE COALESCE(TRIM(nama_dataset), '') = ''
   OR COALESCE(TRIM(sumber_produsen), '') = ''
   OR COALESCE(TRIM(tahun_pengambilan), '') = ''
   OR COALESCE(TRIM(crs), '') = ''
   OR COALESCE(TRIM(tipe_geometri), '') = ''
   OR COALESCE(TRIM(kualitas_batasan), '') = ''
   OR COALESCE(TRIM(lisensi), '') = '';
