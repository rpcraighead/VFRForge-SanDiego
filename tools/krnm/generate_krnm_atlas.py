#!/usr/bin/env python3
"""
Generate a 100% original, clean-room Apache-2.0 4096x4096 procedural PBR atlas
for Ramona Airport (KRNM) X-Plane 12 Regional Enhancement & Blender 4.2 Cycles.

Outputs (in scenery/KRNM_Ramona_Regional/objects/):
  - krnm_atlas.png          (4096x4096 sRGB Albedo)
  - krnm_atlas_NML.png      (4096x4096 XP12 NORMAL_METALNESS: R=Nx, G=Ny, B=Metal, A=Gloss)
  - krnm_atlas_LIT.png      (4096x4096 sRGB Night Emissive)
Outputs (in blend/textures/ for Blender 4.2 Cycles Principled BSDF):
  - krnm_atlas_norm_rgb.png (Standard OpenGL tangent-space RGB normal map)
  - krnm_atlas_rough.png    (Linear Roughness = 1 - Gloss)
  - krnm_atlas_metal.png    (Linear Metalness)

Apache-2.0 License.
"""
import math
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(r"C:\Users\rpcra\.gemini\antigravity\scratch\KRNM_Ramona_Airport")
OBJ_DIR = ROOT / "scenery" / "KRNM_Ramona_Regional" / "objects"
TEX_DIR = ROOT / "blend" / "textures"
OBJ_DIR.mkdir(parents=True, exist_ok=True)
TEX_DIR.mkdir(parents=True, exist_ok=True)

ATLAS_SIZE = 4096
TILE = 1024  # 4x4 grid of 1024x1024 tiles

rng = np.random.default_rng(20261129)


