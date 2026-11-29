#!/usr/bin/env python3
"""
Flagship Apache-2.0 Builder for 6 Iconic San Diego VFR Landmarks (XP12 OBJ8 + Blender OBJ + 2K PBR/NML/LIT):
  La Jolla / UTC Showcase:
    1. SD_Geisel_Library       (32.881116, -117.237586) - William Pereira brutalist inverted concrete/glass pyramid
    2. SD_MtSoledad_Cross      (32.839833, -117.244694) - 43 ft concrete Latin cross & black granite veterans memorial
    3. SD_Scripps_Pier         (32.866940, -117.254000) - 330 m oceanographic research pier & pump house (285 deg WNW)
  Bay Tour Heroes:
    4. SD_Hotel_Del_Coronado   (32.680900, -117.178400) - 1888 Queen Anne Victorian white resort & bright red conical turrets
    5. SD_Point_Loma_Lighthouse(32.671670, -117.241110) - 1855 Cape Cod whitewashed keeper's cottage & black-lantern tower
    6. SD_SeaWorld_Skytower    (32.765560, -117.229170) - 320 ft turquoise/white observation spire & rotating glass gondola

Licensed under the Apache License, Version 2.0 (see LICENSE).
"""
import math
import os
import subprocess
import numpy as np
from PIL import Image

ROOT = r"C:\Users\rpcra\SanDiego_VFR_Landmarks"
SCENERY_DIR = os.path.join(ROOT, "scenery_pack", "SanDiego_VFR_Landmarks")
OBJ_DIR = os.path.join(SCENERY_DIR, "objects")
TEX_DIR = os.path.join(SCENERY_DIR, "textures")
BLENDER_DIR = os.path.join(ROOT, "blender_src")
NVCOMPRESS = r"E:\Ortho4XP\Utils\win\nvcompress\nvcompress.exe"

os.makedirs(OBJ_DIR, exist_ok=True)
os.makedirs(TEX_DIR, exist_ok=True)
os.makedirs(BLENDER_DIR, exist_ok=True)

