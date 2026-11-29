#!/usr/bin/env python3
"""Fetch OSM building footprints (4x4 km UTC/Temple slice) and the clean 2014 USGS LiDAR tile over the San Diego Temple."""
import json
import os
import requests

ROOT = r"C:\Users\rpcra\SanDiego_VFR_Landmarks"
DATA_DIR = os.path.join(ROOT, "data")
LIDAR_DIR = os.path.join(DATA_DIR, "lidar")
os.makedirs(LIDAR_DIR, exist_ok=True)

HEADERS = {"User-Agent": "SanDiegoVFRLandmarks/0.1 (Apache-2.0)", "Accept": "application/json"}

# 4x4 km box centered on San Diego California Temple (32.8664, -117.2286)
S, W, N, E = 32.8484, -117.2500, 32.8844, -117.2072

def fetch_overpass(query, out_path):
    endpoints = [
        "https://overpass-api.de/api/interpreter",
        "https://overpass.kumi.systems/api/interpreter",
    ]
    for url in endpoints:
        try:
            print(f"Querying {url} ...")
            r = requests.post(url, data={"data": query}, headers=HEADERS, timeout=60)
            if r.ok:
                data = r.json()
                with open(out_path, "w", encoding="utf-8") as f:
                    json.dump(data, f)
                print(f"Saved {out_path} ({len(data.get('elements', []))} elements)")
                return data
            print(f"  HTTP {r.status_code}: {r.text[:200]}")
        except Exception as exc:
            print(f"  Error: {exc}")
    raise RuntimeError("All Overpass endpoints failed")

# 1. Temple + immediate grounds (detailed building + building:part)
temple_q = """
[out:json][timeout:30];
(
  way["building"](32.8650,-117.2300,32.8680,-117.2270);
  way["building:part"](32.8650,-117.2300,32.8680,-117.2270);
  relation["building"](32.8650,-117.2300,32.8680,-117.2270);
);
out body;
>;
out skel qt;
"""
temple_data = fetch_overpass(temple_q, os.path.join(DATA_DIR, "temple_osm.json"))
nodes = {e["id"]: (e["lat"], e["lon"]) for e in temple_data["elements"] if e["type"] == "node"}
print("\n=== Temple OSM elements ===")
for e in temple_data["elements"]:
    if e["type"] in ("way", "relation") and e.get("tags"):
        pts = [nodes[nid] for nid in e.get("nodes", []) if nid in nodes]
        print(f"  {e['type']} {e['id']}: {e['tags']} ({len(pts)} pts)")

# 2. Full 4x4 km OSM buildings + landuse
osm4x4_path = os.path.join(DATA_DIR, "osm_4x4.json")
if not os.path.exists(osm4x4_path):
    q4 = f"""
[out:json][timeout:60];
(
  way["building"]({S},{W},{N},{E});
  relation["building"]({S},{W},{N},{E});
);
out body;
>;
out skel qt;
"""
    fetch_overpass(q4, osm4x4_path)

# 3. Clean 2014 USGS LiDAR tile over San Diego Temple (un-scaffolded!)
laz_url = "https://rockyweb.usgs.gov/vdelivery/Datasets/Staged/Elevation/LPC/Projects/San_Diego_CA_2014_LiDAR/CA_SanDiegoQL2_2014/LAZ/USGS_LPC_San_Diego_CA_2014_LiDAR_260895.laz"
laz_out = os.path.join(LIDAR_DIR, "USGS_LPC_San_Diego_CA_2014_LiDAR_260895.laz")
if not os.path.exists(laz_out):
    print(f"\nDownloading {laz_url} ...")
    with requests.get(laz_url, stream=True, timeout=120) as r:
        r.raise_for_status()
        with open(laz_out, "wb") as f:
            for chunk in r.iter_content(chunk_size=1024 * 1024):
                if chunk:
                    f.write(chunk)
    print(f"Downloaded {laz_out} ({os.path.getsize(laz_out)/1e6:.1f} MB)")
else:
    print(f"Already exists: {laz_out}")
