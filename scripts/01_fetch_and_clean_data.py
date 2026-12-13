"""
Skrip Pengumpulan, Pembersihan, Validasi Geometri, dan Penyusunan Metadata
Proyek WebGIS Infrastruktur Informasi Geospasial (IIG) - Kota Mojokerto

Wilayah Studi (3 Kecamatan di Kota Mojokerto):
1. Magersari (35.76.02)
2. Kranggan (35.76.03)
3. Prajurit Kulon (35.76.01)

Sumber Data Nyata:
- Batas Administrasi Kecamatan: Badan Informasi Geospasial (BIG) Geoservices RBI
  (BATASWILAYAH/BATAS_KECAMATAN_AR, KDPKAB = '35.76')
- Jaringan Jalan, Sekolah (SD/SMP/SMA/SMK), Fasilitas Kesehatan (Rumah Sakit,
  Puskesmas, Klinik): OpenStreetMap melalui Overpass API (ODbL 1.0)
"""

from __future__ import annotations

import csv
import json
import math
import re
import time
from datetime import datetime
from pathlib import Path
from typing import Any

import geopandas as gpd
import pandas as pd
import requests
from shapely import force_2d
from shapely.geometry import LineString, MultiPolygon, Point, Polygon, shape
from shapely.validation import make_valid

ROOT_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT_DIR / "data" / "raw"
PROCESSED_DIR = ROOT_DIR / "data" / "processed"
DATA_DIR = ROOT_DIR / "data"

RAW_DIR.mkdir(parents=True, exist_ok=True)
PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

HEADERS = {"User-Agent": "IIG-Mojokerto-WebGIS/1.0 (Academic Geospatial Project)"}

BIG_KECAMATAN_URL = (
    "https://geoservices.big.go.id/rbi/rest/services/"
    "BATASWILAYAH/BATAS_KECAMATAN_AR/MapServer/0/query"
)

OVERPASS_ENDPOINTS = [
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
]


def query_overpass(ql: str, raw_out_path: Path, retries_per_ep: int = 2) -> dict[str, Any]:
    """Jalankan Overpass QL ke daftar mirror resmi OSM dan simpan JSON mentah."""
    last_err: Exception | None = None
    for endpoint in OVERPASS_ENDPOINTS:
        for attempt in range(1, retries_per_ep + 1):
            try:
                print(f"  -> Overpass request ke {endpoint} (percobaan {attempt})...")
                resp = requests.post(
                    endpoint,
                    data={"data": ql},
                    headers=HEADERS,
                    timeout=90,
                )
                if resp.status_code == 200:
                    data = resp.json()
                    raw_out_path.write_text(
                        json.dumps(data, ensure_ascii=False, indent=2),
                        encoding="utf-8",
                    )
                    print(f"     Berhasil: {len(data.get('elements', []))} elemen disimpan ke {raw_out_path.name}")
                    return data
                print(f"     HTTP {resp.status_code}, mencoba ulang...")
            except Exception as exc:
                last_err = exc
                print(f"     Gagal ({exc}), mencoba ulang...")
            time.sleep(3 * attempt)
    raise RuntimeError(f"Seluruh endpoint Overpass gagal diakses: {last_err}")


def ensure_multipolygon(geom):
    """Pastikan geometri 2D valid bertipe MultiPolygon."""
    g = force_2d(geom)
    g = make_valid(g) if not g.is_valid else g
    if isinstance(g, Polygon):
        return MultiPolygon([g])
    if isinstance(g, MultiPolygon):
        return g
    if g.geom_type == "GeometryCollection":
        polys = [p for p in g.geoms if isinstance(p, (Polygon, MultiPolygon))]
        flat = []
        for p in polys:
            if isinstance(p, Polygon):
                flat.append(p)
            else:
                flat.extend(list(p.geoms))
        if flat:
            return MultiPolygon(flat)
    raise ValueError(f"Tidak dapat mengonversi geometri {g.geom_type} ke MultiPolygon")


def normalize_kecamatan_name(name: str) -> str:
    """Standarkan nama kecamatan Kota Mojokerto sesuai penulisan resmi."""
    cleaned = (name or "").strip()
    mapping = {
        "prajuritkulon": "Prajurit Kulon",
        "prajurit kulon": "Prajurit Kulon",
        "magersari": "Magersari",
        "kranggan": "Kranggan",
    }
    return mapping.get(cleaned.lower(), cleaned)


