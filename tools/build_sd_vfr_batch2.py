#!/usr/bin/env python3
"""
Apache-2.0 Builder for San Diego TAC VFR Landmarks Batch 2 (5 Non-Overlapping Heroes):
  1. SD_Balboa_California_Tower (32.73153, -117.15230) - 60 m Spanish Colonial Revival tower & polychrome dome (KSAN RWY 27 final)
  2. SD_Petco_Park              (32.70730, -117.15660) - Padres ballpark + red-brick Western Metal Supply Co. building
  3. SD_Convention_Center       (32.70680, -117.16310) - Waterfront Sails Pavilion w/ 5 soaring white tensile sails
  4. SD_Ocean_Beach_Pier        (32.74950, -117.25460) - 600 m iconic T-shaped concrete fishing pier (KSAN RWY 27 departure)
  5. SD_Crystal_Pier            (32.79630, -117.25640) - Pacific Beach surf pier lined w/ white & blue Cape Cod cottages

Clean-room original geometry & procedural 2K PBR/NML/LIT texture atlas.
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

# 2048x2048 PBR Atlas (4x4 grid of 512x512 material tiles)
ATLAS_CELLS = {
    # Row 3 (top)
    "balboa_stucco":     (0, 3),  # Ornate warm cream/sandstone Spanish Colonial Revival plaster & reliefs
    "polychrome_tile":   (1, 3),  # Iconic blue, cobalt, gold, green & white glazed ceramic dome tiles
    "petco_sandstone":   (2, 3),  # Warm Torrey-Pines buff architectural sandstone piers & concourse arches
    "western_brick":     (3, 3),  # Historic 1909 dark red brick warehouse w/ grid of lit industrial windows
    # Row 2
    "baseball_turf":     (0, 2),  # Mowed vibrant emerald baseball outfield stripes
    "infield_dirt":      (1, 2),  # Warm groomed California infield clay/dirt & warning track
    "petco_seating":     (2, 2),  # Padres navy/brown tiered stadium seating bowls
    "scoreboard_led":    (3, 2),  # High-contrast ballpark HD videoboard & Padres gold/brown ribbon
    # Row 1
    "sail_fabric":       (0, 1),  # Bright translucent white PTFE fiberglass tensile sails (Convention Center)
    "conv_glass":        (1, 1),  # Waterfront turquoise/blue curtain-wall glass & mullion bays
    "pier_concrete":     (2, 1),  # Salt-weathered concrete deck & pilings (Ocean Beach Pier)
    "pier_wood_deck":    (3, 1),  # Sun-bleached coastal timber planking (Crystal Pier)
    # Row 0 (bottom)
    "cottage_white":     (0, 0),  # White Cape Cod clapboard w/ ocean-blue shutters & warm cottage windows
    "cottage_roof":      (1, 0),  # Coastal weathered gray-blue wood shingle roof
    "dark_steel":        (2, 0),  # Structural dark steel masts, light stanchions, trusses
    "terracotta_roof":   (3, 0),  # Spanish barrel clay roof tiles (Balboa Park wings & pavilions)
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


def generate_batch2_atlas():
    S, C = 2048, 512
    rng = np.random.default_rng(1915)
    alb = np.zeros((S, S, 3), dtype=np.float32)
    nml = np.full((S, S, 4), [128.0, 128.0, 0.0, 46.0], dtype=np.float32)
    lit = np.zeros((S, S, 3), dtype=np.float32)

    def sl(name):
        col, row_b = ATLAS_CELLS[name]
        x0, y0 = col * C, (3 - row_b) * C
        return slice(y0, y0 + C), slice(x0, x0 + C)

    v = np.linspace(1.0, 0.0, C)[:, None]
    u = np.linspace(0.0, 1.0, C)[None, :]

    # 1. balboa_stucco (Warm historic sandstone/cream Churrigueresque plaster with horizontal cornices & arches)
    ys, xs = sl("balboa_stucco")
    m = fbm(C, C, rng)
    cornice = (np.abs((v * 6.0) % 1.0 - 0.08) < 0.03).astype(np.float32)
    ao = 0.80 + 0.20 * np.clip(v / 0.14, 0, 1)
    for ch, base in enumerate([220.0, 204.0, 174.0]):
        alb[ys, xs, ch] = np.clip((base + m * 10.0 - cornice * 24.0) * ao, 0, 255)
    # Arched dark belfry/window openings
    arch = (((u * 3.0) % 1.0 - 0.5) ** 2 * 9.0 + np.maximum(0.0, (v - 0.52) * 3.0) ** 2 < 0.22) & (v > 0.25) & (v < 0.72)
    alb[ys, xs, 0] = np.where(arch, 66.0, alb[ys, xs, 0])
    alb[ys, xs, 1] = np.where(arch, 58.0, alb[ys, xs, 1])
    alb[ys, xs, 2] = np.where(arch, 50.0, alb[ys, xs, 2])
    nml[ys, xs, 1] = np.clip(128.0 + cornice * 36.0 + m * 9.0, 72, 184)
    nml[ys, xs, 3] = 36.0
    # Warm golden architectural floodlighting on Balboa Park tower
    lit[ys, xs, 0] = np.where(arch, 245.0, 175.0 * ao)
    lit[ys, xs, 1] = np.where(arch, 190.0, 140.0 * ao)
    lit[ys, xs, 2] = np.where(arch, 110.0, 92.0 * ao)

    # 2. polychrome_tile (Iconic California Tower cobalt-blue, gold, emerald & white glazed tiled dome!)
    ys, xs = sl("polychrome_tile")
    tx = np.floor(u * 24.0).astype(np.int32)
    ty = np.floor(v * 24.0).astype(np.int32)
    pat = (tx + ty) % 4
    zig = (np.abs((u * 12.0) % 1.0 - 0.5) + np.abs((v * 12.0) % 1.0 - 0.5)) < 0.48
    r = np.where(zig, np.where(pat == 0, 24.0, np.where(pat == 1, 224.0, np.where(pat == 2, 26.0, 236.0))), 32.0)
    g = np.where(zig, np.where(pat == 0, 74.0, np.where(pat == 1, 184.0, np.where(pat == 2, 124.0, 232.0))), 88.0)
    b = np.where(zig, np.where(pat == 0, 168.0, np.where(pat == 1, 44.0, np.where(pat == 2, 82.0, 224.0))), 178.0)
    grout = (((u * 24.0) % 1.0) < 0.08) | (((v * 24.0) % 1.0) < 0.08)
    alb[ys, xs, 0] = np.where(grout, 70.0, r)
    alb[ys, xs, 1] = np.where(grout, 70.0, g)
    alb[ys, xs, 2] = np.where(grout, 75.0, b)
    nml[ys, xs, 3] = 215.0  # glossy ceramic glaze!
    lit[ys, xs] = alb[ys, xs] * 0.45

    # 3. petco_sandstone (Warm Indian sandstone cladding & open-air concourse portals)
    ys, xs = sl("petco_sandstone")
    m = fbm(C, C, rng)
    course = (((v * 20.0) % 1.0) < 0.06) | (((u * 10.0) % 1.0) < 0.03)
    ao = 0.80 + 0.20 * np.clip(v / 0.14, 0, 1)
    for ch, base in enumerate([214.0, 188.0, 152.0]):
        alb[ys, xs, ch] = np.clip((base + m * 11.0 - course * 20.0) * ao, 0, 255)
    # Open-air concourse dark portals
    portal = (((u * 4.0) % 1.0) > 0.18) & (((u * 4.0) % 1.0) < 0.82) & (((v * 3.0) % 1.0) > 0.16) & (((v * 3.0) % 1.0) < 0.66)
    alb[ys, xs, 0] = np.where(portal, 54.0, alb[ys, xs, 0])
    alb[ys, xs, 1] = np.where(portal, 48.0, alb[ys, xs, 1])
    alb[ys, xs, 2] = np.where(portal, 44.0, alb[ys, xs, 2])
    nml[ys, xs, 3] = 42.0
    lit[ys, xs, 0] = np.where(portal, 240.0, 72.0)
    lit[ys, xs, 1] = np.where(portal, 198.0, 60.0)
    lit[ys, xs, 2] = np.where(portal, 128.0, 44.0)

    # 4. western_brick (Historic 4-story dark red brick Western Metal Supply Co. building!)
    ys, xs = sl("western_brick")
    m = fbm(C, C, rng)
    brick_h = (((v * 64.0) % 1.0) < 0.12)
    brick_v = ((((u * 32.0 + 0.5 * (np.floor(v * 64.0) % 2)) % 1.0)) < 0.08)
    mortar = brick_h | brick_v
    img = np.zeros((C, C, 3), dtype=np.float32)
    img[:, :, 0] = np.where(mortar, 148.0, 146.0 + m * 14.0)
    img[:, :, 1] = np.where(mortar, 138.0, 58.0 + m * 8.0)
    img[:, :, 2] = np.where(mortar, 128.0, 48.0 + m * 7.0)
    lit_c = np.zeros((C, C, 3), dtype=np.float32)
    nml_c = np.full((C, C, 4), [128.0, 128.0, 0.0, 44.0], dtype=np.float32)
    # 4 stories x 6 arched/industrial warehouse windows
    for fl in range(4):
        for co in range(6):
            v0, v1 = fl / 4.0 + 0.05, fl / 4.0 + 0.19
            u0, u1 = co / 6.0 + 0.035, co / 6.0 + 0.13
            win = (v >= v0) & (v <= v1) & (u >= u0) & (u <= u1)
            img[:, :, 0] = np.where(win, 46.0, img[:, :, 0])
            img[:, :, 1] = np.where(win, 52.0, img[:, :, 1])
            img[:, :, 2] = np.where(win, 62.0, img[:, :, 2])
            nml_c[:, :, 3] = np.where(win, 210.0, nml_c[:, :, 3])
            if rng.random() < 0.85:
                lit_c[:, :, 0] = np.where(win, 252.0, lit_c[:, :, 0])
                lit_c[:, :, 1] = np.where(win, 206.0, lit_c[:, :, 1])
                lit_c[:, :, 2] = np.where(win, 128.0, lit_c[:, :, 2])
    alb[ys, xs] = np.clip(img, 0, 255)
    nml[ys, xs] = nml_c
    lit[ys, xs] = np.clip(lit_c, 0, 255)

    # 5. baseball_turf (Crisp mowed baseball outfield grass stripes)
    ys, xs = sl("baseball_turf")
    m = fbm(C, C, rng)
    stripe = (((np.floor((u + v) * 14.0)) % 2) == 0).astype(np.float32)
    alb[ys, xs, 0] = np.clip(48.0 + stripe * 14.0 + m * 6.0, 0, 255)
    alb[ys, xs, 1] = np.clip(124.0 + stripe * 22.0 + m * 8.0, 0, 255)
    alb[ys, xs, 2] = np.clip(42.0 + stripe * 8.0 + m * 5.0, 0, 255)
    nml[ys, xs, 3] = 28.0
    lit[ys, xs] = alb[ys, xs] * 0.72  # Bright night baseball floodlights!

    # 6. infield_dirt (Groomed warm terracotta-tan baseball infield clay)
    ys, xs = sl("infield_dirt")
    m = fbm(C, C, rng)
    alb[ys, xs, 0] = np.clip(186.0 + m * 10.0, 0, 255)
    alb[ys, xs, 1] = np.clip(134.0 + m * 8.0, 0, 255)
    alb[ys, xs, 2] = np.clip(92.0 + m * 6.0, 0, 255)
    nml[ys, xs, 3] = 24.0
    lit[ys, xs] = alb[ys, xs] * 0.68

    # 7. petco_seating (Tiered navy-blue/brown seating rows + concrete aisles)
    ys, xs = sl("petco_seating")
    row_s = ((v * 32.0) % 1.0)
    aisle = ((u * 8.0) % 1.0) < 0.08
    seat = row_s > 0.25
    alb[ys, xs, 0] = np.where(aisle, 168.0, np.where(seat, 42.0, 128.0))
    alb[ys, xs, 1] = np.where(aisle, 162.0, np.where(seat, 58.0, 124.0))
    alb[ys, xs, 2] = np.where(aisle, 152.0, np.where(seat, 86.0, 118.0))
    nml[ys, xs, 1] = np.clip(128.0 + np.sin(v * math.pi * 64.0) * 26.0, 72, 184)
    lit[ys, xs] = alb[ys, xs] * 0.45

    # 8. scoreboard_led (Glowing Petco Park HD scoreboard with Padres gold/brown trim)
    ys, xs = sl("scoreboard_led")
    border = (u < 0.06) | (u > 0.94) | (v < 0.08) | (v > 0.92)
    stripe_g = (v > 0.72) & (v < 0.88) & (~border)
    alb[ys, xs, 0] = np.where(border, 47.0, np.where(stripe_g, 255.0, 28.0))
    alb[ys, xs, 1] = np.where(border, 36.0, np.where(stripe_g, 196.0, 96.0))
    alb[ys, xs, 2] = np.where(border, 29.0, np.where(stripe_g, 37.0, 178.0))
    nml[ys, xs, 3] = 200.0
    lit[ys, xs] = np.where(border[:, :, None], 18.0, np.clip(alb[ys, xs] * 1.15, 0, 255))

    # 9. sail_fabric (Bright crisp white tensile fiberglass sails w/ subtle tension-cable seam lines)
    ys, xs = sl("sail_fabric")
    m = fbm(C, C, rng)
    rib = (((u * 12.0) % 1.0) < 0.035).astype(np.float32)
    ao = 0.88 + 0.12 * np.clip(v / 0.15, 0, 1)
    for ch, base in enumerate([244.0, 245.0, 246.0]):
        alb[ys, xs, ch] = np.clip((base + m * 3.5 - rib * 18.0) * ao, 0, 255)
    nml[ys, xs, 0] = np.clip(128.0 + rib * 24.0, 80, 176)
    nml[ys, xs, 3] = 68.0
    # Signature glowing illuminated white/warm-cyan sails at night!
    lit[ys, xs, 0] = 215.0 * ao
    lit[ys, xs, 1] = 224.0 * ao
    lit[ys, xs, 2] = 236.0 * ao

    # 10. conv_glass (San Diego Convention Center waterfront teal-blue curtain glass + white mullions)
    ys, xs = sl("conv_glass")
    mull = (((u * 14.0) % 1.0) < 0.05) | (((v * 6.0) % 1.0) < 0.07)
    alb[ys, xs, 0] = np.where(mull, 212.0, 56.0)
    alb[ys, xs, 1] = np.where(mull, 214.0, 96.0)
    alb[ys, xs, 2] = np.where(mull, 216.0, 118.0)
    nml[ys, xs, 3] = np.where(mull, 64.0, 238.0)
    lit[ys, xs, 0] = np.where(mull, 28.0, 165.0)
    lit[ys, xs, 1] = np.where(mull, 28.0, 180.0)
    lit[ys, xs, 2] = np.where(mull, 30.0, 168.0)

    # 11. pier_concrete (Ocean Beach Pier weathered salt-bleached concrete)
    ys, xs = sl("pier_concrete")
    m = fbm(C, C, rng)
    joint = (((u * 10.0) % 1.0) < 0.03) | (((v * 10.0) % 1.0) < 0.03)
    for ch, base in enumerate([196.0, 192.0, 184.0]):
        alb[ys, xs, ch] = np.clip(base + m * 12.0 - joint * 20.0, 0, 255)
    nml[ys, xs, 3] = 34.0
    lit[ys, xs] = 48.0

    # 12. pier_wood_deck (Crystal Pier weathered gray-tan timber deck planks)
    ys, xs = sl("pier_wood_deck")
    m = fbm(C, C, rng)
    plank = (((v * 48.0) % 1.0) < 0.10).astype(np.float32)
    for ch, base in enumerate([166.0, 154.0, 138.0]):
        alb[ys, xs, ch] = np.clip(base + m * 11.0 - plank * 24.0, 0, 255)
    nml[ys, xs, 1] = np.clip(128.0 + plank * 26.0, 80, 176)
    nml[ys, xs, 3] = 28.0
    lit[ys, xs] = 38.0

    # 13. cottage_white (Crystal Pier white Cape Cod cottages with bright ocean-blue shutters & warm windows!)
    ys, xs = sl("cottage_white")
    clap = 1.0 - 0.045 * (((v * 36.0) % 1.0) < 0.18).astype(np.float32)
    img = np.zeros((C, C, 3), dtype=np.float32)
    for ch, base in enumerate([242.0, 242.0, 240.0]):
        img[:, :, ch] = base * clap
    lit_c = np.zeros((C, C, 3), dtype=np.float32)
    nml_c = np.full((C, C, 4), [128.0, 128.0, 0.0, 48.0], dtype=np.float32)
    for co in range(3):
        u0, u1 = co / 3.0 + 0.08, co / 3.0 + 0.25
        v0, v1 = 0.28, 0.72
        win = (v >= v0) & (v <= v1) & (u >= u0) & (u <= u1)
        shut = (v >= v0) & (v <= v1) & (((u >= u0 - 0.045) & (u < u0)) | ((u > u1) & (u <= u1 + 0.045)))
        img[:, :, 0] = np.where(shut, 42.0, np.where(win, 58.0, img[:, :, 0]))
        img[:, :, 1] = np.where(shut, 118.0, np.where(win, 76.0, img[:, :, 1]))
        img[:, :, 2] = np.where(shut, 186.0, np.where(win, 92.0, img[:, :, 2]))
        nml_c[:, :, 3] = np.where(win, 220.0, nml_c[:, :, 3])
        lit_c[:, :, 0] = np.where(win, 250.0, 42.0)
        lit_c[:, :, 1] = np.where(win, 212.0, 40.0)
        lit_c[:, :, 2] = np.where(win, 140.0, 38.0)
    alb[ys, xs] = np.clip(img, 0, 255)
    nml[ys, xs] = nml_c
    lit[ys, xs] = np.clip(lit_c, 0, 255)

    # 14. cottage_roof (Coastal slate-blue/gray shingled gable roof)
    ys, xs = sl("cottage_roof")
    m = fbm(C, C, rng)
    sh = 0.88 + 0.12 * ((v * 34.0) % 1.0)
    for ch, base in enumerate([98.0, 110.0, 124.0]):
        alb[ys, xs, ch] = np.clip((base + m * 9.0) * sh, 0, 255)
    nml[ys, xs, 3] = 34.0
    lit[ys, xs] = 10.0

    # 15. dark_steel (Painted structural steel masts, stadium light towers, railings)
    ys, xs = sl("dark_steel")
    m = fbm(C, C, rng)
    for ch, base in enumerate([58.0, 62.0, 68.0]):
        alb[ys, xs, ch] = np.clip(base + m * 6.0, 0, 255)
    nml[ys, xs, 2] = 170.0  # metallic sheen
    nml[ys, xs, 3] = 140.0
    lit[ys, xs] = 16.0

    # 16. terracotta_roof (Spanish barrel clay roof tiles)
    ys, xs = sl("terracotta_roof")
    m = fbm(C, C, rng)
    wave = 0.85 + 0.15 * np.sin(u * math.pi * 48.0)
    course = 0.90 + 0.10 * ((v * 28.0) % 1.0)
    for ch, base in enumerate([178.0, 88.0, 56.0]):
        alb[ys, xs, ch] = np.clip((base + m * 12.0) * wave * course, 0, 255)
    nml[ys, xs, 0] = np.clip(128.0 + np.cos(u * math.pi * 48.0) * 34.0, 68, 188)
    nml[ys, xs, 3] = 44.0
    lit[ys, xs] = 18.0

    base_name = "SD_TAC_Batch2_Atlas"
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


# ---------------------------------------------------------------------------
# Dual Mesh Builder (XP12 OBJ8 CW + Blender Wavefront OBJ CCW)
# ---------------------------------------------------------------------------
class LandmarkMesh:
    def __init__(self, name):
        self.name = name
        self.tris = []   # ((p0, p1, p2), (uv0, uv1, uv2)) in Z-up meters (x=East, y=North, z=Up)
        self.lights = [] # (light_name, x, y, z)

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

    def add_frustum(self, cx, cy, z0, z1, r0, r1, segs, wall_mat, cap_top=True, top_mat=None, rot_deg=0.0):
        if top_mat is None:
            top_mat = wall_mat
        a0 = math.radians(rot_deg)
        b_ring = [(cx + r0 * math.cos(a0 + 2 * math.pi * i / segs),
                   cy + r0 * math.sin(a0 + 2 * math.pi * i / segs)) for i in range(segs)]
        t_ring = [(cx + r1 * math.cos(a0 + 2 * math.pi * i / segs),
                   cy + r1 * math.sin(a0 + 2 * math.pi * i / segs)) for i in range(segs)]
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

    def add_dome(self, cx, cy, z0, radius, height, segs, rings, mat):
        for r in range(rings):
            phi0 = (r / rings) * (math.pi * 0.5)
            phi1 = ((r + 1) / rings) * (math.pi * 0.5)
            rad0, rad1 = radius * math.cos(phi0), radius * math.cos(phi1)
            zz0, zz1 = z0 + height * math.sin(phi0), z0 + height * math.sin(phi1)
            self.add_frustum(cx, cy, zz0, zz1, rad0, rad1, segs, mat, cap_top=False)

    def add_gable_cottage(self, cx, cy, z0, wx, wy, wall_h, ridge_h, wall_mat, roof_mat, rot_deg=0.0):
        # Simple coastal cottage with pitched gable roof running along local X
        self.add_box(cx, cy, z0, z0 + wall_h, wx, wy, wall_mat, wall_mat, rot_deg=rot_deg, cap_top=False)
        a = math.radians(rot_deg)
        ca, sa = math.cos(a), math.sin(a)
        def tr(lx, ly, lz):
            return (cx + lx * ca - ly * sa, cy + lx * sa + ly * ca, z0 + lz)
        hx, hy = wx * 0.5 + 0.35, wy * 0.5 + 0.35
        zt, zr = wall_h, wall_h + ridge_h
        # Two sloped roof planes
        self.add_quad(tr(-hx, -hy, zt), tr(hx, -hy, zt), tr(hx, 0.0, zr), tr(-hx, 0.0, zr), roof_mat)
        self.add_quad(tr(hx, hy, zt), tr(-hx, hy, zt), tr(-hx, 0.0, zr), tr(hx, 0.0, zr), roof_mat)
        # Gable end triangles
        self.add_tri(tr(-wx * 0.5, hy, zt), tr(-wx * 0.5, -hy + 0.35, zt), tr(-wx * 0.5, 0.0, zr), (0, 0), (1, 0), (0.5, 1), wall_mat)
        self.add_tri(tr(wx * 0.5, -hy + 0.35, zt), tr(wx * 0.5, hy, zt), tr(wx * 0.5, 0.0, zr), (0, 0), (1, 0), (0.5, 1), wall_mat)

    def add_light(self, light_name, x, y, z):
        self.lights.append((light_name, x, y, z))

    def export(self, atlas_name):
        # 1. X-Plane 12 OBJ8 (Y-up: X_xp = x, Y_xp = z, Z_xp = -y; CW winding!)
        vt_lines = []
        idx_list = []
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
            # XP12 OBJ8 uses CW winding: (base, base+2, base+1)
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
            f.write("\nATTR_LOD 0.0 24000.0\n")
            f.write(f"TRIS 0 {len(idx_list)}\n")
            for lname, lx, ly, lz in self.lights:
                f.write(f"LIGHT_NAMED {lname} {lx:.3f} {lz:.3f} {-ly:.3f}\n")

        # 2. Blender Wavefront OBJ (Z-up, standard CCW)
        bl_path = os.path.join(BLENDER_DIR, f"{self.name}.obj")
        with open(bl_path, "w", encoding="utf-8", newline="\n") as f:
            f.write(f"# VFRForge Apache-2.0 Landmark: {self.name}\n")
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
# Landmark 1: Balboa Park — California Tower & Dome (60 m / 198 ft)
# ---------------------------------------------------------------------------
def build_balboa_california_tower():
    m = LandmarkMesh("SD_Balboa_California_Tower")
    # Sunken base plinth + museum plaza podium
    m.add_box(0.0, 0.0, -3.5, 0.8, 36.0, 28.0, "balboa_stucco", "pier_concrete")
    # Flanking Museum of Us Spanish Colonial arcade wings (East/West)
    m.add_box(-17.0, 0.0, 0.0, 11.5, 16.0, 14.0, "balboa_stucco", "terracotta_roof")
    m.add_box(16.0, -2.0, 0.0, 12.5, 18.0, 16.0, "balboa_stucco", "terracotta_roof")
    # Adjacent Museum of Us iconic tiled rotunda dome (West of tower, real-world layout!)
    m.add_frustum(-13.5, 0.0, 0.0, 14.5, 8.8, 8.8, 12, "balboa_stucco", cap_top=True)
    m.add_dome(-13.5, 0.0, 14.5, 8.4, 8.2, 16, 6, "polychrome_tile")
    m.add_frustum(-13.5, 0.0, 22.5, 25.8, 1.8, 1.6, 8, "balboa_stucco")
    m.add_dome(-13.5, 0.0, 25.8, 1.6, 1.8, 8, 3, "polychrome_tile")

    # Iconic California Tower (rising 60 m straight up on the South-East corner of the quadrangle)
    # Tier 1: Square carved Churrigueresque sandstone shaft (0 -> 26 m)
    m.add_box(0.0, 0.0, 0.0, 26.0, 9.6, 9.6, "balboa_stucco", "balboa_stucco")
    # Ornate corner pilasters & cornice band
    m.add_box(0.0, 0.0, 24.8, 26.6, 10.6, 10.6, "balboa_stucco", "balboa_stucco")
    # Tier 2: Octagonal main belfry (26 -> 40 m)
    m.add_frustum(0.0, 0.0, 26.0, 39.5, 5.2, 5.0, 8, "balboa_stucco", rot_deg=22.5)
    m.add_frustum(0.0, 0.0, 38.8, 40.2, 5.7, 5.5, 8, "balboa_stucco", rot_deg=22.5)
    # Tier 3: Upper recessed octagonal carillon lantern (40 -> 49 m)
    m.add_frustum(0.0, 0.0, 40.0, 48.5, 3.8, 3.6, 8, "balboa_stucco", rot_deg=22.5)
    # Tier 4: Signature glazed blue/gold/green polychrome cupola dome (48.5 -> 55.5 m)
    m.add_dome(0.0, 0.0, 48.5, 3.7, 6.2, 12, 5, "polychrome_tile")
    # Tier 5: Top finial lantern & wrought-iron weathervane spire (55.5 -> 60.5 m)
    m.add_frustum(0.0, 0.0, 54.5, 57.5, 1.1, 0.9, 8, "balboa_stucco")
    m.add_frustum(0.0, 0.0, 57.5, 60.5, 0.5, 0.0, 8, "dark_steel", cap_top=False)
    m.add_light("obs_red_night", 0.0, 0.0, 61.0)
    return m


# ---------------------------------------------------------------------------
# Landmark 2: Petco Park + Historic Western Metal Supply Co. Brick Building
# ---------------------------------------------------------------------------
def build_petco_park():
    m = LandmarkMesh("SD_Petco_Park")
    # Sunken stadium foundation pad
    m.add_box(0.0, 0.0, -3.5, 0.3, 210.0, 195.0, "petco_sandstone", "baseball_turf")

    # Green baseball outfield + groomed clay infield diamond (Home plate toward SW, CF toward NNE)
    # Field shifted slightly so home plate is around (0, -45), center field around (0, +58)
    m.add_box(0.0, 8.0, 0.32, 0.45, 118.0, 112.0, "baseball_turf", "baseball_turf")
    # Infield clay diamond rotated 45 deg
    m.add_box(0.0, -26.0, 0.46, 0.56, 36.0, 36.0, "infield_dirt", "infield_dirt", rot_deg=45.0)
    # Inner grass diamond
    m.add_box(0.0, -26.0, 0.57, 0.64, 24.0, 24.0, "baseball_turf", "baseball_turf", rot_deg=45.0)
    # Pitcher's mound
    m.add_frustum(0.0, -26.0, 0.64, 0.95, 2.8, 0.6, 10, "infield_dirt")

    # Asymmetric horseshoe seating bowl wrapping from right-field foul pole around home plate to left field
    # Angles in degrees (0 = East/RF, -90 = South/Home, -180 = West/LF)
    segs = 20
    ang_start, ang_end = -195.0, 35.0
    for i in range(segs):
        a0 = math.radians(ang_start + (ang_end - ang_start) * i / segs)
        a1 = math.radians(ang_start + (ang_end - ang_start) * (i + 1) / segs)
        am = 0.5 * (a0 + a1)
        # Deeper bowl behind home plate, lower along outfield
        is_home = math.sin(am) < 0.0
        r_in = 62.0
        r_out = 96.0 if is_home else 82.0
        h_out = 30.0 if is_home else 18.0
        h_in = 2.6

        # Build 1 sloped seating wedge + sandstone outer facade wall
        def pt(r, ang, z):
            return (r * math.cos(ang), r * math.sin(ang) + 4.0, z)

        # Sloped seating deck facing field
        m.add_quad(pt(r_in, a0, h_in), pt(r_in, a1, h_in), pt(r_out, a1, h_out), pt(r_out, a0, h_out), "petco_seating")
        # Outer sandstone stadium wall
        m.add_quad(pt(r_out, a1, 0.0), pt(r_out, a0, 0.0), pt(r_out, a0, h_out + 2.5), pt(r_out, a1, h_out + 2.5), "petco_sandstone")
        # Upper concourse cap
        m.add_quad(pt(r_out - 4.0, a0, h_out + 2.5), pt(r_out - 4.0, a1, h_out + 2.5),
                   pt(r_out, a1, h_out + 2.5), pt(r_out, a0, h_out + 2.5), "pier_concrete")
        # Inner outfield/infield fence wall
        m.add_quad(pt(r_in, a0, 0.0), pt(r_in, a1, 0.0), pt(r_in, a1, h_in), pt(r_in, a0, h_in), "petco_seating")

    # Iconic 4-story Red Brick Western Metal Supply Co. Building (left-field corner!)
    m.add_box(-68.0, 26.0, 0.0, 21.0, 24.0, 44.0, "western_brick", "pier_concrete", rot_deg=0.0)
    # Rooftop bleacher deck & cornice on Western Metal building
    m.add_box(-68.0, 26.0, 21.0, 22.8, 25.0, 45.0, "western_brick", "petco_seating")

    # Left-center giant HD videoboard
    m.add_box(-28.0, 74.0, 12.0, 29.0, 38.0, 3.2, "scoreboard_led", "dark_steel", rot_deg=-14.0)
    m.add_box(-42.0, 77.0, 0.0, 12.5, 2.2, 2.2, "dark_steel")
    m.add_box(-14.0, 71.0, 0.0, 12.5, 2.2, 2.2, "dark_steel")

    # Park at the Park grassy hill & Gallagher Square pavilion behind center-right field
    m.add_box(28.0, 78.0, 0.0, 6.5, 48.0, 24.0, "petco_sandstone", "baseball_turf", rot_deg=18.0)

    # 6 Tall Stadium Floodlight Towers around the rim
    light_angles = [-150, -110, -70, -30, 15, 110]
    for la in light_angles:
        ar = math.radians(la)
        r_m = 94.0 if la < 0 else 84.0
        lx, ly = r_m * math.cos(ar), r_m * math.sin(ar) + 4.0
        m.add_box(lx, ly, 16.0, 44.0, 1.8, 1.8, "dark_steel")
        m.add_box(lx, ly, 42.5, 46.5, 12.0, 2.5, "scoreboard_led", "dark_steel", rot_deg=la + 90.0)
        m.add_light("apt_beacon_white_mil", lx, ly, 45.0)
        m.add_light("obs_red_night", lx, ly, 47.0)
    return m


# ---------------------------------------------------------------------------
# Landmark 3: San Diego Convention Center (Waterfront Sails Pavilion)
# ---------------------------------------------------------------------------
def build_convention_center():
    m = LandmarkMesh("SD_Convention_Center")
    # Oriented along local X (~410 m long along Harbor Dr, ~105 m wide)
    # Sunken waterfront base & main exhibition hall volume
    m.add_box(0.0, 0.0, -3.5, 13.5, 400.0, 96.0, "conv_glass", "pier_concrete")
    # Stepped upper waterfront mezzanine & terrace
    m.add_box(0.0, -8.0, 13.5, 18.5, 340.0, 62.0, "conv_glass", "pier_concrete")
    # Iconic bright white waterfront entrance portico ribs along Harbor Dr (North side)
    for x in range(-180, 181, 30):
        m.add_box(float(x), 48.5, 0.0, 15.5, 4.0, 6.0, "sail_fabric", "sail_fabric")

    # Signature 5 Soaring White Tensile-Fabric "Sails" above the central Sails Pavilion!
    # Each sail is a sculptural double-curved hyperbolic/tent roof supported by twin steel masts
    sail_xs = [-96.0, -48.0, 0.0, 48.0, 96.0]
    for sx in sail_xs:
        hw, hd = 23.0, 32.0
        z_base = 18.5
        z_peak = 36.5
        # Twin angled steel support masts
        m.add_frustum(sx - 6.0, -4.0, z_base, z_peak + 3.0, 0.65, 0.35, 6, "dark_steel")
        m.add_frustum(sx + 6.0, -4.0, z_base, z_peak + 3.0, 0.65, 0.35, 6, "dark_steel")
        # Curved multi-panel tensile fabric sail canopy (4 ridge points -> sweeping eaves)
        p_peak_l = (sx - 8.0, -6.0, z_peak)
        p_peak_r = (sx + 8.0, -6.0, z_peak)
        c_sw = (sx - hw, -hd, z_base + 1.2)
        c_se = (sx + hw, -hd, z_base + 1.2)
        c_ne = (sx + hw,  hd - 10.0, z_base + 2.5)
        c_nw = (sx - hw,  hd - 10.0, z_base + 2.5)
        mid_s = (sx, -hd + 3.0, z_base + 6.5)
        mid_n = (sx,  hd - 13.0, z_base + 7.5)
        # South bay-facing sail slopes
        m.add_tri(c_sw, mid_s, p_peak_l, (0, 0), (0.5, 0), (0.3, 1), "sail_fabric")
        m.add_tri(mid_s, p_peak_r, p_peak_l, (0.5, 0), (0.7, 1), (0.3, 1), "sail_fabric")
        m.add_tri(mid_s, c_se, p_peak_r, (0.5, 0), (1, 0), (0.7, 1), "sail_fabric")
        # North Harbor-Drive sail slopes
        m.add_tri(c_ne, mid_n, p_peak_r, (1, 0), (0.5, 0), (0.7, 1), "sail_fabric")
        m.add_tri(mid_n, p_peak_l, p_peak_r, (0.5, 0), (0.3, 1), (0.7, 1), "sail_fabric")
        m.add_tri(mid_n, c_nw, p_peak_l, (0.5, 0), (0, 0), (0.3, 1), "sail_fabric")
        # East / West side swoops
        m.add_tri(c_se, c_ne, p_peak_r, (0, 0), (1, 0), (0.5, 1), "sail_fabric")
        m.add_tri(c_nw, c_sw, p_peak_l, (0, 0), (1, 0), (0.5, 1), "sail_fabric")
        m.add_light("obs_red_night", sx, -4.0, z_peak + 3.4)

    return m


# ---------------------------------------------------------------------------
# Landmark 4: Ocean Beach Pier (600 m Iconic T-Shaped Concrete Pier)
# ---------------------------------------------------------------------------
def build_ocean_beach_pier():
    m = LandmarkMesh("SD_Ocean_Beach_Pier")
    # Extends along +X (0 m shoreline -> 580 m out into Pacific; DSF rotates heading to 260 deg WSW)
    pier_len = 580.0
    deck_z = 7.2
    # Main concrete pier deck slab + side curb railings
    m.add_box(pier_len * 0.5, 0.0, deck_z - 0.9, deck_z, pier_len, 7.6, "pier_concrete", "pier_concrete")
    m.add_box(pier_len * 0.5, -3.55, deck_z, deck_z + 1.15, pier_len, 0.45, "pier_concrete")
    m.add_box(pier_len * 0.5,  3.55, deck_z, deck_z + 1.15, pier_len, 0.45, "pier_concrete")

    # Concrete piling bents extending down into ocean floor (-10 m) every 22 m
    for x in range(12, int(pier_len) + 1, 22):
        m.add_box(float(x), -2.6, -10.0, deck_z - 0.8, 0.9, 0.9, "pier_concrete")
        m.add_box(float(x),  2.6, -10.0, deck_z - 0.8, 0.9, 0.9, "pier_concrete")
        m.add_box(float(x),  0.0, deck_z - 1.5, deck_z - 0.8, 1.0, 6.8, "pier_concrete")
        if x % 66 == 12:
            m.add_light("street_light_warm", float(x), 0.0, deck_z + 3.2)

    # Iconic asymmetric T-end branches at x = 490 m (South arm 110 m, North arm 60 m — real OB Pier shape!)
    tx = 495.0
    # South T-arm (-Y)
    m.add_box(tx, -52.0, deck_z - 0.9, deck_z, 6.8, 104.0, "pier_concrete", "pier_concrete")
    for y in range(-18, -100, -22):
        m.add_box(tx - 2.2, float(y), -10.0, deck_z - 0.8, 0.85, 0.85, "pier_concrete")
        m.add_box(tx + 2.2, float(y), -10.0, deck_z - 0.8, 0.85, 0.85, "pier_concrete")
    # North T-arm (+Y)
    m.add_box(tx, 32.0, deck_z - 0.9, deck_z, 6.8, 64.0, "pier_concrete", "pier_concrete")
    for y in range(18, 62, 22):
        m.add_box(tx - 2.2, float(y), -10.0, deck_z - 0.8, 0.85, 0.85, "pier_concrete")
        m.add_box(tx + 2.2, float(y), -10.0, deck_z - 0.8, 0.85, 0.85, "pier_concrete")

    # Iconic OB Pier Cafe & Bait Shop octagon pavilion at the T-junction!
    m.add_frustum(tx, 0.0, deck_z, deck_z + 4.4, 7.2, 7.2, 8, "cottage_white", top_mat="cottage_roof")
    m.add_frustum(tx, 0.0, deck_z + 4.4, deck_z + 7.0, 7.8, 0.0, 8, "cottage_roof", cap_top=False)
    m.add_light("obs_red_night", pier_len, 0.0, deck_z + 2.5)
    return m


# ---------------------------------------------------------------------------
# Landmark 5: Crystal Pier (Pacific Beach — 266 m Pier w/ Cape Cod Cottages)
# ---------------------------------------------------------------------------
def build_crystal_pier():
    m = LandmarkMesh("SD_Crystal_Pier")
    # Extends along +X (0 m Garnet Ave -> 266 m out into Pacific)
    pier_len = 266.0
    deck_z = 6.0
    # Wide wooden timber deck along cottage section (0 -> 150 m) + narrower fishing end (150 -> 266 m)
    m.add_box(75.0, 0.0, deck_z - 0.8, deck_z, 150.0, 18.0, "pier_wood_deck", "pier_wood_deck")
    m.add_box(208.0, 0.0, deck_z - 0.8, deck_z, 116.0, 8.2, "pier_wood_deck", "pier_wood_deck")

    # Timber pilings into the ocean floor (-9 m)
    for x in range(10, int(pier_len) + 1, 16):
        ys = (-7.5, -2.5, 2.5, 7.5) if x <= 150 else (-3.0, 3.0)
        for yp in ys:
            m.add_box(float(x), yp, -9.0, deck_z - 0.8, 0.65, 0.65, "pier_concrete")

    # Iconic blue-and-white Crystal Pier entrance hotel arch at x = 6 m
    m.add_box(6.0, -7.5, deck_z, deck_z + 6.0, 2.2, 2.2, "cottage_white")
    m.add_box(6.0,  7.5, deck_z, deck_z + 6.0, 2.2, 2.2, "cottage_white")
    m.add_box(6.0,  0.0, deck_z + 4.8, deck_z + 6.8, 2.4, 17.2, "conv_glass", "cottage_white")

    # Famous double row of 14 crisp white Cape Cod cottages (7 North + 7 South) right over the surf!
    for i in range(7):
        cx = 24.0 + i * 18.0
        m.add_gable_cottage(cx, -5.8, deck_z, 11.5, 5.4, 3.4, 2.1, "cottage_white", "cottage_roof")
        m.add_gable_cottage(cx,  5.8, deck_z, 11.5, 5.4, 3.4, 2.1, "cottage_white", "cottage_roof")
        if i % 2 == 0:
            m.add_light("street_light_warm", cx, 0.0, deck_z + 3.2)

    m.add_light("obs_red_night", pier_len, 0.0, deck_z + 2.5)
    return m


def main():
    atlas = generate_batch2_atlas()
    builders = [
        build_balboa_california_tower,
        build_petco_park,
        build_convention_center,
        build_ocean_beach_pier,
        build_crystal_pier,
    ]
    total = 0
    for fn in builders:
        mesh = fn()
        total += mesh.export(atlas)
    print(f"\nBatch 2 complete: 5 TAC VFR landmarks built ({total:,} total tris).")


if __name__ == "__main__":
    main()
