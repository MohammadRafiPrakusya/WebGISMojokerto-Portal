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
        "ST_DWithin\n(0–3000 m)",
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

    ax.text(
        0.5,
        9.72,
        "ARSITEKTUR SISTEM 3 LAPIS — GEOPORTAL FASILITAS UMUM KOTA MOJOKERTO",
        fontsize=13.5,
        fontweight="bold",
        color=NAVY,
        family="DejaVu Sans",
    )
    ax.text(
        0.5,
        9.36,
        "Desain SDI 3-Tier (Data Layer · Service & Logic Layer · Presentation Layer) dengan dua jalur layanan dari PostGIS yang sama.",
        fontsize=8.8,
        color=SLATE,
        family="DejaVu Sans",
    )

    # Band latar belakang untuk menegaskan 3 Lapis Arsitektur
    tiers = [
        (6.45, 2.65, "#EFF6FF", "#93C5FD", "LAPIS 1\nDATA LAYER"),
        (3.45, 2.70, "#ECFDF5", "#6EE7B7", "LAPIS 2\nSERVICE & LOGIC"),
        (0.45, 2.70, "#F8FAFC", "#CBD5E1", "LAPIS 3\nPRESENTATION"),
    ]
    for ty, th, tbg, tedge, tlbl in tiers:
        band = FancyBboxPatch(
            (0.35, ty),
            13.3,
            th,
            boxstyle="round,pad=0.04,rounding_size=0.18",
            facecolor=tbg,
            edgecolor=tedge,
            linewidth=1.2,
            linestyle="--",
            zorder=0,
        )
        ax.add_patch(band)
        ax.text(
            0.55,
            ty + th / 2,
            tlbl,
            fontsize=8.2,
            fontweight="bold",
            color=NAVY,
            va="center",
            ha="left",
            family="DejaVu Sans",
            zorder=2,
        )

    # LAPIS 1: SUMBER DATA + ETL + POSTGIS (Lokal & Cloud)
    draw_arch_box(
        ax,
        x=2.15,
        y=7.86,
        w=5.15,
        h=1.12,
        title="Sumber Data Terbuka & ETL Python",
        lines=[
            "BIG RBI (BATAS_KECAMATAN_AR) & OSM Overpass API",
            "scripts/01_fetch_and_clean_data.py (GeoPandas/Shapely)",
            "Clip 3 Kec. · Centroid · EPSG:4326 · 7 Elemen Metadata",
        ],
        bg=WHITE,
        edge=BLUE,
        badge="AKUISISI & QA DATA",
    )
    draw_arch_box(
        ax,
        x=7.75,
        y=7.86,
        w=5.65,
        h=1.12,
        title="Skema & Reproduksibilitas Basis Data",
        lines=[
            "database/create_tables.sql · queries.sql · qa_akhir.sql",
            "Backup: pg_dump -Fc -> database/backup.dump",
            "Sinkronisasi Cloud: scripts/07_upload_to_supabase.py",
        ],
        bg=WHITE,
        edge="#475569",
        badge="DDL & BACKUP",
    )
    draw_arch_box(
        ax,
        x=2.15,
        y=6.56,
        w=11.25,
        h=0.94,
        title="PostgreSQL 19 + PostGIS 3.7.0 (Lokal: iig_mojokerto:5434  &  Cloud: Supabase PostGIS)",
        lines=[
            "4 Tabel Spasial (batas_kecamatan, jaringan_jalan, sekolah, faskes) [PK, FK, GiST, CHECK] + metadata_dataset",
        ],
        bg=TEAL_LIGHT,
        edge=TEAL,
        title_color=NAVY,
        badge="SINGLE SOURCE OF TRUTH",
    )
    ax.annotate("", xy=(4.7, 7.53), xytext=(4.7, 7.83), arrowprops=dict(arrowstyle="-|>", color=TEAL, lw=2.0))
    ax.annotate("", xy=(10.5, 7.53), xytext=(10.5, 7.83), arrowprops=dict(arrowstyle="-|>", color=TEAL, lw=2.0))

    # LAPIS 2: SERVICE & LOGIC LAYER (Jalur A WebGIS + Jalur B GeoServer OGC)
    draw_arch_box(
        ax,
        x=2.15,
        y=3.70,
        w=5.35,
        h=2.22,
        title="Jalur A: Modul Query Spasial Python",
        lines=[
            "app/db.py (SQLAlchemy 2.1 + psycopg2 + st.secrets + SSL)",
            "• COUNT + ST_Intersects()  (Rekap & Kepadatan Kecamatan)",
            "• ST_DWithin(geography)    (Cakupan Radius Faskes 0–3.000 m)",
            "• ST_Buffer(geography)     (Zona Buffer Dinamis Real-Time)",
            "• Operator KNN (<->)       (Konektivitas Jalan Terdekat)",
        ],
        bg=WHITE,
        edge=BLUE,
        badge="APP LOGIC ENGINE",
    )
    draw_arch_box(
        ax,
        x=7.90,
        y=3.70,
        w=5.50,
        h=2.22,
        title="Jalur B: GeoServer 2.28.6 (mojokerto_iig)",
        lines=[
            "Port 8080 (JRE 17) · Store PostGIS iig_mojokerto (EPSG:4326)",
            "• WMS 1.1.1 / 1.3.0 : GetCapabilities, GetMap, GetFeatureInfo",
            "• WMTS 1.0.0 (GWC)  : TileMatrixSet EPSG:4326",
            "• WFS 2.0.0         : GetFeature (GML & GeoJSON)",
            "• Kartografi SLD 1.0: 4 Style di geoserver/styles/*.sld",
        ],
        bg=WHITE,
        edge=AMBER,
        badge="OGC STANDARDS SERVER",
    )
    ax.annotate("", xy=(4.8, 5.95), xytext=(4.8, 6.56), arrowprops=dict(arrowstyle="-|>", color=TEAL, lw=2.2))
    ax.annotate("", xy=(10.6, 5.95), xytext=(10.6, 6.56), arrowprops=dict(arrowstyle="-|>", color=TEAL, lw=2.2))

    # LAPIS 3: PRESENTATION & CLIENT LAYER
    draw_arch_box(
        ax,
        x=2.15,
        y=0.68,
        w=5.35,
        h=2.22,
        title="Aplikasi WebGIS Streamlit + Folium",
        lines=[
            "Lokal: http://localhost:8501  |  Cloud: Streamlit Community Cloud",
            "• Beranda Fullscreen + Pencarian + Popup Modal Kelompok 6",
            "• Peta Interaktif + Kontrol 4 Layer + Simbol Custom + FlyTo Instan",
            "• Daftar Fasilitas & Unduhan CSV / GeoJSON + Analisis Spasial",
            "• Responsif Desktop (>=901px Header) & Mobile (<=900px Sidebar)",
        ],
        bg=WHITE,
        edge=NAVY,
        badge="KLIEN PORTAL WEB",
    )
    draw_arch_box(
        ax,
        x=7.90,
        y=0.68,
        w=5.50,
        h=2.22,
        title="Klien Interoperabel Multi-Platform OGC",
        lines=[
            "Teruji aktual pada ≥ 2 Klien Independen:",
            "1. QGIS Desktop 3.44.10 (WMS/WMTS + WFS Tabel Atribut Lengkap)",
            "   Proyek siap buka: geoserver/uji_layanan_mojokerto.qgz",
            "2. OpenLayers Web Client (Browser WMS Overlay + GetFeatureInfo)",
            "3. Python HTTP/Requests Client (Otomatisasi QA & Benchmark P95)",
        ],
        bg=WHITE,
        edge=TEAL,
        badge="KLIEN OGC MULTI-KLIEN",
    )
    ax.annotate("", xy=(4.8, 2.94), xytext=(4.8, 3.68), arrowprops=dict(arrowstyle="-|>", color=NAVY, lw=2.2))
    ax.annotate("", xy=(10.6, 2.94), xytext=(10.6, 3.68), arrowprops=dict(arrowstyle="-|>", color=NAVY, lw=2.2))

    out_path = DOCS_DIR / "arsitektur_sistem.png"
    fig.savefig(out_path, dpi=300, bbox_inches="tight", facecolor=BG)
    plt.close(fig)
    print(f"[OK] Diagram arsitektur 3 lapis disimpan ke {out_path}")
    return out_path


