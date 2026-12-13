"""
Skrip Konfigurasi Otomatis GeoServer 2.28.6 melalui REST API:
- Membuat workspace 'mojokerto_iig'
- Membuat PostGIS Datastore 'iig_mojokerto' terhubung ke database PostGIS
- Mempublikasikan 4 layer spasial: batas_kecamatan, faskes, sekolah, jaringan_jalan
- Mengunggah dan menerapkan style SLD kartografis
- Menguji layanan OGC WMS, WMTS (GeoWebCache), dan WFS secara aktual
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import requests
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
GS_DIR = ROOT_DIR / "geoserver"
STYLES_DIR = GS_DIR / "styles"
STYLES_DIR.mkdir(parents=True, exist_ok=True)

load_dotenv(ROOT_DIR / ".env")

GS_URL = os.getenv("GEOSERVER_URL", "http://localhost:8080/geoserver").rstrip("/")
GS_USER = os.getenv("GEOSERVER_USER", "admin")
GS_PASS = os.getenv("GEOSERVER_PASSWORD", "geoserver")
WS = os.getenv("GEOSERVER_WORKSPACE", "mojokerto_iig")
STORE = "iig_mojokerto"

PGHOST = os.getenv("PGHOST", "localhost")
PGPORT = os.getenv("PGPORT", "5434")
PGDATABASE = os.getenv("PGDATABASE", "iig_mojokerto")
PGUSER = os.getenv("PGUSER", "postgres")
PGPASSWORD = os.getenv("PGPASSWORD", "")

AUTH = (GS_USER, GS_PASS)


def rest(method: str, path: str, **kwargs) -> requests.Response:
    url = f"{GS_URL}/rest{path}"
    return requests.request(method, url, auth=AUTH, timeout=30, **kwargs)


def create_workspace() -> None:
    r = rest("GET", f"/workspaces/{WS}.json")
    if r.status_code == 200:
        print(f"[OK] Workspace '{WS}' sudah tersedia.")
    else:
        r2 = rest(
            "POST",
            "/workspaces",
            json={"workspace": {"name": WS}},
            headers={"Content-Type": "application/json"},
        )
        r2.raise_for_status()
        print(f"[OK] Workspace '{WS}' berhasil dibuat.")

    # Set namespace URI rapi
    rest(
        "PUT",
        f"/namespaces/{WS}",
        json={"namespace": {"prefix": WS, "uri": f"http://iig.mojokerto.local/{WS}"}},
        headers={"Content-Type": "application/json"},
    )


def create_postgis_store() -> None:
    payload = {
        "dataStore": {
            "name": STORE,
            "type": "PostGIS",
            "enabled": True,
            "connectionParameters": {
                "entry": [
                    {"@key": "dbtype", "$": "postgis"},
                    {"@key": "host", "$": PGHOST},
                    {"@key": "port", "$": str(PGPORT)},
                    {"@key": "database", "$": PGDATABASE},
                    {"@key": "schema", "$": "public"},
                    {"@key": "user", "$": PGUSER},
                    {"@key": "passwd", "$": PGPASSWORD},
                    {"@key": "Expose primary keys", "$": "true"},
                    {"@key": "validate connections", "$": "true"},
                    {"@key": "fetch size", "$": "1000"},
                ]
            },
        }
    }
    r_chk = rest("GET", f"/workspaces/{WS}/datastores/{STORE}.json")
    if r_chk.status_code == 200:
        r = rest(
            "PUT",
            f"/workspaces/{WS}/datastores/{STORE}",
            json=payload,
            headers={"Content-Type": "application/json"},
        )
        r.raise_for_status()
        print(f"[OK] PostGIS Store '{STORE}' diperbarui.")
    else:
        r = rest(
            "POST",
            f"/workspaces/{WS}/datastores",
            json=payload,
            headers={"Content-Type": "application/json"},
        )
        r.raise_for_status()
        print(f"[OK] PostGIS Store '{STORE}' berhasil dibuat (host={PGHOST}:{PGPORT}, db={PGDATABASE}).")


def publish_feature_type(table_name: str, title: str, abstract: str) -> None:
    payload = {
        "featureType": {
            "name": table_name,
            "nativeName": table_name,
            "title": title,
            "abstract": abstract,
            "srs": "EPSG:4326",
            "projectionPolicy": "FORCE_DECLARED",
            "enabled": True,
        }
    }
    r_chk = rest("GET", f"/workspaces/{WS}/datastores/{STORE}/featuretypes/{table_name}.json")
    if r_chk.status_code == 200:
        r = rest(
            "PUT",
            f"/workspaces/{WS}/datastores/{STORE}/featuretypes/{table_name}?recalculate=nativebbox,latlonbbox",
            json=payload,
            headers={"Content-Type": "application/json"},
        )
        r.raise_for_status()
        print(f"[OK] Layer '{WS}:{table_name}' diperbarui (bbox dihitung ulang).")
    else:
        r = rest(
            "POST",
            f"/workspaces/{WS}/datastores/{STORE}/featuretypes",
            json=payload,
            headers={"Content-Type": "application/json"},
        )
        r.raise_for_status()
        # Hitung ulang bounding box native & latlon
        rest(
            "PUT",
            f"/workspaces/{WS}/datastores/{STORE}/featuretypes/{table_name}?recalculate=nativebbox,latlonbbox",
            json=payload,
            headers={"Content-Type": "application/json"},
        )
        print(f"[OK] Layer '{WS}:{table_name}' berhasil dipublikasikan.")


def build_sld_files() -> dict[str, Path]:
    """Buat 4 file SLD 1.0 kartografis di geoserver/styles/."""
    sld_batas = """<?xml version="1.0" encoding="UTF-8"?>
