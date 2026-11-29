#!/usr/bin/env python3
"""
Apache-2.0 Builder for San Diego VFR Bay Tour Optional Pack (4 Iconic Bay Heroes):
  1. SD_USS_Midway             (32.71370, -117.17510) - 296 m CV-41 aircraft carrier museum at Navy Pier
  2. SD_Coronado_Bridge        (32.68970, -117.15250) - 3.4 km curved 200 ft arched blue-steel bay bridge
  3. SD_Hotel_Del_Coronado     (32.68090, -117.17840) - 1888 Queen Anne Victorian resort & red conical turrets
  4. SD_Point_Loma_Lighthouse  (32.67167, -117.24111) - 1855 Cape Cod whitewashed lighthouse & black lantern dome

Installed into its own modular scenery pack (`scenery_pack/SanDiego_VFR_BayTour_Optional/`)
so pilots WITHOUT custom KSAN/KNZY packs get the complete San Diego Bay Tour, while pilots
WITH custom KSAN/KNZY packs can keep zero-overlap separation.

Clean-room original geometry & procedural 2K PBR/NML/LIT texture atlas.
Licensed under the Apache License, Version 2.0 (see LICENSE).
"""
import math
import os
import subprocess
import numpy as np
from PIL import Image

ROOT = r"C:\Users\rpcra\SanDiego_VFR_Landmarks"
SCENERY_DIR = os.path.join(ROOT, "scenery_pack", "SanDiego_VFR_BayTour_Optional")
OBJ_DIR = os.path.join(SCENERY_DIR, "objects")
TEX_DIR = os.path.join(SCENERY_DIR, "textures")
DSF_DIR = os.path.join(SCENERY_DIR, "Earth nav data", "+30-120")
BLENDER_DIR = os.path.join(ROOT, "blender_src")
PREVIEW_DIR = r"C:\Users\rpcra\.gemini\antigravity-cli\brain\daa4a84c-625b-495a-852d-5ba0d4316570\scratch\VFRForge_preview"
NVCOMPRESS = r"E:\Ortho4XP\Utils\win\nvcompress\nvcompress.exe"
DSFTOOL = r"E:\Ortho4XP\Utils\win\DSFTool.exe"

for d in (OBJ_DIR, TEX_DIR, DSF_DIR, BLENDER_DIR, PREVIEW_DIR):
    os.makedirs(d, exist_ok=True)

# 2048x2048 PBR Atlas (4x4 grid of 512px material tiles)
ATLAS_CELLS = {
    # Row 3
    "carrier_deck":      (0, 3),  # Non-skid charcoal flight deck w/ crisp white/yellow catapult & landing markings
    "navy_hull":         (1, 3),  # Haze-gray US Navy steel hull plates w/ subtle waterline rust & portholes
    "island_steel":      (2, 3),  # Haze-gray carrier island superstructure w/ bridge windows & bold white "41"
    "aircraft_gray":     (3, 3),  # Naval aviation light gull gray & dark canopy accents (deck museum aircraft)
    # Row 2
    "bridge_blue":       (0, 2),  # Iconic Coronado Bridge pale sky-blue painted box-girder steel spans
    "bridge_concrete":   (1, 2),  # Sculpted warm-gray concrete twin portal piers & approach viaducts
    "bridge_roadway":    (2, 2),  # 5-lane highway asphalt deck w/ crisp lane stripes & concrete jersey barriers
    "dark_steel":        (3, 2),  # Radar masts, cast-iron lighthouse lantern gallery, cranes, cables
    # Row 1
    "victorian_wall":    (0, 1),  # Hotel del Coronado crisp white wood clapboard & crimson-trimmed Victorian windows
    "hotel_del_red":     (1, 1),  # Iconic vibrant Hotel del Coronado painted red wood-shingle roofs & conical turrets
    "courtyard_lawn":    (2, 1),  # Lush Hotel del Coronado courtyard lawn & coastal palms
    "pier_concrete":     (3, 1),  # Navy Pier concrete deck & coastal terrace
    # Row 0
    "white_stucco":      (0, 0),  # Bright whitewashed Point Loma Lighthouse masonry & tower
    "red_shingle_dark":  (1, 0),  # Historic Point Loma Lighthouse weathered terracotta-red roof shingles
    "lighthouse_lens":   (2, 0),  # Glowing warm golden Fresnel lighthouse lantern glass
    "gold_brass":        (3, 0),  # Brass finial & maritime accents
}


def cell_uv(mat_name, u, v):
    col, row = ATLAS_CELLS[mat_name]
    pad = 0.008
    u0, u1 = col * 0.25 + pad, (col + 1) * 0.25 - pad
    v0, v1 = row * 0.25 + pad, (row + 1) * 0.25 - pad
    return (u0 + max(0.0, min(1.0, u)) * (u1 - u0), v0 + max(0.0, min(1.0, v)) * (v1 - v0))


