"""
Skrip Pembuatan Diagram ERD (docs/erd_database.png) dan Diagram Arsitektur Sistem
(docs/arsitektur_sistem.png) berbasis Matplotlib resolusi tinggi (300 DPI).
"""

from __future__ import annotations

from pathlib import Path
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

ROOT_DIR = Path(__file__).resolve().parent.parent
DOCS_DIR = ROOT_DIR / "docs"
DOCS_DIR.mkdir(parents=True, exist_ok=True)

NAVY = "#0F2942"
TEAL = "#0E7C7B"
TEAL_LIGHT = "#E6F4F3"
BLUE = "#1F6F9F"
BLUE_LIGHT = "#EBF4FA"
AMBER = "#C97A1B"
AMBER_LIGHT = "#FDF3E6"
SLATE = "#334155"
BORDER = "#94A3B8"
BG = "#F8FAFC"
WHITE = "#FFFFFF"


def draw_table_box(
    ax,
    x: float,
    y: float,
    w: float,
    title: str,
    subtitle: str,
    header_color: str,
    fields: list[tuple[str, str, str]],
) -> tuple[float, float, float, float]:
    """Gambar kotak tabel ERD dengan header berwarna dan daftar kolom (key, nama, tipe)."""
    row_h = 0.29
    header_h = 0.62
    pad_bottom = 0.14
    h = header_h + len(fields) * row_h + pad_bottom

    # Shadow ringan
    shadow = FancyBboxPatch(
        (x + 0.05, y - h - 0.05),
        w,
        h,
        boxstyle="round,pad=0.02,rounding_size=0.12",
        facecolor="#CBD5E1",
        edgecolor="none",
        alpha=0.45,
        zorder=1,
    )
    ax.add_patch(shadow)

    # Badan tabel
    body = FancyBboxPatch(
        (x, y - h),
        w,
        h,
        boxstyle="round,pad=0.02,rounding_size=0.12",
        facecolor=WHITE,
        edgecolor=header_color,
        linewidth=1.6,
        zorder=2,
    )
    ax.add_patch(body)

    # Header tabel
    header = FancyBboxPatch(
        (x, y - header_h),
        w,
        header_h,
        boxstyle="round,pad=0.02,rounding_size=0.12",
        facecolor=header_color,
        edgecolor=header_color,
        linewidth=1.0,
        zorder=3,
    )
    ax.add_patch(header)
    # Tutup sudut bawah header agar rata
    ax.add_patch(
        plt.Rectangle((x - 0.01, y - header_h - 0.02), w + 0.02, 0.14, facecolor=header_color, edgecolor="none", zorder=3)
    )

    ax.text(
        x + 0.14,
        y - 0.24,
        title,
        fontsize=10.5,
        fontweight="bold",
        color=WHITE,
        va="center",
        ha="left",
        family="DejaVu Sans",
        zorder=4,
    )
    ax.text(
        x + 0.14,
        y - 0.48,
        subtitle,
        fontsize=7.6,
        color="#E2E8F0",
        va="center",
        ha="left",
        family="DejaVu Sans",
        zorder=4,
    )

    # Daftar kolom
    for i, (badge, col_name, col_type) in enumerate(fields):
        ry = y - header_h - 0.20 - i * row_h
        if i > 0:
            ax.plot([x + 0.06, x + w - 0.06], [ry + row_h / 2, ry + row_h / 2], color="#E2E8F0", linewidth=0.7, zorder=3)
        if badge:
            badge_bg = "#FEF3C7" if badge == "PK" else ("#DBEAFE" if badge == "FK" else "#D1FAE5")
            badge_fg = "#92400E" if badge == "PK" else ("#1E40AF" if badge == "FK" else "#065F46")
            ax.text(
                x + 0.12,
                ry,
                badge,
                fontsize=6.8,
                fontweight="bold",
                color=badge_fg,
                va="center",
                ha="left",
                family="DejaVu Sans Mono",
                bbox=dict(boxstyle="round,pad=0.16", facecolor=badge_bg, edgecolor="none"),
                zorder=4,
            )
            name_x = x + 0.62
        else:
            name_x = x + 0.14

        ax.text(
            name_x,
            ry,
            col_name,
            fontsize=8.0,
            fontweight="bold" if badge in {"PK", "GiST"} else "normal",
            color="#0F172A",
            va="center",
            ha="left",
            family="DejaVu Sans Mono",
            zorder=4,
        )
        ax.text(
            x + w - 0.12,
            ry,
            col_type,
            fontsize=7.3,
            color="#475569",
            va="center",
            ha="right",
            family="DejaVu Sans Mono",
            zorder=4,
        )

    return (x, y - h, w, h)


