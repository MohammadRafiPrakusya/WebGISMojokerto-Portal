"""
Skrip Pembuatan Database PostgreSQL/PostGIS, Impor Data Spasial & Metadata,
serta Validasi Skema, Indeks GiST, Geometri, dan Query Spasial.
"""

from __future__ import annotations

import csv
import json
import os
from pathlib import Path

import geopandas as gpd
import pandas as pd
import psycopg2
from psycopg2 import sql
from psycopg2.extras import execute_values
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
PROCESSED_DIR = ROOT_DIR / "data" / "processed"
DATA_DIR = ROOT_DIR / "data"
DB_DIR = ROOT_DIR / "database"

load_dotenv(ROOT_DIR / ".env")

PGHOST = os.getenv("PGHOST", "localhost")
PGPORT = int(os.getenv("PGPORT", "5434"))
PGDATABASE = os.getenv("PGDATABASE", "iig_mojokerto")
PGUSER = os.getenv("PGUSER", "postgres")
PGPASSWORD = os.getenv("PGPASSWORD", "")


def ensure_database_exists() -> None:
    """Buat database iig_mojokerto apabila belum tersedia."""
    conn = psycopg2.connect(
        host=PGHOST,
        port=PGPORT,
        dbname="postgres",
        user=PGUSER,
        password=PGPASSWORD,
    )
    conn.autocommit = True
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (PGDATABASE,))
            exists = cur.fetchone() is not None
            if not exists:
                cur.execute(
                    sql.SQL("CREATE DATABASE {} WITH ENCODING 'UTF8'").format(
                        sql.Identifier(PGDATABASE)
                    )
                )
                print(f"[OK] Database '{PGDATABASE}' berhasil dibuat.")
            else:
                print(f"[OK] Database '{PGDATABASE}' sudah tersedia.")
    finally:
        conn.close()


def execute_schema_sql(conn) -> None:
    """Jalankan database/create_tables.sql."""
    ddl_path = DB_DIR / "create_tables.sql"
    ddl_sql = ddl_path.read_text(encoding="utf-8")
    with conn.cursor() as cur:
        cur.execute(ddl_sql)
    conn.commit()
    print(f"[OK] Skema dari {ddl_path.name} berhasil dijalankan.")


