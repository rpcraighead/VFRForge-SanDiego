#!/usr/bin/env python3
"""
VFRForge 4x4 km LiDAR LoD 2.2 + Ortho Roof-Color + SoCal PBR Building Pre-Processor for X-Plane 12.

Licensed under the Apache License, Version 2.0 (see LICENSE).

Inputs:
  - data/slice_4x4/osm_buildings_4x4.json   (OpenStreetMap building footprints)
  - data/slice_4x4/lidar_1m_4x4.npz         (USGS 3DEP 1.0 m DSM/DTM/nDSM)
  - E:\Ortho4XP\Orthophotos\+30-120\+32-118\BI_17\*.jpg (local ortho for roof color sampling)
  - E:\Ortho4XP\Tiles\zOrtho4XP_+32-118\Data+32-118.mesh (exact XP12 ground mesh clamping)

Outputs:
  - scenery_pack/SanDiego_VFR_Landmarks/textures/SoCal_Regional_Atlas.{png,dds,_NML.png,_LIT.png,_LIT.dds}
  - scenery_pack/SanDiego_VFR_Landmarks/objects/VFRForge_4x4_r{r}_c{c}.obj (16 batched 1x1 km XP12 OBJ8 chunks)
  - scenery_pack/SanDiego_VFR_Landmarks/Earth nav data/+30-120/+32-118.dsf (compiled via DSFTool)
"""
import argparse
import json
import math
import os
import shutil
import subprocess
import numpy as np
from PIL import Image, ImageDraw
from pyproj import Transformer
from scipy.interpolate import LinearNDInterpolator
from shapely.geometry import Polygon, MultiPolygon

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SLICE_DIR = os.path.join(ROOT, "data", "slice_4x4")
SCENERY_DIR = os.path.join(ROOT, "scenery_pack", "SanDiego_VFR_Landmarks")
OBJ_DIR = os.path.join(SCENERY_DIR, "objects")
TEX_DIR = os.path.join(SCENERY_DIR, "textures")
DSF_DIR = os.path.join(SCENERY_DIR, "Earth nav data", "+30-120")
PREVIEW_DIR = os.path.join(ROOT, "data", "preview")

ORTHO_JPG_DIR = os.environ.get("VFRFORGE_ORTHO_JPG_DIR", r"E:\Ortho4XP\Orthophotos\+30-120\+32-118\BI_17")
ORTHO_MESH_PATH = os.environ.get("VFRFORGE_ORTHO_MESH", r"E:\Ortho4XP\Tiles\zOrtho4XP_+32-118\Data+32-118.mesh")
DSFTOOL = os.environ.get("VFRFORGE_DSFTOOL", shutil.which("DSFTool") or r"E:\Ortho4XP\Utils\win\DSFTool.exe")
NVCOMPRESS = os.environ.get("VFRFORGE_NVCOMPRESS", shutil.which("nvcompress") or r"E:\Ortho4XP\Utils\win\nvcompress\nvcompress.exe")

# Default 4x4 km box centered on San Diego California Temple (overridable via --bbox)
S, W, N, E = 32.8484, -117.2500, 32.8844, -117.2072
TEMPLE_LAT = 32.8663894
TEMPLE_LON = -117.2286936
TEMPLE_HDG = 4.15  # West->East azimuth 94.15 deg -> +X axis rotated 4.15 deg CW from due East!

# ---------------------------------------------------------------------------
# 1. 2048x2048 SoCal Regional Architectural PBR Atlas (4x4 grid of 512px cells)
# ---------------------------------------------------------------------------
# UV cell mapping: (col, row_from_bottom) in 0..3 with 8px bleed padding to prevent mipmap seams
ATLAS_CELLS = {
    # Row 3 (top in UV, v = 0.75..1.0): SoCal Residential Walls
    "wall_stucco_cream":   (0, 3),
    "wall_stucco_peach":   (1, 3),
    "wall_stucco_coastal": (2, 3),
    "wall_apartments":     (3, 3),
    # Row 2 (v = 0.50..0.75): Commercial / UTC / UCSD Walls
    "wall_utc_glass":      (0, 2),
    "wall_ucsd_concrete":  (1, 2),
    "wall_retail":         (2, 2),
    "wall_industrial":     (3, 2),
    # Row 1 (v = 0.25..0.50): Ortho-Matched SoCal Roofs
    "roof_terracotta":     (0, 1),
    "roof_brown_tile":     (1, 1),
    "roof_dark_shingle":   (2, 1),
    "roof_white_tpo":      (3, 1),
    # Row 0 (bottom, v = 0.0..0.25): Solar / Gravel / HVAC / Parapet
    "roof_solar":          (0, 0),
    "roof_gray_gravel":    (1, 0),
    "hvac_metal":          (2, 0),
    "parapet_cap":         (3, 0),
}


def cell_uv(mat_name, u, v):
    col, row = ATLAS_CELLS[mat_name]
    pad = 0.008  # safe mipmap inset inside each 0.25x0.25 cell
    u0 = col * 0.25 + pad
    u1 = (col + 1) * 0.25 - pad
    v0 = row * 0.25 + pad
    v1 = (row + 1) * 0.25 - pad
    return (u0 + max(0.0, min(1.0, u)) * (u1 - u0), v0 + max(0.0, min(1.0, v)) * (v1 - v0))