# Shared 2048x2048 High-Detail San Diego Landmarks PBR Atlas (4x4 grid of 512px materials!)
ATLAS_CELLS = {
    # Row 3 (v = 0.75..1.0): Concrete / Stone / White Architecture
    "board_concrete":   (0, 3),  # Geisel Library weathered board-formed brutalist concrete
    "white_cross":      (1, 3),  # Bright prestressed white architectural concrete (Mt. Soledad Cross + Lighthouse)
    "victorian_wall":   (2, 3),  # Hotel del Coronado crisp white wood clapboard + crimson-trimmed Victorian windows!
    "black_granite":    (3, 3),  # Polished black granite memorial walls w/ subtle bronze plaque rows (Mt. Soledad)
    # Row 2 (v = 0.50..0.75): Roofs & Glass
    "hotel_del_red":    (0, 2),  # Iconic vibrant Hotel del Coronado painted red wood-shingle roofs & conical turrets!
    "geisel_glass":     (1, 2),  # Geisel Library dark bronze/slate cantilevered curtain glass + warm study glow
    "skytower_teal":    (2, 2),  # SeaWorld Skytower signature turquoise/ocean-blue painted tubular steel
    "gondola_glass":    (3, 2),  # SeaWorld Skytower panoramic glass gondola & white trim ring
    # Row 1 (v = 0.25..0.50): Coastal / Maritime / Iron
    "pier_concrete":    (0, 1),  # Sun-bleached salt-weathered Scripps Pier concrete deck & pilings
    "cast_iron_black":  (1, 1),  # Point Loma Lighthouse black cast-iron lantern gallery & dome
    "lighthouse_lens":  (2, 1),  # Glowing warm golden Fresnel lighthouse lantern glass
    "pier_pumphouse":   (3, 1),  # White coastal oceanographic lab siding + blue door/trim
    # Row 0 (v = 0.0..0.25): Grounds / Accents
    "courtyard_lawn":   (0, 0),  # Lush Hotel del Coronado & coastal green courtyard lawn/foliage
    "plaza_stone":      (1, 0),  # Warm travertine/concrete memorial plaza & lighthouse terrace
    "red_shingle_dark": (2, 0),  # Historic Point Loma Lighthouse weathered dark terracotta-red roof shingles
    "gold_brass":       (3, 0),  # Brass/gold weathervane, flagpole finial, memorial accents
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


def generate_landmarks_atlas():
    S, C = 2048, 512
    rng = np.random.default_rng(1888)
    alb = np.zeros((S, S, 3), dtype=np.float32)
    nml = np.full((S, S, 4), [128.0, 128.0, 0.0, 44.0], dtype=np.float32)
    lit = np.zeros((S, S, 3), dtype=np.float32)

    def sl(name):
        col, row_b = ATLAS_CELLS[name]
        x0, y0 = col * C, (3 - row_b) * C
        return slice(y0, y0 + C), slice(x0, x0 + C)

    v = np.linspace(1.0, 0.0, C)[:, None]
    u = np.linspace(0.0, 1.0, C)[None, :]

    # 1. board_concrete (Geisel Library board-formed concrete w/ wood-plank grain & tie holes — matching geisel.jpg!)
    ys, xs = sl("board_concrete")
    m = fbm(C, C, rng)
    plank = np.sin(v * math.pi * 48.0) * 0.045
    ao = (0.78 + 0.22 * np.clip(v / 0.14, 0, 1)) * (0.84 + 0.16 * np.clip((1 - v) / 0.10, 0, 1))
    for ch, base in enumerate([166.0, 162.0, 154.0]):
        alb[ys, xs, ch] = np.clip((base + m * 12.0) * (1.0 + plank) * ao, 0, 255)
    nml[ys, xs, 1] = np.clip(128.0 + np.cos(v * math.pi * 48.0) * 22.0 + m * 8.0, 72, 184)
    nml[ys, xs, 3] = 36.0
    lit[ys, xs] = np.clip(alb[ys, xs] * 0.26, 0, 255)

    # 2. white_cross (Bright prestressed white concrete / whitewashed lighthouse stucco)
    ys, xs = sl("white_cross")
    m = fbm(C, C, rng)
    ao = 0.84 + 0.16 * np.clip(v / 0.12, 0, 1)
    for ch, base in enumerate([238.0, 236.0, 230.0]):
        alb[ys, xs, ch] = np.clip((base + m * 4.5) * ao, 0, 255)
    nml[ys, xs, 3] = 56.0
    lit[ys, xs, 0] = 235.0 * ao
    lit[ys, xs, 1] = 222.0 * ao
    lit[ys, xs, 2] = 198.0 * ao

    # 3. victorian_wall (Hotel del Coronado white wood clapboard + crimson-sash Victorian windows + verandas!)
    ys, xs = sl("victorian_wall")
    clap = 1.0 - 0.05 * (((v * 44.0) % 1.0) < 0.18).astype(np.float32)
    ao = (0.76 + 0.24 * np.clip(v / 0.12, 0, 1)) * (0.80 + 0.20 * np.clip((1 - v) / 0.10, 0, 1))
    img = np.zeros((C, C, 3), dtype=np.float32)
    for ch, base in enumerate([238.0, 235.0, 228.0]):
        img[:, :, ch] = base * clap * ao
    lit_c = np.zeros((C, C, 3), dtype=np.float32)
    nml_c = np.full((C, C, 4), [128.0, 128.0, 0.0, 50.0], dtype=np.float32)
    # 3 Victorian stories x 5 window bays with signature crimson red trim!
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
            if rng.random() < 0.72:
                w_int = rng.uniform(0.75, 1.0)
                lit_c[:, :, 0] = np.where(win, 250.0 * w_int, lit_c[:, :, 0])
                lit_c[:, :, 1] = np.where(win, 206.0 * w_int, lit_c[:, :, 1])
                lit_c[:, :, 2] = np.where(win, 134.0 * w_int, lit_c[:, :, 2])
    # Subtle warm facade porch uplighting
    lit_c[:, :, 0] = np.maximum(lit_c[:, :, 0], 68.0 * ao)
    lit_c[:, :, 1] = np.maximum(lit_c[:, :, 1], 56.0 * ao)
    lit_c[:, :, 2] = np.maximum(lit_c[:, :, 2], 42.0 * ao)
    alb[ys, xs] = np.clip(img, 0, 255)
    nml[ys, xs] = nml_c
    lit[ys, xs] = np.clip(lit_c, 0, 255)

    # 4. black_granite (Mt. Soledad polished black granite veterans walls w/ grid of granite/bronze plaques)
    ys, xs = sl("black_granite")
    m = fbm(C, C, rng)
    plaque = (((u * 12.0) % 1.0) > 0.14) & (((u * 12.0) % 1.0) < 0.86) & (((v * 6.0) % 1.0) > 0.16) & (((v * 6.0) % 1.0) < 0.84) & (v < 0.85) & (v > 0.12)
    alb[ys, xs, 0] = np.where(plaque, 64.0 + m * 4.0, 32.0 + m * 3.0)
    alb[ys, xs, 1] = np.where(plaque, 62.0 + m * 4.0, 34.0 + m * 3.0)
    alb[ys, xs, 2] = np.where(plaque, 60.0 + m * 4.0, 38.0 + m * 3.0)
    nml[ys, xs, 3] = 205.0  # polished granite reflections!
    lit[ys, xs] = 28.0

    # 5. hotel_del_red (Vibrant iconic Hotel del Coronado red painted wood shingle roof!)
    ys, xs = sl("hotel_del_red")
    m = fbm(C, C, rng)
    shingle = (0.86 + 0.14 * ((v * 38.0) % 1.0)) * (0.93 + 0.07 * np.sin(u * math.pi * 50.0))
    alb[ys, xs, 0] = np.clip((188.0 + m * 9.0) * shingle, 0, 255)
    alb[ys, xs, 1] = np.clip((42.0 + m * 5.0) * shingle, 0, 255)
    alb[ys, xs, 2] = np.clip((38.0 + m * 4.0) * shingle, 0, 255)
    nml[ys, xs, 1] = np.clip(128.0 + 24.0 * np.cos(v * math.pi * 76.0), 80, 176)
    nml[ys, xs, 3] = 48.0
    lit[ys, xs, 0] = 54.0
    lit[ys, xs, 1] = 16.0
    lit[ys, xs, 2] = 14.0

    # 6. geisel_glass (Reflective bronze-slate curtain glass w/ slender black mullions + warm evening library lights)
    ys, xs = sl("geisel_glass")
    mull = (((u * 14.0) % 1.0) < 0.07) | (v < 0.08) | (v > 0.92)
    alb[ys, xs, 0] = np.where(mull, 44.0, 48.0 + 26.0 * v)
    alb[ys, xs, 1] = np.where(mull, 46.0, 62.0 + 30.0 * v)
    alb[ys, xs, 2] = np.where(mull, 50.0, 78.0 + 34.0 * v)
    nml[ys, xs, 2] = np.where(mull, 140.0, 45.0)
    nml[ys, xs, 3] = np.where(mull, 90.0, 240.0)
    lit[ys, xs, 0] = np.where(mull, 18.0, 242.0)
    lit[ys, xs, 1] = np.where(mull, 16.0, 204.0)
    lit[ys, xs, 2] = np.where(mull, 14.0, 142.0)

    # 7. skytower_teal (SeaWorld Skytower vibrant coastal turquoise-blue painted tubular steel)
    ys, xs = sl("skytower_teal")
    m = fbm(C, C, rng)
    alb[ys, xs, 0] = np.clip(32.0 + m * 4.0, 0, 255)
    alb[ys, xs, 1] = np.clip(154.0 + m * 5.0, 0, 255)
    alb[ys, xs, 2] = np.clip(186.0 + m * 5.0, 0, 255)
    nml[ys, xs, 2] = 90.0
    nml[ys, xs, 3] = 165.0
    lit[ys, xs, 0] = 24.0
    lit[ys, xs, 1] = 135.0
    lit[ys, xs, 2] = 175.0

    # 8. gondola_glass (SeaWorld Skytower circular double-deck panoramic glass capsule w/ white bands)
    ys, xs = sl("gondola_glass")
    is_band = (v < 0.22) | (v > 0.78) | ((v > 0.46) & (v < 0.54))
    is_post = ((u * 16.0) % 1.0) < 0.08
    is_gl = (~is_band) & (~is_post)
    alb[ys, xs, 0] = np.where(is_band, 240.0, np.where(is_gl, 48.0, 185.0))
    alb[ys, xs, 1] = np.where(is_band, 242.0, np.where(is_gl, 96.0, 195.0))
    alb[ys, xs, 2] = np.where(is_band, 245.0, np.where(is_gl, 128.0, 205.0))
    nml[ys, xs, 3] = np.where(is_gl, 242.0, 110.0)
    lit[ys, xs, 0] = np.where(is_gl, 220.0, 140.0)
    lit[ys, xs, 1] = np.where(is_gl, 244.0, 185.0)
    lit[ys, xs, 2] = np.where(is_gl, 255.0, 210.0)

    # 9. pier_concrete (Salt-weathered Scripps Pier coastal concrete)
    ys, xs = sl("pier_concrete")
    m = fbm(C, C, rng)
    seam = 1.0 - 0.12 * (((u * 8.0) % 1.0) < 0.03).astype(np.float32)
    for ch, base in enumerate([188.0, 184.0, 174.0]):
        alb[ys, xs, ch] = np.clip((base + m * 12.0) * seam, 0, 255)
    nml[ys, xs, 3] = 32.0
    lit[ys, xs] = 48.0

    # 10. cast_iron_black (Old Point Loma Lighthouse matte black iron lantern room & gallery)
    ys, xs = sl("cast_iron_black")
    m = fbm(C, C, rng)
    for ch, base in enumerate([34.0, 36.0, 40.0]):
        alb[ys, xs, ch] = np.clip(base + m * 3.5, 0, 255)
    nml[ys, xs, 2] = 210.0
    nml[ys, xs, 3] = 140.0
    lit[ys, xs] = 14.0

    # 11. lighthouse_lens (Warm glowing Fresnel lens glass behind dark iron astragals)
    ys, xs = sl("lighthouse_lens")
    bar = (((u * 8.0) % 1.0) < 0.09) | (v < 0.08) | (v > 0.92)
    alb[ys, xs, 0] = np.where(bar, 32.0, 232.0)
    alb[ys, xs, 1] = np.where(bar, 34.0, 218.0)
    alb[ys, xs, 2] = np.where(bar, 36.0, 168.0)
    nml[ys, xs, 3] = np.where(bar, 120.0, 245.0)
    lit[ys, xs, 0] = np.where(bar, 15.0, 255.0)
    lit[ys, xs, 1] = np.where(bar, 15.0, 224.0)
    lit[ys, xs, 2] = np.where(bar, 15.0, 128.0)

    # 12. pier_pumphouse (White lab siding + ocean blue trim)
    ys, xs = sl("pier_pumphouse")
    is_trim = (v > 0.85) | (v < 0.10)
    alb[ys, xs, 0] = np.where(is_trim, 44.0, 234.0)
    alb[ys, xs, 1] = np.where(is_trim, 118.0, 234.0)
    alb[ys, xs, 2] = np.where(is_trim, 164.0, 230.0)
    lit[ys, xs] = 95.0

    # 13. courtyard_lawn (Lush Hotel del Coronado garden courtyard)
    ys, xs = sl("courtyard_lawn")
    m = fbm(C, C, rng)
    alb[ys, xs, 0] = np.clip(58.0 + m * 12.0, 0, 255)
    alb[ys, xs, 1] = np.clip(112.0 + m * 14.0, 0, 255)
    alb[ys, xs, 2] = np.clip(48.0 + m * 8.0, 0, 255)
    nml[ys, xs, 3] = 20.0
    lit[ys, xs] = 22.0

    # 14. plaza_stone (Warm travertine plaza & retaining terrace)
    ys, xs = sl("plaza_stone")
    m = fbm(C, C, rng)
    for ch, base in enumerate([206.0, 198.0, 182.0]):
        alb[ys, xs, ch] = np.clip(base + m * 9.0, 0, 255)
    lit[ys, xs] = 62.0

    # 15. red_shingle_dark (Historic Point Loma Lighthouse weathered deep red-brown roof shingles)
    ys, xs = sl("red_shingle_dark")
    m = fbm(C, C, rng)
    sh = 0.85 + 0.15 * ((v * 34.0) % 1.0)
    alb[ys, xs, 0] = np.clip((138.0 + m * 8.0) * sh, 0, 255)
    alb[ys, xs, 1] = np.clip((48.0 + m * 5.0) * sh, 0, 255)
    alb[ys, xs, 2] = np.clip((40.0 + m * 4.0) * sh, 0, 255)
    lit[ys, xs] = 24.0

    # 16. gold_brass
    ys, xs = sl("gold_brass")
    alb[ys, xs, 0] = 228.0
    alb[ys, xs, 1] = 186.0
    alb[ys, xs, 2] = 68.0
    nml[ys, xs, 2] = 245.0
    nml[ys, xs, 3] = 220.0
    lit[ys, xs] = [210.0, 175.0, 78.0]

    alb_png = os.path.join(TEX_DIR, "SD_VFR_Landmarks_Atlas.png")
    nml_png = os.path.join(TEX_DIR, "SD_VFR_Landmarks_Atlas_NML.png")
    lit_png = os.path.join(TEX_DIR, "SD_VFR_Landmarks_Atlas_LIT.png")
    Image.fromarray(alb.astype(np.uint8), "RGB").save(alb_png)
    Image.fromarray(nml.astype(np.uint8), "RGBA").save(nml_png)
    Image.fromarray(lit.astype(np.uint8), "RGB").save(lit_png)

    for src, dst in [
        (alb_png, os.path.join(TEX_DIR, "SD_VFR_Landmarks_Atlas.dds")),
        (lit_png, os.path.join(TEX_DIR, "SD_VFR_Landmarks_Atlas_LIT.dds")),
    ]:
        subprocess.run([NVCOMPRESS, "-bc1", "-fast", src, dst], check=True, stdout=subprocess.DEVNULL)
    print("Generated 2048x2048 SD_VFR_Landmarks_Atlas PBR/NML/LIT DDS suite.")


class Builder:
    def __init__(self):
        self.tris = []
        self.lights = []

    def add_tri(self, p0, p1, p2, uv0, uv1, uv2, mat):
        self.tris.append(((p0, p1, p2), (cell_uv(mat, *uv0), cell_uv(mat, *uv1), cell_uv(mat, *uv2))))

    def add_quad(self, p0, p1, p2, p3, mat, u0=0.0, u1=1.0, v0=0.0, v1=1.0):
        self.add_tri(p0, p1, p2, (u0, v0), (u1, v0), (u1, v1), mat)
        self.add_tri(p0, p2, p3, (u0, v0), (u1, v1), (u0, v1), mat)

    def add_box(self, x0, x1, y0, y1, z0, z1, wall_mat, top_mat=None, bot_cap=False):
        if top_mat is None:
            top_mat = wall_mat
        self.add_quad((x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1), wall_mat)
        self.add_quad((x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1), wall_mat)
        self.add_quad((x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1), wall_mat)
        self.add_quad((x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1), wall_mat)
        self.add_quad((x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1), top_mat)
        if bot_cap:
            self.add_quad((x0, y1, z0), (x1, y1, z0), (x1, y0, z0), (x0, y0, z0), top_mat)

    def add_cyl(self, cx, cy, z0, z1, r0, r1, segs, wall_mat, top_mat=None, cap_top=True, cap_bot=False):
        if top_mat is None:
            top_mat = wall_mat
        p0 = [(cx + r0 * math.cos(2 * math.pi * i / segs), cy + r0 * math.sin(2 * math.pi * i / segs), z0) for i in range(segs)]
        p1 = [(cx + r1 * math.cos(2 * math.pi * i / segs), cy + r1 * math.sin(2 * math.pi * i / segs), z1) for i in range(segs)]
        for i in range(segs):
            j = (i + 1) % segs
            self.add_quad(p0[i], p0[j], p1[j], p1[i], wall_mat)
        if cap_top and r1 > 1e-4:
            ct = (cx, cy, z1)
            for i in range(segs):
                j = (i + 1) % segs
                self.add_tri(ct, p1[i], p1[j], (0.5, 0.5), (0, 0), (1, 0), top_mat)
        if cap_bot and r0 > 1e-4:
            cb = (cx, cy, z0)
            for i in range(segs):
                j = (i + 1) % segs
                self.add_tri(cb, p0[j], p0[i], (0.5, 0.5), (0, 0), (1, 0), top_mat)

    def add_cone(self, cx, cy, z0, z_tip, r0, segs, mat):
        tip = (cx, cy, z_tip)
        pts = [(cx + r0 * math.cos(2 * math.pi * i / segs), cy + r0 * math.sin(2 * math.pi * i / segs), z0) for i in range(segs)]
        for i in range(segs):
            j = (i + 1) % segs
            self.add_tri(pts[i], pts[j], tip, (0, 0), (1, 0), (0.5, 1), mat)

    def add_gable_roof(self, x0, x1, y0, y1, z_eave, z_ridge, roof_mat, gable_mat, ridge_along="x", over=0.55):
        x0, x1, y0, y1 = x0 - over, x1 + over, y0 - over, y1 + over
        if ridge_along == "x":
            ym = 0.5 * (y0 + y1)
            self.add_quad((x0, y0, z_eave), (x1, y0, z_eave), (x1, ym, z_ridge), (x0, ym, z_ridge), roof_mat)
            self.add_quad((x1, y1, z_eave), (x0, y1, z_eave), (x0, ym, z_ridge), (x1, ym, z_ridge), roof_mat)
            self.add_tri((x0, y1, z_eave), (x0, y0, z_eave), (x0, ym, z_ridge), (0, 0), (1, 0), (0.5, 1), gable_mat)
            self.add_tri((x1, y0, z_eave), (x1, y1, z_eave), (x1, ym, z_ridge), (0, 0), (1, 0), (0.5, 1), gable_mat)
        else:
            xm = 0.5 * (x0 + x1)
            self.add_quad((x1, y0, z_eave), (x1, y1, z_eave), (xm, y1, z_ridge), (xm, y0, z_ridge), roof_mat)
            self.add_quad((x0, y1, z_eave), (x0, y0, z_eave), (xm, y0, z_ridge), (xm, y1, z_ridge), roof_mat)
            self.add_tri((x0, y0, z_eave), (x1, y0, z_eave), (xm, y0, z_ridge), (0, 0), (1, 0), (0.5, 1), gable_mat)
            self.add_tri((x1, y1, z_eave), (x0, y1, z_eave), (xm, y1, z_ridge), (0, 0), (1, 0), (0.5, 1), gable_mat)

    def add_strut(self, p0, p1, hw, mat):
        dx, dy, dz = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
        L = math.sqrt(dx * dx + dy * dy + dz * dz)
        if L < 1e-4:
            return
        tx, ty, tz = dx / L, dy / L, dz / L
        ref = (0.0, 1.0, 0.0) if abs(ty) < 0.85 else (1.0, 0.0, 0.0)
        ux, uy, uz = ty * ref[2] - tz * ref[1], tz * ref[0] - tx * ref[2], tx * ref[1] - ty * ref[0]
        ul = math.sqrt(ux * ux + uy * uy + uz * uz)
        ux, uy, uz = ux / ul * hw, uy / ul * hw, uz / ul * hw
        vx, vy, vz = ty * uz - tz * uy, tz * ux - tx * uz, tx * uy - ty * ux
        vl = math.sqrt(vx * vx + vy * vy + vz * vz)
        vx, vy, vz = vx / vl * hw, vy / vl * hw, vz / vl * hw
        offs = [(-ux - vx, -uy - vy, -uz - vz), (ux - vx, uy - vy, uz - vz),
                (ux + vx, uy + vy, uz + vz), (-ux + vx, -uy + vy, -uz + vz)]
        b0 = [(p0[0] + o[0], p0[1] + o[1], p0[2] + o[2]) for o in offs]
        b1 = [(p1[0] + o[0], p1[1] + o[1], p1[2] + o[2]) for o in offs]
        for i in range(4):
            j = (i + 1) % 4
            self.add_quad(b0[i], b0[j], b1[j], b1[i], mat)
        self.add_quad(b1[0], b1[1], b1[2], b1[3], mat)

    def add_arc_wall(self, cx, cy, r_in, r_out, z0, z1, deg0, deg1, segs, mat):
        for i in range(segs):
            a0 = math.radians(deg0 + (deg1 - deg0) * i / segs)
            a1 = math.radians(deg0 + (deg1 - deg0) * (i + 1) / segs)
            c0, s0, c1, s1 = math.cos(a0), math.sin(a0), math.cos(a1), math.sin(a1)
            # Outer face
            self.add_quad((cx + r_out * c0, cy + r_out * s0, z0), (cx + r_out * c1, cy + r_out * s1, z0),
                          (cx + r_out * c1, cy + r_out * s1, z1), (cx + r_out * c0, cy + r_out * s0, z1), mat)
            # Inner face
            self.add_quad((cx + r_in * c1, cy + r_in * s1, z0), (cx + r_in * c0, cy + r_in * s0, z0),
                          (cx + r_in * c0, cy + r_in * s0, z1), (cx + r_in * c1, cy + r_in * s1, z1), mat)
            # Top cap
            self.add_quad((cx + r_in * c0, cy + r_in * s0, z1), (cx + r_out * c0, cy + r_out * s0, z1),
                          (cx + r_out * c1, cy + r_out * s1, z1), (cx + r_in * c1, cy + r_in * s1, z1), mat)


def export_landmark(name: str, b: Builder, lod_m: float = 24000.0):
    verts, indices = [], []
    for (p0, p1, p2), (uv0, uv1, uv2) in b.tris:
        ux, uy, uz = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
        vx, vy, vz = p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2]
        nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
        L = math.sqrt(nx * nx + ny * ny + nz * nz)
        if L < 1e-8:
            continue
        xp_n = (nx / L, nz / L, -ny / L)
        base = len(verts)
        for p, uv in ((p0, uv0), (p1, uv1), (p2, uv2)):
            verts.append((p[0], p[2], -p[1], xp_n[0], xp_n[1], xp_n[2], uv[0], uv[1]))
        indices.extend([base, base + 2, base + 1])

    xp_obj = os.path.join(OBJ_DIR, f"{name}.obj")
    with open(xp_obj, "w", encoding="utf-8", newline="\n") as f:
        f.write("I\n800\nOBJ\n\n")
        f.write("TEXTURE ../textures/SD_VFR_Landmarks_Atlas.dds\n")
        f.write("TEXTURE_NORMAL ../textures/SD_VFR_Landmarks_Atlas_NML.png\n")
        f.write("TEXTURE_LIT ../textures/SD_VFR_Landmarks_Atlas_LIT.dds\n")
        f.write("NORMAL_METALNESS\nGLOBAL_specular 1.0\n")
        f.write(f"POINT_COUNTS {len(verts)} 0 0 {len(indices)}\n\n")
        for v in verts:
            f.write(f"VT {v[0]:.3f} {v[1]:.3f} {v[2]:.3f} {v[3]:.3f} {v[4]:.3f} {v[5]:.3f} {v[6]:.4f} {v[7]:.4f}\n")
        f.write("\n")
        for i in range(0, len(indices), 10):
            ch = indices[i:i + 10]
            if len(ch) == 10:
                f.write("IDX10 " + " ".join(str(k) for k in ch) + "\n")
            else:
                for k in ch:
                    f.write(f"IDX {k}\n")
        f.write(f"\nATTR_LOD 0.0 {lod_m:.1f}\nATTR_shiny_rat 1.0\nTRIS 0 {len(indices)}\n\n")
        for lx, ly, lz, lname in b.lights:
            f.write(f"LIGHT_NAMED {lname} {lx:.2f} {lz:.2f} {-ly:.2f}\n")

    wf_obj = os.path.join(BLENDER_DIR, f"{name}.obj")
    with open(wf_obj, "w", encoding="utf-8", newline="\n") as f:
        f.write(f"# {name} - Apache-2.0 Open-Source San Diego VFR Landmark\n")
        f.write(f"o {name}\n")
        for (p0, p1, p2), (uv0, uv1, uv2) in b.tris:
            for p in (p0, p1, p2):
                f.write(f"v {p[0]:.3f} {p[1]:.3f} {p[2]:.3f}\n")
            for uv in (uv0, uv1, uv2):
                f.write(f"vt {uv[0]:.5f} {uv[1]:.5f}\n")
        for idx in range(len(b.tris)):
            a, b_i, c = idx * 3 + 1, idx * 3 + 2, idx * 3 + 3
            f.write(f"f {a}/{a} {b_i}/{b_i} {c}/{c}\n")
    print(f"Exported {name}: {len(indices)//3:,} tris -> XP12 OBJ8 & Blender OBJ")


