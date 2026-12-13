-- =============================================================================
-- Kumpulan Query Spasial PostgreSQL / PostGIS - Proyek WebGIS IIG Kota Mojokerto
-- Database : iig_mojokerto
-- Wilayah  : Kota Mojokerto (Magersari, Kranggan, Prajurit Kulon)
-- =============================================================================

-- =============================================================================
-- QUERY 1: Perhitungan Jumlah Fasilitas (Sekolah & Faskes) per Kecamatan
--          menggunakan agregasi COUNT dan operator spasial ST_Intersects
-- =============================================================================
WITH sekolah_per_kec AS (
    SELECT
        k.id AS kecamatan_id,
        COUNT(s.id) AS total_sekolah,
        COUNT(s.id) FILTER (WHERE s.jenjang = 'SD')  AS jumlah_sd,
        COUNT(s.id) FILTER (WHERE s.jenjang = 'SMP') AS jumlah_smp,
        COUNT(s.id) FILTER (WHERE s.jenjang = 'SMA') AS jumlah_sma,
        COUNT(s.id) FILTER (WHERE s.jenjang = 'SMK') AS jumlah_smk
    FROM batas_kecamatan k
    LEFT JOIN sekolah s
        ON ST_Intersects(k.geom, s.geom)
    GROUP BY k.id
),
faskes_per_kec AS (
    SELECT
        k.id AS kecamatan_id,
        COUNT(f.id) AS total_faskes,
        COUNT(f.id) FILTER (WHERE f.jenis_faskes = 'Rumah Sakit') AS jumlah_rs,
        COUNT(f.id) FILTER (WHERE f.jenis_faskes = 'Puskesmas')   AS jumlah_puskesmas,
        COUNT(f.id) FILTER (WHERE f.jenis_faskes = 'Klinik')      AS jumlah_klinik
    FROM batas_kecamatan k
    LEFT JOIN faskes f
        ON ST_Intersects(k.geom, f.geom)
    GROUP BY k.id
)
SELECT
    k.kode_kecamatan,
    k.nama_kecamatan,
    ROUND(k.luas_km2::numeric, 2) AS luas_km2,
    sp.total_sekolah,
    sp.jumlah_sd,
    sp.jumlah_smp,
    sp.jumlah_sma,
    sp.jumlah_smk,
    fp.total_faskes,
    fp.jumlah_rs,
    fp.jumlah_puskesmas,
    fp.jumlah_klinik,
    (sp.total_sekolah + fp.total_faskes) AS total_fasilitas_publik,
    ROUND(((sp.total_sekolah + fp.total_faskes) / NULLIF(k.luas_km2, 0))::numeric, 2)
        AS kepadatan_fasilitas_per_km2
FROM batas_kecamatan k
JOIN sekolah_per_kec sp ON sp.kecamatan_id = k.id
JOIN faskes_per_kec fp  ON fp.kecamatan_id = k.id
ORDER BY total_fasilitas_publik DESC, k.nama_kecamatan ASC;

-- =============================================================================
-- QUERY 2: Filter Fasilitas (Sekolah & Faskes) Berdasarkan Kecamatan Tertentu
--          menggunakan ST_Intersects terhadap poligon batas_kecamatan
--          (Contoh demonstrasi: Kecamatan 'Magersari')
-- =============================================================================
SELECT
    'Sekolah' AS tipe_fasilitas,
    s.id,
    s.nama,
    s.jenjang AS kategori,
    s.alamat,
    k.nama_kecamatan,
    ROUND(ST_Y(s.geom)::numeric, 6) AS latitude,
    ROUND(ST_X(s.geom)::numeric, 6) AS longitude
FROM sekolah s
JOIN batas_kecamatan k
    ON ST_Intersects(k.geom, s.geom)
WHERE k.nama_kecamatan = 'Magersari'

UNION ALL

SELECT
    'Fasilitas Kesehatan' AS tipe_fasilitas,
    f.id,
    f.nama,
    f.jenis_faskes AS kategori,
    f.alamat,
    k.nama_kecamatan,
    ROUND(ST_Y(f.geom)::numeric, 6) AS latitude,
    ROUND(ST_X(f.geom)::numeric, 6) AS longitude
FROM faskes f
JOIN batas_kecamatan k
    ON ST_Intersects(k.geom, f.geom)
WHERE k.nama_kecamatan = 'Magersari'

ORDER BY tipe_fasilitas, kategori, nama;

-- =============================================================================
-- QUERY 3A: Analisis Radius Pelayanan Fasilitas Kesehatan (ST_DWithin 1000 m)
--           Daftar pasangan sekolah yang berada dalam radius 1000 meter dari
--           fasilitas kesehatan beserta jarak geodesik akurat (meter)
-- =============================================================================
SELECT
    s.id AS sekolah_id,
    s.nama AS nama_sekolah,
    s.jenjang,
    s.kecamatan AS kecamatan_sekolah,
    f.id AS faskes_id,
    f.nama AS nama_faskes,
    f.jenis_faskes,
    ROUND(ST_Distance(s.geom::geography, f.geom::geography)::numeric, 1) AS jarak_meter
FROM sekolah s
JOIN faskes f
    ON ST_DWithin(s.geom::geography, f.geom::geography, 1000)
ORDER BY s.kecamatan, s.nama, jarak_meter ASC;

-- =============================================================================
-- QUERY 3B: Ringkasan Cakupan Sekolah dalam Radius 1000 m dari Faskes per Kecamatan
--           menggunakan ST_DWithin pada tipe geography (meter)
-- =============================================================================
SELECT
    k.nama_kecamatan,
    COUNT(DISTINCT s.id) AS total_sekolah,
    COUNT(DISTINCT CASE
        WHEN EXISTS (
            SELECT 1
            FROM faskes f
            WHERE ST_DWithin(s.geom::geography, f.geom::geography, 1000)
        )
        THEN s.id
    END) AS sekolah_dalam_radius_1000m,
    ROUND(
        100.0 * COUNT(DISTINCT CASE
            WHEN EXISTS (
                SELECT 1
                FROM faskes f
                WHERE ST_DWithin(s.geom::geography, f.geom::geography, 1000)
            )
            THEN s.id
        END) / NULLIF(COUNT(DISTINCT s.id), 0),
        1
    ) AS persentase_terlayani
FROM batas_kecamatan k
LEFT JOIN sekolah s
    ON ST_Intersects(k.geom, s.geom)
GROUP BY k.nama_kecamatan
ORDER BY persentase_terlayani DESC NULLS LAST, k.nama_kecamatan;

-- =============================================================================
-- QUERY 4 (Bonus - Slide Tema A): Analisis Konektivitas Fasilitas Kesehatan
--          terhadap Jaringan Jalan Terdekat (KNN operator <-> + ST_Distance)
-- =============================================================================
SELECT
    f.id AS faskes_id,
    f.nama AS nama_faskes,
    f.jenis_faskes,
    f.kecamatan,
    j.nama_jalan AS jalan_terdekat,
    j.kelas_jalan,
    ROUND(ST_Distance(f.geom::geography, j.geom::geography)::numeric, 1) AS jarak_ke_jalan_m
FROM faskes f
CROSS JOIN LATERAL (
    SELECT
        jj.nama_jalan,
        jj.kelas_jalan,
        jj.geom
    FROM jaringan_jalan jj
    ORDER BY f.geom <-> jj.geom
    LIMIT 1
) j
ORDER BY jarak_ke_jalan_m ASC, f.nama;
