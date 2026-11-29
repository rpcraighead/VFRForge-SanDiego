#!/usr/bin/env python3
"""
VFRForge Data Fetcher — Download public-domain USGS 3DEP LiDAR (rasterized to 1.0 m DSM/DTM/nDSM)
and OpenStreetMap building footprints for any bounding box in the United States.

Licensed under the Apache License, Version 2.0 (see LICENSE).

Example:
  python tools/vfrforge_fetch.py --bbox 32.8484,-117.2500,32.8844,-117.2072 --ept-dataset CA_SanDiegoQL2_2014 --out-dir data/slice_4x4
"""
import argparse
import concurrent.futures
import io
import json
import math
import os
import time
import numpy as np
import requests
import laspy
from pyproj import Transformer
from scipy.ndimage import distance_transform_edt

S3_BASE = "https://s3-us-west-2.amazonaws.com/usgs-lidar-public"
HEADERS = {"User-Agent": "VFRForge/0.1 (Apache-2.0 Open-Source XP12 Scenery)", "Accept": "application/json"}


def utm_epsg_for_lonlat(lon, lat):
    zone = int((lon + 180.0) / 6.0) + 1
    return f"EPSG:{32600 + zone if lat >= 0 else 32700 + zone}"


def fetch_osm(s, w, n, e, out_dir):
    out_path = os.path.join(out_dir, "osm_buildings_4x4.json")
    if os.path.exists(out_path) and os.path.getsize(out_path) > 50000:
        print(f"OSM footprints already cached: {out_path}", flush=True)
        return

    endpoints = [
        "https://overpass.private.coffee/api/interpreter",
        "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
        "https://overpass-api.de/api/interpreter",
    ]
    mid_lat, mid_lon = 0.5 * (s + n), 0.5 * (w + e)
    quads = [("SW", s, w, mid_lat, mid_lon), ("SE", s, mid_lon, mid_lat, e),
             ("NW", mid_lat, w, n, mid_lon), ("NE", mid_lat, mid_lon, n, e)]
    all_nodes, all_ways = {}, {}

    for qname, qs, qw, qn, qe in quads:
        query = f'[out:json][timeout:30];(way["building"]({qs},{qw},{qn},{qe}););out body;>;out skel qt;'
        ok = False
        for attempt in range(len(endpoints) * 2):
            url = endpoints[attempt % len(endpoints)]
            try:
                print(f"Fetching OSM quadrant {qname} from {url}...", flush=True)
                r = requests.post(url, data={"data": query}, headers=HEADERS, timeout=35)
                if r.ok:
                    for el in r.json().get("elements", []):
                        if el["type"] == "node":
                            all_nodes[el["id"]] = el
                        elif el["type"] == "way":
                            all_ways[el["id"]] = el
                    ok = True
                    break
            except Exception as exc:
                print(f"  Mirror retry ({exc})", flush=True)
            time.sleep(1.5)
        if not ok:
            raise RuntimeError(f"Failed to fetch OSM quadrant {qname}")
        time.sleep(0.5)

    with open(out_path, "w", encoding="utf-8") as f:
        json.dump({"elements": list(all_nodes.values()) + list(all_ways.values())}, f)
    print(f"Saved {out_path} ({len(all_ways):,} building footprints)", flush=True)


