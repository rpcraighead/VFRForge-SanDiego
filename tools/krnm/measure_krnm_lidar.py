#!/usr/bin/env python3
"""
Analyze 3.37M USGS 3DEP 1m LiDAR points over Ramona Airport (KRNM).
Computes exact AGL heights, roof profiles, tower vertical profile, and detects
unmapped elevated structures (e.g., CAL FIRE Phos-Chek retardant tanks & canopies).
Apache-2.0 License.
"""
import json
import math
from pathlib import Path
import numpy as np
import rasterio
from PIL import Image
from shapely.geometry import Polygon, Point
from shapely.prepared import prep

DATA_DIR = Path(r"C:\Users\rpcra\.gemini\antigravity\scratch\KRNM_Ramona_Airport\data\lidar")

LAT0, LON0 = 33.0391667, -116.9152500
M_PER_LAT = 110906.0
M_PER_LON = 111320.0 * math.cos(math.radians(LAT0))

pts = np.load(DATA_DIR / "krnm_lidar_points.npz")
lon = pts["lon"]
lat = pts["lat"]
z = pts["z"]
cls = pts["cls"]

print(f"Loaded {len(lon):,} LiDAR points. Classes present:")
ucls, ucnt = np.unique(cls, return_counts=True)
for c, n in zip(ucls, ucnt):
    print(f"  class {int(c):2d}: {int(n):9,d} pts")

# Check vertical datum offset between LiDAR ground (class 2) and 3DEP 1m DTM
dtm = rasterio.open(DATA_DIR / "usgs_3dep_1m_dtm_core.tif")
dtm_arr = dtm.read(1)

# Sample DTM at all points via affine inverse
inv = ~dtm.transform
cols_f, rows_f = inv * (lon, lat)
rows_i = np.clip(np.round(rows_f).astype(np.int32), 0, dtm.height - 1)
cols_i = np.clip(np.round(cols_f).astype(np.int32), 0, dtm.width - 1)
z_dtm = dtm_arr[rows_i, cols_i]

gnd_mask = (cls == 2) & np.isfinite(z_dtm) & (z_dtm > 300)
offset = float(np.median(z[gnd_mask] - z_dtm[gnd_mask]))
print(f"\nLiDAR class-2 vs 3DEP 1m DTM median vertical offset: {offset:+.3f} m (std={np.std(z[gnd_mask]-z_dtm[gnd_mask]):.3f} m)")
# Align LiDAR z to NAVD88 DTM datum by subtracting median offset, then AGL = (z - offset) - z_dtm
# Even better: also compute local class-2 ground median for each building!
agl = (z - offset) - z_dtm

# Filter noise points (class 7/18 or extreme agl)
clean = (cls != 7) & (cls != 18) & (agl > -1.0) & (agl < 45.0)
lon_c, lat_c, z_c, agl_c, cls_c = lon[clean], lat[clean], z[clean], agl[clean], cls[clean]

# Load OSM buildings
osm = json.loads((DATA_DIR / "osm_krnm_3km.json").read_text(encoding="utf-8"))
nodes = {el["id"]: (el["lat"], el["lon"]) for el in osm["elements"] if el["type"] == "node"}

def poly_geom_and_stats(coords):
    pts_enu = np.array([((lo - LON0) * M_PER_LON, (la - LAT0) * M_PER_LAT) for la, lo in coords])
    if len(pts_enu) > 2 and np.allclose(pts_enu[0], pts_enu[-1]):
        pts_enu = pts_enu[:-1]
    if len(pts_enu) < 3:
        return None
    poly = Polygon([(lo, la) for la, lo in coords])
    if not poly.is_valid:
        poly = poly.buffer(0)
    edges = np.roll(pts_enu, -1, axis=0) - pts_enu
    lens = np.hypot(edges[:, 0], edges[:, 1])
    best = int(np.argmax(lens))
    dx, dy = edges[best]
    az = (math.degrees(math.atan2(dx, dy)) + 360.0) % 180.0
    rad = math.radians(az)
    ux, uy = math.sin(rad), math.cos(rad)
    vx, vy = math.cos(rad), -math.sin(rad)
    u = pts_enu[:, 0] * ux + pts_enu[:, 1] * uy
    v = pts_enu[:, 0] * vx + pts_enu[:, 1] * vy
    cx, cy = float(pts_enu[:, 0].mean()), float(pts_enu[:, 1].mean())
    return {
        "poly": poly,
        "lat": LAT0 + cy / M_PER_LAT,
        "lon": LON0 + cx / M_PER_LON,
        "len_m": float(u.max() - u.min()),
        "wid_m": float(v.max() - v.min()),
        "az_deg": float(az),
        "area_m2": float(0.5 * abs(np.dot(pts_enu[:, 0], np.roll(pts_enu[:, 1], -1)) - np.dot(pts_enu[:, 1], np.roll(pts_enu[:, 0], -1)))),
    }