def fetch_batas_kecamatan() -> tuple[gpd.GeoDataFrame, dict[str, Any]]:
    """Ambil dan bersihkan batas 3 kecamatan Kota Mojokerto dari BIG RBI."""
    print("\n[1/4] Mengambil batas administrasi kecamatan Kota Mojokerto dari BIG Geoservices RBI...")
    params = {
        "where": "KDPKAB = '35.76'",
        "outFields": "NAMOBJ,WADMKC,WADMKK,WADMPR,KDPKAB,KDCPUM,LUASWH,METADATA",
        "returnGeometry": "true",
        "outSR": "4326",
        "f": "geojson",
    }
    resp = requests.get(BIG_KECAMATAN_URL, params=params, headers=HEADERS, timeout=60)
    resp.raise_for_status()
    raw_geojson = resp.json()
    raw_path = RAW_DIR / "big_batas_kecamatan_raw.geojson"
    raw_path.write_text(json.dumps(raw_geojson, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"  -> Data mentah BIG disimpan: {raw_path.name} ({len(raw_geojson.get('features', []))} fitur)")

    gdf = gpd.GeoDataFrame.from_features(raw_geojson["features"], crs="EPSG:4326")

    invalid_before = int((~gdf.geometry.is_valid).sum())
    gdf["geometry"] = gdf["geometry"].apply(ensure_multipolygon)
    invalid_after = int((~gdf.geometry.is_valid).sum())

    # Hitung luas aktual dalam km2 pada proyeksi UTM Zone 49S (EPSG:32749)
    gdf_utm = gdf.to_crs("EPSG:32749")
    gdf["luas_km2"] = (gdf_utm.geometry.area / 1_000_000.0).round(4)

    out = gpd.GeoDataFrame(
        {
            "kode_kecamatan": gdf["KDCPUM"].astype(str).str.strip(),
            "nama_kecamatan": gdf["WADMKC"].apply(normalize_kecamatan_name),
            "kota": gdf["WADMKK"].astype(str).str.strip(),
            "provinsi": gdf["WADMPR"].astype(str).str.strip(),
            "luas_km2": gdf["luas_km2"].astype(float),
            "sumber": "BIG Geoservices RBI (BATAS_KECAMATAN_AR)",
            "geometry": gdf["geometry"],
        },
        crs="EPSG:4326",
    )

    # Filter tepat 3 kecamatan studi
    target_kec = {"Magersari", "Kranggan", "Prajurit Kulon"}
    out = out[out["nama_kecamatan"].isin(target_kec)].sort_values("kode_kecamatan").reset_index(drop=True)
    assert len(out) == 3, f"Harusnya 3 kecamatan, ditemukan {len(out)}: {out['nama_kecamatan'].tolist()}"

    out_path = PROCESSED_DIR / "batas_kecamatan.geojson"
    out.to_file(out_path, driver="GeoJSON")
    print(f"  -> Bersih & tervalidasi: {len(out)} kecamatan disimpan ke {out_path.name}")
    for _, row in out.iterrows():
        print(f"     - {row['kode_kecamatan']} | {row['nama_kecamatan']} | {row['luas_km2']:.2f} km²")

    stats = {
        "count": len(out),
        "invalid_before": invalid_before,
        "invalid_after": invalid_after,
    }
    return out, stats


def classify_road(highway: str) -> str:
    """Kelompokkan tag highway OSM menjadi kelas jalan yang rapi."""
    hw = (highway or "").lower()
    if hw in {"motorway", "motorway_link", "trunk", "trunk_link", "primary", "primary_link"}:
        return "arteri"
    if hw in {"secondary", "secondary_link", "tertiary", "tertiary_link"}:
        return "kolektor"
    if hw in {"unclassified", "residential", "living_street"}:
        return "lokal"
    if hw in {"service", "road"}:
        return "lingkungan"
    return "lainnya"


def fetch_jaringan_jalan(batas_gdf: gpd.GeoDataFrame) -> tuple[gpd.GeoDataFrame, dict[str, Any]]:
    """Ambil jaringan jalan dari OSM Overpass, potong ke Kota Mojokerto, dan validasi."""
    print("\n[2/4] Mengambil jaringan jalan Kota Mojokerto dari OpenStreetMap Overpass...")
    minx, miny, maxx, maxy = batas_gdf.total_bounds
    pad = 0.004
    bbox = f"{miny - pad:.6f},{minx - pad:.6f},{maxy + pad:.6f},{maxx + pad:.6f}"

    ql = f"""
    [out:json][timeout:60];
    (
      way["highway"~"^(motorway|motorway_link|trunk|trunk_link|primary|primary_link|secondary|secondary_link|tertiary|tertiary_link|unclassified|residential|living_street|service)$"]({bbox});
    );
    out body geom;
    """
    raw_path = RAW_DIR / "osm_jaringan_jalan_raw.json"
    data = query_overpass(ql, raw_path)

    rows = []
    for el in data.get("elements", []):
        if el.get("type") != "way":
            continue
        geom_pts = el.get("geometry", [])
        if len(geom_pts) < 2:
            continue
        coords = [(pt["lon"], pt["lat"]) for pt in geom_pts]
        line = LineString(coords)
        if not line.is_valid:
            line = make_valid(line)
        if line.is_empty:
            continue
        tags = el.get("tags", {})
        hw = str(tags.get("highway", "")).strip().lower()
        rows.append(
            {
                "osm_id": int(el["id"]),
                "nama_jalan": str(tags.get("name", "")).strip() or "Jalan Tanpa Nama",
                "tipe_highway": hw,
                "kelas_jalan": classify_road(hw),
                "permukaan": str(tags.get("surface", "")).strip().lower() or "tidak_diketahui",
                "satu_arah": str(tags.get("oneway", "no")).strip().lower(),
                "sumber": "OpenStreetMap (Overpass API)",
                "geometry": line,
            }
        )

    raw_gdf = gpd.GeoDataFrame(rows, crs="EPSG:4326")
    print(f"  -> Total segmen jalan dalam bbox: {len(raw_gdf)}")

    # Clip tepat ke batas 3 kecamatan Kota Mojokerto
    study_union = batas_gdf.dissolve().reset_index(drop=True)
    clipped = gpd.clip(raw_gdf, study_union)
    # Explode MultiLineString/GeometryCollection menjadi LineString tunggal yang valid
    clipped = clipped.explode(index_parts=False).reset_index(drop=True)
    clipped = clipped[clipped.geometry.geom_type == "LineString"].copy()
    clipped["geometry"] = clipped["geometry"].apply(lambda g: make_valid(g) if not g.is_valid else g)
    clipped = clipped[clipped.geometry.geom_type == "LineString"].copy()

    # Hitung panjang dalam meter pada UTM 49S
    clipped_utm = clipped.to_crs("EPSG:32749")
    clipped["panjang_m"] = clipped_utm.geometry.length.round(2)
    clipped = clipped[clipped["panjang_m"] >= 5.0].reset_index(drop=True)

    # Tentukan kecamatan dominan menggunakan titik tengah segmen pada CRS terproyeksi (UTM 49S)
    midpoints_utm = clipped_utm.geometry.interpolate(0.5, normalized=True)
    midpoints = gpd.GeoDataFrame(
        {"idx": clipped.index},
        geometry=midpoints_utm,
        crs="EPSG:32749",
    ).to_crs("EPSG:4326")
    joined = gpd.sjoin(
        midpoints,
        batas_gdf[["nama_kecamatan", "geometry"]],
        how="left",
        predicate="intersects",
    )
    joined = joined.drop_duplicates(subset=["idx"]).set_index("idx")
    clipped["kecamatan"] = joined["nama_kecamatan"].reindex(clipped.index).fillna("Kota Mojokerto")

    cols = [
        "osm_id",
        "nama_jalan",
        "kelas_jalan",
        "tipe_highway",
        "permukaan",
        "satu_arah",
        "panjang_m",
        "kecamatan",
        "sumber",
        "geometry",
    ]
    out = clipped[cols].reset_index(drop=True)
    invalid_after = int((~out.geometry.is_valid).sum())

    out_path = PROCESSED_DIR / "jaringan_jalan.geojson"
    out.to_file(out_path, driver="GeoJSON")
    print(f"  -> Bersih & terpotong: {len(out)} segmen jalan (total {out['panjang_m'].sum()/1000:.2f} km) disimpan ke {out_path.name}")

    stats = {
        "count": len(out),
        "raw_count": len(raw_gdf),
        "total_km": round(float(out["panjang_m"].sum() / 1000.0), 2),
        "invalid_after": invalid_after,
    }
    return out, stats


def element_to_point(el: dict[str, Any]) -> tuple[Point | None, str]:
    """Konversi elemen OSM (node/way/relation) menjadi Point (centroid jika poligon)."""
    etype = el.get("type")
    if etype == "node" and "lon" in el and "lat" in el:
        return Point(float(el["lon"]), float(el["lat"])), "node"
    if "center" in el and "lon" in el["center"] and "lat" in el["center"]:
        return Point(float(el["center"]["lon"]), float(el["center"]["lat"])), f"centroid_{etype}"
    if "geometry" in el and len(el["geometry"]) >= 3:
        coords = [(pt["lon"], pt["lat"]) for pt in el["geometry"]]
        if coords[0] != coords[-1]:
            coords.append(coords[0])
        poly = make_valid(Polygon(coords))
        if not poly.is_empty:
            c = poly.centroid
            return Point(c.x, c.y), f"centroid_{etype}"
    return None, "unknown"


def extract_address(tags: dict[str, Any]) -> str:
    parts = [
        tags.get("addr:full"),
        tags.get("addr:street"),
        tags.get("addr:housenumber"),
        tags.get("addr:suburb") or tags.get("addr:village"),
    ]
    cleaned = [str(p).strip() for p in parts if p and str(p).strip()]
    return ", ".join(cleaned) if cleaned else "-"


def normalize_name_key(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", " ", (name or "").lower()).strip()
    return re.sub(r"\s+", " ", s)


def deduplicate_points(gdf: gpd.GeoDataFrame, radius_m: float = 75.0) -> gpd.GeoDataFrame:
    """Hilangkan duplikat node+poligon untuk objek bernama sama dalam radius dekat."""
    if gdf.empty:
        return gdf
    utm = gdf.to_crs("EPSG:32749")
    # Prioritaskan fitur yang punya nama lebih lengkap dan alamat lebih lengkap
    score = (
        (gdf["alamat"] != "-").astype(int) * 2
        + (gdf["asal_geometri"].str.startswith("centroid")).astype(int)
        + gdf["nama"].str.len().clip(upper=40) / 40.0
    )
    order = score.sort_values(ascending=False).index.tolist()

    kept_indices: list[int] = []
    kept_records: list[tuple[str, Any]] = []
    for idx in order:
        key = normalize_name_key(gdf.loc[idx, "nama"])
        pt_utm = utm.loc[idx, "geometry"]
        is_dup = False
        for k_key, k_pt in kept_records:
            dist = pt_utm.distance(k_pt)
            if dist <= radius_m and (key == k_key or (len(key) >= 6 and (key in k_key or k_key in key))):
                is_dup = True
                break
        if not is_dup:
            kept_indices.append(idx)
            kept_records.append((key, pt_utm))
    return gdf.loc[kept_indices].reset_index(drop=True)


def classify_school(name: str, tags: dict[str, Any]) -> str | None:
    """Klasifikasikan jenjang sekolah ke SD, SMP, SMA, atau SMK; abaikan TK/PAUD/PT."""
    text = f"{name} {tags.get('isced:level', '')} {tags.get('school:type', '')} {tags.get('description', '')}".upper()
    name_up = (name or "").upper()

    # Kecualikan TK, PAUD, KB, RA, Universitas, Sekolah Tinggi, Kursus, SLB (jika bukan SD-SMK)
    exclude_patterns = [
        r"\bTK\b", r"\bTKN\b", r"\bTKIT\b", r"\bPAUD\b", r"\bPLAYGROUP\b", r"\bKB\b",
        r"\bRA\b", r"\bRAUDLATUL\b", r"\bKINDERGARTEN\b", r"\bUNIVERSITAS\b",
        r"\bPOLITEKNIK\b", r"\bSTIE\b", r"\bSTIKES\b", r"\bAKADEMI\b", r"\bKAMPUS\b",
        r"\bBIMBEL\b", r"\bKURSUS\b", r"\bTPA\b", r"\bTPQ\b",
    ]
    for pat in exclude_patterns:
        if re.search(pat, name_up):
            # Jika tertulis ganda misal "TK & SD ...", tetap lolos sebagai SD
            if not re.search(r"\b(SD|SDN|SDI|SDIT|SDK|MI|MIN|SMP|SMPN|SMPI|SMPK|MTS|SMA|SMAN|SMAI|SMAK|MA|MAN|SMK|SMKN|SMKI)\b", name_up):
                return None

    # Urutan spesifik dulu: SMK -> SMA/MA -> SMP/MTs -> SD/MI
    if re.search(r"\b(SMK|SMKN|SMKS|SMKI|SMKK|SEKOLAH MENENGAH KEJURUAN)\b", name_up):
        return "SMK"
    if re.search(r"\b(SMA|SMAN|SMAS|SMAI|SMAIT|SMAK|MA|MAN|MAS|MADRASAH ALIYAH|SEKOLAH MENENGAH ATAS)\b", name_up):
        return "SMA"
    if re.search(r"\b(SMP|SMPN|SMPS|SMPI|SMPIT|SMPK|MTS|MTSN|MTSS|MADRASAH TSANAWIYAH|SEKOLAH MENENGAH PERTAMA)\b", name_up):
        return "SMP"
    if re.search(r"\b(SD|SDN|SDS|SDI|SDIT|SDK|SD\s*NEGERI|MI|MIN|MIS|MADRASAH IBTIDAIYAH|SEKOLAH DASAR)\b", name_up):
        return "SD"

    # Cek tag ISCED OSM
    isced = str(tags.get("isced:level", ""))
    if "3" in isced:
        return "SMA"
    if "2" in isced:
        return "SMP"
    if "1" in isced:
        return "SD"

    return None


def infer_school_status(name: str, tags: dict[str, Any]) -> str:
    up = f"{name} {tags.get('operator:type', '')} {tags.get('operator', '')}".upper()
    if re.search(r"\b(SDN|SMPN|SMAN|SMKN|MIN|MTSN|MAN|NEGERI|PUBLIC|GOVERNMENT)\b", up):
        return "Negeri"
    if re.search(r"\b(SWASTA|PRIVATE|MUHAMMADIYAH|MA'ARIF|NU|ISLAM|KRISTEN|KATOLIK|TAMANSISWA|TAMAN\s+SISWA|PGRI|YAYASAN|IT|SDIT|SMPIT|SMAIT|SDI|SMPI|SMAI|SDK|SMPK|SMAK)\b", up):
        return "Swasta"
    return "Tidak Diketahui"


def fetch_sekolah(batas_gdf: gpd.GeoDataFrame) -> tuple[gpd.GeoDataFrame, dict[str, Any]]:
    """Ambil data sekolah SD/SMP/SMA/SMK Kota Mojokerto dari OSM Overpass."""
    print("\n[3/4] Mengambil data sekolah (SD/SMP/SMA/SMK) Kota Mojokerto dari OSM Overpass...")
    minx, miny, maxx, maxy = batas_gdf.total_bounds
    pad = 0.004
    bbox = f"{miny - pad:.6f},{minx - pad:.6f},{maxy + pad:.6f},{maxx + pad:.6f}"

    ql = f"""
    [out:json][timeout:60];
    (
      nwr["amenity"="school"]({bbox});
      nwr["building"="school"]({bbox});
      nwr["name"~"^(SD|SDN|SDI|SDIT|SDK|MI|MIN|SMP|SMPN|SMPI|SMPK|MTs|MTsN|SMA|SMAN|SMAK|MA|MAN|SMK|SMKN)[ .]",i]({bbox});
    );
    out center tags;
    """
    raw_path = RAW_DIR / "osm_sekolah_raw.json"
    data = query_overpass(ql, raw_path)

    rows = []
    skipped_unnamed = 0
    skipped_non_sd_smk = 0
    for el in data.get("elements", []):
        tags = el.get("tags", {})
        name = str(tags.get("name", "")).strip()
        if not name:
            skipped_unnamed += 1
            continue
        jenjang = classify_school(name, tags)
        if not jenjang:
            skipped_non_sd_smk += 1
            continue
        pt, geom_origin = element_to_point(el)
        if pt is None:
            continue
        rows.append(
            {
                "osm_id": int(el["id"]),
                "nama": name,
                "jenjang": jenjang,
                "status_sekolah": infer_school_status(name, tags),
                "alamat": extract_address(tags),
                "asal_geometri": geom_origin,
                "sumber": "OpenStreetMap (Overpass API)",
                "geometry": pt,
            }
        )

    gdf = gpd.GeoDataFrame(rows, crs="EPSG:4326")
    print(f"  -> Kandidat sekolah SD-SMK dalam bbox: {len(gdf)} (dilewati tanpa nama={skipped_unnamed}, non-SD/SMP/SMA/SMK={skipped_non_sd_smk})")

    # Clip/filter ketat ke 3 kecamatan Kota Mojokerto
    joined = gpd.sjoin(gdf, batas_gdf[["nama_kecamatan", "geometry"]], how="inner", predicate="intersects")
    joined = joined.drop(columns=["index_right"]).rename(columns={"nama_kecamatan": "kecamatan"})
    before_dedup = len(joined)
    deduped = deduplicate_points(joined, radius_m=80.0)
    deduped = deduped.sort_values(["kecamatan", "jenjang", "nama"]).reset_index(drop=True)

    cols = [
        "osm_id",
        "nama",
        "jenjang",
        "status_sekolah",
        "alamat",
        "kecamatan",
        "asal_geometri",
        "sumber",
        "geometry",
    ]
    out = deduped[cols].reset_index(drop=True)
    centroid_count = int(out["asal_geometri"].str.startswith("centroid").sum())

    out_path = PROCESSED_DIR / "sekolah.geojson"
    out.to_file(out_path, driver="GeoJSON")
    print(f"  -> Bersih & tervalidasi: {len(out)} sekolah (sebelum dedup={before_dedup}, hasil centroid poligon={centroid_count})")
    print("     Distribusi jenjang:", out["jenjang"].value_counts().to_dict())
    print("     Distribusi kecamatan:", out["kecamatan"].value_counts().to_dict())

    stats = {
        "count": len(out),
        "before_dedup": before_dedup,
        "centroid_count": centroid_count,
        "by_jenjang": out["jenjang"].value_counts().to_dict(),
    }
    return out, stats


def classify_faskes(name: str, tags: dict[str, Any]) -> str | None:
    """Klasifikasikan fasilitas kesehatan ke Rumah Sakit, Puskesmas, atau Klinik."""
    name_up = (name or "").upper()
    amenity = str(tags.get("amenity", "")).lower()
    healthcare = str(tags.get("healthcare", "")).lower()

    # Kecualikan non-target (apotek murni, toko obat, dokter hewan, optik)
    if amenity in {"pharmacy", "veterinary"} or healthcare in {"pharmacy", "optometrist", "veterinary"}:
        if not re.search(r"\b(RUMAH SAKIT|RSUD|RSU|RSI|RS\s|PUSKESMAS|KLINIK)\b", name_up):
            return None
    if re.search(r"\b(APOTEK|APOTIK|OPTIK|HEWAN|VETERINER|PET SHOP)\b", name_up):
        if not re.search(r"\b(KLINIK|PUSKESMAS|RUMAH SAKIT|RSUD|RSU|RSI)\b", name_up):
            return None

    # 1. Rumah Sakit
    if (
        re.search(r"\b(RUMAH SAKIT|RSUD|RSU|RSI|RSIA|RSB|RS\s+[A-Z]|HOSPITAL)\b", name_up)
        or amenity == "hospital"
        or healthcare == "hospital"
    ):
        # Pastikan Puskesmas yang ditag hospital tetap jadi Puskesmas
        if re.search(r"\b(PUSKESMAS|PUSTU|PUSKESMAS PEMBANTU)\b", name_up):
            return "Puskesmas"
        if re.search(r"\b(KLINIK|POLIKLINIK|BALAI PENGOBATAN)\b", name_up) and not re.search(r"\b(RUMAH SAKIT|RSUD|RSU|RSI|RSIA)\b", name_up):
            return "Klinik"
        return "Rumah Sakit"

    # 2. Puskesmas
    if re.search(r"\b(PUSKESMAS|PUSTU|PUSKESMAS PEMBANTU)\b", name_up):
        return "Puskesmas"

    # 3. Klinik (termasuk poliklinik, praktik dokter, dan klinik dokter gigi)
    if (
        re.search(r"\b(KLINIK|POLIKLINIK|BALAI PENGOBATAN|PRAKTEK|PRAKTIK|DOKTER|DENTAL|BIDAN|POSKESDES|POSKESTREN|CLINIC)\b", name_up)
        or amenity in {"clinic", "doctors", "dentist"}
        or healthcare in {"clinic", "centre", "doctor", "dentist", "midwife"}
    ):
        return "Klinik"

    return None


def fetch_faskes(batas_gdf: gpd.GeoDataFrame) -> tuple[gpd.GeoDataFrame, dict[str, Any]]:
    """Ambil data fasilitas kesehatan (Rumah Sakit, Puskesmas, Klinik) Kota Mojokerto dari OSM."""
    print("\n[4/4] Mengambil data fasilitas kesehatan (RS/Puskesmas/Klinik) Kota Mojokerto dari OSM Overpass...")
    minx, miny, maxx, maxy = batas_gdf.total_bounds
    pad = 0.004
    bbox = f"{miny - pad:.6f},{minx - pad:.6f},{maxy + pad:.6f},{maxx + pad:.6f}"

    ql = f"""
    [out:json][timeout:60];
    (
      nwr["amenity"~"^(hospital|clinic|doctors|dentist)$"]({bbox});
      nwr["healthcare"~"^(hospital|clinic|centre|doctor|dentist)$"]({bbox});
      nwr["name"~"(Rumah Sakit|RSUD|RSU |RSI |RSIA|RS |Puskesmas|Pustu|Klinik|Poliklinik)",i]({bbox});
    );
    out center tags;
    """
    raw_path = RAW_DIR / "osm_faskes_raw.json"
    data = query_overpass(ql, raw_path)

    rows = []
    skipped_unnamed = 0
    skipped_other = 0
    for el in data.get("elements", []):
        tags = el.get("tags", {})
        name = str(tags.get("name", "")).strip()
        if not name:
            skipped_unnamed += 1
            continue
        jenis = classify_faskes(name, tags)
        if not jenis:
            skipped_other += 1
            continue
        pt, geom_origin = element_to_point(el)
        if pt is None:
            continue
        rows.append(
            {
                "osm_id": int(el["id"]),
                "nama": name,
                "jenis_faskes": jenis,
                "operator": str(tags.get("operator", "")).strip() or "-",
                "alamat": extract_address(tags),
                "asal_geometri": geom_origin,
                "sumber": "OpenStreetMap (Overpass API)",
                "geometry": pt,
            }
        )

    gdf = gpd.GeoDataFrame(rows, crs="EPSG:4326")
    print(f"  -> Kandidat faskes dalam bbox: {len(gdf)} (dilewati tanpa nama={skipped_unnamed}, non-target={skipped_other})")

    joined = gpd.sjoin(gdf, batas_gdf[["nama_kecamatan", "geometry"]], how="inner", predicate="intersects")
    joined = joined.drop(columns=["index_right"]).rename(columns={"nama_kecamatan": "kecamatan"})
    before_dedup = len(joined)
    deduped = deduplicate_points(joined, radius_m=80.0)
    deduped = deduped.sort_values(["kecamatan", "jenis_faskes", "nama"]).reset_index(drop=True)

    cols = [
        "osm_id",
        "nama",
        "jenis_faskes",
        "operator",
        "alamat",
        "kecamatan",
        "asal_geometri",
        "sumber",
        "geometry",
    ]
    out = deduped[cols].reset_index(drop=True)
    centroid_count = int(out["asal_geometri"].str.startswith("centroid").sum())

    out_path = PROCESSED_DIR / "faskes.geojson"
    out.to_file(out_path, driver="GeoJSON")
    print(f"  -> Bersih & tervalidasi: {len(out)} faskes (sebelum dedup={before_dedup}, hasil centroid poligon={centroid_count})")
    print("     Distribusi jenis:", out["jenis_faskes"].value_counts().to_dict())
    print("     Distribusi kecamatan:", out["kecamatan"].value_counts().to_dict())

    stats = {
        "count": len(out),
        "before_dedup": before_dedup,
        "centroid_count": centroid_count,
        "by_jenis": out["jenis_faskes"].value_counts().to_dict(),
    }
    return out, stats


def write_metadata_and_sources(
    st_batas: dict[str, Any],
    st_jalan: dict[str, Any],
    st_sekolah: dict[str, Any],
    st_faskes: dict[str, Any],
) -> None:
    """Tulis data/sumber_data.csv dan data/metadata.csv dengan 7 elemen wajib."""
    today = datetime.now().strftime("%Y-%m-%d")
    year_str = datetime.now().strftime("%Y")

    metadata_rows = [
        {
            "nama_dataset": "Batas Administrasi Kecamatan Kota Mojokerto",
            "nama_tabel": "batas_kecamatan",
            "sumber_produsen": "Badan Informasi Geospasial (BIG) - Ina-Geoportal Geoservices RBI (BATAS_KECAMATAN_AR)",
            "tahun_pengambilan": f"{year_str} (diambil {today})",
            "crs": "EPSG:4326 (WGS 84)",
            "tipe_geometri": "MULTIPOLYGON (PostGIS)",
            "kualitas_batasan": (
                f"Terdiri dari {st_batas['count']} kecamatan (Magersari, Kranggan, Prajurit Kulon); "
                f"geometri divalidasi (invalid sebelum={st_batas['invalid_before']}, sesudah={st_batas['invalid_after']}); "
                "nama Prajuritkulon diseragamkan menjadi Prajurit Kulon; luas dihitung ulang pada UTM Zone 49S (EPSG:32749)."
            ),
            "lisensi": "Data Resmi Pemerintah RI / BIG Geoservices RBI (atribusi BIG; periksa syarat redistribusi dataset BIG)",
            "jumlah_fitur": st_batas["count"],
            "url_sumber": BIG_KECAMATAN_URL,
        },
        {
            "nama_dataset": "Jaringan Jalan Kota Mojokerto",
            "nama_tabel": "jaringan_jalan",
            "sumber_produsen": "OpenStreetMap Contributors melalui Overpass API",
            "tahun_pengambilan": f"{year_str} (diambil {today})",
            "crs": "EPSG:4326 (WGS 84)",
            "tipe_geometri": "LINESTRING (PostGIS)",
            "kualitas_batasan": (
                f"{st_jalan['count']} segmen jalan ({st_jalan['total_km']} km) hasil pemotongan ketat ke batas 3 kecamatan "
                f"dari {st_jalan['raw_count']} segmen bbox; seluruh geometri valid (invalid={st_jalan['invalid_after']}); "
                "data crowdsourced OSM sehingga sebagian jalan lingkungan belum memiliki atribut nama atau permukaan lengkap."
            ),
            "lisensi": "Open Database License (ODbL 1.0) - © OpenStreetMap contributors",
            "jumlah_fitur": st_jalan["count"],
            "url_sumber": "https://www.openstreetmap.org (Overpass API)",
        },
        {
            "nama_dataset": "Sekolah (SD/SMP/SMA/SMK) Kota Mojokerto",
            "nama_tabel": "sekolah",
            "sumber_produsen": "OpenStreetMap Contributors melalui Overpass API",
            "tahun_pengambilan": f"{year_str} (diambil {today})",
            "crs": "EPSG:4326 (WGS 84)",
            "tipe_geometri": "POINT (PostGIS)",
            "kualitas_batasan": (
                f"{st_sekolah['count']} titik sekolah terverifikasi dalam 3 kecamatan (distribusi: {st_sekolah['by_jenjang']}); "
                f"{st_sekolah['centroid_count']} fitur poligon bangunan/area dikonversi menjadi centroid; "
                f"deduplikasi node-poligon dilakukan (dari {st_sekolah['before_dedup']} fitur); "
                "kelengkapan bergantung kontribusi OSM dan belum mencakup data kapasitas siswa/populasi usia sekolah."
            ),
            "lisensi": "Open Database License (ODbL 1.0) - © OpenStreetMap contributors",
            "jumlah_fitur": st_sekolah["count"],
            "url_sumber": "https://www.openstreetmap.org (Overpass API)",
        },
        {
            "nama_dataset": "Fasilitas Kesehatan (RS, Puskesmas, Klinik) Kota Mojokerto",
            "nama_tabel": "faskes",
            "sumber_produsen": "OpenStreetMap Contributors melalui Overpass API",
            "tahun_pengambilan": f"{year_str} (diambil {today})",
            "crs": "EPSG:4326 (WGS 84)",
            "tipe_geometri": "POINT (PostGIS)",
            "kualitas_batasan": (
                f"{st_faskes['count']} titik faskes dalam 3 kecamatan (distribusi: {st_faskes['by_jenis']}); "
                f"{st_faskes['centroid_count']} fitur poligon bangunan/area dikonversi menjadi centroid; "
                f"deduplikasi node-poligon dilakukan (dari {st_faskes['before_dedup']} fitur); "
                "catatan metodologis: jumlah fasilitas tidak cukup untuk menilai kecukupan layanan tanpa data populasi dan kapasitas tempat tidur/tenaga medis."
            ),
            "lisensi": "Open Database License (ODbL 1.0) - © OpenStreetMap contributors",
            "jumlah_fitur": st_faskes["count"],
            "url_sumber": "https://www.openstreetmap.org (Overpass API)",
        },
    ]

    meta_fields = [
        "nama_dataset",
        "nama_tabel",
        "sumber_produsen",
        "tahun_pengambilan",
        "crs",
        "tipe_geometri",
        "kualitas_batasan",
        "lisensi",
        "jumlah_fitur",
        "url_sumber",
    ]
    with (DATA_DIR / "metadata.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=meta_fields)
        writer.writeheader()
        writer.writerows(metadata_rows)

    # sumber_data.csv mencatat 7 elemen inti + catatan metode perolehan dan file mentah/olah
    sumber_rows = []
    file_map = {
        "batas_kecamatan": ("data/raw/big_batas_kecamatan_raw.geojson", "data/processed/batas_kecamatan.geojson", "ArcGIS REST API GeoJSON query (KDPKAB='35.76')"),
        "jaringan_jalan": ("data/raw/osm_jaringan_jalan_raw.json", "data/processed/jaringan_jalan.geojson", "Overpass API query highway + clip batas kecamatan"),
        "sekolah": ("data/raw/osm_sekolah_raw.json", "data/processed/sekolah.geojson", "Overpass API query school + centroid poligon + filter SD/SMP/SMA/SMK + clip"),
        "faskes": ("data/raw/osm_faskes_raw.json", "data/processed/faskes.geojson", "Overpass API query hospital/clinic/puskesmas + centroid poligon + clip"),
    }
    for r in metadata_rows:
        raw_f, proc_f, metode = file_map[r["nama_tabel"]]
        sumber_rows.append(
            {
                "nama_dataset": r["nama_dataset"],
                "sumber_produsen": r["sumber_produsen"],
                "tahun_pengambilan": r["tahun_pengambilan"],
                "crs": r["crs"],
                "tipe_geometri": r["tipe_geometri"],
                "kualitas_batasan": r["kualitas_batasan"],
                "lisensi": r["lisensi"],
                "metode_perolehan": metode,
                "url_sumber": r["url_sumber"],
                "file_mentah": raw_f,
                "file_olah": proc_f,
            }
        )

    sumber_fields = list(sumber_rows[0].keys())
    with (DATA_DIR / "sumber_data.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=sumber_fields)
        writer.writeheader()
        writer.writerows(sumber_rows)

    print(f"\n[OK] Metadata disimpan ke data/metadata.csv dan data/sumber_data.csv (tanggal {today}).")


def main() -> None:
    batas_gdf, st_batas = fetch_batas_kecamatan()
    _, st_jalan = fetch_jaringan_jalan(batas_gdf)
    _, st_sekolah = fetch_sekolah(batas_gdf)
    _, st_faskes = fetch_faskes(batas_gdf)
    write_metadata_and_sources(st_batas, st_jalan, st_sekolah, st_faskes)
    print("\n=== SELESAI PENGUMPULAN & VALIDASI DATA ===")


if __name__ == "__main__":
    main()
