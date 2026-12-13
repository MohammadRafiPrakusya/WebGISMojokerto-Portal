r"""
Skrip Migrasi Otomatis Dataset Spasial Kota Mojokerto ke Database Cloud (Supabase / Neon).

Cara pakai:
  1. Aktifkan ekstensi 'postgis' di Dashboard Supabase (Database -> Extensions -> postgis).
  2. Salin Connection String (Session Pooler URI, port 5432, IPv4-compatible) dari Supabase.
  3. Jalankan di PowerShell:
       $env:SUPABASE_DATABASE_URL = "postgresql://postgres.<ref>:<PASSWORD>@aws-0-ap-southeast-1.pooler.supabase.com:5432/postgres"
       .\.venv\Scripts\python.exe scripts\07_upload_to_supabase.py
"""

from __future__ import annotations

import getpass
import importlib.util
import os
from pathlib import Path

import psycopg2

ROOT_DIR = Path(__file__).resolve().parent.parent
LOADER_PATH = ROOT_DIR / "scripts" / "02_load_postgis_and_validate.py"


def _load_loader_module():
    spec = importlib.util.spec_from_file_location("loader_02", LOADER_PATH)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


def main() -> None:
    db_url = os.getenv("SUPABASE_DATABASE_URL") or os.getenv("DATABASE_URL") or ""
    if not db_url.strip():
        print("Masukkan Supabase Session Pooler URI (postgresql://postgres.<ref>:PASSWORD@aws-...pooler.supabase.com:5432/postgres):")
        db_url = getpass.getpass("SUPABASE_DATABASE_URL (tersembunyi): ").strip()

    if not db_url:
        raise SystemExit("[BATAL] Connection string kosong.")

    if "sslmode=" not in db_url:
        sep = "&" if "?" in db_url else "?"
        db_url = f"{db_url}{sep}sslmode=require"

    print("[1/4] Menghubungkan ke database PostgreSQL/PostGIS Supabase...")
    conn = psycopg2.connect(db_url, connect_timeout=15)
    try:
        with conn.cursor() as cur:
            cur.execute("SET search_path TO public, extensions;")
            cur.execute("SELECT current_database(), PostGIS_Lib_Version();")
            db_name, pgis_ver = cur.fetchone()
            print(f"[OK] Terhubung ke DB '{db_name}' | PostGIS {pgis_ver}")
        conn.commit()

        loader = _load_loader_module()
        print("[2/4] Menerapkan skema database/create_tables.sql...")
        loader.execute_schema_sql(conn)

        print("[3/4] Mengimpor 4 dataset spasial + metadata_dataset...")
        loader.import_datasets(conn)

        print("[4/4] Memverifikasi jumlah baris tabel di Supabase...")
        with conn.cursor() as cur:
            for tbl in ("batas_kecamatan", "jaringan_jalan", "sekolah", "faskes", "metadata_dataset"):
                cur.execute(f"SELECT COUNT(*) FROM {tbl};")
                cnt = cur.fetchone()[0]
                print(f"      - {tbl:<18}: {cnt:,} baris")
        print("\n[SELESAI] Seluruh dataset spasial Kota Mojokerto siap digunakan di Supabase!")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