def fbm(h, w, rng, octaves=(2, 8, 24, 64)):
    acc = np.zeros((h, w), dtype=np.float32)
    amp = 0.5
    for sc in octaves:
        sh, sw = max(2, h // sc), max(2, w // sc)
        s = rng.normal(0.0, 1.0, (sh, sw)).astype(np.float32)
        up = np.asarray(Image.fromarray(s, mode="F").resize((w, h), Image.BILINEAR), dtype=np.float32)
        acc += up * amp
        amp *= 0.55
    return acc / max(1e-5, np.std(acc))


def generate_baytour_atlas():
    S, C = 2048, 512
    rng = np.random.default_rng(1945)
    alb = np.zeros((S, S, 3), dtype=np.float32)
    nml = np.full((S, S, 4), [128.0, 128.0, 0.0, 44.0], dtype=np.float32)
    lit = np.zeros((S, S, 3), dtype=np.float32)

    def sl(name):
        col, row_b = ATLAS_CELLS[name]
        x0, y0 = col * C, (3 - row_b) * C
        return slice(y0, y0 + C), slice(x0, x0 + C)

    v = np.linspace(1.0, 0.0, C)[:, None]
    u = np.linspace(0.0, 1.0, C)[None, :]

    # 1. carrier_deck (Dark non-skid flight deck w/ crisp white landing strip & yellow foul lines!)
    ys, xs = sl("carrier_deck")
    m = fbm(C, C, rng)
    base_d = 56.0 + m * 8.0
    center_dash = (np.abs(u - 0.50) < 0.015) & (((v * 14.0) % 1.0) > 0.35)
    edge_w = (np.abs(u - 0.14) < 0.012) | (np.abs(u - 0.86) < 0.012)
    foul_y = (np.abs(u - 0.24) < 0.010) | (np.abs(u - 0.76) < 0.010)
    alb[ys, xs, 0] = np.where(center_dash | edge_w, 234.0, np.where(foul_y, 236.0, base_d))
    alb[ys, xs, 1] = np.where(center_dash | edge_w, 234.0, np.where(foul_y, 194.0, base_d + 2.0))
    alb[ys, xs, 2] = np.where(center_dash | edge_w, 230.0, np.where(foul_y, 44.0, base_d + 6.0))
    nml[ys, xs, 3] = 28.0
    lit[ys, xs] = np.where((center_dash | edge_w | foul_y)[:, :, None], 115.0, 26.0)

    # 2. navy_hull (Haze-gray US Navy steel plating w/ subtle riveted panels & dark red anti-fouling boot topping)
    ys, xs = sl("navy_hull")
    m = fbm(C, C, rng)
    seam = (((u * 12.0) % 1.0) < 0.025) | (((v * 8.0) % 1.0) < 0.03)
    waterline = v < 0.16
    alb[ys, xs, 0] = np.where(waterline, 118.0, np.clip(124.0 + m * 8.0 - seam * 14.0, 0, 255))
    alb[ys, xs, 1] = np.where(waterline, 44.0,  np.clip(132.0 + m * 8.0 - seam * 14.0, 0, 255))
    alb[ys, xs, 2] = np.where(waterline, 42.0,  np.clip(142.0 + m * 8.0 - seam * 14.0, 0, 255))
    nml[ys, xs, 2] = 68.0
    nml[ys, xs, 3] = 64.0
    lit[ys, xs] = 16.0

    # 3. island_steel (Carrier island haze-gray + dark bridge glass windows + glowing night bridge!)
    ys, xs = sl("island_steel")
    m = fbm(C, C, rng)
    bridge = (v > 0.62) & (v < 0.78) & (u > 0.14) & (u < 0.86)
    pri_fly = (v > 0.80) & (v < 0.90) & (u > 0.24) & (u < 0.76)
    num_band = (v > 0.25) & (v < 0.52) & (u > 0.30) & (u < 0.70)
    # Crisp block "41" graphic on island side
    d4 = num_band & (
        ((u > 0.33) & (u < 0.37) & (v > 0.37)) |
        ((u > 0.33) & (u < 0.47) & (v > 0.36) & (v < 0.40)) |
        ((u > 0.43) & (u < 0.47))
    )
    d1 = num_band & ((u > 0.57) & (u < 0.62))
    is_num = d4 | d1
    alb[ys, xs, 0] = np.where(bridge | pri_fly, 32.0, np.where(is_num, 244.0, 128.0 + m * 7.0))
    alb[ys, xs, 1] = np.where(bridge | pri_fly, 42.0, np.where(is_num, 244.0, 136.0 + m * 7.0))
    alb[ys, xs, 2] = np.where(bridge | pri_fly, 52.0, np.where(is_num, 246.0, 146.0 + m * 7.0))
    nml[ys, xs, 3] = np.where(bridge | pri_fly, 235.0, 58.0)
    lit[ys, xs, 0] = np.where(bridge | pri_fly, 235.0, np.where(is_num, 210.0, 32.0))
    lit[ys, xs, 1] = np.where(bridge | pri_fly, 180.0, np.where(is_num, 210.0, 34.0))
    lit[ys, xs, 2] = np.where(bridge | pri_fly, 110.0, np.where(is_num, 215.0, 38.0))

    # 4. aircraft_gray (Light gull gray naval display aircraft on flight deck)
    ys, xs = sl("aircraft_gray")
    m = fbm(C, C, rng)
    for ch, base in enumerate([196.0, 200.0, 206.0]):
        alb[ys, xs, ch] = np.clip(base + m * 6.0, 0, 255)
    nml[ys, xs, 3] = 128.0
    lit[ys, xs] = 28.0

    # 5. bridge_blue (Iconic San Diego-Coronado Bridge sky-blue painted steel box girder!)
    ys, xs = sl("bridge_blue")
    m = fbm(C, C, rng)
    rib = (((u * 16.0) % 1.0) < 0.04).astype(np.float32)
    ao = 0.82 + 0.18 * np.clip(v / 0.16, 0, 1)
    alb[ys, xs, 0] = np.clip((104.0 + m * 7.0 - rib * 16.0) * ao, 0, 255)
    alb[ys, xs, 1] = np.clip((152.0 + m * 7.0 - rib * 16.0) * ao, 0, 255)
    alb[ys, xs, 2] = np.clip((188.0 + m * 7.0 - rib * 16.0) * ao, 0, 255)
    nml[ys, xs, 2] = 95.0
    nml[ys, xs, 3] = 110.0
    lit[ys, xs, 0] = 48.0 * ao
    lit[ys, xs, 1] = 84.0 * ao
    lit[ys, xs, 2] = 128.0 * ao

    # 6. bridge_concrete (Sculpted light-gray concrete portal towers)
    ys, xs = sl("bridge_concrete")
    m = fbm(C, C, rng)
    ao = 0.78 + 0.22 * np.clip(v / 0.14, 0, 1)
    for ch, base in enumerate([198.0, 198.0, 194.0]):
        alb[ys, xs, ch] = np.clip((base + m * 9.0) * ao, 0, 255)
    nml[ys, xs, 3] = 36.0
    lit[ys, xs] = 38.0 * ao

    # 7. bridge_roadway (5-lane asphalt deck + crisp white/yellow lane stripes)
    ys, xs = sl("bridge_roadway")
    m = fbm(C, C, rng)
    b = 72.0 + m * 7.0
    curb = (u < 0.08) | (u > 0.92)
    yl = np.abs(u - 0.50) < 0.012
    wl = ((np.abs(u - 0.28) < 0.010) | (np.abs(u - 0.72) < 0.010)) & (((v * 16.0) % 1.0) > 0.45)
    alb[ys, xs, 0] = np.where(curb, 188.0, np.where(yl, 232.0, np.where(wl, 232.0, b)))
    alb[ys, xs, 1] = np.where(curb, 186.0, np.where(yl, 192.0, np.where(wl, 232.0, b)))
    alb[ys, xs, 2] = np.where(curb, 180.0, np.where(yl, 46.0,  np.where(wl, 230.0, b + 3.0)))
    nml[ys, xs, 3] = 28.0
    lit[ys, xs, 0] = np.where(curb | yl | wl, 140.0, 48.0)
    lit[ys, xs, 1] = np.where(curb | yl | wl, 118.0, 40.0)
    lit[ys, xs, 2] = np.where(curb | yl | wl, 74.0,  26.0)

    # 8. dark_steel
    ys, xs = sl("dark_steel")
    m = fbm(C, C, rng)
    for ch, base in enumerate([44.0, 48.0, 54.0]):
        alb[ys, xs, ch] = np.clip(base + m * 5.0, 0, 255)
    nml[ys, xs, 2] = 175.0
    nml[ys, xs, 3] = 148.0
    lit[ys, xs] = 12.0

    # 9. victorian_wall (Hotel del Coronado crisp white clapboard + crimson-sash windows!)
    ys, xs = sl("victorian_wall")
    clap = 1.0 - 0.05 * (((v * 44.0) % 1.0) < 0.18).astype(np.float32)
    ao = (0.76 + 0.24 * np.clip(v / 0.12, 0, 1)) * (0.80 + 0.20 * np.clip((1 - v) / 0.10, 0, 1))
    img = np.zeros((C, C, 3), dtype=np.float32)
    for ch, base in enumerate([238.0, 235.0, 228.0]):
        img[:, :, ch] = base * clap * ao
    lit_c = np.zeros((C, C, 3), dtype=np.float32)
    nml_c = np.full((C, C, 4), [128.0, 128.0, 0.0, 50.0], dtype=np.float32)
    for fl in range(3):
        for co in range(5):
            v0, v1 = fl / 3.0 + 0.07, fl / 3.0 + 0.25
            u0, u1 = co / 5.0 + 0.045, co / 5.0 + 0.155
            win = (v >= v0) & (v <= v1) & (u >= u0) & (u <= u1)
            trim = (v >= v0 - 0.014) & (v <= v1 + 0.014) & (u >= u0 - 0.014) & (u <= u1 + 0.014) & (~win)
            img[:, :, 0] = np.where(trim, 168.0, np.where(win, 54.0, img[:, :, 0]))
            img[:, :, 1] = np.where(trim, 36.0,  np.where(win, 66.0, img[:, :, 1]))
            img[:, :, 2] = np.where(trim, 38.0,  np.where(win, 78.0, img[:, :, 2]))
            nml_c[:, :, 3] = np.where(win, 225.0, nml_c[:, :, 3])
            if rng.random() < 0.78:
                lit_c[:, :, 0] = np.where(win, 250.0, lit_c[:, :, 0])
                lit_c[:, :, 1] = np.where(win, 206.0, lit_c[:, :, 1])
                lit_c[:, :, 2] = np.where(win, 134.0, lit_c[:, :, 2])
    lit_c[:, :, 0] = np.maximum(lit_c[:, :, 0], 68.0 * ao)
    lit_c[:, :, 1] = np.maximum(lit_c[:, :, 1], 56.0 * ao)
    lit_c[:, :, 2] = np.maximum(lit_c[:, :, 2], 42.0 * ao)
    alb[ys, xs] = np.clip(img, 0, 255)
    nml[ys, xs] = nml_c
    lit[ys, xs] = np.clip(lit_c, 0, 255)

    # 10. hotel_del_red (Signature vibrant crimson-red Queen Anne shingle roofs & turrets!)
    ys, xs = sl("hotel_del_red")
    m = fbm(C, C, rng)
    sh = (0.86 + 0.14 * ((v * 38.0) % 1.0)) * (0.93 + 0.07 * np.sin(u * math.pi * 50.0))
    alb[ys, xs, 0] = np.clip((188.0 + m * 10.0) * sh, 0, 255)
    alb[ys, xs, 1] = np.clip((44.0 + m * 6.0) * sh, 0, 255)
    alb[ys, xs, 2] = np.clip((42.0 + m * 6.0) * sh, 0, 255)
    nml[ys, xs, 1] = np.clip(128.0 + np.cos(v * math.pi * 76.0) * 24.0, 72, 184)
    nml[ys, xs, 3] = 44.0
    lit[ys, xs, 0] = 68.0
    lit[ys, xs, 1] = 22.0
    lit[ys, xs, 2] = 18.0

    # 11. courtyard_lawn
    ys, xs = sl("courtyard_lawn")
    m = fbm(C, C, rng)
    alb[ys, xs, 0] = np.clip(58.0 + m * 10.0, 0, 255)
    alb[ys, xs, 1] = np.clip(116.0 + m * 14.0, 0, 255)
    alb[ys, xs, 2] = np.clip(54.0 + m * 8.0, 0, 255)
    nml[ys, xs, 3] = 24.0
    lit[ys, xs] = 12.0

    # 12. pier_concrete
    ys, xs = sl("pier_concrete")
    m = fbm(C, C, rng)
    for ch, base in enumerate([190.0, 188.0, 182.0]):
        alb[ys, xs, ch] = np.clip(base + m * 10.0, 0, 255)
    nml[ys, xs, 3] = 34.0
    lit[ys, xs] = 32.0

    # 13. white_stucco
    ys, xs = sl("white_stucco")
    m = fbm(C, C, rng)
    for ch, base in enumerate([238.0, 236.0, 230.0]):
        alb[ys, xs, ch] = np.clip(base + m * 5.0, 0, 255)
    nml[ys, xs, 3] = 48.0
    lit[ys, xs] = 110.0

    # 14. red_shingle_dark
    ys, xs = sl("red_shingle_dark")
    m = fbm(C, C, rng)
    sh = 0.88 + 0.12 * ((v * 34.0) % 1.0)
    alb[ys, xs, 0] = np.clip((146.0 + m * 10.0) * sh, 0, 255)
    alb[ys, xs, 1] = np.clip((58.0 + m * 7.0) * sh, 0, 255)
    alb[ys, xs, 2] = np.clip((48.0 + m * 6.0) * sh, 0, 255)
    nml[ys, xs, 3] = 38.0
    lit[ys, xs] = 16.0

    # 15. lighthouse_lens
    ys, xs = sl("lighthouse_lens")
    alb[ys, xs, 0] = 250.0
    alb[ys, xs, 1] = 224.0
    alb[ys, xs, 2] = 148.0
    nml[ys, xs, 3] = 240.0
    lit[ys, xs, 0] = 255.0
    lit[ys, xs, 1] = 220.0
    lit[ys, xs, 2] = 128.0

    # 16. gold_brass
    ys, xs = sl("gold_brass")
    alb[ys, xs, 0] = 216.0
    alb[ys, xs, 1] = 178.0
    alb[ys, xs, 2] = 74.0
    nml[ys, xs, 2] = 215.0
    nml[ys, xs, 3] = 200.0
    lit[ys, xs] = 64.0

    base_name = "SD_BayTour_Atlas"
    alb_png = os.path.join(TEX_DIR, f"{base_name}.png")
    nml_png = os.path.join(TEX_DIR, f"{base_name}_NML.png")
    lit_png = os.path.join(TEX_DIR, f"{base_name}_LIT.png")
    Image.fromarray(alb.astype(np.uint8), "RGB").save(alb_png)
    Image.fromarray(nml.astype(np.uint8), "RGBA").save(nml_png)
    Image.fromarray(lit.astype(np.uint8), "RGB").save(lit_png)

    for src, flag in [(alb_png, "-bc1"), (lit_png, "-bc1")]:
        dst = src.replace(".png", ".dds")
        if os.path.isfile(NVCOMPRESS):
            subprocess.run([NVCOMPRESS, flag, "-fast", src, dst], check=True, stdout=subprocess.DEVNULL)
    print(f"Generated 2K PBR/NML/LIT atlas: {base_name}")
    return base_name


class BayMesh:
    def __init__(self, name):
        self.name = name
        self.tris = []
        self.lights = []

    def add_tri(self, p0, p1, p2, uv0, uv1, uv2, mat):
        self.tris.append(((p0, p1, p2), (cell_uv(mat, *uv0), cell_uv(mat, *uv1), cell_uv(mat, *uv2))))

    def add_quad(self, p0, p1, p2, p3, mat, u0=0.0, u1=1.0, v0=0.0, v1=1.0):
        self.add_tri(p0, p1, p2, (u0, v0), (u1, v0), (u1, v1), mat)
        self.add_tri(p0, p2, p3, (u0, v0), (u1, v1), (u0, v1), mat)

    def add_box(self, cx, cy, z0, z1, wx, wy, wall_mat, roof_mat=None, rot_deg=0.0, cap_top=True):
        if roof_mat is None:
            roof_mat = wall_mat
        a = math.radians(rot_deg)
        ca, sa = math.cos(a), math.sin(a)
        hx, hy = wx * 0.5, wy * 0.5
        pts = [(-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy)]
        ring = [(cx + x * ca - y * sa, cy + x * sa + y * ca) for x, y in pts]
        for i in range(4):
            j = (i + 1) % 4
            self.add_quad((ring[i][0], ring[i][1], z0), (ring[j][0], ring[j][1], z0),
                          (ring[j][0], ring[j][1], z1), (ring[i][0], ring[i][1], z1), wall_mat)
        if cap_top:
            self.add_quad((ring[0][0], ring[0][1], z1), (ring[1][0], ring[1][1], z1),
                          (ring[2][0], ring[2][1], z1), (ring[3][0], ring[3][1], z1), roof_mat)

    def add_poly_prism(self, ring_xy, z0, z1, wall_mat, top_mat):
        n = len(ring_xy)
        area2 = sum(ring_xy[i][0] * ring_xy[(i + 1) % n][1] - ring_xy[(i + 1) % n][0] * ring_xy[i][1] for i in range(n))
        if area2 < 0:
            ring_xy = list(reversed(ring_xy))
        cx = sum(p[0] for p in ring_xy) / n
        cy = sum(p[1] for p in ring_xy) / n
        xs = [p[0] for p in ring_xy]
        ys = [p[1] for p in ring_xy]
        dx = max(1e-3, max(xs) - min(xs))
        dy = max(1e-3, max(ys) - min(ys))
        for i in range(n):
            j = (i + 1) % n
            self.add_quad((ring_xy[i][0], ring_xy[i][1], z0), (ring_xy[j][0], ring_xy[j][1], z0),
                          (ring_xy[j][0], ring_xy[j][1], z1), (ring_xy[i][0], ring_xy[i][1], z1), wall_mat)
            uv_c = ((cx - min(xs)) / dx, (cy - min(ys)) / dy)
            uv_i = ((ring_xy[i][0] - min(xs)) / dx, (ring_xy[i][1] - min(ys)) / dy)
            uv_j = ((ring_xy[j][0] - min(xs)) / dx, (ring_xy[j][1] - min(ys)) / dy)
            self.add_tri((cx, cy, z1), (ring_xy[i][0], ring_xy[i][1], z1),
                         (ring_xy[j][0], ring_xy[j][1], z1), uv_c, uv_i, uv_j, top_mat)

    def add_frustum(self, cx, cy, z0, z1, r0, r1, segs, wall_mat, cap_top=True, top_mat=None):
        if top_mat is None:
            top_mat = wall_mat
        b_ring = [(cx + r0 * math.cos(2 * math.pi * i / segs), cy + r0 * math.sin(2 * math.pi * i / segs)) for i in range(segs)]
        t_ring = [(cx + r1 * math.cos(2 * math.pi * i / segs), cy + r1 * math.sin(2 * math.pi * i / segs)) for i in range(segs)]
        for i in range(segs):
            j = (i + 1) % segs
            u0, u1 = i / segs, (i + 1) / segs
            if r1 > 1e-4:
                self.add_quad((b_ring[i][0], b_ring[i][1], z0), (b_ring[j][0], b_ring[j][1], z0),
                              (t_ring[j][0], t_ring[j][1], z1), (t_ring[i][0], t_ring[i][1], z1),
                              wall_mat, u0=u0, u1=u1)
            else:
                self.add_tri((b_ring[i][0], b_ring[i][1], z0), (b_ring[j][0], b_ring[j][1], z0),
                             (cx, cy, z1), (u0, 0.0), (u1, 0.0), ((u0 + u1) * 0.5, 1.0), wall_mat)
        if cap_top and r1 > 1e-4:
            for i in range(segs):
                j = (i + 1) % segs
                self.add_tri((cx, cy, z1), (t_ring[i][0], t_ring[i][1], z1),
                             (t_ring[j][0], t_ring[j][1], z1), (0.5, 0.5), (1.0, 0.5), (0.5, 1.0), top_mat)

    def add_gable_wing(self, cx, cy, z0, wx, wy, wall_h, ridge_h, wall_mat, roof_mat, rot_deg=0.0):
        self.add_box(cx, cy, z0, z0 + wall_h, wx, wy, wall_mat, wall_mat, rot_deg=rot_deg, cap_top=False)
        a = math.radians(rot_deg)
        ca, sa = math.cos(a), math.sin(a)
        def tr(lx, ly, lz):
            return (cx + lx * ca - ly * sa, cy + lx * sa + ly * ca, z0 + lz)
        hx, hy = wx * 0.5 + 0.7, wy * 0.5 + 0.7
        zt, zr = wall_h, wall_h + ridge_h
        self.add_quad(tr(-hx, -hy, zt), tr(hx, -hy, zt), tr(hx, 0.0, zr), tr(-hx, 0.0, zr), roof_mat)
        self.add_quad(tr(hx, hy, zt), tr(-hx, hy, zt), tr(-hx, 0.0, zr), tr(hx, 0.0, zr), roof_mat)
        self.add_tri(tr(-wx * 0.5, hy, zt), tr(-wx * 0.5, -hy + 0.7, zt), tr(-wx * 0.5, 0.0, zr), (0, 0), (1, 0), (0.5, 1), wall_mat)
        self.add_tri(tr(wx * 0.5, -hy + 0.7, zt), tr(wx * 0.5, hy, zt), tr(wx * 0.5, 0.0, zr), (0, 0), (1, 0), (0.5, 1), wall_mat)

    def add_light(self, light_name, x, y, z):
        self.lights.append((light_name, x, y, z))

    def export(self, atlas_name):
        vt_lines, idx_list = [], []
        for (p0, p1, p2), (uv0, uv1, uv2) in self.tris:
            q = [(p[0], p[2], -p[1]) for p in (p0, p1, p2)]
            e1 = (q[1][0] - q[0][0], q[1][1] - q[0][1], q[1][2] - q[0][2])
            e2 = (q[2][0] - q[0][0], q[2][1] - q[0][1], q[2][2] - q[0][2])
            nx = e1[1] * e2[2] - e1[2] * e2[1]
            ny = e1[2] * e2[0] - e1[0] * e2[2]
            nz = e1[0] * e2[1] - e1[1] * e2[0]
            ln = math.sqrt(nx * nx + ny * ny + nz * nz)
            if ln < 1e-8:
                continue
            nx, ny, nz = nx / ln, ny / ln, nz / ln
            base = len(vt_lines)
            for pt, uv in zip(q, (uv0, uv1, uv2)):
                vt_lines.append(f"VT {pt[0]:.4f} {pt[1]:.4f} {pt[2]:.4f} {nx:.4f} {ny:.4f} {nz:.4f} {uv[0]:.5f} {uv[1]:.5f}")
            idx_list.extend([base, base + 2, base + 1])

        xp_path = os.path.join(OBJ_DIR, f"{self.name}.obj")
        with open(xp_path, "w", encoding="utf-8", newline="\n") as f:
            f.write("I\n800\nOBJ\n\n")
            f.write(f"TEXTURE ../textures/{atlas_name}.dds\n")
            f.write(f"TEXTURE_NORMAL 1.0 ../textures/{atlas_name}_NML.png\n")
            f.write(f"TEXTURE_LIT ../textures/{atlas_name}_LIT.dds\n")
            f.write("NORMAL_METALNESS\n")
            f.write("GLOBAL_specular 1.0\n")
            f.write(f"POINT_COUNTS {len(vt_lines)} 0 0 {len(idx_list)}\n\n")
            f.write("\n".join(vt_lines) + "\n\n")
            for i in range(0, len(idx_list), 10):
                f.write("IDX " + " ".join(str(k) for k in idx_list[i:i + 10]) + "\n")
            f.write("\nATTR_LOD 0.0 28000.0\n")
            f.write(f"TRIS 0 {len(idx_list)}\n")
            for lname, lx, ly, lz in self.lights:
                f.write(f"LIGHT_NAMED {lname} {lx:.3f} {lz:.3f} {-ly:.3f}\n")

        bl_path = os.path.join(BLENDER_DIR, f"{self.name}.obj")
        with open(bl_path, "w", encoding="utf-8", newline="\n") as f:
            f.write(f"# VFRForge Apache-2.0 Bay Tour Landmark: {self.name}\n")
            v_idx = 1
            for (p0, p1, p2), (uv0, uv1, uv2) in self.tris:
                for p in (p0, p1, p2):
                    f.write(f"v {p[0]:.4f} {p[1]:.4f} {p[2]:.4f}\n")
                for uv in (uv0, uv1, uv2):
                    f.write(f"vt {uv[0]:.5f} {uv[1]:.5f}\n")
                f.write(f"f {v_idx}/{v_idx} {v_idx+1}/{v_idx+1} {v_idx+2}/{v_idx+2}\n")
                v_idx += 3

        ntris = len(idx_list) // 3
        print(f"  Exported {self.name}: {ntris:,} tris, {len(self.lights)} lights")
        return ntris


# ---------------------------------------------------------------------------
# 1. USS Midway Museum (CV-41) — 296 m Angled-Deck Aircraft Carrier
# ---------------------------------------------------------------------------
def build_uss_midway():
    m = BayMesh("SD_USS_Midway")
    # Oriented along local Y (bow pointing +Y = West into San Diego Bay when rotated 270 deg in DSF)
    # Navy Pier concrete berth apron along starboard side (+X)
    m.add_box(34.0, 0.0, -6.0, 3.2, 22.0, 290.0, "pier_concrete", "pier_concrete")

    # Tapered Navy steel hull from keel (-5 m) up to hangar deck (+16 m)
    hull_ring = [
        (-18.5, -138.0), (18.5, -138.0),
        (21.0,  -80.0),  (21.0,  75.0),
        (14.0,  125.0),  (0.0,   148.0),
        (-14.0, 125.0),  (-21.0, 75.0),
        (-21.0, -80.0),
    ]
    m.add_poly_prism(hull_ring, -5.0, 16.0, "navy_hull", "navy_hull")

    # Signature wide angled flight deck (296 m long, up to 74 m wide across port angled sponson!)
    deck_ring = [
        (-24.0, -144.0), (24.0, -144.0),
        (27.0,  -40.0),  (27.0,  55.0),
        (19.0,  136.0),  (8.0,   148.0),
        (-14.0, 148.0),  (-21.0, 118.0),
        (-38.0, 52.0),   (-41.0, -25.0),
        (-36.0, -86.0),
    ]
    m.add_poly_prism(deck_ring, 16.0, 18.2, "navy_hull", "carrier_deck")

    # Starboard Island Superstructure (CV-41) with tall bridge, funnel stack, and radar masts
    m.add_box(20.5, -10.0, 18.2, 34.5, 9.5, 42.0, "island_steel", "navy_hull")
    m.add_box(21.0, -4.0,  34.5, 41.5, 8.0, 18.0, "island_steel", "navy_hull")
    # Funnel uptake stack behind bridge
    m.add_box(20.5, -20.0, 34.5, 44.0, 7.2, 11.0, "navy_hull", "dark_steel")
    # Main radar lattice mast + air-search radar dish
    m.add_frustum(21.0, -2.0, 41.5, 58.0, 1.3, 0.45, 6, "dark_steel")
    m.add_box(21.0, -2.0, 52.0, 55.2, 8.5, 1.6, "dark_steel")
    m.add_light("obs_red_night", 21.0, -2.0, 58.6)

    # 12 Museum Display Aircraft silhouettes parked neatly along the flight deck (F-14, F/A-18, A-6, E-2)
    park_spots = [
        (-28, 25, 22), (-26, 4, 20), (-25, -18, 18), (-24, -40, 15),
        (-22, -62, 15), (-18, -95, 10), (10, -105, -20), (12, -82, -18),
        (12, 65, -25), (10, 90, -25), (-10, 105, 15), (-12, 78, 18),
    ]
    for px, py, rot in park_spots:
        # Fuselage + swept wings + tail fin
        m.add_box(px, py, 18.2, 20.6, 2.4, 15.0, "aircraft_gray", "aircraft_gray", rot_deg=rot)
        m.add_box(px, py, 19.2, 19.8, 13.5, 3.8, "aircraft_gray", "aircraft_gray", rot_deg=rot)
        m.add_box(px, py - 4.5, 20.6, 23.0, 0.5, 3.2, "aircraft_gray", "aircraft_gray", rot_deg=rot)

    # Flight deck perimeter floodlights & pier lighting
    for ly in (-110, -40, 30, 100):
        m.add_light("street_light_warm", 22.0, float(ly), 22.0)
        m.add_light("street_light_warm", -24.0, float(ly), 20.5)
    return m


# ---------------------------------------------------------------------------
# 2. San Diego–Coronado Bridge — Iconic 3.4 km Curved 200 ft Bay Bridge
# ---------------------------------------------------------------------------
def build_coronado_bridge():
    m = BayMesh("SD_Coronado_Bridge")
    # Real bridge sweeps in a graceful ~80 deg curve across San Diego Bay!
    # Origin placed near mid-bay navigation channel (32.6897, -117.1525).
    # Parametric circular arc: radius R = 1550 m, centered to the South-West so:
    #   East end starts near Barrio Logan / I-5 (+1220 m E, +420 m N)
    #   Apex crosses shipping channel near (0, 0) at 61 m (200 ft) clearance!
    #   West end curves smoothly onto Coronado 3rd/4th St (-1380 m W, +140 m N)
    R = 1620.0
    cx_arc, cy_arc = -60.0, -1580.0
    ang_east = math.radians(48.0)   # East / San Diego approach
    ang_west = math.radians(136.0)  # West / Coronado toll plaza approach
    nsegs = 44
    deck_w = 19.5

    def bridge_profile(t):
        # Smooth bell-curve elevation climbing from 6 m approaches to 61.5 m main shipping channel!
        # Main channel sits around t = 0.44..0.56
        s = math.sin(math.pi * t) ** 1.35
        return 6.5 + 55.5 * s

    def arc_pt(t):
        ang = ang_east + (ang_west - ang_east) * t
        x = cx_arc + R * math.cos(ang)
        y = cy_arc + R * math.sin(ang)
        # Outward radial unit vector
        rx, ry = math.cos(ang), math.sin(ang)
        z = bridge_profile(t)
        return x, y, z, rx, ry, ang

    # Continuous curved roadway deck + signature blue steel box-girder underside!
    for i in range(nsegs):
        t0, t1 = i / nsegs, (i + 1) / nsegs
        x0, y0, z0, rx0, ry0, _ = arc_pt(t0)
        x1, y1, z1, rx1, ry1, _ = arc_pt(t1)
        tm = 0.5 * (t0 + t1)
        # Deeper orthotropic box girder over the main 200 ft shipping channel spans
        girder_d = 6.2 if 0.34 <= tm <= 0.66 else 3.4
        hw = deck_w * 0.5

        # Top roadway surface
        p0_in = (x0 - rx0 * hw, y0 - ry0 * hw, z0)
        p0_ou = (x0 + rx0 * hw, y0 + ry0 * hw, z0)
        p1_ou = (x1 + rx1 * hw, y1 + ry1 * hw, z1)
        p1_in = (x1 - rx1 * hw, y1 - ry1 * hw, z1)
        m.add_quad(p0_in, p0_ou, p1_ou, p1_in, "bridge_roadway")

        # Sky-blue painted steel girder sides (outer & inner)
        b0_in = (x0 - rx0 * (hw - 1.2), y0 - ry0 * (hw - 1.2), z0 - girder_d)
        b0_ou = (x0 + rx0 * (hw - 1.2), y0 + ry0 * (hw - 1.2), z0 - girder_d)
        b1_ou = (x1 + rx1 * (hw - 1.2), y1 + ry1 * (hw - 1.2), z1 - girder_d)
        b1_in = (x1 - rx1 * (hw - 1.2), y1 - ry1 * (hw - 1.2), z1 - girder_d)
        m.add_quad(b0_ou, b1_ou, p1_ou, p0_ou, "bridge_blue")
        m.add_quad(b1_in, b0_in, p0_in, p1_in, "bridge_blue")
        # Box girder soffit (underside)
        m.add_quad(b0_in, b1_in, b1_ou, b0_ou, "bridge_blue")

        # Concrete barrier rails along both edges
        m.add_quad(p0_ou, p1_ou, (p1_ou[0], p1_ou[1], p1_ou[2] + 1.2), (p0_ou[0], p0_ou[1], p0_ou[2] + 1.2), "bridge_concrete")
        m.add_quad(p1_in, p0_in, (p0_in[0], p0_in[1], p0_in[2] + 1.2), (p1_in[0], p1_in[1], p1_in[2] + 1.2), "bridge_concrete")

        # Highway deck lights every 2 segments
        if i % 2 == 1:
            m.add_light("street_light_warm", x0, y0, z0 + 6.0)

    # Signature Twin-Column Concrete Portal Towers (18 piers along the curved span, wider spacing at shipping channel!)
    pier_ts = [0.08, 0.14, 0.20, 0.26, 0.32, 0.38, 0.44, 0.56, 0.62, 0.68, 0.74, 0.80, 0.86, 0.92]
    for pt_t in pier_ts:
        px, py, pz, rx, ry, ang = arc_pt(pt_t)
        rot_d = math.degrees(ang)
        girder_d = 6.2 if 0.34 <= pt_t <= 0.66 else 3.4
        top_z = pz - girder_d + 0.5
        col_w = 3.2 if 0.36 <= pt_t <= 0.64 else 2.2
        # Twin sculptural vertical concrete columns rising from seabed (-12 m)
        for sgn in (-1.0, 1.0):
            cx_c = px + rx * (sgn * 7.2)
            cy_c = py + ry * (sgn * 7.2)
            m.add_box(cx_c, cy_c, -12.0, top_z, col_w, col_w * 1.35, "bridge_concrete", "bridge_concrete", rot_deg=rot_d)
        # Horizontal portal cross-strut near top (and mid-height on tall 60 m channel towers!)
        m.add_box(px, py, top_z - 3.6, top_z, 17.5, col_w * 1.1, "bridge_concrete", "bridge_concrete", rot_deg=rot_d)
        if top_z > 32.0:
            m.add_box(px, py, top_z * 0.52, top_z * 0.52 + 2.8, 17.5, col_w, "bridge_concrete", "bridge_concrete", rot_deg=rot_d)
        # Concrete waterline fender cap
        m.add_box(px, py, -10.0, 2.2, 21.0, col_w * 2.2, "bridge_concrete", "bridge_concrete", rot_deg=rot_d)
        # Aviation red obstruction beacons on the two tall shipping-channel towers
        if pt_t in (0.44, 0.56):
            m.add_light("obs_red_night", px, py, pz + 8.5)
    return m


# ---------------------------------------------------------------------------
# 3. Hotel del Coronado — 1888 Queen Anne Victorian Resort & Red Turrets
# ---------------------------------------------------------------------------
def build_hotel_del_coronado():
    m = BayMesh("SD_Hotel_Del_Coronado")
    # Lush central courtyard lawn & resort plinth
    m.add_box(0.0, 0.0, -2.5, 0.6, 128.0, 96.0, "pier_concrete", "courtyard_lawn")
    # 4 Victorian courtyard perimeter wings (4 stories, white clapboard + bright red shingle roofs!)
    m.add_gable_wing(0.0, -34.0, 0.6, 108.0, 18.0, 14.5, 6.5, "victorian_wall", "hotel_del_red", rot_deg=0.0)
    m.add_gable_wing(0.0,  34.0, 0.6, 108.0, 18.0, 14.5, 6.5, "victorian_wall", "hotel_del_red", rot_deg=0.0)
    m.add_gable_wing(-46.0, 0.0, 0.6, 76.0,  18.0, 14.5, 6.5, "victorian_wall", "hotel_del_red", rot_deg=90.0)
    m.add_gable_wing( 46.0, 0.0, 0.6, 76.0,  18.0, 14.5, 6.5, "victorian_wall", "hotel_del_red", rot_deg=90.0)

    # Signature Grand Conical Red Crown Room / Oceanfront Turret (iconic silhouette from the air!)
    m.add_frustum(-52.0, -36.0, 0.6, 20.5, 11.5, 11.2, 16, "victorian_wall")
    m.add_frustum(-52.0, -36.0, 20.5, 34.5, 12.6, 0.0, 16, "hotel_del_red", cap_top=False)
    m.add_frustum(-52.0, -36.0, 34.0, 38.5, 0.35, 0.08, 6, "gold_brass")

    # Secondary Queen Anne Corner Turrets & Cupolas
    turrets = [
        (52.0, -36.0, 7.5, 18.5, 29.0),
        (-52.0, 36.0, 7.5, 18.5, 29.0),
        (52.0,  36.0, 6.8, 17.5, 27.0),
        (0.0,  -42.0, 6.5, 19.0, 29.5),
    ]
    for tx, ty, rad, zh, ztop in turrets:
        m.add_frustum(tx, ty, 0.6, zh, rad, rad * 0.96, 12, "victorian_wall")
        m.add_frustum(tx, ty, zh, ztop, rad * 1.12, 0.0, 12, "hotel_del_red", cap_top=False)
        m.add_frustum(tx, ty, ztop - 0.3, ztop + 2.6, 0.22, 0.05, 6, "gold_brass")
    m.add_light("obs_red_night", -52.0, -36.0, 38.8)
    return m


# ---------------------------------------------------------------------------
# 4. Old Point Loma Lighthouse (1855 Cape Cod Cottage & Black Lantern Tower)
# ---------------------------------------------------------------------------
def build_point_loma_lighthouse():
    m = BayMesh("SD_Point_Loma_Lighthouse")
    m.add_box(0.0, 0.0, -3.0, 0.6, 24.0, 18.0, "pier_concrete", "pier_concrete")
    # 1.5-story whitewashed masonry keeper's house with weathered red shingle gable roof
    m.add_gable_wing(0.0, 0.0, 0.6, 12.2, 8.8, 5.2, 3.4, "white_stucco", "red_shingle_dark")
    # Central cylindrical white masonry lighthouse tower rising through roof ridge
    m.add_frustum(0.0, 0.0, 4.0, 11.4, 2.35, 1.95, 14, "white_stucco")
    # Black cast-iron gallery deck & railing
    m.add_frustum(0.0, 0.0, 11.3, 12.1, 2.55, 2.55, 14, "dark_steel")
    # Glowing golden Fresnel lantern glass drum
    m.add_frustum(0.0, 0.0, 12.1, 14.3, 1.65, 1.65, 12, "lighthouse_lens")
    # Black cast-iron cupola dome & brass ventilator ball
    m.add_frustum(0.0, 0.0, 14.3, 16.2, 1.85, 0.25, 12, "dark_steel")
    m.add_frustum(0.0, 0.0, 16.2, 17.5, 0.28, 0.05, 8, "gold_brass")
    m.add_light("apt_beacon_white_mil", 0.0, 0.0, 13.2)
    return m


def compile_optional_dsf():
    dsf_txt = os.path.join(PREVIEW_DIR, "baytour_+32-118.txt")
    dsf_out = os.path.join(DSF_DIR, "+32-118.dsf")
    obj_defs = [
        "objects/SD_USS_Midway.obj",
        "objects/SD_Coronado_Bridge.obj",
        "objects/SD_Hotel_Del_Coronado.obj",
        "objects/SD_Point_Loma_Lighthouse.obj",
    ]
    placements = [
        (-117.175100, 32.713700, 270.0, 0),  # USS Midway CV-41 (bow pointing West into SD Bay)
        (-117.152500, 32.689700, 0.0,   1),  # San Diego-Coronado Bridge (curved arc)
        (-117.178400, 32.680900, 330.0, 2),  # Hotel del Coronado (facing Pacific beach)
        (-117.241110, 32.671670, 0.0,   3),  # Old Point Loma Lighthouse (Cabrillo crest)
    ]
    with open(dsf_txt, "w", encoding="utf-8", newline="\n") as f:
        f.write("I\n800\nDSF2TEXT\n\n")
        f.write("PROPERTY sim/planet earth\n")
        f.write("PROPERTY sim/overlay 1\n")
        f.write("PROPERTY sim/west -118\n")
        f.write("PROPERTY sim/east -117\n")
        f.write("PROPERTY sim/north 33\n")
        f.write("PROPERTY sim/south 32\n")
        # Tight exclusions for Hotel Del, Midway pier, Point Loma Lighthouse
        f.write("PROPERTY sim/exclude_obj -117.179800/32.679800/-117.177000/32.682000\n")
        f.write("PROPERTY sim/exclude_fac -117.179800/32.679800/-117.177000/32.682000\n")
        f.write("PROPERTY sim/exclude_obj -117.177000/32.712500/-117.173200/32.714900\n")
        f.write("PROPERTY sim/exclude_obj -117.241800/32.671200/-117.240500/32.672200\n\n")
        for od in obj_defs:
            f.write(f"OBJECT_DEF {od}\n")
        f.write("\n")
        for lon_p, lat_p, hdg_p, idx_p in placements:
            f.write(f"OBJECT {idx_p} {lon_p:.7f} {lat_p:.7f} {hdg_p:.2f}\n")

    res = subprocess.run([DSFTOOL, "--text2dsf", dsf_txt, dsf_out], capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"DSFTool failed: {res.stderr}")
    print(f"Compiled Bay Tour Optional DSF: {dsf_out} ({os.path.getsize(dsf_out):,} bytes)")


def main():
    atlas = generate_baytour_atlas()
    total = 0
    for fn in (build_uss_midway, build_coronado_bridge, build_hotel_del_coronado, build_point_loma_lighthouse):
        total += fn().export(atlas)
    compile_optional_dsf()
    print(f"\nBay Tour Optional Pack complete: 4 iconic bay landmarks built ({total:,} total tris).")


if __name__ == "__main__":
    main()