<StyledLayerDescriptor version="1.0.0"
  xmlns="http://www.opengis.net/sld"
  xmlns:ogc="http://www.opengis.net/ogc"
  xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
  <NamedLayer>
    <Name>batas_kecamatan</Name>
    <UserStyle>
      <Title>Batas Kecamatan Kota Mojokerto</Title>
      <FeatureTypeStyle>
        <Rule>
          <Name>Magersari</Name>
          <Title>Kecamatan Magersari</Title>
          <ogc:Filter>
            <ogc:PropertyIsEqualTo>
              <ogc:PropertyName>nama_kecamatan</ogc:PropertyName>
              <ogc:Literal>Magersari</ogc:Literal>
            </ogc:PropertyIsEqualTo>
          </ogc:Filter>
          <PolygonSymbolizer>
            <Fill>
              <CssParameter name="fill">#0E7C7B</CssParameter>
              <CssParameter name="fill-opacity">0.18</CssParameter>
            </Fill>
            <Stroke>
              <CssParameter name="stroke">#0F2942</CssParameter>
              <CssParameter name="stroke-width">2.0</CssParameter>
              <CssParameter name="stroke-dasharray">6 3</CssParameter>
            </Stroke>
          </PolygonSymbolizer>
        </Rule>
        <Rule>
          <Name>Kranggan</Name>
          <Title>Kecamatan Kranggan</Title>
          <ogc:Filter>
            <ogc:PropertyIsEqualTo>
              <ogc:PropertyName>nama_kecamatan</ogc:PropertyName>
              <ogc:Literal>Kranggan</ogc:Literal>
            </ogc:PropertyIsEqualTo>
          </ogc:Filter>
          <PolygonSymbolizer>
            <Fill>
              <CssParameter name="fill">#1F6F9F</CssParameter>
              <CssParameter name="fill-opacity">0.18</CssParameter>
            </Fill>
            <Stroke>
              <CssParameter name="stroke">#0F2942</CssParameter>
              <CssParameter name="stroke-width">2.0</CssParameter>
              <CssParameter name="stroke-dasharray">6 3</CssParameter>
            </Stroke>
          </PolygonSymbolizer>
        </Rule>
        <Rule>
          <Name>Prajurit Kulon</Name>
          <Title>Kecamatan Prajurit Kulon</Title>
          <ogc:Filter>
            <ogc:PropertyIsEqualTo>
              <ogc:PropertyName>nama_kecamatan</ogc:PropertyName>
              <ogc:Literal>Prajurit Kulon</ogc:Literal>
            </ogc:PropertyIsEqualTo>
          </ogc:Filter>
          <PolygonSymbolizer>
            <Fill>
              <CssParameter name="fill">#C97A1B</CssParameter>
              <CssParameter name="fill-opacity">0.18</CssParameter>
            </Fill>
            <Stroke>
              <CssParameter name="stroke">#0F2942</CssParameter>
              <CssParameter name="stroke-width">2.0</CssParameter>
              <CssParameter name="stroke-dasharray">6 3</CssParameter>
            </Stroke>
          </PolygonSymbolizer>
        </Rule>
        <Rule>
          <Name>Label Kecamatan</Name>
          <TextSymbolizer>
            <Label><ogc:PropertyName>nama_kecamatan</ogc:PropertyName></Label>
            <Font>
              <CssParameter name="font-family">SansSerif</CssParameter>
              <CssParameter name="font-size">12</CssParameter>
              <CssParameter name="font-weight">bold</CssParameter>
            </Font>
            <Halo>
              <Radius>2.0</Radius>
              <Fill><CssParameter name="fill">#FFFFFF</CssParameter></Fill>
            </Halo>
            <Fill><CssParameter name="fill">#0F2942</CssParameter></Fill>
          </TextSymbolizer>
        </Rule>
      </FeatureTypeStyle>
    </UserStyle>
  </NamedLayer>
