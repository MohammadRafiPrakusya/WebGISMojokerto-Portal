"""
Modul Koneksi dan Query Spasial Dinamis PostgreSQL / PostGIS
untuk Aplikasi WebGIS Infrastruktur Informasi Geospasial Kota Mojokerto.

Seluruh peta, filter, analisis radius, statistik, dan metadata dibaca langsung
dari database PostGIS menggunakan query SQL terparameterisasi melalui SQLAlchemy + psycopg2.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import geopandas as gpd
import pandas as pd
from dotenv import load_dotenv
from shapely import wkb
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine, URL
from sqlalchemy.exc import SQLAlchemyError

ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env")


def _get_setting(key: str, default: str = "") -> str:
    """Baca konfigurasi dari environment (.env) lalu fallback ke Streamlit Secrets (Cloud)."""
    val = os.getenv(key)
    if val is not None and str(val).strip() != "":
        return str(val).strip()
    try:
        import streamlit as st

        if key in st.secrets:
            return str(st.secrets[key]).strip()
        if "postgres" in st.secrets and key in st.secrets["postgres"]:
            return str(st.secrets["postgres"][key]).strip()
    except Exception:
        pass
    return default


def get_db_config() -> dict[str, str]:
    return {
        "database_url": _get_setting("DATABASE_URL", ""),
        "host": _get_setting("PGHOST", "localhost"),
        "port": _get_setting("PGPORT", "5434"),
        "database": _get_setting("PGDATABASE", "iig_mojokerto"),
        "user": _get_setting("PGUSER", "postgres"),
        "password": _get_setting("PGPASSWORD", ""),
        "sslmode": _get_setting("PGSSLMODE", ""),
    }


def get_geoserver_config() -> dict[str, str]:
    return {
        "url": _get_setting("GEOSERVER_URL", "http://localhost:8080/geoserver").rstrip("/"),
        "workspace": _get_setting("GEOSERVER_WORKSPACE", "mojokerto_iig"),
    }


def create_db_engine() -> Engine:
    cfg = get_db_config()
    connect_args: dict[str, Any] = {"connect_timeout": 10}

    db_url = cfg["database_url"]
    if db_url:
        # Normalisasi skema postgres:// -> postgresql+psycopg2:// (umum pada Supabase/Neon)
        if db_url.startswith("postgres://"):
            db_url = "postgresql+psycopg2://" + db_url[len("postgres://"):]
        elif db_url.startswith("postgresql://"):
            db_url = "postgresql+psycopg2://" + db_url[len("postgresql://"):]
        sslmode = cfg["sslmode"] or ("require" if "localhost" not in db_url and "127.0.0.1" not in db_url else "")
        if sslmode and "sslmode=" not in db_url:
            connect_args["sslmode"] = sslmode
        return create_engine(
            db_url,
            pool_pre_ping=True,
            pool_recycle=300,
            connect_args=connect_args,
        )

    is_remote = cfg["host"] not in ("localhost", "127.0.0.1", "")
    sslmode = cfg["sslmode"] or ("require" if is_remote else "")
    if sslmode:
        connect_args["sslmode"] = sslmode

    url_obj = URL.create(
        drivername="postgresql+psycopg2",
        username=cfg["user"],
        password=cfg["password"],
        host=cfg["host"],
        port=int(cfg["port"]) if str(cfg["port"]).isdigit() else 5432,
        database=cfg["database"],
    )
    return create_engine(
        url_obj,
        pool_pre_ping=True,
        pool_recycle=300,
        connect_args=connect_args,
    )


def _read_df(engine: Engine, sql_stmt, params: dict[str, Any] | None = None) -> pd.DataFrame:
    """Jalankan query SQL via SQLAlchemy dan kembalikan DataFrame secara portabel."""
    with engine.connect() as conn:
        res = conn.execute(sql_stmt, params or {})
        cols = list(res.keys())
        rows = res.fetchall()
    return pd.DataFrame(rows, columns=cols)


def _read_gdf(
    engine: Engine,
    sql_stmt,
    params: dict[str, Any] | None = None,
    wkb_col: str = "geom_wkb",
) -> gpd.GeoDataFrame:
    """Jalankan query spasial PostGIS (ST_AsBinary) dan kembalikan GeoDataFrame EPSG:4326."""
    df = _read_df(engine, sql_stmt, params)
    if df.empty:
        cols = [c for c in df.columns if c != wkb_col] + ["geom"]
        return gpd.GeoDataFrame(columns=cols, geometry="geom", crs="EPSG:4326")
    geoms = [wkb.loads(bytes(val)) if val is not None else None for val in df[wkb_col]]
    df = df.drop(columns=[wkb_col])
    return gpd.GeoDataFrame(df, geometry=geoms, crs="EPSG:4326").rename_geometry("geom")


def test_connection(engine: Engine) -> tuple[bool, dict[str, Any]]:
    """Uji koneksi PostgreSQL/PostGIS dan kembalikan info versi serta ringkasan tabel."""
    try:
        with engine.connect() as conn:
            pg_ver = conn.execute(
                text("SELECT current_database(), PostGIS_Lib_Version();")
            ).fetchone()
            counts = conn.execute(
                text(
                    """
                    SELECT
                        (SELECT COUNT(*) FROM batas_kecamatan)  AS n_kec,
                        (SELECT COUNT(*) FROM jaringan_jalan)   AS n_jalan,
                        (SELECT COUNT(*) FROM sekolah)          AS n_sekolah,
                        (SELECT COUNT(*) FROM faskes)           AS n_faskes,
                        (SELECT COUNT(*) FROM metadata_dataset) AS n_meta
                    """
                )
            ).fetchone()
        return True, {
            "database": pg_ver[0],
            "postgis_version": pg_ver[1],
            "counts": {
                "batas_kecamatan": int(counts[0]),
                "jaringan_jalan": int(counts[1]),
                "sekolah": int(counts[2]),
                "faskes": int(counts[3]),
                "metadata_dataset": int(counts[4]),
            },
        }
    except UnicodeDecodeError:
        return False, {
            "error": (
                "Autentikasi atau koneksi PostgreSQL gagal "
                "(periksa PGUSER, PGPASSWORD, PGPORT, dan status layanan PostgreSQL)."
            )
        }
    except SQLAlchemyError as exc:
        return False, {"error": str(exc.__cause__ or exc)}
    except Exception as exc:
        return False, {"error": str(exc)}


def get_filter_options(engine: Engine) -> dict[str, list[str]]:
    """Ambil daftar pilihan filter kecamatan, jenjang sekolah, jenis faskes, dan kelas jalan dari PostGIS."""
    with engine.connect() as conn:
        kec = [
            r[0]
            for r in conn.execute(
                text("SELECT nama_kecamatan FROM batas_kecamatan ORDER BY nama_kecamatan;")
            ).fetchall()
        ]
        jenjang = [
            r[0]
            for r in conn.execute(
                text(
                    """
                    SELECT jenjang FROM sekolah
                    GROUP BY jenjang
                    ORDER BY CASE jenjang
                        WHEN 'SD' THEN 1 WHEN 'SMP' THEN 2
                        WHEN 'SMA' THEN 3 WHEN 'SMK' THEN 4 ELSE 5
                    END;
                    """
                )
            ).fetchall()
        ]
        jenis = [
            r[0]
            for r in conn.execute(
                text(
                    """
                    SELECT jenis_faskes FROM faskes
                    GROUP BY jenis_faskes
                    ORDER BY CASE jenis_faskes
                        WHEN 'Rumah Sakit' THEN 1 WHEN 'Puskesmas' THEN 2
                        WHEN 'Klinik' THEN 3 ELSE 4
                    END;
                    """
                )
            ).fetchall()
        ]
        kelas = [
            r[0]
            for r in conn.execute(
                text(
                    """
                    SELECT kelas_jalan FROM jaringan_jalan
                    GROUP BY kelas_jalan
                    ORDER BY CASE kelas_jalan
                        WHEN 'arteri' THEN 1 WHEN 'kolektor' THEN 2
                        WHEN 'lokal' THEN 3 WHEN 'lingkungan' THEN 4 ELSE 5
                    END;
                    """
                )
            ).fetchall()
        ]
    return {
        "kecamatan": kec,
        "jenjang": jenjang or ["SD", "SMP", "SMA", "SMK"],
        "jenis_faskes": jenis or ["Rumah Sakit", "Puskesmas", "Klinik"],
        "kelas_jalan": kelas or ["arteri", "kolektor", "lokal", "lingkungan"],
    }


def query_batas_kecamatan(engine: Engine, kecamatan: str) -> gpd.GeoDataFrame:
    """Ambil batas kecamatan beserta hitungan fasilitas per kecamatan (ST_Intersects)."""
    where_clause = "WHERE k.nama_kecamatan = :kec" if kecamatan != "Semua Kecamatan" else ""
    sql = text(
        f"""
        SELECT
            k.id,
            k.kode_kecamatan,
            k.nama_kecamatan,
            k.kota,
            k.provinsi,
            ROUND(k.luas_km2::numeric, 2)::float AS luas_km2,
            (SELECT COUNT(*) FROM sekolah s WHERE ST_Intersects(k.geom, s.geom))::int AS total_sekolah_wilayah,
            (SELECT COUNT(*) FROM faskes f  WHERE ST_Intersects(k.geom, f.geom))::int AS total_faskes_wilayah,
            ST_AsBinary(k.geom) AS geom_wkb
        FROM batas_kecamatan k
        {where_clause}
        ORDER BY k.kode_kecamatan;
        """
    )
    params = {"kec": kecamatan} if kecamatan != "Semua Kecamatan" else {}
    return _read_gdf(engine, sql, params)


def query_jaringan_jalan(
    engine: Engine,
    kecamatan: str,
    kelas_jalan: list[str],
) -> gpd.GeoDataFrame:
    """Ambil jaringan jalan dari PostGIS dengan filter kecamatan (ST_Intersects) & kelas jalan."""
    if not kelas_jalan:
        return gpd.GeoDataFrame(
            columns=["id", "nama_jalan", "kelas_jalan", "tipe_highway", "permukaan", "panjang_m", "kecamatan", "geom"],
            geometry="geom",
            crs="EPSG:4326",
        )
    params: dict[str, Any] = {"kelas": list(kelas_jalan)}
    if kecamatan != "Semua Kecamatan":
        sql = text(
            """
            SELECT
                j.id, j.nama_jalan, j.kelas_jalan, j.tipe_highway,
                j.permukaan, ROUND(j.panjang_m::numeric, 1)::float AS panjang_m,
                k.nama_kecamatan AS kecamatan, ST_AsBinary(j.geom) AS geom_wkb
            FROM jaringan_jalan j
            JOIN batas_kecamatan k
              ON ST_Intersects(k.geom, j.geom)
            WHERE k.nama_kecamatan = :kec
              AND j.kelas_jalan = ANY(:kelas)
            ORDER BY j.kelas_jalan, j.id;
            """
        )
        params["kec"] = kecamatan
    else:
        sql = text(
            """
            SELECT
                j.id, j.nama_jalan, j.kelas_jalan, j.tipe_highway,
                j.permukaan, ROUND(j.panjang_m::numeric, 1)::float AS panjang_m,
                j.kecamatan, ST_AsBinary(j.geom) AS geom_wkb
            FROM jaringan_jalan j
            WHERE j.kelas_jalan = ANY(:kelas)
            ORDER BY j.kelas_jalan, j.id;
            """
        )
    return _read_gdf(engine, sql, params)


def query_jalan_summary(engine: Engine, kecamatan: str) -> tuple[int, float]:
    """Hitung jumlah segmen & panjang total (km) jaringan jalan per wilayah secara ringan."""
    if kecamatan != "Semua Kecamatan":
        sql = text(
            """
            SELECT COUNT(*)::int AS cnt, COALESCE(SUM(j.panjang_m), 0)::float / 1000.0 AS total_km
            FROM jaringan_jalan j
            JOIN batas_kecamatan k ON ST_Intersects(k.geom, j.geom)
            WHERE k.nama_kecamatan = :kec;
            """
        )
        df = _read_df(engine, sql, {"kec": kecamatan})
    else:
        sql = text("SELECT COUNT(*)::int AS cnt, COALESCE(SUM(panjang_m), 0)::float / 1000.0 AS total_km FROM jaringan_jalan;")
        df = _read_df(engine, sql)
    if df.empty:
        return 0, 0.0
    return int(df.iloc[0]["cnt"]), float(df.iloc[0]["total_km"])


def query_faskes(
    engine: Engine,
    kecamatan: str,
    jenis_faskes: list[str],
) -> gpd.GeoDataFrame:
    """Ambil fasilitas kesehatan terfilter melalui ST_Intersects dengan batas_kecamatan."""
    if not jenis_faskes:
        return gpd.GeoDataFrame(
            columns=["id", "nama", "jenis_faskes", "operator", "alamat", "kecamatan", "asal_geometri", "latitude", "longitude", "geom"],
            geometry="geom",
            crs="EPSG:4326",
        )
    params: dict[str, Any] = {"jenis": list(jenis_faskes)}
    where_kec = "AND k.nama_kecamatan = :kec" if kecamatan != "Semua Kecamatan" else ""
    if kecamatan != "Semua Kecamatan":
        params["kec"] = kecamatan

    sql = text(
        f"""
        SELECT
            f.id,
            f.nama,
            f.jenis_faskes,
            f.operator,
            f.alamat,
            k.nama_kecamatan AS kecamatan,
            f.asal_geometri,
            ROUND(ST_Y(f.geom)::numeric, 6)::float AS latitude,
            ROUND(ST_X(f.geom)::numeric, 6)::float AS longitude,
            ST_AsBinary(f.geom) AS geom_wkb
        FROM faskes f
        JOIN batas_kecamatan k
          ON ST_Intersects(k.geom, f.geom)
        WHERE f.jenis_faskes = ANY(:jenis)
          {where_kec}
        ORDER BY f.jenis_faskes, f.nama;
        """
    )
    return _read_gdf(engine, sql, params)


def query_faskes_buffers(
    engine: Engine,
    kecamatan: str,
    jenis_faskes: list[str],
    radius_m: int,
) -> gpd.GeoDataFrame:
    """Bangun poligon buffer radius pelayanan faskes langsung di PostGIS (ST_Buffer geography)."""
    if not jenis_faskes or radius_m <= 0:
        return gpd.GeoDataFrame(
            columns=["id", "nama", "jenis_faskes", "kecamatan", "radius_m", "geom"],
            geometry="geom",
            crs="EPSG:4326",
        )
    params: dict[str, Any] = {"jenis": list(jenis_faskes), "radius_m": float(radius_m)}
    where_kec = "AND k.nama_kecamatan = :kec" if kecamatan != "Semua Kecamatan" else ""
    if kecamatan != "Semua Kecamatan":
        params["kec"] = kecamatan

    sql = text(
        f"""
        SELECT
            f.id,
            f.nama,
            f.jenis_faskes,
            k.nama_kecamatan AS kecamatan,
            CAST(:radius_m AS INTEGER) AS radius_m,
            ST_AsBinary(ST_Buffer(f.geom::geography, :radius_m)::geometry) AS geom_wkb
        FROM faskes f
        JOIN batas_kecamatan k
          ON ST_Intersects(k.geom, f.geom)
        WHERE f.jenis_faskes = ANY(:jenis)
          {where_kec}
        ORDER BY f.id;
        """
    )
    return _read_gdf(engine, sql, params)


def query_sekolah_with_service_status(
    engine: Engine,
    kecamatan: str,
    jenjang: list[str],
    jenis_faskes: list[str],
    radius_m: int,
) -> gpd.GeoDataFrame:
    """
    Ambil sekolah terfilter (ST_Intersects) sekaligus evaluasi status cakupan
    radius pelayanan fasilitas kesehatan aktif menggunakan ST_DWithin & ST_Distance.
    """
    if not jenjang:
        return gpd.GeoDataFrame(
            columns=[
                "id", "nama", "jenjang", "status_sekolah", "alamat", "kecamatan",
                "asal_geometri", "latitude", "longitude", "dalam_radius_faskes",
                "faskes_terdekat", "jenis_faskes_terdekat", "jarak_faskes_m", "geom",
            ],
            geometry="geom",
            crs="EPSG:4326",
        )

    params: dict[str, Any] = {
        "jenjang": list(jenjang),
        "jenis_faskes": list(jenis_faskes) if jenis_faskes else ["__NONE__"],
        "radius_m": float(radius_m),
    }
    where_kec_s = "AND k.nama_kecamatan = :kec" if kecamatan != "Semua Kecamatan" else ""
    where_kec_f = "AND kf.nama_kecamatan = :kec" if kecamatan != "Semua Kecamatan" else ""
    if kecamatan != "Semua Kecamatan":
        params["kec"] = kecamatan

    sql = text(
        f"""
        WITH active_faskes AS (
            SELECT f.id, f.nama, f.jenis_faskes, f.geom
            FROM faskes f
            JOIN batas_kecamatan kf ON ST_Intersects(kf.geom, f.geom)
            WHERE f.jenis_faskes = ANY(:jenis_faskes)
              {where_kec_f}
        )
        SELECT
            s.id,
            s.nama,
            s.jenjang,
            s.status_sekolah,
            s.alamat,
            k.nama_kecamatan AS kecamatan,
            s.asal_geometri,
            ROUND(ST_Y(s.geom)::numeric, 6)::float AS latitude,
            ROUND(ST_X(s.geom)::numeric, 6)::float AS longitude,
            EXISTS (
                SELECT 1
                FROM active_faskes af
                WHERE ST_DWithin(s.geom::geography, af.geom::geography, :radius_m)
            ) AS dalam_radius_faskes,
            COALESCE(nearest.nama, '-') AS faskes_terdekat,
            COALESCE(nearest.jenis_faskes, '-') AS jenis_faskes_terdekat,
            nearest.jarak_m::float AS jarak_faskes_m,
            ST_AsBinary(s.geom) AS geom_wkb
        FROM sekolah s
        JOIN batas_kecamatan k
          ON ST_Intersects(k.geom, s.geom)
        LEFT JOIN LATERAL (
            SELECT
                af.nama,
                af.jenis_faskes,
                ROUND(ST_Distance(s.geom::geography, af.geom::geography)::numeric, 1) AS jarak_m
            FROM active_faskes af
            ORDER BY s.geom <-> af.geom
            LIMIT 1
        ) nearest ON TRUE
        WHERE s.jenjang = ANY(:jenjang)
          {where_kec_s}
        ORDER BY s.kecamatan, s.jenjang, s.nama;
        """
    )
    return _read_gdf(engine, sql, params)


def query_summary_per_kecamatan(
    engine: Engine,
    kecamatan: str,
    jenjang: list[str],
    jenis_faskes: list[str],
    radius_m: int,
) -> pd.DataFrame:
    """Query agregasi dinamis COUNT + ST_Intersects + ST_DWithin per kecamatan."""
    params: dict[str, Any] = {
        "jenjang": list(jenjang) if jenjang else ["__NONE__"],
        "jenis_faskes": list(jenis_faskes) if jenis_faskes else ["__NONE__"],
        "radius_m": float(radius_m),
    }
    where_kec = "WHERE k.nama_kecamatan = :kec" if kecamatan != "Semua Kecamatan" else ""
    where_kec_f = "AND kf.nama_kecamatan = :kec" if kecamatan != "Semua Kecamatan" else ""
    if kecamatan != "Semua Kecamatan":
        params["kec"] = kecamatan

    sql = text(
        f"""
        WITH active_faskes AS (
            SELECT f.id, f.jenis_faskes, f.geom
            FROM faskes f
            JOIN batas_kecamatan kf ON ST_Intersects(kf.geom, f.geom)
            WHERE f.jenis_faskes = ANY(:jenis_faskes)
              {where_kec_f}
        ),
        sk AS (
            SELECT
                k.id AS kec_id,
                COUNT(DISTINCT s.id)::int AS total_sekolah,
                COUNT(DISTINCT s.id) FILTER (WHERE s.jenjang = 'SD')::int  AS sd,
                COUNT(DISTINCT s.id) FILTER (WHERE s.jenjang = 'SMP')::int AS smp,
                COUNT(DISTINCT s.id) FILTER (WHERE s.jenjang = 'SMA')::int AS sma,
                COUNT(DISTINCT s.id) FILTER (WHERE s.jenjang = 'SMK')::int AS smk,
                COUNT(DISTINCT s.id) FILTER (
                    WHERE EXISTS (
                        SELECT 1 FROM active_faskes af
                        WHERE ST_DWithin(s.geom::geography, af.geom::geography, :radius_m)
                    )
                )::int AS sekolah_dalam_radius
            FROM batas_kecamatan k
            LEFT JOIN sekolah s
              ON ST_Intersects(k.geom, s.geom) AND s.jenjang = ANY(:jenjang)
            GROUP BY k.id
        ),
        fk AS (
            SELECT
                k.id AS kec_id,
                COUNT(DISTINCT f.id)::int AS total_faskes,
                COUNT(DISTINCT f.id) FILTER (WHERE f.jenis_faskes = 'Rumah Sakit')::int AS rs,
                COUNT(DISTINCT f.id) FILTER (WHERE f.jenis_faskes = 'Puskesmas')::int   AS puskesmas,
                COUNT(DISTINCT f.id) FILTER (WHERE f.jenis_faskes = 'Klinik')::int      AS klinik
            FROM batas_kecamatan k
            LEFT JOIN active_faskes f
              ON ST_Intersects(k.geom, f.geom)
            GROUP BY k.id
        )
        SELECT
            k.kode_kecamatan,
            k.nama_kecamatan,
            ROUND(k.luas_km2::numeric, 2)::float AS luas_km2,
            sk.total_sekolah,
            sk.sd, sk.smp, sk.sma, sk.smk,
            fk.total_faskes,
            fk.rs, fk.puskesmas, fk.klinik,
            sk.sekolah_dalam_radius,
            ROUND(100.0 * sk.sekolah_dalam_radius / NULLIF(sk.total_sekolah, 0), 1)::float
                AS persen_terlayani,
            ROUND(((sk.total_sekolah + fk.total_faskes) / NULLIF(k.luas_km2, 0))::numeric, 2)::float
                AS kepadatan_per_km2
        FROM batas_kecamatan k
        JOIN sk ON sk.kec_id = k.id
        JOIN fk ON fk.kec_id = k.id
        {where_kec}
        ORDER BY (sk.total_sekolah + fk.total_faskes) DESC, k.nama_kecamatan;
        """
    )
    return _read_df(engine, sql, params)


def query_road_connectivity(
    engine: Engine,
    kecamatan: str,
    jenis_faskes: list[str],
) -> pd.DataFrame:
    """Query jarak setiap faskes aktif ke segmen jaringan jalan terdekat (PostGIS KNN <->)."""
    if not jenis_faskes:
        return pd.DataFrame()
    params: dict[str, Any] = {"jenis": list(jenis_faskes)}
    where_kec = "AND k.nama_kecamatan = :kec" if kecamatan != "Semua Kecamatan" else ""
    if kecamatan != "Semua Kecamatan":
        params["kec"] = kecamatan

    sql = text(
        f"""
        SELECT
            f.nama AS nama_faskes,
            f.jenis_faskes,
            k.nama_kecamatan AS kecamatan,
            j.nama_jalan AS jalan_terdekat,
            j.kelas_jalan,
            ROUND(ST_Distance(f.geom::geography, j.geom::geography)::numeric, 1)::float AS jarak_ke_jalan_m
        FROM faskes f
        JOIN batas_kecamatan k ON ST_Intersects(k.geom, f.geom)
        CROSS JOIN LATERAL (
            SELECT jj.nama_jalan, jj.kelas_jalan, jj.geom
            FROM jaringan_jalan jj
            ORDER BY f.geom <-> jj.geom
            LIMIT 1
        ) j
        WHERE f.jenis_faskes = ANY(:jenis)
          {where_kec}
        ORDER BY jarak_ke_jalan_m ASC, f.nama;
        """
    )
    return _read_df(engine, sql, params)


def query_metadata_dataset(engine: Engine) -> pd.DataFrame:
    """Baca tabel nonspasial metadata_dataset secara langsung dari PostGIS."""
    sql = text(
        """
        SELECT
            id,
            nama_dataset,
            nama_tabel,
            sumber_produsen,
            tahun_pengambilan,
            crs,
            tipe_geometri,
            kualitas_batasan,
            lisensi,
            jumlah_fitur,
            url_sumber
        FROM metadata_dataset
        ORDER BY id;
        """
    )
    return _read_df(engine, sql)