def generate_wireframe() -> Path:
    """Bangkitkan diagram wireframe desain antarmuka Geoportal (Beranda, Peta, Analisis)."""
    fig, ax = plt.subplots(figsize=(14.5, 5.8), dpi=300)
    fig.patch.set_facecolor(BG)
    ax.set_facecolor(BG)
    ax.set_xlim(0, 14.5)
    ax.set_ylim(0, 5.8)
    ax.axis("off")

    ax.text(
        0.35, 5.45,
        "WIREFRAME DESAIN ANTARMUKA — GEOPORTAL FASILITAS UMUM KOTA MOJOKERTO",
        fontsize=12.5, fontweight="bold", color=NAVY, family="DejaVu Sans",
    )
    ax.text(
        0.35, 5.14,
        "Rancangan tiga layar utama (Material 3 Civic Design) serta adaptasi responsif Desktop (Header Atas) dan Mobile (Sidebar Drawer).",
        fontsize=8.3, color=SLATE, family="DejaVu Sans",
    )

    def frame(x, y, w, h, title):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.12",
                                    facecolor=WHITE, edgecolor=NAVY, linewidth=1.4, zorder=1))
        ax.add_patch(FancyBboxPatch((x, y + h - 0.38), w, 0.38, boxstyle="round,pad=0.02,rounding_size=0.10",
                                    facecolor=NAVY, edgecolor=NAVY, linewidth=1.0, zorder=2))
        ax.text(x + 0.14, y + h - 0.19, title, fontsize=8.3, fontweight="bold", color=WHITE, va="center", zorder=3)

    # Panel A: BERANDA (100vh)
    frame(0.35, 0.35, 4.35, 4.55, "A. BERANDA (?page=home)")
    ax.add_patch(plt.Rectangle((0.50, 4.08), 4.05, 0.34, facecolor="#1E293B", alpha=0.85, zorder=2))
    ax.text(0.60, 4.25, "[Logo] Geoportal   | Beranda · Peta · Analisis", fontsize=6.6, color=WHITE, va="center", zorder=3)
    ax.add_patch(FancyBboxPatch((0.55, 1.55), 3.95, 2.38, boxstyle="round,pad=0.02,rounding_size=0.10",
                                facecolor="#E2E8F0", edgecolor=BLUE, linewidth=1.0, zorder=2))
    ax.text(2.52, 3.60, "Badge Wilayah Mojokerto (3 Kec.)", fontsize=6.5, color=NAVY, ha="center", zorder=3)
    ax.text(2.52, 3.25, "JUDUL HERO & DESKRIPSI", fontsize=8.2, fontweight="bold", color=NAVY, ha="center", zorder=3)
    ax.add_patch(plt.Rectangle((0.75, 2.52), 2.70, 0.38, facecolor=WHITE, edgecolor=BORDER, zorder=3))
    ax.add_patch(plt.Rectangle((3.52, 2.52), 0.78, 0.38, facecolor=NAVY, zorder=3))
    ax.text(2.10, 2.71, "Searchbar (?page=peta&q=...)", fontsize=6.3, color=MUTED if 'MUTED' in globals() else SLATE, ha="center", va="center", zorder=4)
    ax.text(3.91, 2.71, "Cari", fontsize=6.5, fontweight="bold", color=WHITE, ha="center", va="center", zorder=4)
    for idx_b, lbl_b in enumerate(["RS/Pusk", "Sekolah", "Analisis"]):
        ax.add_patch(FancyBboxPatch((0.75 + idx_b * 1.22, 2.02), 1.12, 0.30, boxstyle="round,pad=0.01,rounding_size=0.12",
                                    facecolor=WHITE, edgecolor=BORDER, zorder=3))
        ax.text(1.31 + idx_b * 1.22, 2.17, lbl_b, fontsize=6.1, color=NAVY, ha="center", va="center", zorder=4)
    for k_i, k_lbl in enumerate(["39\nFasilitas", "3\nKecamatan", "4\nLayer"]):
        ax.add_patch(FancyBboxPatch((0.55 + k_i * 1.35, 0.85), 1.25, 0.56, boxstyle="round,pad=0.01,rounding_size=0.08",
                                    facecolor="#F1F5F9", edgecolor=BORDER, zorder=2))
        ax.text(1.17 + k_i * 1.35, 1.13, k_lbl, fontsize=6.4, fontweight="bold", color=NAVY, ha="center", va="center", zorder=3)
    ax.add_patch(FancyBboxPatch((1.35, 0.45), 2.35, 0.28, boxstyle="round,pad=0.01,rounding_size=0.10",
                                facecolor=NAVY, edgecolor="none", zorder=2))
    ax.text(2.52, 0.59, "Tombol Modal Popup Kelompok 6", fontsize=6.2, color=WHITE, ha="center", va="center", zorder=3)

    # Panel B: PETA INTERAKTIF (Desktop + Floating Panel + Mobile)
    frame(4.95, 0.35, 4.70, 4.55, "B. PETA INTERAKTIF (?page=peta)")
    ax.add_patch(plt.Rectangle((5.10, 4.15), 4.40, 0.28, facecolor=NAVY, zorder=2))
    ax.text(5.20, 4.29, "Header Terpadu (Desktop) | Sidebar >> (Mobile)", fontsize=6.4, color=WHITE, va="center", zorder=3)
    for ci, cl in enumerate(["Semua", "Kesehatan", "Pendidikan", "Radius"]):
        ax.add_patch(FancyBboxPatch((5.10 + ci * 1.08, 3.80), 1.00, 0.24, boxstyle="round,pad=0.01,rounding_size=0.10",
                                    facecolor=TEAL_LIGHT, edgecolor=TEAL, zorder=2))
        ax.text(5.60 + ci * 1.08, 3.92, cl, fontsize=6.0, color=NAVY, ha="center", va="center", zorder=3)
    # Map canvas + Floating panel
    ax.add_patch(plt.Rectangle((5.10, 1.50), 4.40, 2.20, facecolor="#DCFCE7", edgecolor=BORDER, zorder=2))
    ax.text(6.30, 2.65, "Kanvas Peta Folium\n(Full-Width)\nSimbol Medkit & Toga\nBuffer & Batas Satelit", fontsize=6.8, color=SLATE, ha="center", va="center", zorder=3)
    ax.add_patch(FancyBboxPatch((7.60, 1.60), 1.80, 2.02, boxstyle="round,pad=0.01,rounding_size=0.08",
                                facecolor=WHITE, edgecolor=NAVY, linewidth=1.1, zorder=4))
    ax.text(8.50, 3.45, "Kontrol Peta | Daftar", fontsize=6.0, fontweight="bold", color=NAVY, ha="center", zorder=5)
    for li, ll in enumerate(["[ ] Batas", "[ ] Sekolah", "[ ] Faskes + 0m", "[ ] Jalan", "Basemap + Legenda"]):
        ax.add_patch(plt.Rectangle((7.70, 3.08 - li * 0.30), 1.60, 0.22, facecolor="#F8FAFC", edgecolor=BORDER, zorder=5))
        ax.text(7.76, 3.19 - li * 0.30, ll, fontsize=5.6, color=SLATE, va="center", zorder=6)
    # 4 KPI + 4 Jelajah cards
    ax.add_patch(plt.Rectangle((5.10, 0.96), 4.40, 0.44, facecolor=BLUE_LIGHT, edgecolor=BLUE, zorder=2))
    ax.text(7.30, 1.18, "4 Kartu Statistik KPI Dinamis PostGIS", fontsize=6.4, fontweight="bold", color=NAVY, ha="center", va="center", zorder=3)
    ax.add_patch(plt.Rectangle((5.10, 0.45), 4.40, 0.44, facecolor="#F1F5F9", edgecolor=BORDER, zorder=2))
    ax.text(7.30, 0.67, "4 Kartu Jelajah Dataset (In-Place Switch Layer)", fontsize=6.4, color=NAVY, ha="center", va="center", zorder=3)

    # Panel C: ANALISIS SPASIAL
    frame(9.90, 0.35, 4.25, 4.55, "C. ANALISIS SPASIAL (?page=analisis)")
    ax.add_patch(plt.Rectangle((10.05, 4.15), 3.95, 0.28, facecolor=NAVY, zorder=2))
    ax.text(10.15, 4.29, "Header Terpadu + Judul Analisis Spasial", fontsize=6.4, color=WHITE, va="center", zorder=3)
    ax.add_patch(FancyBboxPatch((10.05, 3.55), 3.95, 0.48, boxstyle="round,pad=0.01,rounding_size=0.06",
                                facecolor="#F1F5F9", edgecolor=BORDER, zorder=2))
    ax.text(12.02, 3.79, "Bar Filter Inline: Kec | Sekolah | Faskes | Slider Radius", fontsize=6.2, color=NAVY, ha="center", va="center", zorder=3)
    ax.add_patch(FancyBboxPatch((10.05, 2.35), 1.90, 1.08, boxstyle="round,pad=0.01,rounding_size=0.06",
                                facecolor=WHITE, edgecolor=BLUE, zorder=2))
    ax.text(11.00, 2.89, "Progress Bar\nDistribusi Fasilitas\nper Kecamatan", fontsize=6.3, color=NAVY, ha="center", va="center", zorder=3)
    ax.add_patch(FancyBboxPatch((12.10, 2.35), 1.90, 1.08, boxstyle="round,pad=0.01,rounding_size=0.06",
                                facecolor=WHITE, edgecolor=TEAL, zorder=2))
    ax.text(13.05, 2.89, "Progress Bar\nCakupan Radius\nST_DWithin", fontsize=6.3, color=NAVY, ha="center", va="center", zorder=3)
    ax.add_patch(plt.Rectangle((10.05, 1.40), 3.95, 0.84, facecolor=TEAL_LIGHT, edgecolor=TEAL, zorder=2))
    ax.text(12.02, 1.82, "Tabel Rekapitulasi SQL + Grafik Batang Perbandingan", fontsize=6.4, color=NAVY, ha="center", va="center", zorder=3)
    ax.add_patch(plt.Rectangle((10.05, 0.45), 3.95, 0.84, facecolor=AMBER_LIGHT, edgecolor=AMBER, zorder=2))
    ax.text(12.02, 0.87, "Tabel Sekolah Terdekat + Tabel KNN Jalan (<->)", fontsize=6.4, color=NAVY, ha="center", va="center", zorder=3)

    out_path = DOCS_DIR / "wireframe_antarmuka.png"
    fig.savefig(out_path, dpi=300, bbox_inches="tight", facecolor=BG)
    plt.close(fig)
    print(f"[OK] Diagram wireframe disimpan ke {out_path}")
    return out_path