</StyledLayerDescriptor>
"""

    sld_faskes = """<?xml version="1.0" encoding="UTF-8"?>
<StyledLayerDescriptor version="1.0.0"
  xmlns="http://www.opengis.net/sld"
  xmlns:ogc="http://www.opengis.net/ogc">
  <NamedLayer>
    <Name>faskes</Name>
    <UserStyle>
      <Title>Fasilitas Kesehatan Kota Mojokerto</Title>
      <FeatureTypeStyle>
        <Rule>
          <Name>Rumah Sakit</Name>
          <Title>Rumah Sakit</Title>
          <ogc:Filter>
            <ogc:PropertyIsEqualTo>
              <ogc:PropertyName>jenis_faskes</ogc:PropertyName>
              <ogc:Literal>Rumah Sakit</ogc:Literal>
            </ogc:PropertyIsEqualTo>
          </ogc:Filter>
          <PointSymbolizer>
            <Graphic>
              <Mark>
                <WellKnownName>cross</WellKnownName>
                <Fill><CssParameter name="fill">#DC2626</CssParameter></Fill>
                <Stroke><CssParameter name="stroke">#FFFFFF</CssParameter><CssParameter name="stroke-width">1.2</CssParameter></Stroke>
              </Mark>
              <Size>14</Size>
            </Graphic>
          </PointSymbolizer>
        </Rule>
        <Rule>
          <Name>Puskesmas</Name>
          <Title>Puskesmas</Title>
          <ogc:Filter>
            <ogc:PropertyIsEqualTo>
              <ogc:PropertyName>jenis_faskes</ogc:PropertyName>
              <ogc:Literal>Puskesmas</ogc:Literal>
            </ogc:PropertyIsEqualTo>
          </ogc:Filter>
          <PointSymbolizer>
            <Graphic>
              <Mark>
                <WellKnownName>square</WellKnownName>
                <Fill><CssParameter name="fill">#059669</CssParameter></Fill>
                <Stroke><CssParameter name="stroke">#FFFFFF</CssParameter><CssParameter name="stroke-width">1.2</CssParameter></Stroke>
              </Mark>
              <Size>12</Size>
            </Graphic>
          </PointSymbolizer>
        </Rule>
        <Rule>
          <Name>Klinik</Name>
          <Title>Klinik</Title>
          <ogc:Filter>
            <ogc:PropertyIsEqualTo>
              <ogc:PropertyName>jenis_faskes</ogc:PropertyName>
              <ogc:Literal>Klinik</ogc:Literal>
            </ogc:PropertyIsEqualTo>
          </ogc:Filter>
          <PointSymbolizer>
            <Graphic>
              <Mark>
                <WellKnownName>triangle</WellKnownName>
                <Fill><CssParameter name="fill">#D97706</CssParameter></Fill>
                <Stroke><CssParameter name="stroke">#FFFFFF</CssParameter><CssParameter name="stroke-width">1.2</CssParameter></Stroke>
              </Mark>
              <Size>12</Size>
            </Graphic>
          </PointSymbolizer>
        </Rule>
        <Rule>
          <Name>Label Faskes</Name>
          <TextSymbolizer>
            <Label><ogc:PropertyName>nama</ogc:PropertyName></Label>
            <Font>
              <CssParameter name="font-family">SansSerif</CssParameter>
              <CssParameter name="font-size">9</CssParameter>
              <CssParameter name="font-weight">bold</CssParameter>
            </Font>
            <LabelPlacement>
              <PointPlacement>
                <Displacement><DisplacementX>0</DisplacementX><DisplacementY>11</DisplacementY></Displacement>
              </PointPlacement>
            </LabelPlacement>
            <Halo>
              <Radius>1.8</Radius>
              <Fill><CssParameter name="fill">#FFFFFF</CssParameter></Fill>
            </Halo>
            <Fill><CssParameter name="fill">#7F1D1D</CssParameter></Fill>
          </TextSymbolizer>
        </Rule>
      </FeatureTypeStyle>
    </UserStyle>
  </NamedLayer>
