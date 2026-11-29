"""Procedural 2048x2048 PBR texture generator for CAL FIRE OV-10A Bronco (N409DF / 330).

Licensed under the Apache License, Version 2.0 (see LICENSE).

Generates two 2048x2048 RGBA PNGs in objects/calfire/:
  - krnm_calfire_ov10a_330.png     (Albedo + Alpha, 2x supersampled Lanczos downscale)
  - krnm_calfire_ov10a_330_nml.png (X-Plane 12 PBR Normal/Metalness/Glossiness map:
                              R=Nx, G=Ny, B=Metalness, A=Glossiness)
"""
from pathlib import Path

TEX_SIZE = 2048

# Pixel bounding boxes (x0, y0, x1, y1) in final 2048x2048 space (y=0 at TOP, v=1).
REGIONS = {
    "FUS_STBD":      (16, 16, 1008, 404),
    "FUS_PORT":      (1040, 16, 2032, 404),
    "BOOM_STBD_OUT": (16, 436, 1008, 804),
    "BOOM_PORT_OUT": (1040, 436, 2032, 804),
    "WING_TOP":      (16, 836, 1264, 1140),
    "WING_BOT":      (16, 1156, 1264, 1460),
    "BOOM_INBD":     (1296, 836, 2032, 1140),
    "FIN_STBD_OUT":  (1296, 1156, 1650, 1480),
    "FIN_PORT_OUT":  (1670, 1156, 2032, 1480),
    "FIN_INBD":      (1296, 1496, 1650, 1780),
    "HSTAB_TOP":     (16, 1496, 640, 1760),
    "HSTAB_BOT":     (656, 1496, 1280, 1760),
    "PROP_BLADE":    (16, 1796, 420, 1900),
    "TIRE":          (440, 1796, 620, 2032),
    "GLOSS_WHITE":   (640, 1796, 760, 1904),
    "GLOSS_BLACK":   (640, 1920, 760, 2032),
    "CHROME_OLEO":   (780, 1796, 900, 1904),
    "ALLOY_METAL":   (780, 1920, 900, 2032),
    "EXHAUST_METAL": (920, 1796, 1040, 1904),
    "MATTE_DARK":    (920, 1920, 1040, 2032),
    "COCKPIT_SEAT":  (1060, 1796, 1220, 1904),
    "INST_PANEL":    (1060, 1920, 1280, 2032),
    "RED_PAINT":     (1240, 1796, 1360, 1904),
    "LIGHT_RED":     (1380, 1796, 1460, 1904),
    "LIGHT_GREEN":   (1480, 1796, 1560, 1904),
    "LIGHT_WHITE":   (1580, 1796, 1660, 1904),
    "CANOPY_GLASS":  (1700, 1796, 2032, 2032),
}

BOUNDS = {
    "FUS":   {"y": (-2.40, 6.00), "z": (0.95, 2.90)},
    "BOOM":  {"y": (-5.90, 2.50), "z": (1.45, 2.90)},
    "WING":  {"x": (-6.12, 6.12), "y": (-0.45, 1.95)},
    "FIN":   {"y": (-6.80, -4.55), "z": (2.30, 4.65)},
    "HSTAB": {"x": (-2.26, 2.26), "y": (-6.25, -4.85)},
}


def clamp01(t):
    return 0.0 if t < 0.0 else 1.0 if t > 1.0 else t


def region_uv(name, u_local, v_local, pad_px=4.0):
    x0, y0, x1, y1 = REGIONS[name]
    u0 = (x0 + pad_px) / TEX_SIZE
    u1 = (x1 - pad_px) / TEX_SIZE
    v1 = 1.0 - (y0 + pad_px) / TEX_SIZE
    v0 = 1.0 - (y1 - pad_px) / TEX_SIZE
    return (u0 + clamp01(u_local) * (u1 - u0), v0 + clamp01(v_local) * (v1 - v0))


def region_center_uv(name):
    return region_uv(name, 0.5, 0.5, pad_px=8.0)


def map_fuselage_uv(y, z, side):
    b = BOUNDS["FUS"]
    v_loc = (z - b["z"][0]) / (b["z"][1] - b["z"][0])
    if side >= 0:
        u_loc = (y - b["y"][0]) / (b["y"][1] - b["y"][0])
        return region_uv("FUS_STBD", u_loc, v_loc, pad_px=2.0)
    u_loc = (b["y"][1] - y) / (b["y"][1] - b["y"][0])
    return region_uv("FUS_PORT", u_loc, v_loc, pad_px=2.0)


