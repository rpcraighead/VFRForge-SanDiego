#!/usr/bin/env python3
"""
Flagship Apache-2.0 High-Detail Build: Snapdragon Stadium (SDSU Mission Valley, San Diego).

Licensed under the Apache License, Version 2.0 (see LICENSE).
Verified directly against aerial photography of Snapdragon Stadium (Gensler / Clark Construction):
  - Completely OPEN-AIR stadium (no monolithic flat canopy roof!)
  - Tall asymmetric West Sideline (Home):
      * Lower seating bowl + recessed white-fascia & dark-glass West Club / Suites ribbon
      * Soaring cantilevered 300-level Upper Deck with exposed angled V-braced dark-steel legs
      * 6 iconic forward-leaning dark-steel LED lighting masts rising behind & arching over the top rim
  - Lower East Sideline (Visitor):
      * Cantilevered open-air 2-tier concrete/steel deck on exposed angled dark-steel V-legs
      * 5 slender angled dark-steel light masts along the upper rim
  - North End Zone (Steep dark-charcoal student safe-standing bowl) + diagonal corner LED videoboard
  - South End Zone (Wide-open porous pedestrian concourse & lower rim + standalone Gensler
    beige/concrete "neighborhood" concession pavilions + 2nd diagonal corner videoboard + tall corner light poles)
  - Bashor Field: realistic California olive-emerald natural grass with subtle mowed stripes,
    yard lines, hash marks, midfield emblem, and yellow steel football goalposts
  - 4096x4096 realistic weathered concrete, brushed steel, multi-tone stadium seating,
    natural turf & game-night _LIT PBR textures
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

UV_REGIONS = {
    "turf_field":       (0.01, 0.51, 0.49, 0.99),  # Realistic California olive-emerald grass, mowed stripes, crisp yard lines
    "seat_upper_west":  (0.51, 0.76, 0.74, 0.99),  # Silver-gray concrete treads + muted Aztec red/charcoal seats + white aisles
    "seat_dark_bowl":   (0.76, 0.76, 0.99, 0.99),  # Deep charcoal-black student/lower seating bowl + bright concrete stairs
    "concrete_weath":   (0.51, 0.51, 0.74, 0.74),  # Realistic weathered cast concrete w/ formwork joints & AO
    "dark_steel":       (0.76, 0.51, 0.99, 0.74),  # Brushed matte charcoal structural steel (diagrid legs, masts, trusses)
    "club_glass":       (0.01, 0.26, 0.49, 0.49),  # White horizontal fascia + dark-tinted West Club/suites glass + warm night glow
    "videoboard":       (0.51, 0.26, 0.99, 0.49),  # Crisp LED scoreboard display w/ dark bezel & broadcast lighting
    "plaza_pavers":     (0.01, 0.01, 0.49, 0.24),  # Warm sunlit Mission Valley concrete pedestrian pavers + expansion joints
    "pavilion_stucco":  (0.51, 0.01, 0.74, 0.24),  # Gensler standalone warm-tan/cream concession pavilion facades + rollup bays
    "light_and_gold":   (0.76, 0.01, 0.99, 0.24),  # Top half: bright LED floodlight matrix | Bottom half: yellow football goalpost
}


def fbm_noise(h, w, rng, octaves=(2, 8, 32, 96)):
    acc = np.zeros((h, w), dtype=np.float32)
    amp = 0.5
    for sc in octaves:
        sh, sw = max(2, h // sc), max(2, w // sc)
        small = rng.normal(0.0, 1.0, (sh, sw)).astype(np.float32)
        up = np.asarray(Image.fromarray(small, mode="F").resize((w, h), Image.BILINEAR), dtype=np.float32)
        acc += up * amp
        amp *= 0.55
    return acc / max(1e-5, np.std(acc))


def generate_textures_4k():
    S = 4096
    rng = np.random.default_rng(2022)
    alb = np.zeros((S, S, 3), dtype=np.float32)
    nml = np.zeros((S, S, 4), dtype=np.float32)
    nml[:, :, 0] = 128.0
    nml[:, :, 1] = 128.0
    nml[:, :, 2] = 0.0
    nml[:, :, 3] = 44.0
    lit = np.zeros((S, S, 3), dtype=np.float32)

    def reg(name):
        u0, v0, u1, v1 = UV_REGIONS[name]
        x0, x1 = int(u0 * S), int(u1 * S)
        y0, y1 = int((1.0 - v1) * S), int((1.0 - v0) * S)
        return slice(y0, y1), slice(x0, x1), (y1 - y0, x1 - x0)

    # 1. turf_field: Natural California olive-emerald grass (matching snapdragon_1.jpg — NOT cartoon neon!)
    ys, xs, (h, w) = reg("turf_field")
    v = np.linspace(1.0, 0.0, h)[:, None]
    u = np.linspace(0.0, 1.0, w)[None, :]
    macro = fbm_noise(h, w, rng, octaves=(16, 48, 128))
    blade = rng.normal(0.0, 4.0, (h, w)).astype(np.float32)
    stripe = ((np.floor((v - 0.14) / 0.72 * 20.0) % 2.0) == 0).astype(np.float32)
    # Realistic warm natural grass RGB (~64, 102, 56 alternating with ~56, 92, 49)
    in_field = (u >= 0.11) & (u <= 0.89) & (v >= 0.06) & (v <= 0.94)
    in_ez = in_field & ((v < 0.14) | (v > 0.86))
    in_play = in_field & (~in_ez)

    gr = np.where(stripe > 0.5, 68.0, 58.0) + macro * 5.0 + blade
    gg = np.where(stripe > 0.5, 106.0, 94.0) + macro * 6.0 + blade
    gb = np.where(stripe > 0.5, 58.0, 50.0) + macro * 4.0 + blade
    # Subtle darker turf perimeter apron around pitch
    alb[ys, xs, 0] = np.where(in_field, gr, 52.0 + macro * 4.0 + blade)
    alb[ys, xs, 1] = np.where(in_field, gg, 78.0 + macro * 4.0 + blade)
    alb[ys, xs, 2] = np.where(in_field, gb, 48.0 + macro * 3.0 + blade)
    # Subtle endzone turf tint (clean natural grass w/ faint dark-green painted contrast like snapdragon_1.jpg!)
    alb[ys, xs, 0] = np.where(in_ez, alb[ys, xs, 0] * 0.88, alb[ys, xs, 0])
    alb[ys, xs, 1] = np.where(in_ez, alb[ys, xs, 1] * 0.88, alb[ys, xs, 1])

    # Crisp white yard lines (every 5 yards!), sideline borders, goal lines & hash marks
    yd5 = ((v - 0.14) / 0.72) * 20.0
    is_yline = in_play & (np.abs(yd5 - np.round(yd5)) < 0.045)
    is_hash = in_play & (np.abs(yd5 * 5.0 - np.round(yd5 * 5.0)) < 0.18) & ((np.abs(u - 0.42) < 0.012) | (np.abs(u - 0.58) < 0.012))
    is_side = ((np.abs(u - 0.11) < 0.007) | (np.abs(u - 0.89) < 0.007)) & (v >= 0.06) & (v <= 0.94)
    is_end = ((np.abs(v - 0.06) < 0.006) | (np.abs(v - 0.94) < 0.006) | (np.abs(v - 0.14) < 0.006) | (np.abs(v - 0.86) < 0.006)) & (u >= 0.11) & (u <= 0.89)
    # Subtle midfield crest
    dc = np.hypot((u - 0.5) * 1.4, (v - 0.5) * 2.0)
    is_w = is_yline | is_hash | is_side | is_end | ((dc < 0.052) & (dc > 0.038))
    for c, wc in enumerate([232.0, 232.0, 226.0]):
        alb[ys, xs, c] = np.where(is_w, wc, alb[ys, xs, c])
    alb[ys, xs] = np.clip(alb[ys, xs], 0, 255)
    nml[ys, xs, 0] = np.clip(128.0 + blade * 3.0, 90, 166)
    nml[ys, xs, 1] = np.clip(128.0 + blade * 3.0, 90, 166)
    nml[ys, xs, 3] = 20.0
    lit[ys, xs] = np.clip(alb[ys, xs] * 0.92, 0, 255)

    # 2. seat_upper_west: Silver-gray concrete deck + muted terracotta-red/charcoal individual seat rows + bright aisles (matches snapdragon_1.jpg!)
    ys, xs, (h, w) = reg("seat_upper_west")
    v = np.linspace(1.0, 0.0, h)[:, None]
    u = np.linspace(0.0, 1.0, w)[None, :]
    noise = rng.normal(0.0, 6.0, (h, w)).astype(np.float32)
    row_p = (v * 34.0) % 1.0
    is_aisle = ((u * 7.0) % 1.0) < 0.11
    is_riser = row_p < 0.34
    is_seat = (~is_aisle) & (~is_riser) & (((u * 120.0) % 1.0) > 0.18)
    # Sunlit pale concrete treads + muted brick-crimson/charcoal seats (just like the upper-right deck in snapdragon_1.jpg!)
    sr = np.where(is_aisle, 198.0, np.where(is_riser, 128.0, np.where(is_seat, 136.0, 162.0)))
    sg = np.where(is_aisle, 194.0, np.where(is_riser, 125.0, np.where(is_seat, 102.0, 158.0)))
    sb = np.where(is_aisle, 188.0, np.where(is_riser, 122.0, np.where(is_seat, 98.0, 152.0)))
    alb[ys, xs, 0] = np.clip(sr + noise, 0, 255)
    alb[ys, xs, 1] = np.clip(sg + noise, 0, 255)
    alb[ys, xs, 2] = np.clip(sb + noise, 0, 255)
    nml[ys, xs, 1] = np.clip(128.0 + 38.0 * np.cos(v * math.pi * 68.0), 70, 186)
    nml[ys, xs, 3] = 36.0
    lit[ys, xs] = np.clip(alb[ys, xs] * 0.54, 0, 255)

    # 3. seat_dark_bowl: Deep matte charcoal lower & North student bowl w/ crisp light concrete aisles (matches snapdragon_1.jpg!)
    ys, xs, (h, w) = reg("seat_dark_bowl")
    v = np.linspace(1.0, 0.0, h)[:, None]
    u = np.linspace(0.0, 1.0, w)[None, :]
    noise = rng.normal(0.0, 5.0, (h, w)).astype(np.float32)
    row_p = (v * 30.0) % 1.0
    is_aisle = ((u * 6.0) % 1.0) < 0.09
    is_riser = row_p < 0.30
    sr = np.where(is_aisle, 172.0, np.where(is_riser, 42.0, 62.0))
    sg = np.where(is_aisle, 170.0, np.where(is_riser, 44.0, 64.0))
    sb = np.where(is_aisle, 166.0, np.where(is_riser, 48.0, 68.0))
    alb[ys, xs, 0] = np.clip(sr + noise, 0, 255)
    alb[ys, xs, 1] = np.clip(sg + noise, 0, 255)
    alb[ys, xs, 2] = np.clip(sb + noise, 0, 255)
    nml[ys, xs, 1] = np.clip(128.0 + 35.0 * np.cos(v * math.pi * 60.0), 75, 180)
    nml[ys, xs, 3] = 34.0
    lit[ys, xs] = np.clip(alb[ys, xs] * 0.56, 0, 255)

    # 4. concrete_weath: Architectural weathered precast concrete w/ tie-holes, panel joints & contact AO
    ys, xs, (h, w) = reg("concrete_weath")
    v = np.linspace(1.0, 0.0, h)[:, None]
    u = np.linspace(0.0, 1.0, w)[None, :]
    macro = fbm_noise(h, w, rng, octaves=(12, 36, 96))
    micro = rng.normal(0.0, 4.0, (h, w)).astype(np.float32)
    joint = ((((u * 6.0) % 1.0) < 0.025) | (((v * 4.0) % 1.0) < 0.025)).astype(np.float32)
    ao = (0.74 + 0.26 * np.clip(v / 0.16, 0.0, 1.0)) * (0.84 + 0.16 * np.clip((1.0 - v) / 0.10, 0.0, 1.0))
    for c, base in enumerate([194.0, 188.0, 178.0]):
        alb[ys, xs, c] = np.clip((base + macro * 9.0 + micro) * ao * (1.0 - 0.16 * joint), 0, 255)
    nml[ys, xs, 0] = np.clip(128.0 + micro * 2.5, 84, 172)
    nml[ys, xs, 1] = np.clip(128.0 + micro * 2.5, 84, 172)
    nml[ys, xs, 3] = 38.0
    lit[ys, xs, 0] = np.clip(82.0 * ao, 0, 255)
    lit[ys, xs, 1] = np.clip(72.0 * ao, 0, 255)
    lit[ys, xs, 2] = np.clip(58.0 * ao, 0, 255)

    # 5. dark_steel: Matte charcoal structural steel (V-diagrid legs, forward-leaning light masts)
    ys, xs, (h, w) = reg("dark_steel")
    macro = fbm_noise(h, w, rng, octaves=(8, 24))
    for c, base in enumerate([46.0, 49.0, 54.0]):
        alb[ys, xs, c] = np.clip(base + macro * 4.5, 0, 255)
    nml[ys, xs, 2] = 185.0
    nml[ys, xs, 3] = 118.0
    lit[ys, xs] = 18.0

    # 6. club_glass: Crisp white concrete fascia + recessed dark-tinted West Club / suite panoramic glazing
    ys, xs, (h, w) = reg("club_glass")
    v = np.linspace(1.0, 0.0, h)[:, None]
    u = np.linspace(0.0, 1.0, w)[None, :]
    is_slab = (((v * 2.0) % 1.0) < 0.28) | (v > 0.90)
    is_mull = ((u * 18.0) % 1.0) < 0.06
    is_glass = (~is_slab) & (~is_mull)
    alb[ys, xs, 0] = np.where(is_glass, 36.0 + 18.0 * v, np.where(is_slab, 214.0, 48.0))
    alb[ys, xs, 1] = np.where(is_glass, 56.0 + 24.0 * v, np.where(is_slab, 210.0, 50.0))
    alb[ys, xs, 2] = np.where(is_glass, 74.0 + 28.0 * v, np.where(is_slab, 202.0, 55.0))
    nml[ys, xs, 2] = np.where(is_mull, 180.0, np.where(is_glass, 45.0, 0.0))
    nml[ys, xs, 3] = np.where(is_glass, 238.0, 52.0)
    lit[ys, xs, 0] = np.where(is_glass, 245.0, np.where(is_slab, 96.0, 20.0))
    lit[ys, xs, 1] = np.where(is_glass, 204.0, np.where(is_slab, 86.0, 18.0))
    lit[ys, xs, 2] = np.where(is_glass, 140.0, np.where(is_slab, 72.0, 16.0))

    # 7. videoboard: Dark steel bezel + crisp stadium broadcast LED screen
    ys, xs, (h, w) = reg("videoboard")
    v = np.linspace(1.0, 0.0, h)[:, None]
    u = np.linspace(0.0, 1.0, w)[None, :]
    in_scr = (u > 0.04) & (u < 0.96) & (v > 0.10) & (v < 0.90)
    # Modern broadcast scoreboard graphics: deep crimson top banner, dark scoreboard slate + bright score boxes
    top_b = in_scr & (v > 0.72)
    box_l = in_scr & (v <= 0.72) & (v > 0.26) & (u > 0.09) & (u < 0.34)
    box_c = in_scr & (v <= 0.72) & (v > 0.26) & (u > 0.38) & (u < 0.62)
    box_r = in_scr & (v <= 0.72) & (v > 0.26) & (u > 0.66) & (u < 0.91)
    bot_b = in_scr & (v <= 0.26)
    alb[ys, xs, 0] = np.where(top_b, 168.0, np.where(box_c, 224.0, np.where(box_l | box_r, 42.0, np.where(bot_b, 198.0, 26.0))))
    alb[ys, xs, 1] = np.where(top_b, 26.0,  np.where(box_c, 218.0, np.where(box_l | box_r, 56.0, np.where(bot_b, 168.0, 28.0))))
    alb[ys, xs, 2] = np.where(top_b, 36.0,  np.where(box_c, 206.0, np.where(box_l | box_r, 78.0, np.where(bot_b, 58.0, 32.0))))
    nml[ys, xs, 3] = np.where(in_scr, 200.0, 55.0)
    lit[ys, xs] = np.where(in_scr[:, :, None], np.clip(alb[ys, xs] * 1.12, 0, 255), 16.0)

    # 8. plaza_pavers: Sunlit warm-sand/light-gray concrete Mission Valley concourse plaza w/ paver grid & weathering
    ys, xs, (h, w) = reg("plaza_pavers")
    v = np.linspace(1.0, 0.0, h)[:, None]
    u = np.linspace(0.0, 1.0, w)[None, :]
    macro = fbm_noise(h, w, rng, octaves=(16, 48, 128))
    micro = rng.normal(0.0, 4.5, (h, w)).astype(np.float32)
    pgrid = ((((u * 24.0) % 1.0) < 0.03) | (((v * 24.0) % 1.0) < 0.03)).astype(np.float32)
    for c, base in enumerate([196.0, 189.0, 176.0]):
        alb[ys, xs, c] = np.clip((base + macro * 10.0 + micro) * (1.0 - 0.10 * pgrid), 0, 255)
    nml[ys, xs, 3] = 32.0
    lit[ys, xs, 0] = 52.0
    lit[ys, xs, 1] = 46.0
    lit[ys, xs, 2] = 36.0

    # 9. pavilion_stucco: Warm beige/cream Gensler perimeter concession pavilions w/ dark rollup bar bays!
    ys, xs, (h, w) = reg("pavilion_stucco")
    v = np.linspace(1.0, 0.0, h)[:, None]
    u = np.linspace(0.0, 1.0, w)[None, :]
    macro = fbm_noise(h, w, rng, octaves=(10, 32))
    is_bay = (v < 0.56) & (v > 0.06) & (((u * 4.0) % 1.0) > 0.16) & (((u * 4.0) % 1.0) < 0.84)
    is_fascia = v > 0.84
    ao = 0.78 + 0.22 * np.clip(v / 0.15, 0.0, 1.0)
    alb[ys, xs, 0] = np.where(is_bay, 48.0, np.where(is_fascia, 54.0, np.clip((214.0 + macro * 6.0) * ao, 0, 255)))
    alb[ys, xs, 1] = np.where(is_bay, 46.0, np.where(is_fascia, 56.0, np.clip((202.0 + macro * 6.0) * ao, 0, 255)))
    alb[ys, xs, 2] = np.where(is_bay, 44.0, np.where(is_fascia, 60.0, np.clip((180.0 + macro * 5.0) * ao, 0, 255)))
    lit[ys, xs, 0] = np.where(is_bay, 225.0, 48.0)
    lit[ys, xs, 1] = np.where(is_bay, 182.0, 42.0)
    lit[ys, xs, 2] = np.where(is_bay, 118.0, 32.0)

    # 10. light_and_gold: Top half (v > 0.5): bright LED floodlights | Bottom half (v <= 0.5): yellow football goalposts
    ys, xs, (h, w) = reg("light_and_gold")
    v = np.linspace(1.0, 0.0, h)[:, None]
    u = np.linspace(0.0, 1.0, w)[None, :]
    is_top = v > 0.5
    is_lamp = is_top & (((u * 8.0) % 1.0) > 0.18) & (((u * 8.0) % 1.0) < 0.82) & (((v * 6.0) % 1.0) > 0.20) & (((v * 6.0) % 1.0) < 0.80)
    alb[ys, xs, 0] = np.where(is_top, np.where(is_lamp, 248.0, 42.0), 232.0)
    alb[ys, xs, 1] = np.where(is_top, np.where(is_lamp, 246.0, 44.0), 192.0)
    alb[ys, xs, 2] = np.where(is_top, np.where(is_lamp, 240.0, 48.0), 42.0)
    lit[ys, xs, 0] = np.where(is_lamp, 255.0, np.where(is_top, 18.0, 140.0))
    lit[ys, xs, 1] = np.where(is_lamp, 252.0, np.where(is_top, 18.0, 118.0))
    lit[ys, xs, 2] = np.where(is_lamp, 240.0, np.where(is_top, 18.0, 26.0))

    alb_png = os.path.join(TEX_DIR, "SD_Snapdragon_Stadium.png")
    nml_png = os.path.join(TEX_DIR, "SD_Snapdragon_Stadium_NML.png")
    lit_png = os.path.join(TEX_DIR, "SD_Snapdragon_Stadium_LIT.png")
    Image.fromarray(alb.astype(np.uint8), "RGB").save(alb_png)
    Image.fromarray(nml.astype(np.uint8), "RGBA").save(nml_png)
    Image.fromarray(lit.astype(np.uint8), "RGB").save(lit_png)

    for src, dst in [
        (alb_png, os.path.join(TEX_DIR, "SD_Snapdragon_Stadium.dds")),
        (lit_png, os.path.join(TEX_DIR, "SD_Snapdragon_Stadium_LIT.dds")),
    ]:
        subprocess.run([NVCOMPRESS, "-bc1", "-fast", src, dst], check=True, stdout=subprocess.DEVNULL)
    print("Generated 4096x4096 realistic PBR/NML/LIT DDS suite for Snapdragon Stadium.")


class StadiumMesh:
    def __init__(self):
        self.tris = []
        self.lights = []

    def _uv(self, mat, u, v):
        u0, v0, u1, v1 = UV_REGIONS[mat]
        return (u0 + max(0.0, min(1.0, u)) * (u1 - u0), v0 + max(0.0, min(1.0, v)) * (v1 - v0))

    def add_tri(self, p0, p1, p2, uv0, uv1, uv2, mat):
        self.tris.append(((p0, p1, p2), (self._uv(mat, *uv0), self._uv(mat, *uv1), self._uv(mat, *uv2))))

    def add_quad(self, p0, p1, p2, p3, mat, u0=0.0, u1=1.0, v0=0.0, v1=1.0):
        self.add_tri(p0, p1, p2, (u0, v0), (u1, v0), (u1, v1), mat)
        self.add_tri(p0, p2, p3, (u0, v0), (u1, v1), (u0, v1), mat)

    def add_box(self, x0, x1, y0, y1, z0, z1, wall_mat, top_mat=None, u0=0.0, u1=1.0, v0=0.0, v1=1.0):
        if top_mat is None:
            top_mat = wall_mat
        self.add_quad((x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1), wall_mat, u0, u1, v0, v1)
        self.add_quad((x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1), wall_mat, u0, u1, v0, v1)
        self.add_quad((x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1), wall_mat, u0, u1, v0, v1)
        self.add_quad((x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1), wall_mat, u0, u1, v0, v1)
        self.add_quad((x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1), top_mat, u0, u1, v0, v1)

    def add_strut(self, p0, p1, half_w, mat):
        """Build a real 3D diagonal steel beam/truss leg from 3D point p0 to p1!"""
        dx, dy, dz = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
        L = math.sqrt(dx * dx + dy * dy + dz * dz)
        if L < 1e-4:
            return
        tx, ty, tz = dx / L, dy / L, dz / L
        # Pick orthogonal basis
        ref = (0.0, 1.0, 0.0) if abs(ty) < 0.85 else (1.0, 0.0, 0.0)
        ux = ty * ref[2] - tz * ref[1]
        uy = tz * ref[0] - tx * ref[2]
        uz = tx * ref[1] - ty * ref[0]
        ul = math.sqrt(ux * ux + uy * uy + uz * uz)
        ux, uy, uz = ux / ul * half_w, uy / ul * half_w, uz / ul * half_w
        vx = (ty * uz - tz * uy)
        vy = (tz * ux - tx * uz)
        vz = (tx * uy - ty * ux)
        vl = math.sqrt(vx * vx + vy * vy + vz * vz)
        vx, vy, vz = vx / vl * half_w, vy / vl * half_w, vz / vl * half_w

        offs = [(-ux - vx, -uy - vy, -uz - vz), (ux - vx, uy - vy, uz - vz),
                (ux + vx, uy + vy, uz + vz), (-ux + vx, -uy + vy, -uz + vz)]
        b0 = [(p0[0] + o[0], p0[1] + o[1], p0[2] + o[2]) for o in offs]
        b1 = [(p1[0] + o[0], p1[1] + o[1], p1[2] + o[2]) for o in offs]
        for i in range(4):
            j = (i + 1) % 4
            self.add_quad(b0[i], b0[j], b1[j], b1[i], mat)
        self.add_quad(b1[0], b1[1], b1[2], b1[3], mat)

    def add_cantilever_deck(self, x_in, x_out, y0, y1, z_in, z_out, slab_thick, seat_mat, under_mat):
        """Build a sleek cantilevered open-air seating deck (NO bulky solid concrete wall underneath!)."""
        if x_out > x_in:
            # East stand: seats face -X
            self.add_quad((x_in, y1, z_in), (x_in, y0, z_in), (x_out, y0, z_out), (x_out, y1, z_out), seat_mat)
            # Sloped structural underside
            self.add_quad((x_in, y0, z_in - slab_thick), (x_in, y1, z_in - slab_thick), (x_out, y1, z_out - slab_thick), (x_out, y0, z_out - slab_thick), under_mat)
            # Front fascia & back rim
            self.add_quad((x_in, y1, z_in - slab_thick), (x_in, y0, z_in - slab_thick), (x_in, y0, z_in), (x_in, y1, z_in), under_mat)
            self.add_quad((x_out, y0, z_out - slab_thick), (x_out, y1, z_out - slab_thick), (x_out, y1, z_out + 1.1), (x_out, y0, z_out + 1.1), under_mat)
            # Side end caps
            self.add_quad((x_in, y0, z_in - slab_thick), (x_out, y0, z_out - slab_thick), (x_out, y0, z_out), (x_in, y0, z_in), under_mat)
            self.add_quad((x_out, y1, z_out - slab_thick), (x_in, y1, z_in - slab_thick), (x_in, y1, z_in), (x_out, y1, z_out), under_mat)
        else:
            # West stand: seats face +X
            self.add_quad((x_in, y0, z_in), (x_in, y1, z_in), (x_out, y1, z_out), (x_out, y0, z_out), seat_mat)
            self.add_quad((x_in, y1, z_in - slab_thick), (x_in, y0, z_in - slab_thick), (x_out, y0, z_out - slab_thick), (x_out, y1, z_out - slab_thick), under_mat)
            self.add_quad((x_in, y0, z_in - slab_thick), (x_in, y1, z_in - slab_thick), (x_in, y1, z_in), (x_in, y0, z_in), under_mat)
            self.add_quad((x_out, y1, z_out - slab_thick), (x_out, y0, z_out - slab_thick), (x_out, y0, z_out + 1.2), (x_out, y1, z_out + 1.2), under_mat)
            self.add_quad((x_out, y0, z_out - slab_thick), (x_in, y0, z_in - slab_thick), (x_in, y0, z_in), (x_out, y0, z_out), under_mat)
            self.add_quad((x_in, y1, z_in - slab_thick), (x_out, y1, z_out - slab_thick), (x_out, y1, z_out), (x_in, y1, z_in), under_mat)

    def add_endzone_bowl(self, x0, x1, y_in, y_out, z_in, z_out, z_base, seat_mat, back_mat):
        if y_out > y_in:
            self.add_quad((x0, y_in, z_in), (x1, y_in, z_in), (x1, y_out, z_out), (x0, y_out, z_out), seat_mat)
            self.add_quad((x0, y_in, z_base), (x1, y_in, z_base), (x1, y_in, z_in), (x0, y_in, z_in), back_mat)
            self.add_quad((x1, y_out, z_base), (x0, y_out, z_base), (x0, y_out, z_out), (x1, y_out, z_out), back_mat)
            self.add_quad((x0, y_out, z_base), (x0, y_in, z_base), (x0, y_in, z_in), (x0, y_out, z_out), back_mat)
            self.add_quad((x1, y_in, z_base), (x1, y_out, z_base), (x1, y_out, z_out), (x1, y_in, z_in), back_mat)
        else:
            self.add_quad((x1, y_in, z_in), (x0, y_in, z_in), (x0, y_out, z_out), (x1, y_out, z_out), seat_mat)
            self.add_quad((x1, y_in, z_base), (x0, y_in, z_base), (x0, y_in, z_in), (x1, y_in, z_in), back_mat)
            self.add_quad((x0, y_out, z_base), (x1, y_out, z_base), (x1, y_out, z_out), (x0, y_out, z_out), back_mat)
            self.add_quad((x0, y_in, z_base), (x0, y_out, z_base), (x0, y_out, z_out), (x0, y_in, z_in), back_mat)
            self.add_quad((x1, y_out, z_base), (x1, y_in, z_base), (x1, y_in, z_in), (x1, y_out, z_out), back_mat)

    def add_oriented_board(self, cx, cy, z0, z1, width, thick, yaw_deg):
        """Diagonal corner-mounted LED videoboard (matching snapdragon_1.jpg!)."""
        rad = math.radians(yaw_deg)
        tx, ty = math.cos(rad), math.sin(rad)
        nx, ny = -ty, tx  # normal facing toward field!
        hw, ht = width * 0.5, thick * 0.5
        # Steel backing housing
        pts = [
            (cx - tx * hw - nx * ht, cy - ty * hw - ny * ht),
            (cx + tx * hw - nx * ht, cy + ty * hw - ny * ht),
            (cx + tx * hw + nx * ht, cy + ty * hw + ny * ht),
            (cx - tx * hw + nx * ht, cy - ty * hw + ny * ht),
        ]
        for i in range(4):
            j = (i + 1) % 4
            mat = "videoboard" if i == 2 else "dark_steel"
            if i == 2:
                # Front LED screen facing +normal (reverse edge order so outward normal = +n)
                self.add_quad((pts[2][0], pts[2][1], z0), (pts[3][0], pts[3][1], z0),
                              (pts[3][0], pts[3][1], z1), (pts[2][0], pts[2][1], z1), "videoboard")
            else:
                self.add_quad((pts[i][0], pts[i][1], z0), (pts[j][0], pts[j][1], z0),
                              (pts[j][0], pts[j][1], z1), (pts[i][0], pts[i][1], z1), "dark_steel")
        self.add_quad((pts[0][0], pts[0][1], z1), (pts[1][0], pts[1][1], z1),
                      (pts[2][0], pts[2][1], z1), (pts[3][0], pts[3][1], z1), "dark_steel")
        # Twin steel truss legs down to plaza
        for s in (-width * 0.30, width * 0.30):
            lx, ly = cx + tx * s, cy + ty * s
            self.add_strut((lx, ly, 0.5), (lx, ly, z0 + 1.0), 0.75, "dark_steel")


def build_snapdragon_stadium() -> StadiumMesh:
    sm = StadiumMesh()

    # 1. Wide Mission Valley Concrete Pedestrian Concourse Plaza (-3.5 m sunken foundation -> +0.5 m)
    sm.add_box(-96.0, 96.0, -114.0, 114.0, -3.5, 0.5, "concrete_weath", "plaza_pavers")

    # 2. Bashor Field — Natural California Olive-Emerald Turf (124 m N-S x 70 m E-W)
    sm.add_quad((-35.0, -62.0, 0.62), (35.0, -62.0, 0.62), (35.0, 62.0, 0.62), (-35.0, 62.0, 0.62), "turf_field")

    # Yellow steel football goalposts at both endzones (y = +/- 54.5 m)
    for gy in (-54.5, 54.5):
        sm.add_box(-0.18, 0.18, gy - 0.18, gy + 0.18, 0.6, 3.3, "light_and_gold", "light_and_gold", v0=0.05, v1=0.42)
        sm.add_box(-3.0, 3.0, gy - 0.14, gy + 0.14, 3.1, 3.4, "light_and_gold", "light_and_gold", v0=0.05, v1=0.42)
        sm.add_box(-3.0, -2.75, gy - 0.14, gy + 0.14, 3.3, 10.5, "light_and_gold", "light_and_gold", v0=0.05, v1=0.42)
        sm.add_box(2.75, 3.0, gy - 0.14, gy + 0.14, 3.3, 10.5, "light_and_gold", "light_and_gold", v0=0.05, v1=0.42)

    # 3. WEST SIDELINE (Home Side — TALL OPEN-AIR 3-Tier Grandstand, NO monolithic flat roof! Matches snapdragon_1.jpg!)
    # Lower Bowl (100s) — light silver-gray stepped concrete deck
    sm.add_cantilever_deck(-36.5, -56.0, -64.0, 64.0, 1.8, 12.2, 1.6, "seat_upper_west", "concrete_weath")
    # Recessed West Club & Suites (200s Glass Ribbon + crisp white concrete fascia!)
    sm.add_box(-69.0, -54.5, -58.0, 58.0, 0.5, 19.8, "club_glass", "concrete_weath")
    # Soaring Open-Air Cantilevered 300-Level Upper Deck (silver/crimson seats, open to San Diego sky!)
    sm.add_cantilever_deck(-54.0, -78.0, -58.0, 58.0, 19.8, 35.8, 2.2, "seat_upper_west", "concrete_weath")

    # Exposed angled dark-steel V-braced diagrid legs supporting West Upper Deck + 6 Forward-Leaning LED Light Masts!
    for wy in np.linspace(-50.0, 50.0, 6):
        # Diagonal V-support steel struts from plaza up to upper deck underside
        sm.add_strut((-79.5, wy - 4.0, 0.5), (-76.0, wy, 34.5), 0.72, "dark_steel")
        sm.add_strut((-79.5, wy + 4.0, 0.5), (-76.0, wy, 34.5), 0.72, "dark_steel")
        sm.add_strut((-72.0, wy, 0.5), (-68.0, wy, 26.5), 0.60, "dark_steel")
        # Iconic forward-leaning dark-steel light-mast truss arching UP & OVER top rim of West Upper Deck!
        sm.add_strut((-78.0, wy, 34.5), (-70.0, wy, 45.5), 0.62, "dark_steel")
        # Compact LED floodlight array at mast tip facing East onto field
        sm.add_box(-71.2, -68.8, wy - 3.6, wy + 3.6, 44.2, 46.8, "dark_steel", "dark_steel")
        sm.add_quad((-68.7, wy - 3.3, 44.4), (-68.7, wy + 3.3, 44.4), (-68.7, wy + 3.3, 46.6), (-68.7, wy - 3.3, 46.6),
                    "light_and_gold", v0=0.55, v1=0.98)
    sm.lights.append((-70.0, -50.0, 47.4, "obs_red_night"))
    sm.lights.append((-70.0, +50.0, 47.4, "obs_red_night"))

    # 4. EAST SIDELINE (Visitor Side — Sleek Cantilevered Open-Air 2-Tier Bowl on Angled Dark-Steel V-Legs!)
    sm.add_cantilever_deck(36.5, 55.0, -64.0, 64.0, 1.8, 11.6, 1.4, "seat_dark_bowl", "concrete_weath")
    sm.add_cantilever_deck(53.0, 72.0, -56.0, 56.0, 11.8, 22.8, 1.8, "seat_upper_west", "concrete_weath")
    # Open porous concourse underneath supported by exposed angled dark-steel V-legs + 5 angled LED light masts!
    for ey in np.linspace(-48.0, 48.0, 5):
        sm.add_strut((74.0, ey - 3.8, 0.5), (70.5, ey, 22.0), 0.62, "dark_steel")
        sm.add_strut((74.0, ey + 3.8, 0.5), (70.5, ey, 22.0), 0.62, "dark_steel")
        sm.add_strut((62.0, ey, 0.5), (58.0, ey, 14.0), 0.52, "dark_steel")
        # Slender forward-leaning steel light mast rising from East upper rim!
        sm.add_strut((71.8, ey, 22.4), (66.5, ey, 35.5), 0.52, "dark_steel")
        sm.add_box(65.4, 67.4, ey - 3.0, ey + 3.0, 34.4, 36.6, "dark_steel", "dark_steel")
        sm.add_quad((65.3, ey + 2.8, 34.6), (65.3, ey - 2.8, 34.6), (65.3, ey - 2.8, 36.4), (65.3, ey + 2.8, 36.4),
                    "light_and_gold", v0=0.55, v1=0.98)
    sm.lights.append((66.5, -48.0, 37.2, "obs_red_night"))
    sm.lights.append((66.5, +48.0, 37.2, "obs_red_night"))

    # 5. NORTH END ZONE (Steep Dark-Charcoal Continuous Bowl — matches left side of snapdragon_1.jpg!)
    sm.add_endzone_bowl(-44.0, 44.0, 62.5, 86.0, 1.8, 16.5, 0.5, "seat_dark_bowl", "concrete_weath")
    # Diagonal Corner Main LED Videoboard (NE corner angled inward toward West & South stands!)
    sm.add_oriented_board(52.0, 74.0, 12.0, 26.5, width=32.0, thick=2.6, yaw_deg=135.0)

    # 6. SOUTH END ZONE (Low Open-Air Horseshoe Bowl + Wide Porous Plaza + 2nd Corner Videoboard!)
    sm.add_endzone_bowl(-42.0, 42.0, -62.5, -75.0, 1.8, 8.2, 0.5, "seat_dark_bowl", "concrete_weath")
    # Signature jutting coastal "Sycuan Pier" standing decks over lower bowl!
    sm.add_box(-26.0, -9.0, -76.0, -67.5, 8.0, 9.2, "dark_steel", "plaza_pavers")
    sm.add_box(9.0, 26.0, -76.0, -67.5, 8.0, 9.2, "dark_steel", "plaza_pavers")
    # Second diagonal videoboard tucked at SW corner (matches snapdragon_1.jpg!)
    sm.add_oriented_board(-52.0, -72.0, 11.0, 23.0, width=26.0, thick=2.4, yaw_deg=-45.0)
    # Standalone tall corner stadium floodlight mast on SE open plaza (visible in snapdragon_1.jpg!)
    sm.add_strut((44.0, -82.0, 0.5), (44.0, -82.0, 38.0), 0.55, "dark_steel")
    sm.add_box(41.0, 47.0, -83.2, -80.8, 36.2, 39.0, "dark_steel", "dark_steel")
    sm.add_quad((41.2, -80.7, 36.4), (46.8, -80.7, 36.4), (46.8, -80.7, 38.8), (41.2, -80.7, 38.8),
                "light_and_gold", v0=0.55, v1=0.98)

    # 7. Standalone Gensler Warm-Tan Concrete "Neighborhood" Concession & Bar Pavilions around Perimeter Plazas!
    # (Directly visible in snapdragon_1.jpg around the South & East entry plazas!)
    pavilions = [
        (76.0, 90.0, -45.0, -24.0, 7.2),
        (76.0, 90.0, -14.0,   8.0, 6.8),
        (76.0, 90.0,  18.0,  40.0, 7.2),
        (-36.0, -10.0, -104.0, -91.0, 6.8),
        (12.0,   38.0, -104.0, -91.0, 6.8),
        (-28.0,  20.0,  93.0, 105.0, 7.4),
    ]
    for x0, x1, y0, y1, zh in pavilions:
        sm.add_box(x0, x1, y0, y1, 0.5, zh, "pavilion_stucco", "concrete_weath")
        # Rooftop parapet & small HVAC box on each pavilion
        sm.add_box(x0 + 2.5, x0 + 6.5, y0 + 3.0, y0 + 7.0, zh, zh + 1.3, "dark_steel", "dark_steel")

    return sm


def compute_normal(p0, p1, p2):
    ux, uy, uz = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
    vx, vy, vz = p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2]
    nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
    L = math.sqrt(nx * nx + ny * ny + nz * nz)
    return (nx / L, ny / L, nz / L) if L > 1e-8 else (0.0, 0.0, 1.0)


def export_all(sm: StadiumMesh):
    verts, indices = [], []
    for (p0, p1, p2), (uv0, uv1, uv2) in sm.tris:
        n = compute_normal(p0, p1, p2)
        xp_n = (n[0], n[2], -n[1])
        base = len(verts)
        for p, uv in ((p0, uv0), (p1, uv1), (p2, uv2)):
            verts.append((p[0], p[2], -p[1], xp_n[0], xp_n[1], xp_n[2], uv[0], uv[1]))
        indices.extend([base, base + 2, base + 1])

    xp_obj = os.path.join(OBJ_DIR, "SD_Snapdragon_Stadium.obj")
    with open(xp_obj, "w", encoding="utf-8", newline="\n") as f:
        f.write("I\n800\nOBJ\n\n")
        f.write("TEXTURE ../textures/SD_Snapdragon_Stadium.dds\n")
        f.write("TEXTURE_NORMAL ../textures/SD_Snapdragon_Stadium_NML.png\n")
        f.write("TEXTURE_LIT ../textures/SD_Snapdragon_Stadium_LIT.dds\n")
        f.write("NORMAL_METALNESS\n")
        f.write("GLOBAL_specular 1.0\n")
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
        f.write("\nATTR_LOD 0.0 26000.0\nATTR_shiny_rat 1.0\n")
        f.write(f"TRIS 0 {len(indices)}\n\n")
        for lx, ly, lz, lname in sm.lights:
            f.write(f"LIGHT_NAMED {lname} {lx:.2f} {lz:.2f} {-ly:.2f}\n")
    print(f"Exported XP12 OBJ8: {xp_obj} ({len(sm.tris):,} tris)")

    wf_obj = os.path.join(BLENDER_DIR, "SD_Snapdragon_Stadium.obj")
    with open(wf_obj, "w", encoding="utf-8", newline="\n") as f:
        f.write("# Snapdragon Stadium (High-Detail Apache-2.0 Model)\n")
        f.write("o Snapdragon_Stadium\n")
        for (p0, p1, p2), (uv0, uv1, uv2) in sm.tris:
            for p in (p0, p1, p2):
                f.write(f"v {p[0]:.3f} {p[1]:.3f} {p[2]:.3f}\n")
            for uv in (uv0, uv1, uv2):
                f.write(f"vt {uv[0]:.5f} {uv[1]:.5f}\n")
        for i in range(len(sm.tris)):
            a, b, c = i * 3 + 1, i * 3 + 2, i * 3 + 3
            f.write(f"f {a}/{a} {b}/{b} {c}/{c}\n")
    print(f"Exported Blender Wavefront OBJ: {wf_obj}")


if __name__ == "__main__":
    generate_textures_4k()
    sm = build_snapdragon_stadium()
    export_all(sm)