# ===========================================================================
# 1. UCSD GEISEL LIBRARY (William Pereira Brutalist Spaceship, 64m x 64m x 33.5m)
# ===========================================================================
def build_geisel_library() -> Builder:
    b = Builder()
    # Sunken brutalist forum terrace (-4.0 -> +5.2 m)
    b.add_box(-33.0, 33.0, -33.0, 33.0, -4.0, 5.2, "board_concrete", "plaza_stone")
    # Recessed lower entrance core (floors 2-3: 24m x 24m)
    b.add_box(-12.5, 12.5, -12.5, 12.5, 5.2, 13.5, "geisel_glass", "board_concrete")

    # Iconic Cantilevered Stepped Upper Floors (Floors 4 -> 8: expands out to 62m at Floor 6, steps back in!)
    tiers = [
        (13.5, 17.5, 22.0),  # Floor 4 (44m wide)
        (17.5, 21.5, 27.5),  # Floor 5 (55m wide)
        (21.5, 25.8, 31.0),  # Floor 6 (widest iconic overhang = 62m wide!)
        (25.8, 29.8, 24.5),  # Floor 7 (steps back in = 49m wide)
        (29.8, 33.5, 17.5),  # Floor 8 (top penthouse tier = 35m wide)
    ]
    for z0, z1, hw in tiers:
        # Thin projecting brutalist concrete cantilevered floor slab (+1.4m overhang!)
        b.add_box(-hw - 1.4, hw + 1.4, -hw - 1.4, hw + 1.4, z0 - 0.55, z0 + 0.15, "board_concrete", "board_concrete", bot_cap=True)
        # Continuous dark-tinted glass window wall
        b.add_box(-hw, hw, -hw, hw, z0 + 0.15, z1 - 0.55, "geisel_glass", "board_concrete")
    # Top roof slab + penthouse mechanical core
    b.add_box(-18.8, 18.8, -18.8, 18.8, 33.0, 33.8, "board_concrete", "plaza_stone", bot_cap=True)
    b.add_box(-9.0, 9.0, -9.0, 9.0, 33.8, 36.2, "board_concrete", "board_concrete")

    # Signature 45-degree Diagonal Brutalist Concrete Structural Bents (matching geisel.jpg!)
    # 2 dramatic twin piers on each of the 4 sides fanning up from the forum floor to the Floor 6 overhang!
    for sgn in (-1.0, 1.0):
        for off in (-9.0, 9.0):
            # North & South faces
            b.add_strut((off, sgn * 12.0, 5.0), (off, sgn * 31.8, 24.8), 1.35, "board_concrete")
            # East & West faces
            b.add_strut((sgn * 12.0, off, 5.0), (sgn * 31.8, off, 24.8), 1.35, "board_concrete")
    return b