def map_boom_uv(y, z, side, outboard=True):
    b = BOUNDS["BOOM"]
    v_loc = (z - b["z"][0]) / (b["z"][1] - b["z"][0])
    if not outboard:
        u_loc = (y - b["y"][0]) / (b["y"][1] - b["y"][0])
        return region_uv("BOOM_INBD", u_loc, v_loc, pad_px=2.0)
    if side >= 0:
        u_loc = (y - b["y"][0]) / (b["y"][1] - b["y"][0])
        return region_uv("BOOM_STBD_OUT", u_loc, v_loc, pad_px=2.0)
    u_loc = (b["y"][1] - y) / (b["y"][1] - b["y"][0])
    return region_uv("BOOM_PORT_OUT", u_loc, v_loc, pad_px=2.0)


def map_wing_uv(x, y, top=True):
    b = BOUNDS["WING"]
    u_loc = (x - b["x"][0]) / (b["x"][1] - b["x"][0])
    v_loc = (y - b["y"][0]) / (b["y"][1] - b["y"][0])
    return region_uv("WING_TOP" if top else "WING_BOT", u_loc, v_loc, pad_px=2.0)


def map_fin_uv(y, z, side, outboard=True):
    b = BOUNDS["FIN"]
    v_loc = (z - b["z"][0]) / (b["z"][1] - b["z"][0])
    if not outboard:
        u_loc = (y - b["y"][0]) / (b["y"][1] - b["y"][0])
        return region_uv("FIN_INBD", u_loc, v_loc, pad_px=2.0)
    if side >= 0:
        u_loc = (y - b["y"][0]) / (b["y"][1] - b["y"][0])
        return region_uv("FIN_STBD_OUT", u_loc, v_loc, pad_px=2.0)
    u_loc = (b["y"][1] - y) / (b["y"][1] - b["y"][0])
    return region_uv("FIN_PORT_OUT", u_loc, v_loc, pad_px=2.0)


def map_hstab_uv(x, y, top=True):
    b = BOUNDS["HSTAB"]
    u_loc = (x - b["x"][0]) / (b["x"][1] - b["x"][0])
    v_loc = (y - b["y"][0]) / (b["y"][1] - b["y"][0])
    return region_uv("HSTAB_TOP" if top else "HSTAB_BOT", u_loc, v_loc, pad_px=2.0)