def import_datasets(conn) -> None:
    """Impor 4 dataset spasial GeoJSON + metadata.csv ke PostGIS."""
    batas = gpd.read_file(PROCESSED_DIR / "batas_kecamatan.geojson").to_crs("EPSG:4326")
    jalan = gpd.read_file(PROCESSED_DIR / "jaringan_jalan.geojson").to_crs("EPSG:4326")
    sekolah = gpd.read_file(PROCESSED_DIR / "sekolah.geojson").to_crs("EPSG:4326")
    faskes = gpd.read_file(PROCESSED_DIR / "faskes.geojson").to_crs("EPSG:4326")

    with conn.cursor() as cur:
        # 1. batas_kecamatan
        batas_rows = [
            (
                row["kode_kecamatan"],
                row["nama_kecamatan"],
                row["kota"],
                row["provinsi"],
                float(row["luas_km2"]),
                row["sumber"],
                row.geometry.wkt,
            )
            for _, row in batas.iterrows()
        ]
        execute_values(
            cur,
            """
            INSERT INTO batas_kecamatan
                (kode_kecamatan, nama_kecamatan, kota, provinsi, luas_km2, sumber, geom)
            VALUES %s
            """,
            batas_rows,
            template="(%s, %s, %s, %s, %s, %s, ST_Multi(ST_Force2D(ST_GeomFromText(%s, 4326))))",
        )
        cur.execute("SELECT nama_kecamatan, id FROM batas_kecamatan")
        kec_map = dict(cur.fetchall())
        print(f"[OK] batas_kecamatan: {len(batas_rows)} baris diimpor -> {kec_map}")

        # 2. jaringan_jalan
        jalan_rows = [
            (
                int(row["osm_id"]) if pd.notna(row["osm_id"]) else None,
                str(row["nama_jalan"]),
                str(row["kelas_jalan"]),
                str(row["tipe_highway"]),
                str(row["permukaan"]),
                str(row["satu_arah"]),
                float(row["panjang_m"]),
                kec_map.get(str(row["kecamatan"])),
                str(row["kecamatan"]),
                str(row["sumber"]),
                row.geometry.wkt,
            )
            for _, row in jalan.iterrows()
        ]
        execute_values(
            cur,
            """
            INSERT INTO jaringan_jalan
                (osm_id, nama_jalan, kelas_jalan, tipe_highway, permukaan, satu_arah,
                 panjang_m, kecamatan_id, kecamatan, sumber, geom)
            VALUES %s
            """,
            jalan_rows,
            template="(%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, ST_Force2D(ST_GeomFromText(%s, 4326)))",
            page_size=500,
        )
        print(f"[OK] jaringan_jalan: {len(jalan_rows)} baris diimpor.")

        # 3. sekolah
        sekolah_rows = [
            (
                int(row["osm_id"]) if pd.notna(row["osm_id"]) else None,
                str(row["nama"]),
                str(row["jenjang"]),
                str(row["status_sekolah"]),
                str(row["alamat"]),
                kec_map[str(row["kecamatan"])],
                str(row["kecamatan"]),
                str(row["asal_geometri"]),
                str(row["sumber"]),
                row.geometry.wkt,
            )
            for _, row in sekolah.iterrows()
        ]
        execute_values(
            cur,
            """
            INSERT INTO sekolah
                (osm_id, nama, jenjang, status_sekolah, alamat,
                 kecamatan_id, kecamatan, asal_geometri, sumber, geom)
            VALUES %s
            """,
            sekolah_rows,
            template="(%s, %s, %s, %s, %s, %s, %s, %s, %s, ST_Force2D(ST_GeomFromText(%s, 4326)))",
        )
        print(f"[OK] sekolah: {len(sekolah_rows)} baris diimpor.")

        # 4. faskes
        faskes_rows = [
            (
                int(row["osm_id"]) if pd.notna(row["osm_id"]) else None,
                str(row["nama"]),
                str(row["jenis_faskes"]),
                str(row["operator"]),
                str(row["alamat"]),
                kec_map[str(row["kecamatan"])],
                str(row["kecamatan"]),
                str(row["asal_geometri"]),
                str(row["sumber"]),
                row.geometry.wkt,
            )
            for _, row in faskes.iterrows()
        ]
        execute_values(
            cur,
            """
            INSERT INTO faskes
                (osm_id, nama, jenis_faskes, operator, alamat,
                 kecamatan_id, kecamatan, asal_geometri, sumber, geom)
            VALUES %s
            """,
            faskes_rows,
            template="(%s, %s, %s, %s, %s, %s, %s, %s, %s, ST_Force2D(ST_GeomFromText(%s, 4326)))",
        )
        print(f"[OK] faskes: {len(faskes_rows)} baris diimpor.")

        # 5. metadata_dataset
        with (DATA_DIR / "metadata.csv").open("r", encoding="utf-8") as f:
            meta_reader = list(csv.DictReader(f))
        meta_rows = [
            (
                r["nama_dataset"],
                r["nama_tabel"],
                r["sumber_produsen"],
                r["tahun_pengambilan"],
                r["crs"],
                r["tipe_geometri"],
                r["kualitas_batasan"],
                r["lisensi"],
                int(r["jumlah_fitur"]),
                r["url_sumber"],
            )
            for r in meta_reader
        ]
        execute_values(
            cur,
            """
            INSERT INTO metadata_dataset
                (nama_dataset, nama_tabel, sumber_produsen, tahun_pengambilan,
                 crs, tipe_geometri, kualitas_batasan, lisensi, jumlah_fitur, url_sumber)
            VALUES %s
            """,
            meta_rows,
        )
        print(f"[OK] metadata_dataset: {len(meta_rows)} baris diimpor.")

    conn.commit()