measured = []
print("\n=== EXACT 1m USGS 3DEP LiDAR MEASUREMENTS FOR ALL OSM BUILDINGS ===")
print(f"{'OSM Way':>10s} {'Lat':>9s} {'Lon':>11s} {'LxW (m)':>11s} {'Az':>5s} {'Gnd(m)':>7s} {'Eave/p50':>8s} {'Roof/p95':>8s} {'Peak/p99':>8s} {'Max':>6s} {'Pts':>6s}  Label")
for el in osm["elements"]:
    tags = el.get("tags", {})
    if el["type"] != "way" or not ("building" in tags or tags.get("aeroway") in ("hangar", "tower", "terminal")):
        continue
    coords = [nodes[nid] for nid in el.get("nodes", []) if nid in nodes]
    st = poly_geom_and_stats(coords)
    if not st:
        continue
    if not (33.0358 <= st["lat"] <= 33.0418 and -116.9178 <= st["lon"] <= -116.9065):
        continue
    minx, miny, maxx, maxy = st["poly"].bounds
    # Fast bbox prefilter
    m = (lon_c >= minx) & (lon_c <= maxx) & (lat_c >= miny) & (lat_c <= maxy)
    idx = np.where(m)[0]
    p_prep = prep(st["poly"])
    inside = [i for i in idx if p_prep.contains(Point(lon_c[i], lat_c[i]))]
    if not inside:
        continue
    in_agl = agl_c[inside]
    in_cls = cls_c[inside]
    # Above-ground structure points (> 1.8m AGL)
    hi = in_agl[in_agl > 1.8]
    # Local ground points within +/-15m buffer
    buf = (np.abs(lon_c - st["lon"]) < 0.00025) & (np.abs(lat_c - st["lat"]) < 0.00025) & (cls_c == 2)
    z_gnd_lidar = float(np.median(z_c[buf]) - offset) if np.any(buf) else float(np.median(z_dtm[rows_i[inside], cols_i[inside]]))
    if len(hi) >= 10:
        p25, p50, p75, p95, p99, zmax = [float(x) for x in np.percentile(hi, [25, 50, 75, 95, 99, 100])]
    else:
        p25 = p50 = p75 = p95 = p99 = zmax = 0.0
    label = tags.get("name") or tags.get("ref") or tags.get("building") or ""
    rec = {
        "way_id": el["id"],
        "lat": round(st["lat"], 6),
        "lon": round(st["lon"], 6),
        "len_m": round(st["len_m"], 2),
        "wid_m": round(st["wid_m"], 2),
        "area_m2": round(st["area_m2"], 1),
        "az_deg": round(st["az_deg"], 2),
        "gnd_m": round(z_gnd_lidar, 2),
        "agl_p25": round(p25, 2),
        "agl_p50": round(p50, 2),
        "agl_p75": round(p75, 2),
        "agl_p95": round(p95, 2),
        "agl_p99": round(p99, 2),
        "agl_max": round(zmax, 2),
        "n_pts_hi": int(len(hi)),
        "tags": tags,
        "polygon_latlon": [[round(la, 6), round(lo, 6)] for la, lo in coords],
    }
    measured.append(rec)

measured.sort(key=lambda r: r["lon"])
for r in measured:
    lbl = r["tags"].get("name") or (f"ref={r['tags']['ref']}" if "ref" in r["tags"] else r["tags"].get("building", ""))
    print(f"{r['way_id']:10d} {r['lat']:9.6f} {r['lon']:11.6f} {r['len_m']:5.1f}x{r['wid_m']:4.1f}m {r['az_deg']:5.1f} {r['gnd_m']:7.2f} {r['agl_p50']:8.2f} {r['agl_p95']:8.2f} {r['agl_p99']:8.2f} {r['agl_max']:6.2f} {r['n_pts_hi']:6d}  {lbl}")

# Detailed vertical slice analysis for the Control Tower (way/918506505) within 15m radius
print("\n=== CONTROL TOWER (33.040650, -116.916700) VERTICAL LIDAR PROFILE ===")
t_m = (np.hypot((lon_c - (-116.916700)) * M_PER_LON, (lat_c - 33.040650) * M_PER_LAT) < 16.0) & (agl_c > 1.0)
t_agl = agl_c[t_m]
t_x = (lon_c[t_m] - (-116.916700)) * M_PER_LON
t_y = (lat_c[t_m] - 33.040650) * M_PER_LAT
bins = np.arange(1.0, 26.0, 1.0)
hist, edges = np.histogram(t_agl, bins=bins)
for b0, b1, cnt in zip(edges[:-1], edges[1:], hist):
    if cnt > 0:
        sl = (t_agl >= b0) & (t_agl < b1)
        span_x = float(t_x[sl].max() - t_x[sl].min())
        span_y = float(t_y[sl].max() - t_y[sl].min())
        print(f"  AGL {b0:4.1f}-{b1:4.1f} m: {cnt:5d} pts | XY span = {span_x:5.1f} x {span_y:5.1f} m | bar={'#' * min(40, cnt // 8)}")