def generate_all(output_dir=None):
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter, ImageFont

    if output_dir is None:
        output_dir = Path(__file__).resolve().parents[2] / "scenery_pack/KRNM_Ramona_Regional/objects"
    else:
        output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # Render albedo & heightmap at 2x supersampled resolution (4096) then Lanczos-downscale to 2048
    SS = 2
    W = H = TEX_SIZE
    WS = HS = TEX_SIZE * SS

    albedo_hi = Image.new("RGBA", (WS, HS), (236, 238, 235, 255))
    draw = ImageDraw.Draw(albedo_hi)
    height_hi = Image.new("L", (WS, HS), 128)
    hdraw = ImageDraw.Draw(height_hi)

    metal = np.zeros((H, W), dtype=np.uint8)
    gloss = np.full((H, W), 210, dtype=np.uint8)

    C_WHITE = (237, 239, 235, 255)
    C_RED = (198, 24, 20, 255)
    C_BLACK = (17, 21, 27, 255)

    font_bold_path = "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"
    font_it_path = "/usr/share/fonts/truetype/liberation/LiberationSans-BoldItalic.ttf"

    def font(size, italic=False):
        return ImageFont.truetype(font_it_path if italic else font_bold_path, size * SS)

    def reg_hi(reg):
        x0, y0, x1, y1 = REGIONS[reg]
        return (x0 * SS, y0 * SS, x1 * SS, y1 * SS)

    def px_from_world(reg, wx, wy, bounds_x, bounds_y, flip_x=False, pad_px=2.0):
        x0, y0, x1, y1 = REGIONS[reg]
        ux = (wx - bounds_x[0]) / (bounds_x[1] - bounds_x[0])
        if flip_x:
            ux = 1.0 - ux
        vy = (wy - bounds_y[0]) / (bounds_y[1] - bounds_y[0])
        px = ((x0 + pad_px) + ux * ((x1 - pad_px) - (x0 + pad_px))) * SS
        py = ((y1 - pad_px) - vy * ((y1 - pad_px) - (y0 + pad_px))) * SS
        return px, py

    def set_region_pbr(reg, met_val, gl_val):
        x0, y0, x1, y1 = REGIONS[reg]
        metal[y0:y1, x0:x1] = met_val
        gloss[y0:y1, x0:x1] = gl_val

    def draw_seam(pts, width=2, color=(130, 136, 140, 34), depth=-0.16):
        ov = Image.new("RGBA", (WS, HS), (0, 0, 0, 0))
        od = ImageDraw.Draw(ov)
        od.line(pts, fill=color, width=width * SS)
        albedo_hi.alpha_composite(ov)
        val = max(0, min(255, int(128 + depth * 127)))
        hdraw.line(pts, fill=val, width=width * SS)

    def draw_rotated_text(text, center_xy, fnt, fill, angle_deg=0.0):
        bbox = fnt.getbbox(text)
        tw = bbox[2] - bbox[0] + 40
        th = bbox[3] - bbox[1] + 40
        tmp = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
        td = ImageDraw.Draw(tmp)
        td.text((20 - bbox[0], 20 - bbox[1]), text, font=fnt, fill=fill)
        if abs(angle_deg) > 0.01:
            tmp = tmp.rotate(angle_deg, resample=Image.Resampling.BICUBIC, expand=True)
        cx, cy = center_xy
        albedo_hi.alpha_composite(tmp, (int(cx - tmp.width / 2), int(cy - tmp.height / 2)))

    # 1. FUSELAGE SIDES (STBD & PORT)
    fb = BOUNDS["FUS"]
    for reg, flip in [("FUS_STBD", False), ("FUS_PORT", True)]:
        x0, y0, x1, y1 = reg_hi(reg)
        draw.rectangle((x0, y0, x1, y1), fill=C_WHITE)
        set_region_pbr(reg, 0, 214)

        def fp(wy, wz):
            return px_from_world(reg, wy, wz, fb["y"], fb["z"], flip_x=flip)

        def band_poly(y_top_a, y_top_b, y_bot_a, y_bot_b):
            return [fp(y_top_a, 2.38), fp(y_top_b, 2.38), fp(y_bot_b, 0.96), fp(y_bot_a, 0.96)]

        # Front black stripe, white gap, broad red band, white gap, aft black stripe
        draw.polygon(band_poly(4.50, 4.42, 3.84, 3.76), fill=C_BLACK)
        draw.polygon(band_poly(4.34, 2.24, 3.68, 1.54), fill=C_RED)
        draw.polygon(band_poly(2.16, 2.08, 1.46, 1.38), fill=C_BLACK)

        # Very subtle panel seams (low contrast albedo + crisp normal groove)
        for wy in [5.38, 4.78, 3.45, 2.45, 1.35, 0.35, -0.55, -1.35]:
            draw_seam([fp(wy, 1.06), fp(wy, 2.45)], width=1, color=(115, 120, 125, 32), depth=-0.16)
        for wz in [1.45, 1.76]:
            draw_seam([fp(-1.60, wz), fp(5.35, wz)], width=1, color=(115, 120, 125, 28), depth=-0.14)
        draw_seam([fp(-0.60, 1.15), fp(-0.85, 2.28), fp(-2.15, 2.05)], width=2, color=(95, 100, 105, 75), depth=-0.24)

        # Bold black '330' on white nose + italic white 'Ramona' safely inside red band below sill
        cx_330, cy_330 = fp(4.92, 1.45)
        draw_rotated_text("330", (cx_330, cy_330), font(42, italic=True), C_BLACK, angle_deg=0.0)
        cx_ram, cy_ram = fp(3.26, 1.74)
        ram_ang = 8.0 if not flip else -8.0
        draw_rotated_text("Ramona", (cx_ram, cy_ram), font(23, italic=True), C_WHITE, angle_deg=ram_ang)

    # 2. NACELLES & TAILBOOMS
    bb = BOUNDS["BOOM"]
    for reg, flip, has_reg in [
        ("BOOM_STBD_OUT", False, True),
        ("BOOM_PORT_OUT", True, True),
        ("BOOM_INBD", False, False),
    ]:
        x0, y0, x1, y1 = reg_hi(reg)
        draw.rectangle((x0, y0, x1, y1), fill=C_WHITE)
        set_region_pbr(reg, 0, 214)

        def bp(wy, wz):
            return px_from_world(reg, wy, wz, bb["y"], bb["z"], flip_x=flip)

        cowl_pts = [
            bp(2.48, 2.34),
            bp(2.10, 2.32),
            bp(1.55, 2.24),
            bp(0.85, 2.18),
            bp(-0.15, 2.15),
            bp(-0.95, 2.18),
            bp(-1.55, 2.12),
            bp(-1.85, 1.96),
            bp(-1.40, 1.80),
            bp(-0.55, 1.62),
            bp(0.55, 1.52),
            bp(1.85, 1.55),
            bp(2.48, 1.82),
        ]
        draw.polygon(cowl_pts, fill=C_BLACK)
        edge_pts = cowl_pts[:8]
        def offset_z(pts, dz_px):
            return [(px, py - dz_px) for px, py in pts]
        draw.line(offset_z(edge_pts, 4 * SS), fill=C_WHITE, width=4 * SS)
        draw.line(offset_z(edge_pts, 8 * SS), fill=C_BLACK, width=3 * SS)

        for wy in [1.85, 1.15, 0.35, -0.55, -1.55, -2.55, -3.55, -4.55, -5.35]:
            draw_seam([bp(wy, 1.55), bp(wy, 2.75)], width=1, color=(120, 125, 130, 30), depth=-0.15)
        draw_seam([bp(-5.70, 2.18), bp(1.90, 2.18)], width=1, color=(120, 125, 130, 26), depth=-0.14)

        if has_reg:
            cx_n, cy_n = bp(-2.85, 2.28)
            draw_rotated_text("N409DF", (cx_n, cy_n), font(40, italic=False), C_BLACK, angle_deg=0.0)

    # 3. WINGS (TOP & BOTTOM)
    wb = BOUNDS["WING"]
    for reg, is_top in [("WING_TOP", True), ("WING_BOT", False)]:
        x0, y0, x1, y1 = reg_hi(reg)
        draw.rectangle((x0, y0, x1, y1), fill=C_WHITE)
        set_region_pbr(reg, 0, 214)

        def wp(wx, wy):
            return px_from_world(reg, wx, wy, wb["x"], wb["y"], flip_x=False)

        for sgn in (-1, 1):
            xa, xb = sorted([sgn * 3.65, sgn * 5.65])
            p_bl = wp(xa, -0.42)
            p_tr = wp(xb, 1.92)
            draw.rectangle((p_bl[0], p_tr[1], p_tr[0], p_bl[1]), fill=C_RED)
            for bx in [sgn * 3.59, sgn * 5.71]:
                draw.line([wp(bx, -0.42), wp(bx, 1.92)], fill=C_BLACK, width=4 * SS)

        for sgn in (-1, 1):
            for a, b, yc in [(0.58, 1.72, 0.18), (2.70, 3.76, 0.18), (3.80, 5.72, 0.22)]:
                xa, xb = sorted([sgn * a, sgn * b])
                draw_seam([wp(xa, yc), wp(xb, yc)], width=2, color=(85, 90, 95, 115), depth=-0.28)
                draw_seam([wp(xa, yc), wp(xa, -0.40)], width=2, color=(85, 90, 95, 105), depth=-0.25)
                draw_seam([wp(xb, yc), wp(xb, -0.40)], width=2, color=(85, 90, 95, 105), depth=-0.25)

            for wx in [1.15, 2.22, 3.25, 4.40, 5.15, 5.82]:
                draw_seam([wp(sgn * wx, -0.38), wp(sgn * wx, 1.88)], width=1, color=(120, 125, 130, 28), depth=-0.14)

            if is_top:
                for sx in [2.66, 2.90, 3.14, 3.38]:
                    p0 = wp(sgn * sx, 1.18)
                    p1 = wp(sgn * (sx + 0.16), 0.94)
                    rx0, rx1 = sorted([p0[0], p1[0]])
                    ry0, ry1 = sorted([p0[1], p1[1]])
                    draw.rectangle((rx0, ry0, rx1, ry1), outline=(70, 74, 78, 200), fill=(220, 224, 222, 255), width=2 * SS)
                fc = wp(sgn * 1.85, 1.38)
                draw.ellipse((fc[0] - 5 * SS, fc[1] - 5 * SS, fc[0] + 5 * SS, fc[1] + 5 * SS), fill=(170, 175, 180, 255), outline=C_BLACK, width=SS)

        draw_seam([wp(-5.80, 1.48), wp(5.80, 1.48)], width=1, color=(120, 125, 130, 28), depth=-0.14)
        draw_seam([wp(-5.80, 0.65), wp(5.80, 0.65)], width=1, color=(120, 125, 130, 26), depth=-0.14)

    # 4. VERTICAL FINS
    vfb = BOUNDS["FIN"]
    for reg, flip, has_text in [
        ("FIN_STBD_OUT", False, True),
        ("FIN_PORT_OUT", True, True),
        ("FIN_INBD", False, False),
    ]:
        x0, y0, x1, y1 = reg_hi(reg)
        draw.rectangle((x0, y0, x1, y1), fill=C_RED)
        set_region_pbr(reg, 0, 214)

        def vp(wy, wz):
            return px_from_world(reg, wy, wz, vfb["y"], vfb["z"], flip_x=flip)

        p_b0 = vp(-6.80, 2.48)
        p_b1 = vp(-4.55, 2.30)
        draw.rectangle((x0, min(p_b0[1], p_b1[1]), x1, y1), fill=C_BLACK)
        draw.line([(x0, min(p_b0[1], p_b1[1]) - 3 * SS), (x1, min(p_b0[1], p_b1[1]) - 3 * SS)], fill=C_WHITE, width=3 * SS)

        py_div = vp(-5.60, 4.08)[1]
        draw.rectangle((x0, y0, x1, int(py_div)), fill=C_BLACK)
        draw.line([(x0, int(py_div) + 3 * SS), (x1, int(py_div) + 3 * SS)], fill=C_WHITE, width=4 * SS)

        draw_seam([vp(-5.64, 2.54), vp(-6.34, 4.48)], width=2, color=(45, 45, 48, 135), depth=-0.28)
        draw_seam([vp(-6.75, 3.35), vp(-5.15, 3.35)], width=1, color=(80, 20, 18, 45), depth=-0.14)

        if has_text:
            draw_rotated_text("330", vp(-6.08, 4.28), font(34, italic=False), C_WHITE, angle_deg=0.0)
            draw_rotated_text("CAL", vp(-5.82, 3.70), font(42, italic=False), C_WHITE, angle_deg=0.0)
            draw_rotated_text("FIRE", vp(-5.64, 3.24), font(42, italic=False), C_WHITE, angle_deg=0.0)

    # 5. HORIZONTAL STABILIZER
    hb = BOUNDS["HSTAB"]
    for reg, is_top in [("HSTAB_TOP", True), ("HSTAB_BOT", False)]:
        x0, y0, x1, y1 = reg_hi(reg)
        draw.rectangle((x0, y0, x1, y1), fill=C_RED)
        set_region_pbr(reg, 0, 214)

        def hp(wx, wy):
            return px_from_world(reg, wx, wy, hb["x"], hb["y"], flip_x=False)

        draw_seam([hp(-2.22, -5.78), hp(2.22, -5.78)], width=2, color=(75, 16, 14, 135), depth=-0.26)
        for wx in [-1.45, -0.70, 0.0, 0.70, 1.45]:
            draw_seam([hp(wx, -6.22), hp(wx, -4.88)], width=1, color=(90, 20, 18, 38), depth=-0.14)

        if not is_top:
            draw_rotated_text("CAL FIRE", hp(0.0, -5.52), font(68, italic=False), C_WHITE, angle_deg=0.0)

    # 6. PROPELLER BLADE STRIP
    px0, py0, px1, py1 = reg_hi("PROP_BLADE")
    pw = px1 - px0
    draw.rectangle((px0, py0, px1, py1), fill=(52, 57, 62, 255))
    draw.rectangle((px0 + int(0.79 * pw), py0, px0 + int(0.86 * pw), py1), fill=C_WHITE)
    draw.rectangle((px0 + int(0.86 * pw), py0, px1, py1), fill=C_RED)
    set_region_pbr("PROP_BLADE", 45, 165)

    # 7. TIRE RUBBER + CIRCUMFERENTIAL TREAD GROOVES
    tx0, ty0, tx1, ty1 = reg_hi("TIRE")
    draw.rectangle((tx0, ty0, tx1, ty1), fill=(26, 27, 29, 255))
    set_region_pbr("TIRE", 0, 36)
    tw = tx1 - tx0
    for frac in [0.34, 0.44, 0.56, 0.66]:
        gx = int(tx0 + frac * tw)
        draw.line([(gx, ty0), (gx, ty1)], fill=(16, 17, 18, 255), width=4 * SS)
        hdraw.line([(gx, ty0), (gx, ty1)], fill=84, width=4 * SS)

    # 8. COCKPIT SEAT & INSTRUMENT PANEL TILES
    sx0, sy0, sx1, sy1 = reg_hi("COCKPIT_SEAT")
    draw.rectangle((sx0, sy0, sx1, sy1), fill=(92, 98, 105, 255))
    draw.rectangle((sx0, sy0, sx1, sy0 + 28 * SS), fill=(196, 52, 28, 255))
    set_region_pbr("COCKPIT_SEAT", 0, 48)

    ix0, iy0, ix1, iy1 = reg_hi("INST_PANEL")
    draw.rectangle((ix0, iy0, ix1, iy1), fill=(28, 31, 36, 255))
    set_region_pbr("INST_PANEL", 15, 70)
    for gx in range(ix0 + 24 * SS, ix1 - 24 * SS, 34 * SS):
        for gy in range(iy0 + 22 * SS, iy1 - 22 * SS, 34 * SS):
            draw.ellipse((gx - 12 * SS, gy - 12 * SS, gx + 12 * SS, gy + 12 * SS), fill=(14, 18, 22, 255), outline=(95, 102, 110, 255), width=2 * SS)
            draw.line([(gx, gy), (gx + 7 * SS, gy - 5 * SS)], fill=(230, 235, 235, 255), width=2 * SS)

    # 9. SOLID & MATERIAL PATCH TILES
    solid_specs = [
        ("GLOSS_WHITE",   C_WHITE,              0,   214),
        ("GLOSS_BLACK",   C_BLACK,              10,  218),
        ("CHROME_OLEO",   (212, 218, 226, 255), 244, 246),
        ("ALLOY_METAL",   (166, 173, 180, 255), 196, 184),
        ("EXHAUST_METAL", (64, 52, 42, 255),    175, 112),
        ("MATTE_DARK",    (14, 16, 20, 255),    0,   24),
        ("RED_PAINT",     C_RED,                0,   214),
        ("LIGHT_RED",     (218, 22, 22, 255),   20,  248),
        ("LIGHT_GREEN",   (16, 185, 72, 255),   20,  248),
        ("LIGHT_WHITE",   (244, 248, 255, 255), 70,  250),
        ("CANOPY_GLASS",  (32, 56, 70, 108),    26,  248),
    ]
    for reg, col, met_v, gl_v in solid_specs:
        x0, y0, x1, y1 = reg_hi(reg)
        draw.rectangle((x0, y0, x1, y1), fill=col)
        set_region_pbr(reg, met_v, gl_v)

    # Downscale 4096 -> 2048 with Lanczos for crisp anti-aliased edges
    albedo = albedo_hi.resize((W, H), Image.Resampling.LANCZOS)
    height_lo = np.array(height_hi.resize((W, H), Image.Resampling.BILINEAR), dtype=np.float32) / 255.0

    # Convert heightmap -> tangent-space normal map + metal/gloss
    gx = np.zeros_like(height_lo)
    gy = np.zeros_like(height_lo)
    gx[:, 1:-1] = (height_lo[:, 2:] - height_lo[:, :-2]) * 2.5
    gy[1:-1, :] = (height_lo[2:, :] - height_lo[:-2, :]) * 2.5
    nx = -gx
    ny = gy
    nz = np.ones_like(height_lo)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz)
    nx *= inv_len
    ny *= inv_len

    nml_rgba = np.zeros((H, W, 4), dtype=np.uint8)
    nml_rgba[:, :, 0] = np.clip((nx * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8)
    nml_rgba[:, :, 1] = np.clip((ny * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8)
    nml_rgba[:, :, 2] = metal
    nml_rgba[:, :, 3] = gloss

    albedo_path = output_dir / "krnm_calfire_ov10a_330.png"
    nml_path = output_dir / "krnm_calfire_ov10a_330_nml.png"
    albedo.save(albedo_path, "PNG")
    Image.fromarray(nml_rgba, mode="RGBA").save(nml_path, "PNG")
    print(f"Generated PBR textures: {albedo_path} and {nml_path} ({W}x{H})")


if __name__ == "__main__":
    generate_all()
