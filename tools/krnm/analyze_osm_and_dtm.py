#!/usr/bin/env python3
"""Analyze OSM footprints and USGS 3DEP DTM over KRNM (3x3 km)."""
import json
import math
from pathlib import Path
import numpy as np
import rasterio
from pyproj import Transformer

DATA_DIR = Path(r"C:\Users\rpcra\.gemini\antigravity\scratch\KRNM_Ramona_Airport\data\lidar")

osm = json.loads((DATA_DIR / "osm_krnm_3km.json").read_text(encoding="utf-8"))
nodes = {el["id"]: (el["lat"], el["lon"]) for el in osm["elements"] if el["type"] == "node"}

# Local ENU projection centered on KRNM datum
LAT0, LON0 = 33.0391667, -116.9152500
M_PER_LAT = 110906.0
M_PER_LON = 111320.0 * math.cos(math.radians(LAT0))

def to_enu(lat, lon):
    return (lon - LON0) * M_PER_LON, (lat - LAT0) * M_PER_LAT

def poly_stats(coords):
    pts = np.array([to_enu(lat, lon) for lat, lon in coords])
    if len(pts) > 2 and np.allclose(pts[0], pts[-1]):
        pts = pts[:-1]
    if len(pts) < 3:
        return None
    # Shoelace area
    x, y = pts[:, 0], pts[:, 1]
    area = 0.5 * abs(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))
    # Longest edge azimuth (true heading 0=N, 90=E)
    edges = np.roll(pts, -1, axis=0) - pts
    lens = np.hypot(edges[:, 0], edges[:, 1])
    best = int(np.argmax(lens))
    dx, dy = edges[best]
    az = (math.degrees(math.atan2(dx, dy)) + 360.0) % 180.0
    # Oriented bounding box along longest edge
    rad = math.radians(az)
    ux, uy = math.sin(rad), math.cos(rad)  # along az
    vx, vy = math.cos(rad), -math.sin(rad)  # perpendicular
    u = pts[:, 0] * ux + pts[:, 1] * uy
    v = pts[:, 0] * vx + pts[:, 1] * vy
    length = float(u.max() - u.min())
    width = float(v.max() - v.min())
    cx = float(pts[:, 0].mean())
    cy = float(pts[:, 1].mean())
    clat = LAT0 + cy / M_PER_LAT
    clon = LON0 + cx / M_PER_LON
    return {
        "lat": clat, "lon": clon,
        "area_m2": float(area),
        "len_m": length, "wid_m": width,
        "az_deg": az,
        "n_pts": len(pts),
    }

# Open 1m core DTM to get exact ground elevation at each footprint
dtm_core = rasterio.open(DATA_DIR / "usgs_3dep_1m_dtm_core.tif")
dtm_3km = rasterio.open(DATA_DIR / "usgs_3dep_3m_dtm_3km.tif")

def sample_dtm(ds, lat, lon):
    try:
        r, c = ds.index(lon, lat)
        if 0 <= r < ds.height and 0 <= c < ds.width:
            val = float(ds.read(1)[r, c])
            if np.isfinite(val) and val > -500:
                return val
    except Exception:
        pass
    return None

print("=== OSM BUILDINGS / MAN_MADE / AEROWAY IN AIRPORT CORE ===")
blds = []
for el in osm["elements"]:
    tags = el.get("tags", {})
    if not tags:
        continue
    if el["type"] == "way" and ("building" in tags or "man_made" in tags or tags.get("aeroway") in ("hangar", "terminal", "tower")):
        coords = [nodes[nid] for nid in el.get("nodes", []) if nid in nodes]
        st = poly_stats(coords)
        if not st:
            continue
        # Airport core filter
        if 33.0345 <= st["lat"] <= 33.0435 and -116.9245 <= st["lon"] <= -116.9055:
            z_gnd = sample_dtm(dtm_core, st["lat"], st["lon"])
            st["z_gnd_m"] = z_gnd
            st["id"] = el["id"]
            st["tags"] = tags
            blds.append(st)
    elif el["type"] == "node" and ("aeroway" in tags or "man_made" in tags or tags.get("natural") == "peak"):
        lat, lon = el["lat"], el["lon"]
        z = sample_dtm(dtm_3km, lat, lon)
        print(f"  NODE id={el['id']} lat={lat:.6f} lon={lon:.6f} z={z} tags={tags}")

blds.sort(key=lambda b: b["lon"])
print(f"\nFound {len(blds)} OSM buildings/structures in airport core:")
for b in blds:
    z_str = f"{b['z_gnd_m']:.2f}m" if b["z_gnd_m"] is not None else "N/A"
    print(f"  way/{b['id']:10d} lat={b['lat']:.6f} lon={b['lon']:.6f} {b['len_m']:5.1f}x{b['wid_m']:4.1f}m area={b['area_m2']:6.0f}m2 az={b['az_deg']:5.1f} gnd={z_str} tags={b['tags']}")

# Also summarize 3x3 km DTM terrain obstacles (high points around airport)
arr3 = dtm_3km.read(1)
valid = np.where((arr3 > -500) & np.isfinite(arr3), arr3, np.nan)
rwy_gnd = sample_dtm(dtm_core, LAT0, LON0)
print(f"\n=== 3x3 KM VALLEY TERRAIN SUMMARY (Airport Datum Ground = {rwy_gnd:.2f} m / {rwy_gnd*3.28084:.1f} ft MSL) ===")
print(f"  Min elev in 3x3 km: {np.nanmin(valid):.1f} m ({np.nanmin(valid)*3.28084:.0f} ft)")
print(f"  Max elev in 3x3 km: {np.nanmax(valid):.1f} m ({np.nanmax(valid)*3.28084:.0f} ft)")

# Divide 3x3 km into 8 compass sectors > 400m from airport center to find highest surrounding valley hills
rows, cols = np.indices(valid.shape)
xs, ys = rasterio.transform.xy(dtm_3km.transform, rows, cols)
lons_g = np.array(xs).reshape(valid.shape)
lats_g = np.array(ys).reshape(valid.shape)
ex = (lons_g - LON0) * M_PER_LON
ey = (lats_g - LAT0) * M_PER_LAT
dist = np.hypot(ex, ey)
brg = (np.degrees(np.arctan2(ex, ey)) + 360.0) % 360.0
sectors = [("N", 337.5, 22.5), ("NE", 22.5, 67.5), ("E", 67.5, 112.5), ("SE", 112.5, 157.5),
           ("S", 157.5, 202.5), ("SW", 202.5, 247.5), ("W", 247.5, 292.5), ("NW", 292.5, 337.5)]
for name, a0, a1 in sectors:
    if a0 > a1:
        m = (dist > 450) & ((brg >= a0) | (brg < a1)) & np.isfinite(valid)
    else:
        m = (dist > 450) & (brg >= a0) & (brg < a1) & np.isfinite(valid)
    if np.any(m):
        idx = np.nanargmax(np.where(m, valid, -1e9))
        rr, cc = np.unravel_index(idx, valid.shape)
        zmax = float(valid[rr, cc])
        agl = zmax - rwy_gnd
        print(f"  Sector {name:2s}: peak {zmax:6.1f} m MSL (+{agl:5.1f} m / +{agl*3.28084:4.0f} ft above field) at lat={lats_g[rr,cc]:.5f}, lon={lons_g[rr,cc]:.5f}, dist={dist[rr,cc]:.0f} m, brg={brg[rr,cc]:.0f} deg")

(DATA_DIR / "osm_core_buildings.json").write_text(json.dumps(blds, indent=2), encoding="utf-8")
