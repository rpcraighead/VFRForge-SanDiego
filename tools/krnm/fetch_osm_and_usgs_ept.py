#!/usr/bin/env python3
"""
Fetch OSM footprints (with multiple fast mirrors) and locate USGS 3DEP EPT LiDAR
projects covering KRNM (33.0392, -116.9153) on AWS S3 (usgs-lidar-public).
Apache-2.0 License.
"""
import json
import math
from pathlib import Path
import requests
from shapely.geometry import Point, shape

OUT_DIR = Path(r"C:\Users\rpcra\.gemini\antigravity\scratch\KRNM_Ramona_Airport\data\lidar")
OUT_DIR.mkdir(parents=True, exist_ok=True)

CENTER_LAT = 33.0392
CENTER_LON = -116.9153
DLAT_1500 = 1500.0 / 110906.0
DLON_1500 = 1500.0 / (111320.0 * math.cos(math.radians(CENTER_LAT)))
S, W, N, E = CENTER_LAT - DLAT_1500, CENTER_LON - DLON_1500, CENTER_LAT + DLAT_1500, CENTER_LON + DLON_1500


def fetch_osm():
    out_path = OUT_DIR / "osm_krnm_3km.json"
    if out_path.exists() and out_path.stat().st_size > 1000:
        print(f"[OSM] Already cached: {out_path}")
        return True
    query = (
        f"[out:json][timeout:45];("
        f'way["building"]({S:.6f},{W:.6f},{N:.6f},{E:.6f});'
        f'relation["building"]({S:.6f},{W:.6f},{N:.6f},{E:.6f});'
        f'way["aeroway"]({S:.6f},{W:.6f},{N:.6f},{E:.6f});'
        f'node["aeroway"]({S:.6f},{W:.6f},{N:.6f},{E:.6f});'
        f'way["man_made"]({S:.6f},{W:.6f},{N:.6f},{E:.6f});'
        f'node["man_made"]({S:.6f},{W:.6f},{N:.6f},{E:.6f});'
        f'node["natural"="peak"]({S:.6f},{W:.6f},{N:.6f},{E:.6f});'
        f");out body;>;out skel qt;"
    )
    endpoints = [
        "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
        "https://lz4.overpass-api.de/api/interpreter",
        "https://z.overpass-api.de/api/interpreter",
        "https://overpass-api.de/api/interpreter",
    ]
    for url in endpoints:
        try:
            print(f"[OSM] Trying {url} ...")
            r = requests.post(url, data={"data": query}, timeout=50, headers={"User-Agent": "KRNM-XP12-CleanRoom/1.0"})
            r.raise_for_status()
            data = r.json()
            out_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
            print(f"[OSM] Saved {len(data.get('elements', []))} elements to {out_path}")
            return True
        except Exception as exc:
            print(f"[OSM] Failed {url}: {exc}")
    return False


def find_usgs_ept():
    idx_path = OUT_DIR / "usgs_ept_resources.geojson"
    if not idx_path.exists():
        url = "https://raw.githubusercontent.com/hobuinc/usgs-lidar/master/boundaries/resources.geojson"
        print(f"[EPT] Downloading USGS 3DEP EPT boundary index...")
        r = requests.get(url, timeout=60)
        r.raise_for_status()
        idx_path.write_bytes(r.content)
        print(f"[EPT] Saved {len(r.content):,} bytes")

    gj = json.loads(idx_path.read_text(encoding="utf-8"))
    pt = Point(CENTER_LON, CENTER_LAT)
    hits = []
    for feat in gj.get("features", []):
        geom = shape(feat["geometry"])
        if geom.contains(pt):
            props = feat.get("properties", {})
            hits.append(props)
            print(f"[EPT] MATCH: name={props.get('name')} count={props.get('count')} url={props.get('url')}")
    (OUT_DIR / "krnm_ept_matches.json").write_text(json.dumps(hits, indent=2), encoding="utf-8")

    # Fetch ept.json for each matching project
    for h in hits:
        ept_url = h.get("url")
        if not ept_url:
            continue
        r = requests.get(ept_url, timeout=30)
        if r.ok:
            name = h.get("name", "ept")
            p = OUT_DIR / f"ept_{name}.json"
            p.write_text(r.text, encoding="utf-8")
            info = r.json()
            print(f"[EPT] {name}: points={info.get('points'):,} dataType={info.get('dataType')} srs={info.get('srs', {}).get('horizontal')} bounds={info.get('bounds')}")


if __name__ == "__main__":
    fetch_osm()
    find_usgs_ept()