def tileable_noise(h, w, scale_y, scale_x, seed=0):
    """Smooth bilinearly-upsampled value noise tileable on (h, w)."""
    r = np.random.default_rng(seed)
    gh, gw = max(2, h // scale_y), max(2, w // scale_x)
    grid = r.random((gh, gw), dtype=np.float32)
    ys = np.linspace(0, gh, h, endpoint=False)
    xs = np.linspace(0, gw, w, endpoint=False)
    y0 = np.floor(ys).astype(np.int32) % gh
    x0 = np.floor(xs).astype(np.int32) % gw
    y1 = (y0 + 1) % gh
    x1 = (x0 + 1) % gw
    fy = (ys - np.floor(ys)).astype(np.float32)
    fx = (xs - np.floor(xs)).astype(np.float32)
    # Smoothstep
    fy = fy * fy * (3.0 - 2.0 * fy)
    fx = fx * fx * (3.0 - 2.0 * fx)
    v00 = grid[y0[:, None], x0[None, :]]
    v01 = grid[y0[:, None], x1[None, :]]
    v10 = grid[y1[:, None], x0[None, :]]
    v11 = grid[y1[:, None], x1[None, :]]
    top = v00 * (1 - fx[None, :]) + v01 * fx[None, :]
    bot = v10 * (1 - fx[None, :]) + v11 * fx[None, :]
    return top * (1 - fy[:, None]) + bot * fy[:, None]


def fbm(h, w, base_scale=64, octaves=4, seed=1):
    out = np.zeros((h, w), dtype=np.float32)
    amp = 0.5
    tot = 0.0
    sc = base_scale
    for i in range(octaves):
        out += amp * tileable_noise(h, w, max(2, sc), max(2, sc), seed=seed + i * 17)
        tot += amp
        amp *= 0.5
        sc = max(2, sc // 2)
    return out / tot


def height_to_normal(height_map, strength=2.5):
    """Compute OpenGL tangent-space (nx, ny) in [-1, 1] from a 2D height field."""
    dx = (np.roll(height_map, -1, axis=1) - np.roll(height_map, 1, axis=1)) * 0.5 * strength
    dy = (np.roll(height_map, -1, axis=0) - np.roll(height_map, 1, axis=0)) * 0.5 * strength
    # OpenGL normal: +X right, +Y up (so image row down = -Y -> ny = +dy)
    nx = -dx
    ny = dy
    nz = np.ones_like(nx)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    return nx * inv_len, ny * inv_len, nz * inv_len


def load_font(size):
    candidates = [
        r"C:\Windows\Fonts\arialbd.ttf",
        r"C:\Windows\Fonts\segoeuib.ttf",
        r"C:\Windows\Fonts\calibrib.ttf",
        r"C:\Windows\Fonts\arial.ttf",
    ]
    for c in candidates:
        if Path(c).exists():
            return ImageFont.truetype(c, size)
    return ImageFont.load_default()


# Full atlas buffers (Image Y=0 is TOP! OpenGL UV row=0 is BOTTOM -> img_row = 3 - uv_row)
alb = np.zeros((ATLAS_SIZE, ATLAS_SIZE, 3), dtype=np.float32)
lit = np.zeros((ATLAS_SIZE, ATLAS_SIZE, 3), dtype=np.float32)
nx_buf = np.zeros((ATLAS_SIZE, ATLAS_SIZE), dtype=np.float32)
ny_buf = np.zeros((ATLAS_SIZE, ATLAS_SIZE), dtype=np.float32)
nz_buf = np.ones((ATLAS_SIZE, ATLAS_SIZE), dtype=np.float32)
rough = np.full((ATLAS_SIZE, ATLAS_SIZE), 0.75, dtype=np.float32)
metal = np.zeros((ATLAS_SIZE, ATLAS_SIZE), dtype=np.float32)


def place_tile(uv_col, uv_row, a, h_map, r_map, m_map, l_map=None, n_strength=2.5):
    """Place a 1024x1024 procedural tile at OpenGL UV cell (uv_col, uv_row)."""
    img_row = 3 - uv_row
    y0, y1 = img_row * TILE, (img_row + 1) * TILE
    x0, x1 = uv_col * TILE, (uv_col + 1) * TILE
    alb[y0:y1, x0:x1] = np.clip(a, 0.0, 1.0)
    rough[y0:y1, x0:x1] = np.clip(r_map, 0.04, 0.98)
    metal[y0:y1, x0:x1] = np.clip(m_map, 0.0, 1.0)
    if l_map is not None:
        lit[y0:y1, x0:x1] = np.clip(l_map, 0.0, 1.0)
    nx, ny, nz = height_to_normal(h_map, strength=n_strength)
    nx_buf[y0:y1, x0:x1] = nx
    ny_buf[y0:y1, x0:x1] = ny
    nz_buf[y0:y1, x0:x1] = nz


yy, xx = np.mgrid[0:TILE, 0:TILE].astype(np.float32)
u = xx / TILE
v = yy / TILE  # 0 at top, 1 at bottom of tile

# -------------------------------------------------------------------------
# (0, 0) STUCCOTAN: Warm Southern California sandstone-beige stucco / CMU
# -------------------------------------------------------------------------
n1 = fbm(TILE, TILE, 64, 4, seed=10)
n2 = fbm(TILE, TILE, 8, 3, seed=11)
base = np.array([0.76, 0.69, 0.56], dtype=np.float32)
a = base[None, None, :] * (0.90 + 0.16 * n1[:, :, None] + 0.06 * (n2[:, :, None] - 0.5))
# Horizontal architectural reveal joints every 128 px + subtle bottom dust gradient
joint_y = ((yy % 128) < 3).astype(np.float32)
joint_x = (((xx + (np.floor(yy / 128) % 2) * 128) % 256) < 2).astype(np.float32)
joints = np.clip(joint_y + 0.45 * joint_x, 0, 1)
a *= (1.0 - 0.14 * joints[:, :, None])
dust = np.clip((v - 0.78) / 0.22, 0.0, 1.0) * (0.6 + 0.4 * n1)
a = a * (1.0 - 0.16 * dust[:, :, None]) + np.array([0.46, 0.39, 0.30]) * (0.16 * dust[:, :, None])
h = 0.5 * n2 - 0.45 * joints
r = np.full((TILE, TILE), 0.84, dtype=np.float32) + 0.08 * (n1 - 0.5)
m = np.zeros((TILE, TILE), dtype=np.float32)
place_tile(0, 0, a, h, r, m, n_strength=2.2)

# -------------------------------------------------------------------------
# (1, 0) CORR_WHITE: Crisp off-white corrugated steel hangar siding
# -------------------------------------------------------------------------
n1 = fbm(TILE, TILE, 96, 4, seed=20)
rib = 0.5 + 0.5 * np.sin(xx * (2.0 * math.pi / 16.0))
rib_sharp = np.clip(rib * 1.4 - 0.2, 0.0, 1.0)
lap = ((yy % 256) < 3).astype(np.float32)
base = np.array([0.87, 0.88, 0.87], dtype=np.float32)
a = base[None, None, :] * (0.93 + 0.07 * rib_sharp[:, :, None] + 0.05 * (n1[:, :, None] - 0.5))
a *= (1.0 - 0.12 * lap[:, :, None])
# Subtle lower apron splash dirt
dust = np.clip((v - 0.82) / 0.18, 0.0, 1.0) * (0.5 + 0.5 * n1)
a = a * (1.0 - 0.22 * dust[:, :, None]) + np.array([0.48, 0.42, 0.34]) * (0.22 * dust[:, :, None])
h = rib_sharp * 0.85 - 0.35 * lap + 0.08 * n1
r = np.full((TILE, TILE), 0.48, dtype=np.float32) + 0.12 * n1 + 0.18 * dust
m = np.full((TILE, TILE), 0.18, dtype=np.float32) * (1.0 - 0.5 * dust)
place_tile(1, 0, a, h, r, m, n_strength=3.6)

# -------------------------------------------------------------------------
# (2, 0) CORR_BEIGE: Cream-beige corrugated industrial steel & bolted tank wall
# -------------------------------------------------------------------------
n1 = fbm(TILE, TILE, 96, 4, seed=30)
rib = 0.5 + 0.5 * np.sin(xx * (2.0 * math.pi / 24.0))
seam_v = ((xx % 128) < 4).astype(np.float32)
seam_h = ((yy % 256) < 3).astype(np.float32)
base = np.array([0.82, 0.77, 0.67], dtype=np.float32)
a = base[None, None, :] * (0.92 + 0.08 * rib[:, :, None] + 0.06 * (n1[:, :, None] - 0.5))
a *= (1.0 - 0.16 * seam_v[:, :, None] - 0.12 * seam_h[:, :, None])
h = 0.65 * rib + 0.5 * seam_v - 0.3 * seam_h + 0.1 * n1
r = np.full((TILE, TILE), 0.54, dtype=np.float32) + 0.12 * n1
m = np.full((TILE, TILE), 0.22, dtype=np.float32)
place_tile(2, 0, a, h, r, m, n_strength=3.0)

# -------------------------------------------------------------------------
# (3, 0) RETARDANT_RED: Signal-red Phos-Chek tank painted steel + clean stencil
# -------------------------------------------------------------------------
n1 = fbm(TILE, TILE, 64, 4, seed=40)
weld_h = ((yy % 256) < 4).astype(np.float32)
weld_v = ((xx % 341) < 3).astype(np.float32)
base = np.array([0.76, 0.11, 0.08], dtype=np.float32)
a = base[None, None, :] * (0.90 + 0.14 * n1[:, :, None])
a *= (1.0 - 0.14 * np.clip(weld_h + weld_v, 0, 1)[:, :, None])
# Subtle sun-faded chalky retardant residue near bottom
chalk = np.clip((v - 0.80) / 0.20, 0.0, 1.0) * (0.5 + 0.5 * n1)
a = a * (1.0 - 0.28 * chalk[:, :, None]) + np.array([0.64, 0.28, 0.22]) * (0.28 * chalk[:, :, None])
# Add clean geometric white stripe band in middle for crisp aviation look
stripe = ((yy >= 460) & (yy <= 520)).astype(np.float32)
a = a * (1.0 - 0.92 * stripe[:, :, None]) + np.array([0.92, 0.91, 0.88]) * (0.92 * stripe[:, :, None])
h = 0.28 * weld_h + 0.20 * weld_v + 0.12 * n1
r = np.full((TILE, TILE), 0.34, dtype=np.float32) + 0.14 * n1 + 0.22 * chalk
m = np.full((TILE, TILE), 0.28, dtype=np.float32) * (1.0 - 0.5 * chalk)
place_tile(3, 0, a, h, r, m, n_strength=2.2)

# -------------------------------------------------------------------------
# (0, 1) ROOF_WHITE_METAL: Standing-seam white/silver hangar roof
# -------------------------------------------------------------------------
n1 = fbm(TILE, TILE, 80, 4, seed=50)
seam = ((xx % 32) < 4).astype(np.float32)
base = np.array([0.82, 0.83, 0.82], dtype=np.float32)
a = base[None, None, :] * (0.91 + 0.12 * n1[:, :, None])
a *= (1.0 - 0.10 * seam[:, :, None])
# Subtle sun-bleached warmth & rainwater grime streaks
streak = tileable_noise(TILE, TILE, 256, 16, seed=51)
a *= (0.94 + 0.08 * streak[:, :, None])
h = 0.80 * seam + 0.12 * n1
r = np.full((TILE, TILE), 0.52, dtype=np.float32) + 0.16 * n1
m = np.full((TILE, TILE), 0.26, dtype=np.float32)
place_tile(0, 1, a, h, r, m, n_strength=3.4)

# -------------------------------------------------------------------------
# (1, 1) ROOF_SLATE_METAL: Weathered charcoal/slate standing-seam roof
# -------------------------------------------------------------------------
n1 = fbm(TILE, TILE, 80, 4, seed=60)
seam = ((xx % 32) < 4).astype(np.float32)
base = np.array([0.27, 0.29, 0.31], dtype=np.float32)
a = base[None, None, :] * (0.86 + 0.24 * n1[:, :, None])
a *= (1.0 - 0.14 * seam[:, :, None])
h = 0.80 * seam + 0.15 * n1
r = np.full((TILE, TILE), 0.58, dtype=np.float32) + 0.14 * n1
m = np.full((TILE, TILE), 0.32, dtype=np.float32)
place_tile(1, 1, a, h, r, m, n_strength=3.4)

# -------------------------------------------------------------------------
# (2, 1) DOOR_FOREST_GREEN: Dark forest-green hangar doors & CAL FIRE canopy
# -------------------------------------------------------------------------
n1 = fbm(TILE, TILE, 64, 4, seed=70)
rib = 0.5 + 0.5 * np.sin(xx * (2.0 * math.pi / 20.0))
panel_v = ((xx % 128) < 5).astype(np.float32)
panel_h = ((yy % 512) < 6).astype(np.float32)
base = np.array([0.14, 0.27, 0.19], dtype=np.float32)
a = base[None, None, :] * (0.88 + 0.14 * rib[:, :, None] + 0.10 * n1[:, :, None])
a *= (1.0 - 0.25 * np.clip(panel_v + panel_h, 0, 1)[:, :, None])
# Dark rubber bottom weather strip
bot = (yy > TILE - 28).astype(np.float32)
a = a * (1.0 - 0.7 * bot[:, :, None]) + np.array([0.07, 0.07, 0.07]) * (0.7 * bot[:, :, None])
h = 0.60 * rib - 0.50 * panel_v - 0.40 * panel_h
r = np.full((TILE, TILE), 0.44, dtype=np.float32) + 0.12 * n1
m = np.full((TILE, TILE), 0.28, dtype=np.float32) * (1.0 - bot)
place_tile(2, 1, a, h, r, m, n_strength=3.2)

# -------------------------------------------------------------------------
# (3, 1) DOOR_SLATE_BLUE: Crisp aviation navy/medium blue trim & doors
# -------------------------------------------------------------------------
n1 = fbm(TILE, TILE, 64, 4, seed=80)
rib = 0.5 + 0.5 * np.sin(xx * (2.0 * math.pi / 20.0))
panel_v = ((xx % 128) < 4).astype(np.float32)
base = np.array([0.14, 0.26, 0.44], dtype=np.float32)
a = base[None, None, :] * (0.88 + 0.14 * rib[:, :, None] + 0.10 * n1[:, :, None])
a *= (1.0 - 0.22 * panel_v[:, :, None])
h = 0.55 * rib - 0.45 * panel_v
r = np.full((TILE, TILE), 0.42, dtype=np.float32) + 0.12 * n1
m = np.full((TILE, TILE), 0.24, dtype=np.float32)
place_tile(3, 1, a, h, r, m, n_strength=3.0)

# -------------------------------------------------------------------------
# (0, 2) TOWER_GLASS: Dark-tinted ATC cab glass + mullions + night console glow
# -------------------------------------------------------------------------
n1 = fbm(TILE, TILE, 128, 3, seed=90)
# Vertical mullions every 256px, horizontal sill/header frames
mull_v = ((xx % 256) < 14) | ((xx % 256) > 246)
mull_h = (yy < 28) | (yy > TILE - 32)
frame = (mull_v | mull_h).astype(np.float32)
# Subtle vertical sky gradient on dark-tinted ATC glass
glass_col = np.zeros((TILE, TILE, 3), dtype=np.float32)
glass_col[:, :, 0] = 0.06 + 0.04 * (1.0 - v)
glass_col[:, :, 1] = 0.10 + 0.06 * (1.0 - v)
glass_col[:, :, 2] = 0.13 + 0.08 * (1.0 - v)
frame_col = np.array([0.14, 0.13, 0.12], dtype=np.float32)
a = glass_col * (1.0 - frame[:, :, None]) + frame_col[None, None, :] * frame[:, :, None]
# Night emissive: warm console amber + subtle radar cyan on lower half of cab glass!
l_map = np.zeros((TILE, TILE, 3), dtype=np.float32)
cab_band = np.clip(1.0 - np.abs(v - 0.64) / 0.30, 0.0, 1.0)
l_map[:, :, 0] = (0.48 * cab_band + 0.12 * n1) * (1.0 - frame)
l_map[:, :, 1] = (0.34 * cab_band + 0.14 * n1) * (1.0 - frame)
l_map[:, :, 2] = (0.20 * cab_band + 0.16 * n1) * (1.0 - frame)
h = 0.6 * frame
r = 0.06 * (1.0 - frame) + 0.45 * frame
m = 0.15 * (1.0 - frame) + 0.72 * frame
place_tile(0, 2, a, h, r, m, l_map=l_map, n_strength=2.4)

# -------------------------------------------------------------------------
# (1, 2) OFFICE_WINDOWS: Commercial punched window array + warm night glow
# -------------------------------------------------------------------------
n1 = fbm(TILE, TILE, 64, 3, seed=100)
# 4 columns x 2 rows of clean dark-tinted office windows on white/beige frame surround
wall_c = np.array([0.84, 0.83, 0.79], dtype=np.float32)
a = np.broadcast_to(wall_c, (TILE, TILE, 3)).copy() * (0.94 + 0.08 * n1[:, :, None])
l_map = np.zeros((TILE, TILE, 3), dtype=np.float32)
h = np.zeros((TILE, TILE), dtype=np.float32)
r = np.full((TILE, TILE), 0.72, dtype=np.float32)
m = np.full((TILE, TILE), 0.05, dtype=np.float32)

win_lit_pattern = [[0.85, 0.45, 0.90, 0.30], [0.55, 0.95, 0.65, 0.80]]
for wr in range(2):
    wy0, wy1 = wr * 512 + 76, wr * 512 + 420
    for wc in range(4):
        wx0, wx1 = wc * 256 + 34, wc * 256 + 222
        # Outer bronze frame
        a[wy0 - 12:wy1 + 12, wx0 - 12:wx1 + 12] = [0.18, 0.17, 0.16]
        h[wy0 - 12:wy1 + 12, wx0 - 12:wx1 + 12] = 0.45
        r[wy0 - 12:wy1 + 12, wx0 - 12:wx1 + 12] = 0.42
        m[wy0 - 12:wy1 + 12, wx0 - 12:wx1 + 12] = 0.65
        # Glass interior
        g_grad = np.linspace(0.11, 0.06, wy1 - wy0)[:, None]
        a[wy0:wy1, wx0:wx1, 0] = g_grad * 0.85
        a[wy0:wy1, wx0:wx1, 1] = g_grad * 1.15
        a[wy0:wy1, wx0:wx1, 2] = g_grad * 1.45
        h[wy0:wy1, wx0:wx1] = -0.35
        r[wy0:wy1, wx0:wx1] = 0.07
        m[wy0:wy1, wx0:wx1] = 0.12
        # Horizontal mullion + blinds
        mid = (wy0 + wy1) // 2
        a[mid - 5:mid + 5, wx0:wx1] = [0.18, 0.17, 0.16]
        h[mid - 5:mid + 5, wx0:wx1] = 0.35
        # Night warm interior glow
        inten = win_lit_pattern[wr][wc]
        grad_lit = np.linspace(0.65, 1.0, wy1 - wy0)[:, None] * inten
        l_map[wy0:wy1, wx0:wx1, 0] = 0.92 * grad_lit
        l_map[wy0:wy1, wx0:wx1, 1] = 0.72 * grad_lit
        l_map[wy0:wy1, wx0:wx1, 2] = 0.42 * grad_lit
        l_map[mid - 5:mid + 5, wx0:wx1] = 0.0
place_tile(1, 2, a, h, r, m, l_map=l_map, n_strength=2.5)

# -------------------------------------------------------------------------
# (2, 2) HANGAR_CLERESTORY: Translucent glowing hangar skylight / service bay
# -------------------------------------------------------------------------
n1 = fbm(TILE, TILE, 48, 3, seed=110)
rib = 0.5 + 0.5 * np.sin(xx * (2.0 * math.pi / 20.0))
a = np.zeros((TILE, TILE, 3), dtype=np.float32)
a[:, :, 0] = 0.84 + 0.06 * rib
a[:, :, 1] = 0.87 + 0.06 * rib
a[:, :, 2] = 0.85 + 0.06 * rib
mull = ((xx % 128) < 6).astype(np.float32)
a *= (1.0 - 0.55 * mull[:, :, None])
l_map = np.zeros((TILE, TILE, 3), dtype=np.float32)
l_map[:, :, 0] = 0.78 * (1.0 - mull) * (0.85 + 0.15 * n1)
l_map[:, :, 1] = 0.66 * (1.0 - mull) * (0.85 + 0.15 * n1)
l_map[:, :, 2] = 0.45 * (1.0 - mull) * (0.85 + 0.15 * n1)
h = 0.5 * rib + 0.4 * mull
r = np.full((TILE, TILE), 0.32, dtype=np.float32)
m = np.full((TILE, TILE), 0.12, dtype=np.float32)
place_tile(2, 2, a, h, r, m, l_map=l_map, n_strength=2.6)

# -------------------------------------------------------------------------
# (3, 2) DARK_STEEL: Anodized charcoal structural steel, railings, hoses, HVAC
# -------------------------------------------------------------------------
n1 = fbm(TILE, TILE, 32, 4, seed=120)
brush = tileable_noise(TILE, TILE, 8, 128, seed=121)
base = np.array([0.16, 0.17, 0.18], dtype=np.float32)
a = base[None, None, :] * (0.82 + 0.28 * n1[:, :, None] + 0.10 * brush[:, :, None])
h = 0.25 * n1 + 0.20 * brush
r = np.full((TILE, TILE), 0.36, dtype=np.float32) + 0.12 * n1
m = np.full((TILE, TILE), 0.80, dtype=np.float32)
place_tile(3, 2, a, h, r, m, n_strength=2.0)

# -------------------------------------------------------------------------
# (0, 3) CONCRETE_PAD: Poured Ramona concrete pad + subtle Phos-Chek staining
# -------------------------------------------------------------------------
n1 = fbm(TILE, TILE, 64, 4, seed=130)
n2 = fbm(TILE, TILE, 12, 3, seed=131)
joint = (((xx % 256) < 4) | ((yy % 256) < 4)).astype(np.float32)
base = np.array([0.74, 0.71, 0.64], dtype=np.float32)
a = base[None, None, :] * (0.88 + 0.18 * n1[:, :, None] + 0.06 * (n2[:, :, None] - 0.5))
a *= (1.0 - 0.20 * joint[:, :, None])
# Subtle weathered reddish-terracotta Phos-Chek wash patches
stain = np.clip((n1 - 0.58) / 0.30, 0.0, 1.0) * 0.30
a = a * (1.0 - stain[:, :, None]) + np.array([0.58, 0.26, 0.21]) * stain[:, :, None]
h = 0.35 * n2 - 0.55 * joint
r = np.full((TILE, TILE), 0.86, dtype=np.float32) + 0.08 * (n1 - 0.5)
m = np.zeros((TILE, TILE), dtype=np.float32)
place_tile(0, 3, a, h, r, m, n_strength=2.4)

# -------------------------------------------------------------------------
# Helper for crisp clean-room procedural aviation signboards
# -------------------------------------------------------------------------
def make_sign_tile(bg_rgb, border_rgb, accent_rgb, lines, lit_gain=0.45):
    im = Image.new("RGB", (TILE, TILE), bg_rgb)
    dr = ImageDraw.Draw(im)
    # Border & top/bottom accent stripes
    dr.rectangle([18, 18, TILE - 18, TILE - 18], outline=border_rgb, width=14)
    dr.rectangle([38, 38, TILE - 38, 120], fill=accent_rgb)
    dr.rectangle([38, TILE - 120, TILE - 38, TILE - 38], fill=accent_rgb)
    for text, y_pos, fsize, color in lines:
        font = load_font(fsize)
        bbox = dr.textbbox((0, 0), text, font=font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        dr.text(((TILE - tw) // 2, y_pos - th // 2), text, fill=color, font=font)
    arr = np.asarray(im, dtype=np.float32) / 255.0
    # Subtle micro texture
    n = fbm(TILE, TILE, 64, 3, seed=140)
    arr = np.clip(arr * (0.95 + 0.08 * n[:, :, None]), 0.0, 1.0)
    h = 0.08 * n
    r = np.full((TILE, TILE), 0.38, dtype=np.float32)
    m = np.full((TILE, TILE), 0.12, dtype=np.float32)
    l = arr * lit_gain
    return arr, h, r, m, l

# (1, 3) SIGN_CLASSIC_ROTORS
a, h, r, m, l = make_sign_tile(
    bg_rgb=(238, 240, 242),
    border_rgb=(28, 62, 122),
    accent_rgb=(28, 62, 122),
    lines=[
        ("CLASSIC ROTORS", 360, 102, (22, 54, 114)),
        ("RARE & VINTAGE ROTORCRAFT", 520, 56, (38, 74, 132)),
        ("MUSEUM  •  RAMONA AIRPORT", 650, 52, (165, 34, 34)),
    ],
    lit_gain=0.42,
)
place_tile(1, 3, a, h, r, m, l_map=l, n_strength=1.2)

# (2, 3) SIGN_CALFIRE_BASE
a, h, r, m, l = make_sign_tile(
    bg_rgb=(240, 236, 224),
    border_rgb=(176, 32, 26),
    accent_rgb=(28, 68, 44),
    lines=[
        ("RAMONA AIR ATTACK BASE", 350, 68, (176, 32, 26)),
        ("AERIAL FIREFIGHTING OPS", 500, 58, (28, 68, 44)),
        ("RETARDANT LOADING ZONE", 645, 52, (42, 42, 42)),
    ],
    lit_gain=0.38,
)
place_tile(2, 3, a, h, r, m, l_map=l, n_strength=1.2)

# (3, 3) SIGN_FBO_RAMONA
a, h, r, m, l = make_sign_tile(
    bg_rgb=(236, 239, 242),
    border_rgb=(26, 52, 88),
    accent_rgb=(26, 52, 88),
    lines=[
        ("RAMONA AIRPORT  •  KRNM", 345, 68, (26, 52, 88)),
        ("EXECUTIVE AVIATION & FBO", 495, 58, (36, 68, 108)),
        ("ELEV 1395 FT  •  CTAF 119.875", 645, 48, (70, 76, 84)),
    ],
    lit_gain=0.48,
)
place_tile(3, 3, a, h, r, m, l_map=l, n_strength=1.2)

# -------------------------------------------------------------------------
# Save all 4K PBR outputs
# -------------------------------------------------------------------------
def to_u8(x):
    return np.clip(np.round(x * 255.0), 0, 255).astype(np.uint8)

alb_u8 = to_u8(alb)
lit_u8 = to_u8(lit)
nx_u8 = to_u8(nx_buf * 0.5 + 0.5)
ny_u8 = to_u8(ny_buf * 0.5 + 0.5)
nz_u8 = to_u8(nz_buf * 0.5 + 0.5)
metal_u8 = to_u8(metal)
rough_u8 = to_u8(rough)
gloss_u8 = to_u8(1.0 - rough)

# XP12 NORMAL_METALNESS RGBA: R=Nx, G=Ny, B=Metalness, A=Glossiness (1-Roughness)
xp_nml = np.stack([nx_u8, ny_u8, metal_u8, gloss_u8], axis=-1)
# Standard OpenGL RGB normal map for Blender Cycles
rgb_nml = np.stack([nx_u8, ny_u8, nz_u8], axis=-1)

Image.fromarray(alb_u8, mode="RGB").save(OBJ_DIR / "krnm_atlas.png", optimize=False)
Image.fromarray(xp_nml, mode="RGBA").save(OBJ_DIR / "krnm_atlas_NML.png", optimize=False)
Image.fromarray(lit_u8, mode="RGB").save(OBJ_DIR / "krnm_atlas_LIT.png", optimize=False)

# Copy/save Blender Cycles PBR companion maps
Image.fromarray(alb_u8, mode="RGB").save(TEX_DIR / "krnm_atlas.png", optimize=False)
Image.fromarray(lit_u8, mode="RGB").save(TEX_DIR / "krnm_atlas_LIT.png", optimize=False)
Image.fromarray(rgb_nml, mode="RGB").save(TEX_DIR / "krnm_atlas_norm_rgb.png", optimize=False)
Image.fromarray(rough_u8, mode="L").save(TEX_DIR / "krnm_atlas_rough.png", optimize=False)
Image.fromarray(metal_u8, mode="L").save(TEX_DIR / "krnm_atlas_metal.png", optimize=False)

# Small 1024x1024 preview for quick visual verification
Image.fromarray(alb_u8, mode="RGB").resize((1024, 1024), Image.LANCZOS).save(ROOT / "renders" / "atlas_albedo_preview.png")
Image.fromarray(lit_u8, mode="RGB").resize((1024, 1024), Image.LANCZOS).save(ROOT / "renders" / "atlas_lit_preview.png")
print("Generated 4096x4096 PBR/NML/LIT atlas cleanly!")