</StyledLayerDescriptor>
"""

    sld_sekolah = """<?xml version="1.0" encoding="UTF-8"?>
<StyledLayerDescriptor version="1.0.0"
  xmlns="http://www.opengis.net/sld"
  xmlns:ogc="http://www.opengis.net/ogc">
  <NamedLayer>
    <Name>sekolah</Name>
    <UserStyle>
      <Title>Sekolah (SD/SMP/SMA/SMK) Kota Mojokerto</Title>
      <FeatureTypeStyle>
        <Rule>
          <Name>SD</Name><Title>SD</Title>
          <ogc:Filter><ogc:PropertyIsEqualTo><ogc:PropertyName>jenjang</ogc:PropertyName><ogc:Literal>SD</ogc:Literal></ogc:PropertyIsEqualTo></ogc:Filter>
          <PointSymbolizer><Graphic><Mark><WellKnownName>circle</WellKnownName><Fill><CssParameter name="fill">#2563EB</CssParameter></Fill><Stroke><CssParameter name="stroke">#FFFFFF</CssParameter><CssParameter name="stroke-width">1</CssParameter></Stroke></Mark><Size>9</Size></Graphic></PointSymbolizer>
        </Rule>
        <Rule>
          <Name>SMP</Name><Title>SMP</Title>
          <ogc:Filter><ogc:PropertyIsEqualTo><ogc:PropertyName>jenjang</ogc:PropertyName><ogc:Literal>SMP</ogc:Literal></ogc:PropertyIsEqualTo></ogc:Filter>
          <PointSymbolizer><Graphic><Mark><WellKnownName>circle</WellKnownName><Fill><CssParameter name="fill">#0891B2</CssParameter></Fill><Stroke><CssParameter name="stroke">#FFFFFF</CssParameter><CssParameter name="stroke-width">1</CssParameter></Stroke></Mark><Size>9</Size></Graphic></PointSymbolizer>
        </Rule>
        <Rule>
          <Name>SMA</Name><Title>SMA</Title>
          <ogc:Filter><ogc:PropertyIsEqualTo><ogc:PropertyName>jenjang</ogc:PropertyName><ogc:Literal>SMA</ogc:Literal></ogc:PropertyIsEqualTo></ogc:Filter>
          <PointSymbolizer><Graphic><Mark><WellKnownName>circle</WellKnownName><Fill><CssParameter name="fill">#4F46E5</CssParameter></Fill><Stroke><CssParameter name="stroke">#FFFFFF</CssParameter><CssParameter name="stroke-width">1</CssParameter></Stroke></Mark><Size>10</Size></Graphic></PointSymbolizer>
        </Rule>
        <Rule>
          <Name>SMK</Name><Title>SMK</Title>
          <ogc:Filter><ogc:PropertyIsEqualTo><ogc:PropertyName>jenjang</ogc:PropertyName><ogc:Literal>SMK</ogc:Literal></ogc:PropertyIsEqualTo></ogc:Filter>
          <PointSymbolizer><Graphic><Mark><WellKnownName>circle</WellKnownName><Fill><CssParameter name="fill">#7C3AED</CssParameter></Fill><Stroke><CssParameter name="stroke">#FFFFFF</CssParameter><CssParameter name="stroke-width">1</CssParameter></Stroke></Mark><Size>10</Size></Graphic></PointSymbolizer>
        </Rule>
      </FeatureTypeStyle>
    </UserStyle>
  </NamedLayer>
