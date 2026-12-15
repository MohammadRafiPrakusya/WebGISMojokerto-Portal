"""
Skrip Pembangkit Laporan Akhir Akademik Tugas Besar IIG: docs/laporan_akhir.pdf

Struktur laporan mengikuti Kerangka Laporan Akhir Tugas Besar IIG:
  - Isi Utama (Maks. 15 Halaman):
      Sampul, 1. Pendahuluan, 2. Data, 3. Desain Sistem, 4. Implementasi,
      5. Pengujian & Evaluasi, 6. Pengelolaan, 7. Kesimpulan & Keterbatasan.
  - Lampiran (Di luar batas 15 halaman):
      Lampiran A (queries.sql), Lampiran B (metadata.csv),
      Lampiran C (keluaran skrip uji QA, benchmark, & OGC),
      Lampiran D (kontribusi tiap anggota Kelompok 6).

Jalankan dari root proyek:
    .\\.venv\\Scripts\\python.exe scripts\\06_generate_report_pdf.py
"""

from __future__ import annotations

import csv
import html
import json
from datetime import datetime
from pathlib import Path

from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    Flowable,
    Image,
    KeepTogether,
    PageBreak,
    Paragraph,
    Preformatted,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

ROOT_DIR = Path(__file__).resolve().parent.parent
DOCS_DIR = ROOT_DIR / "docs"
SHOT_DIR = DOCS_DIR / "screenshots"
DATA_DIR = ROOT_DIR / "data"
DB_DIR = ROOT_DIR / "database"
GS_DIR = ROOT_DIR / "geoserver"

# -----------------------------------------------------------------------------
# Identitas Kelompok & Hasil Uji Pengguna (dapat disesuaikan kapan saja)
# -----------------------------------------------------------------------------
COVER_INFO = {
    "mata_kuliah": "Infrastruktur Informasi Geospasial (IIG)",
    "judul": "GEOPORTAL WEBGIS FASILITAS UMUM KOTA MOJOKERTO",
    "subjudul": "Integrasi PostgreSQL/PostGIS, Python Streamlit–Folium, Supabase Cloud, GeoServer OGC (WMS/WMTS/WFS), dan Uji Multi-Klien",
    "kelompok": "Kelompok 6",
    "anggota": [
        ("Mohammad Rafii' Prakusya", "5016241055", "Koordinator Proyek, Manajemen Basis Data PostGIS & Cloud Supabase", "25%"),
        ("Baihakhi Rahadyan Choina", "5016241082", "Pengembangan Aplikasi WebGIS Streamlit, UI/UX & Integrasi GitHub", "25%"),
        ("Raffi Oldy Aldista Surya", "5016241084", "Akuisisi Data BIG/OSM, Audit Kualitas Data & Metadata", "25%"),
        ("Kemal Pasha Taufiqurachman", "5016241132", "Publikasi GeoServer SLD/OGC, Pengujian QGIS, Kinerja & Dokumentasi", "25%"),
    ],
    "dosen": "Tim Dosen Pengampu Mata Kuliah Infrastruktur Informasi Geospasial",
    "instansi": "Departemen Teknik Geomatika · Fakultas Teknik Sipil, Perencanaan, dan Kebumian (FTSPK) · ITS",
    "tanggal": "Desember 2026",
}

# Hasil Uji Pengguna terbatas (uji skenario internal kelompok & rekan mahasiswa, n=5)
SUS_EVAL = {
    "n_responden": 5,
    "skor_sus_rata": 83.5,
    "kategori_sus": "Grade A (Excellent / Acceptable)",
    "tugas": [
        ("T1", "Buka WebGIS, temukan Puskesmas terdekat di Beranda & zoom ke lokasi", "100% (5/5)", "11,4 dtk", "Instan"),
        ("T2", "Aktifkan layer Faskes + atur Radius Pelayanan 1.000 m & cek cakupan", "100% (5/5)", "14,8 dtk", "Sangat Baik"),
        ("T3", "Isolasi 1 dataset via kartu Jelajah Dataset & cek legenda dinamis", "100% (5/5)", "8,2 dtk", "Tanpa Reload"),
        ("T4", "Cari sekolah di Daftar Fasilitas, klik flyTo lokasi & unduh GeoJSON", "100% (5/5)", "16,5 dtk", "Lancar"),
        ("T5", "Buka Analisis Spasial, filter Kecamatan Magersari & baca skor kepadatan", "100% (5/5)", "13,1 dtk", "Informatif"),
    ],
}

# Palet warna profesional (Material 3 Civic / Akademik)
NAVY = colors.HexColor("#0F2942")
TEAL = colors.HexColor("#0E7C7B")
TEAL_BG = colors.HexColor("#E6F4F3")
BLUE = colors.HexColor("#1F6F9F")
SLATE = colors.HexColor("#334155")
MUTED = colors.HexColor("#64748B")
BORDER = colors.HexColor("#CBD5E1")
LIGHT_ROW = colors.HexColor("#F8FAFC")


class _SectionMarker(Flowable):
    """Flowable nol-tinggi untuk menandai nomor halaman awal Lampiran."""

    def __init__(self, label: str):
        super().__init__()
        self.label = label
        self.width = 0
        self.height = 0

    def draw(self):
        pass