# ===========================================================================
# 2. MT. SOLEDAD VETERANS MEMORIAL CROSS (43 ft white cross + concentric black granite walls)
# ===========================================================================
def build_mt_soledad() -> Builder:
    b = Builder()
    # Sunken hilltop foundation + terraced circular memorial plaza (-8.0 -> +1.2 m)
    b.add_cyl(0.0, 0.0, -8.0, 0.0, 24.0, 24.0, 24, "plaza_stone", cap_top=False)
    b.add_cyl(0.0, 0.0, 0.0, 1.2, 24.0, 22.5, 24, "plaza_stone", "plaza_stone")
    # Concentric terraced black-granite veterans memorial plaque walls (6 curved tiers!)
    for r_in, r_out, z_top, d0, d1 in [
        (11.0, 11.7, 3.2, -140, -40),
        (11.0, 11.7, 3.2,   40, 140),
        (16.0, 16.7, 3.6, -150, -30),
        (16.0, 16.7, 3.6,   30, 150),
        (20.5, 21.2, 3.0, -160, 160),
    ]:
        b.add_arc_wall(0.0, 0.0, r_in, r_out, 1.1, z_top, d0, d1, 12, "black_granite")

    # Stepped circular concrete memorial pedestal (14 ft = 4.3 m tall)
    b.add_cyl(0.0, 0.0, 1.2, 2.8, 5.8, 5.2, 16, "white_cross", "plaza_stone")
    b.add_cyl(0.0, 0.0, 2.8, 4.4, 3.6, 3.0, 16, "white_cross", "white_cross")

    # Iconic 29 ft (8.8 m) Prestressed White Concrete Latin Cross (total height = 13.2 m = 43.3 ft!)
    # Vertical shaft (slightly tapered, 1.15m x 0.95m)
    b.add_box(-0.62, 0.62, -0.52, 0.52, 4.3, 13.2, "white_cross", "white_cross")
    # Crossbar (12 ft = 3.66 m arm spread, centered at z = 10.6 m!)
    b.add_box(-1.90, 1.90, -0.48, 0.48, 10.0, 11.15, "white_cross", "white_cross", bot_cap=True)
    b.lights.append((0.0, 0.0, 13.4, "obs_red_night"))
    return b