</StyledLayerDescriptor>
"""

    sld_jalan = """<?xml version="1.0" encoding="UTF-8"?>
<StyledLayerDescriptor version="1.0.0"
  xmlns="http://www.opengis.net/sld"
  xmlns:ogc="http://www.opengis.net/ogc">
  <NamedLayer>
    <Name>jaringan_jalan</Name>
    <UserStyle>
      <Title>Jaringan Jalan Kota Mojokerto</Title>
      <FeatureTypeStyle>
        <Rule>
          <Name>Arteri</Name><Title>Jalan Arteri</Title>
          <ogc:Filter><ogc:PropertyIsEqualTo><ogc:PropertyName>kelas_jalan</ogc:PropertyName><ogc:Literal>arteri</ogc:Literal></ogc:PropertyIsEqualTo></ogc:Filter>
          <LineSymbolizer><Stroke><CssParameter name="stroke">#B91C1C</CssParameter><CssParameter name="stroke-width">2.6</CssParameter></Stroke></LineSymbolizer>
        </Rule>
        <Rule>
          <Name>Kolektor</Name><Title>Jalan Kolektor</Title>
          <ogc:Filter><ogc:PropertyIsEqualTo><ogc:PropertyName>kelas_jalan</ogc:PropertyName><ogc:Literal>kolektor</ogc:Literal></ogc:PropertyIsEqualTo></ogc:Filter>
          <LineSymbolizer><Stroke><CssParameter name="stroke">#D97706</CssParameter><CssParameter name="stroke-width">1.9</CssParameter></Stroke></LineSymbolizer>
        </Rule>
        <Rule>
          <Name>Lokal</Name><Title>Jalan Lokal</Title>
          <ogc:Filter><ogc:PropertyIsEqualTo><ogc:PropertyName>kelas_jalan</ogc:PropertyName><ogc:Literal>lokal</ogc:Literal></ogc:PropertyIsEqualTo></ogc:Filter>
          <LineSymbolizer><Stroke><CssParameter name="stroke">#64748B</CssParameter><CssParameter name="stroke-width">1.0</CssParameter></Stroke></LineSymbolizer>
        </Rule>
        <Rule>
          <Name>Lingkungan</Name><Title>Jalan Lingkungan</Title>
          <ogc:Filter><ogc:PropertyIsEqualTo><ogc:PropertyName>kelas_jalan</ogc:PropertyName><ogc:Literal>lingkungan</ogc:Literal></ogc:PropertyIsEqualTo></ogc:Filter>
          <LineSymbolizer><Stroke><CssParameter name="stroke">#CBD5E1</CssParameter><CssParameter name="stroke-width">0.7</CssParameter></Stroke></LineSymbolizer>
        </Rule>
      </FeatureTypeStyle>
    </UserStyle>
  </NamedLayer>
