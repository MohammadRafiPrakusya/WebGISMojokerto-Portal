"""
Skrip QA Basis Data (database/qa_akhir.sql) dan Benchmark Kinerja Layanan Aktual
(PostGIS SQL, GeoServer WMS/WMTS/WFS, dan WebGIS Streamlit) terhadap Acuan 5 Detik.

Menghasilkan:
  - database/qa_akhir_output.json & database/qa_akhir_output.txt
  - database/benchmark_results.json
"""

from __future__ import annotations

import json
import os
import re
import statistics
import sys
import time
from datetime import datetime
from pathlib import Path

import psycopg2
import requests
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
DB_DIR = ROOT_DIR / "database"
GS_DIR = ROOT_DIR / "geoserver"

load_dotenv(ROOT_DIR / ".env")

PGHOST = os.getenv("PGHOST", "localhost")
PGPORT = int(os.getenv("PGPORT", "5434"))
PGDATABASE = os.getenv("PGDATABASE", "iig_mojokerto")
PGUSER = os.getenv("PGUSER", "postgres")
PGPASSWORD = os.getenv("PGPASSWORD", "")

GS_URL = os.getenv("GEOSERVER_URL", "http://localhost:8080/geoserver").rstrip("/")
WS = os.getenv("GEOSERVER_WORKSPACE", "mojokerto_iig")
STREAMLIT_URL = "http://localhost:8501"


def parse_sql_blocks(sql_text: str) -> list[tuple[str, str]]:
    """Pisahkan skrip SQL menjadi pasangan (judul_blok, stmt_sql) berdasarkan komentar header."""
    statements: list[tuple[str, str]] = []
    current_title = "Query"
    buf: list[str] = []
    for line in sql_text.splitlines():
        s = line.strip()
        if s.startswith("-- "):
            m = re.match(r"^--\s*(\d+\.\s*.+)$", s)
            if m and not buf:
                current_title = m.group(1).strip()
            continue
        if s == "" or s.startswith("--"):
            continue
        buf.append(line)
        if s.endswith(";"):
            stmt = "\n".join(buf).strip()
            statements.append((current_title, stmt))
            buf = []
    if buf:
        statements.append((current_title, "\n".join(buf).strip()))
    return statements


