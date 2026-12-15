"""
Aplikasi WebGIS Mini Geoportal Fasilitas Umum Kota Mojokerto
Berbasis Python + Streamlit + Folium + PostgreSQL/PostGIS + GeoServer (WMS/WFS)

Struktur Halaman & Navigasi Responsif:
- Desktop (>= 901px) : Navigasi Header Atas (Sidebar disembunyikan), Panel Kontrol Peta mengambang di kanan peta
- Mobile  (<= 900px) : Navigasi Sidebar Drawer (Header disembunyikan), Panel Kontrol menumpuk rapi di bawah peta
- Halaman            : Beranda (?page=home), Peta Interaktif (?page=peta), Analisis Spasial (?page=analisis)

Sumber Data : Database PostgreSQL/PostGIS 'iig_mojokerto' (Dinamis via SQL Spasial)
Stylesheet  : app/style.css (Material 3 Civic Design System)
"""

from __future__ import annotations

import base64
import html
import sys
from pathlib import Path

import folium
import geopandas as gpd
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
from streamlit_folium import st_folium

APP_DIR = Path(__file__).resolve().parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

from db import (
    create_db_engine,
    get_db_config,
    get_filter_options,
    query_batas_kecamatan,
    query_faskes,
    query_faskes_buffers,
    query_jalan_summary,
    query_jaringan_jalan,
    query_metadata_dataset,
    query_road_connectivity,
    query_sekolah_with_service_status,
    query_summary_per_kecamatan,
    test_connection,
)

# -----------------------------------------------------------------------------
# Konfigurasi Halaman 
# -----------------------------------------------------------------------------
st.set_page_config(
    page_title="Geoportal Fasilitas Umum Kota Mojokerto",
    page_icon="🗺️",
    layout="wide",
    initial_sidebar_state="collapsed",
)


