#!/usr/bin/env python3
"""Zoomed 0.25m LiDAR analysis of CAL FIRE Air Attack Base retardant tanks & Control Tower."""
import math
from pathlib import Path
import numpy as np
import rasterio
from PIL import Image

DATA_DIR = Path(r"C:\Users\rpcra\.gemini\antigravity\scratch\KRNM_Ramona_Airport\data\lidar")
LAT0, LON0 = 33.0391667, -116.9152500
M_PER_LAT = 110906.0
M_PER_LON = 111320.0 * math.cos(math.radians(LAT0))

pts = np.load(DATA_DIR / "krnm_lidar_points.npz")
lon, lat, z, cls = pts["lon"], pts["lat"], pts["z"], pts["cls"]
dtm = rasterio.open(DATA_DIR / "usgs_3dep_1m_dtm_core.tif")
dtm_arr = dtm.read(1)
inv = ~dtm.transform
cols_f, rows_f = inv * (lon, lat)
rows_i = np.clip(np.round(rows_f).astype(np.int32), 0, dtm.height - 1)
cols_i = np.clip(np.round(cols_f).astype(np.int32), 0, dtm.width - 1)
agl = (z + 0.002) - dtm_arr[rows_i, cols_i]
clean = (cls != 7) & (cls != 18) & (agl > -0.5) & (agl < 30.0)
lon, lat, agl = lon[clean], lat[clean], agl[clean]

def save_zoom(name, lat_min, lat_max, lon_min, lon_max, res=0.25, hmax=12.0):
    m = (lat >= lat_min) & (lat <= lat_max) & (lon >= lon_min) & (lon <= lon_max)
    x = (lon[m] - lon_min) * M_PER_LON
    y = (lat[m] - lat_min) * M_PER_LAT
    h = agl[m]
    W = int(math.ceil((lon_max - lon_min) * M_PER_LON / res))
    H = int(math.ceil((lat_max - lat_min) * M_PER_LAT / res))
    gx = np.clip(np.floor(x / res).astype(int), 0, W - 1)
    gy = np.clip(H - 1 - np.floor(y / res).astype(int), 0, H - 1)
    grid = np.zeros((H, W), dtype=np.float32)
    np.maximum.at(grid, (gy, gx), h.astype(np.float32))
    # Dilate 1px lightly only for empty gaps inside sparse spots? No, keep crisp raw 0.25m points!
    norm = np.clip(grid / hmax, 0.0, 1.0)
    rgb = np.zeros((H, W, 3), dtype=np.uint8)
    rgb[:, :, 0] = (np.clip(norm * 1.8, 0, 1) * 255).astype(np.uint8)
    rgb[:, :, 1] = (np.clip(np.sin(norm * math.pi), 0, 1) * 255).astype(np.uint8)
    rgb[:, :, 2] = (np.clip((1.0 - norm) * 0.5, 0, 1) * 255).astype(np.uint8)
    rgb[grid < 0.8] = [18, 22, 28]
    out = DATA_DIR / f"zoom_{name}.png"
    Image.fromarray(rgb).save(out)
    print(f"Saved {out} ({W}x{H} @ {res}m/px, {int(np.sum(m)):,} pts)")

save_zoom("calfire", 33.03950, 33.04115, -116.91255, -116.91100, res=0.25, hmax=10.0)
save_zoom("tower",   33.04040, 33.04090, -116.91700, -116.91640, res=0.20, hmax=18.0)

# Measure the exact retardant tank pad region (lat 33.03980..33.04045, lon -116.91210..-116.91145)
print("\n=== CAL FIRE RETARDANT TANK PAD MEASUREMENTS ===")
# Tank area 1: vertical cylindrical tanks / horizontal tanks south-east of mix plant (33.03978..33.04010, -116.91198..-116.91150)
boxes = [
    ("Mix Plant (way/904323147)",   33.04011, 33.04035, -116.91193, -116.91170),
    ("West Tank/Shed Area",         33.03994, 33.04008, -116.91196, -116.91182),
    ("SE Horizontal Tanks (Twin)",  33.03978, 33.04008, -116.91172, -116.91150),
    ("Pit 1 Loading Area (N)",      33.04022, 33.04048, -116.91146, -116.91122),
    ("Pit 2 Loading Area (S)",      33.03965, 33.03990, -116.91146, -116.91122),
    ("OV-10/Helo Apron (SW)",       33.03985, 33.04010, -116.91212, -116.91195),
]
for label, la0, la1, lo0, lo1 in boxes:
    m = (lat >= la0) & (lat <= la1) & (lon >= lo0) & (lon <= lo1) & (agl > 1.5)
    if np.any(m):
        hx = (lon[m] - lo0) * M_PER_LON
        hy = (lat[m] - la0) * M_PER_LAT
        print(f"  {label:30s}: {int(np.sum(m)):4d} pts | span={(hx.max()-hx.min()):5.1f}x{(hy.max()-hy.min()):4.1f}m | p50={np.percentile(agl[m],50):4.2f}m p95={np.percentile(agl[m],95):4.2f}m max={agl[m].max():4.2f}m | center=({lat[m].mean():.6f}, {lon[m].mean():.6f})")
    else:
        print(f"  {label:30s}: 0 elevated pts")