def generate_socal_atlas():
    """Generate cohesive 2048x2048 SoCal PBR Atlas (Albedo, XP12 _NML, Photometric _LIT) with baked AO."""
    S_PX = 2048
    C = 512
    rng = np.random.default_rng(2026)

    alb = np.zeros((S_PX, S_PX, 3), dtype=np.float32)
    nml = np.zeros((S_PX, S_PX, 4), dtype=np.float32)
    nml[:, :, 0] = 128.0
    nml[:, :, 1] = 128.0
    nml[:, :, 2] = 0.0
    nml[:, :, 3] = 45.0
    lit = np.zeros((S_PX, S_PX, 3), dtype=np.float32)

    def get_slice(name):
        col, row_b = ATLAS_CELLS[name]
        x0 = col * C
        y0 = (3 - row_b) * C
        return slice(y0, y0 + C), slice(x0, x0 + C)

    def fill_stucco_wall(name, base_rgb, floors, cols, win_w=0.42, win_h=0.45, balcony=False, glass_tint=(45, 62, 78), lit_prob=0.38):
        ys, xs = get_slice(name)
        v = np.linspace(1.0, 0.0, C)[:, None]  # 1 top, 0 bottom
        u = np.linspace(0.0, 1.0, C)[None, :]
        grain = rng.normal(0.0, 5.0, (C, C))
        # Strong baked AO at top (under roof eave!) and bottom (ground contact!)
        ao = (0.68 + 0.32 * np.clip(v / 0.16, 0.0, 1.0)) * (0.72 + 0.28 * np.clip((1.0 - v) / 0.12, 0.0, 1.0))
        img = np.zeros((C, C, 3), dtype=np.float32)
        for ch in range(3):
            img[:, :, ch] = np.clip((base_rgb[ch] + grain) * ao, 0, 255)
        nml_cell = np.full((C, C, 4), [128.0, 128.0, 0.0, 42.0], dtype=np.float32)
        nml_cell[:, :, 0] += rng.normal(0.0, 6.0, (C, C))
        nml_cell[:, :, 1] += rng.normal(0.0, 6.0, (C, C))
        lit_cell = np.zeros((C, C, 3), dtype=np.float32)

        # Windows grid
        fh = 1.0 / floors
        cw = 1.0 / cols
        for fl in range(floors):
            for co in range(cols):
                v0 = fl * fh + fh * (0.5 - win_h * 0.5)
                v1 = fl * fh + fh * (0.5 + win_h * 0.5)
                u0 = co * cw + cw * (0.5 - win_w * 0.5)
                u1 = co * cw + cw * (0.5 + win_w * 0.5)
                wm = (v >= v0) & (v <= v1) & (u >= u0) & (u <= u1)
                # Subtle recessed shadow frame around window
                fm = (v >= v0 - 0.012) & (v <= v1 + 0.012) & (u >= u0 - 0.012) & (u <= u1 + 0.012) & (~wm)
                for ch in range(3):
                    img[:, :, ch] = np.where(fm, img[:, :, ch] * 0.72, img[:, :, ch])
                    img[:, :, ch] = np.where(wm, glass_tint[ch] + rng.normal(0.0, 4.0, (C, C)), img[:, :, ch])
                nml_cell[:, :, 3] = np.where(wm, 215.0, nml_cell[:, :, 3])
                if balcony and fl > 0:
                    bm = (v >= fl * fh) & (v <= fl * fh + fh * 0.26) & (u >= u0 - 0.02) & (u <= u1 + 0.02)
                    for ch in range(3):
                        img[:, :, ch] = np.where(bm, base_rgb[ch] * 0.78, img[:, :, ch])
                # Randomized warm residential night windows
                if rng.random() < lit_prob:
                    warm = rng.uniform(0.70, 1.0)
                    lit_cell[:, :, 0] = np.where(wm, 245.0 * warm, lit_cell[:, :, 0])
                    lit_cell[:, :, 1] = np.where(wm, 198.0 * warm, lit_cell[:, :, 1])
                    lit_cell[:, :, 2] = np.where(wm, 125.0 * warm, lit_cell[:, :, 2])

        alb[ys, xs] = np.clip(img, 0, 255)
        nml[ys, xs] = np.clip(nml_cell, 0, 255)
        lit[ys, xs] = np.clip(lit_cell, 0, 255)

    # Row 3: SoCal Residential Walls
    fill_stucco_wall("wall_stucco_cream",   (226, 216, 198), floors=2, cols=4, win_w=0.40, win_h=0.44, lit_prob=0.42)
    fill_stucco_wall("wall_stucco_peach",   (216, 188, 160), floors=2, cols=4, win_w=0.38, win_h=0.44, lit_prob=0.40)
    fill_stucco_wall("wall_stucco_coastal", (236, 234, 228), floors=2, cols=3, win_w=0.54, win_h=0.52, lit_prob=0.44)
    fill_stucco_wall("wall_apartments",     (218, 206, 188), floors=4, cols=6, win_w=0.48, win_h=0.46, balcony=True, lit_prob=0.36)

    # Row 2: Commercial / UTC / UCSD Walls
    # UTC reflective glass curtain wall
    ys, xs = get_slice("wall_utc_glass")
    v = np.linspace(1.0, 0.0, C)[:, None]
    u = np.linspace(0.0, 1.0, C)[None, :]
    floors, cols = 8, 10
    is_spandrel = ((v * floors) % 1.0) < 0.28
    is_mullion = ((u * cols) % 1.0) < 0.09
    is_glass = (~is_spandrel) & (~is_mullion)
    sky_grad = 0.78 + 0.30 * v
    alb[ys, xs, 0] = np.where(is_glass, np.clip(58 * sky_grad, 0, 255), np.where(is_mullion, 148, 86))
    alb[ys, xs, 1] = np.where(is_glass, np.clip(96 * sky_grad, 0, 255), np.where(is_mullion, 154, 102))
    alb[ys, xs, 2] = np.where(is_glass, np.clip(126 * sky_grad, 0, 255), np.where(is_mullion, 162, 116))
    nml[ys, xs, 2] = np.where(is_mullion, 195.0, np.where(is_glass, 55.0, 20.0))
    nml[ys, xs, 3] = np.where(is_glass, 240.0, 115.0)
    # Office floor lighting at night
    for fl in range(floors):
        fl_lit = rng.random() < 0.50
        for co in range(cols):
            if fl_lit and rng.random() < 0.70:
                m = is_glass & (v >= fl / floors) & (v < (fl + 1) / floors) & (u >= co / cols) & (u < (co + 1) / cols)
                cool = rng.uniform(0.75, 1.0)
                lit[ys, xs, 0] = np.where(m, 232 * cool, lit[ys, xs, 0])
                lit[ys, xs, 1] = np.where(m, 224 * cool, lit[ys, xs, 1])
                lit[ys, xs, 2] = np.where(m, 195 * cool, lit[ys, xs, 2])

    fill_stucco_wall("wall_ucsd_concrete", (196, 190, 178), floors=4, cols=6, win_w=0.68, win_h=0.40, glass_tint=(50, 68, 82), lit_prob=0.35)
    fill_stucco_wall("wall_retail",        (214, 204, 186), floors=1, cols=5, win_w=0.72, win_h=0.58, glass_tint=(55, 70, 82), lit_prob=0.55)
    fill_stucco_wall("wall_industrial",    (194, 194, 190), floors=2, cols=4, win_w=0.28, win_h=0.22, glass_tint=(55, 62, 68), lit_prob=0.18)

    # Row 1: Ortho-Matched SoCal Roofs!
    # 1. Terracotta Spanish Barrel Tile (signature San Diego!)
    ys, xs = get_slice("roof_terracotta")
    v = np.linspace(0.0, 1.0, C)[:, None]
    u = np.linspace(0.0, 1.0, C)[None, :]
    barrel = np.sin(u * math.pi * 42.0)  # barrel flutes along slope
    course = ((v * 26.0) % 1.0)
    shadow = (0.86 + 0.14 * barrel) * (0.82 + 0.18 * course)
    var = rng.normal(0.0, 8.0, (C, C))
    alb[ys, xs, 0] = np.clip((184.0 + var) * shadow, 0, 255)
    alb[ys, xs, 1] = np.clip((102.0 + var * 0.7) * shadow, 0, 255)
    alb[ys, xs, 2] = np.clip((68.0 + var * 0.5) * shadow, 0, 255)
    nml[ys, xs, 0] = np.clip(128.0 + 36.0 * np.cos(u * math.pi * 42.0), 64, 192)
    nml[ys, xs, 1] = np.clip(128.0 - 20.0 * (course < 0.12).astype(np.float32), 80, 176)
    nml[ys, xs, 3] = 52.0

    # 2. Warm Brown/Tan Mediterranean Tile
    ys, xs = get_slice("roof_brown_tile")
    shadow = (0.88 + 0.12 * np.sin(u * math.pi * 38.0)) * (0.85 + 0.15 * ((v * 24.0) % 1.0))
    var = rng.normal(0.0, 7.0, (C, C))
    alb[ys, xs, 0] = np.clip((142.0 + var) * shadow, 0, 255)
    alb[ys, xs, 1] = np.clip((112.0 + var * 0.8) * shadow, 0, 255)
    alb[ys, xs, 2] = np.clip((88.0 + var * 0.6) * shadow, 0, 255)
    nml[ys, xs, 0] = np.clip(128.0 + 28.0 * np.cos(u * math.pi * 38.0), 72, 184)
    nml[ys, xs, 3] = 44.0

    # 3. Dark Charcoal Architectural Shingle
    ys, xs = get_slice("roof_dark_shingle")
    shingle = (0.84 + 0.16 * ((v * 34.0) % 1.0)) * (0.90 + 0.10 * np.sin(u * math.pi * 24.0))
    var = rng.normal(0.0, 9.0, (C, C))
    alb[ys, xs, 0] = np.clip((76.0 + var) * shingle, 0, 255)
    alb[ys, xs, 1] = np.clip((74.0 + var) * shingle, 0, 255)
    alb[ys, xs, 2] = np.clip((78.0 + var) * shingle, 0, 255)
    nml[ys, xs, 3] = 35.0

    # 4. Bright White Commercial TPO Membrane Roof (with seam lines + perimeter AO)
    ys, xs = get_slice("roof_white_tpo")
    seam = 1.0 - 0.06 * (((u * 12.0) % 1.0) < 0.04).astype(np.float32)
    edge = np.maximum(np.abs(u - 0.5) * 2.0, np.abs(v - 0.5) * 2.0)
    ao = 1.0 - 0.18 * np.clip((edge - 0.84) / 0.16, 0.0, 1.0)
    var = rng.normal(0.0, 5.0, (C, C))
    for ch, val in enumerate([216.0, 214.0, 208.0]):
        alb[ys, xs, ch] = np.clip((val + var) * seam * ao, 0, 255)
    nml[ys, xs, 3] = 55.0

    # Row 0: Solar / Gray Gravel / HVAC Metal / Parapet Cap
    ys, xs = get_slice("roof_solar")
    grid_s = (((u * 14.0) % 1.0) < 0.06) | (((v * 10.0) % 1.0) < 0.06)
    alb[ys, xs, 0] = np.where(grid_s, 175.0, 26.0 + rng.normal(0, 3, (C, C)))
    alb[ys, xs, 1] = np.where(grid_s, 180.0, 42.0 + rng.normal(0, 3, (C, C)))
    alb[ys, xs, 2] = np.where(grid_s, 188.0, 78.0 + rng.normal(0, 4, (C, C)))
    nml[ys, xs, 2] = np.where(grid_s, 160.0, 40.0)
    nml[ys, xs, 3] = np.where(grid_s, 120.0, 235.0)

    ys, xs = get_slice("roof_gray_gravel")
    var = rng.normal(0.0, 12.0, (C, C))
    edge = np.maximum(np.abs(u - 0.5) * 2.0, np.abs(v - 0.5) * 2.0)
    ao = 1.0 - 0.22 * np.clip((edge - 0.82) / 0.18, 0.0, 1.0)
    for ch, val in enumerate([138.0, 136.0, 132.0]):
        alb[ys, xs, ch] = np.clip((val + var) * ao, 0, 255)
    nml[ys, xs, 3] = 30.0

    ys, xs = get_slice("hvac_metal")
    louver = 1.0 - 0.28 * ((((v * 16.0) % 1.0) < 0.35) & (u > 0.15) & (u < 0.85)).astype(np.float32)
    for ch, val in enumerate([172.0, 176.0, 180.0]):
        alb[ys, xs, ch] = np.clip((val + rng.normal(0, 4, (C, C))) * louver, 0, 255)
    nml[ys, xs, 2] = 190.0
    nml[ys, xs, 3] = 155.0

    ys, xs = get_slice("parapet_cap")
    for ch, val in enumerate([198.0, 194.0, 186.0]):
        alb[ys, xs, ch] = np.clip(val + rng.normal(0, 5, (C, C)), 0, 255)
    nml[ys, xs, 3] = 45.0

    alb_png = os.path.join(TEX_DIR, "SoCal_Regional_Atlas.png")
    nml_png = os.path.join(TEX_DIR, "SoCal_Regional_Atlas_NML.png")
    lit_png = os.path.join(TEX_DIR, "SoCal_Regional_Atlas_LIT.png")
    Image.fromarray(alb.astype(np.uint8), "RGB").save(alb_png)
    Image.fromarray(nml.astype(np.uint8), "RGBA").save(nml_png)
    Image.fromarray(lit.astype(np.uint8), "RGB").save(lit_png)

    for src, dst in [
        (alb_png, os.path.join(TEX_DIR, "SoCal_Regional_Atlas.dds")),
        (lit_png, os.path.join(TEX_DIR, "SoCal_Regional_Atlas_LIT.dds")),
    ]:
        subprocess.run([NVCOMPRESS, "-bc1", "-fast", src, dst], check=True, stdout=subprocess.DEVNULL)
    print("Generated 2048x2048 SoCal_Regional_Atlas PBR/NML/LIT DDS suite.")