def run_qa_akhir(conn) -> tuple[dict, str]:
    qa_sql_path = DB_DIR / "qa_akhir.sql"
    sql_text = qa_sql_path.read_text(encoding="utf-8")
    blocks = parse_sql_blocks(sql_text)

    results = []
    txt_lines = [
        "==============================================================================",
        f"HASIL EKSEKUSI QA BASIS DATA AKHIR (database/qa_akhir.sql)",
        f"Waktu Eksekusi : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"Target DB      : {PGUSER}@{PGHOST}:{PGPORT}/{PGDATABASE}",
        "==============================================================================",
        "",
    ]

    with conn.cursor() as cur:
        for idx, (title, stmt) in enumerate(blocks, start=1):
            cur.execute(stmt)
            cols = [d[0] for d in cur.description] if cur.description else []
            raw_rows = cur.fetchall() if cur.description else []
            rows_dict = [
                {cols[i]: (str(val) if val is not None else None) for i, val in enumerate(row)}
                for row in raw_rows
            ]
            results.append({"index": idx, "title": title, "columns": cols, "rows": rows_dict})

            txt_lines.append(f"[{idx}] {title}")
            if cols:
                widths = [max(len(c), *(len(str(r.get(c, ""))) for r in rows_dict)) for c in cols]
                header_line = " | ".join(c.ljust(widths[i]) for i, c in enumerate(cols))
                sep_line = "-+-".join("-" * widths[i] for i in range(len(cols)))
                txt_lines.append(header_line)
                txt_lines.append(sep_line)
                for r in rows_dict:
                    txt_lines.append(
                        " | ".join(str(r.get(c, "")).ljust(widths[i]) for i, c in enumerate(cols))
                    )
            txt_lines.append("")

    payload = {
        "generated_at": datetime.now().isoformat(),
        "database": f"{PGHOST}:{PGPORT}/{PGDATABASE}",
        "blocks": results,
    }
    txt_report = "\n".join(txt_lines)
    (DB_DIR / "qa_akhir_output.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    (DB_DIR / "qa_akhir_output.txt").write_text(txt_report, encoding="utf-8")
    print(f"[OK] QA Basis Data disimpan ke {DB_DIR / 'qa_akhir_output.json'} & .txt")
    return payload, txt_report


def wait_for_geoserver(timeout_sec: int = 90) -> bool:
    url = f"{GS_URL}/{WS}/wms?service=WMS&version=1.3.0&request=GetCapabilities"
    deadline = time.time() + timeout_sec
    while time.time() < deadline:
        try:
            r = requests.get(url, timeout=4)
            if r.status_code == 200 and "WMS_Capabilities" in r.text:
                print(f"[OK] GeoServer siap di {GS_URL}")
                return True
        except Exception:
            pass
        time.sleep(2)
    return False


def compute_stats(samples_ms: list[float]) -> dict:
    s = sorted(samples_ms)
    n = len(s)
    # P95 metode nearest-rank / linear interpolasi standar
    idx_95 = min(n - 1, max(0, int(round(0.95 * (n - 1)))))
    med = statistics.median(s)
    p95 = s[idx_95]
    return {
        "n": n,
        "min_ms": round(s[0], 2),
        "median_ms": round(med, 2),
        "p95_ms": round(p95, 2),
        "max_ms": round(s[-1], 2),
        "median_s": round(med / 1000.0, 4),
        "p95_s": round(p95 / 1000.0, 4),
        "pass_5s": p95 <= 5000.0,
    }


def run_benchmarks(conn, runs: int = 15) -> dict:
    sys.path.insert(0, str(ROOT_DIR / "app"))
    from db import (
        create_db_engine,
        query_faskes_buffers,
        query_jaringan_jalan,
        query_road_connectivity,
        query_sekolah_with_service_status,
        query_summary_per_kecamatan,
    )

    engine = create_db_engine()
    items = []

    def bench_fn(name: str, category: str, target: str, fn):
        # Warm-up 1 kali agar cache/pool koneksi siap, lalu ukur N kali
        fn()
        samples = []
        for _ in range(runs):
            t0 = time.perf_counter()
            fn()
            samples.append((time.perf_counter() - t0) * 1000.0)
        st = compute_stats(samples)
        items.append({"service": name, "category": category, "target": target, **st})
        print(
            f"[BENCH] {name:<44} | med={st['median_ms']:7.1f} ms | P95={st['p95_ms']:7.1f} ms | <=5s={st['pass_5s']}"
        )

    # A. PostGIS Spatial Queries (via SQLAlchemy app/db.py)
    bench_fn(
        "PostGIS Query 1: Ringkasan Wilayah (ST_Intersects)",
        "PostGIS",
        "query_summary_per_kecamatan()",
        lambda: query_summary_per_kecamatan(engine, "Semua Kecamatan", ["SD", "SMP", "SMA", "SMK"], ["Rumah Sakit", "Puskesmas", "Klinik"], 1000),
    )
    bench_fn(
        "PostGIS Query 2/3: Sekolah + Radius 1000m (ST_DWithin)",
        "PostGIS",
        "query_sekolah_with_service_status()",
        lambda: query_sekolah_with_service_status(engine, "Magersari", ["SD", "SMP", "SMA", "SMK"], ["Rumah Sakit", "Puskesmas", "Klinik"], 1000),
    )
    bench_fn(
        "PostGIS Buffer Dinamis 1000m (ST_Buffer)",
        "PostGIS",
        "query_faskes_buffers()",
        lambda: query_faskes_buffers(engine, "Semua Kecamatan", ["Rumah Sakit", "Puskesmas", "Klinik"], 1000),
    )
    bench_fn(
        "PostGIS Query 4: Konektivitas Jalan (KNN <->)",
        "PostGIS",
        "query_road_connectivity()",
        lambda: query_road_connectivity(engine, "Semua Kecamatan", ["Rumah Sakit", "Puskesmas", "Klinik"]),
    )
    bench_fn(
        "PostGIS Muat 2.302 Segmen Jalan",
        "PostGIS",
        "query_jaringan_jalan()",
        lambda: query_jaringan_jalan(engine, "Semua Kecamatan", ["arteri", "kolektor", "lokal", "lingkungan"]),
    )

    # B. GeoServer OGC Services
    sess = requests.Session()

    def _http_get(url: str):
        resp = sess.get(url, timeout=15)
        assert resp.status_code == 200, f"HTTP {resp.status_code} untuk {url}"
        _ = resp.content

    bench_fn(
        "GeoServer WMS GetCapabilities (1.3.0)",
        "OGC GeoServer",
        f"{WS}/wms?request=GetCapabilities",
        lambda: _http_get(f"{GS_URL}/{WS}/wms?service=WMS&version=1.3.0&request=GetCapabilities"),
    )
    bench_fn(
        "GeoServer WMS GetMap Komposit 4 Layer (1200x850 PNG)",
        "OGC GeoServer",
        f"{WS}/wms?request=GetMap",
        lambda: _http_get(
            f"{GS_URL}/{WS}/wms?service=WMS&version=1.1.1&request=GetMap"
            f"&layers={WS}:batas_kecamatan,{WS}:jaringan_jalan,{WS}:sekolah,{WS}:faskes"
            f"&bbox=112.400,-7.500,112.478,-7.445&width=1200&height=850&srs=EPSG:4326&format=image/png"
        ),
    )
    bench_fn(
        "GeoServer WMTS GetCapabilities (1.0.0)",
        "OGC GeoServer",
        "gwc/service/wmts?request=GetCapabilities",
        lambda: _http_get(f"{GS_URL}/gwc/service/wmts?service=WMTS&version=1.0.0&request=GetCapabilities"),
    )
    bench_fn(
        "GeoServer WFS GetFeature Faskes (GeoJSON)",
        "OGC GeoServer",
        f"{WS}/wfs?typeNames={WS}:faskes",
        lambda: _http_get(
            f"{GS_URL}/{WS}/wfs?service=WFS&version=2.0.0&request=GetFeature"
            f"&typeNames={WS}:faskes&outputFormat=application/json"
        ),
    )
    bench_fn(
        "GeoServer WFS GetFeature Sekolah (GeoJSON)",
        "OGC GeoServer",
        f"{WS}/wfs?typeNames={WS}:sekolah",
        lambda: _http_get(
            f"{GS_URL}/{WS}/wfs?service=WFS&version=2.0.0&request=GetFeature"
            f"&typeNames={WS}:sekolah&outputFormat=application/json"
        ),
    )

    # C. Aplikasi WebGIS Streamlit
    bench_fn(
        "WebGIS Streamlit Beranda HTTP (/?page=home)",
        "WebGIS App",
        f"{STREAMLIT_URL}/?page=home",
        lambda: _http_get(f"{STREAMLIT_URL}/?page=home"),
    )
    bench_fn(
        "WebGIS Streamlit Peta Interaktif HTTP (/?page=peta)",
        "WebGIS App",
        f"{STREAMLIT_URL}/?page=peta",
        lambda: _http_get(f"{STREAMLIT_URL}/?page=peta"),
    )

    payload = {
        "generated_at": datetime.now().isoformat(),
        "runs_per_endpoint": runs,
        "threshold_seconds": 5.0,
        "threshold_ms": 5000.0,
        "results": items,
    }
    (DB_DIR / "benchmark_results.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[OK] Benchmark ({runs} pengulangan) disimpan ke {DB_DIR / 'benchmark_results.json'}")
    return payload


def main() -> None:
    if not wait_for_geoserver(timeout_sec=90):
        raise SystemExit("[ERROR] GeoServer tidak merespons dalam 90 detik.")
    conn = psycopg2.connect(
        host=PGHOST,
        port=PGPORT,
        dbname=PGDATABASE,
        user=PGUSER,
        password=PGPASSWORD,
        connect_timeout=10,
    )
    try:
        run_qa_akhir(conn)
        run_benchmarks(conn, runs=15)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