# ===========================================================================
# 3. SCRIPPS PIER (330.4 m long, 10.2 m above ocean, pump house at seaward tip!)
# Local -X extends 330m seaward (placed at heading = +15 deg -> 285 deg WNW!)
# ===========================================================================
def build_scripps_pier() -> Builder:
    b = Builder()
    z_deck = 10.2
    # Main 330 m concrete research deck (x = 0 shoreline -> -330 m seaward, width = 6.9 m)
    b.add_box(-314.0, 4.0, -3.45, 3.45, z_deck - 0.85, z_deck, "pier_concrete", "pier_concrete", bot_cap=True)
    # Concrete safety railings along both North & South edges
    b.add_box(-314.0, 4.0, -3.45, -3.15, z_deck, z_deck + 1.15, "pier_concrete", "pier_concrete")
    b.add_box(-314.0, 4.0,  3.15,  3.45, z_deck, z_deck + 1.15, "pier_concrete", "pier_concrete")

    # Twin rows of concrete marine pilings every 12 m extending deep into seafloor (z = -12 m -> z_deck)
    for px in np.arange(0.0, -315.0, -12.0):
        b.add_cyl(px, -2.5, -12.0, z_deck - 0.7, 0.48, 0.44, 6, "pier_concrete", cap_top=False)
        b.add_cyl(px,  2.5, -12.0, z_deck - 0.7, 0.48, 0.44, 6, "pier_concrete", cap_top=False)
        # Cross cap beam
        b.add_box(px - 0.45, px + 0.45, -3.3, 3.3, z_deck - 1.5, z_deck - 0.8, "pier_concrete", "pier_concrete", bot_cap=True)

    # Expanded Terminal Platform (14 m = 46 ft wide, x = -314 .. -331 m) + SIO White Pump House Lab!
    b.add_box(-331.0, -314.0, -7.0, 7.0, z_deck - 1.0, z_deck, "pier_concrete", "pier_concrete", bot_cap=True)
    for px in (-318.0, -324.0, -330.0):
        for py in (-5.8, 0.0, 5.8):
            b.add_cyl(px, py, -12.0, z_deck - 0.9, 0.52, 0.48, 6, "pier_concrete", cap_top=False)
    # Iconic white oceanographic seawater pump house & instrumentation hut at tip
    b.add_box(-329.0, -318.0, -4.6, 4.6, z_deck, z_deck + 4.4, "pier_pumphouse", "white_cross")
    b.add_gable_roof(-329.0, -318.0, -4.6, 4.6, z_deck + 4.4, z_deck + 6.2, "pier_concrete", "pier_pumphouse", ridge_along="x", over=0.4)
    # Navigation light at seaward tip
    b.lights.append((-331.0, 0.0, z_deck + 2.5, "obs_red_night"))
    return b


