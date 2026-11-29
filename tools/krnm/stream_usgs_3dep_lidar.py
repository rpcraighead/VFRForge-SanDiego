#!/usr/bin/env python3
"""
Stream public-domain USGS 3DEP 1m LiDAR (CA_SanDiego_2015_C17_1 EPT on AWS S3)
over KRNM airport structures, build a 0.5 m nDSM (DSM - DTM), and measure exact
heights, footprints, and true azimuths of all KRNM hero structures.
Apache-2.0 License.
"""
import json
import math
import sys
from pathlib import Path
import numpy as np
import requests
from pyproj import Transformer
from shapely.geometry import Polygon, Point

PYLIBS = Path(r"C:\Users\rpcra\.gemini\antigravity\scratch\KRNM_Ramona_Airport\data\lidar\pylibs")
if PYLIBS.exists():
    sys.path.insert(0, str(PYLIBS))

import laspy

DATA_DIR = Path(r"C:\Users\rpcra\.gemini\antigravity\scratch\KRNM_Ramona_Airport\data\lidar")
EPT_BASE = "https://s3-us-west-2.amazonaws.com/usgs-lidar-public/CA_SanDiego_2015_C17_1"
EPT_CACHE = DATA_DIR / "ept_laz"
EPT_CACHE.mkdir(parents=True, exist_ok=True)

# Target airport building zone (covers Control Tower, CAL FIRE, Classic Rotors, FBO, hangars)
LAT_MIN, LAT_MAX = 33.0358, 33.0418
LON_MIN, LON_MAX = -116.9178, -116.9065

to_3857 = Transformer.from_crs("EPSG:4326", "EPSG:3857", always_xy=True)
to_4326 = Transformer.from_crs("EPSG:3857", "EPSG:4326", always_xy=True)

xmin, ymin = to_3857.transform(LON_MIN, LAT_MIN)
xmax, ymax = to_3857.transform(LON_MAX, LAT_MAX)

ept = json.loads((DATA_DIR / "ept_CA_SanDiego_2015_C17_1.json").read_text(encoding="utf-8"))
b0 = ept["bounds"]  # [minx, miny, minz, maxx, maxy, maxz]


def node_bbox(d, x, y, z):
    n = 1 << d
    sx = (b0[3] - b0[0]) / n
    sy = (b0[4] - b0[1]) / n
    sz = (b0[5] - b0[2]) / n
    return (
        b0[0] + x * sx,
        b0[1] + y * sy,
        b0[2] + z * sz,
        b0[0] + (x + 1) * sx,
        b0[1] + (y + 1) * sy,
        b0[2] + (z + 1) * sz,
    )


def intersects_xy(bb):
    return not (bb[3] < xmin or bb[0] > xmax or bb[4] < ymin or bb[1] > ymax)


def fetch_json(url, local_path):
    if local_path.exists():
        return json.loads(local_path.read_text(encoding="utf-8"))
    r = requests.get(url, timeout=30)
    r.raise_for_status()
    local_path.write_text(r.text, encoding="utf-8")
    return r.json()


def collect_ept_keys(max_depth=10):
    """Walk EPT hierarchy JSONs and return all node keys overlapping KRNM up to max_depth."""
    keys = []
    hier_queue = ["0-0-0-0"]
    visited_hier = set()

    while hier_queue:
        hkey = hier_queue.pop(0)
        if hkey in visited_hier:
            continue
        visited_hier.add(hkey)
        h = fetch_json(f"{EPT_BASE}/ept-hierarchy/{hkey}.json", EPT_CACHE / f"hier_{hkey}.json")
        for k, cnt in h.items():
            d, x, y, z = map(int, k.split("-"))
            if d > max_depth:
                continue
            bb = node_bbox(d, x, y, z)
            if not intersects_xy(bb):
                continue
            if cnt == -1:
                hier_queue.append(k)
            elif cnt > 0:
                keys.append((d, k, cnt))
    keys.sort()
    return keys


def download_and_extract():
    keys = collect_ept_keys(max_depth=10)
    # Use depth >= 5 (and up to deepest available <= 10) for crisp ~0.5-1m density without redundant giant coarse tiles
    by_depth = {}
    for d, k, cnt in keys:
        by_depth.setdefault(d, []).append((k, cnt))
    print("[EPT] Matching nodes by depth:")
    for d in sorted(by_depth):
        tot = sum(c for _, c in by_depth[d])
        print(f"  depth {d:2d}: {len(by_depth[d]):3d} tiles, {tot:9,d} pts")

    # Select depths 7..10 (high-resolution 1m/sub-meter tiles over KRNM; total ~20-40 small LAZ tiles)
    sel_depths = [d for d in sorted(by_depth) if d >= 7]
    if not sel_depths:
        sel_depths = sorted(by_depth)[-2:]
    selected = [(d, k, cnt) for d in sel_depths for k, cnt in by_depth[d]]
    print(f"[EPT] Streaming {len(selected)} high-res LAZ tiles (depths {sel_depths})...")

    all_lon, all_lat, all_z, all_cls = [], [], [], []
    for i, (d, k, cnt) in enumerate(selected):
        lp = EPT_CACHE / f"{k}.laz"
        if not lp.exists():
            url = f"{EPT_BASE}/ept-data/{k}.laz"
            r = requests.get(url, timeout=60)
            r.raise_for_status()
            lp.write_bytes(r.content)
        las = laspy.read(str(lp))
        xs = np.asarray(las.x, dtype=np.float64)
        ys = np.asarray(las.y, dtype=np.float64)
        zs = np.asarray(las.z, dtype=np.float64)
        cls = np.asarray(las.classification, dtype=np.uint8)
        m = (xs >= xmin) & (xs <= xmax) & (ys >= ymin) & (ys <= ymax)
        if np.any(m):
            lon, lat = to_4326.transform(xs[m], ys[m])
            all_lon.append(lon)
            all_lat.append(lat)
            all_z.append(zs[m])
            all_cls.append(cls[m])

    lon = np.concatenate(all_lon)
    lat = np.concatenate(all_lat)
    z = np.concatenate(all_z)
    cls = np.concatenate(all_cls)
    npz_path = DATA_DIR / "krnm_lidar_points.npz"
    np.savez_compressed(npz_path, lon=lon, lat=lat, z=z, cls=cls)
    print(f"[EPT] Extracted {len(lon):,} USGS 3DEP LiDAR points inside KRNM core -> {npz_path}")


if __name__ == "__main__":
    download_and_extract()