def fetch_lidar_1m(s, w, n, e, dataset, out_dir, max_depth=8):
    out_npz = os.path.join(out_dir, "lidar_1m_4x4.npz")
    if os.path.exists(out_npz):
        print(f"LiDAR 1m raster already cached: {out_npz}", flush=True)
        return

    meta = requests.get(f"{S3_BASE}/{dataset}/ept.json", timeout=20).json()
    rb = meta["bounds"]
    utm_epsg = utm_epsg_for_lonlat(0.5 * (w + e), 0.5 * (s + n))

    to_3857 = Transformer.from_crs("EPSG:4326", "EPSG:3857", always_xy=True)
    to_utm = Transformer.from_crs("EPSG:3857", utm_epsg, always_xy=True)
    wgs_to_utm = Transformer.from_crs("EPSG:4326", utm_epsg, always_xy=True)

    xmin, ymin = to_3857.transform(w, s)
    xmax, ymax = to_3857.transform(e, n)
    qbox = (xmin, ymin, -1e9, xmax, ymax, 1e9)

    ux0, uy0 = wgs_to_utm.transform(w, s)
    ux1, uy1 = wgs_to_utm.transform(e, n)
    ux_min, ux_max = math.floor(min(ux0, ux1)) - 20, math.ceil(max(ux0, ux1)) + 20
    uy_min, uy_max = math.floor(min(uy0, uy1)) - 20, math.ceil(max(uy0, uy1)) + 20
    res = 1.0
    gw, gh = int(math.ceil((ux_max - ux_min) / res)), int(math.ceil((uy_max - uy_min) / res))

    def nb(d, x, y, z):
        sx = (rb[3] - rb[0]) / (1 << d)
        sy = (rb[4] - rb[1]) / (1 << d)
        return (rb[0] + x * sx, rb[1] + y * sy, rb[0] + (x + 1) * sx, rb[1] + (y + 1) * sy)

    session = requests.Session()
    matched = []

    def walk(hk):
        for k, cnt in session.get(f"{S3_BASE}/{dataset}/ept-hierarchy/{hk}.json", timeout=20).json().items():
            d, x, y, z = (int(v) for v in k.split("-"))
            if d > max_depth:
                continue
            b = nb(d, x, y, z)
            if b[2] < qbox[0] or b[0] > qbox[3] or b[3] < qbox[1] or b[1] > qbox[4]:
                continue
            if cnt == -1:
                walk(k)
            elif cnt > 0:
                matched.append((k, cnt))

    walk("0-0-0-0")
    print(f"Streaming {len(matched)} EPT nodes from {dataset} ({utm_epsg})...", flush=True)

    dsm = np.full((gh, gw), -9999.0, dtype=np.float32)
    dtm_sum = np.zeros((gh, gw), dtype=np.float64)
    dtm_cnt = np.zeros((gh, gw), dtype=np.uint16)

    def fetch_one(item):
        r = session.get(f"{S3_BASE}/{dataset}/ept-data/{item[0]}.laz", timeout=30)
        r.raise_for_status()
        las = laspy.read(io.BytesIO(r.content))
        xs, ys = np.asarray(las.x, dtype=np.float64), np.asarray(las.y, dtype=np.float64)
        zs, cls = np.asarray(las.z, dtype=np.float32), np.asarray(las.classification, dtype=np.uint8)
        m = (xs >= xmin) & (xs <= xmax) & (ys >= ymin) & (ys <= ymax) & (cls != 7) & (cls != 18)
        if not np.any(m):
            return None
        ux, uy = to_utm.transform(xs[m], ys[m])
        return ux, uy, zs[m], cls[m]

    with concurrent.futures.ThreadPoolExecutor(max_workers=16) as ex:
        for res_pt in ex.map(fetch_one, matched):
            if res_pt is None:
                continue
            ux, uy, zs, cls = res_pt
            gi = np.floor((ux - ux_min) / res).astype(np.int32)
            gj = np.floor((uy - uy_min) / res).astype(np.int32)
            v = (gi >= 0) & (gi < gw) & (gj >= 0) & (gj < gh)
            gi, gj, zs, cls = gi[v], gj[v], zs[v], cls[v]
            np.maximum.at(dsm, (gj, gi), zs)
            gm = (cls == 2)
            if np.any(gm):
                np.add.at(dtm_sum, (gj[gm], gi[gm]), zs[gm])
                np.add.at(dtm_cnt, (gj[gm], gi[gm]), 1)

    dtm = np.full((gh, gw), np.nan, dtype=np.float32)
    has_g = dtm_cnt > 0
    dtm[has_g] = (dtm_sum[has_g] / dtm_cnt[has_g]).astype(np.float32)
    dsm[dsm < -9000.0] = np.nan
    _, idx = distance_transform_edt(np.isnan(dtm), return_indices=True)
    dtm_f = dtm[tuple(idx)]
    _, idx2 = distance_transform_edt(np.isnan(dsm), return_indices=True)
    dsm_f = dsm[tuple(idx2)]
    ndsm = np.maximum(0.0, dsm_f - dtm_f).astype(np.float32)
    np.savez_compressed(out_npz, dsm=dsm_f, dtm=dtm_f, ndsm=ndsm, ux_min=np.float64(ux_min), uy_min=np.float64(uy_min), res=np.float64(res))
    print(f"Saved {out_npz} | max nDSM={float(ndsm.max()):.1f} m", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="VFRForge USGS 3DEP LiDAR & OSM Footprint Fetcher")
    ap.add_argument("--bbox", default="32.8484,-117.2500,32.8844,-117.2072", help="S,W,N,E in WGS84 decimal degrees")
    ap.add_argument("--ept-dataset", default="CA_SanDiegoQL2_2014", help="USGS AWS S3 EPT dataset name")
    ap.add_argument("--out-dir", default=r"C:\Users\rpcra\SanDiego_VFR_Landmarks\data\slice_4x4")
    ap.add_argument("--max-depth", type=int, default=8)
    args = ap.parse_args()
    s, w, n, e = (float(x) for x in args.bbox.split(","))
    os.makedirs(args.out_dir, exist_ok=True)
    fetch_lidar_1m(s, w, n, e, args.ept_dataset, args.out_dir, max_depth=args.max_depth)
    fetch_osm(s, w, n, e, args.out_dir)
