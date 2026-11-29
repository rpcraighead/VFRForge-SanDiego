#!/usr/bin/env python3
"""Discover public-domain USGS 3DEP LiDAR/DEM datasets and OSM footprint for the 4x4 km UTC/Temple slice."""
import json
import requests

BBOX = (-117.2500, 32.8484, -117.2072, 32.8844)  # W, S, E, N (~4x4 km centered on San Diego Temple)
TEMPLE_BBOX = (-117.2300, 32.8650, -117.2270, 32.8680)

def query_tnm(dataset, bbox, max_items=200):
    url = "https://tnmaccess.nationalmap.gov/api/v1/products"
    params = {
        "datasets": dataset,
        "bbox": ",".join(str(x) for x in bbox),
        "max": max_items,
        "outputFormat": "JSON",
    }
    r = requests.get(url, params=params, timeout=30)
    r.raise_for_status()
    return r.json()

print("=== 1. USGS LPC Projects covering 4x4 km box ===")
lpc = query_tnm("Lidar Point Cloud (LPC)", BBOX, max_items=200)
projects = {}
for it in lpc.get("items", []):
    title = it.get("title", "")
    # extract project token
    parts = title.split()
    proj = parts[4] if len(parts) > 4 else title
    if proj not in projects:
        projects[proj] = {"count": 0, "pub": it.get("publicationDate"), "total_mb": 0.0, "sample": it.get("downloadURL")}
    projects[proj]["count"] += 1
    projects[proj]["total_mb"] += (it.get("sizeInBytes") or 0) / 1e6
for k, v in sorted(projects.items()):
    print(f"  {k}: {v['count']} tiles, {v['total_mb']:.1f} MB total, pub={v['pub']}, sample={v['sample']}")

print("\n=== 2. USGS LPC Tiles directly over San Diego Temple ===")
lpc_t = query_tnm("Lidar Point Cloud (LPC)", TEMPLE_BBOX, max_items=20)
for it in lpc_t.get("items", []):
    print(f"  {it.get('title')} | {it.get('publicationDate')} | {(it.get('sizeInBytes') or 0)/1e6:.1f} MB | {it.get('downloadURL')}")

print("\n=== 3. USGS 1-meter DEM covering 4x4 km box ===")
dem1 = query_tnm("Digital Elevation Model (DEM) 1 meter", BBOX, max_items=20)
for it in dem1.get("items", []):
    print(f"  {it.get('title')} | {it.get('publicationDate')} | {(it.get('sizeInBytes') or 0)/1e6:.1f} MB | {it.get('downloadURL')}")

print("\n=== 4. OSM Building Footprint of San Diego California Temple ===")
overpass_q = f"""
[out:json][timeout:25];
(
  way["building"]({TEMPLE_BBOX[1]},{TEMPLE_BBOX[0]},{TEMPLE_BBOX[3]},{TEMPLE_BBOX[2]});
  relation["building"]({TEMPLE_BBOX[1]},{TEMPLE_BBOX[0]},{TEMPLE_BBOX[3]},{TEMPLE_BBOX[2]});
);
out body;
>;
out skel qt;
"""
r = requests.post("https://overpass-api.de/api/interpreter", data={"data": overpass_q}, timeout=30)
print("Overpass status:", r.status_code)
if r.ok:
    data = r.json()
    with open(r"C:\Users\rpcra\SanDiego_VFR_Landmarks\tools\temple_osm.json", "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    nodes = {e["id"]: (e["lat"], e["lon"]) for e in data["elements"] if e["type"] == "node"}
    for e in data["elements"]:
        if e["type"] in ("way", "relation") and e.get("tags"):
            pts = [nodes[nid] for nid in e.get("nodes", []) if nid in nodes]
            print(f"  {e['type']} {e['id']}: tags={e['tags']} | {len(pts)} pts")