# ===========================================================================
# 4. HOTEL DEL CORONADO (1888 Queen Anne Victorian White Resort + Iconic Red Conical Turrets!)
# ===========================================================================
def build_hotel_del_coronado() -> Builder:
    b = Builder()
    # Sunken coastal foundation & lush emerald central garden courtyard (-3.0 -> +0.8 m)
    b.add_box(-64.0, 64.0, -48.0, 48.0, -3.0, 0.8, "plaza_stone", "courtyard_lawn")

    # Four monumental 4-story white Victorian clapboard wings surrounding the iconic central garden courtyard!
    # South / Oceanfront Wing (longest signature facade facing Coronado Beach, y = -44..-28)
    b.add_box(-58.0, 58.0, -44.0, -28.0, 0.8, 16.5, "victorian_wall", "hotel_del_red")
    b.add_gable_roof(-58.0, 58.0, -44.0, -28.0, 16.5, 23.2, "hotel_del_red", "white_cross", ridge_along="x", over=0.9)
    # North / Orange Ave Wing (y = +28..+44)
    b.add_box(-54.0, 54.0, 28.0, 44.0, 0.8, 15.8, "victorian_wall", "hotel_del_red")
    b.add_gable_roof(-54.0, 54.0, 28.0, 44.0, 15.8, 22.0, "hotel_del_red", "white_cross", ridge_along="x", over=0.8)
    # West Wing (x = -58..-42)
    b.add_box(-58.0, -42.0, -32.0, 32.0, 0.8, 15.8, "victorian_wall", "hotel_del_red")
    b.add_gable_roof(-58.0, -42.0, -32.0, 32.0, 15.8, 22.2, "hotel_del_red", "white_cross", ridge_along="y", over=0.8)
    # East Wing (x = +42..+58)
    b.add_box(42.0, 58.0, -32.0, 32.0, 0.8, 15.8, "victorian_wall", "hotel_del_red")
    b.add_gable_roof(42.0, 58.0, -32.0, 32.0, 15.8, 22.2, "hotel_del_red", "white_cross", ridge_along="y", over=0.8)

    # Crown Room Clear-Span Ballroom Wing (grand gabled oceanfront hall projecting southwest!)
    b.add_box(-56.0, -22.0, -54.0, -42.0, 0.8, 15.0, "victorian_wall", "hotel_del_red")
    b.add_gable_roof(-56.0, -22.0, -54.0, -42.0, 15.0, 22.5, "hotel_del_red", "white_cross", ridge_along="x", over=0.8)

    # THE ICONIC GRAND CYLINDRICAL VICTORIAN TURRET (SW Beachfront Corner — 120 ft roof + 140 ft flagpole!)
    b.add_cyl(-56.0, -42.0, 0.8, 22.5, 10.5, 10.2, 20, "victorian_wall", "white_cross")
    # Wraparound upper gallery cornice
    b.add_cyl(-56.0, -42.0, 22.2, 23.4, 11.4, 11.4, 20, "white_cross", "hotel_del_red")
    # Towering bright red conical Victorian witch-hat spire (23.4 -> 36.8 m = 121 ft!)
    b.add_cone(-56.0, -42.0, 23.3, 36.8, 11.3, 20, "hotel_del_red")
    # Flagpole mast to 42.7 m (140 ft)
    b.add_cyl(-56.0, -42.0, 36.5, 42.7, 0.22, 0.10, 8, "white_cross", "gold_brass")

    # Four Secondary Conical Red Victorian Turrets & Cupolas framing the resort silhouette!
    for tx, ty, r_t, z_eave, z_tip in [
        (56.0, -42.0, 7.2, 19.5, 30.5),   # SE oceanfront turret
        (0.0,  -44.0, 6.4, 19.0, 29.0),   # Center oceanfront pavilion cupola
        (-52.0, 42.0, 6.2, 18.5, 28.0),   # NW Orange Ave corner turret
        (52.0,  42.0, 6.2, 18.5, 28.0),   # NE Orange Ave corner turret
    ]:
        b.add_cyl(tx, ty, 0.8, z_eave, r_t, r_t * 0.96, 16, "victorian_wall", "white_cross")
        b.add_cyl(tx, ty, z_eave - 0.3, z_eave + 0.6, r_t + 0.6, r_t + 0.6, 16, "white_cross", "hotel_del_red")
        b.add_cone(tx, ty, z_eave + 0.5, z_tip, r_t + 0.55, 16, "hotel_del_red")
        b.add_cyl(tx, ty, z_tip - 0.2, z_tip + 2.4, 0.12, 0.06, 6, "gold_brass", "gold_brass")

    return b


