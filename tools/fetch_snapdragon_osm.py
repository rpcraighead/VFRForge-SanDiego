#!/usr/bin/env python3
"""Fetch exact OSM footprint and orientation of Snapdragon Stadium (Mission Valley, San Diego)."""
import json
import math
import os
import requests
from pyproj import Transformer

OUT_DIR = r"C:\Users\rpcra\SanDiego_VFR_Landmarks\data"
os.makedirs(OUT_DIR, exist_ok=True)
HEADERS = {"User-Agent": "SanDiegoVFRLandmarks/0.1 (Apache-2.0)", "Accept": "application/json"}

q = """
[out:json][timeout:30];
(
  way["leisure"="stadium"](32.7815,-117.1260,32.7870,-117.1200);
  way["building"](32.7825,-117.1250,32.7862,-117.1205);
  way["leisure"="pitch"](32.7825,-117.1250,32.7862,-117.1205);
  relation["leisure"="stadium"](32.7815,-117.1260,32.7870,-117.1200);
);
out body;
>;
out skel qt;
"""

for url in [
    "https://overpass.private.coffee/api/interpreter",
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
    "https://overpass-api.de/api/interpreter",
]:
    try:
        r = requests.post(url, data={"data": q}, headers=HEADERS, timeout=30)
        if r.ok:
            data = r.json()
            out_path = os.path.join(OUT_DIR, "snapdragon_osm.json")
            with open(out_path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
            nodes = {e["id"]: (e["lat"], e["lon"]) for e in data["elements"] if e["type"] == "node"}
            to_utm = Transformer.from_crs("EPSG:4326", "EPSG:32611", always_xy=True)
            print(f"Fetched from {url}: {len(data['elements'])} elements")
            for e in data["elements"]:
                if e["type"] == "way" and e.get("tags"):
                    pts = [nodes[nid] for nid in e.get("nodes", []) if nid in nodes]
                    if not pts:
                        continue
                    lats = [p[0] for p in pts]
                    lons = [p[1] for p in pts]
                    ux, uy = to_utm.transform(lons, lats)
                    dx = max(ux) - min(ux)
                    dy = max(uy) - min(uy)
                    print(f"  way {e['id']}: {e['tags']} | center=({sum(lats)/len(lats):.6f}, {sum(lons)/len(lons):.6f}) | span_E={dx:.1f}m, span_N={dy:.1f}m | pts={len(pts)}")
            break
    except Exception as exc:
        print(f"Failed {url}: {exc}")