@st.cache_data
def get_image_data_uri(img_path_str: str, mime: str = "image/jpeg") -> str:
    """Encode aset gambar lokal jadi data URI agar selalu tampil offline/lokal."""
    p = Path(img_path_str)
    if not p.exists():
        return ""
    b64 = base64.b64encode(p.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def render_html(markup: str) -> None:
    """Render HTML bersih tanpa indentasi/baris kosong agar CommonMark tidak mengubah jadi blok kode."""
    cleaned = "\n".join(line.lstrip() for line in markup.splitlines() if line.strip())
    st.markdown(cleaned, unsafe_allow_html=True)


def load_css(css_path: Path, bg_image_path: Path) -> None:
    """Load Google Fonts, Material Symbols, dan stylesheet CSS (app/style.css)."""
    raw_uri = get_image_data_uri(str(bg_image_path), mime="image/jpeg")
    bg_uri = f"url('{raw_uri}')" if raw_uri else "none"
    css_text = css_path.read_text(encoding="utf-8") if css_path.exists() else ""
    font_links = (
        '<link rel="preconnect" href="https://fonts.googleapis.com">'
        '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
        '<link href="https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@600;700&family=Geist:wght@400;500;600&family=Space+Mono:wght@400;700&display=swap" rel="stylesheet">'
        '<link href="https://fonts.googleapis.com/css2?family=Material+Symbols+Outlined:opsz,wght,FILL,GRAD@24,400,1,0&display=swap" rel="stylesheet">'
    )
    st.markdown(font_links, unsafe_allow_html=True)
    st.markdown(
        f"<style>\n:root {{ --hero-bg-image: {bg_uri}; }}\n{css_text}\n</style>",
        unsafe_allow_html=True,
    )


load_css(APP_DIR / "style.css", APP_DIR / "assets" / "bg_mojokerto.jpg")

# Warna Simbolisasi Peta 
SEKOLAH_COLORS = {
    "SD": "#DC2626",
    "SMP": "#00288E",
    "SMA": "#0284C7",
    "SMK": "#7C3AED",
}
FASKES_COLORS = {
    "Rumah Sakit": "#D63E2A",
    "Puskesmas": "#72B026",
    "Klinik": "#F69730",
}
JALAN_STYLE = {
    "arteri": ("#BA1A1A", 3.0),
    "kolektor": ("#D97706", 2.2),
    "lokal": ("#525C87", 1.3),
    "lingkungan": ("#757684", 0.9),
    "lainnya": ("#C4C5D5", 0.8),
}
KECAMATAN_FILL = {
    "Magersari": "#00288E",
    "Kranggan": "#525C87",
    "Prajurit Kulon": "#611E00",
}


@st.cache_resource
def get_engine():
    return create_db_engine()


def safe_str(val) -> str:
    return html.escape(str(val)) if val is not None and str(val).strip() != "" else "-"


def get_current_page() -> str:
    raw = str(st.query_params.get("page", "home")).strip().lower()
    return raw if raw in {"home", "peta", "analisis"} else "home"


def get_brand_logo_html() -> str:
    """Kembalikan HTML logo Kota Mojokerto"""
    logo_uri = get_image_data_uri(str(APP_DIR / "assets" / "logo_mojokerto.png"), mime="image/png")
    if logo_uri:
        return f'<img src="{logo_uri}" alt="Logo Kota Mojokerto" class="civic-logo-img" />'
    return ""


def build_top_nav_links(active_page: str) -> str:
    """Beranda, Peta Interaktif, dan Analisis Spasial."""
    items = [
        ("home", "Beranda"),
        ("peta", "Peta Interaktif"),
        ("analisis", "Analisis Spasial"),
    ]
    links = []
    for key, label in items:
        cls = "nav-pill nav-pill-active" if active_page == key else "nav-pill"
        links.append(f'<a href="?page={key}" target="_self" class="{cls}">{label}</a>')
    return "".join(links)


def build_unified_header_html(active_page: str, transparent: bool = False) -> str:
    """Bangun HTML header"""
    nav_html = build_top_nav_links(active_page)
    logo_html = get_brand_logo_html()
    variant_cls = "header-transparent" if transparent else "header-filled"

    return f"""
        <div class="site-header-wrap {variant_cls}">
            <div class="site-header-scrim" aria-hidden="true"></div>
            <header class="site-header-bar">
                <a href="?page=home" target="_self" class="hero-brand" title="Beranda Geoportal Kota Mojokerto">
                    <div class="civic-logo-wrap">{logo_html}</div>
                    <div>
                        <div class="hero-brand-title">Geoportal Kota Mojokerto</div>
                        <div class="hero-brand-sub">Portal Informasi Fasilitas Umum</div>
                    </div>
                </a>
                <nav aria-label="Navigasi utama" class="top-nav-links">
                    {nav_html}
                </nav>
            </header>
        </div>
    """


def render_subpage_navbar(active_page: str) -> None:
    """Render header di halaman Peta Interaktif dan Analisis Spasial."""
    render_html(build_unified_header_html(active_page, transparent=False))


def render_mobile_sidebar(active_page: str) -> None:
    """Render drawer navigasi di st.sidebar khusus untuk tampilan mobile"""
    logo_html = get_brand_logo_html()
    nav_items = [
        ("home", "Beranda", "home"),
        ("peta", "Peta Interaktif", "map"),
        ("analisis", "Analisis Spasial", "analytics"),
    ]
    links_html = []
    for key, label, icon in nav_items:
        act_cls = " mobile-sb-active" if active_page == key else ""
        links_html.append(
            f'<a href="?page={key}" target="_self" class="mobile-sb-link{act_cls}">'
            f'<span class="material-symbols-outlined" style="font-size:20px;">{icon}</span>'
            f'<span>{label}</span>'
            f'</a>'
        )

    with st.sidebar:
        render_html(
            f"""
            <div class="mobile-sb-brand">
                <div class="civic-logo-wrap">{logo_html}</div>
                <div>
                    <div class="mobile-sb-title">Geoportal Kota Mojokerto</div>
                    <div class="mobile-sb-sub">Portal Informasi Fasilitas Umum</div>
                </div>
            </div>
            <nav class="mobile-sb-nav" aria-label="Navigasi Mobile">
                {''.join(links_html)}
            </nav>
            <div class="mobile-sb-info">
                <b>Wilayah Studi:</b><br/>
                Kec. Magersari, Kec. Kranggan, dan Kec. Prajurit Kulon — Kota Mojokerto.<br/><br/>
            </div>
            """
        )


def render_home_fullscreen(
    n_total: int,
    n_kec: int,
    n_layers: int,
    n_faskes: int,
    n_sekolah: int,
) -> None:
    """Render Beranda"""
    header_html = build_unified_header_html("home", transparent=True)

    render_html(
        f"""
        <section class="home-hero-fullscreen">
            <div class="hero-scrim" aria-hidden="true"></div>
            <div class="home-header-shell">
                {header_html}
            </div>
            <div class="hero-center-wrap">
                <div class="hero-frosted">
                    <div class="hero-meta-row">
                        <span class="hero-city-chip">
                            <span class="material-symbols-outlined" style="font-size:15px;">location_city</span>
                            Kota Mojokerto · Magersari · Kranggan · Prajurit Kulon
                        </span>
                    </div>
                    <h1 class="hero-headline">Geoportal Fasilitas Umum Kota Mojokerto</h1>
                    <p class="hero-desc">
                        Platform informasi geospasial terpadu berbasis <b>PostgreSQL/PostGIS</b> untuk menemukan lokasi
                        fasilitas kesehatan, sekolah (SD/SMP/SMA/SMK), jaringan jalan, serta analisis radius pelayanan
                        di Kota Mojokerto, terintegrasi dengan layanan terbuka <b>GeoServer WMS/WMTS/WFS</b>.
                    </p>
                    <form action="" method="get" target="_self" class="hero-search-form" role="search">
                        <input type="hidden" name="page" value="peta" />
                        <input type="search" name="q" class="hero-search-input" aria-label="Cari fasilitas umum di Kota Mojokerto" placeholder="Cari puskesmas, rumah sakit, sekolah, alamat, atau kecamatan..." />
                        <button type="submit" class="hero-search-btn">
                            <span class="material-symbols-outlined" style="font-size:18px;">search</span>
                            <span>Cari</span>
                        </button>
                    </form>
                    <div class="hero-quick-actions">
                        <a href="?page=peta&amp;q=Puskesmas" target="_self" class="hero-quick-link">
                            <span class="material-symbols-outlined" style="font-size:15px;color:#15803D;">local_hospital</span>
                            Puskesmas &amp; RS ({n_faskes})
                        </a>
                        <a href="?page=peta&amp;q=SDN" target="_self" class="hero-quick-link">
                            <span class="material-symbols-outlined" style="font-size:15px;color:#00288E;">school</span>
                            Sekolah SD–SMK ({n_sekolah})
                        </a>
                        <a href="?page=analisis" target="_self" class="hero-quick-link">
                            <span class="material-symbols-outlined" style="font-size:15px;color:#611E00;">analytics</span>
                            Analisis Radius
                        </a>
                    </div>
                </div>
                <div class="hero-stats-grid">
                    <div class="hero-stat-item">
                        <div class="hero-stat-icon">
                            <span class="material-symbols-outlined" aria-hidden="true">location_on</span>
                        </div>
                        <div>
                            <div class="hero-stat-num">{n_total}</div>
                            <div class="hero-stat-label">Fasilitas Umum Terdata</div>
                        </div>
                    </div>
                    <div class="hero-stat-item">
                        <div class="hero-stat-icon">
                            <span class="material-symbols-outlined" aria-hidden="true">map</span>
                        </div>
                        <div>
                            <div class="hero-stat-num">{n_kec}</div>
                            <div class="hero-stat-label">Kecamatan Tercakup</div>
                        </div>
                    </div>
                    <div class="hero-stat-item">
                        <div class="hero-stat-icon">
                            <span class="material-symbols-outlined" aria-hidden="true">layers</span>
                        </div>
                        <div>
                            <div class="hero-stat-num">{n_layers}</div>
                            <div class="hero-stat-label">Layer Data Spasial</div>
                        </div>
                    </div>
                </div>
            </div>
            <div class="hero-bottom-strip">
                <a href="#popup-kelompok" class="hero-team-trigger">
                    <span class="material-symbols-outlined" style="font-size:18px;">groups</span>
                    <span>Anggota Kelompok</span>
                </a>
            </div>
        </section>
        <div id="popup-kelompok" class="team-modal-overlay" role="dialog" aria-modal="true" aria-labelledby="team-modal-title">
            <a href="#tutup" class="team-modal-backdrop" aria-label="Tutup popup anggota kelompok"></a>
            <div class="team-modal-dialog">
                <div class="team-header">
                    <div class="team-title-wrap">
                        <span class="material-symbols-outlined" aria-hidden="true">groups</span>
                        <div>
                            <h2 id="team-modal-title" class="team-title">Kelompok 6</h2>
                            <div class="team-subtitle-chip">4 Anggota Kelompok · Infrastruktur Informasi Geospasial</div>
                        </div>
                    </div>
                    <a href="#tutup" class="team-modal-close" aria-label="Tutup popup">
                        <span class="material-symbols-outlined" style="font-size:20px;">close</span>
                    </a>
                </div>
                <div class="team-grid">
                    <div class="team-card">
                        <div class="team-badge team-badge-1">01</div>
                        <div class="team-info">
                            <div class="team-name">Mohammad Rafii&#39; Prakusya</div>
                            <div class="team-nrp">5016241055</div>
                        </div>
                    </div>
                    <div class="team-card">
                        <div class="team-badge team-badge-2">02</div>
                        <div class="team-info">
                            <div class="team-name">Baihakhi Rahadyan Choina</div>
                            <div class="team-nrp">5016241082</div>
                        </div>
                    </div>
                    <div class="team-card">
                        <div class="team-badge team-badge-3">03</div>
                        <div class="team-info">
                            <div class="team-name">Raffi Oldy Aldista Surya</div>
                            <div class="team-nrp">5016241084</div>
                        </div>
                    </div>
                    <div class="team-card">
                        <div class="team-badge team-badge-4">04</div>
                        <div class="team-info">
                            <div class="team-name">Kemal Pasha Taufiqurachman</div>
                            <div class="team-nrp">5016241132</div>
                        </div>
                    </div>
                </div>
                <div class="team-modal-footer">
                    <span class="team-modal-note">Geoportal Fasilitas Umum Kota Mojokerto</span>
                    <a href="#tutup" class="team-modal-close-btn">Tutup</a>
                </div>
            </div>
        </div>
        """
    )


def apply_search_filter(
    sekolah_gdf: gpd.GeoDataFrame,
    faskes_gdf: gpd.GeoDataFrame,
    buffer_gdf: gpd.GeoDataFrame,
    query_text: str,
) -> tuple[gpd.GeoDataFrame, gpd.GeoDataFrame, gpd.GeoDataFrame]:
    """Filter hasil query PostGIS berdasarkan kata kunci"""
    q = (query_text or "").strip().lower()
    if not q:
        return sekolah_gdf, faskes_gdf, buffer_gdf

    if not sekolah_gdf.empty:
        s_mask = (
            sekolah_gdf["nama"].fillna("").str.lower().str.contains(q, regex=False)
            | sekolah_gdf["jenjang"].fillna("").str.lower().str.contains(q, regex=False)
            | sekolah_gdf["kecamatan"].fillna("").str.lower().str.contains(q, regex=False)
            | sekolah_gdf["alamat"].fillna("").str.lower().str.contains(q, regex=False)
        )
        sekolah_out = sekolah_gdf[s_mask].copy()
    else:
        sekolah_out = sekolah_gdf

    if not faskes_gdf.empty:
        f_mask = (
            faskes_gdf["nama"].fillna("").str.lower().str.contains(q, regex=False)
            | faskes_gdf["jenis_faskes"].fillna("").str.lower().str.contains(q, regex=False)
            | faskes_gdf["kecamatan"].fillna("").str.lower().str.contains(q, regex=False)
            | faskes_gdf["alamat"].fillna("").str.lower().str.contains(q, regex=False)
            | faskes_gdf["operator"].fillna("").str.lower().str.contains(q, regex=False)
        )
        faskes_out = faskes_gdf[f_mask].copy()
    else:
        faskes_out = faskes_gdf

    if not buffer_gdf.empty and not faskes_out.empty:
        active_ids = set(faskes_out["id"].tolist())
        buffer_out = buffer_gdf[buffer_gdf["id"].isin(active_ids)].copy()
    else:
        buffer_out = gpd.GeoDataFrame(geometry=[], crs="EPSG:4326")

    return sekolah_out, faskes_out, buffer_out


def build_interactive_map(
    batas_gdf: gpd.GeoDataFrame,
    jalan_gdf: gpd.GeoDataFrame,
    sekolah_gdf: gpd.GeoDataFrame,
    faskes_gdf: gpd.GeoDataFrame,
    buffer_gdf: gpd.GeoDataFrame,
    show_batas: bool,
    show_jalan: bool,
    show_sekolah: bool,
    show_faskes: bool,
    show_buffer: bool,
    basemap: str,
    radius_m: int,
) -> folium.Map:
    """Peta Interaktif"""
    if not batas_gdf.empty:
        minx, miny, maxx, maxy = batas_gdf.total_bounds
        lon_offset = (maxx - minx) * 0.20
        center = [(miny + maxy) / 2.0, ((minx + maxx) / 2.0) + lon_offset]
        zoom = 13 if len(batas_gdf) > 1 else 14
    else:
        center = [-7.4705, 112.4520]
        zoom = 13

    tiles_cfg = {
        "OpenStreetMap Standard": ("OpenStreetMap", None),
        "Esri Light Gray (Bersih)": (
            "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}",
            "Tiles &copy; Esri &mdash; Esri, DeLorme, NAVTEQ",
        ),
        "Esri World Imagery": (
            "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
            "Tiles &copy; Esri &mdash; Source: Esri, Maxar, Earthstar Geographics",
        ),
    }
    tile_url, tile_attr = tiles_cfg.get(basemap, ("OpenStreetMap", None))

    fmap = folium.Map(
        location=center,
        zoom_start=zoom,
        tiles=tile_url,
        attr=tile_attr,
        control_scale=True,
    )
    fmap.get_root().header.add_child(
        folium.Element(
            "<style>"
            "path.leaflet-interactive:focus, .leaflet-interactive:focus { outline: none !important; }"
            "</style>"
        )
    )

    if show_batas and not batas_gdf.empty:
        fg_batas = folium.FeatureGroup(name="Batas Kecamatan (BIG RBI)", show=True)
        for _, row in batas_gdf.iterrows():
            kec = row["nama_kecamatan"]
            fill_col = KECAMATAN_FILL.get(kec, "#00288E")
            popup_html = f"""
            <div style="font-family:'Geist',sans-serif;min-width:215px;">
                <h4 style="margin:0 0 6px 0;color:#00288E;border-bottom:2px solid {fill_col};padding-bottom:3px;">
                    Kecamatan {safe_str(kec)}
                </h4>
                <table style="font-size:12px;width:100%;">
                    <tr><td><b>Kode PUM</b></td><td>: {safe_str(row['kode_kecamatan'])}</td></tr>
                    <tr><td><b>Kota/Prov</b></td><td>: {safe_str(row['kota'])}, {safe_str(row['provinsi'])}</td></tr>
                    <tr><td><b>Luas Wilayah</b></td><td>: {float(row['luas_km2']):.2f} km²</td></tr>
                    <tr><td><b>Total Sekolah</b></td><td>: {int(row['total_sekolah_wilayah'])} unit</td></tr>
                    <tr><td><b>Total Faskes</b></td><td>: {int(row['total_faskes_wilayah'])} unit</td></tr>
                </table>
            </div>
            """
            folium.GeoJson(
                row["geom"].__geo_interface__,
                style_function=lambda _feat, fc=fill_col: {
                    "fillColor": fc,
                    "color": fc,
                    "weight": 2.2,
                    "dashArray": "5, 4",
                    "fillOpacity": 0.13,
                },
                tooltip=folium.Tooltip(f"Kecamatan {kec} ({float(row['luas_km2']):.2f} km²)"),
                popup=folium.Popup(popup_html, max_width=280),
            ).add_to(fg_batas)
        fg_batas.add_to(fmap)

    if show_batas and basemap == "Esri World Imagery" and not batas_gdf.empty:
        fg_kec_lbl = folium.FeatureGroup(name="Label Nama Kecamatan (Satelit)", show=True)
        for _, row in batas_gdf.iterrows():
            kec = str(row["nama_kecamatan"])
            rep_pt = row["geom"].representative_point()
            label_html = (
                '<div style="'
                'position:relative;display:inline-block;transform:translate(-50%,-50%);'
                'white-space:nowrap;pointer-events:none;user-select:none;'
                "font-family:'Geist','Segoe UI',sans-serif;font-size:14px;font-weight:700;"
                'letter-spacing:0.01em;color:#FFFFFF;'
                '-webkit-text-stroke:3.2px rgba(15,23,42,0.92);paint-order:stroke fill;'
                'text-shadow:0 1px 4px rgba(15,23,42,0.85),0 0 2px rgba(15,23,42,0.95);'
                f'">{safe_str(kec)}</div>'
            )
            folium.Marker(
                location=[float(rep_pt.y), float(rep_pt.x)],
                icon=folium.DivIcon(
                    html=label_html,
                    icon_size=(0, 0),
                    icon_anchor=(0, 0),
                ),
                interactive=False,
            ).add_to(fg_kec_lbl)
        fg_kec_lbl.add_to(fmap)

    if show_jalan and not jalan_gdf.empty:
        fg_jalan = folium.FeatureGroup(name="Jaringan Jalan", show=True)
        for kelas, grp in jalan_gdf.groupby("kelas_jalan"):
            color, weight = JALAN_STYLE.get(str(kelas), ("#757684", 1.0))
            gj = folium.GeoJson(
                grp[["nama_jalan", "kelas_jalan", "tipe_highway", "permukaan", "panjang_m", "kecamatan", "geom"]].__geo_interface__,
                style_function=lambda _feat, c=color, w=weight: {
                    "color": c,
                    "weight": w,
                    "opacity": 0.82,
                },
                popup=folium.GeoJsonPopup(
                    fields=["nama_jalan", "kelas_jalan", "tipe_highway", "permukaan", "panjang_m", "kecamatan"],
                    aliases=["Nama Jalan:", "Kelas Jalan:", "Tipe OSM:", "Permukaan:", "Panjang (m):", "Kecamatan:"],
                    localize=True,
                    labels=True,
                ),
                tooltip=folium.GeoJsonTooltip(
                    fields=["nama_jalan", "kelas_jalan"],
                    aliases=["Jalan:", "Kelas:"],
                ),
            )
            gj.add_to(fg_jalan)
        fg_jalan.add_to(fmap)

    if show_buffer and not buffer_gdf.empty:
        fg_buf = folium.FeatureGroup(name=f"Radius Pelayanan Faskes ({radius_m} m)", show=True)
        for _, row in buffer_gdf.iterrows():
            col = FASKES_COLORS.get(row["jenis_faskes"], "#BA1A1A")
            popup_html = f"""
            <div style="font-family:'Geist',sans-serif;min-width:205px;">
                <b style="color:{col};">Zona Radius Pelayanan ({int(row['radius_m'])} m)</b><br/>
                <b>Faskes:</b> {safe_str(row['nama'])}<br/>
                <b>Kategori:</b> {safe_str(row['jenis_faskes'])}<br/>
                <b>Kecamatan:</b> {safe_str(row['kecamatan'])}<br/>
                <small style="color:#444653;">Dihitung langsung di PostGIS (ST_Buffer geography)</small>
            </div>
            """
            folium.GeoJson(
                row["geom"].__geo_interface__,
                style_function=lambda _feat, c=col: {
                    "fillColor": c,
                    "color": c,
                    "weight": 1.6,
                    "dashArray": "4, 4",
                    "fillOpacity": 0.13,
                },
                tooltip=f"Radius {int(row['radius_m'])} m — {row['nama']}",
                popup=folium.Popup(popup_html, max_width=260),
            ).add_to(fg_buf)
        fg_buf.add_to(fmap)

    if show_sekolah and not sekolah_gdf.empty:
        fg_sek = folium.FeatureGroup(name="Sekolah (SD/SMP/SMA/SMK)", show=True)
        for _, row in sekolah_gdf.iterrows():
            col = SEKOLAH_COLORS.get(row["jenjang"], "#00288E")
            in_rad = bool(row["dalam_radius_faskes"])
            status_badge = (
                "<span style='background:#DCFCE7;color:#15803D;padding:2px 6px;border-radius:4px;font-weight:700;'>Terlayani (Dalam Radius)</span>"
                if in_rad
                else "<span style='background:#FFDAD6;color:#BA1A1A;padding:2px 6px;border-radius:4px;font-weight:700;'>Di Luar Radius</span>"
            )
            jarak_txt = (
                f"{float(row['jarak_faskes_m']):.1f} m ({safe_str(row['faskes_terdekat'])})"
                if pd.notna(row["jarak_faskes_m"])
                else "Tidak ada faskes aktif"
            )
            popup_html = f"""
            <div style="font-family:'Geist',sans-serif;min-width:230px;">
                <h4 style="margin:0 0 6px 0;color:#00288E;border-bottom:2px solid {col};padding-bottom:3px;">
                    {safe_str(row['nama'])}
                </h4>
                <table style="font-size:12px;width:100%;">
                    <tr><td><b>Jenjang</b></td><td>: {safe_str(row['jenjang'])} ({safe_str(row['status_sekolah'])})</td></tr>
                    <tr><td><b>Kecamatan</b></td><td>: {safe_str(row['kecamatan'])}</td></tr>
                    <tr><td><b>Alamat</b></td><td>: {safe_str(row['alamat'])}</td></tr>
                    <tr><td><b>Faskes Terdekat</b></td><td>: {jarak_txt}</td></tr>
                    <tr><td><b>Radius {radius_m} m</b></td><td>: {status_badge}</td></tr>
                    <tr><td><b>Asal Geometri</b></td><td>: {safe_str(row['asal_geometri'])}</td></tr>
                </table>
            </div>
            """
            school_pin_svg = (
                '<div style="width:30px;height:36px;filter:drop-shadow(0 2px 3px rgba(15,23,42,0.38));">'
                '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 38" width="30" height="36">'
                '<path d="M16 1 C8.268 1 2 7.268 2 15 C2 23.4 12.6 33.1 15.15 35.35 '
                'C15.63 35.78 16.37 35.78 16.85 35.35 C19.4 33.1 30 23.4 30 15 '
                'C30 7.268 23.732 1 16 1 Z" fill="#FFFFFF"/>'
                f'<circle cx="16" cy="14.6" r="10.8" fill="{col}"/>'
                '<path d="M16 8.3 L8.5 12.3 L16 16.3 L23.5 12.3 Z" fill="#FFFFFF"/>'
                '<path d="M11.3 14.9 L11.3 18.2 C11.3 19.4 13.4 20.4 16 20.4 '
                'C18.6 20.4 20.7 19.4 20.7 18.2 L20.7 14.9 L16 17.4 Z" fill="#FFFFFF"/>'
                '<line x1="22.1" y1="13.2" x2="22.1" y2="18.6" stroke="#FFFFFF" stroke-width="1.6" stroke-linecap="round"/>'
                '<circle cx="22.1" cy="19.1" r="1.0" fill="#FFFFFF"/>'
                '</svg></div>'
            )
            folium.Marker(
                location=[float(row["latitude"]), float(row["longitude"])],
                tooltip=f"[{row['jenjang']}] {row['nama']}",
                popup=folium.Popup(popup_html, max_width=310),
                icon=folium.DivIcon(
                    html=school_pin_svg,
                    icon_size=(30, 36),
                    icon_anchor=(15, 35),
                    popup_anchor=(0, -33),
                ),
            ).add_to(fg_sek)
        fg_sek.add_to(fmap)

    if show_faskes and not faskes_gdf.empty:
        fg_fk = folium.FeatureGroup(name="Fasilitas Kesehatan (RS/Puskesmas/Klinik)", show=True)
        icon_map = {
            "Rumah Sakit": ("red", "medkit"),
            "Puskesmas": ("green", "medkit"),
            "Klinik": ("orange", "medkit"),
        }
        for _, row in faskes_gdf.iterrows():
            col = FASKES_COLORS.get(row["jenis_faskes"], "#BA1A1A")
            m_color, icon_name = icon_map.get(row["jenis_faskes"], ("red", "plus"))
            popup_html = f"""
            <div style="font-family:'Geist',sans-serif;min-width:225px;">
                <h4 style="margin:0 0 6px 0;color:#00288E;border-bottom:2px solid {col};padding-bottom:3px;">
                    {safe_str(row['nama'])}
                </h4>
                <table style="font-size:12px;width:100%;">
                    <tr><td><b>Kategori</b></td><td>: {safe_str(row['jenis_faskes'])}</td></tr>
                    <tr><td><b>Kecamatan</b></td><td>: {safe_str(row['kecamatan'])}</td></tr>
                    <tr><td><b>Operator</b></td><td>: {safe_str(row['operator'])}</td></tr>
                    <tr><td><b>Alamat</b></td><td>: {safe_str(row['alamat'])}</td></tr>
                    <tr><td><b>Koordinat</b></td><td>: {row['latitude']}, {row['longitude']}</td></tr>
                    <tr><td><b>Asal Geometri</b></td><td>: {safe_str(row['asal_geometri'])}</td></tr>
                </table>
            </div>
            """
            folium.Marker(
                location=[float(row["latitude"]), float(row["longitude"])],
                tooltip=f"[{row['jenis_faskes']}] {row['nama']}",
                popup=folium.Popup(popup_html, max_width=300),
                icon=folium.Icon(color=m_color, icon=icon_name, prefix="fa"),
            ).add_to(fg_fk)
        fg_fk.add_to(fmap)

    flyto_listener = folium.Element(
        """
        <script>
        (function() {
            if (window.__mojokertoMsgFlyToReady) return;
            window.__mojokertoMsgFlyToReady = true;

            function getMapInstance() {
                if (window.map_div && typeof window.map_div.flyTo === 'function') {
                    return window.map_div;
                }
                const keys = Object.keys(window);
                for (let i = 0; i < keys.length; i++) {
                    const k = keys[i];
                    if (k.indexOf('map_') === 0 && window[k] && typeof window[k].flyTo === 'function') {
                        return window[k];
                    }
                }
                return null;
            }

            window.addEventListener('message', function(ev) {
                if (!ev.data || ev.data.type !== 'MOJOKERTO_FLYTO') return;
                const lat = parseFloat(ev.data.lat);
                const lon = parseFloat(ev.data.lon);
                const offsetLon = parseFloat(ev.data.offsetLon) || 0;
                const name = ev.data.name ? String(ev.data.name) : '';
                if (Number.isNaN(lat) || Number.isNaN(lon)) return;

                const m = getMapInstance();
                if (!m) return;

                m.flyTo([lat, lon + offsetLon], 17, { animate: true, duration: 0.7 });

                if (m.__tempPing && m.hasLayer(m.__tempPing)) {
                    m.removeLayer(m.__tempPing);
                }
                if (window.L && typeof window.L.circleMarker === 'function') {
                    m.__tempPing = window.L.circleMarker([lat, lon], {
                        radius: 20,
                        color: '#00288E',
                        weight: 3,
                        fillColor: '#00288E',
                        fillOpacity: 0.22,
                        interactive: false
                    }).addTo(m);
                }

                clearTimeout(m.__tempPingTimer);
                m.__tempPingTimer = setTimeout(function() {
                    if (m.__tempPing && m.hasLayer(m.__tempPing)) {
                        m.removeLayer(m.__tempPing);
                    }
                }, 4000);

                setTimeout(function() {
                    let opened = false;
                    m.eachLayer(function(layer) {
                        if (opened) return;
                        if (layer.getLatLng && layer.getPopup && layer.getPopup()) {
                            const ll = layer.getLatLng();
                            if (Math.abs(ll.lat - lat) < 0.00015 && Math.abs(ll.lng - lon) < 0.00015) {
                                layer.openPopup();
                                opened = true;
                            }
                        }
                    });
                    if (!opened && m.__tempPing && name) {
                        const safeName = name.replace(/[&<>"']/g, function(ch) {
                            return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch];
                        });
                        m.__tempPing.bindTooltip(safeName, {
                            permanent: true,
                            direction: 'top',
                            offset: [0, -14]
                        }).openTooltip();
                    }
                }, 720);
            });
        })();
        </script>
        """
    )
    fmap.get_root().html.add_child(flyto_listener)

    return fmap


def build_combined_export_gdf(
    sekolah_gdf: gpd.GeoDataFrame,
    faskes_gdf: gpd.GeoDataFrame,
) -> gpd.GeoDataFrame:
    """Gabungkan sekolah & faskes terfilter jadi satu GeoDataFrame"""
    parts = []
    if not sekolah_gdf.empty:
        s = sekolah_gdf[
            ["id", "nama", "jenjang", "kecamatan", "alamat", "latitude", "longitude", "dalam_radius_faskes", "jarak_faskes_m", "geom"]
        ].copy()
        s["tipe_fasilitas"] = "Sekolah"
        s = s.rename(columns={"jenjang": "kategori"})
        parts.append(s)
    if not faskes_gdf.empty:
        f = faskes_gdf[
            ["id", "nama", "jenis_faskes", "kecamatan", "alamat", "latitude", "longitude", "geom"]
        ].copy()
        f["tipe_fasilitas"] = "Fasilitas Kesehatan"
        f = f.rename(columns={"jenis_faskes": "kategori"})
        f["dalam_radius_faskes"] = None
        f["jarak_faskes_m"] = None
        parts.append(f)
    if not parts:
        return gpd.GeoDataFrame(
            columns=["tipe_fasilitas", "id", "nama", "kategori", "kecamatan", "alamat", "latitude", "longitude", "geom"],
            geometry="geom",
            crs="EPSG:4326",
        )
    combined = pd.concat(parts, ignore_index=True)
    return gpd.GeoDataFrame(combined, geometry="geom", crs="EPSG:4326")


def render_vertical_legend(
    show_faskes: bool,
    faskes_sel: list[str],
    show_buffer: bool,
    radius_m: int,
    show_sekolah: bool,
    jenjang_sel: list[str],
    show_jalan: bool,
    kelas_jalan_sel: list[str],
    show_batas: bool,
) -> None:
    """Render legenda hanya menampilkan item untuk layer yang sedang nyala."""
    blocks = []

    if show_faskes:
        fk_items = []
        fk_meta = [
            ("Rumah Sakit", FASKES_COLORS["Rumah Sakit"], "Rumah Sakit"),
            ("Puskesmas", FASKES_COLORS["Puskesmas"], "Puskesmas"),
            ("Klinik", FASKES_COLORS["Klinik"], "Klinik"),
        ]
        for key_name, color_hex, label in fk_meta:
            if key_name in faskes_sel:
                fk_items.append(
                    f'<div class="vlegend-item"><span class="vlegend-dot" style="background:{color_hex};"></span><span>{label}</span></div>'
                )
        if show_buffer and radius_m > 0 and faskes_sel:
            fk_items.append(
                f'<div class="vlegend-item"><span class="vlegend-buf"></span><span>Zona Radius Faskes ({radius_m} m)</span></div>'
            )
        if fk_items:
            blocks.append(
                '<hr class="ctrl-divider" />'
                '<div class="ctrl-section-label">LEGENDA FASILITAS KESEHATAN</div>'
                f'<div class="vlegend-list">{"".join(fk_items)}</div>'
            )

    if show_sekolah and jenjang_sel:
        sek_items = []
        sek_meta = [
            ("SD", SEKOLAH_COLORS["SD"], "Sekolah Dasar (SD)"),
            ("SMP", SEKOLAH_COLORS["SMP"], "SMP"),
            ("SMA", SEKOLAH_COLORS["SMA"], "SMA"),
            ("SMK", SEKOLAH_COLORS["SMK"], "SMK"),
        ]
        for key_name, color_hex, label in sek_meta:
            if key_name in jenjang_sel:
                sek_items.append(
                    f'<div class="vlegend-item"><span class="vlegend-dot" style="background:{color_hex};"></span><span>{label}</span></div>'
                )
        if sek_items:
            blocks.append(
                '<hr class="ctrl-divider" />'
                '<div class="ctrl-section-label">LEGENDA SEKOLAH</div>'
                f'<div class="vlegend-list">{"".join(sek_items)}</div>'
            )

    if show_jalan and kelas_jalan_sel:
        jl_items = []
        jl_meta = [
            ("arteri", "#BA1A1A", "Jalan Arteri"),
            ("kolektor", "#D97706", "Jalan Kolektor"),
            ("lokal", "#525C87", "Jalan Lokal"),
            ("lingkungan", "#757684", "Jalan Lingkungan"),
            ("lainnya", "#C4C5D5", "Jalan Lainnya"),
        ]
        for key_name, color_hex, label in jl_meta:
            if key_name in kelas_jalan_sel:
                jl_items.append(
                    f'<div class="vlegend-item"><span class="vlegend-bar" style="background:{color_hex};"></span><span>{label}</span></div>'
                )
        if jl_items:
            blocks.append(
                '<hr class="ctrl-divider" />'
                '<div class="ctrl-section-label">LEGENDA JARINGAN JALAN</div>'
                f'<div class="vlegend-list">{"".join(jl_items)}</div>'
            )

    if show_batas:
        blocks.append(
            '<hr class="ctrl-divider" />'
            '<div class="ctrl-section-label">LEGENDA BATAS WILAYAH</div>'
            '<div class="vlegend-list">'
            '<div class="vlegend-item"><span class="vlegend-poly"></span><span>Batas Kecamatan (BIG RBI)</span></div>'
            '</div>'
        )

    if not blocks:
        return

    render_html("".join(blocks))


def render_facility_cards(
    faskes_gdf: gpd.GeoDataFrame,
    sekolah_gdf: gpd.GeoDataFrame,
    radius_m: int,
) -> None:
    """Render daftar fasilitas interaktif"""
    items_html = []

    if not faskes_gdf.empty:
        for _, r in faskes_gdf.iterrows():
            jenis = str(r["jenis_faskes"])
            badge_cls = (
                "m3-badge-error"
                if jenis == "Rumah Sakit"
                else "m3-badge-success"
                if jenis == "Puskesmas"
                else "m3-badge-tertiary"
            )
            addr = safe_str(r["alamat"]) if str(r["alamat"]).strip() not in ("", "-") else f"Koordinat {r['latitude']}, {r['longitude']}"
            items_html.append(
                f"""
                <button type="button" class="facility-card" data-lat="{float(r['latitude']):.6f}" data-lon="{float(r['longitude']):.6f}" data-name="{safe_str(r['nama'])}">
                    <div class="facility-card-top">
                        <div>
                            <div class="facility-name">{safe_str(r['nama'])}</div>
                            <div class="facility-sub">Kesehatan · Kec. {safe_str(r['kecamatan'])}</div>
                        </div>
                        <span class="m3-badge {badge_cls}">{safe_str(jenis)}</span>
                    </div>
                    <div class="facility-addr">{addr}</div>
                    <div class="facility-zoom-hint">
                        <span class="material-symbols-outlined" style="font-size:14px;">my_location</span>
                        <span>Klik untuk lihat lokasi di peta</span>
                    </div>
                </button>
                """
            )

    if not sekolah_gdf.empty:
        for _, r in sekolah_gdf.iterrows():
            in_rad = bool(r["dalam_radius_faskes"])
            badge_cls = "m3-badge-secondary" if in_rad else "m3-badge-error"
            rad_txt = f"≤ {radius_m} m" if in_rad else f"> {radius_m} m"
            jarak_info = (
                f"Faskes terdekat: {float(r['jarak_faskes_m']):.0f} m ({safe_str(r['faskes_terdekat'])})"
                if pd.notna(r["jarak_faskes_m"])
                else safe_str(r["alamat"])
            )
            items_html.append(
                f"""
                <button type="button" class="facility-card" data-lat="{float(r['latitude']):.6f}" data-lon="{float(r['longitude']):.6f}" data-name="{safe_str(r['nama'])}">
                    <div class="facility-card-top">
                        <div>
                            <div class="facility-name">{safe_str(r['nama'])}</div>
                            <div class="facility-sub">Pendidikan ({safe_str(r['jenjang'])}) · Kec. {safe_str(r['kecamatan'])}</div>
                        </div>
                        <span class="m3-badge {badge_cls}">{rad_txt}</span>
                    </div>
                    <div class="facility-addr">{jarak_info}</div>
                    <div class="facility-zoom-hint">
                        <span class="material-symbols-outlined" style="font-size:14px;">my_location</span>
                        <span>Klik untuk lihat lokasi di peta</span>
                    </div>
                </button>
                """
            )

    total_cards = len(items_html)
    render_html(
        f"""
        <div class="facility-panel-hdr">
            <span class="facility-panel-title">Daftar Fasilitas Aktif</span>
            <span class="facility-panel-count">{total_cards} Lokasi</span>
        </div>
        """
    )
    if total_cards == 0:
        st.caption("Tidak ada fasilitas yang cocok dengan filter atau pencarian saat ini.")
    else:
        render_html(f"<div class='facility-scroll'>{''.join(items_html)}</div>")


def mount_instant_flyto_bridge() -> None:
    """Install listener JS ringan agar klik fasilitas langsung flyTo() tanpa reload."""
    components.html(
        """
        <script>
        (function() {
            const doc = window.parent.document;
            const pwin = window.parent;

            // fix slider
            if (!doc.__mojokertoSliderGuardV2) {
                doc.__mojokertoSliderGuardV2 = true;
                let mapIframeLocked = false;

                function lockMapIframes() {
                    mapIframeLocked = true;
                    doc.querySelectorAll('.st-key-map_canvas_layer iframe').forEach(function(ifr) {
                        ifr.style.pointerEvents = 'none';
                    });
                }

                function unlockMapIframes() {
                    if (!mapIframeLocked) return;
                    mapIframeLocked = false;
                    doc.querySelectorAll('.st-key-map_canvas_layer iframe').forEach(function(ifr) {
                        ifr.style.pointerEvents = '';
                    });
                }

                function onPanelPress(ev) {
                    if (!ev.target || typeof ev.target.closest !== 'function') return;
                    if (ev.target.closest('.st-key-map_floating_panel')) {
                        lockMapIframes();
                    }
                }

                doc.addEventListener('mousedown', onPanelPress, true);
                doc.addEventListener('pointerdown', onPanelPress, true);
                pwin.addEventListener('mouseup', unlockMapIframes, true);
                pwin.addEventListener('pointerup', unlockMapIframes, true);
                pwin.addEventListener('pointercancel', unlockMapIframes, true);
                pwin.addEventListener('touchend', unlockMapIframes, true);
                pwin.addEventListener('touchcancel', unlockMapIframes, true);
                pwin.addEventListener('blur', function(ev) {
                    if (ev.target === pwin) unlockMapIframes();
                }, false);
                doc.addEventListener('mouseup', unlockMapIframes, true);
                doc.addEventListener('pointerup', unlockMapIframes, true);
                doc.addEventListener('touchend', unlockMapIframes, true);
                doc.addEventListener('touchcancel', unlockMapIframes, true);
                doc.addEventListener('mousemove', function(ev) {
                    if (mapIframeLocked && ev.buttons === 0) {
                        unlockMapIframes();
                    }
                }, true);
                doc.__mojokertoUnlockMapIframes = unlockMapIframes;
            }

            // Hilangkan kotak hitam 
            function stripLeafletFocusBox() {
                doc.querySelectorAll('.st-key-map_canvas_layer iframe').forEach(function(ifr) {
                    if (!ifr.__noFocusLoadBound) {
                        ifr.__noFocusLoadBound = true;
                        ifr.addEventListener('load', stripLeafletFocusBox);
                    }
                    try {
                        const idoc = ifr.contentDocument || (ifr.contentWindow && ifr.contentWindow.document);
                        if (!idoc || !idoc.head || idoc.getElementById('mojokerto-no-focus-box')) return;
                        const st = idoc.createElement('style');
                        st.id = 'mojokerto-no-focus-box';
                        st.textContent = 'path.leaflet-interactive:focus, .leaflet-interactive:focus, .leaflet-container path:focus { outline: none !important; }';
                        idoc.head.appendChild(st);
                    } catch (e) {}
                });
            }
            stripLeafletFocusBox();
            if (!doc.__mojokertoNoFocusObs) {
                doc.__mojokertoNoFocusObs = true;
                new MutationObserver(stripLeafletFocusBox).observe(doc.body, { childList: true, subtree: true });
            }

            // Klik Jelajah Dataset / tombol Tampilkan Semua Layer 
            if (!doc.__mojokertoSectorPresetBound) {
                doc.__mojokertoSectorPresetBound = true;
                function triggerPresetCard(el) {
                    const preset = el.getAttribute('data-layer-preset');
                    if (!preset) return;
                    const anchor = doc.getElementById('peta-utama');
                    if (anchor && typeof anchor.scrollIntoView === 'function') {
                        anchor.scrollIntoView({ behavior: 'smooth', block: 'start' });
                    }
                    const btn = doc.querySelector('.st-key-btn_preset_' + preset + ' button');
                    if (btn) btn.click();
                }
                doc.addEventListener('click', function(ev) {
                    const el = ev.target && typeof ev.target.closest === 'function'
                        ? ev.target.closest('[data-layer-preset]')
                        : null;
                    if (!el) return;
                    ev.preventDefault();
                    triggerPresetCard(el);
                });
                doc.addEventListener('keydown', function(ev) {
                    if (ev.key !== 'Enter' && ev.key !== ' ') return;
                    const el = ev.target && typeof ev.target.closest === 'function'
                        ? ev.target.closest('[data-layer-preset]')
                        : null;
                    if (!el) return;
                    ev.preventDefault();
                    triggerPresetCard(el);
                });
            }

            if (doc.__mojokertoFlyToBoundV2) return;
            doc.__mojokertoFlyToBoundV2 = true;

            function findLeafletInWindow(win) {
                if (!win) return null;
                if (win.map_div && typeof win.map_div.flyTo === 'function') {
                    return { map: win.map_div, L: win.L };
                }
                const keys = Object.keys(win);
                for (let i = 0; i < keys.length; i++) {
                    const k = keys[i];
                    if (k.indexOf('map_') === 0 && win[k] && typeof win[k].flyTo === 'function') {
                        return { map: win[k], L: win.L };
                    }
                }
                return null;
            }

            function directFallbackFlyTo(m, L, lat, lon, offsetLon, name) {
                m.flyTo([lat, lon + offsetLon], 17, { animate: true, duration: 0.7 });

                if (m.__tempPing && m.hasLayer(m.__tempPing)) {
                    m.removeLayer(m.__tempPing);
                }
                if (L && typeof L.circleMarker === 'function') {
                    m.__tempPing = L.circleMarker([lat, lon], {
                        radius: 20,
                        color: '#00288E',
                        weight: 3,
                        fillColor: '#00288E',
                        fillOpacity: 0.22,
                        interactive: false
                    }).addTo(m);
                }
                clearTimeout(m.__tempPingTimer);
                m.__tempPingTimer = setTimeout(function() {
                    if (m.__tempPing && m.hasLayer(m.__tempPing)) {
                        m.removeLayer(m.__tempPing);
                    }
                }, 4000);

                setTimeout(function() {
                    let opened = false;
                    m.eachLayer(function(layer) {
                        if (opened) return;
                        if (layer.getLatLng && layer.getPopup && layer.getPopup()) {
                            const ll = layer.getLatLng();
                            if (Math.abs(ll.lat - lat) < 0.00015 && Math.abs(ll.lng - lon) < 0.00015) {
                                layer.openPopup();
                                opened = true;
                            }
                        }
                    });
                    if (!opened && m.__tempPing && name) {
                        const safeName = name.replace(/[&<>"']/g, function(ch) {
                            return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch];
                        });
                        m.__tempPing.bindTooltip(safeName, {
                            permanent: true,
                            direction: 'top',
                            offset: [0, -14]
                        }).openTooltip();
                    }
                }, 720);
            }

            function focusOnCard(card) {
                const lat = parseFloat(card.getAttribute('data-lat'));
                const lon = parseFloat(card.getAttribute('data-lon'));
                const name = card.getAttribute('data-name') || '';
                if (Number.isNaN(lat) || Number.isNaN(lon)) return;

                if (typeof doc.__mojokertoUnlockMapIframes === 'function') {
                    doc.__mojokertoUnlockMapIframes();
                }

                doc.querySelectorAll('.facility-card.facility-card-active')
                   .forEach(function(el) { el.classList.remove('facility-card-active'); });
                card.classList.add('facility-card-active');

                const offsetLon = pwin.innerWidth > 900 ? 0.0018 : 0;

                if (pwin.innerWidth <= 900) {
                    const mapWrap = doc.querySelector('.st-key-map_canvas_layer') || doc.getElementById('peta-utama');
                    if (mapWrap && typeof mapWrap.scrollIntoView === 'function') {
                        mapWrap.scrollIntoView({ behavior: 'smooth', block: 'start' });
                    }
                }

                doc.querySelectorAll('.st-key-map_canvas_layer iframe').forEach(function(ifr) {
                    if (ifr.getAttribute('height') === '0') return;
                    const win = ifr.contentWindow;
                    if (!win) return;

                    let msgReady = false;
                    try {
                        msgReady = Boolean(win.__mojokertoMsgFlyToReady);
                    } catch (e) {}

                    try {
                        win.postMessage(
                            { type: 'MOJOKERTO_FLYTO', lat: lat, lon: lon, offsetLon: offsetLon, name: name },
                            '*'
                        );
                    } catch (e) {}

                    if (!msgReady) {
                        try {
                            const found = findLeafletInWindow(win);
                            if (found) {
                                directFallbackFlyTo(found.map, found.L, lat, lon, offsetLon, name);
                            }
                        } catch (e) {}
                    }
                });
            }

            doc.addEventListener('click', function(ev) {
                const raw = ev.target && ev.target.nodeType === 3 ? ev.target.parentElement : ev.target;
                const card = raw && typeof raw.closest === 'function'
                    ? raw.closest('.facility-card[data-lat][data-lon]')
                    : null;
                if (!card) return;
                ev.preventDefault();
                focusOnCard(card);
            });

            doc.addEventListener('keydown', function(ev) {
                if (ev.key !== 'Enter' && ev.key !== ' ') return;
                const raw = ev.target && ev.target.nodeType === 3 ? ev.target.parentElement : ev.target;
                const card = raw && typeof raw.closest === 'function'
                    ? raw.closest('.facility-card[data-lat][data-lon]')
                    : null;
                if (!card) return;
                ev.preventDefault();
                focusOnCard(card);
            });
        })();
        </script>
        """,
        height=0,
    )


def main() -> None:
    current_page = get_current_page()
    # Sidebar selalu dirender untuk mobile drawer
    render_mobile_sidebar(current_page)

    engine = get_engine()
    db_ok, db_info = test_connection(engine)

    # Penanganan Error Koneksi Database yang Informatif
    if not db_ok:
        render_subpage_navbar(current_page)
        cfg = get_db_config()
        st.error(
            f"**Gagal terhubung ke PostgreSQL/PostGIS (`{cfg['host']}:{cfg['port']}/{cfg['database']}`).**\n\n"
            f"Detail galat: `{db_info.get('error', 'Tidak diketahui')}`"
        )
        st.info(
            "**Langkah pemecahan masalah:**\n"
            "1. Pastikan layanan PostgreSQL berjalan pada host dan port yang tercantum di file `.env`.\n"
            "2. Pastikan database `iig_mojokerto` sudah dibuat atau dipulihkan dari `database/backup.dump`.\n"
            "3. Periksa kembali nilai `PGHOST`, `PGPORT`, `PGDATABASE`, `PGUSER`, dan `PGPASSWORD` pada `.env`."
        )
        st.stop()

    # =========================================================================
    # HALAMAN 0: BERANDA / HOME
    # =========================================================================
    if current_page == "home":
        try:
            opts = get_filter_options(engine)
            batas_all = query_batas_kecamatan(engine, "Semua Kecamatan")
            faskes_all = query_faskes(engine, "Semua Kecamatan", opts["jenis_faskes"])
            sekolah_all = query_sekolah_with_service_status(
                engine, "Semua Kecamatan", opts["jenjang"], opts["jenis_faskes"], 1000
            )
            metadata_df = query_metadata_dataset(engine)
        except Exception as exc:
            st.error(f"Terjadi kesalahan saat membaca ringkasan PostGIS: `{exc}`")
            st.stop()

        n_faskes = len(faskes_all)
        n_sekolah = len(sekolah_all)
        render_home_fullscreen(
            n_total=n_faskes + n_sekolah,
            n_kec=len(batas_all),
            n_layers=len(metadata_df) if not metadata_df.empty else 4,
            n_faskes=n_faskes,
            n_sekolah=n_sekolah,
        )
        return

    # =========================================================================
    # HALAMAN 1: PETA INTERAKTIF 
    # =========================================================================
    if current_page == "peta":
        render_subpage_navbar("peta")
        opts = get_filter_options(engine)

        # Inisialisasi kotak pencarian dari parameter
        url_q = str(st.query_params.get("q", ""))
        url_layer = str(st.query_params.get("layer", "")).strip().lower()
        search_from_home = False
        if "peta_search_init_url" not in st.session_state or st.session_state["peta_search_init_url"] != url_q:
            st.session_state["peta_search_init_url"] = url_q
            st.session_state["peta_search_query"] = url_q
            if url_q and not url_layer:
                search_from_home = True

        # Default awal Peta Interaktif:
        for cb_key in ("cb_batas", "cb_sekolah", "cb_faskes", "cb_jalan"):
            if cb_key not in st.session_state:
                st.session_state[cb_key] = False

        if search_from_home:
            st.session_state["cb_sekolah"] = True
            st.session_state["cb_faskes"] = True

        default_kelas = [k for k in ["arteri", "kolektor", "lokal"] if k in opts["kelas_jalan"]] or opts["kelas_jalan"]
        st.session_state.setdefault("saved_kecamatan", "Semua Kecamatan")
        st.session_state.setdefault("saved_jenjang", list(opts["jenjang"]))
        st.session_state.setdefault("saved_faskes", list(opts["jenis_faskes"]))
        st.session_state.setdefault("saved_radius", 0)
        st.session_state.setdefault("saved_kelas_jalan", list(default_kelas))

        if st.session_state.get("peta_layer_applied") != url_layer:
            st.session_state["peta_layer_applied"] = url_layer
            layer_presets = {
                "faskes":  (False, False, True,  False),
                "sekolah": (False, True,  False, False),
                "jalan":   (False, False, False, True),
                "batas":   (True,  False, False, False),
                "semua":   (True,  True,  True,  True),
            }
            if url_layer in layer_presets:
                b, s, f, j = layer_presets[url_layer]
                st.session_state["cb_batas"] = b
                st.session_state["cb_sekolah"] = s
                st.session_state["cb_faskes"] = f
                st.session_state["cb_jalan"] = j

        # Slot header & status chip (diisi setelah query selesai agar angka 100% sinkron)
        top_summary_slot = st.container()

        # Area Peta Full-Width + Floating Panel Kanan (Kontrol Peta | Daftar Fasilitas)
        with st.container(key="map_workspace"):
            map_canvas_slot = st.container(key="map_canvas_layer")
            floating_panel_slot = st.container(key="map_floating_panel")

        # 1. Render 4 outline filter layer di dalam floating panel (sub-opsi muncul saat checkmark aktif)
        with floating_panel_slot:
            tab_ctrl, tab_list = st.tabs(["Kontrol Peta", "Daftar Fasilitas"])

            with tab_ctrl:
                render_html('<div class="ctrl-section-label">FILTER DATA</div>')

                with st.container(key="ctrl_layers_group"):
                    # Outline 1: Batas Wilayah
                    with st.container(key="ctrl_box_batas", border=True):
                        show_batas = st.checkbox("Batas Wilayah (Kecamatan)", key="cb_batas")
                        if show_batas:
                            kec_opts = ["Semua Kecamatan"] + opts["kecamatan"]
                            if "sb_kecamatan" not in st.session_state or st.session_state["sb_kecamatan"] not in kec_opts:
                                saved_k = st.session_state["saved_kecamatan"]
                                st.session_state["sb_kecamatan"] = (
                                    saved_k if saved_k in kec_opts else "Semua Kecamatan"
                                )
                            kecamatan_sel = st.selectbox(
                                "Pilih Kecamatan",
                                options=kec_opts,
                                key="sb_kecamatan",
                                label_visibility="collapsed",
                            )
                            st.session_state["saved_kecamatan"] = kecamatan_sel
                        else:
                            kecamatan_sel = st.session_state["saved_kecamatan"]

                    # Outline 2: Sekolah
                    with st.container(key="ctrl_box_sekolah", border=True):
                        show_sekolah = st.checkbox("Sekolah (SD/SMP/SMA/SMK)", key="cb_sekolah")
                        if show_sekolah:
                            if "ms_jenjang" not in st.session_state:
                                st.session_state["ms_jenjang"] = [
                                    x for x in st.session_state["saved_jenjang"] if x in opts["jenjang"]
                                ]
                            jenjang_sel = st.multiselect(
                                "Kategori Sekolah",
                                options=opts["jenjang"],
                                key="ms_jenjang",
                                placeholder="Pilih jenis sekolah...",
                                label_visibility="collapsed",
                            )
                            st.session_state["saved_jenjang"] = list(jenjang_sel)
                        else:
                            jenjang_sel = list(st.session_state["saved_jenjang"])

                    # Outline 3: Fasilitas Kesehatan (+ Radius Pelayanan 0–3.000 m; 0 m otomatis mati)
                    with st.container(key="ctrl_box_faskes", border=True):
                        show_faskes = st.checkbox("Fasilitas Kesehatan", key="cb_faskes")
                        if show_faskes:
                            if "ms_faskes" not in st.session_state:
                                st.session_state["ms_faskes"] = [
                                    x for x in st.session_state["saved_faskes"] if x in opts["jenis_faskes"]
                                ]
                            faskes_sel = st.multiselect(
                                "Kategori Fasilitas Kesehatan",
                                options=opts["jenis_faskes"],
                                key="ms_faskes",
                                placeholder="Pilih jenis faskes...",
                                label_visibility="collapsed",
                            )
                            st.session_state["saved_faskes"] = list(faskes_sel)
                            if "sl_radius" not in st.session_state:
                                st.session_state["sl_radius"] = int(st.session_state["saved_radius"])
                            radius_m = st.slider(
                                "Radius Pelayanan (meter)",
                                min_value=0,
                                max_value=3000,
                                step=100,
                                key="sl_radius",
                                help="Menentukan seberapa jauh jangkauan Fasilitas Kesehatan",
                            )
                            st.session_state["saved_radius"] = int(radius_m)
                        else:
                            faskes_sel = list(st.session_state["saved_faskes"])
                            radius_m = int(st.session_state["saved_radius"])

                    # Buffer otomatis aktif hanya saat layer Faskes aktif dan radius > 0 m
                    show_buffer = show_faskes and (radius_m > 0)

                    # Outline 4: Jaringan Jalan
                    with st.container(key="ctrl_box_jalan", border=True):
                        show_jalan = st.checkbox("Jaringan Jalan", key="cb_jalan")
                        if show_jalan:
                            if "ms_jalan" not in st.session_state:
                                st.session_state["ms_jalan"] = [
                                    x for x in st.session_state["saved_kelas_jalan"] if x in opts["kelas_jalan"]
                                ]
                            kelas_jalan_sel = st.multiselect(
                                "Kelas Jalan",
                                options=opts["kelas_jalan"],
                                key="ms_jalan",
                                placeholder="Pilih kelas jalan...",
                                label_visibility="collapsed",
                            )
                            st.session_state["saved_kelas_jalan"] = list(kelas_jalan_sel)
                        else:
                            kelas_jalan_sel = []

                render_html('<div class="ctrl-section-label">PETA DASAR (BASEMAP)</div>')
                basemap_sel = st.selectbox(
                    "Peta Dasar (Basemap)",
                    options=["OpenStreetMap Standard", "Esri Light Gray (Bersih)", "Esri World Imagery"],
                    index=0,
                    key="sb_basemap",
                    label_visibility="collapsed",
                )

                legend_slot = st.container()

            with tab_list:
                render_html('<div class="ctrl-section-label">CARI &amp; UNDUH FASILITAS</div>')
                st.text_input(
                    "Cari Fasilitas",
                    placeholder="Cari puskesmas, RS, sekolah, kecamatan...",
                    key="peta_search_query",
                    label_visibility="collapsed",
                )
                daftar_slot = st.container()

        search_query = st.session_state.get("peta_search_query", "")

        # 2. Eksekusi Query Spasial Dinamis ke PostGIS
        try:
            batas_gdf = query_batas_kecamatan(engine, kecamatan_sel)
            faskes_raw_gdf = query_faskes(engine, kecamatan_sel, faskes_sel)
            sekolah_raw_gdf = query_sekolah_with_service_status(
                engine, kecamatan_sel, jenjang_sel, faskes_sel, radius_m
            )
            buffer_raw_gdf = (
                query_faskes_buffers(engine, kecamatan_sel, faskes_sel, radius_m)
                if show_buffer and radius_m > 0 and not faskes_raw_gdf.empty
                else gpd.GeoDataFrame(geometry=[], crs="EPSG:4326")
            )
            jalan_gdf = (
                query_jaringan_jalan(engine, kecamatan_sel, kelas_jalan_sel)
                if show_jalan
                else gpd.GeoDataFrame(geometry=[], crs="EPSG:4326")
            )
        except Exception as exc:
            st.error(f"Terjadi kesalahan saat mengeksekusi query PostGIS: `{exc}`")
            st.stop()

        sekolah_gdf, faskes_gdf, buffer_gdf = apply_search_filter(
            sekolah_raw_gdf, faskes_raw_gdf, buffer_raw_gdf, search_query
        )

        n_sekolah = len(sekolah_gdf)
        n_faskes = len(faskes_gdf)
        n_total = n_sekolah + n_faskes
        n_kec = len(batas_gdf)
        n_in_radius = int(sekolah_gdf["dalam_radius_faskes"].sum()) if n_sekolah > 0 else 0
        pct_in_radius = (100.0 * n_in_radius / n_sekolah) if n_sekolah > 0 else 0.0
        luas_tot = float(batas_gdf["luas_km2"].sum()) if not batas_gdf.empty else 0.0

        # 3. Isi Judul & Ringkasan Chip di Atas Peta
        with top_summary_slot:
            render_html(
                f"""
                <div id="peta-utama" class="section-header-block">
                    <h2 class="section-title">Peta Interaktif Fasilitas Umum Kota Mojokerto</h2>
                </div>
                <div class="chip-row">
                    <span class="m3-chip m3-chip-active">
                        <span class="material-symbols-outlined">apps</span>
                        Semua ({n_total})
                    </span>
                    <span class="m3-chip">
                        <span class="material-symbols-outlined">local_hospital</span>
                        Kesehatan ({n_faskes})
                    </span>
                    <span class="m3-chip">
                        <span class="material-symbols-outlined">school</span>
                        Pendidikan ({n_sekolah})
                    </span>
                    <span class="m3-chip">
                        <span class="material-symbols-outlined">radar</span>
                        Dalam Radius {radius_m} m ({n_in_radius}/{n_sekolah})
                    </span>
                </div>
                """
            )

        # 4. Isi Peta Folium Full-Width ke Slot Kanvas Peta
        with map_canvas_slot:
            fmap = build_interactive_map(
                batas_gdf=batas_gdf,
                jalan_gdf=jalan_gdf,
                sekolah_gdf=sekolah_gdf,
                faskes_gdf=faskes_gdf,
                buffer_gdf=buffer_gdf,
                show_batas=show_batas,
                show_jalan=show_jalan,
                show_sekolah=show_sekolah,
                show_faskes=show_faskes,
                show_buffer=show_buffer,
                basemap=basemap_sel,
                radius_m=radius_m,
            )
            st_folium(
                fmap,
                width=None,
                height=670,
                returned_objects=[],
                key="mojokerto_webgis_map",
            )

        with st.container(key="js_flyto_bridge"):
            mount_instant_flyto_bridge()

        # 5. Isi Legenda Vertikal Dinamis di Tab 1 (Hanya tampil untuk layer yang sedang dinyalakan)
        with legend_slot:
            render_vertical_legend(
                show_faskes=show_faskes,
                faskes_sel=faskes_sel,
                show_buffer=show_buffer,
                radius_m=radius_m,
                show_sekolah=show_sekolah,
                jenjang_sel=jenjang_sel,
                show_jalan=show_jalan,
                kelas_jalan_sel=kelas_jalan_sel,
                show_batas=show_batas,
            )

        # 6. Isi Daftar Fasilitas & Unduh CSV/GeoJSON di Tab 2 (Daftar Fasilitas)
        with daftar_slot:
            if search_query:
                if st.button("Reset Pencarian", width="stretch"):
                    st.session_state["peta_search_query"] = ""
                    st.session_state["peta_search_init_url"] = ""
                    if "q" in st.query_params:
                        del st.query_params["q"]
                    st.rerun()

            render_html(
                f"""
                <div class="kpi-grid-2">
                    <div class="stat-card stat-card-error">
                        <div class="stat-value" style="color:#BA1A1A;font-size:1.1rem;">{n_faskes}</div>
                        <div class="stat-label">Faskes</div>
                    </div>
                    <div class="stat-card stat-card-primary">
                        <div class="stat-value" style="font-size:1.1rem;">{n_sekolah}</div>
                        <div class="stat-label">Sekolah</div>
                    </div>
                </div>
                """
            )

            render_facility_cards(
                faskes_gdf=faskes_gdf,
                sekolah_gdf=sekolah_gdf,
                radius_m=radius_m,
            )

            render_html('<hr class="ctrl-divider" /><div class="ctrl-section-label">UNDUH HASIL FILTER</div>')
            export_choice = st.radio(
                "Dataset unduhan",
                options=["Gabungan Fasilitas", "Sekolah Terfilter", "Faskes Terfilter"],
                horizontal=False,
                label_visibility="collapsed",
            )
            if export_choice == "Sekolah Terfilter":
                export_gdf = sekolah_gdf
                fname_base = f"sekolah_mojokerto_{kecamatan_sel.lower().replace(' ', '_')}"
            elif export_choice == "Faskes Terfilter":
                export_gdf = faskes_gdf
                fname_base = f"faskes_mojokerto_{kecamatan_sel.lower().replace(' ', '_')}"
            else:
                export_gdf = build_combined_export_gdf(sekolah_gdf, faskes_gdf)
                fname_base = f"fasilitas_mojokerto_{kecamatan_sel.lower().replace(' ', '_')}"

            if export_gdf.empty:
                st.caption("Tidak ada fitur untuk diunduh.")
            else:
                csv_bytes = (
                    export_gdf.drop(columns=["geom"], errors="ignore")
                    .to_csv(index=False)
                    .encode("utf-8-sig")
                )
                geojson_bytes = export_gdf.to_json(ensure_ascii=False).encode("utf-8")
                c_dl1, c_dl2 = st.columns(2)
                with c_dl1:
                    st.download_button(
                        label="CSV",
                        data=csv_bytes,
                        file_name=f"{fname_base}.csv",
                        mime="text/csv",
                        width="stretch",
                    )
                with c_dl2:
                    st.download_button(
                        label="GeoJSON",
                        data=geojson_bytes,
                        file_name=f"{fname_base}.geojson",
                        mime="application/geo+json",
                        width="stretch",
                    )
                st.caption(f"Siap diunduh: **{len(export_gdf)} fitur** (EPSG:4326).")

        # 7. Baris 4 Kartu Statistik Dinamis di Bawah Peta (Selalu Terlihat Jelas)
        faskes_breakdown = (
            ", ".join(f"{k}: {v}" for k, v in faskes_gdf["jenis_faskes"].value_counts().items())
            if n_faskes > 0
            else "0 faskes aktif"
        )
        sekolah_breakdown = (
            ", ".join(f"{k}: {v}" for k, v in sekolah_gdf["jenjang"].value_counts().items())
            if n_sekolah > 0
            else "0 sekolah aktif"
        )
        render_html(
            f"""
            <div class="kpi-grid-4">
                <div class="stat-card stat-card-primary">
                    <div class="stat-value">{n_total}</div>
                    <div class="stat-label">Total Fasilitas Aktif</div>
                    <div class="stat-detail">{n_sekolah} sekolah + {n_faskes} faskes ({safe_str(kecamatan_sel)})</div>
                </div>
                <div class="stat-card stat-card-error">
                    <div class="stat-value" style="color:#BA1A1A;">{n_faskes}</div>
                    <div class="stat-label">Fasilitas Kesehatan</div>
                    <div class="stat-detail">{faskes_breakdown}</div>
                </div>
                <div class="stat-card stat-card-secondary">
                    <div class="stat-value" style="color:#525C87;">{n_sekolah}</div>
                    <div class="stat-label">Sekolah (SD–SMK)</div>
                    <div class="stat-detail">{sekolah_breakdown}</div>
                </div>
                <div class="stat-card stat-card-success">
                    <div class="stat-value" style="color:#15803D;">{n_in_radius} / {n_sekolah} ({pct_in_radius:.1f}%)</div>
                    <div class="stat-label">Dalam Radius {radius_m} m Faskes</div>
                    <div class="stat-detail"></div>
                </div>
            </div>
            """
        )

        # 8. Direktori Interaktif 4 Dataset Spasial (Klik kartu -> tampilkan hanya layer terkait di peta)
        if show_jalan and not jalan_gdf.empty:
            card_jalan_seg = len(jalan_gdf)
            card_jalan_km = float(jalan_gdf["panjang_m"].sum()) / 1000.0
        else:
            card_jalan_seg, card_jalan_km = query_jalan_summary(engine, kecamatan_sel)

        # Deteksi apakah peta sedang menampilkan 1 layer tunggal saja
        active_solo = None
        if show_faskes and not (show_batas or show_sekolah or show_jalan):
            active_solo = "faskes"
        elif show_sekolah and not (show_batas or show_faskes or show_jalan):
            active_solo = "sekolah"
        elif show_jalan and not (show_batas or show_sekolah or show_faskes):
            active_solo = "jalan"
        elif show_batas and not (show_sekolah or show_faskes or show_jalan):
            active_solo = "batas"

        def _apply_layer_preset(target: str) -> None:
            presets = {
                "faskes":  (False, False, True,  False),
                "sekolah": (False, True,  False, False),
                "jalan":   (False, False, False, True),
                "batas":   (True,  False, False, False),
                "semua":   (True,  True,  True,  True),
            }
            if target in presets:
                b, s, f, j = presets[target]
                st.session_state["cb_batas"] = b
                st.session_state["cb_sekolah"] = s
                st.session_state["cb_faskes"] = f
                st.session_state["cb_jalan"] = j

        def _card_target(layer_key: str) -> str:
            return "semua" if active_solo == layer_key else layer_key

        def _card_cls(layer_key: str) -> str:
            return "sector-card sector-card-active" if active_solo == layer_key else "sector-card"

        reset_pill_html = (
            '<div role="button" tabindex="0" data-layer-preset="semua" class="sector-reset-pill">'
            '<span class="material-symbols-outlined" style="font-size:16px;">layers</span> Tampilkan Semua Layer</div>'
            if active_solo is not None
            else ""
        )

        render_html(
            f"""
            <div class="sector-band">
                <div class="sector-band-header">
                    <h3 class="section-title" style="font-size:1.22rem;margin:0;">Jelajah Dataset Spasial Kota Mojokerto</h3>
                    {reset_pill_html}
                </div>
                <div class="sector-grid">
                    <div role="button" tabindex="0" data-layer-preset="{_card_target('faskes')}" class="{_card_cls('faskes')}">
                        <div class="sector-card-top">
                            <div class="sector-card-title-wrap">
                                <span class="material-symbols-outlined">local_hospital</span>
                                <span class="sector-card-title">Kesehatan</span>
                            </div>
                            <span class="sector-card-count">{n_faskes} Lokasi</span>
                        </div>
                        <div class="sector-card-desc">Rumah Sakit, Puskesmas, dan Klinik terverifikasi dengan analisis zona buffer {radius_m} m.</div>
                    </div>
                    <div role="button" tabindex="0" data-layer-preset="{_card_target('sekolah')}" class="{_card_cls('sekolah')}">
                        <div class="sector-card-top">
                            <div class="sector-card-title-wrap">
                                <span class="material-symbols-outlined">school</span>
                                <span class="sector-card-title">Pendidikan</span>
                            </div>
                            <span class="sector-card-count">{n_sekolah} Lokasi</span>
                        </div>
                        <div class="sector-card-desc">Sekolah jenjang SD, SMP, SMA, dan SMK terpetakan beserta jarak ke faskes terdekat.</div>
                    </div>
                    <div role="button" tabindex="0" data-layer-preset="{_card_target('jalan')}" class="{_card_cls('jalan')}">
                        <div class="sector-card-top">
                            <div class="sector-card-title-wrap">
                                <span class="material-symbols-outlined">route</span>
                                <span class="sector-card-title">Jaringan Jalan</span>
                            </div>
                            <span class="sector-card-count">{card_jalan_km:.1f} km</span>
                        </div>
                        <div class="sector-card-desc">{card_jalan_seg:,} segmen jalan aktif (arteri, kolektor, lokal, lingkungan) hasil clip 3 kecamatan.</div>
                    </div>
                    <div role="button" tabindex="0" data-layer-preset="{_card_target('batas')}" class="{_card_cls('batas')}">
                        <div class="sector-card-top">
                            <div class="sector-card-title-wrap">
                                <span class="material-symbols-outlined">map</span>
                                <span class="sector-card-title">Batas Wilayah</span>
                            </div>
                            <span class="sector-card-count">{luas_tot:.2f} km²</span>
                        </div>
                        <div class="sector-card-desc">{n_kec} poligon kecamatan resmi BIG Geoservices RBI (Magersari, Kranggan, Prajurit Kulon).</div>
                    </div>
                </div>
            </div>
            """
        )

        # Tombol pemicu tersembunyi (in-place via WebSocket Streamlit, tanpa full-page reload)
        with st.container(key="sector_preset_triggers"):
            for _preset_key in ("faskes", "sekolah", "jalan", "batas", "semua"):
                st.button(
                    _preset_key,
                    key=f"btn_preset_{_preset_key}",
                    on_click=_apply_layer_preset,
                    args=(_preset_key,),
                )
        return

    # =========================================================================
    # HALAMAN 2: ANALISIS SPASIAL (?page=analisis) — FILTER INLINE TANPA SIDEBAR DESKTOP
    # =========================================================================
    if current_page == "analisis":
        render_subpage_navbar("analisis")
        opts = get_filter_options(engine)

        render_html(
            """
            <div class="section-header-block">
                <h2 class="section-title">Analisis Spasial</h2>
            </div>
            """
        )

        # Panel Filter Horizontal Inline (menggantikan sidebar pada desktop & responsif di mobile)
        with st.container(key="analisis_filter_bar"):
            fc1, fc2, fc3, fc4 = st.columns([1.15, 1.35, 1.35, 1.35], gap="medium")
            with fc1:
                kecamatan_sel = st.selectbox(
                    "Pilih Kecamatan",
                    options=["Semua Kecamatan"] + opts["kecamatan"],
                    index=0,
                )
            with fc2:
                jenjang_sel = st.multiselect(
                    "Kategori Sekolah",
                    options=opts["jenjang"],
                    default=opts["jenjang"],
                )
            with fc3:
                faskes_sel = st.multiselect(
                    "Kategori Faskes",
                    options=opts["jenis_faskes"],
                    default=opts["jenis_faskes"],
                )
            with fc4:
                radius_m = st.slider(
                    "Radius Pelayanan (meter)",
                    min_value=0,
                    max_value=3000,
                    value=1000,
                    step=100,
                )

        try:
            summary_df = query_summary_per_kecamatan(
                engine, kecamatan_sel, jenjang_sel, faskes_sel, radius_m
            )
            sekolah_gdf = query_sekolah_with_service_status(
                engine, kecamatan_sel, jenjang_sel, faskes_sel, radius_m
            )
            connectivity_df = query_road_connectivity(engine, kecamatan_sel, faskes_sel)
        except Exception as exc:
            st.error(f"Terjadi kesalahan saat mengeksekusi query analisis PostGIS: `{exc}`")
            st.stop()

        if summary_df.empty:
            st.warning("Data ringkasan tidak tersedia untuk filter aktif.")
        else:
            an_col1, an_col2 = st.columns(2, gap="large")
            tot_all_fac = int((summary_df["total_sekolah"] + summary_df["total_faskes"]).sum())
            color_cycle = [
                ("prog-val-primary", "prog-fill-primary"),
                ("prog-val-secondary", "prog-fill-secondary"),
                ("prog-val-tertiary", "prog-fill-tertiary"),
            ]

            with an_col1:
                bars_dist = []
                for idx, (_, row) in enumerate(summary_df.iterrows()):
                    val_cls, fill_cls = color_cycle[idx % len(color_cycle)]
                    fac_cnt = int(row["total_sekolah"]) + int(row["total_faskes"])
                    pct_share = (100.0 * fac_cnt / tot_all_fac) if tot_all_fac > 0 else 0.0
                    bars_dist.append(
                        f"""
                        <div class="prog-item">
                            <div class="prog-head">
                                <div>
                                    <div class="prog-name">Kecamatan {safe_str(row['nama_kecamatan'])}</div>
                                    <div class="prog-sub">Luas {float(row['luas_km2']):.2f} km² · {int(row['total_sekolah'])} sekolah &amp; {int(row['total_faskes'])} faskes ({float(row['kepadatan_per_km2']):.2f}/km²)</div>
                                </div>
                                <span class="prog-val {val_cls}">{fac_cnt} ({pct_share:.1f}%)</span>
                            </div>
                            <div class="prog-track">
                                <div class="{fill_cls}" style="width:{pct_share:.1f}%;"></div>
                            </div>
                        </div>
                        """
                    )
                render_html(
                    f"""
                    <div class="m3-elevated-card">
                        <div style="font-family:'Space Grotesk',sans-serif;font-weight:700;font-size:1.05rem;color:#00288E;">
                            Distribusi Fasilitas Publik 
                        </div>
                        {''.join(bars_dist)}
                    </div>
                    """
                )

            with an_col2:
                bars_cov = []
                for idx, (_, row) in enumerate(summary_df.iterrows()):
                    val_cls, fill_cls = color_cycle[idx % len(color_cycle)]
                    pct_cov = float(row["persen_terlayani"]) if pd.notna(row["persen_terlayani"]) else 0.0
                    bars_cov.append(
                        f"""
                        <div class="prog-item">
                            <div class="prog-head">
                                <div>
                                    <div class="prog-name">Kecamatan {safe_str(row['nama_kecamatan'])}</div>
                                    <div class="prog-sub">{int(row['sekolah_dalam_radius'])} dari {int(row['total_sekolah'])} sekolah dalam radius {radius_m} m faskes</div>
                                </div>
                                <span class="prog-val {val_cls}">{pct_cov:.1f}%</span>
                            </div>
                            <div class="prog-track">
                                <div class="{fill_cls}" style="width:{pct_cov:.1f}%;"></div>
                            </div>
                        </div>
                        """
                    )
                render_html(
                    f"""
                    <div class="m3-elevated-card">
                        <div style="font-family:'Space Grotesk',sans-serif;font-weight:700;font-size:1.05rem;color:#00288E;">
                            Cakupan Pelayanan Sekolah Radius {radius_m} m
                        </div>
                        {''.join(bars_cov)}
                    </div>
                    """
                )

            st.dataframe(
                summary_df.rename(
                    columns={
                        "kode_kecamatan": "Kode PUM",
                        "nama_kecamatan": "Kecamatan",
                        "luas_km2": "Luas (km²)",
                        "total_sekolah": "Total Sekolah",
                        "sd": "SD",
                        "smp": "SMP",
                        "sma": "SMA",
                        "smk": "SMK",
                        "total_faskes": "Total Faskes",
                        "rs": "RS",
                        "puskesmas": "Puskesmas",
                        "klinik": "Klinik",
                        "sekolah_dalam_radius": f"Sekolah <= {radius_m}m",
                        "persen_terlayani": "% Terlayani",
                        "kepadatan_per_km2": "Kepadatan (/km²)",
                    }
                ),
                width="stretch",
                hide_index=True,
            )

            ch1, ch2 = st.columns(2)
            with ch1:
                st.markdown("#### Jumlah Sekolah & Faskes per Kecamatan")
                chart_df = summary_df.set_index("nama_kecamatan")[["total_sekolah", "total_faskes"]].rename(
                    columns={"total_sekolah": "Sekolah", "total_faskes": "Faskes"}
                )
                st.bar_chart(chart_df, color=["#00288E", "#BA1A1A"])
            with ch2:
                st.markdown(f"#### Cakupan Sekolah dalam Radius {radius_m} m (%)")
                cov_df = summary_df.set_index("nama_kecamatan")[["persen_terlayani"]].fillna(0).rename(
                    columns={"persen_terlayani": "% Sekolah Terlayani"}
                )
                st.bar_chart(cov_df, color=["#15803D"])

        st.markdown("---")
        c_tbl1, c_tbl2 = st.columns(2)
        with c_tbl1:
            st.markdown(f"#### Detail Sekolah & Jarak ke Faskes Terdekat")
            if sekolah_gdf.empty:
                st.info("Tidak ada data sekolah pada filter aktif.")
            else:
                st.dataframe(
                    sekolah_gdf[
                        ["nama", "jenjang", "kecamatan", "faskes_terdekat", "jarak_faskes_m", "dalam_radius_faskes"]
                    ].rename(
                        columns={
                            "nama": "Nama Sekolah",
                            "jenjang": "Jenjang",
                            "kecamatan": "Kecamatan",
                            "faskes_terdekat": "Faskes Terdekat",
                            "jarak_faskes_m": "Jarak (m)",
                            "dalam_radius_faskes": f"Dalam {radius_m} m?",
                        }
                    ),
                    width="stretch",
                    hide_index=True,
                )

        with c_tbl2:
            st.markdown("#### Konektivitas Faskes ke Jalan Terdekat")
            if connectivity_df.empty:
                st.info("Tidak ada data fasilitas kesehatan pada filter aktif.")
            else:
                st.dataframe(
                    connectivity_df.rename(
                        columns={
                            "nama_faskes": "Nama Faskes",
                            "jenis_faskes": "Kategori",
                            "kecamatan": "Kecamatan",
                            "jalan_terdekat": "Jalan Terdekat",
                            "kelas_jalan": "Kelas Jalan",
                            "jarak_ke_jalan_m": "Jarak ke Jalan (m)",
                        }
                    ),
                    width="stretch",
                    hide_index=True,
                )
        return


if __name__ == "__main__":
    main()