def generate_input_query_map_flow() -> Path:
    """Bangkitkan diagram alur Input Pengguna -> Query PostGIS -> Render Peta."""
    fig, ax = plt.subplots(figsize=(13.5, 2.7), dpi=300)
    fig.patch.set_facecolor(BG)
    ax.set_facecolor(BG)
    ax.set_xlim(0, 13.5)
    ax.set_ylim(0, 2.7)
    ax.axis("off")

    ax.text(
        0.3, 2.38,
        "ALUR DATA DINAMIS APLIKASI WEBGIS: INPUT PENGGUNA  →  QUERY SPASIAL POSTGIS  →  PETA & STATISTIK",
        fontsize=10.0, fontweight="bold", color=NAVY, family="DejaVu Sans",
    )

    steps = [
        (0.3, "1. INPUT PENGGUNA", ["Centang 4 Layer & Filter", "Pilih Kecamatan / Kategori", "Geser Slider Radius 0–3000m", "Cari / Klik Daftar Fasilitas"], BLUE_LIGHT, BLUE),
        (3.65, "2. PARAMETER APP", ["app/app.py + st.session_state", "Validasi Pilihan & Preset", "Panggil Fungsi app/db.py", "Query Terparameterisasi SQL"], "#F1F5F9", "#475569"),
        (7.00, "3. PROSES POSTGIS", ["Eksekusi via SQLAlchemy+GiST", "ST_Intersects & ST_DWithin", "ST_Buffer(geography, r)", "ST_AsBinary(geom) -> WKB"], TEAL_LIGHT, TEAL),
        (10.35, "4. RENDER PETA & KPI", ["GeoPandas -> Folium + Leaflet", "Layer + Buffer + Legenda Aktif", "4 Kartu KPI + Unduh CSV/JSON", "Zoom FlyTo Instan (Tanpa Reload)"], AMBER_LIGHT, AMBER),
    ]
    for idx_s, (sx, title, lines, bg, edge) in enumerate(steps):
        draw_arch_box(ax, sx, 0.25, 2.85, 1.85, title, lines, bg=bg, edge=edge)
        if idx_s < len(steps) - 1:
            ax.annotate("", xy=(sx + 3.30, 1.17), xytext=(sx + 2.90, 1.17),
                        arrowprops=dict(arrowstyle="-|>", color=TEAL, lw=2.2, mutation_scale=15))

    out_path = DOCS_DIR / "alur_input_query_peta.png"
    fig.savefig(out_path, dpi=300, bbox_inches="tight", facecolor=BG)
    plt.close(fig)
    print(f"[OK] Diagram alur Input->Query->Peta disimpan ke {out_path}")
    return out_path


if __name__ == "__main__":
    generate_erd()
    generate_architecture()
    generate_wireframe()
    generate_input_query_map_flow()