# ===========================================================================
# 5. OLD POINT LOMA LIGHTHOUSE (1855 Cape Cod Keeper's Cottage + 46 ft Black-Lantern Tower!)
# ===========================================================================
def build_point_loma_lighthouse() -> Builder:
    b = Builder()
    # Sunken cliffside terrace foundation (-6.0 -> +0.8 m) + historic low white stone perimeter wall
    b.add_box(-13.0, 13.0, -11.0, 11.0, -6.0, 0.8, "plaza_stone", "plaza_stone")
    # Historic 1855 Cape Cod whitewashed keeper's cottage (11.6 m x 8.6 m, walls to 5.4 m)
    b.add_box(-5.8, 5.8, -4.3, 4.3, 0.8, 5.4, "victorian_wall", "white_cross")
    # Steep historic dark-red shingled gable roof (5.4 -> 8.6 m)
    b.add_gable_roof(-5.8, 5.8, -4.3, 4.3, 5.4, 8.6, "red_shingle_dark", "white_cross", ridge_along="x", over=0.5)
    # Side brick/whitewashed chimney
    b.add_box(3.2, 4.3, -1.0, 0.4, 5.0, 9.5, "white_cross", "cast_iron_black")

    # Central Whitewashed Cylindrical Lighthouse Tower rising right through the roof ridge (z = 5.0 -> 11.4 m)
    b.add_cyl(0.0, 0.0, 4.5, 11.4, 1.85, 1.55, 16, "white_cross", "cast_iron_black")
    # Iconic Black Cast-Iron Gallery Deck & Railing (11.4 -> 12.2 m)
    b.add_cyl(0.0, 0.0, 11.3, 11.8, 2.25, 2.25, 16, "cast_iron_black", "cast_iron_black", cap_bot=True)
    # Glowing Warm Fresnel Lantern Room (11.8 -> 13.5 m)
    b.add_cyl(0.0, 0.0, 11.8, 13.5, 1.25, 1.25, 12, "lighthouse_lens", "cast_iron_black")
    # Conical Black Cast-Iron Roof + Brass Ball & Weathervane (13.5 -> 14.8 m = 48.5 ft!)
    b.add_cone(0.0, 0.0, 13.45, 14.55, 1.48, 12, "cast_iron_black")
    b.add_cyl(0.0, 0.0, 14.4, 15.2, 0.08, 0.05, 6, "gold_brass", "gold_brass")
    b.lights.append((0.0, 0.0, 12.7, "apt_beacon_white_axial"))
    return b