def generate_erd() -> Path:
    fig, ax = plt.subplots(figsize=(15.5, 10.2), dpi=300)
    fig.patch.set_facecolor(BG)
    ax.set_facecolor(BG)
    ax.set_xlim(0, 16)
    ax.set_ylim(0, 10.6)
    ax.axis("off")

    # Judul & Subjudul
    ax.text(
        0.4,
        10.22,
        "ENTITY-RELATIONSHIP DIAGRAM (ERD) — DATABASE POSTGIS iig_mojokerto",
        fontsize=14.5,
        fontweight="bold",
        color=NAVY,
        family="DejaVu Sans",
    )
    ax.text(
        0.4,
        9.86,
        "Empat Tabel Spasial (SRID 4326, Primary Key id, GiST Spatial Index, Valid Geometry Constraint) + Tabel Nonspasial metadata_dataset",
        fontsize=9.2,
        color=SLATE,
        family="DejaVu Sans",
    )

    # 1. batas_kecamatan (Pusat Atas)
    draw_table_box(
        ax,
        x=0.5,
        y=9.35,
        w=5.1,
        title="batas_kecamatan",
        subtitle="Spasial · MultiPolygon (EPSG:4326) · BIG RBI",
        header_color=NAVY,
        fields=[
            ("PK", "id", "SERIAL"),
            ("UQ", "kode_kecamatan", "VARCHAR(20)"),
            ("UQ", "nama_kecamatan", "VARCHAR(100)"),
            ("", "kota", "VARCHAR(100)"),
            ("", "provinsi", "VARCHAR(100)"),
            ("", "luas_km2", "NUMERIC(10,4)"),
            ("", "sumber", "VARCHAR(150)"),
            ("GiST", "geom", "MultiPolygon,4326"),
        ],
    )

    # 2. metadata_dataset (Kanan Atas - Nonspasial)
    draw_table_box(
        ax,
        x=10.05,
        y=9.35,
        w=5.45,
        title="metadata_dataset",
        subtitle="Nonspasial · Katalog 7 Elemen Metadata Wajib",
        header_color=AMBER,
        fields=[
            ("PK", "id", "SERIAL"),
            ("", "nama_dataset", "VARCHAR(200)"),
            ("UQ", "nama_tabel", "VARCHAR(100)"),
            ("", "sumber_produsen", "TEXT"),
            ("", "tahun_pengambilan", "VARCHAR(100)"),
            ("", "crs / tipe_geometri", "VARCHAR(50)"),
            ("", "kualitas_batasan", "TEXT"),
            ("", "lisensi", "TEXT"),
            ("", "jumlah_fitur / url", "INT / TEXT"),
        ],
    )

    # 3. jaringan_jalan (Kiri Bawah)
    draw_table_box(
        ax,
        x=0.45,
        y=4.85,
        w=4.75,
        title="jaringan_jalan",
        subtitle="Spasial · LineString (EPSG:4326) · OSM",
        header_color=BLUE,
        fields=[
            ("PK", "id", "SERIAL"),
            ("FK", "kecamatan_id", "INT -> batas_kec"),
            ("", "osm_id", "BIGINT"),
            ("", "nama_jalan", "VARCHAR(200)"),
            ("", "kelas_jalan", "VARCHAR(50)"),
            ("", "tipe_highway", "VARCHAR(50)"),
            ("", "permukaan / satu_arah", "VARCHAR"),
            ("", "panjang_m", "NUMERIC(12,2)"),
            ("", "kecamatan / sumber", "VARCHAR"),
            ("GiST", "geom", "LineString,4326"),
        ],
    )

    # 4. sekolah (Tengah Bawah)
    draw_table_box(
        ax,
        x=5.65,
        y=4.85,
        w=4.75,
        title="sekolah",
        subtitle="Spasial · Point (EPSG:4326) · OSM (SD-SMK)",
        header_color=TEAL,
        fields=[
            ("PK", "id", "SERIAL"),
            ("FK", "kecamatan_id", "INT -> batas_kec"),
            ("", "osm_id", "BIGINT"),
            ("", "nama", "VARCHAR(200)"),
            ("", "jenjang", "SD|SMP|SMA|SMK"),
            ("", "status_sekolah", "VARCHAR(30)"),
            ("", "alamat", "TEXT"),
            ("", "kecamatan", "VARCHAR(100)"),
            ("", "asal_geometri", "VARCHAR(30)"),
            ("GiST", "geom", "Point,4326"),
        ],
    )

    # 5. faskes (Kanan Bawah)
    draw_table_box(
        ax,
        x=10.85,
        y=4.85,
        w=4.70,
        title="faskes",
        subtitle="Spasial · Point (EPSG:4326) · OSM (RS/Pusk/Klinik)",
        header_color="#991B1B",
        fields=[
            ("PK", "id", "SERIAL"),
            ("FK", "kecamatan_id", "INT -> batas_kec"),
            ("", "osm_id", "BIGINT"),
            ("", "nama", "VARCHAR(200)"),
            ("", "jenis_faskes", "RS|Puskesmas|Klinik"),
            ("", "operator", "VARCHAR(150)"),
            ("", "alamat", "TEXT"),
            ("", "kecamatan", "VARCHAR(100)"),
            ("", "asal_geometri", "VARCHAR(30)"),
            ("GiST", "geom", "Point,4326"),
        ],
    )

    # Garis Relasi 1-to-Many dari batas_kecamatan ke 3 tabel spasial
    # Bus line di y = 5.45
    bus_y = 5.45
    origin_x = 3.05
    origin_y = 6.27  # bawah batas_kecamatan

    # Garis vertikal turun dari batas_kecamatan ke bus
    ax.plot([origin_x, origin_x], [origin_y, bus_y], color=NAVY, linewidth=2.0, zorder=5)
    # Tanda kardinalitas '1' dekat batas_kecamatan
    ax.plot([origin_x - 0.14, origin_x + 0.14], [origin_y - 0.14, origin_y - 0.14], color=NAVY, linewidth=2.0, zorder=5)
    ax.text(origin_x + 0.18, origin_y - 0.22, "1", fontsize=9.5, fontweight="bold", color=NAVY)

    # Garis horizontal bus dari x=2.82 ke x=13.20
    targets = [
        (2.82, "jaringan_jalan (N)", BLUE),
        (8.02, "sekolah (N)", TEAL),
        (13.20, "faskes (N)", "#991B1B"),
    ]
    ax.plot([2.82, 13.20], [bus_y, bus_y], color=NAVY, linewidth=2.0, zorder=5)

    for tx, lbl, col in targets:
        ax.plot([tx, tx], [bus_y, 4.87], color=col, linewidth=2.0, zorder=5)
        # Crow's foot (N) di atas kotak anak
        ax.plot([tx, tx - 0.15], [5.05, 4.87], color=col, linewidth=1.8, zorder=5)
        ax.plot([tx, tx + 0.15], [5.05, 4.87], color=col, linewidth=1.8, zorder=5)
        ax.text(tx + 0.16, 5.10, "0..N", fontsize=8.5, fontweight="bold", color=col)

    ax.text(
        6.9,
        5.73,
        "Relasi Referensial (FK kecamatan_id -> batas_kecamatan.id) & Spasial ST_Intersects",
        fontsize=8.2,
        fontweight="bold",
        color=NAVY,
        ha="center",
        bbox=dict(boxstyle="round,pad=0.26", facecolor=TEAL_LIGHT, edgecolor=TEAL, linewidth=0.9),
        zorder=6,
    )

    # Relasi Spasial ST_DWithin antara sekolah dan faskes (di bagian bawah)
    arr_prox = FancyArrowPatch(
        (10.42, 1.55),
        (10.83, 1.55),
        arrowstyle="<->",
        mutation_scale=14,
        color="#B45309",
        linewidth=1.8,
        linestyle="--",
        zorder=6,
    )
    ax.add_patch(arr_prox)
    ax.text(
        10.62,
        1.12,
        "ST_DWithin\n(500–3000 m)",
        fontsize=7.6,
        fontweight="bold",
        color="#B45309",
        ha="center",
        va="top",
        bbox=dict(boxstyle="round,pad=0.22", facecolor=AMBER_LIGHT, edgecolor=AMBER, linewidth=0.8),
        zorder=6,
    )

    # Garis putus-putus dokumentasi dari metadata_dataset ke batas_kecamatan / sistem
    arr_meta = FancyArrowPatch(
        (9.98, 7.65),
        (5.68, 7.65),
        arrowstyle="-|>",
        mutation_scale=14,
        color=AMBER,
        linewidth=1.6,
        linestyle=":",
        zorder=5,
    )
    ax.add_patch(arr_meta)
    ax.text(
        7.82,
        8.28,
        "mendokumentasikan 4 tabel spasial\n(nama_tabel: batas_kecamatan,\njaringan_jalan, sekolah, faskes)",
        fontsize=7.6,
        color="#92400E",
        ha="center",
        va="center",
        bbox=dict(boxstyle="round,pad=0.28", facecolor=AMBER_LIGHT, edgecolor=AMBER, linewidth=0.8),
        zorder=6,
    )

    # Footer / Legenda
    ax.text(
        0.45,
        0.38,
        "Legenda:  [PK] Primary Key (id SERIAL)   |   [FK] Foreign Key (kecamatan_id)   |   [UQ] Unique Constraint   |   [GiST] PostGIS Spatial Index pada kolom geom (SRID 4326)   |   CHECK (ST_IsValid(geom)) aktif di semua tabel spasial.",
        fontsize=8.0,
        color=SLATE,
        family="DejaVu Sans",
        bbox=dict(boxstyle="round,pad=0.32", facecolor=WHITE, edgecolor=BORDER, linewidth=0.9),
    )

    out_path = DOCS_DIR / "erd_database.png"
    fig.savefig(out_path, dpi=300, bbox_inches="tight", facecolor=BG)
    plt.close(fig)
    print(f"[OK] ERD disimpan ke {out_path}")
    return out_path


