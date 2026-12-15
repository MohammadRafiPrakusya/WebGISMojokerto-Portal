"""
Skrip Pengambilan Tangkapan Layar Terbaru Aplikasi WebGIS (http://localhost:8501)
untuk Dokumentasi & Laporan Akhir (docs/screenshots/*.png).
"""

from __future__ import annotations

import time
from pathlib import Path

from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

ROOT_DIR = Path(__file__).resolve().parent.parent
SHOT_DIR = ROOT_DIR / "docs" / "screenshots"
SHOT_DIR.mkdir(parents=True, exist_ok=True)


def wait_idle(page, timeout: int = 15000) -> None:
    time.sleep(0.7)
    page.wait_for_function(
        """() => {
            const running = document.querySelector('[data-testid="stStatusWidget"]');
            return !running || !running.innerText.includes('Running');
        }""",
        timeout=timeout,
    )
    time.sleep(0.7)


def dismiss_streamlit_toast(page) -> None:
    """Tutup popup dev toast 'Help agents write better apps' dan Deploy toolbar jika muncul."""
    page.evaluate(
        """() => {
            document.querySelectorAll('[data-testid="stToast"], [data-testid="stToolbarActions"], .stAppDeployButton').forEach(el => {
                el.style.display = 'none';
            });
            document.querySelectorAll('button').forEach(b => {
                if ((b.innerText || '').includes("Don't show again")) b.click();
            });
        }"""
    )
    time.sleep(0.2)


def capture_all() -> None:
    with sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path=r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            headless=True,
        )

        # ------------------------------------------------------------------
        # DESKTOP (1440 x 900)
        # ------------------------------------------------------------------
        page = browser.new_page(viewport={"width": 1440, "height": 900})

        # 1. Beranda
        page.goto("http://localhost:8501/?page=home", wait_until="networkidle")
        page.wait_for_selector(".home-hero-fullscreen", timeout=20000)
        wait_idle(page)
        dismiss_streamlit_toast(page)
        page.screenshot(path=str(SHOT_DIR / "00_webgis_home.png"))
        print("[OK] Captured 00_webgis_home.png")

        # 2. Modal Popup Kelompok 6
        page.locator(".hero-team-trigger").click()
        time.sleep(0.6)
        dismiss_streamlit_toast(page)
        page.screenshot(path=str(SHOT_DIR / "00b_webgis_modal_kelompok.png"))
        print("[OK] Captured 00b_webgis_modal_kelompok.png")

        # 3. Peta Interaktif (semua layer aktif via ?layer=semua + radius 1000m + simbol baru)
        page.goto("http://localhost:8501/?page=peta&layer=semua", wait_until="networkidle")
        page.wait_for_selector(".st-key-map_floating_panel", timeout=20000)
        wait_idle(page)
        dismiss_streamlit_toast(page)

        # Geser slider radius ke 1000 m
        sl_wrap = page.locator('.st-key-ctrl_box_faskes [data-testid="stSlider"] [tabindex="0"]').first
        sl_wrap.scroll_into_view_if_needed()
        time.sleep(0.3)
        sl_wrap.focus()
        for _ in range(10):
            page.keyboard.press("ArrowRight")
        wait_idle(page)

        dismiss_streamlit_toast(page)
        page.evaluate("() => window.scrollTo(0, 0)")
        time.sleep(1.5)
        page.screenshot(path=str(SHOT_DIR / "01_webgis_utama.png"))
        print("[OK] Captured 01_webgis_utama.png")

        # 4. Tab Daftar Fasilitas + klik fasilitas untuk flyTo zoom instan + popup
        tab_daftar = page.locator(".st-key-map_floating_panel").get_by_text("Daftar Fasilitas", exact=True)
        tab_daftar.scroll_into_view_if_needed()
        tab_daftar.click()
        time.sleep(0.6)
        page.locator('.facility-card:has-text("Puskesmas")').first.click()
        time.sleep(1.5)
        dismiss_streamlit_toast(page)
        page.evaluate("() => window.scrollTo(0, 0)")
        time.sleep(0.3)
        page.screenshot(path=str(SHOT_DIR / "02_webgis_daftar_fasilitas_zoom.png"))
        print("[OK] Captured 02_webgis_daftar_fasilitas_zoom.png")

        # 5. Halaman Analisis Spasial
        page.goto("http://localhost:8501/?page=analisis", wait_until="networkidle")
        page.wait_for_selector(".prog-item", timeout=20000)
        wait_idle(page)
        dismiss_streamlit_toast(page)
        page.screenshot(path=str(SHOT_DIR / "03_webgis_analisis_spasial.png"))
        print("[OK] Captured 03_webgis_analisis_spasial.png")

        # ------------------------------------------------------------------
        # MOBILE (390 x 844) -> Komposit 3 panel (Beranda, Sidebar Drawer, Peta)
        # ------------------------------------------------------------------
        mpage = browser.new_page(viewport={"width": 390, "height": 844})
        mpage.goto("http://localhost:8501/?page=home", wait_until="networkidle")
        mpage.wait_for_selector(".home-hero-fullscreen", timeout=20000)
        wait_idle(mpage)
        dismiss_streamlit_toast(mpage)
        m1 = SHOT_DIR / "_tmp_mob1.png"
        mpage.screenshot(path=str(m1))

        # Buka sidebar drawer
        btn = mpage.locator('button[data-testid="stExpandSidebarButton"], button[data-testid="collapsedControl"]').first
        btn.click()
        time.sleep(0.8)
        dismiss_streamlit_toast(mpage)
        m2 = SHOT_DIR / "_tmp_mob2.png"
        mpage.screenshot(path=str(m2))

        # Peta Mobile (konteks baru agar sidebar drawer tertutup otomatis)
        mpage2 = browser.new_page(viewport={"width": 390, "height": 844})
        mpage2.goto("http://localhost:8501/?page=peta&layer=faskes", wait_until="networkidle")
        mpage2.wait_for_selector(".st-key-map_floating_panel", timeout=20000)
        wait_idle(mpage2)
        dismiss_streamlit_toast(mpage2)
        time.sleep(1.5)
        m3 = SHOT_DIR / "_tmp_mob3.png"
        mpage2.screenshot(path=str(m3))
        mpage2.close()

        # Gabungkan 3 screenshot mobile ke 1 gambar komposit rapi
        ims = [Image.open(p_m) for p_m in (m1, m2, m3)]
        gap = 24
        cw = sum(im.width for im in ims) + gap * 4
        ch = max(im.height for im in ims) + gap * 2
        canvas = Image.new("RGB", (cw, ch), (241, 245, 249))
        draw = ImageDraw.Draw(canvas)
        x_cur = gap
        for im in ims:
            draw.rectangle([x_cur - 3, gap - 3, x_cur + im.width + 3, gap + im.height + 3], outline=(148, 163, 184), width=3)
            canvas.paste(im, (x_cur, gap))
            x_cur += im.width + gap
        out_mob = SHOT_DIR / "04_webgis_mobile_responsive.png"
        canvas.save(out_mob)
        for im in ims:
            im.close()
        for tmp_p in (m1, m2, m3):
            tmp_p.unlink(missing_ok=True)
        print("[OK] Captured 04_webgis_mobile_responsive.png")

        browser.close()


if __name__ == "__main__":
    capture_all()
