#!/usr/bin/env python3
"""Extract exact architectural measurements and elevation silhouettes of the San Diego California Temple from USGS 3DEP LiDAR."""
import json
import math
import os
import numpy as np
from pyproj import Transformer
from PIL import Image, ImageDraw
from scipy.ndimage import maximum_filter

ROOT = r"C:\Users\rpcra\SanDiego_VFR_Landmarks"
NPZ_PATH = os.path.join(ROOT, "data", "lidar", "temple_lidar_utm.npz")
OSM_PATH = os.path.join(ROOT, "data", "temple_osm.json")
OUT_DIR = r"C:\Users\rpcra\.gemini\antigravity-cli\brain\daa4a84c-625b-495a-852d-5ba0d4316570\scratch\temple_analysis"
os.makedirs(OUT_DIR, exist_ok=True)

TEMPLE_LAT = 32.86637
TEMPLE_LON = -117.22862

d = np.load(NPZ_PATH)
ux, uy, z, cls = d["ux"], d["uy"], d["z"], d["cls"]
print(f"Loaded {len(ux):,} points from {NPZ_PATH} (dataset={d['dataset']})")
print("Z range (m):", float(z.min()), "to", float(z.max()))
u_cls, c_cls = np.unique(cls, return_counts=True)
print("Classifications:", dict(zip(u_cls.tolist(), c_cls.tolist())))

to_utm = Transformer.from_crs("EPSG:4326", "EPSG:32611", always_xy=True)
utm_to_wgs = Transformer.from_crs("EPSG:32611", "EPSG:4326", always_xy=True)
ucx, ucy = to_utm.transform(TEMPLE_LON, TEMPLE_LAT)
e = ux - ucx
n = uy - ucy

# Ground elevation around temple base (class 2 within 50m)
gmask = (cls == 2) & (np.hypot(e, n) < 55.0)
ground_z = float(np.median(z[gmask])) if np.any(gmask) else float(np.percentile(z, 10))
print(f"Ground median elev: {ground_z:.2f} m (min={z[gmask].min():.2f}, p25={np.percentile(z[gmask],25):.2f}, p75={np.percentile(z[gmask],75):.2f}, max={z[gmask].max():.2f})")

agl = z - ground_z

# Grid DSM at 0.5m resolution (-75m .. +75m)
RES = 0.5
HALF = 75.0
W = int(2 * HALF / RES)
grid = np.full((W, W), np.nan, dtype=np.float32)
gi = np.floor((e + HALF) / RES).astype(int)
gj = np.floor((HALF - n) / RES).astype(int)
valid = (gi >= 0) & (gi < W) & (gj >= 0) & (gj < W)
for i_pt, j_pt, h_pt in zip(gi[valid], gj[valid], agl[valid]):
    if np.isnan(grid[j_pt, i_pt]) or h_pt > grid[j_pt, i_pt]:
        grid[j_pt, i_pt] = h_pt
grid_filled = np.nan_to_num(grid, nan=0.0)

# Find local spire peaks (>18m AGL, local max over 2.5m window)
local_max = (grid_filled == maximum_filter(grid_filled, size=5)) & (grid_filled > 18.0)
pj, pi = np.where(local_max)
peaks = []
for jj, ii in zip(pj, pi):
    pe = (ii + 0.5) * RES - HALF
    pn = HALF - (jj + 0.5) * RES
    rm = (np.hypot(e - pe, n - pn) < 1.5) & (agl > 16.0)
    if np.any(rm):
        idx = np.argmax(agl[rm])
        peaks.append((float(agl[rm][idx]), float(e[rm][idx]), float(n[rm][idx])))
peaks.sort(reverse=True)

dedup = []
for p in peaks:
    if all(math.hypot(p[1] - q[1], p[2] - q[2]) > 2.2 for q in dedup):
        dedup.append(p)

print("\n=== Detected Spire Peaks (>18m AGL) ===")
spire_records = []
for idx, (ph, pe, pn) in enumerate(dedup):
    lon_p, lat_p = utm_to_wgs.transform(ucx + pe, ucy + pn)
    print(f"  Spire {idx+1:2d}: AGL={ph:5.2f} m ({ph*3.28084:5.1f} ft) | E={pe:+6.2f} m, N={pn:+6.2f} m | ({lat_p:.6f}, {lon_p:.6f})")
    spire_records.append({"idx": idx+1, "agl_m": round(ph, 2), "agl_ft": round(ph*3.28084, 1), "e_m": round(pe, 2), "n_m": round(pn, 2), "lat": round(lat_p, 7), "lon": round(lon_p, 7)})