</StyledLayerDescriptor>
"""

    mapping = {
        "batas_kecamatan": ("mojokerto_batas_kecamatan", sld_batas),
        "faskes": ("mojokerto_faskes", sld_faskes),
        "sekolah": ("mojokerto_sekolah", sld_sekolah),
        "jaringan_jalan": ("mojokerto_jaringan_jalan", sld_jalan),
    }
    paths: dict[str, Path] = {}
    for layer, (style_name, xml_body) in mapping.items():
        p = STYLES_DIR / f"{style_name}.sld"
        p.write_text(xml_body.strip() + "\n", encoding="utf-8")
        paths[layer] = p
    return paths


def upload_and_assign_styles(style_paths: dict[str, Path]) -> None:
    for layer, sld_path in style_paths.items():
        style_name = sld_path.stem
        sld_xml = sld_path.read_text(encoding="utf-8")

        r_chk = rest("GET", f"/workspaces/{WS}/styles/{style_name}.json")
        if r_chk.status_code != 200:
            r_create = rest(
                "POST",
                f"/workspaces/{WS}/styles",
                json={"style": {"name": style_name, "filename": f"{style_name}.sld"}},
                headers={"Content-Type": "application/json"},
            )
            r_create.raise_for_status()

        r_put = rest(
            "PUT",
            f"/workspaces/{WS}/styles/{style_name}",
            data=sld_xml.encode("utf-8"),
            headers={"Content-Type": "application/vnd.ogc.sld+xml"},
        )
        r_put.raise_for_status()

        # Assign sebagai defaultStyle pada layer
        r_lay = rest(
            "PUT",
            f"/layers/{WS}:{layer}",
            json={"layer": {"defaultStyle": {"name": f"{WS}:{style_name}"}}},
            headers={"Content-Type": "application/json"},
        )
        r_lay.raise_for_status()
        print(f"[OK] Style '{WS}:{style_name}' diterapkan ke layer '{WS}:{layer}'.")


def verify_ogc_services() -> dict:
    """Uji WMS GetCapabilities/GetMap, WMTS GetCapabilities, dan WFS GetCapabilities/GetFeature."""
    results: dict = {}

    # 1. WMS GetCapabilities
    wms_cap_url = f"{GS_URL}/{WS}/wms?service=WMS&version=1.3.0&request=GetCapabilities"
    r_wms = requests.get(wms_cap_url, timeout=30)
    assert r_wms.status_code == 200 and "WMS_Capabilities" in r_wms.text
    for lyr in ["batas_kecamatan", "faskes", "sekolah", "jaringan_jalan"]:
        assert lyr in r_wms.text, f"Layer {lyr} tidak ditemukan pada WMS GetCapabilities!"
    results["wms_capabilities"] = {"url": wms_cap_url, "status": r_wms.status_code, "bytes": len(r_wms.content)}
    print(f"[PASS] WMS 1.3.0 GetCapabilities OK ({len(r_wms.content)} bytes).")

    # 2. WMS GetMap (Composite PNG semua 4 layer!)
    wms_map_url = (
        f"{GS_URL}/{WS}/wms?service=WMS&version=1.1.1&request=GetMap"
        f"&layers={WS}:batas_kecamatan,{WS}:jaringan_jalan,{WS}:sekolah,{WS}:faskes"
        f"&bbox=112.400,-7.500,112.478,-7.445&width=1200&height=850&srs=EPSG:4326&format=image/png"
    )
    r_map = requests.get(wms_map_url, timeout=30)
    assert r_map.status_code == 200 and r_map.headers.get("Content-Type", "").startswith("image/png")
    preview_path = GS_DIR / "wms_preview_mojokerto.png"
    preview_path.write_bytes(r_map.content)
    results["wms_getmap"] = {"url": wms_map_url, "status": r_map.status_code, "bytes": len(r_map.content), "saved": str(preview_path)}
    print(f"[PASS] WMS GetMap composite PNG disimpan ke {preview_path.name} ({len(r_map.content)} bytes).")

    # 3. WMTS GetCapabilities (GeoWebCache)
    wmts_cap_url = f"{GS_URL}/gwc/service/wmts?service=WMTS&version=1.0.0&request=GetCapabilities"
    r_wmts = requests.get(wmts_cap_url, timeout=30)
    assert r_wmts.status_code == 200 and "Capabilities" in r_wmts.text and f"{WS}:batas_kecamatan" in r_wmts.text
    results["wmts_capabilities"] = {"url": wmts_cap_url, "status": r_wmts.status_code, "bytes": len(r_wmts.content)}
    print(f"[PASS] WMTS 1.0.0 GetCapabilities OK ({len(r_wmts.content)} bytes).")

    # 4. WFS GetCapabilities
    wfs_cap_url = f"{GS_URL}/{WS}/wfs?service=WFS&version=2.0.0&request=GetCapabilities"
    r_wfs = requests.get(wfs_cap_url, timeout=30)
    assert r_wfs.status_code == 200 and "WFS_Capabilities" in r_wfs.text
    results["wfs_capabilities"] = {"url": wfs_cap_url, "status": r_wfs.status_code, "bytes": len(r_wfs.content)}
    print(f"[PASS] WFS 2.0.0 GetCapabilities OK ({len(r_wfs.content)} bytes).")

    # 5. WFS GetFeature (GeoJSON) untuk tiap layer
    wfs_layers = {}
    for lyr in ["batas_kecamatan", "faskes", "sekolah", "jaringan_jalan"]:
        u = (
            f"{GS_URL}/{WS}/wfs?service=WFS&version=2.0.0&request=GetFeature"
            f"&typeNames={WS}:{lyr}&outputFormat=application/json"
        )
        rg = requests.get(u, timeout=30)
        assert rg.status_code == 200
        gj = rg.json()
        cnt = len(gj.get("features", []))
        sample_props = list(gj["features"][0]["properties"].keys()) if cnt > 0 else []
        wfs_layers[lyr] = {"url": u, "feature_count": cnt, "sample_attributes": sample_props}
        print(f"[PASS] WFS GetFeature {WS}:{lyr} -> {cnt} fitur, atribut={sample_props}")
    results["wfs_getfeature"] = wfs_layers

    out_json = GS_DIR / "ogc_verification.json"
    out_json.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[OK] Hasil verifikasi OGC disimpan ke {out_json.name}")
    return results


def main() -> None:
    create_workspace()
    create_postgis_store()
    publish_feature_type(
        "batas_kecamatan",
        "Batas Administrasi Kecamatan Kota Mojokerto",
        "Poligon 3 kecamatan di Kota Mojokerto (Magersari, Kranggan, Prajurit Kulon) dari BIG Geoservices RBI.",
    )
    publish_feature_type(
        "faskes",
        "Fasilitas Kesehatan Kota Mojokerto",
        "Titik Rumah Sakit, Puskesmas, dan Klinik di Kota Mojokerto dari OpenStreetMap (ODbL 1.0).",
    )
    publish_feature_type(
        "sekolah",
        "Sekolah (SD/SMP/SMA/SMK) Kota Mojokerto",
        "Titik Sekolah jenjang SD, SMP, SMA, dan SMK di Kota Mojokerto dari OpenStreetMap (ODbL 1.0).",
    )
    publish_feature_type(
        "jaringan_jalan",
        "Jaringan Jalan Kota Mojokerto",
        "Segmen jaringan jalan Kota Mojokerto hasil pemotongan dari OpenStreetMap (ODbL 1.0).",
    )
    style_paths = build_sld_files()
    upload_and_assign_styles(style_paths)
    verify_ogc_services()
    print("\n=== KONFIGURASI & VERIFIKASI GEOSERVER SELESAI ===")


if __name__ == "__main__":
    main()