def draw_arch_box(ax, x, y, w, h, title, lines, bg, edge, title_color=NAVY, badge=None):
    shadow = FancyBboxPatch(
        (x + 0.06, y - 0.06),
        w,
        h,
        boxstyle="round,pad=0.04,rounding_size=0.16",
        facecolor="#CBD5E1",
        edgecolor="none",
        alpha=0.45,
        zorder=1,
    )
    ax.add_patch(shadow)
    box = FancyBboxPatch(
        (x, y),
        w,
        h,
        boxstyle="round,pad=0.04,rounding_size=0.16",
        facecolor=bg,
        edgecolor=edge,
        linewidth=1.8,
        zorder=2,
    )
    ax.add_patch(box)

    if badge:
        ax.text(
            x + 0.22,
            y + h - 0.22,
            badge,
            fontsize=7.2,
            fontweight="bold",
            color=WHITE,
            va="center",
            ha="left",
            bbox=dict(boxstyle="round,pad=0.18", facecolor=edge, edgecolor="none"),
            zorder=4,
        )
        title_y = y + h - 0.48
    else:
        title_y = y + h - 0.34

    ax.text(
        x + w / 2,
        title_y,
        title,
        fontsize=10.6,
        fontweight="bold",
        color=title_color,
        va="center",
        ha="center",
        family="DejaVu Sans",
        zorder=4,
    )
    ax.text(
        x + w / 2,
        y + (title_y - y) / 2 - 0.08,
        "\n".join(lines),
        fontsize=8.1,
        color=SLATE,
        va="center",
        ha="center",
        linespacing=1.40,
        family="DejaVu Sans",
        zorder=4,
    )


