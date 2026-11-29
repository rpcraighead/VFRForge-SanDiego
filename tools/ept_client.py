#!/usr/bin/env python3
"""Minimal pure-Python Entwine Point Tile (EPT) bbox downloader for USGS 3DEP AWS S3 public LiDAR."""
import concurrent.futures
import io
import json
import os
import sys
import numpy as np
import requests
import laspy
from pyproj import Transformer

S3_BASE = "https://s3-us-west-2.amazonaws.com/usgs-lidar-public"
CANDIDATE_DATASETS = [
    "USGS_LPC_CA_SanDiegoQL1_2014_LAS_2016",
    "CA_SanDiegoQL2_2014",
    "CA_SanDiego_2015_C17_1",
]


def check_datasets(lon, lat):
    t = Transformer.from_crs("EPSG:4326", "EPSG:3857", always_xy=True)
    tx, ty = t.transform(lon, lat)
    print(f"Query point ({lat}, {lon}) -> EPSG:3857 ({tx:.1f}, {ty:.1f})")
    best = None
    for ds in CANDIDATE_DATASETS:
        url = f"{S3_BASE}/{ds}/ept.json"
        r = requests.get(url, timeout=15)
        if not r.ok:
            continue
        j = r.json()
        b = j["boundsConforming"]
        inside = (b[0] <= tx <= b[3]) and (b[1] <= ty <= b[4])
        print(f"  {ds}: points={j['points']:,} | inside={inside} | dataType={j.get('dataType')} | srs={j.get('srs', {}).get('horizontal')}")
        if inside and best is None:
            best = (ds, j)
    return best


def node_bounds(root_bounds, d, x, y, z):
    xmin, ymin, zmin, xmax, ymax, zmax = root_bounds
    step_x = (xmax - xmin) / (1 << d)
    step_y = (ymax - ymin) / (1 << d)
    step_z = (zmax - zmin) / (1 << d)
    return (
        xmin + x * step_x,
        ymin + y * step_y,
        zmin + z * step_z,
        xmin + (x + 1) * step_x,
        ymin + (y + 1) * step_y,
        zmin + (z + 1) * step_z,
    )


def intersects_xy(b1, b2):
    return not (b1[3] < b2[0] or b1[0] > b2[3] or b1[4] < b2[1] or b1[1] > b2[4])


def collect_nodes(ds, ept_meta, query_bbox_3857, max_depth=None):
    root_bounds = ept_meta["bounds"]
    session = requests.Session()
    matched = []

    def walk_hier(h_key):
        url = f"{S3_BASE}/{ds}/ept-hierarchy/{h_key}.json"
        r = session.get(url, timeout=20)
        r.raise_for_status()
        hier = r.json()
        for k, cnt in hier.items():
            d, x, y, z = (int(v) for v in k.split("-"))
            nb = node_bounds(root_bounds, d, x, y, z)
            if not intersects_xy(nb, query_bbox_3857):
                continue
            if cnt == -1:
                if max_depth is None or d <= max_depth:
                    walk_hier(k)
            elif cnt > 0:
                if max_depth is None or d <= max_depth:
                    matched.append((k, cnt))

    walk_hier("0-0-0-0")
    return matched


def download_bbox_to_npz(ds, ept_meta, w, s, e, n, out_npz, max_depth=None, workers=12):
    t = Transformer.from_crs("EPSG:4326", "EPSG:3857", always_xy=True)
    xmin, ymin = t.transform(w, s)
    xmax, ymax = t.transform(e, n)
    qbox = (xmin, ymin, -1e9, xmax, ymax, 1e9)

    nodes = collect_nodes(ds, ept_meta, qbox, max_depth=max_depth)
    total_pts = sum(c for _, c in nodes)
    print(f"Matched {len(nodes)} EPT octree nodes (~{total_pts:,} unfiltered points) for bbox ({s},{w})..({n},{e})")

    ext = "laz" if ept_meta.get("dataType", "laszip") == "laszip" else "bin"
    session = requests.Session()

    def fetch_one(item):
        key, _ = item
        url = f"{S3_BASE}/{ds}/ept-data/{key}.{ext}"
        r = session.get(url, timeout=30)
        r.raise_for_status()
        las = laspy.read(io.BytesIO(r.content))
        xs = np.asarray(las.x, dtype=np.float64)
        ys = np.asarray(las.y, dtype=np.float64)
        zs = np.asarray(las.z, dtype=np.float64)
        cls = np.asarray(las.classification, dtype=np.uint8)
        m = (xs >= xmin) & (xs <= xmax) & (ys >= ymin) & (ys <= ymax)
        if not np.any(m):
            return None
        return xs[m], ys[m], zs[m], cls[m]

    xs_list, ys_list, zs_list, cls_list = [], [], [], []
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
        for res in ex.map(fetch_one, nodes):
            if res is not None:
                xs_list.append(res[0])
                ys_list.append(res[1])
                zs_list.append(res[2])
                cls_list.append(res[3])

    if not xs_list:
        raise RuntimeError("No LiDAR points found in bbox!")

    xs = np.concatenate(xs_list)
    ys = np.concatenate(ys_list)
    zs = np.concatenate(zs_list)
    cls = np.concatenate(cls_list)

    # Convert EPSG:3857 -> UTM 11N (EPSG:32611, true local meters!)
    to_utm = Transformer.from_crs("EPSG:3857", "EPSG:32611", always_xy=True)
    ux, uy = to_utm.transform(xs, ys)

    os.makedirs(os.path.dirname(out_npz), exist_ok=True)
    np.savez_compressed(out_npz, ux=ux, uy=uy, z=zs, cls=cls, dataset=ds)
    print(f"Saved {len(ux):,} clipped points to {out_npz} ({os.path.getsize(out_npz)/1e6:.2f} MB)")


if __name__ == "__main__":
    best = check_datasets(-117.22862, 32.86637)
    if not best:
        sys.exit("No EPT dataset covers San Diego Temple!")
    ds, meta = best
    print(f"\nUsing dataset: {ds}")
    # Pull 160m x 160m full-resolution LiDAR right around San Diego California Temple!
    out = r"C:\Users\rpcra\SanDiego_VFR_Landmarks\data\lidar\temple_lidar_utm.npz"
    download_bbox_to_npz(ds, meta, -117.2297, 32.8655, -117.2275, 32.8673, out)