def validate_database(conn) -> dict:
    """Validasi ekstensi PostGIS, PK, GiST index, SRID, dan validitas geometri."""
    report: dict = {}
    with conn.cursor() as cur:
        cur.execute("SELECT PostGIS_Full_Version();")
        report["postgis_version"] = cur.fetchone()[0]

        # Validasi setiap tabel spasial
        spatial_tables = ["batas_kecamatan", "jaringan_jalan", "sekolah", "faskes"]
        table_checks = []
        for tbl in spatial_tables:
            cur.execute(
                f"""
                SELECT
                    COUNT(*) AS total_rows,
                    COUNT(*) FILTER (WHERE NOT ST_IsValid(geom)) AS invalid_geom,
                    MIN(ST_SRID(geom)) AS min_srid,
                    MAX(ST_SRID(geom)) AS max_srid,
                    string_agg(DISTINCT GeometryType(geom), ', ') AS geom_types
                FROM {tbl};
                """
            )
            total, invalid, min_srid, max_srid, gtypes = cur.fetchone()
            cur.execute(
                """
                SELECT indexname, indexdef
                FROM pg_indexes
                WHERE schemaname = 'public' AND tablename = %s AND indexdef ILIKE '%%gist%%';
                """,
                (tbl,),
            )
            gist_idx = [r[0] for r in cur.fetchall()]
            cur.execute(
                """
                SELECT kcu.column_name
                FROM information_schema.table_constraints tc
                JOIN information_schema.key_column_usage kcu
                  ON tc.constraint_name = kcu.constraint_name
                WHERE tc.table_schema = 'public'
                  AND tc.table_name = %s
                  AND tc.constraint_type = 'PRIMARY KEY';
                """,
                (tbl,),
            )
            pk_cols = [r[0] for r in cur.fetchall()]
            assert invalid == 0, f"Tabel {tbl} memiliki {invalid} geometri tidak valid!"
            assert min_srid == 4326 and max_srid == 4326, f"SRID {tbl} bukan 4326!"
            assert len(gist_idx) >= 1, f"Tabel {tbl} tidak memiliki GiST index!"
            assert pk_cols == ["id"], f"Primary key {tbl} bukan 'id'!"
            table_checks.append(
                {
                    "table": tbl,
                    "rows": total,
                    "invalid_geom": invalid,
                    "srid": min_srid,
                    "geom_type": gtypes,
                    "pk": pk_cols,
                    "gist_indexes": gist_idx,
                }
            )
        report["spatial_tables"] = table_checks

        cur.execute("SELECT COUNT(*) FROM metadata_dataset;")
        report["metadata_rows"] = cur.fetchone()[0]

    print("\n=== VALIDASI INTEGRITAS TABEL & GEOMETRI POSTGIS ===")
    for tc in report["spatial_tables"]:
        print(
            f"  [PASS] {tc['table']:16s} | rows={tc['rows']:4d} | invalid={tc['invalid_geom']} | "
            f"SRID={tc['srid']} | type={tc['geom_type']:12s} | PK={tc['pk']} | GiST={tc['gist_indexes']}"
        )
    print(f"  [PASS] metadata_dataset | rows={report['metadata_rows']}")
    return report


def run_and_capture_queries(conn) -> dict:
    """Jalankan seluruh query di database/queries.sql dan simpan hasilnya untuk laporan."""
    queries_sql = (DB_DIR / "queries.sql").read_text(encoding="utf-8")
    # Pisahkan blok query berdasarkan tanda ';' di akhir statement
    statements = [s.strip() for s in queries_sql.split(";") if s.strip() and not all(
        line.strip().startswith("--") or line.strip() == "" for line in s.strip().splitlines()
    )]

    results = {}
    names = [
        "query_1_count_per_kecamatan",
        "query_2_filter_kecamatan_magersari",
        "query_3a_radius_1000m_pairs",
        "query_3b_radius_1000m_summary",
        "query_4_nearest_road_connectivity",
    ]
    print("\n=== EKSEKUSI & VALIDASI QUERY SPASIAL (database/queries.sql) ===")
    with conn.cursor() as cur:
        for name, stmt in zip(names, statements):
            cur.execute(stmt)
            cols = [desc[0] for desc in cur.description]
            rows = cur.fetchall()
            df = pd.DataFrame(rows, columns=cols)
            print(f"\n--- {name} ({len(df)} baris) ---")
            print(df.head(15).to_string(index=False))
            # Convert Decimal/etc. to native JSON types
            records = json.loads(df.to_json(orient="records", force_ascii=False))
            results[name] = {"columns": cols, "row_count": len(df), "rows": records}
    return results


def main() -> None:
    ensure_database_exists()
    conn = psycopg2.connect(
        host=PGHOST,
        port=PGPORT,
        dbname=PGDATABASE,
        user=PGUSER,
        password=PGPASSWORD,
    )
    try:
        execute_schema_sql(conn)
        import_datasets(conn)
        # Update statistik planner untuk performa GiST index
        conn.autocommit = True
        with conn.cursor() as cur:
            cur.execute("VACUUM ANALYZE;")
        conn.autocommit = False

        validation = validate_database(conn)
        query_results = run_and_capture_queries(conn)

        summary_path = ROOT_DIR / "database" / "validation_results.json"
        summary_path.write_text(
            json.dumps(
                {"validation": validation, "queries": query_results},
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        print(f"\n[OK] Bukti validasi dan hasil query disimpan ke {summary_path.name}")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
