#!/usr/bin/env python3
"""Inspect X-Plane 12 Gateway DSF objects and facades inside the KRNM bounding box."""
import json
from pathlib import Path

TXT = Path(r"C:\Users\rpcra\.gemini\antigravity\scratch\KRNM_Ramona_Airport\data\lidar\gw_+33-117.dsf.txt")
OUT = Path(r"C:\Users\rpcra\.gemini\antigravity\scratch\KRNM_Ramona_Airport\data\lidar\gateway_krnm_inventory.json")

LAT_MIN, LAT_MAX = 33.0355, 33.0445
LON_MIN, LON_MAX = -116.9250, -116.9060

obj_defs, poly_defs = [], []
objs, polys = [], []
cur_poly = None

with TXT.open("r", encoding="utf-8", errors="ignore") as f:
    for line in f:
        s = line.strip()
        if s.startswith("OBJECT_DEF "):
            obj_defs.append(s[11:])
        elif s.startswith("POLYGON_DEF "):
            poly_defs.append(s[12:])
        elif s.startswith("OBJECT "):
            parts = s.split()
            idx, lon, lat, hdg = int(parts[1]), float(parts[2]), float(parts[3]), float(parts[4])
            if LAT_MIN <= lat <= LAT_MAX and LON_MIN <= lon <= LON_MAX:
                objs.append({"def": obj_defs[idx], "lat": lat, "lon": lon, "hdg": hdg})
        elif s.startswith("BEGIN_POLYGON "):
            parts = s.split()
            cur_poly = {"def": poly_defs[int(parts[1])], "param": parts[2], "pts": []}
        elif s.startswith("POLYGON_POINT ") and cur_poly is not None:
            parts = s.split()
            cur_poly["pts"].append([float(parts[2]), float(parts[1])])  # [lat, lon]
        elif s.startswith("END_POLYGON") and cur_poly is not None:
            if cur_poly["pts"]:
                lats = [p[0] for p in cur_poly["pts"]]
                lons = [p[1] for p in cur_poly["pts"]]
                if max(lats) >= LAT_MIN and min(lats) <= LAT_MAX and max(lons) >= LON_MIN and min(lons) <= LON_MAX:
                    cur_poly["bbox"] = [min(lats), min(lons), max(lats), max(lons)]
                    polys.append(cur_poly)
            cur_poly = None

OUT.write_text(json.dumps({"objects": objs, "polygons": polys}, indent=2), encoding="utf-8")

print(f"Total Gateway OBJECTs in KRNM box: {len(objs)}")
for o in objs:
    d = o["def"].lower()
    if any(k in d for k in ["tower", "hangar", "building", "term", "tank", "depot", "office", "house", "shed", "beacon", "fuel", "fbo", "fire", "util", "struct", "warehouse", "shelter", "water"]):
        print(f"  OBJ lat={o['lat']:.6f} lon={o['lon']:.6f} hdg={o['hdg']:.1f}  {o['def']}")

print(f"\nTotal Gateway POLYGONs/FACADEs in KRNM box: {len(polys)}")
for p in polys:
    if p["def"].lower().endswith(".fac"):
        b = p["bbox"]
        print(f"  FAC lat=[{b[0]:.6f},{b[2]:.6f}] lon=[{b[1]:.6f},{b[3]:.6f}] n={len(p['pts'])} param={p['param']}  {p['def']}")