print(f"  Tower max AGL = {t_agl.max():.2f} m ({t_agl.max()*3.28084:.1f} ft), p99 = {np.percentile(t_agl, 99):.2f} m, p98 = {np.percentile(t_agl, 98):.2f} m")

# Scan CAL FIRE / USFS Air Attack Base area (both north-central -116.9125..-116.9110 and west -116.9160..-116.9140 and south -116.9108..-116.9088)
# Build a 1.0m nDSM raster across the entire airport core to visually inspect EVERY structure including retardant tanks!
x_enu = (lon_c - LON0) * M_PER_LON
y_enu = (lat_c - LAT0) * M_PER_LAT
XMIN, XMAX = -250.0, 820.0   # covers tower (-135m) to east hangars (+760m)
YMIN, YMAX = -380.0, 260.0   # covers south hangars (-320m) to north ramp (+220m)
RES = 0.5
W = int((XMAX - XMIN) / RES)
H = int((YMAX - YMIN) / RES)
gx = np.floor((x_enu - XMIN) / RES).astype(np.int32)
gy = np.floor((YMAX - y_enu) / RES).astype(np.int32)
in_g = (gx >= 0) & (gx < W) & (gy >= 0) & (gy < H)
ndsm = np.full((H, W), 0.0, dtype=np.float32)
np.maximum.at(ndsm, (gy[in_g], gx[in_g]), agl_c[in_g].astype(np.float32))

# Save colorized nDSM preview PNG (0..22m -> dark blue to yellow/red)
norm = np.clip(ndsm / 20.0, 0.0, 1.0)
rgb = np.zeros((H, W, 3), dtype=np.uint8)
rgb[:, :, 0] = np.clip(norm * 2.0, 0, 1) * 255
rgb[:, :, 1] = np.clip(np.sin(norm * math.pi), 0, 1) * 255
rgb[:, :, 2] = np.clip((1.0 - norm) * 0.4, 0, 1) * 255
rgb[ndsm < 1.5] = [20, 24, 30]
Image.fromarray(rgb).save(DATA_DIR / "krnm_lidar_ndsm_05m.png")
print(f"\nSaved 0.5m nDSM map ({W}x{H}) -> {DATA_DIR / 'krnm_lidar_ndsm_05m.png'}")

# Detect elevated tank/canopy structures in the CAL FIRE retardant loading zone (around lon -116.9125..-116.9105, lat 33.0394..33.0412)
print("\n=== CAL FIRE / RETARDANT TANK ZONE SCAN (lat 33.0393..33.0412, lon -116.9128..-116.9102) ===")
cf_m = (lat_c >= 33.0393) & (lat_c <= 33.0412) & (lon_c >= -116.9128) & (lon_c <= -116.9102) & (agl_c > 2.0)
print(f"  Elevated points (>2m AGL) in CAL FIRE zone: {int(np.sum(cf_m)):,d}, max AGL = {agl_c[cf_m].max():.2f} m")
# Check specific sub-boxes for retardant tanks & pits
# Grid 10m cells with elevated points
cf_lat, cf_lon, cf_agl = lat_c[cf_m], lon_c[cf_m], agl_c[cf_m]
# Look for clusters south of Fire Station (lat 33.0394..33.0405, lon -116.9124..-116.9105)
sub_m = (cf_lat >= 33.0394) & (cf_lat <= 33.0405) & (cf_lon >= -116.9124) & (cf_lon <= -116.9105)
if np.any(sub_m):
    # Bin into 5m x 5m grid to locate individual tanks/sheds
    sx = np.floor((cf_lon[sub_m] - (-116.9124)) * M_PER_LON / 5.0).astype(int)
    sy = np.floor((cf_lat[sub_m] - 33.0394) * M_PER_LAT / 5.0).astype(int)
    cells = {}
    for x0, y0, h0, la0, lo0 in zip(sx, sy, cf_agl[sub_m], cf_lat[sub_m], cf_lon[sub_m]):
        cells.setdefault((x0, y0), []).append((h0, la0, lo0))
    print(f"  Found {len(cells)} occupied 5x5m cells in retardant/south-of-base apron (showing cells with >=20 pts & p95 > 2.5m):")
    for (x0, y0), vals in sorted(cells.items()):
        hs = [v[0] for v in vals]
        if len(hs) >= 20 and np.percentile(hs, 95) > 2.5:
            mla = float(np.mean([v[1] for v in vals]))
            mlo = float(np.mean([v[2] for v in vals]))
            print(f"    cell({x0:2d},{y0:2d}) lat={mla:.6f} lon={mlo:.6f} pts={len(hs):4d} p50={np.percentile(hs,50):4.2f}m p95={np.percentile(hs,95):4.2f}m max={max(hs):4.2f}m")

(DATA_DIR / "krnm_lidar_measurements.json").write_text(json.dumps(measured, indent=2), encoding="utf-8")
print(f"\nSaved full LiDAR building measurements -> {DATA_DIR / 'krnm_lidar_measurements.json'}")
