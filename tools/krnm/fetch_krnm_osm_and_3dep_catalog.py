#!/usr/bin/env python3
"""
Fetch public-domain OpenStreetMap footprints and USGS 3DEP 1m DEM + LiDAR catalog
over a 3x3 km box centered on Ramona Airport (KRNM: 33.0392, -116.9153).
Apache-2.0 License.
"""
import json
import math
from pathlib import Path
import requests

OUT_DIR = Path(r"C:\Users\rpcra\.gemini\antigravity\scratch\KRNM_Ramona_Airport\data\lidar")
OUT_DIR.mkdir(parents=True, exist_ok=True)

CENTER_LAT = 33.0392
CENTER_LON = -116.9153

# 3x3 km box around KRNM
DLAT_1500 = 1500.0 / 110906.0
DLON_1500 = 1500.0 / (111320.0 * math.cos(math.radians(CENTER_LAT)))
BBOX_3KM = (
    CENTER_LAT - DLAT_1500,  # south
    CENTER_LON - DLON_1500,  # west
    CENTER_LAT + DLAT_1500,  # north
    CENTER_LON + DLON_1500,  # east
)

# Tighter 2.0 x 1.2 km airport core box for 1m DTM
BBOX_CORE = (33.0340, -116.9255, 33.0445, -116.9050)


def fetch_osm():
    s, w, n, e = BBOX_3KM
    query = f"""
[out:json][timeout:60];
(
  way["building"]({s},{w},{n},{e});
  relation["building"]({s},{w},{n},{e});
  way["aeroway"]({s},{w},{n},{e});
  node["aeroway"]({s},{w},{n},{e});
  way["man_made"]({s},{w},{n},{e});
  node["man_made"]({s},{w},{n},{e});
  way["landuse"="military"]({s},{w},{n},{e});
  node["natural"="peak"]({s},{w},{n},{e});
);
out body;
>;
out skel qt;
"""
    endpoints = [
        "https://overpass-api.de/api/interpreter",
        "https://overpass.kumi.systems/api/interpreter",
    ]
    for url in endpoints:
        try:
            print(f"[OSM] Querying {url} ...")
            r = requests.post(url, data={"data": query}, timeout=60, headers={"User-Agent": "KRNM-XP12-CleanRoom/1.0"})
            r.raise_for_status()
            data = r.json()
            out_path = OUT_DIR / "osm_krnm_3km.json"
            out_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
            print(f"[OSM] Saved {len(data.get('elements', []))} elements to {out_path}")
            return True
        except Exception as exc:
            print(f"[OSM] {url} failed: {exc}")
    return False


def fetch_usgs_3dep_dtm():
    # Fetch 1m bare-earth GeoTIFF for core airport + 3m DTM for 3x3 km valley obstacles
    base = "https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer/exportImage"
    jobs = [
        ("usgs_3dep_1m_dtm_core.tif", BBOX_CORE, 1920, 1170),
        ("usgs_3dep_3m_dtm_3km.tif", BBOX_3KM, 1000, 1000),
    ]
    for fname, (s, w, n, e), width, height in jobs:
        params = {
            "bbox": f"{w},{s},{e},{n}",
            "bboxSR": "4326",
            "imageSR": "4326",
            "size": f"{width},{height}",
            "format": "tiff",
            "pixelType": "F32",
            "noDataInterpretation": "esriNoDataMatchAny",
            "interpolation": "+RSP_BilinearInterpolation",
            "f": "image",
        }
        print(f"[3DEP DTM] Requesting {fname} ({width}x{height})...")
        r = requests.get(base, params=params, timeout=90)
        r.raise_for_status()
        ctype = r.headers.get("Content-Type", "")
        if "tiff" not in ctype.lower() and not r.content[:4] in (b"II*\x00", b"MM\x00*"):
            print(f"[3DEP DTM] Unexpected content-type {ctype}: {r.text[:300]}")
            continue
        out_path = OUT_DIR / fname
        out_path.write_bytes(r.content)
        print(f"[3DEP DTM] Saved {len(r.content):,} bytes to {out_path}")


def fetch_tnm_lidar_catalog():
    s, w, n, e = BBOX_CORE
    url = "https://tnmaccess.nationalmap.gov/api/v1/products"
    params = {
        "datasets": "Lidar Point Cloud (LPC)",
        "bbox": f"{w},{s},{e},{n}",
        "prodFormats": "LAS,LAZ",
        "max": 20,
        "outputFormat": "JSON",
    }
    print("[TNM LPC] Querying USGS National Map LiDAR Point Cloud catalog...")
    r = requests.get(url, params=params, timeout=60)
    r.raise_for_status()
    data = r.json()
    out_path = OUT_DIR / "usgs_tnm_lpc_catalog.json"
    out_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    items = data.get("items", [])
    print(f"[TNM LPC] Found {len(items)} LiDAR products:")
    for it in items:
        print(f"  - {it.get('title')} | {it.get('publicationDate')} | {it.get('sizeInBytes', 0)/1e6:.1f} MB | {it.get('downloadURL')}")


if __name__ == "__main__":
    fetch_osm()
    fetch_usgs_3dep_dtm()
    fetch_tnm_lidar_catalog()