# ---------------------------------------------------------------------------
# 2. Local Ortho4XP ZL17 Roof Color Sampler
# ---------------------------------------------------------------------------
class OrthoColorSampler:
    """Sample real roof RGB directly from local Ortho4XP ZL17 Bing JPEGs."""
    def __init__(self, jpg_dir):
        self.jpg_dir = jpg_dir
        self.cache = {}

    @staticmethod
    def latlon_to_zl17_px(lat, lon):
        n = 2.0 ** 17
        xf = (lon + 180.0) / 360.0 * n
        lat_rad = math.radians(lat)
        yf = (1.0 - math.asinh(math.tan(lat_rad)) / math.pi) / 2.0 * n
        return xf, yf

    def sample_rgb(self, lat, lon):
        xf, yf = self.latlon_to_zl17_px(lat, lon)
        tx = int(math.floor(xf))
        ty = int(math.floor(yf))
        gx = (tx // 16) * 16
        gy = (ty // 16) * 16
        key = (gy, gx)
        if key not in self.cache:
            fn = os.path.join(self.jpg_dir, f"{gy}_{gx}_BI17.jpg")
            if os.path.exists(fn):
                self.cache[key] = np.asarray(Image.open(fn).convert("RGB"), dtype=np.uint8)
            else:
                self.cache[key] = None
        arr = self.cache[key]
        if arr is None:
            return None
        px = int(np.clip((xf - gx) * 256.0, 2, 4093))
        py = int(np.clip((yf - gy) * 256.0, 2, 4093))
        patch = arr[py - 2:py + 3, px - 2:px + 3]
        return np.median(patch.reshape(-1, 3), axis=0)


def classify_roof_from_rgb(rgb, is_residential, h_med, area):
    if rgb is None:
        return "roof_terracotta" if is_residential else "roof_white_tpo"
    r, g, b = float(rgb[0]), float(rgb[1]), float(rgb[2])
    lum = (r + g + b) / 3.0
    if is_residential:
        if r > b + 16 and r > g + 4 and lum > 80:
            return "roof_terracotta"
        if r > b + 8 and lum > 92:
            return "roof_brown_tile"
        if b > r + 18 and b > g + 10 and lum < 98:
            return "roof_solar"
        if lum > 175:
            return "roof_white_tpo"
        return "roof_dark_shingle"
    else:
        if lum > 155:
            return "roof_white_tpo"
        if r > b + 18 and r > g + 5:
            return "roof_terracotta"
        if b > r + 20 and b > g + 12 and lum < 95:
            return "roof_solar"
        return "roof_gray_gravel"


# ---------------------------------------------------------------------------
# 3. Exact Ortho4XP Mesh Ground Elevation Sampler
# ---------------------------------------------------------------------------
def build_ortho_mesh_interpolator(mesh_path, w, s, e, n):
    """Load vertices inside bbox (+margin) from Data+32-118.mesh for exact ground elevation clamping."""
    print(f"Loading Ortho4XP terrain mesh vertices from {mesh_path}...")
    pts_lon, pts_lat, pts_z = [], [], []
    pad = 0.015
    with open(mesh_path, "r", encoding="utf-8") as f:
        in_verts = False
        remaining = 0
        for line in f:
            st = line.strip()
            if not in_verts:
                if st == "Vertices":
                    in_verts = True
                    remaining = int(next(f).strip())
                continue
            if remaining <= 0:
                break
            remaining -= 1
            parts = st.split()
            lon = float(parts[0])
            if lon < w - pad or lon > e + pad:
                continue
            lat = float(parts[1])
            if lat < s - pad or lat > n + pad:
                continue
            z_m = float(parts[2]) * 100000.0
            pts_lon.append(lon)
            pts_lat.append(lat)
            pts_z.append(z_m)
    print(f"  Loaded {len(pts_z):,} Ortho4XP mesh vertices in 4x4 km bbox.")
    return LinearNDInterpolator(np.column_stack([pts_lon, pts_lat]), np.array(pts_z, dtype=np.float64))


# ---------------------------------------------------------------------------
# 4. Chunked XP12 OBJ8 Mesh Builder
# ---------------------------------------------------------------------------
class ChunkMesh:
    def __init__(self):
        self.tris = []  # ((p0,p1,p2), (uv0,uv1,uv2))

    def add_tri(self, p0, p1, p2, uv0, uv1, uv2, mat):
        self.tris.append(((p0, p1, p2), (cell_uv(mat, *uv0), cell_uv(mat, *uv1), cell_uv(mat, *uv2))))

    def add_quad(self, p0, p1, p2, p3, mat, u_end=1.0, v0=0.0, v1=1.0):
        u_end = max(0.05, min(1.0, u_end))
        self.add_tri(p0, p1, p2, (0.0, v0), (u_end, v0), (u_end, v1), mat)
        self.add_tri(p0, p2, p3, (0.0, v0), (u_end, v1), (0.0, v1), mat)

    def add_box(self, cx, cy, wx, wy, ang_rad, z0, z1, wall_mat, roof_mat):
        c, s = math.cos(ang_rad), math.sin(ang_rad)
        hx, hy = wx * 0.5, wy * 0.5
        local = [(-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy)]
        ring = [(cx + x * c - y * s, cy + x * s + y * c) for x, y in local]
        self.add_extruded_poly(ring, z0, z1, wall_mat, roof_mat, parapet_h=0.0)

    def add_extruded_poly(self, ring_xy, z0, z1, wall_mat, roof_mat, parapet_h=0.0):
        n = len(ring_xy)
        if n < 3:
            return
        # Ensure CCW
        area2 = sum(ring_xy[i][0] * ring_xy[(i + 1) % n][1] - ring_xy[(i + 1) % n][0] * ring_xy[i][1] for i in range(n))
        if area2 < 0:
            ring_xy = list(reversed(ring_xy))

        z_wall_top = z1 + parapet_h
        for i in range(n):
            j = (i + 1) % n
            x0, y0 = ring_xy[i]
            x1, y1 = ring_xy[j]
            L = math.hypot(x1 - x0, y1 - y0)
            if L < 0.25:
                continue
            u_rep = min(1.0, L / 14.0)
            self.add_quad((x0, y0, z0), (x1, y1, z0), (x1, y1, z_wall_top), (x0, y0, z_wall_top), wall_mat, u_end=u_rep)

        # Roof cap (ear-clipping via shapely triangulate / fan for simple polygons)
        self._cap_polygon(ring_xy, z1, roof_mat)

        # If parapet > 0, add crisp inner parapet drop & top coping rim!
        if parapet_h > 0.2:
            poly = Polygon(ring_xy)
            inner = poly.buffer(-0.45, join_style=2)
            if isinstance(inner, Polygon) and not inner.is_empty and len(inner.exterior.coords) >= 4:
                ir = list(inner.exterior.coords)[:-1]
                # Cap recessed roof deck at z1 and add coping ring around top
                self._cap_polygon(ir, z1, roof_mat)
                # Subtle outer-to-inner coping bevel
                for i in range(n):
                    j = (i + 1) % n
                    self.add_quad((ring_xy[i][0], ring_xy[i][1], z_wall_top),
                                  (ring_xy[j][0], ring_xy[j][1], z_wall_top),
                                  (ring_xy[j][0], ring_xy[j][1], z1 + 0.05),
                                  (ring_xy[i][0], ring_xy[i][1], z1 + 0.05), "parapet_cap", u_end=0.5)

    def add_hipped_house(self, ring_xy, z_base, z_eave, z_peak, wall_mat, roof_mat):
        """Build a true 3D SoCal house with walls, overhanging eaves, and LiDAR-measured pitched hipped roof!"""
        n = len(ring_xy)
        if n < 3:
            return
        area2 = sum(ring_xy[i][0] * ring_xy[(i + 1) % n][1] - ring_xy[(i + 1) % n][0] * ring_xy[i][1] for i in range(n))
        if area2 < 0:
            ring_xy = list(reversed(ring_xy))

        # 1. Walls (z_base -> z_eave)
        for i in range(n):
            j = (i + 1) % n
            x0, y0 = ring_xy[i]
            x1, y1 = ring_xy[j]
            L = math.hypot(x1 - x0, y1 - y0)
            if L < 0.25:
                continue
            self.add_quad((x0, y0, z_base), (x1, y1, z_base), (x1, y1, z_eave), (x0, y0, z_eave), wall_mat, u_end=min(1.0, L / 12.0))

        # 2. Overhanging eave polygon (+0.45 m outward!) + pitched hipped roof to ridge/peak
        poly = Polygon(ring_xy)
        eave_poly = poly.buffer(0.45, join_style=2)
        if not isinstance(eave_poly, Polygon) or eave_poly.is_empty:
            eave_poly = poly
        eave_ring = list(eave_poly.exterior.coords)[:-1]
        en = len(eave_ring)
        if en < 3:
            return
        ea2 = sum(eave_ring[i][0] * eave_ring[(i + 1) % en][1] - eave_ring[(i + 1) % en][0] * eave_ring[i][1] for i in range(en))
        if ea2 < 0:
            eave_ring = list(reversed(eave_ring))

        # For 4-sided rectangles (classic houses), build an exact textbook hipped roof with true ridge line!
        if en == 4:
            p = eave_ring
            e01 = math.hypot(p[1][0] - p[0][0], p[1][1] - p[0][1])
            e12 = math.hypot(p[2][0] - p[1][0], p[2][1] - p[1][1])
            if e01 >= e12:
                # Ridge runs parallel to edge 0-1 (length = e01 - e12 * 0.72)
                inset = min(e01 * 0.44, e12 * 0.48)
                t0 = inset / max(e01, 1e-3)
                t1 = 1.0 - t0
                mid_a = ((p[0][0] + p[3][0]) * 0.5, (p[0][1] + p[3][1]) * 0.5)
                mid_b = ((p[1][0] + p[2][0]) * 0.5, (p[1][1] + p[2][1]) * 0.5)
                ra = (mid_a[0] + (mid_b[0] - mid_a[0]) * t0, mid_a[1] + (mid_b[1] - mid_a[1]) * t0, z_peak)
                rb = (mid_a[0] + (mid_b[0] - mid_a[0]) * t1, mid_a[1] + (mid_b[1] - mid_a[1]) * t1, z_peak)
                q = [(pt[0], pt[1], z_eave) for pt in p]
                # 2 long trapezoid slopes + 2 triangular hip ends!
                self.add_quad(q[0], q[1], rb, ra, roof_mat, u_end=min(1.0, e01 / 12.0))
                self.add_quad(q[2], q[3], ra, rb, roof_mat, u_end=min(1.0, e01 / 12.0))
                self.add_tri(q[1], q[2], rb, (0.0, 0.0), (1.0, 0.0), (0.5, 1.0), roof_mat)
                self.add_tri(q[3], q[0], ra, (0.0, 0.0), (1.0, 0.0), (0.5, 1.0), roof_mat)
            else:
                inset = min(e12 * 0.44, e01 * 0.48)
                t0 = inset / max(e12, 1e-3)
                t1 = 1.0 - t0
                mid_a = ((p[0][0] + p[1][0]) * 0.5, (p[0][1] + p[1][1]) * 0.5)
                mid_b = ((p[3][0] + p[2][0]) * 0.5, (p[3][1] + p[2][1]) * 0.5)
                ra = (mid_a[0] + (mid_b[0] - mid_a[0]) * t0, mid_a[1] + (mid_b[1] - mid_a[1]) * t0, z_peak)
                rb = (mid_a[0] + (mid_b[0] - mid_a[0]) * t1, mid_a[1] + (mid_b[1] - mid_a[1]) * t1, z_peak)
                q = [(pt[0], pt[1], z_eave) for pt in p]
                self.add_quad(q[1], q[2], rb, ra, roof_mat, u_end=min(1.0, e12 / 12.0))
                self.add_quad(q[3], q[0], ra, rb, roof_mat, u_end=min(1.0, e12 / 12.0))
                self.add_tri(q[0], q[1], ra, (0.0, 0.0), (1.0, 0.0), (0.5, 1.0), roof_mat)
                self.add_tri(q[2], q[3], rb, (0.0, 0.0), (1.0, 0.0), (0.5, 1.0), roof_mat)
        else:
            # Complex L/T-shaped house: slope inward toward centroid peak (or mitered ridge) cleanly!
            c = poly.representative_point()
            apex = (c.x, c.y, z_peak)
            # Check if centroid is inside; build clean hipped roof fan!
            for i in range(en):
                j = (i + 1) % en
                p0 = (eave_ring[i][0], eave_ring[i][1], z_eave)
                p1 = (eave_ring[j][0], eave_ring[j][1], z_eave)
                L = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
                self.add_tri(p0, p1, apex, (0.0, 0.0), (min(1.0, L / 10.0), 0.0), (0.5, 1.0), roof_mat)

    def _cap_polygon(self, ring_xy, z, mat):
        """Ear-clipping triangulation for arbitrary simple CCW polygons (handles L, U, courtyard shapes cleanly!)."""
        pts = list(ring_xy)
        n = len(pts)
        if n < 3:
            return
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        minx, miny = min(xs), min(ys)
        span = max(12.0, max(xs) - minx, max(ys) - miny)

        def uv_of(p):
            return ((p[0] - minx) / span, (p[1] - miny) / span)

        # Fast ear-clipping
        idxs = list(range(n))
        guard = 0
        while len(idxs) > 3 and guard < n * n:
            guard += 1
            clipped = False
            m = len(idxs)
            for k in range(m):
                ia, ib, ic = idxs[(k - 1) % m], idxs[k], idxs[(k + 1) % m]
                a, b, c = pts[ia], pts[ib], pts[ic]
                cross = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
                if cross <= 1e-6:
                    continue
                # Ensure no other vertex lies inside triangle (a, b, c)
                has_inside = False
                for id_o in idxs:
                    if id_o in (ia, ib, ic):
                        continue
                    p = pts[id_o]
                    c1 = (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
                    c2 = (c[0] - b[0]) * (p[1] - b[1]) - (c[1] - b[1]) * (p[0] - b[0])
                    c3 = (a[0] - c[0]) * (p[1] - c[1]) - (a[1] - c[1]) * (p[0] - c[0])
                    if c1 >= 0 and c2 >= 0 and c3 >= 0:
                        has_inside = True
                        break
                if not has_inside:
                    self.add_tri((a[0], a[1], z), (b[0], b[1], z), (c[0], c[1], z), uv_of(a), uv_of(b), uv_of(c), mat)
                    idxs.pop(k)
                    clipped = True
                    break
            if not clipped:
                break
        if len(idxs) == 3:
            a, b, c = pts[idxs[0]], pts[idxs[1]], pts[idxs[2]]
            self.add_tri((a[0], a[1], z), (b[0], b[1], z), (c[0], c[1], z), uv_of(a), uv_of(b), uv_of(c), mat)

    def export_xp12_obj(self, out_obj: str, tex_base: str):
        verts = []
        indices = []
        for (p0, p1, p2), (uv0, uv1, uv2) in self.tris:
            ux, uy, uz = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
            vx, vy, vz = p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2]
            nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
            L = math.sqrt(nx * nx + ny * ny + nz * nz)
            if L < 1e-8:
                continue
            xp_n = (nx / L, nz / L, -ny / L)
            base_idx = len(verts)
            for p, uv in ((p0, uv0), (p1, uv1), (p2, uv2)):
                verts.append((p[0], p[2], -p[1], xp_n[0], xp_n[1], xp_n[2], uv[0], uv[1]))
            # CW winding for X-Plane 12 OBJ8!
            indices.extend([base_idx, base_idx + 2, base_idx + 1])

        with open(out_obj, "w", encoding="utf-8", newline="\n") as f:
            f.write("I\n800\nOBJ\n\n")
            f.write(f"TEXTURE ../textures/{tex_base}.dds\n")
            f.write(f"TEXTURE_NORMAL ../textures/{tex_base}_NML.png\n")
            f.write(f"TEXTURE_LIT ../textures/{tex_base}_LIT.dds\n")
            f.write("NORMAL_METALNESS\n")
            f.write("GLOBAL_specular 1.0\n")
            f.write(f"POINT_COUNTS {len(verts)} 0 0 {len(indices)}\n\n")
            for v in verts:
                f.write(f"VT {v[0]:.3f} {v[1]:.3f} {v[2]:.3f} {v[3]:.3f} {v[4]:.3f} {v[5]:.3f} {v[6]:.4f} {v[7]:.4f}\n")
            f.write("\n")
            for i in range(0, len(indices), 10):
                chunk = indices[i:i + 10]
                if len(chunk) == 10:
                    f.write("IDX10 " + " ".join(str(k) for k in chunk) + "\n")
                else:
                    for k in chunk:
                        f.write(f"IDX {k}\n")
            f.write("\nATTR_LOD 0.0 18000.0\n")
            f.write("ATTR_shiny_rat 1.0\n")
            f.write(f"TRIS 0 {len(indices)}\n")
        return len(indices) // 3


def main():
    global SLICE_DIR, SCENERY_DIR, OBJ_DIR, TEX_DIR, DSF_DIR, PREVIEW_DIR
    global ORTHO_JPG_DIR, ORTHO_MESH_PATH, DSFTOOL, NVCOMPRESS, S, W, N, E

    parser = argparse.ArgumentParser(description="VFRForge LiDAR LoD 2.2 Building Generator for X-Plane 12 (Apache-2.0)")
    parser.add_argument("--bbox", default=f"{S},{W},{N},{E}", help="Bounding box south,west,north,east in WGS84")
    parser.add_argument("--slice-dir", default=SLICE_DIR, help="Directory containing lidar_1m_4x4.npz and osm_buildings_4x4.json")
    parser.add_argument("--out-pack", default=SCENERY_DIR, help="Output XP12 Custom Scenery pack root directory")
    parser.add_argument("--mesh", default=ORTHO_MESH_PATH, help="Optional Ortho4XP Data+LL-NNN.mesh for exact ground clamping")
    parser.add_argument("--ortho-dir", default=ORTHO_JPG_DIR, help="Optional Ortho4XP JPG folder for roof-color sampling")
    parser.add_argument("--dsftool", default=DSFTOOL, help="Path to X-Plane DSFTool executable")
    parser.add_argument("--nvcompress", default=NVCOMPRESS, help="Path to nvcompress executable for DDS compression")
    parser.add_argument("--grid", type=int, default=4, help="Chunk grid size NxN (default: 4 -> 16 chunks)")
    parser.add_argument("--no-sd-heroes", action="store_true", help="Omit San Diego hero landmarks (use for other cities!)")
    args = parser.parse_args()

    S, W, N, E = [float(x.strip()) for x in args.bbox.split(",")]
    SLICE_DIR = args.slice_dir
    SCENERY_DIR = args.out_pack
    OBJ_DIR = os.path.join(SCENERY_DIR, "objects")
    TEX_DIR = os.path.join(SCENERY_DIR, "textures")
    tile_lat, tile_lon = math.floor(0.5 * (S + N)), math.floor(0.5 * (W + E))
    grp_lat, grp_lon = int(math.floor(tile_lat / 10.0) * 10), int(math.floor(tile_lon / 10.0) * 10)
    tile_tag = f"{tile_lat:+03d}{tile_lon:+04d}"
    DSF_DIR = os.path.join(SCENERY_DIR, "Earth nav data", f"{grp_lat:+03d}{grp_lon:+04d}")
    ORTHO_MESH_PATH = args.mesh
    ORTHO_JPG_DIR = args.ortho_dir
    DSFTOOL = args.dsftool
    NVCOMPRESS = args.nvcompress

    for d in (OBJ_DIR, TEX_DIR, DSF_DIR, PREVIEW_DIR):
        os.makedirs(d, exist_ok=True)

    generate_socal_atlas()

    # Load 1m LiDAR rasters
    lid = np.load(os.path.join(SLICE_DIR, "lidar_1m_4x4.npz"))
    ndsm = lid["ndsm"]
    dtm = lid["dtm"] if "dtm" in lid else None
    ux_min = float(lid["ux_min"])
    uy_min = float(lid["uy_min"])
    res = float(lid["res"])
    GH, GW = ndsm.shape
    print(f"Loaded LiDAR 1m nDSM: {GW}x{GH}, max height={float(ndsm.max()):.1f}m")

    # Load OSM footprints
    with open(os.path.join(SLICE_DIR, "osm_buildings_4x4.json"), "r", encoding="utf-8") as f:
        osm = json.load(f)
    nodes = {el["id"]: (el["lat"], el["lon"]) for el in osm["elements"] if el["type"] == "node"}
    ways = [el for el in osm["elements"] if el["type"] == "way" and el.get("tags", {}).get("building")]
    print(f"Loaded {len(ways):,} OSM building footprints in slice.")

    # Auto-detect UTM zone from slice midpoint
    mid_lat, mid_lon = 0.5 * (S + N), 0.5 * (W + E)
    utm_zone = int((mid_lon + 180.0) // 6.0) + 1
    utm_epsg = f"EPSG:{(32600 if mid_lat >= 0 else 32700) + utm_zone}"
    wgs_to_utm = Transformer.from_crs("EPSG:4326", utm_epsg, always_xy=True)
    utm_to_wgs = Transformer.from_crs(utm_epsg, "EPSG:4326", always_xy=True)

    # Load Ortho4XP mesh interpolator (or gracefully fall back to LiDAR bare-earth DTM!)
    if ORTHO_MESH_PATH and os.path.isfile(ORTHO_MESH_PATH):
        elev_interp = build_ortho_mesh_interpolator(ORTHO_MESH_PATH, W, S, E, N)
    elif dtm is not None:
        print("  Ortho4XP .mesh not provided/found — falling back to LiDAR bare-earth DTM for clamping.")
        def elev_interp(pts_ll):
            pts_ll = np.atleast_2d(pts_ll)
            uxs_q, uys_q = wgs_to_utm.transform(pts_ll[:, 0], pts_ll[:, 1])
            ixs = np.clip(((np.asarray(uxs_q) - ux_min) / res).astype(int), 0, GW - 1)
            iys = np.clip(((np.asarray(uys_q) - uy_min) / res).astype(int), 0, GH - 1)
            return dtm[iys, ixs]
    else:
        elev_interp = lambda pts_ll: np.zeros(len(np.atleast_2d(pts_ll)), dtype=np.float64)

    color_sampler = OrthoColorSampler(ORTHO_JPG_DIR) if (ORTHO_JPG_DIR and os.path.isdir(ORTHO_JPG_DIR)) else None
    temple_ux, temple_uy = wgs_to_utm.transform(TEMPLE_LON, TEMPLE_LAT)
    geisel_ux, geisel_uy = wgs_to_utm.transform(-117.237586, 32.881116)

    # NxN grid of 1x1 km chunks
    NGRID = args.grid
    lat_edges = np.linspace(S, N, NGRID + 1)
    lon_edges = np.linspace(W, E, NGRID + 1)
    chunks = {}
    chunk_origins = {}
    for r in range(NGRID):
        for c in range(NGRID):
            clat = 0.5 * (lat_edges[r] + lat_edges[r + 1])
            clon = 0.5 * (lon_edges[c] + lon_edges[c + 1])
            cux, cuy = wgs_to_utm.transform(clon, clat)
            cz = float(elev_interp(clon, clat))
            if np.isnan(cz):
                cz = 100.0
            chunks[(r, c)] = ChunkMesh()
            chunk_origins[(r, c)] = (clat, clon, cux, cuy, cz)

    stats = {"built": 0, "hipped": 0, "flat_parapet": 0, "skipped_temple": 0, "skipped_tiny": 0, "roofs": {}}
    rng = np.random.default_rng(172)

    # Top-down diagnostic map of our reconstructed 4x4 km buildings colored by roof type!
    map_img = Image.new("RGB", (1024, 1024), (22, 28, 36))
    mdraw = ImageDraw.Draw(map_img)
    ROOF_VIS_COL = {
        "roof_terracotta": (215, 110, 68),
        "roof_brown_tile": (165, 128, 92),
        "roof_dark_shingle": (92, 95, 104),
        "roof_white_tpo": (232, 232, 228),
        "roof_solar": (45, 115, 220),
        "roof_gray_gravel": (150, 152, 156),
    }

    for w_el in ways:
        nids = w_el.get("nodes", [])
        if len(nids) < 4:
            continue
        coords_ll = [nodes[nid] for nid in nids if nid in nodes]
        if len(coords_ll) < 4:
            continue
        if coords_ll[0] == coords_ll[-1]:
            coords_ll = coords_ll[:-1]
        if len(coords_ll) < 3:
            continue

        lats = [p[0] for p in coords_ll]
        lons = [p[1] for p in coords_ll]
        blat = sum(lats) / len(lats)
        blon = sum(lons) / len(lons)
        if not (S <= blat <= N and W <= blon <= E):
            continue

        # Convert vertices to UTM meters
        uxs, uys = wgs_to_utm.transform(lons, lats)
        bux = float(np.mean(uxs))
        buy = float(np.mean(uys))

        # Skip Hero Landmark parcels (San Diego Temple + UCSD Geisel Library)
        if math.hypot(bux - temple_ux, buy - temple_uy) < 62.0 or math.hypot(bux - geisel_ux, buy - geisel_uy) < 46.0:
            stats["skipped_temple"] += 1
            continue

        poly_utm = Polygon(zip(uxs, uys))
        if not poly_utm.is_valid:
            poly_utm = poly_utm.buffer(0)
        if isinstance(poly_utm, MultiPolygon):
            poly_utm = max(poly_utm.geoms, key=lambda g: g.area)
        if not isinstance(poly_utm, Polygon) or poly_utm.area < 24.0:
            stats["skipped_tiny"] += 1
            continue

        # Simplify jagged OSM nodes slightly (0.35 m tolerance keeps crisp corners while cutting excess tris)
        poly_s = poly_utm.simplify(0.35, preserve_topology=True)
        if not isinstance(poly_s, Polygon) or poly_s.is_empty:
            continue
        ring_utm = list(poly_s.exterior.coords)[:-1]
        if len(ring_utm) < 3:
            continue

        # Sample LiDAR 1m nDSM inside building bbox
        minx, miny, maxx, maxy = poly_s.bounds
        ix0 = max(0, int(math.floor((minx - ux_min) / res)))
        ix1 = min(GW - 1, int(math.ceil((maxx - ux_min) / res)))
        iy0 = max(0, int(math.floor((miny - uy_min) / res)))
        iy1 = min(GH - 1, int(math.ceil((maxy - uy_min) / res)))
        sub = ndsm[iy0:iy1 + 1, ix0:ix1 + 1]
        if sub.size == 0:
            continue
        vals = sub[sub > 2.2]
        if vals.size < 3:
            # Fallback if building built after 2014 LiDAR (use OSM levels or default 5.5m)
            tags = w_el.get("tags", {})
            lvls = 0.0
            try:
                lvls = float(str(tags.get("building:levels", "0")).split(";")[0])
            except ValueError:
                pass
            h_eave = max(3.6, lvls * 3.2) if lvls > 0 else 4.2
            h_med = h_eave + 1.0
            h_peak = h_eave + 1.8
        else:
            h_eave = float(np.percentile(vals, 30))
            h_med = float(np.percentile(vals, 60))
            h_peak = float(np.percentile(vals, 95))
            # Clamp crazy tree-overhang spikes on small houses
            if poly_s.area < 350.0 and h_peak > h_eave + 4.5:
                h_peak = h_eave + 2.6
            if h_eave < 2.8:
                h_eave = max(2.8, h_med - 1.5)
            h_peak = max(h_peak, h_eave + 0.4)

        # Assign to 1x1 km chunk
        cr = min(NGRID - 1, max(0, int((blat - S) / (N - S) * NGRID)))
        cc = min(NGRID - 1, max(0, int((blon - W) / (E - W) * NGRID)))
        clat, clon, cux, cuy, cz = chunk_origins[(cr, cc)]
        mesh = chunks[(cr, cc)]

        # Exact Ortho4XP ground elevation at building corners (use min corner so never floats!)
        b_lons, b_lats = utm_to_wgs.transform([p[0] for p in ring_utm], [p[1] for p in ring_utm])
        corner_zs = elev_interp(np.column_stack([b_lons, b_lats]))
        valid_cz = corner_zs[~np.isnan(corner_zs)]
        b_ground = float(np.min(valid_cz)) if valid_cz.size > 0 else cz
        dz = b_ground - cz  # exact offset relative to chunk origin!
        z_base = dz - 4.5   # 4.5m sunken slope skirt

        # Local meters relative to chunk origin
        ring_local = [(p[0] - cux, p[1] - cuy) for p in ring_utm]

        # Classify building type & wall/roof materials from OSM tags + LiDAR height + Ortho RGB!
        tags = w_el.get("tags", {})
        btag = str(tags.get("building", "yes")).lower()
        area = poly_s.area
        is_res = (
            btag in ("house", "detached", "residential", "semidetached_house", "terrace", "bungalow", "villa")
            or (btag == "yes" and area < 520.0 and h_peak < 11.5)
        )

        rgb = color_sampler.sample_rgb(blat, blon) if color_sampler is not None else None
        roof_mat = classify_roof_from_rgb(rgb, is_res, h_med, area)
        stats["roofs"][roof_mat] = stats["roofs"].get(roof_mat, 0) + 1

        if h_peak >= 19.0:
            wall_mat = "wall_utc_glass" if (area > 600.0 or btag in ("office", "commercial", "hotel")) else "wall_apartments"
        elif is_res:
            # Deterministic SoCal stucco palette variation per building
            h_hash = int(w_el["id"]) % 3
            wall_mat = ("wall_stucco_cream", "wall_stucco_peach", "wall_stucco_coastal")[h_hash]
        elif btag in ("apartments", "dormitory"):
            wall_mat = "wall_apartments"
        elif btag in ("university", "school", "college", "hospital"):
            wall_mat = "wall_ucsd_concrete"
        elif btag in ("retail", "supermarket"):
            wall_mat = "wall_retail"
        elif area > 1800.0 and h_med < 12.0:
            wall_mat = "wall_industrial"
        else:
            wall_mat = "wall_ucsd_concrete" if h_med > 10.0 else "wall_stucco_cream"

        # Choose LoD 2.2 roof geometry!
        roof_rise = h_peak - h_eave
        use_hipped = (
            is_res
            and area < 1200.0
            and h_peak < 14.0
            and roof_mat in ("roof_terracotta", "roof_brown_tile", "roof_dark_shingle", "roof_solar")
        )
        if use_hipped:
            # Ensure pleasing realistic SoCal roof pitch (1.4m to 3.4m rise)
            pitch_rise = max(1.3, min(3.4, roof_rise if roof_rise > 0.9 else 1.8))
            mesh.add_hipped_house(ring_local, z_base, dz + h_eave, dz + h_eave + pitch_rise, wall_mat, roof_mat)
            stats["hipped"] += 1
        else:
            parapet = 0.85 if area > 220.0 else 0.45
            mesh.add_extruded_poly(ring_local, z_base, dz + h_med, wall_mat, roof_mat, parapet_h=parapet)
            stats["flat_parapet"] += 1

            # Add realistic 3D rooftop mechanical penthouse / HVAC units on commercial/tower roofs!
            if area > 400.0 and h_med >= 5.0:
                rp = poly_s.representative_point()
                rx, ry = rp.x - cux, rp.y - cuy
                # If LiDAR shows a real stepped upper penthouse (>3m taller), build it!
                if h_peak - h_med > 3.0 and area > 700.0:
                    pent = poly_s.buffer(-min(6.0, math.sqrt(area) * 0.22), join_style=2)
                    if isinstance(pent, Polygon) and not pent.is_empty and pent.area > 60.0:
                        pring = [(p[0] - cux, p[1] - cuy) for p in list(pent.exterior.coords)[:-1]]
                        mesh.add_extruded_poly(pring, dz + h_med - 0.5, dz + h_peak, wall_mat, roof_mat, parapet_h=0.5)
                else:
                    # Place 1-2 crisp galvanized HVAC boxes on roof deck
                    hw = min(4.2, max(1.8, math.sqrt(area) * 0.08))
                    mesh.add_box(rx, ry, hw, hw * 0.7, 0.0, dz + h_med, dz + h_med + 1.4, "hvac_metal", "hvac_metal")

        stats["built"] += 1

        # Draw on diagnostic 4x4 km roof-classification map
        mpts = [((lo - W) / (E - W) * 1023, (N - la) / (N - S) * 1023) for la, lo in coords_ll]
        if len(mpts) >= 3:
            mdraw.polygon(mpts, fill=ROOF_VIS_COL.get(roof_mat, (180, 180, 180)))

    # Mark Hero San Diego Temple on diagnostic map
    tx_m = int((TEMPLE_LON - W) / (E - W) * 1023)
    ty_m = int((N - TEMPLE_LAT) / (N - S) * 1023)
    mdraw.ellipse((tx_m - 12, ty_m - 12, tx_m + 12, ty_m + 12), fill=(255, 255, 255), outline=(255, 215, 0), width=3)
    mdraw.text((tx_m + 16, ty_m - 6), "SAN DIEGO TEMPLE (HERO)", fill=(255, 240, 120))
    map_out = os.path.join(PREVIEW_DIR, "VFRForge_4x4_roof_map.png")
    map_img.save(map_out)

    print("\n=== VFRForge 4x4 km Build Stats ===")
    print(f"  Buildings generated: {stats['built']:,} (hipped SoCal roofs={stats['hipped']:,}, flat+parapet+HVAC={stats['flat_parapet']:,})")
    print(f"  Skipped (Temple parcel={stats['skipped_temple']}, tiny<24m2={stats['skipped_tiny']})")
    print(f"  Ortho-sampled roof breakdown: {stats['roofs']}")

    # Export batched 1x1 km XP12 OBJ8 chunks & assemble DSF!
    dsf_txt_path = os.path.join(PREVIEW_DIR, f"{tile_tag}.txt")
    dsf_out_path = os.path.join(DSF_DIR, f"{tile_tag}.dsf")

    if args.no_sd_heroes:
        obj_defs = []
        obj_placements = []
    else:
        obj_defs = [
            "objects/SD_California_Temple.obj",
            "objects/SD_Snapdragon_Stadium.obj",
            "objects/SD_Geisel_Library.obj",
            "objects/SD_MtSoledad_Cross.obj",
            "objects/SD_Scripps_Pier.obj",
            "objects/SD_SeaWorld_Skytower.obj",
            "objects/SD_Del_Mar_Racetrack.obj",
            "objects/SD_Balboa_California_Tower.obj",
            "objects/SD_Petco_Park.obj",
            "objects/SD_Convention_Center.obj",
            "objects/SD_Ocean_Beach_Pier.obj",
            "objects/SD_Crystal_Pier.obj",
        ]
        obj_placements = [
            (TEMPLE_LON, TEMPLE_LAT, TEMPLE_HDG, 0),          # San Diego California Temple (I-5 / UTC)
            (-117.122850, 32.784450, 0.0, 1),                 # Snapdragon Stadium (Mission Valley)
            (-117.237586, 32.881116, 0.0, 2),                 # UCSD Geisel Library (La Jolla)
            (-117.244694, 32.839833, 0.0, 3),                 # Mt. Soledad Veterans Memorial Cross
            (-117.254000, 32.866940, 15.0, 4),                # Scripps Pier (285 deg WNW into Pacific)
            (-117.229170, 32.765560, 0.0, 5),                 # SeaWorld Skytower (Mission Bay)
            (-117.262300, 32.976500, 22.0, 6),                # Del Mar Racetrack Grandstand (North County Coast)
            (-117.152300, 32.731530, 0.0, 7),                 # Balboa Park California Tower & Dome (KSAN RWY 27 final)
            (-117.156600, 32.707300, 18.0, 8),                # Petco Park & Western Metal Supply Co. (East Village)
            (-117.163100, 32.706800, 130.0, 9),               # San Diego Convention Center Sails Pavilion (Bayfront)
            (-117.254600, 32.749500, 170.0, 10),              # Ocean Beach Pier (600 m T-pier, KSAN RWY 27 dep)
            (-117.256400, 32.796300, 175.0, 11),              # Crystal Pier & Cape Cod Cottages (Pacific Beach)
        ]

    total_tris = 0
    for r in range(NGRID):
        for c in range(NGRID):
            mesh = chunks[(r, c)]
            if not mesh.tris:
                continue
            name = f"VFRForge_4x4_r{r}_c{c}.obj"
            out_obj = os.path.join(OBJ_DIR, name)
            ntris = mesh.export_xp12_obj(out_obj, "SoCal_Regional_Atlas")
            total_tris += ntris
            clat, clon, _, _, _ = chunk_origins[(r, c)]
            idx = len(obj_defs)
            obj_defs.append(f"objects/{name}")
            obj_placements.append((clon, clat, 0.0, idx))
            print(f"  Chunk r{r}_c{c}: {ntris:,} tris at ({clat:.5f}, {clon:.5f})")

    print(f"Total batched triangles: {total_tris:,} ({len(obj_defs)} OBJ8 definitions)")

    # Write DSF text (pure overlay + tight exclusion zones for Lego buildings inside slice box!)
    # Note: We exclude ONLY objects & facades (NOT forests, NOT networks!) so X-World XP12 3D trees & roads stay intact!
    with open(dsf_txt_path, "w", encoding="utf-8", newline="\n") as f:
        f.write("I\n800\nDSF2TEXT\n\n")
        f.write("PROPERTY sim/planet earth\n")
        f.write("PROPERTY sim/overlay 1\n")
        f.write(f"PROPERTY sim/west {tile_lon}\n")
        f.write(f"PROPERTY sim/east {tile_lon + 1}\n")
        f.write(f"PROPERTY sim/north {tile_lat + 1}\n")
        f.write(f"PROPERTY sim/south {tile_lat}\n")
        f.write(f"PROPERTY sim/exclude_obj {W:.6f}/{S:.6f}/{E:.6f}/{N:.6f}\n")
        f.write(f"PROPERTY sim/exclude_fac {W:.6f}/{S:.6f}/{E:.6f}/{N:.6f}\n")
        if not args.no_sd_heroes:
            # Exclude forest strictly on the Temple's 70m plaza so no stray tree pokes through the Temple!
            f.write(f"PROPERTY sim/exclude_for {TEMPLE_LON-0.0007:.6f}/{TEMPLE_LAT-0.0005:.6f}/{TEMPLE_LON+0.0007:.6f}/{TEMPLE_LAT+0.0005:.6f}\n")
            # Exclude legacy demolished Qualcomm Stadium & trees on Snapdragon Stadium footprint (Mission Valley)
            f.write("PROPERTY sim/exclude_obj -117.125200/32.782400/-117.118000/32.786600\n")
            f.write("PROPERTY sim/exclude_fac -117.125200/32.782400/-117.118000/32.786600\n")
            f.write("PROPERTY sim/exclude_for -117.124200/32.783200/-117.121400/32.785700\n")
            # Tight exclusions for Mt. Soledad Cross, SeaWorld Skytower & Del Mar Racetrack
            f.write("PROPERTY sim/exclude_obj -117.245200/32.839400/-117.244200/32.840300\n")
            f.write("PROPERTY sim/exclude_for -117.245100/32.839500/-117.244300/32.840200\n")
            f.write("PROPERTY sim/exclude_obj -117.229700/32.765100/-117.228600/32.766000\n")
            f.write("PROPERTY sim/exclude_obj -117.263600/32.975600/-117.261000/32.977300\n")
            f.write("PROPERTY sim/exclude_fac -117.263600/32.975600/-117.261000/32.977300\n")
            # Tight exclusions for Batch 2 TAC landmarks (Balboa Tower, Petco Park, Convention Center)
            f.write("PROPERTY sim/exclude_obj -117.152800/32.731100/-117.151800/32.731900\n")
            f.write("PROPERTY sim/exclude_fac -117.152800/32.731100/-117.151800/32.731900\n")
            f.write("PROPERTY sim/exclude_obj -117.158000/32.706100/-117.155200/32.708500\n")
            f.write("PROPERTY sim/exclude_fac -117.158000/32.706100/-117.155200/32.708500\n")
            f.write("PROPERTY sim/exclude_obj -117.165600/32.705200/-117.160600/32.708400\n")
            f.write("PROPERTY sim/exclude_fac -117.165600/32.705200/-117.160600/32.708400\n")
        f.write("\n")
        for od in obj_defs:
            f.write(f"OBJECT_DEF {od}\n")
        f.write("\n")
        for lon_p, lat_p, hdg_p, idx_p in obj_placements:
            f.write(f"OBJECT {idx_p} {lon_p:.7f} {lat_p:.7f} {hdg_p:.2f}\n")

    # Compile to binary DSF using DSFTool!
    res = subprocess.run([DSFTOOL, "--text2dsf", dsf_txt_path, dsf_out_path], capture_output=True, text=True)
    print("DSFTool stdout:", res.stdout.strip())
    if res.returncode != 0:
        print("DSFTool stderr:", res.stderr.strip())
        raise RuntimeError("DSFTool failed!")
    print(f"Compiled X-Plane 12 DSF overlay: {dsf_out_path} ({os.path.getsize(dsf_out_path):,} bytes)")
    print(f"Saved diagnostic 4x4 km roof map: {map_out}")


if __name__ == "__main__":
    main()