# Two tallest spires = West and East main towers
s1, s2 = dedup[0], dedup[1]
west, east = (s1, s2) if s1[1] < s2[1] else (s2, s1)
de = east[1] - west[1]
dn = east[2] - west[2]
dist = math.hypot(de, dn)
az_deg = (math.degrees(math.atan2(de, dn)) + 360.0) % 360.0
mid_e = 0.5 * (west[1] + east[1])
mid_n = 0.5 * (west[2] + east[2])
mid_lon, mid_lat = utm_to_wgs.transform(ucx + mid_e, ucy + mid_n)
print(f"\n=== Main Twin Towers Axis ===")
print(f"  West Tower: AGL={west[0]:.2f}m ({west[0]*3.28084:.1f}ft) at E={west[1]:+.2f}m, N={west[2]:+.2f}m")
print(f"  East Tower: AGL={east[0]:.2f}m ({east[0]*3.28084:.1f}ft) at E={east[1]:+.2f}m, N={east[2]:+.2f}m")
print(f"  Tower center-to-center spacing: {dist:.2f} m ({dist*3.28084:.1f} ft)")
print(f"  West->East azimuth: {az_deg:.2f} deg (true north=0, east=90)")
print(f"  Exact Temple Center: lat={mid_lat:.7f}, lon={mid_lon:.7f} (E={mid_e:+.2f}m, N={mid_n:+.2f}m)")

theta = math.radians(90.0 - az_deg)
c, s = math.cos(theta), math.sin(theta)
lx = (e - mid_e) * c + (n - mid_n) * s
ly = -(e - mid_e) * s + (n - mid_n) * c

bmask = (np.abs(lx) < 42) & (np.abs(ly) < 30) & (agl > 4.0)
print(f"\n=== Temple Building Bounding Box (temple-local frame, >4m AGL) ===")
print(f"  Along W-E axis (lx): {lx[bmask].min():.2f} m to {lx[bmask].max():.2f} m (total length = {lx[bmask].max()-lx[bmask].min():.2f} m)")
print(f"  Along S-N axis (ly): {ly[bmask].min():.2f} m to {ly[bmask].max():.2f} m (total width  = {ly[bmask].max()-ly[bmask].min():.2f} m)")

print("\n=== All Spires in Temple-Local Coordinates (lx along W->E, ly along S->N) ===")
local_spires = []
for ph, pe, pn in dedup:
    slx = (pe - mid_e) * c + (pn - mid_n) * s
    sly = -(pe - mid_e) * s + (pn - mid_n) * c
    print(f"  AGL={ph:5.2f}m ({ph*3.28084:5.1f}ft) | lx={slx:+6.2f}m, ly={sly:+6.2f}m")
    local_spires.append({"agl_m": round(ph, 2), "lx": round(slx, 2), "ly": round(sly, 2)})

# Also inspect OSM footprint way 33647441 in temple-local coordinates!
with open(OSM_PATH, "r", encoding="utf-8") as f:
    osm = json.load(f)
nodes = {el["id"]: (el["lat"], el["lon"]) for el in osm["elements"] if el["type"] == "node"}
osm_local = []
for el in osm["elements"]:
    if el["type"] == "way" and el["id"] == 33647441:
        for nid in el["nodes"]:
            lat_o, lon_o = nodes[nid]
            ox, oy = to_utm.transform(lon_o, lat_o)
            oe, on = ox - ucx, oy - ucy
            olx = (oe - mid_e) * c + (on - mid_n) * s
            oly = -(oe - mid_e) * s + (on - mid_n) * c
            osm_local.append((round(olx, 2), round(oly, 2)))
print(f"\n=== OSM Footprint (way 33647441) in Temple-Local Meters ({len(osm_local)} pts) ===")
olxs = [p[0] for p in osm_local]
olys = [p[1] for p in osm_local]
print(f"  OSM lx range: {min(olxs):.2f} .. {max(olxs):.2f} (len={max(olxs)-min(olxs):.2f}m)")
print(f"  OSM ly range: {min(olys):.2f} .. {max(olys):.2f} (wid={max(olys)-min(olys):.2f}m)")

# Height histogram (1m bins)
hist, edges = np.histogram(agl[bmask], bins=np.arange(0, 62, 1))
print("\n=== Height Histogram (1m bins, building core) ===")
for h0, cnt in zip(edges[:-1], hist):
    if cnt >= 10:
        bar = "#" * min(40, int(cnt / 50))
        print(f"  {int(h0):2d}-{int(h0)+1:2d}m: {cnt:5d} {bar}")

# 1. Top-down PNG (zoomed to -50..+50m around temple center in local frame!)
TW = 400  # 0.25m per pixel -> 100m x 100m
tgrid = np.full((TW, TW), np.nan, dtype=np.float32)
tgi = np.floor((lx + 50.0) / 0.25).astype(int)
tgj = np.floor((50.0 - ly) / 0.25).astype(int)
tv = (tgi >= 0) & (tgi < TW) & (tgj >= 0) & (tgj < TW)
for i_pt, j_pt, h_pt in zip(tgi[tv], tgj[tv], agl[tv]):
    if np.isnan(tgrid[j_pt, i_pt]) or h_pt > tgrid[j_pt, i_pt]:
        tgrid[j_pt, i_pt] = h_pt