# ===========================================================================
# 6. SEAWORLD SKYTOWER (320 ft / 97.5 m Turquoise & White Observation Spire + Rotating Glass Gondola!)
# ===========================================================================
def build_seaworld_skytower() -> Builder:
    b = Builder()
    # Sunken coastal pad & circular Mission Bay loading pavilion (-3.0 -> +5.0 m)
    b.add_cyl(0.0, 0.0, -3.0, 0.4, 12.0, 12.0, 20, "plaza_stone", "plaza_stone")
    b.add_cyl(0.0, 0.0, 0.4, 4.8, 9.5, 9.5, 20, "gondola_glass", "skytower_teal")
    b.add_cone(0.0, 0.0, 4.8, 7.6, 10.2, 20, "skytower_teal")

    # Tapered 97.5 m (320 ft) Turquoise & Crisp-White Alternating Tubular Spire!
    segments = [
        (4.5,  24.0, 2.85, 2.45, "skytower_teal"),
        (24.0, 44.0, 2.45, 2.15, "white_cross"),
        (44.0, 64.0, 2.15, 1.85, "skytower_teal"),
        (64.0, 80.0, 1.85, 1.45, "white_cross"),
        (80.0, 88.0, 1.45, 0.90, "skytower_teal"),
        (88.0, 97.5, 0.90, 0.22, "white_cross"),
    ]
    for z0, z1, r0, r1, mat in segments:
        b.add_cyl(0.0, 0.0, z0, z1, r0, r1, 16, mat, mat, cap_top=(z1 >= 97.0))

    # Iconic Double-Deck Saucer-Shaped Rotating Glass Observation Gondola (mid-ascent at z = 56..62 m!)
    b.add_cyl(0.0, 0.0, 55.2, 56.4, 4.2, 6.8, 24, "skytower_teal", "skytower_teal", cap_bot=True)
    b.add_cyl(0.0, 0.0, 56.4, 61.2, 6.9, 6.9, 24, "gondola_glass", "white_cross")
    b.add_cyl(0.0, 0.0, 61.2, 62.6, 6.8, 3.8, 24, "white_cross", "white_cross")

    # Aviation obstruction lights at 97.5 m peak + mid-tower!
    b.lights.append((0.0, 0.0, 97.8, "obs_red_night"))
    b.lights.append((0.0, 0.0, 97.8, "obs_strobe_day"))
    b.lights.append((2.1, 0.0, 50.0, "obs_red_night"))
    b.lights.append((-2.1, 0.0, 50.0, "obs_red_night"))
    return b


# ===========================================================================
# 5. DEL MAR RACETRACK (Mission Revival Terracotta Grandstand + Iconic Coastal Oval!)
# ===========================================================================
def build_del_mar_racetrack() -> Builder:
    b = Builder()
    # Mission Revival grandstand (~175 m long x 36 m deep x 24 m tall) overlooking the oval track!
    # Sunken coastal foundation & concourse apron
    b.add_box(-96.0, 96.0, -24.0, 24.0, -3.0, 0.8, "plaza_stone", "plaza_stone")
    # Grandstand main stucco pavilion (white/warm plaster + tiered seating + iconic red-terracotta Mission roof!)
    b.add_box(-86.0, 86.0, -14.0, 14.0, 0.8, 17.5, "victorian_wall", "red_shingle_dark")
    # Steep Mission Revival terracotta-red hipped/gabled roof + projecting spectator canopy facing the track (-Y)
    b.add_gable_roof(-86.0, 86.0, -14.0, 14.0, 17.5, 24.5, "red_shingle_dark", "white_cross", ridge_along="x", over=1.6)
    # Projecting shaded grandstand awning facing the homestretch (-Y = track side)
    b.add_box(-84.0, 84.0, -23.5, -13.5, 16.5, 17.8, "white_cross", "red_shingle_dark", bot_cap=True)
    # Colonaded spectator support pillars along the homestretch overhang
    for px in np.linspace(-78.0, 78.0, 10):
        b.add_cyl(px, -21.5, 0.8, 16.6, 0.55, 0.50, 8, "white_cross", cap_top=False)
    # Signature twin Mission Revival Spanish bell towers flanking the central grandstand!
    for tx in (-28.0, 28.0):
        b.add_box(tx - 5.5, tx + 5.5, -12.0, 4.0, 16.0, 29.5, "white_cross", "red_shingle_dark")
        b.add_gable_roof(tx - 5.5, tx + 5.5, -12.0, 4.0, 29.5, 33.5, "red_shingle_dark", "white_cross", ridge_along="x", over=0.7)
    # Stepped grandstand seating deck looking out over the turf/dirt homestretch
    b.add_quad((-82.0, -22.5, 1.5), (82.0, -22.5, 1.5), (82.0, -13.5, 12.0), (-82.0, -13.5, 12.0), "black_granite")
    # Infield turf accent strip & iconic white turf-club finish-line booth
    b.add_box(-6.0, 6.0, -27.0, -23.0, 0.8, 12.5, "white_cross", "red_shingle_dark")
    b.lights.append((-28.0, -4.0, 34.0, "obs_red_night"))
    b.lights.append(( 28.0, -4.0, 34.0, "obs_red_night"))
    return b


if __name__ == "__main__":
    generate_landmarks_atlas()
    export_landmark("SD_Geisel_Library",      build_geisel_library(),    lod_m=22000.0)
    export_landmark("SD_MtSoledad_Cross",     build_mt_soledad(),        lod_m=24000.0)
    export_landmark("SD_Scripps_Pier",        build_scripps_pier(),      lod_m=18000.0)
    export_landmark("SD_SeaWorld_Skytower",   build_seaworld_skytower(), lod_m=28000.0)
    export_landmark("SD_Del_Mar_Racetrack",   build_del_mar_racetrack(), lod_m=24000.0)