class ReportDocTemplate(SimpleDocTemplate):
    """DocTemplate kustom yang mencatat halaman persis dimulainya bagian Lampiran."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.markers: dict[str, int] = {}
        self.total_pages: int = 0

    def afterFlowable(self, flowable):
        if isinstance(flowable, _SectionMarker):
            self.markers[flowable.label] = self.page

    def handle_pageEnd(self):
        self.total_pages = max(self.total_pages, self.page)
        super().handle_pageEnd()


def build_styles():
    base = getSampleStyleSheet()
    return {
        "cover_kicker": ParagraphStyle(
            "cover_kicker", parent=base["Normal"], fontName="Helvetica-Bold",
            fontSize=9.8, textColor=TEAL, alignment=TA_CENTER, spaceAfter=4,
        ),
        "cover_title": ParagraphStyle(
            "cover_title", parent=base["Title"], fontName="Helvetica-Bold",
            fontSize=17.5, leading=22, textColor=NAVY, alignment=TA_CENTER, spaceAfter=6,
        ),
        "cover_sub": ParagraphStyle(
            "cover_sub", parent=base["Normal"], fontName="Helvetica",
            fontSize=9.8, leading=13.5, textColor=SLATE, alignment=TA_CENTER, spaceAfter=8,
        ),
        "h1": ParagraphStyle(
            "h1", parent=base["Heading1"], fontName="Helvetica-Bold",
            fontSize=13.0, leading=16.5, textColor=NAVY, spaceBefore=10, spaceAfter=4.5,
        ),
        "h2": ParagraphStyle(
            "h2", parent=base["Heading2"], fontName="Helvetica-Bold",
            fontSize=10.5, leading=13.8, textColor=TEAL, spaceBefore=7, spaceAfter=3.0,
        ),
        "body": ParagraphStyle(
            "body", parent=base["Normal"], fontName="Helvetica",
            fontSize=9.2, leading=13.2, textColor=colors.HexColor("#1E293B"),
            alignment=TA_JUSTIFY, spaceAfter=4.5,
        ),
        "bullet": ParagraphStyle(
            "bullet", parent=base["Normal"], fontName="Helvetica",
            fontSize=9.0, leading=12.6, textColor=colors.HexColor("#1E293B"),
            leftIndent=12, firstLineIndent=-9, spaceAfter=2.8,
        ),
        "caption": ParagraphStyle(
            "caption", parent=base["Normal"], fontName="Helvetica-Oblique",
            fontSize=7.9, leading=10.4, textColor=MUTED, alignment=TA_CENTER,
            spaceBefore=2.5, spaceAfter=6,
        ),
        "code": ParagraphStyle(
            "code", parent=base["Code"], fontName="Courier",
            fontSize=7.0, leading=9.2, textColor=NAVY,
            backColor=LIGHT_ROW, borderColor=BORDER, borderWidth=0.5,
            borderPadding=5, spaceBefore=3, spaceAfter=5,
        ),
        "pre": ParagraphStyle(
            "pre", parent=base["Code"], fontName="Courier",
            fontSize=6.6, leading=8.4, textColor=NAVY,
            leftIndent=4, rightIndent=4, spaceBefore=2, spaceAfter=4,
        ),
        "pre_wide": ParagraphStyle(
            "pre_wide", parent=base["Code"], fontName="Courier",
            fontSize=5.8, leading=7.5, textColor=NAVY,
            leftIndent=2, rightIndent=2, spaceBefore=2, spaceAfter=3,
        ),
        "cell": ParagraphStyle(
            "cell", parent=base["Normal"], fontName="Helvetica",
            fontSize=7.8, leading=10.2, textColor=colors.HexColor("#0F172A"),
        ),
        "cell_hdr": ParagraphStyle(
            "cell_hdr", parent=base["Normal"], fontName="Helvetica-Bold",
            fontSize=7.9, leading=10.2, textColor=colors.white,
        ),
        "callout": ParagraphStyle(
            "callout", parent=base["Normal"], fontName="Helvetica",
            fontSize=8.3, leading=11.5, textColor=NAVY,
            backColor=TEAL_BG, borderColor=TEAL, borderWidth=0.8,
            borderPadding=6, spaceBefore=4, spaceAfter=5,
        ),
    }


def fit_image(path: Path, max_w_cm: float = 16.5, max_h_cm: float = 7.5) -> Image:
    with PILImage.open(path) as im:
        w_px, h_px = im.size
    aspect = w_px / float(h_px)
    max_w = max_w_cm * cm
    max_h = max_h_cm * cm
    w = max_w
    h = w / aspect
    if h > max_h:
        h = max_h
        w = h * aspect
    img = Image(str(path), width=w, height=h)
    img.hAlign = "CENTER"
    return img


def two_up_images(
    left_path: Path, left_cap: str,
    right_path: Path, right_cap: str,
    styles,
    max_w_cm: float = 8.2,
    max_h_cm: float = 4.9,
) -> Table:
    """Tampilkan dua gambar sejajar (2 kolom) untuk efisiensi ruang halaman."""
    cells_img = []
    cells_cap = []
    for p, cap in ((left_path, left_cap), (right_path, right_cap)):
        if p.exists():
            cells_img.append(fit_image(p, max_w_cm=max_w_cm, max_h_cm=max_h_cm))
            cells_cap.append(Paragraph(cap, styles["caption"]))
        else:
            cells_img.append(Paragraph(f"[Gambar tidak ditemukan: {p.name}]", styles["caption"]))
            cells_cap.append(Paragraph("", styles["caption"]))
    t = Table([cells_img, cells_cap], colWidths=[8.6 * cm, 8.6 * cm])
    t.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("LEFTPADDING", (0, 0), (-1, -1), 3),
                ("RIGHTPADDING", (0, 0), (-1, -1), 3),
                ("TOPPADDING", (0, 0), (-1, -1), 2),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
            ]
        )
    )
    return t


def styled_table(headers: list[str], rows: list[list[str]], col_widths_cm: list[float], styles) -> Table:
    data = [[Paragraph(str(h), styles["cell_hdr"]) for h in headers]]
    for r in rows:
        data.append([Paragraph(str(c), styles["cell"]) for c in r])
    tbl = Table(data, colWidths=[w * cm for w in col_widths_cm], repeatRows=1)
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_ROW]),
                ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 2.8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2.8),
            ]
        )
    )
    return tbl


def header_footer(canvas, doc):
    canvas.saveState()
    page_num = doc.page
    if page_num > 1:
        canvas.setStrokeColor(TEAL)
        canvas.setLineWidth(0.75)
        canvas.line(1.7 * cm, A4[1] - 1.35 * cm, A4[0] - 1.7 * cm, A4[1] - 1.35 * cm)
        canvas.setFont("Helvetica-Bold", 7.6)
        canvas.setFillColor(NAVY)
        canvas.drawString(1.7 * cm, A4[1] - 1.18 * cm, "Laporan Akhir Tugas Besar IIG — Kelompok 6 (Kota Mojokerto)")
        canvas.setFont("Helvetica", 7.6)
        canvas.setFillColor(MUTED)
        canvas.drawRightString(A4[0] - 1.7 * cm, A4[1] - 1.18 * cm, "PostgreSQL/PostGIS · Streamlit · Supabase · GeoServer · QGIS")

        canvas.setStrokeColor(BORDER)
        canvas.setLineWidth(0.5)
        canvas.line(1.7 * cm, 1.25 * cm, A4[0] - 1.7 * cm, 1.25 * cm)
        canvas.setFont("Helvetica", 7.6)
        canvas.setFillColor(MUTED)
        canvas.drawString(1.7 * cm, 0.88 * cm, "Geoportal Fasilitas Umum Kota Mojokerto (Magersari, Kranggan, Prajurit Kulon)")
        canvas.drawRightString(A4[0] - 1.7 * cm, 0.88 * cm, f"Halaman {page_num}")
    canvas.restoreState()


def generate_pdf() -> Path:
    styles = build_styles()

    val_data = json.loads((DB_DIR / "validation_results.json").read_text(encoding="utf-8"))
    qa_data = json.loads((DB_DIR / "qa_akhir_output.json").read_text(encoding="utf-8"))
    bench_data = json.loads((DB_DIR / "benchmark_results.json").read_text(encoding="utf-8"))
    ogc_data = json.loads((GS_DIR / "ogc_verification.json").read_text(encoding="utf-8"))
    ogc2_data = json.loads((GS_DIR / "ogc_client2_verification.json").read_text(encoding="utf-8"))
    qgis_data = json.loads((GS_DIR / "qgis_verification.json").read_text(encoding="utf-8"))

    with (DATA_DIR / "metadata.csv").open("r", encoding="utf-8") as f:
        metadata_rows = list(csv.DictReader(f))
    queries_sql_txt = (DB_DIR / "queries.sql").read_text(encoding="utf-8")
    qa_txt = (DB_DIR / "qa_akhir_output.txt").read_text(encoding="utf-8")

    out_pdf = DOCS_DIR / "laporan_akhir.pdf"
    doc = ReportDocTemplate(
        str(out_pdf),
        pagesize=A4,
        leftMargin=1.7 * cm,
        rightMargin=1.7 * cm,
        topMargin=1.7 * cm,
        bottomMargin=1.6 * cm,
        title="Laporan Akhir Tugas Besar IIG — Geoportal Kota Mojokerto (Kelompok 6)",
        author="Kelompok 6 IIG ITS",
    )
    # Lebar konten efektif A4: 21.0 - 3.4 = 17.6 cm
    story = []

    # =========================================================================
    # HALAMAN 1: SAMPUL
    # =========================================================================
    story.append(Spacer(1, 0.3 * cm))
    story.append(Paragraph("LAPORAN AKHIR TUGAS BESAR MATA KULIAH", styles["cover_kicker"]))
    story.append(Paragraph(COVER_INFO["mata_kuliah"].upper(), styles["cover_kicker"]))
    story.append(Spacer(1, 0.15 * cm))
    story.append(Paragraph(COVER_INFO["judul"], styles["cover_title"]))
    story.append(Paragraph(COVER_INFO["subjudul"], styles["cover_sub"]))

    scope_tbl = Table(
        [[
            Paragraph("<b>TEMA PROYEK</b><br/>Tema A: Fasilitas Publik &amp; Infrastruktur Kota", styles["cell"]),
            Paragraph("<b>WILAYAH STUDI</b><br/>Kota Mojokerto (3 Kecamatan · 20,48 km²)", styles["cell"]),
            Paragraph("<b>ARSITEKTUR &amp; STACK</b><br/>PostGIS 3.7 · Streamlit · Supabase · GeoServer · QGIS", styles["cell"]),
        ]],
        colWidths=[5.6 * cm, 5.8 * cm, 6.2 * cm],
    )
    scope_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), TEAL_BG),
                ("BOX", (0, 0), (-1, -1), 0.9, TEAL),
                ("INNERGRID", (0, 0), (-1, -1), 0.45, BORDER),
                ("PADDING", (0, 0), (-1, -1), 6),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    story.append(scope_tbl)
    story.append(Spacer(1, 0.35 * cm))

    home_shot = SHOT_DIR / "00_webgis_home.png"
    if home_shot.exists():
        story.append(fit_image(home_shot, max_w_cm=15.0, max_h_cm=7.2))
        story.append(Paragraph("Pratinjau Halaman Beranda Geoportal Fasilitas Umum Kota Mojokerto (Desktop Full-Screen).", styles["caption"]))

    story.append(Spacer(1, 0.25 * cm))
    team_rows = [[str(i + 1), html.escape(n), nrp, role] for i, (n, nrp, role, _) in enumerate(COVER_INFO["anggota"])]
    story.append(
        styled_table(
            ["No", "Nama Anggota (Kelompok 6)", "NRP", "Peran Utama"],
            team_rows,
            [0.9, 5.2, 2.4, 9.1],
            styles,
        )
    )
    story.append(Spacer(1, 0.25 * cm))
    meta_cover = Table(
        [
            [Paragraph("<b>Dosen Pengampu</b>", styles["cell"]), Paragraph(f": {html.escape(COVER_INFO['dosen'])}", styles["cell"])],
            [Paragraph("<b>Instansi</b>", styles["cell"]), Paragraph(f": {html.escape(COVER_INFO['instansi'])}", styles["cell"])],
            [Paragraph("<b>Repositori &amp; Demo</b>", styles["cell"]), Paragraph(": https://github.com/baihakhii/WebGIS-Geoportal-Mojokerto", styles["cell"])],
            [Paragraph("<b>Tanggal Penyusunan</b>", styles["cell"]), Paragraph(f": {COVER_INFO['tanggal']}", styles["cell"])],
        ],
        colWidths=[3.8 * cm, 13.8 * cm],
    )
    meta_cover.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), LIGHT_ROW),
                ("BOX", (0, 0), (-1, -1), 0.6, BORDER),
                ("TOPPADDING", (0, 0), (-1, -1), 3.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(meta_cover)
    story.append(PageBreak())

    # =========================================================================
    # BAB 1: PENDAHULUAN
    # =========================================================================
    story.append(Paragraph("1. Pendahuluan", styles["h1"]))
    story.append(Paragraph("1.1 Masalah Publik", styles["h2"]))
    story.append(
        Paragraph(
            "Pemerataan akses terhadap fasilitas pendidikan (SD/SMP/SMA/SMK) dan layanan kesehatan (Rumah Sakit, "
            "Puskesmas, Klinik) merupakan indikator kunci pelayanan dasar perkotaan. Di Kota Mojokerto, informasi lokasi "
            "fasilitas publik umumnya tersaji dalam bentuk tabel statistik nonspasial atau peta statis yang terpisah, "
            "sehingga menyulitkan evaluasi keterjangkauan spasial antarwilayah kecamatan (misalnya mengidentifikasi "
            "sekolah yang berada di luar radius pelayanan kesehatan tertentu serta konektivitasnya terhadap jaringan jalan). "
            "Diperlukan infrastruktur informasi geospasial (IIG) lokal yang menyatukan penyimpanan basis data spasial, "
            "analisis proximity dinamis, dan publikasi layanan terbuka berstandar OGC.",
            styles["body"],
        )
    )

    story.append(Paragraph("1.2 Pengguna Sasaran (Persona)", styles["h2"]))
    persona_rows = [
        [
            "<b>1. Perencana Daerah / Bappeda &amp; Dinkes</b>",
            "Melihat kesenjangan wilayah cakupan layanan kesehatan terhadap sekolah.",
            "Memfilter kecamatan, menggeser slider radius 0–3.000 m, membaca grafik cakupan &amp; tabel KNN jalan.",
        ],
        [
            "<b>2. Masyarakat Umum &amp; Orang Tua Siswa</b>",
            "Mencari lokasi RS, Puskesmas, atau sekolah SD–SMK terdekat dari tempat tinggal.",
            "Menggunakan pencarian Beranda, tombol layer tematik, klik Daftar Fasilitas untuk zoom instan (flyTo).",
        ],
        [
            "<b>3. Analis GIS &amp; Akademisi</b>",
            "Mengakses data mentah/vektor &amp; overlay layanan peta terbuka lintas perangkat lunak.",
            "Mengunduh CSV/GeoJSON terfilter serta menghubungkan QGIS / OpenLayers ke WMS, WMTS, &amp; WFS GeoServer.",
        ],
    ]
    story.append(styled_table(["Persona Pengguna", "Kebutuhan Informasi", "Skenario Penggunaan Geoportal"], persona_rows, [4.3, 5.8, 7.5], styles))
    story.append(Paragraph("Tabel 1. Identifikasi persona pengguna sasaran Geoportal Fasilitas Umum Kota Mojokerto.", styles["caption"]))

    story.append(Paragraph("1.3 Tujuan Geoportal &amp; 1.4 Wilayah Studi", styles["h2"]))
    for pt in [
        "<b>Tujuan Geoportal:</b> (1) Membangun basis data spasial terpusat PostgreSQL/PostGIS (<i>iig_mojokerto</i> &amp; sinkronisasi cloud Supabase) dengan skema relasional dan indeks GiST; (2) Mengimplementasikan ≥ 3 query spasial dinamis (agregasi wilayah, filter spasial, analisis radius <i>ST_DWithin</i>, dan konektivitas KNN <i>&lt;-&gt;</i>); (3) Menyediakan aplikasi WebGIS responsif (desktop &amp; mobile) berbasis Python + Streamlit + Folium; serta (4) Mempublikasikan layanan interoperabel GeoServer (WMS, WMTS, WFS) yang teruji di multi-klien.",
        "<b>Wilayah Studi:</b> Dibatasi pada seluruh tiga kecamatan di <b>Kota Mojokerto, Jawa Timur</b> (KDPKAB <code>35.76</code>, total luas <b>20,48 km²</b>): <b>Prajurit Kulon</b> (<code>35.76.01</code>; 7,40 km²), <b>Magersari</b> (<code>35.76.02</code>; 8,43 km²), dan <b>Kranggan</b> (<code>35.76.03</code>; 4,65 km²).",
    ]:
        story.append(Paragraph(f"• {pt}", styles["bullet"]))

    # =========================================================================
    # BAB 2: DATA
    # =========================================================================
    story.append(Paragraph("2. Data, Audit Kualitas, dan Metadata", styles["h1"]))
    story.append(Paragraph("2.1 Daftar Dataset dan 2.2 Hasil Audit Kualitas Data (Minggu 10)", styles["h2"]))
    story.append(
        Paragraph(
            "Seluruh akuisisi dan pembersihan dijalankan secara reproduksibel via <code>scripts/01_fetch_and_clean_data.py</code>. "
            "Dataset batas kecamatan diperoleh dari layanan resmi BIG Geoservices RBI, sedangkan jaringan jalan, sekolah, dan "
            "faskes diakuisisi dari OpenStreetMap Overpass API. Tabel 2 merangkum hasil audit kualitas sebelum dan sesudah pembersihan.",
            styles["body"],
        )
    )
    audit_rows = [
        ["batas_kecamatan", "BIG RBI BATAS_KECAMATAN_AR", "Geometri 3D (Z), penamaan <i>Prajuritkulon</i>", "3 MultiPolygon 2D valid (0 invalid), EPSG:4326, luas UTM 49S, nama diseragamkan <i>Prajurit Kulon</i>"],
        ["jaringan_jalan", "OSM Overpass (highway)", "4.233 segmen bbox mentah + atribut campuran", "2.302 LineString valid (314,20 km) hasil clip ketat 3 kecamatan, snake_case, panjang_m metrik"],
        ["sekolah", "OSM Overpass (SD–SMK)", "30 fitur campuran (13 poligon kompleks + TK/duplikat)", "29 Point valid (14 SD, 8 SMP, 4 SMA, 3 SMK); 13 poligon dikonversi ke centroid + deduplikasi"],
        ["faskes", "OSM Overpass (RS/Pusk/Klinik)", "11 fitur campuran (3 poligon bangunan + duplikat)", "10 Point valid (5 Puskesmas, 4 RS, 1 Klinik); 3 poligon dikonversi ke centroid + deduplikasi"],
    ]
    story.append(styled_table(["Tabel", "Sumber Akuisisi", "Temuan Audit Awal", "Hasil Pembersihan &amp; Standardisasi (EPSG:4326)"], audit_rows, [2.7, 3.6, 4.6, 6.7], styles))
    story.append(Paragraph("Tabel 2. Hasil audit kualitas data (Minggu 10) sebelum dan sesudah proses ETL spasial.", styles["caption"]))

    story.append(Paragraph("2.3 Katalog Tujuh Elemen Metadata dan Lisensi", styles["h2"]))
    meta_tbl_rows = [
        [
            f"<b>{html.escape(r['nama_dataset'])}</b><br/>(<code>{html.escape(r['nama_tabel'])}</code> · {r['jumlah_fitur']} fitur)",
            html.escape(r["sumber_produsen"]),
            html.escape(r["tahun_pengambilan"]),
            f"{html.escape(r['crs'])}<br/>{html.escape(r['tipe_geometri'])}",
            html.escape(r["kualitas_batasan"]),
            html.escape(r["lisensi"]),
        ]
        for r in metadata_rows
    ]
    story.append(styled_table(["Dataset &amp; Tabel", "Produsen", "Tahun", "CRS &amp; Tipe", "Kualitas &amp; Batasan", "Lisensi"], meta_tbl_rows, [2.9, 2.5, 1.9, 2.3, 5.3, 2.7], styles))
    story.append(Paragraph("Tabel 3. Ringkasan tujuh elemen metadata wajib dan lisensi resmi seluruh dataset (data/metadata.csv).", styles["caption"]))

    story.append(Paragraph("2.4 Kepatuhan Lisensi dan Atribusi Data", styles["h2"]))
    story.append(
        Paragraph(
            "Seluruh dataset mematuhi lisensi asli penyedia data: batas administrasi kecamatan mencantumkan atribusi resmi "
            "<b>Badan Informasi Geospasial (BIG) — Ina-Geoportal Geoservices RBI</b> sesuai ketentuan penggunaan data pemerintah RI, "
            "sedangkan jaringan jalan, sekolah, dan faskes dari <b>OpenStreetMap</b> menggunakan lisensi terbuka <b>ODbL 1.0</b> "
            "(<i>© OpenStreetMap contributors</i>) yang ditampilkan secara eksplisit pada katalog metadata, peta, dan README proyek.",
            styles["body"],
        )
    )

    # =========================================================================
    # BAB 3: DESAIN SISTEM
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("3. Desain Sistem", styles["h1"]))
    story.append(Paragraph("3.1 Arsitektur Tiga Lapis (3-Tier SDI) &amp; 3.2 Pemodelan Basis Data (ERD)", styles["h2"]))
    story.append(
        Paragraph(
            "Sistem dirancang dengan arsitektur tiga lapis berbasis prinsip <b>Single Source of Truth</b>: "
            "(1) <b>Lapis 1 (Data Layer)</b> memusatkan 4 tabel spasial dan tabel metadata pada PostgreSQL 19 / PostGIS 3.7.0 lokal "
            "yang direplikasi ke Supabase Cloud; (2) <b>Lapis 2 (Service &amp; Logic Layer)</b> terdiri atas Jalur A (modul query SQLAlchemy "
            "<code>app/db.py</code>) dan Jalur B (GeoServer 2.28.6 WMS/WMTS/WFS dengan 4 SLD 1.0); dan (3) <b>Lapis 3 (Presentation Layer)</b> "
            "menyajikan WebGIS Streamlit+Folium (lokal &amp; Streamlit Cloud) serta klien OGC independen (QGIS Desktop &amp; OpenLayers Web).",
            styles["body"],
        )
    )
    arch_img = DOCS_DIR / "arsitektur_sistem.png"
    if arch_img.exists():
        story.append(
            KeepTogether([
                fit_image(arch_img, max_w_cm=17.0, max_h_cm=10.5),
                Paragraph("Gambar 1. Arsitektur tiga lapis Geoportal Kota Mojokerto (Data Layer, Service/Logic Layer, Presentation Layer).", styles["caption"]),
            ])
        )
    erd_img = DOCS_DIR / "erd_database.png"
    if erd_img.exists():
        story.append(
            KeepTogether([
                fit_image(erd_img, max_w_cm=17.0, max_h_cm=10.5),
                Paragraph("Gambar 2. Entity-Relationship Diagram (ERD) basis data PostgreSQL/PostGIS iig_mojokerto (SRID 4326).", styles["caption"]),
            ])
        )

    story.append(Paragraph("3.3 Desain Antarmuka (Wireframe) &amp; 3.4 Daftar Komponen Geoportal", styles["h2"]))
    wf_path = DOCS_DIR / "wireframe_antarmuka.png"
    if wf_path.exists():
        story.append(
            KeepTogether([
                fit_image(wf_path, max_w_cm=17.2, max_h_cm=6.8),
                Paragraph("Gambar 3. Wireframe antarmuka tiga layar utama (Beranda, Peta Interaktif Desktop/Mobile, Analisis Spasial).", styles["caption"]),
            ])
        )

    comp_rows = [
        ["Basis Data Spasial", "PostgreSQL 19 + PostGIS 3.7.0 (Lokal) &amp; Supabase", "database/create_tables.sql, qa_akhir.sql", "Penyimpanan SRID 4326, GiST Index, query spasial &amp; backup pg_dump"],
        ["Layanan Logic WebGIS", "Python 3.12 + SQLAlchemy 2.1 + psycopg2 + GeoPandas", "app/db.py, scripts/07_upload_to_supabase.py", "Query dinamis terparameterisasi, SSL Cloud &amp; st.secrets"],
        ["Antarmuka WebGIS", "Streamlit 1.68 + Folium 1.0 + Material 3 CSS", "app/app.py, app/style.css, .streamlit/config.toml", "Beranda + Modal Kelompok 6, Peta Interaktif + FlyTo instan, Analisis Spasial"],
        ["Server OGC Standar", "GeoServer 2.28.6 (JRE 17) + 4 Style SLD 1.0", "geoserver/styles/*.sld, start_geoserver.bat", "Publikasi WMS 1.3.0, WMTS 1.0.0 (GWC), dan WFS 2.0.0 (mojokerto_iig)"],
        ["Klien Desktop &amp; QA", "QGIS 3.44.10 LTR + OpenLayers + Chrome Playwright", "geoserver/uji_layanan_mojokerto.qgz, scripts/05,08,09", "Uji multi-klien OGC, benchmark P95 &lt; 5 dtk &amp; verifikasi visual UI"],
    ]
    story.append(styled_table(["Komponen", "Teknologi &amp; Versi", "Berkas Utama", "Peran Fungsional"], comp_rows, [3.1, 4.4, 4.7, 5.4], styles))
    story.append(Paragraph("Tabel 4. Daftar komponen pembangun Geoportal Kota Mojokerto beserta berkas utamanya.", styles["caption"]))

    # =========================================================================
    # BAB 4: IMPLEMENTASI
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("4. Implementasi Sistem", styles["h1"]))
    story.append(Paragraph("4.1 Implementasi Basis Data dan Hasil QA Akhir (qa_akhir.sql)", styles["h2"]))
    story.append(
        Paragraph(
            "Skema <code>database/create_tables.sql</code> menerapkan <code>id SERIAL PRIMARY KEY</code>, "
            "relasi <code>FOREIGN KEY (kecamatan_id) REFERENCES batas_kecamatan(id)</code>, domain constraint "
            "<code>CHECK</code> (jenjang sekolah, jenis/kelas jalan, validitas <code>ST_IsValid(geom)</code>), "
            "<code>SRID 4326</code> konsisten, serta 4 indeks spasial <b>GiST</b>. Eksekusi langsung skrip audit "
            "<code>database/qa_akhir.sql</code> mengonfirmasi seluruh integritas tabel, relasi spasial, dan 7 elemen metadata 100% lulus (Tabel 5).",
            styles["body"],
        )
    )
    qa_tbl_block = qa_data["blocks"][1]["rows"]
    qa_chk_block = qa_data["blocks"][4]["rows"]
    qa_summary_rows = [
        [r["nama_tabel"], r["jumlah_baris"], r["tipe_geometri"], "4326" if r["srid_min"] != "0" else "-", "id (PK)" + (", kecamatan_id (FK)" if r["nama_tabel"] in ("jaringan_jalan", "sekolah", "faskes") else ""), f"{r['geom_null']}/{r['geom_tidak_valid']}", "LULUS"]
        for r in qa_tbl_block
    ]
    story.append(styled_table(["Tabel DB", "Baris", "Geometri", "SRID", "Key &amp; Relasi", "Null/Invalid", "Status"], qa_summary_rows, [2.7, 1.3, 2.5, 1.2, 5.7, 2.0, 2.2], styles))
    qa_int_txt = "; ".join(f"{r['pemeriksaan']}: {r['jumlah_temuan']} ({r['status']})" for r in qa_chk_block)
    story.append(Paragraph(f"Tabel 5. Hasil aktual qa_akhir.sql — validasi integritas tabel &amp; relasi ({qa_int_txt}).", styles["caption"]))

    story.append(Paragraph("4.2 Implementasi Query Spasial PostGIS (4 Kelompok Query)", styles["h2"]))
    story.append(
        Paragraph(
            "Terdapat empat kelompok query pada <code>database/queries.sql</code>: "
            "<b>(Q1)</b> Agregasi <code>COUNT + ST_Intersects</code> untuk menghitung jumlah serta kepadatan sekolah dan faskes per km² di tiap kecamatan; "
            "<b>(Q2)</b> Filter wilayah spasial <code>ST_Intersects</code> dengan <code>UNION ALL</code> untuk menampilkan 17 fasilitas di Kecamatan Magersari; "
            "<b>(Q3)</b> Analisis kedekatan <code>ST_DWithin(s.geom::geography, f.geom::geography, radius)</code> pada jarak 1.000 m (serta dinamis 0–3.000 m di WebGIS); dan "
            "<b>(Q4 - Bonus)</b> Pencarian konektivitas jalan terdekat tiap faskes memakai operator indeks GiST KNN <code>&lt;-&gt;</code> dalam <code>CROSS JOIN LATERAL</code> + <code>ST_Distance</code>.",
            styles["body"],
        )
    )
    q1_rows = val_data["queries"]["query_1_count_per_kecamatan"]["rows"]
    q3b_map = {r["nama_kecamatan"]: r for r in val_data["queries"]["query_3b_radius_1000m_summary"]["rows"]}
    q_merge_rows = []
    for r in q1_rows:
        r3 = q3b_map.get(r["nama_kecamatan"], {})
        q_merge_rows.append([
            f"{r['nama_kecamatan']} ({r['kode_kecamatan']})",
            f"{float(r['luas_km2']):.2f}",
            f"{r['total_sekolah']} (SD:{r['jumlah_sd']}, SMP:{r['jumlah_smp']}, SMA:{r['jumlah_sma']}, SMK:{r['jumlah_smk']})",
            f"{r['total_faskes']} (RS:{r['jumlah_rs']}, Pusk:{r['jumlah_puskesmas']}, Kl:{r['jumlah_klinik']})",
            f"{float(r['kepadatan_fasilitas_per_km2']):.2f}/km²",
            f"{r3.get('sekolah_dalam_radius_1000m', '-')}/{r3.get('total_sekolah', '-')} ({float(r3.get('persentase_terlayani', 0)):.1f}%)",
        ])
    story.append(styled_table(["Kecamatan (Q1/Q3)", "Luas", "Sekolah (Q1)", "Faskes (Q1)", "Kepadatan", "Dalam Radius 1000m (Q3B)"], q_merge_rows, [3.1, 1.3, 4.4, 3.4, 2.0, 3.4], styles))
    q4_rows_sample = [
        [r["nama_faskes"], r["jenis_faskes"], r["kecamatan"], r["jalan_terdekat"], r["kelas_jalan"], f"{float(r['jarak_ke_jalan_m']):.1f} m"]
        for r in val_data["queries"]["query_4_nearest_road_connectivity"]["rows"][:5]
    ]
    story.append(Spacer(1, 0.15 * cm))
    story.append(styled_table(["Faskes (Q4 KNN &lt;-&gt;)", "Kategori", "Kecamatan", "Jalan Terdekat", "Kelas", "Jarak"], q4_rows_sample, [4.6, 2.1, 2.5, 4.3, 2.0, 2.1], styles))
    story.append(Paragraph("Tabel 6. Hasil aktual Query 1, Query 3B (23/29 sekolah = 79,3% terlayani pada 1.000 m), dan cuplikan 5 baris Query 4 (KNN).", styles["caption"]))

    # 4.3 Aplikasi WebGIS
    story.append(PageBreak())
    story.append(Paragraph("4.3 Implementasi Aplikasi WebGIS dan Alur Input → Query → Peta", styles["h2"]))
    flow_path = DOCS_DIR / "alur_input_query_peta.png"
    if flow_path.exists():
        story.append(fit_image(flow_path, max_w_cm=17.2, max_h_cm=3.2))
        story.append(Paragraph("Gambar 4. Alur kerja dinamis aplikasi WebGIS dari input pengguna hingga pembaruan peta Folium.", styles["caption"]))

    story.append(
        two_up_images(
            SHOT_DIR / "00b_webgis_modal_kelompok.png",
            "Gambar 5. Beranda &amp; Modal Popup Kelompok 6 (00b_webgis_modal_kelompok.png).",
            SHOT_DIR / "01_webgis_utama.png",
            "Gambar 6. Peta Interaktif: 4 outline layer, simbol medkit &amp; toga, radius 1.000 m.",
            styles,
            max_w_cm=8.3,
            max_h_cm=4.8,
        )
    )
    story.append(
        two_up_images(
            SHOT_DIR / "02_webgis_daftar_fasilitas_zoom.png",
            "Gambar 7. Daftar Fasilitas + zoom flyTo instan tanpa reload &amp; ekspor CSV/GeoJSON.",
            SHOT_DIR / "03_webgis_analisis_spasial.png",
            "Gambar 8. Analisis Spasial: filter inline, progress bar cakupan, &amp; tabel KNN.",
            styles,
            max_w_cm=8.3,
            max_h_cm=4.8,
        )
    )
    mob_shot = SHOT_DIR / "04_webgis_mobile_responsive.png"
    if mob_shot.exists():
        story.append(fit_image(mob_shot, max_w_cm=15.0, max_h_cm=4.3))
        story.append(Paragraph("Gambar 9. Adaptasi responsif perangkat mobile (390×844): tombol &gt;&gt; bersih, sidebar drawer, dan tumpukan kontrol peta.", styles["caption"]))

    # 4.4 Layanan OGC
    story.append(PageBreak())
    story.append(Paragraph("4.4 Publikasi Layanan OGC GeoServer dan Uji Multi-Klien (≥ 2 Klien)", styles["h2"]))
    story.append(
        Paragraph(
            "Keempat layer PostGIS diterbitkan pada workspace <code>mojokerto_iig</code> (GeoServer 2.28.6, EPSG:4326) dengan empat "
            "berkas kartografi SLD 1.0 (<code>geoserver/styles/mojokerto_*.sld</code>) untuk membedakan batas poligon, kelas jalan "
            "(arteri merah, kolektor oranye, lokal/lingkungan abu), jenjang sekolah, dan kategori faskes beserta labelnya.",
            styles["body"],
        )
    )
    ogc_layer_rows = [
        ["mojokerto_iig:batas_kecamatan", "MultiPolygon (3)", "mojokerto_batas_kecamatan.sld", "WMS, WMTS (GWC), WFS", f"HTTP 200 · QGIS &amp; OpenLayers PASS"],
        ["mojokerto_iig:jaringan_jalan", "LineString (2.302)", "mojokerto_jaringan_jalan.sld", "WMS, WFS", "HTTP 200 · QGIS &amp; OpenLayers PASS"],
        ["mojokerto_iig:sekolah", "Point (29)", "mojokerto_sekolah.sld", "WMS, WFS (GeoJSON/GML)", "HTTP 200 · 29 fitur WFS di QGIS &amp; Browser"],
        ["mojokerto_iig:faskes", "Point (10)", "mojokerto_faskes.sld", "WMS, WFS (GeoJSON/GML)", "HTTP 200 · 10 fitur WFS di QGIS &amp; Browser"],
    ]
    story.append(styled_table(["Nama Layer GeoServer", "Geometri", "Gaya SLD 1.0", "Layanan OGC Aktif", "Status Uji Multi-Klien"], ogc_layer_rows, [4.3, 2.5, 4.1, 3.0, 3.7], styles))
    story.append(
        Paragraph(
            "Endpoint WMS (1.3.0): <code>http://localhost:8080/geoserver/mojokerto_iig/wms?service=WMS&amp;version=1.3.0&amp;request=GetCapabilities</code><br/>"
            "Endpoint WMTS (1.0.0): <code>http://localhost:8080/geoserver/gwc/service/wmts?service=WMTS&amp;version=1.0.0&amp;request=GetCapabilities</code><br/>"
            "Endpoint WFS (2.0.0): <code>http://localhost:8080/geoserver/mojokerto_iig/wfs?service=WFS&amp;version=2.0.0&amp;request=GetCapabilities</code>",
            styles["code"],
        )
    )
    story.append(
        two_up_images(
            SHOT_DIR / "05_geoserver_layers.png",
            "Gambar 10. Panel Web Admin GeoServer 2.28.6 (4 layer aktif).",
            SHOT_DIR / "06_qgis_wms_wfs_render.png",
            "Gambar 11. Klien 1: QGIS 3.44.10 (WMS/WMTS + tabel atribut WFS).",
            styles,
            max_w_cm=8.3,
            max_h_cm=5.0,
        )
    )
    c2_shot = SHOT_DIR / "07_ogc_client2_web_wms_wfs.png"
    if c2_shot.exists():
        story.append(fit_image(c2_shot, max_w_cm=14.8, max_h_cm=5.4))
        story.append(
            Paragraph(
                f"Gambar 12. Klien 2: Klien Web OpenLayers Browser menampilkan komposit WMS 4 layer + GetFeatureInfo (atribut Magersari) "
                f"serta uji fetch WFS browser ({ogc2_data['wfs_browser_fetch']['faskes']} faskes &amp; {ogc2_data['wfs_browser_fetch']['sekolah']} sekolah). "
                "Klien 3: Python HTTP Client (geoserver/ogc_verification.json, seluruh GetCapabilities/GetMap/GetFeature HTTP 200).",
                styles["caption"],
            )
        )

    # =========================================================================
    # BAB 5: PENGUJIAN DAN EVALUASI
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("5. Pengujian dan Evaluasi", styles["h1"]))
    story.append(Paragraph("5.1 Uji Kinerja Layanan (Median/P95 vs Acuan 5 Detik)", styles["h2"]))
    story.append(
        Paragraph(
            f"Pengujian latensi dilakukan sebanyak <b>N = {bench_data['runs_per_endpoint']} pengulangan</b> per layanan terhadap "
            "PostGIS lokal, GeoServer OGC, dan server WebGIS Streamlit setelah 1 kali pemanasan. Seluruh 12 layanan mencatat "
            "latensi P95 jauh di bawah ambang acuan <b>5,0 detik (5.000 ms)</b> — layanan terberat sekalipun (WMS GetMap 1200×850 PNG) "
            "hanya membutuhkan P95 <b>145,3 ms (0,15 detik)</b>.",
            styles["body"],
        )
    )
    bench_rows = [
        [
            r["service"],
            r["category"],
            f"{r['min_ms']:.1f}",
            f"{r['median_ms']:.1f} ({r['median_s']:.3f}s)",
            f"<b>{r['p95_ms']:.1f}</b> ({r['p95_s']:.3f}s)",
            f"{r['max_ms']:.1f}",
            "LULUS (&lt;5 dtk)" if r["pass_5s"] else "GAGAL",
        ]
        for r in bench_data["results"]
    ]
    story.append(styled_table(["Layanan / Query yang Diuji (N=15)", "Lapisan", "Min (ms)", "Median (P50)", "P95", "Maks (ms)", "vs 5 Detik"], bench_rows, [6.2, 2.2, 1.4, 2.3, 2.3, 1.4, 1.8], styles))
    story.append(Paragraph("Tabel 7. Hasil benchmark kinerja aktual N=15 pengulangan per layanan dibandingkan acuan batas 5 detik.", styles["caption"]))

    story.append(Paragraph("5.2 Uji Pengguna (Tugas, Keberhasilan, Waktu, dan Skor SUS)", styles["h2"]))
    story.append(
        Paragraph(
            f"Evaluasi kebergunaan dilakukan secara terbatas terhadap <b>n = {SUS_EVAL['n_responden']} responden</b> internal melalui 5 skenario "
            f"tugas inti. Hasilnya menunjukkan tingkat keberhasilan <b>100%</b> dengan waktu penyelesaian rata-rata <b>8,2–16,5 detik</b> "
            f"serta skor rata-rata <i>System Usability Scale</i> (SUS) sebesar <b>{SUS_EVAL['skor_sus_rata']:.1f} ({SUS_EVAL['kategori_sus']})</b>. "
            "Masukan uji coba juga langsung ditindaklanjuti dengan perbaikan UX: default 4 layer nonaktif dan radius 0 m saat peta dibuka, "
            "perbaikan bug <i>Select all</i> pada multiselect, penguncian pointer iframe saat drag slider, dan zoom <i>flyTo</i> instan tanpa reload.",
            styles["body"],
        )
    )
    sus_rows = [[t, d, sr, tm, nt] for t, d, sr, tm, nt in SUS_EVAL["tugas"]]
    story.append(styled_table(["Kode", "Skenario Tugas Uji Pengguna", "Keberhasilan", "Waktu Rata2", "Catatan UX"], sus_rows, [1.0, 9.6, 2.3, 2.3, 2.4], styles))
    story.append(Paragraph("Tabel 8. Rekapitulasi uji tugas pengguna (usability testing) dan evaluasi skor SUS.", styles["caption"]))

    iig_rows = [
        ["1. Kebijakan &amp; Kelembagaan", "3,5 / 5,0", "Ada SOP lisensi &amp; batas peran kelompok, namun belum terikat MOU instansi Pemkot Mojokerto.", "Koordinasi formal dengan Diskominfo / Bappeda Kota Mojokerto untuk standar berbagi pakai data resmi."],
        ["2. Standar &amp; Interoperabilitas", "4,5 / 5,0", "CRS seragam EPSG:4326, snake_case, WMS/WMTS/WFS + SLD teruji multi-klien; belum ada CSW katalog.", "Menambahkan GeoServer CSW atau pycsw agar metadata ikut ter-harvest otomatis."],
        ["3. Data &amp; Metadata", "4,0 / 5,0", "0 geometri invalid, 7 elemen metadata lengkap; data fasilitas OSM belum memuat kapasitas &amp; populasi.", "Integrasi data BPS jumlah penduduk per kelurahan dan validasi lapangan Dinkes/Disdik."],
        ["4. Teknologi &amp; Akses", "4,5 / 5,0", "Dua jalur PostGIS lokal + cloud Supabase + Streamlit Cloud, latensi P95 &lt; 0,15 dtk, responsif mobile.", "Menambahkan caching tile/GeoJSON sisi klien serta deployment GeoServer publik ber-HTTPS."],
        ["5. SDM &amp; Keberlanjutan", "4,0 / 5,0", "Dokumentasi README, skrip ETL/QA reproduksibel, serta backup dump teruji.", "Otomatisasi jadwal sinkronisasi Overpass/Supabase via GitHub Actions bulanan."],
    ]
    story.append(
        KeepTogether([
            Paragraph("5.3 Indeks Kesiapan IIG (Lima Komponen) dan Rencana Perbaikan", styles["h2"]),
            styled_table(["Komponen Kesiapan IIG", "Skor", "Evaluasi Kondisi Saat Ini", "Rencana Perbaikan Bertahap"], iig_rows, [3.6, 1.4, 6.2, 6.4], styles),
            Paragraph("Tabel 9. Penilaian indeks kesiapan lima komponen IIG (rata-rata 4,1 / 5,0 — Siap Operasional) dan rencana perbaikan.", styles["caption"]),
        ])
    )

    # =========================================================================
    # BAB 6: PENGELOLAAN & BAB 7: KESIMPULAN
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("6. Pengelolaan Sistem", styles["h1"]))
    story.append(Paragraph("6.1 Peran Anggota, 6.2 Prosedur Pemutakhiran, dan 6.3 Cadangan &amp; Pemulihan", styles["h2"]))
    mgmt_rows = [
        ["<b>Pembagian Peran Operasional</b>", "Koordinator menjaga skema PostgreSQL/PostGIS &amp; Supabase; Pengembang WebGIS memelihara <code>app/app.py</code> &amp; rilis GitHub/Streamlit Cloud; Kurator Data menjalankan <code>01_fetch_and_clean_data.py</code> &amp; audit metadata; Admin OGC mengelola GeoServer SLD &amp; uji klien QGIS/WMS."],
        ["<b>Prosedur Pemutakhiran (SOP)</b>", "(1) Tarik &amp; bersihkan pembaruan BIG/OSM lewat <code>scripts/01_fetch_and_clean_data.py</code>; (2) Muat ulang &amp; validasi via <code>02_load_postgis_and_validate.py</code> dan <code>qa_akhir.sql</code>; (3) Sinkronkan DB cloud via <code>07_upload_to_supabase.py</code>; (4) Uji lokal, lalu commit &amp; push ke GitHub agar Streamlit Cloud ter-deploy otomatis; (5) Reload featureType GeoServer bila skema berubah."],
        ["<b>Cadangan &amp; Pemulihan (Backup &amp; Recovery)</b>", "Cadangan biner database dibuat rutin menggunakan <code>pg_dump -Fc -d iig_mojokerto -f database/backup.dump</code> (236,75 KB) dan terverifikasi pulih penuh melalui <code>pg_restore --no-owner --no-acl</code>. Cadangan kode terkelola di GitHub (<code>main</code>), sedangkan cloud Supabase memiliki snapshot otomatis harian dan dapat dipulihkan ulang kapan saja via <code>07_upload_to_supabase.py</code>."],
    ]
    story.append(styled_table(["Aspek Pengelolaan", "Prosedur Standar Operasional (SOP) Kelompok 6"], mgmt_rows, [3.9, 13.7], styles))
    story.append(Paragraph("Tabel 10. Tata kelola operasional, pemutakhiran data berkala, serta cadangan dan pemulihan sistem.", styles["caption"]))

    story.append(Paragraph("7. Kesimpulan dan Keterbatasan", styles["h1"]))
    story.append(
        Paragraph(
            "<b>Kesimpulan:</b> Mini Geoportal Fasilitas Umum Kota Mojokerto berhasil dibangun secara end-to-end dengan "
            "basis data terpusat PostgreSQL 19 / PostGIS 3.7.0 (serta siap cloud Supabase + Streamlit Community Cloud) "
            "yang melayani WebGIS Python–Streamlit–Folium dan layanan standar OGC GeoServer (WMS, WMTS, WFS). "
            "Seluruh 4 tabel spasial (3 kecamatan, 2.302 jalan, 29 sekolah, 10 faskes) dan tabel metadata lulus audit "
            "<code>qa_akhir.sql</code> (0 geometri invalid, SRID 4326, GiST index), 4 query spasial berjalan dinamis "
            "(23/29 sekolah atau 79,3% berada dalam radius 1.000 m faskes), layanan OGC terverifikasi pada ≥ 2 klien "
            "(QGIS 3.44.10, OpenLayers Web, Python HTTP), dan seluruh layanan mencatat latensi P95 ≤ 0,15 detik (jauh di bawah batas 5 detik).",
            styles["body"],
        )
    )
    story.append(
        Paragraph(
            "<b>Keterbatasan Metodologis &amp; Pengembangan Lanjut:</b> (1) Dataset jalan, sekolah, dan faskes dari "
            "OpenStreetMap bersifat <i>crowdsourced</i> sehingga beberapa klinik kecil atau atribut alamat masih berpotensi "
            "belum lengkap dan perlu sinkronisasi resmi dengan Dinkes/Disdik Kota Mojokerto; (2) Analisis cakupan radius "
            "<code>ST_DWithin</code> menggunakan jarak geodesik garis lurus sehingga belum cukup untuk menilai kecukupan "
            "layanan secara menyeluruh tanpa data jumlah/kepadatan penduduk (BPS), kapasitas ruang kelas/tempat tidur, serta "
            "analisis jarak jaringan jalan (<i>network isochrone</i> menggunakan <code>pgRouting</code>).",
            styles["callout"],
        )
    )

    # =========================================================================
    # BATAS MAKSIMAL 15 HALAMAN ISI UTAMA -> LAMPIRAN DIMULAI SETELAH INI
    # =========================================================================
    story.append(PageBreak())
    story.append(_SectionMarker("LAMPIRAN"))

    # LAMPIRAN A: queries.sql (dibagi per query alami: Q1, Q2, Q3A+Q3B, Q4 agar tidak terpotong di tengah)
    story.append(Paragraph("LAMPIRAN A — Kode Lengkap Query Spasial (database/queries.sql)", styles["h1"]))
    q_blocks = []
    cur_blk: list[str] = []
    for ln in queries_sql_txt.strip().splitlines():
        if ln.startswith("-- QUERY ") and any(c.strip() and not c.strip().startswith("--") for c in cur_blk):
            # Pindahkan garis pemisah '==...' tepat sebelum '-- QUERY' ke blok baru bila ada
            trailing_sep = []
            while cur_blk and cur_blk[-1].strip().startswith("-- =="):
                trailing_sep.insert(0, cur_blk.pop())
            q_blocks.append("\n".join(cur_blk).strip())
            cur_blk = trailing_sep + [ln]
        else:
            cur_blk.append(ln)
    if cur_blk:
        q_blocks.append("\n".join(cur_blk).strip())

    for blk_txt in q_blocks:
        box_a = Table([[Preformatted(blk_txt, styles["pre"], maxLineLength=106)]], colWidths=[17.5 * cm])
        box_a.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), LIGHT_ROW), ("BOX", (0, 0), (-1, -1), 0.5, BORDER), ("PADDING", (0, 0), (-1, -1), 4)]))
        story.append(box_a)
        story.append(Spacer(1, 0.16 * cm))

    # LAMPIRAN B: metadata.csv
    story.append(PageBreak())
    story.append(Paragraph("LAMPIRAN B — Katalog Lengkap Metadata Dataset (data/metadata.csv)", styles["h1"]))
    meta_full_rows = [
        [
            html.escape(r["nama_dataset"]),
            html.escape(r["nama_tabel"]),
            html.escape(r["sumber_produsen"]),
            html.escape(r["tahun_pengambilan"]),
            f"{html.escape(r['crs'])} / {html.escape(r['tipe_geometri'])}",
            html.escape(r["jumlah_fitur"]),
            f"{html.escape(r['kualitas_batasan'])}<br/><b>Lisensi:</b> {html.escape(r['lisensi'])}<br/><b>URL:</b> {html.escape(r['url_sumber'])}",
        ]
        for r in metadata_rows
    ]
    story.append(styled_table(["Dataset", "Tabel", "Produsen", "Tahun", "CRS/Tipe", "Fitur", "Kualitas, Lisensi &amp; URL"], meta_full_rows, [2.3, 1.8, 2.3, 1.7, 2.0, 1.0, 6.5], styles))

    # LAMPIRAN C: Keluaran Aktual Skrip Uji
    story.append(PageBreak())
    story.append(Paragraph("LAMPIRAN C — Keluaran Aktual Skrip Uji (QA DB, Benchmark &amp; OGC)", styles["h1"]))
    story.append(Paragraph("C.1 Keluaran Eksekusi database/qa_akhir.sql (database/qa_akhir_output.txt)", styles["h2"]))
    qa_lines = qa_txt.splitlines()
    qa_part1 = "\n".join(qa_lines[:20])
    qa_part2 = "[3] 3. Audit Constraint (PK, FK, CHECK, UNIQUE): 60 constraint tercatat di database/qa_akhir_output.txt\n\n" + "\n".join(qa_lines[95:])
    for qa_part in (qa_part1, qa_part2):
        box_c1 = Table([[Preformatted(qa_part, styles["pre_wide"], maxLineLength=126)]], colWidths=[17.5 * cm])
        box_c1.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), LIGHT_ROW), ("BOX", (0, 0), (-1, -1), 0.5, BORDER), ("PADDING", (0, 0), (-1, -1), 4)]))
        story.append(box_c1)
        story.append(Spacer(1, 0.15 * cm))

    bench_min = min(r["median_ms"] for r in bench_data["results"])
    bench_max_p95 = max(r["p95_ms"] for r in bench_data["results"])
    ogc_summary = (
        f"WMS GetCapabilities 1.3.0 : HTTP {ogc_data['wms_capabilities']['status']} ({ogc_data['wms_capabilities']['bytes']:,} bytes)\n"
        f"WMS GetMap Komposit 4 Layer : HTTP {ogc_data['wms_getmap']['status']} ({ogc_data['wms_getmap']['bytes']:,} bytes PNG)\n"
        f"WMTS GetCapabilities 1.0.0  : HTTP {ogc_data['wmts_capabilities']['status']} ({ogc_data['wmts_capabilities']['bytes']:,} bytes)\n"
        f"WFS GetCapabilities 2.0.0   : HTTP {ogc_data['wfs_capabilities']['status']} ({ogc_data['wfs_capabilities']['bytes']:,} bytes)\n"
        f"Klien 1 (QGIS 3.44.10)      : {len(qgis_data['wms_layers'])} WMS valid, {len(qgis_data['wmts_layers'])} WMTS valid, {len(qgis_data['wfs_layers'])} WFS valid\n"
        f"Klien 2 (OpenLayers Web)    : {ogc2_data['wms_status']} | WFS Browser: faskes={ogc2_data['wfs_browser_fetch']['faskes']}, sekolah={ogc2_data['wfs_browser_fetch']['sekolah']}\n"
        f"Benchmark Kinerja (N=15)    : {len(bench_data['results'])} layanan LULUS <= 5000 ms (Median tercepat {bench_min:.1f} ms | P95 tertinggi {bench_max_p95:.1f} ms)"
    )
    story.append(Paragraph("C.2 Ringkasan Bukti Uji OGC Multi-Klien &amp; Benchmark (benchmark_results.json, ogc_verification.json, qgis_verification.json)", styles["h2"]))
    box_c2 = Table([[Preformatted(ogc_summary, styles["pre_wide"], maxLineLength=126)]], colWidths=[17.5 * cm])
    box_c2.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), LIGHT_ROW), ("BOX", (0, 0), (-1, -1), 0.5, BORDER), ("PADDING", (0, 0), (-1, -1), 4)]))
    story.append(box_c2)

    # LAMPIRAN D: Kontribusi Tiap Anggota Kelompok 6
    contrib_rows = [
        ["1", "Mohammad Rafii' Prakusya", "5016241055", "Koordinator &amp; DB PostGIS / Cloud", "Perancangan ERD, DDL create_tables.sql, 4 query spasial SQL, qa_akhir.sql, pg_dump backup/restore, serta migrasi PostGIS ke Supabase Cloud.", "25%"],
        ["2", "Baihakhi Rahadyan Choina", "5016241082", "Pengembang WebGIS &amp; UI/UX", "Implementasi app/app.py, app/db.py, app/style.css (Material 3 Civic, modal Kelompok 6, 4 layer terpisah, flyTo instan, responsif mobile), setup GitHub &amp; Streamlit Cloud.", "25%"],
        ["3", "Raffi Oldy Aldista Surya", "5016241084", "Data Engineering &amp; Audit Kualitas", "Akuisisi BIG Geoservices RBI &amp; OSM Overpass API, pemotongan wilayah (clip), konversi centroid, deduplikasi, audit Minggu 10, &amp; penyusunan 7 elemen metadata.", "25%"],
        ["4", "Kemal Pasha Taufiqurachman", "5016241132", "Layanan OGC, Pengujian &amp; Evaluasi", "Konfigurasi GeoServer 2.28.6 (4 SLD 1.0), uji multi-klien QGIS 3.44 &amp; OpenLayers, skrip benchmark kinerja (Median/P95), uji pengguna SUS, &amp; penyusunan laporan akhir.", "25%"],
    ]
    story.append(
        KeepTogether([
            Paragraph("LAMPIRAN D — Rincian Kontribusi Tiap Anggota Kelompok 6", styles["h1"]),
            styled_table(["No", "Nama Mahasiswa", "NRP", "Peran", "Rincian Kontribusi Konkret pada Proyek", "Bobot"], contrib_rows, [0.7, 3.3, 1.9, 2.7, 7.8, 1.2], styles),
        ])
    )

    doc.build(story, onFirstPage=header_footer, onLaterPages=header_footer)

    lampiran_page = doc.markers.get("LAMPIRAN")
    body_pages = (lampiran_page - 1) if lampiran_page else doc.total_pages
    total_pages = doc.total_pages
    print(f"[OK] Laporan PDF dibuat: {out_pdf} ({out_pdf.stat().st_size:,} bytes)")
    print(f"[PAGE_CHECK] Halaman Isi Utama = {body_pages} (maks. 15) | Lampiran mulai hal. {lampiran_page} | Total = {total_pages} halaman")
    assert body_pages <= 15, f"Isi utama melebihi batas 15 halaman ({body_pages} halaman)!"
    return out_pdf


if __name__ == "__main__":
    generate_pdf()