def generate_architecture() -> Path:
    fig, ax = plt.subplots(figsize=(14.0, 9.6), dpi=300)
    fig.patch.set_facecolor(BG)
    ax.set_facecolor(BG)
    ax.set_xlim(0, 14)
    ax.set_ylim(0, 10.2)
    ax.axis("off")

    # Header mengikuti gaya slide panduan resmi
    ax.text(
        0.5,
        9.72,
        "ARSITEKTUR SISTEM — MINI GEOPORTAL FASILITAS PUBLIK KOTA MOJOKERTO",
        fontsize=14.0,
        fontweight="bold",
        color=NAVY,
        family="DejaVu Sans",
    )
    ax.text(
        0.5,
        9.36,
        "Mengacu pada diagram resmi panduan tugas IIG: Dari sumber data terbuka sampai pengguna melalui dua jalur layanan dari database PostGIS yang sama.",
        fontsize=9.0,
        color=SLATE,
        family="DejaVu Sans",
    )

    # Layer 1: SUMBER DATA TERBUKA
    draw_arch_box(
        ax,
        x=2.2,
        y=7.65,
        w=9.6,
        h=1.28,
        title="1. SUMBER DATA TERBUKA & RESMI",
        lines=[
            "BIG Geoservices RBI (BATAS_KECAMATAN_AR — 3 Kecamatan Kota Mojokerto)",
            "OpenStreetMap Overpass API (Jaringan Jalan, Sekolah SD–SMK, Faskes RS/Puskesmas/Klinik · ODbL 1.0)",
        ],
        bg=BLUE_LIGHT,
        edge=BLUE,
        badge="DATA SOURCE",
    )

    # Panah 1 -> 2
    ax.annotate(
        "",
        xy=(7.0, 7.12),
        xytext=(7.0, 7.62),
        arrowprops=dict(arrowstyle="-|>", color=TEAL, lw=2.4, mutation_scale=16),
    )

    # Layer 2: PERSIAPAN & VALIDASI
    draw_arch_box(
        ax,
        x=2.2,
        y=5.75,
        w=9.6,
        h=1.32,
        title="2. PERSIAPAN, PEMBERSIHAN & VALIDASI DATA",
        lines=[
            "Python (GeoPandas + Shapely + Pyogrio) · scripts/01_fetch_and_clean_data.py",
            "Clip 3 Kecamatan · Perbaikan Geometri (make_valid) · Konversi Poligon->Centroid · Penyeragaman CRS EPSG:4326",
            "Standardisasi Atribut snake_case · Pencatatan data/sumber_data.csv & data/metadata.csv (7 Elemen Wajib)",
        ],
        bg="#F1F5F9",
        edge="#475569",
        badge="ETL & QA",
    )

    # Panah 2 -> 3
    ax.annotate(
        "",
        xy=(7.0, 5.20),
        xytext=(7.0, 5.72),
        arrowprops=dict(arrowstyle="-|>", color=TEAL, lw=2.4, mutation_scale=16),
    )

    # Layer 3: POSTGRESQL + POSTGIS (Pusat)
    draw_arch_box(
        ax,
        x=1.8,
        y=3.65,
        w=10.4,
        h=1.50,
        title="3. POSTGRESQL 19 + POSTGIS 3.7.0 (Database: iig_mojokerto · Port 5434)",
        lines=[
            "4 Tabel Spasial (batas_kecamatan, jaringan_jalan, sekolah, faskes) — PK id · FK kecamatan_id · GiST Index · SRID 4326",
            "1 Tabel Nonspasial (metadata_dataset) · Spatial SQL (COUNT + ST_Intersects, Filter Wilayah, ST_DWithin, KNN <->)",
            "Backup & Reproduksibilitas: database/create_tables.sql · database/queries.sql · database/backup.dump (pg_dump)",
        ],
        bg=TEAL_LIGHT,
        edge=TEAL,
        title_color=NAVY,
        badge="SINGLE SOURCE OF TRUTH",
    )

    # Cabang Dua Jalur
    ax.plot([7.0, 7.0], [3.62, 3.18], color=TEAL, linewidth=2.4)
    ax.plot([3.55, 10.45], [3.18, 3.18], color=TEAL, linewidth=2.4)
    ax.annotate(
        "",
        xy=(3.55, 2.74),
        xytext=(3.55, 3.18),
        arrowprops=dict(arrowstyle="-|>", color=TEAL, lw=2.4, mutation_scale=16),
    )
    ax.annotate(
        "",
        xy=(10.45, 2.74),
        xytext=(10.45, 3.18),
        arrowprops=dict(arrowstyle="-|>", color=TEAL, lw=2.4, mutation_scale=16),
    )

    # Jalur Kiri: APLIKASI PYTHON / STREAMLIT
    draw_arch_box(
        ax,
        x=0.45,
        y=0.92,
        w=6.15,
        h=1.80,
        title="4A. APLIKASI WEBGIS PYTHON + STREAMLIT",
        lines=[
            "URL Lokal: http://localhost:8501 (app/app.py)",
            "SQLAlchemy + psycopg2 -> Query Dinamis PostGIS",
            "Peta Folium Interaktif · Filter Wilayah & Kategori",
            "Slider Radius 500–3000 m · Statistik · Unduh CSV/GeoJSON · Metadata",
        ],
        bg=WHITE,
        edge=BLUE,
        badge="JALUR 1: PORTAL WEB",
    )

    # Jalur Kanan: GEOSERVER -> WMS/WMTS/WFS -> QGIS
    draw_arch_box(
        ax,
        x=7.40,
        y=0.92,
        w=6.15,
        h=1.80,
        title="4B. GEOSERVER 2.28.6 -> WMS / WMTS / WFS",
        lines=[
            "URL Lokal: http://localhost:8080/geoserver (Workspace: mojokerto_iig)",
            "PostGIS Store -> batas_kecamatan, faskes, sekolah, jaringan_jalan",
            "Standar OGC Interoperabel (WMS 1.1.1/1.3.0 · WMTS · WFS 1.0/2.0)",
            "Uji Klien Desktop GIS: QGIS 3.44 (Visualisasi Peta & Atribut WFS)",
        ],
        bg=WHITE,
        edge=AMBER,
        badge="JALUR 2: LAYANAN OGC",
    )

    # Badge Footer sesuai slide resmi
    pill = FancyBboxPatch(
        (3.7, 0.20),
        6.6,
        0.46,
        boxstyle="round,pad=0.04,rounding_size=0.22",
        facecolor=NAVY,
        edgecolor="none",
        zorder=4,
    )
    ax.add_patch(pill)
    ax.text(
        7.0,
        0.43,
        "DUA JALUR LAYANAN DARI DATABASE POSTGIS YANG SAMA",
        fontsize=9.4,
        fontweight="bold",
        color=WHITE,
        ha="center",
        va="center",
        family="DejaVu Sans",
        zorder=5,
    )

    out_path = DOCS_DIR / "arsitektur_sistem.png"
    fig.savefig(out_path, dpi=300, bbox_inches="tight", facecolor=BG)
    plt.close(fig)
    print(f"[OK] Diagram arsitektur disimpan ke {out_path}")
    return out_path


if __name__ == "__main__":
    generate_erd()
    generate_architecture()