img_top = Image.new("RGB", (TW, TW), (15, 20, 28))
px = img_top.load()
for jj in range(TW):
    for ii in range(TW):
        h = tgrid[jj, ii]
        if not np.isnan(h) and h > 0.5:
            t = min(1.0, max(0.0, h / 55.0))
            r = int(35 + 220 * t)
            g = int(75 + 180 * (t ** 0.7))
            b = int(125 + 130 * (t ** 1.3))
            px[ii, jj] = (min(255, r), min(255, g), min(255, b))
img_top = img_top.resize((TW * 2, TW * 2), Image.NEAREST)
draw = ImageDraw.Draw(img_top)
# Overlay OSM polygon in bright green
if osm_local:
    poly_px = [((p[0] + 50.0) / 0.25 * 2, (50.0 - p[1]) / 0.25 * 2) for p in osm_local]
    draw.line(poly_px, fill=(60, 255, 100), width=2)
for sp in local_spires:
    xi = int((sp["lx"] + 50.0) / 0.25 * 2)
    yi = int((50.0 - sp["ly"]) / 0.25 * 2)
    draw.ellipse((xi - 5, yi - 5, xi + 5, yi + 5), outline=(255, 60, 60), width=2)
    draw.text((xi + 7, yi - 6), f"{sp['agl_m']:.1f}m", fill=(255, 240, 80))
top_path = os.path.join(OUT_DIR, "temple_lidar_topdown.png")
img_top.save(top_path)

# 2. Side & End Profile PNG
PW, PH = 960, 480
img_prof = Image.new("RGB", (PW, PH), (16, 20, 28))
d2 = ImageDraw.Draw(img_prof)
d2.text((15, 10), "West -> East Profile (lx vs AGL m)", fill=(220, 230, 255))
for hgrid in range(0, 60, 5):
    py = int(PH - 30 - (hgrid + 2) / 62.0 * (PH - 60))
    col = (55, 65, 80) if hgrid % 10 == 0 else (30, 36, 46)
    d2.line((10, py, 470, py), fill=col)
    if hgrid % 10 == 0:
        d2.text((12, py - 12), f"{hgrid}m", fill=(140, 165, 195))
pmask = (np.abs(lx) < 42) & (np.abs(ly) < 28) & (agl > -2)
for xl, zl in zip(lx[pmask], agl[pmask]):
    pxi = int(240 + xl * 5.2)
    pyi = int(PH - 30 - (zl + 2) / 62.0 * (PH - 60))
    if 10 <= pxi < 470 and 25 <= pyi < PH - 20:
        cval = int(min(255, 90 + zl * 3.0))
        img_prof.putpixel((pxi, pyi), (cval, cval, 255))

d2.text((500, 10), "South -> North Profile (ly vs AGL m)", fill=(220, 230, 255))
for hgrid in range(0, 60, 5):
    py = int(PH - 30 - (hgrid + 2) / 62.0 * (PH - 60))
    col = (55, 65, 80) if hgrid % 10 == 0 else (30, 36, 46)
    d2.line((490, py, 950, py), fill=col)
    if hgrid % 10 == 0:
        d2.text((492, py - 12), f"{hgrid}m", fill=(140, 165, 195))
for yl, zl in zip(ly[pmask], agl[pmask]):
    pxi = int(720 + yl * 5.2)
    pyi = int(PH - 30 - (zl + 2) / 62.0 * (PH - 60))
    if 490 <= pxi < 950 and 25 <= pyi < PH - 20:
        cval = int(min(255, 90 + zl * 3.0))
        img_prof.putpixel((pxi, pyi), (cval, 255, cval))

prof_path = os.path.join(OUT_DIR, "temple_lidar_profile.png")
img_prof.save(prof_path)

summary = {
    "center_lat": round(mid_lat, 7),
    "center_lon": round(mid_lon, 7),
    "ground_z_m": round(ground_z, 2),
    "west_to_east_azimuth_deg": round(az_deg, 2),
    "tower_spacing_m": round(dist, 2),
    "length_we_m": round(float(lx[bmask].max() - lx[bmask].min()), 2),
    "width_sn_m": round(float(ly[bmask].max() - ly[bmask].min()), 2),
    "spires_world": spire_records,
    "spires_local": local_spires,
    "osm_local_polygon": osm_local,
}
with open(os.path.join(OUT_DIR, "temple_measurements.json"), "w", encoding="utf-8") as f:
    json.dump(summary, f, indent=2)
print(f"\nSaved {top_path}, {prof_path}, and temple_measurements.json")
