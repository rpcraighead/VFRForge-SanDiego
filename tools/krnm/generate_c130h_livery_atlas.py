#!/usr/bin/env python3
"""
Generate a dedicated 100% original, clean-room Apache-2.0 4096x4096 PBR/NML/LIT
livery atlas for CAL FIRE Lockheed C-130H Hercules Large Air Tanker 122 (N462DF),
with independent NON-MIRRORED Starboard & Port fuselage and vertical tail regions,
plus full-span Upper ("CAL  122  FIRE") and Lower ("CAL  FIRE") wing canvases!

4096x4096 Atlas Layout (Pillow Y=0 TOP; OpenGL UV v = 1 - y/4096):
  Row 0 (y:    0..1024, v: 0.75..1.00):
    [x:    0..2048] STARBOARD FUSELAGE (tail LEFT x=0 -> nose RIGHT x=2048)
    [x: 2048..4096] PORT FUSELAGE      (nose LEFT x=2048 -> tail RIGHT x=4096)
  Row 1 (y: 1024..2048, v: 0.50..0.75):
    [x:    0..1024] STARBOARD TAIL FIN (TE LEFT -> LE RIGHT: CAL FIRE / 122 / N462DF)
    [x: 1024..2048] PORT TAIL FIN      (LE LEFT -> TE RIGHT: CAL FIRE / 122 / N462DF)
    [x: 2048..4096] T56 NACELLE SIDE   (aft jetpipe LEFT -> front intake RIGHT)
  Row 2 (y: 2048..3072, v: 0.25..0.50):
    [x:    0..2048] FULL-SPAN UPPER WING (Port tip LEFT x=0 -> Center "122" -> Stbd tip RIGHT x=2048)
    [x: 2048..4096] FULL-SPAN LOWER WING (Port tip LEFT x=2048 -> Center -> Stbd tip RIGHT x=4096)
  Row 3 (y: 3072..4096, v: 0.00..0.25):
    8 x 512px Detail Swatches:
      0: Gloss White / Panel Metal     4: Matte/Satin Black Spinner & Intake
      1: Signal Red Paint              5: Stainless/Soot Exhaust Jetpipe
      2: Cockpit Tinted Glass          6: Rubber Tire (top) + Spoked Hub (bot)
      3: 54H60 Silver Blade (Black     7: White Sponson w/ CA Bear Flag (top)
         Cuff + Red-White-Red Tip!)       + Safety-Orange Chock (bot)

Apache-2.0 License.
"""
import math
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(r"C:\Users\rpcra\.gemini\antigravity\scratch\KRNM_Ramona_Airport")
OBJ_DIR = ROOT / "scenery" / "KRNM_Ramona_Regional" / "objects"
TEX_DIR = ROOT / "blend" / "textures"
RENDER_DIR = ROOT / "renders"
OBJ_DIR.mkdir(parents=True, exist_ok=True)
TEX_DIR.mkdir(parents=True, exist_ok=True)

S = 4096

COL_WHITE = (240, 241, 240)
COL_RED = (204, 24, 20)
COL_BLACK = (20, 22, 24)
COL_BLADE_SILVER = (206, 210, 214)
COL_EXHAUST = (54, 52, 50)
COL_GLASS = (16, 26, 36)
COL_TIRE = (28, 29, 31)
COL_CHOCK = (228, 134, 18)


def font_bold(size):
    for p in [r"C:\Windows\Fonts\arialbd.ttf", r"C:\Windows\Fonts\segoeuib.ttf"]:
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def font_italic(size):
    for p in [r"C:\Windows\Fonts\arialbi.ttf", r"C:\Windows\Fonts\arialbd.ttf"]:
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def draw_outlined_text(draw, xy, text, font, fill, outline=COL_BLACK, width=5, anchor="mm"):
    x, y = xy
    step = max(1, width // 2)
    for ox in range(-width, width + 1, step):
        for oy in range(-width, width + 1, step):
            if ox * ox + oy * oy <= width * width + 1:
                draw.text((x + ox, y + oy), text, font=font, fill=outline, anchor=anchor)
    draw.text((x, y), text, font=font, fill=fill, anchor=anchor)


def smooth_noise(h, w, step=64, seed=122):
    r = np.random.default_rng(seed)
    gh, gw = max(2, h // step), max(2, w // step)
    g = r.random((gh, gw), dtype=np.float32)
    ys = np.linspace(0, gh, h, endpoint=False)
    xs = np.linspace(0, gw, w, endpoint=False)
    y0, x0 = np.floor(ys).astype(np.int32) % gh, np.floor(xs).astype(np.int32) % gw
    y1, x1 = (y0 + 1) % gh, (x0 + 1) % gw
    fy = (ys - np.floor(ys)).astype(np.float32)
    fx = (xs - np.floor(xs)).astype(np.float32)
    fy = fy * fy * (3 - 2 * fy)
    fx = fx * fx * (3 - 2 * fx)
    return ((g[y0[:, None], x0[None, :]] * (1 - fx[None, :]) + g[y0[:, None], x1[None, :]] * fx[None, :]) * (1 - fy[:, None]) +
            (g[y1[:, None], x0[None, :]] * (1 - fx[None, :]) + g[y1[:, None], x1[None, :]] * fx[None, :]) * fy[:, None])


def height_to_normal(h_map, strength=2.2):
    dx = (np.roll(h_map, -1, axis=1) - np.roll(h_map, 1, axis=1)) * 0.5 * strength
    dy = (np.roll(h_map, -1, axis=0) - np.roll(h_map, 1, axis=0)) * 0.5 * strength
    nx, ny, nz = -dx, dy, np.ones_like(dx)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    return nx * inv, ny * inv, nz * inv


def generate_c130h_atlas(tanker_num="122", reg="N462DF"):
    im = Image.new("RGB", (S, S), COL_WHITE)
    dr = ImageDraw.Draw(im)
    rough = np.full((S, S), 0.24, dtype=np.float32)
    metal = np.full((S, S), 0.14, dtype=np.float32)
    h_map = np.zeros((S, S), dtype=np.float32)
    lit_im = Image.new("RGB", (S, S), (0, 0, 0))
    lit_dr = ImageDraw.Draw(lit_im)

    # =========================================================================
    # ROW 0: STARBOARD (x: 0..2048) & PORT (x: 2048..4096) FUSELAGE (y: 0..1024)
    #   y_ac in [-15.35, +14.44] (L = 29.79 m), z_ac in [1.00, 5.30] (H = 4.30 m)
    # =========================================================================
    def paint_fuselage(x_off, flip_x=False):
        w_reg = 2048

        def fx(y_ac):
            t = (y_ac - (-15.35)) / 29.79
            if flip_x:
                t = 1.0 - t
            return x_off + int(round(t * (w_reg - 16))) + 8

        def fz(z_ac):
            return int(round((5.30 - z_ac) / 4.30 * 1008)) + 8

        # Fuselage circumferential panel seams & longitudinal stringers
        for yy_s in np.linspace(-14.2, 13.4, 30):
            px = fx(yy_s)
            dr.line([(px, 8), (px, 1016)], fill=(220, 222, 223), width=2)
            h_map[8:1016, max(x_off, px - 1):min(x_off + w_reg, px + 2)] = -0.30
        for zz_s in [1.60, 2.50, 3.40, 4.30, 4.90]:
            py = fz(zz_s)
            dr.line([(x_off + 8, py), (x_off + w_reg - 8, py)], fill=(222, 224, 225), width=2)
            h_map[py - 1:py + 2, x_off + 8:x_off + w_reg - 8] = -0.25

        # Dramatic CAL FIRE Rear Swept Chevron Bands around upswept rear fuselage & paratroop door!
        # Pattern verified from real T-122 & T-121 photos:
        #   Wide Red -> white gap -> Black stripe -> white gap -> Black stripe -> white gap -> Wide Red!
        def swept_band(y_bot0, y_bot1, y_top_shift=+1.15, col=COL_RED):
            pts = [
                (fx(y_bot0), fz(1.00)),
                (fx(y_bot1), fz(1.00)),
                (fx(y_bot1 + y_top_shift * 0.45), fz(3.30)),
                (fx(y_bot1 + y_top_shift), fz(5.28)),
                (fx(y_bot0 + y_top_shift), fz(5.28)),
                (fx(y_bot0 + y_top_shift * 0.45), fz(3.30)),
            ]
            dr.polygon(pts, fill=col)

        swept_band(-10.10, -8.75, col=COL_RED)     # Aft wide red band
        swept_band(-8.55,  -8.28, col=COL_BLACK)   # Aft black stripe
        swept_band(-8.08,  -7.81, col=COL_BLACK)   # Forward black stripe
        swept_band(-7.61,  -6.30, col=COL_RED)     # Forward wide red band

        # Subtle reddish-pink Phos-Chek wash along flush belly RADS drop bay (y=-3.5..+3.5, z < 1.35)
        xa_b, xb_b = sorted([fx(-3.8), fx(+3.8)])
        dr.rectangle([xa_b, fz(1.26), xb_b, 1016], fill=(226, 178, 174))
        dr.line([(xa_b, fz(1.16)), (xb_b, fz(1.16))], fill=(140, 48, 44), width=3)

        # Thin vertical RED "PROPELLER" warning line encircling forward fuselage at prop plane (y = +6.55m)
        px_p = fx(6.55)
        dr.rectangle([px_p - 5, fz(5.05), px_p + 5, fz(1.20)], fill=COL_RED)

        # Stacked staggered bold italic red "CAL / FIRE" with crisp black outline on forward fuselage flanks
        # Compensate for fuselage UV aspect ratio (3.44x denser vertically than horizontally!) so 3D proportions match real T122!
        def paste_scaled_text(cx_px, cy_px, text, fnt, fill_col, stroke_col, sw, scale_x=1.0, scale_y=1.0, flip_x_txt=False):
            cw, ch = 1200, 420
            tmp = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
            td = ImageDraw.Draw(tmp)
            draw_outlined_text(td, (cw // 2, ch // 2), text, fnt, fill_col, stroke_col, width=sw)
            bbox = tmp.getbbox()
            if not bbox:
                return
            crop = tmp.crop(bbox)
            nw = max(4, int(round(crop.width * scale_x)))
            nh = max(4, int(round(crop.height * scale_y)))
            crop = crop.resize((nw, nh), Image.LANCZOS)
            if flip_x_txt:
                crop = crop.transpose(Image.FLIP_LEFT_RIGHT)
            im.paste(crop, (int(round(cx_px - nw * 0.5)), int(round(cy_px - nh * 0.5))), crop)

        # Forward staggered "CAL" (slightly noseward) over "FIRE" (slightly aftward)
        cal_y = 9.40
        fire_y = 8.95
        paste_scaled_text(fx(cal_y), fz(3.38), "CAL", font_italic(150), COL_RED, COL_BLACK, 8, scale_x=0.52, scale_y=1.18)
        paste_scaled_text(fx(fire_y), fz(2.74), "FIRE", font_italic(150), COL_RED, COL_BLACK, 8, scale_x=0.52, scale_y=1.18)

        # Flush C-130H Cockpit Side Windows + 2 Vertical Lower Chin Observer Windows + Aft Cabin Windows!
        # (Main forward 4 flat windshields are 3D faceted panes; side/chin/eyebrow/cabin windows sit flush with ZERO z-clip!)
        # 1. Side flight-deck trapezoidal + rectangular sliding windows (y=+10.45..+11.95, z=3.70..4.35)
        for wy0, wy1, zb, zt in [
            (11.30, 11.92, 3.74, 4.30),  # Forward side window
            (10.52, 11.20, 3.74, 4.32),  # Rear sliding side window
            (10.95, 11.75, 4.42, 4.74),  # Upper curved eyebrow window
            (11.68, 11.92, 2.94, 3.36),  # Forward chin observer window (tight dual vertical panes!)
            (11.34, 11.58, 2.94, 3.36),  # Aft chin observer window
        ]:
            xa, xb = sorted([fx(wy0), fx(wy1)])
            yt, yb = fz(zt), fz(zb)
            dr.rounded_rectangle([xa, yt, xb, yb], radius=6, fill=COL_GLASS, outline=COL_BLACK, width=5)
            rough[yt:yb, xa:xb] = 0.05
            metal[yt:yb, xa:xb] = 0.16
            lit_dr.rounded_rectangle([xa + 4, yt + 6, xb - 4, yb - 4], radius=4, fill=(44, 58, 42))

        # 2. Forward crew entry door & small dark crew/cargo porthole windows along fuselage flanks
        for py_c, pz_c, rw, rh in [
            (8.30, 2.02, 20, 32),   # Lower forward crew window
            (7.65, 3.92, 14, 16),   # Upper flight-deck bunk window
            (2.80, 2.90, 16, 16),   # Mid-cargo circular porthole
            (-4.90, 2.75, 18, 22),  # Paratroop door window
        ]:
            cx_w, cy_w = fx(py_c), fz(pz_c)
            dr.rounded_rectangle([cx_w - rw, cy_w - rh, cx_w + rw, cy_w + rh],
                                 radius=8, fill=COL_GLASS, outline=COL_BLACK, width=4)
            rough[cy_w - rh:cy_w + rh, cx_w - rw:cx_w + rw] = 0.05
            lit_dr.rounded_rectangle([cx_w - rw + 3, cy_w - rh + 3, cx_w + rw - 3, cy_w + rh - 3],
                                     radius=5, fill=(42, 54, 38))

        # Paratroop door outline behind main sponson (y = -5.4..-4.4m)
        xa_d, xb_d = sorted([fx(-5.35), fx(-4.40)])
        dr.rectangle([xa_d, fz(3.38), xb_d, fz(1.70)], outline=(145, 148, 152), width=3)

    paint_fuselage(0, flip_x=False)      # Starboard: tail left -> nose right
    paint_fuselage(2048, flip_x=True)    # Port: nose left -> tail right

    # =========================================================================
    # ROW 1 LEFT: STARBOARD (x: 0..1024) & PORT (x: 1024..2048) VERTICAL TAIL (y: 1024..2048)
    #   y_ac in [-14.20 (TE) .. -5.60 (dorsal LE)], z_ac in [4.50 .. 11.66]
    #   EXACT MATCH TO REAL TANKER 122 (N462DF) & TANKER 121 (N460DF)!
    # =========================================================================
    def paint_tail(x_off, is_port=False):
        ty0 = 1024

        def tz(z_ac):
            return ty0 + int(round((11.66 - z_ac) / (11.66 - 4.50) * 1008)) + 8

        x0, x1 = x_off + 8, x_off + 1016
        # Gloss white lower fin base (below z=6.28m -> carries bold black "N462DF"!)
        dr.rectangle([x0, tz(6.32), x1, ty0 + 1016], fill=COL_WHITE)
        # Thin black pinstripe along base & separating white N-number band from red field
        dr.rectangle([x0, tz(6.42), x1, tz(6.30)], fill=COL_BLACK)
        dr.rectangle([x0, tz(6.30), x1, tz(6.22)], fill=COL_WHITE)
        # Main Signal-Red Fin & Rudder Field (z = 6.42..10.22m)
        dr.rectangle([x0, tz(10.22), x1, tz(6.42)], fill=COL_RED)
        # Crisp white separator pinstripe under black top cap
        dr.rectangle([x0, tz(10.34), x1, tz(10.22)], fill=COL_WHITE)
        # Solid Gloss-Black Top Fin Cap (z = 10.34..11.66m) with italic white "CAL FIRE"
        dr.rectangle([x0, ty0 + 8, x1, tz(10.34)], fill=COL_BLACK)

        # Upper fin cap (z=10.88m): y_le=-11.80, y_te=-13.61 -> midpoint y=-12.71 -> t=0.173 -> px=184 / 840!
        # Mid fin (z=8.42m): y_le=-10.49, y_te=-13.90 -> midpoint y=-12.20 -> t=0.233 -> px=244 / 780!
        # Lower N-number band (z=5.68m): y_le=-8.68, y_te=-14.12 -> midpoint y=-11.85 -> t=0.273 -> px=284 / 740!
        cx_cap = x_off + (842 if is_port else 182)
        cx_hi = x_off + (802 if is_port else 222)
        cx_lo = x_off + (752 if is_port else 272)
        dr.text((cx_cap, tz(10.82)), "CAL FIRE", font=font_italic(28), fill=COL_WHITE, anchor="mm")
        draw_outlined_text(dr, (cx_hi, tz(8.42)), tanker_num, font_italic(175), COL_WHITE, COL_BLACK, width=9)
        dr.text((cx_lo, tz(5.68)), reg, font=font_bold(62), fill=COL_BLACK, anchor="mm")

        # Rudder hinge seam line (at y ~ -12.85 -> t ~ 0.157)
        rx = x_off + (852 if is_port else 172)
        dr.line([(rx, ty0 + 8), (rx, ty0 + 1016)], fill=(42, 42, 42), width=4)
        h_map[ty0 + 8:ty0 + 1016, rx - 2:rx + 2] = -0.60

    paint_tail(0, is_port=False)
    paint_tail(1024, is_port=True)

    # =========================================================================
    # ROW 1 RIGHT: ALLISON T56-A-15 NACELLE SIDE (x: 2048..4096, y: 1024..2048)
    #   x=2048 aft exhaust jetpipe -> x=4096 front prop spinner ring
    #   REAL CAL FIRE C-130H: Black upper cowling & aft exhaust cone, White lower chin & side cheeks!
    # =========================================================================
    nx0, nx1 = 2056, 4088
    ny0, ny1 = 1032, 2040
    nh = ny1 - ny0
    dr.rectangle([nx0, ny0, nx1, ny1], fill=COL_WHITE)
    # Gloss/satin black upper cowling + front nose ring + full aft exhaust tailcone
    dr.rectangle([nx0, ny0, nx1, ny0 + int(nh * 0.44)], fill=COL_BLACK)
    dr.rectangle([nx1 - 360, ny0, nx1, ny1], fill=COL_BLACK)  # Black forward spinner/intake cowl
    dr.rectangle([nx0, ny0, nx0 + 520, ny1], fill=COL_BLACK)  # Black aft exhaust jetpipe cone
    # Crisp thin black trim border on lower white cheek
    dr.line([(nx0 + 520, ny0 + int(nh * 0.44)), (nx1 - 360, ny0 + int(nh * 0.44))], fill=COL_BLACK, width=8)
    for px in (nx0 + 520, nx0 + 1020, nx0 + 1500):
        dr.line([(px, ny0), (px, ny1)], fill=(195, 198, 200), width=2)
        h_map[ny0:ny1, px - 1:px + 2] = -0.35

    # =========================================================================
    # ROW 2: FULL-SPAN UPPER WING (x: 0..2048) & LOWER WING (x: 2048..4096), y: 2056..3064
    #   span x_ac in [-20.20 (Port tip) .. 0 (center) .. +20.20 (Stbd tip)]
    #   chord: LE at TOP (y=2056), TE at BOT (y=3064)
    #   EXACT MATCH TO REAL TANKER 122 (photo_t122_n462df_upper_wing_bank.png & belly photo)!
    # =========================================================================
    wy0, wy1 = 2056, 3064
    wh = wy1 - wy0

    # --- 2A. FULL-SPAN UPPER WING (x: 8..2040) ---
    ux0, uw = 8, 2032

    def ux(x_ac):
        return ux0 + int(round((x_ac + 20.20) / 40.40 * uw))

    def paste_wing_text(cx_px, cy_px, text, fnt, fill_col, stroke_col, sw, scale_x=0.38, scale_y=1.65, flip_lr=False):
        cw, ch = 1200, 520
        tmp = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
        td = ImageDraw.Draw(tmp)
        draw_outlined_text(td, (cw // 2, ch // 2), text, fnt, fill_col, stroke_col, width=sw)
        bbox = tmp.getbbox()
        if not bbox:
            return
        crop = tmp.crop(bbox)
        nw = max(4, int(round(crop.width * scale_x)))
        nh = max(4, int(round(crop.height * scale_y)))
        crop = crop.resize((nw, nh), Image.LANCZOS)
        if flip_lr:
            crop = crop.transpose(Image.FLIP_LEFT_RIGHT)
        im.paste(crop, (int(round(cx_px - nw * 0.5)), int(round(cy_px - nh * 0.5))), crop)

    dr.rectangle([ux0, wy0, ux0 + uw, wy1], fill=COL_WHITE)
    # Center Red Wingbox across fuselage & inboard engines (x in [-4.55 .. +4.55] -> borders right at inboard engines!)
    dr.rectangle([ux(-4.65), wy0, ux(+4.65), wy1], fill=COL_RED)
    # Thin black/white pinstripes flanking red centerbox
    for bx in (-4.88, +4.72):
        dr.rectangle([ux(bx), wy0, ux(bx + 0.16), wy1], fill=COL_BLACK)
    # Giant Bold Italic White "122" (with black outline) centered on RED wingbox,
    # and bold tall "CAL" (Port -X) / "FIRE" (Stbd +X) on pure white panels between engines —
    # aspect-compensated for the 4.17:1 wing UV density ratio!
    paste_wing_text(ux(0.0), wy0 + int(wh * 0.48), tanker_num, font_italic(280), COL_WHITE, COL_BLACK, 12,
                    scale_x=0.40, scale_y=2.15)
    paste_wing_text(ux(-7.65), wy0 + int(wh * 0.48), "CAL", font_italic(260), COL_RED, COL_BLACK, 11,
                    scale_x=0.34, scale_y=2.05)
    paste_wing_text(ux(+7.65), wy0 + int(wh * 0.48), "FIRE", font_italic(260), COL_RED, COL_BLACK, 11,
                    scale_x=0.33, scale_y=2.05)

    # Outboard Chordwise Wrap Bands (outboard of engines #1 & #4: x = 11.4..14.0m on both sides!)
    for sgn in (-1.0, +1.0):
        # Black pinstripe -> white gap -> Wide Red -> white gap -> Black pinstripe
        for a, b_m, col in [
            (11.15, 11.38, COL_BLACK),
            (11.62, 13.75, COL_RED),
            (13.98, 14.22, COL_BLACK),
        ]:
            xa, xb = sorted([ux(sgn * a), ux(sgn * b_m)])
            dr.rectangle([xa, wy0, xb, wy1], fill=col)
        # Black exhaust cove behind each nacelle trailing edge
        for eng_x in (5.08, 10.05):
            xa, xb = sorted([ux(sgn * (eng_x - 0.72)), ux(sgn * (eng_x + 0.72))])
            dr.rectangle([xa, wy0 + int(wh * 0.74), xb, wy1], fill=COL_BLACK)
    # Flap/aileron hinge seam
    dr.line([(ux0, wy0 + int(wh * 0.72)), (ux0 + uw, wy0 + int(wh * 0.72))], fill=(182, 185, 188), width=4)

    # --- 2B. FULL-SPAN LOWER WING (x: 2056..4088) ---
    lx0, lw = 2056, 2032

    def lx(x_ac):
        return lx0 + int(round((x_ac + 20.20) / 40.40 * lw))

    dr.rectangle([lx0, wy0, lx0 + lw, wy1], fill=COL_WHITE)
    # Inboard red underside between fuselage & inboard engines (#2 & #3)
    dr.rectangle([lx(-4.65), wy0, lx(+4.65), wy1], fill=COL_RED)
    # Outboard black-white-RED-white-black wrap bands matching top wing!
    for sgn in (-1.0, +1.0):
        for a, b_m, col in [
            (11.15, 11.38, COL_BLACK),
            (11.62, 13.75, COL_RED),
            (13.98, 14.22, COL_BLACK),
        ]:
            xa, xb = sorted([lx(sgn * a), lx(sgn * b_m)])
            dr.rectangle([xa, wy0, xb, wy1], fill=col)
        for eng_x in (5.08, 10.05):
            xa, xb = sorted([lx(sgn * (eng_x - 0.78)), lx(sgn * (eng_x + 0.78))])
            dr.rectangle([xa, wy0 + int(wh * 0.68), xb, wy1], fill=COL_BLACK)

    # Underwing "CAL" (under STARBOARD +X) & "FIRE" (under PORT -X) aspect-compensated & horizontally mirrored
    # so viewing from the ground looking UP (nose forward) reads "CAL  FIRE" 100% left-to-right!
    paste_wing_text(lx(+7.65), wy0 + int(wh * 0.48), "CAL", font_italic(250), COL_RED, COL_BLACK, 11,
                    scale_x=0.34, scale_y=1.95, flip_lr=True)
    paste_wing_text(lx(-7.65), wy0 + int(wh * 0.48), "FIRE", font_italic(250), COL_RED, COL_BLACK, 11,
                    scale_x=0.33, scale_y=1.95, flip_lr=True)
    dr.line([(lx0, wy0 + int(wh * 0.72)), (lx0 + lw, wy0 + int(wh * 0.72))], fill=(182, 185, 188), width=4)

    # =========================================================================
    # ROW 3: 8 x 512px DETAIL SWATCHES (y: 3080..4088)
    # =========================================================================
    sy0, sy1 = 3080, 4088
    # 0: Gloss White Aircraft Paint
    dr.rectangle([8, sy0, 504, sy1], fill=COL_WHITE)
    # 1: Signal Red Paint
    dr.rectangle([520, sy0, 1016, sy1], fill=COL_RED)
    # 2: Dark Tinted Cockpit Windshield Glass w/ crisp black mullions
    dr.rectangle([1032, sy0, 1528, sy1], fill=COL_GLASS)
    dr.rectangle([1032, sy0, 1528, sy0 + 26], fill=COL_BLACK)
    dr.rectangle([1032, sy1 - 26, 1528, sy1], fill=COL_BLACK)
    dr.rectangle([1032, sy0, 1054, sy1], fill=COL_BLACK)
    dr.rectangle([1506, sy0, 1528, sy1], fill=COL_BLACK)
    rough[sy0 + 26:sy1 - 26, 1054:1506] = 0.05
    metal[sy0 + 26:sy1 - 26, 1054:1506] = 0.16
    lit_dr.rectangle([1060, sy0 + 520, 1500, sy1 - 44], fill=(40, 56, 40))
    # 3: Hamilton Standard 54H60 Blade: LIGHT SILVER outer blade, BLACK inner cuff (bottom), RED-WHITE-RED tip (top)!
    dr.rectangle([1544, sy0, 2040, sy1], fill=COL_BLADE_SILVER)
    dr.rectangle([1544, sy0, 2040, sy0 + 58], fill=COL_RED)
    dr.rectangle([1544, sy0 + 58, 2040, sy0 + 112], fill=COL_WHITE)
    dr.rectangle([1544, sy0 + 112, 2040, sy0 + 162], fill=COL_RED)
    dr.rectangle([1544, sy1 - 310, 2040, sy1], fill=COL_BLACK)  # Thick black de-icer root cuff!
    rough[sy0:sy1 - 310, 1544:2040] = 0.28
    metal[sy0:sy1 - 310, 1544:2040] = 0.62
    rough[sy1 - 310:sy1, 1544:2040] = 0.72
    # 4: Satin Black Spinner, De-Ice Boot & Turbine Intake Throat
    dr.rectangle([2056, sy0, 2552, sy1], fill=COL_BLACK)
    rough[sy0:sy1, 2056:2552] = 0.34
    metal[sy0:sy1, 2056:2552] = 0.28
    # 5: Dark Stainless / Soot Exhaust Jetpipe & Chrome Oleo
    dr.rectangle([2568, sy0, 3064, sy0 + 496], fill=COL_EXHAUST)
    rough[sy0:sy0 + 496, 2568:3064] = 0.42
    metal[sy0:sy0 + 496, 2568:3064] = 0.80
    dr.rectangle([2568, sy0 + 512, 3064, sy1], fill=(218, 222, 226))  # Chrome oleo piston (bottom half)
    rough[sy0 + 512:sy1, 2568:3064] = 0.08
    metal[sy0 + 512:sy1, 2568:3064] = 0.94
    # 6: Rubber Tire (top) + Spoked Hercules Wheel Hub (bottom)
    dr.rectangle([3080, sy0, 3576, sy0 + 496], fill=COL_TIRE)
    for tx in range(3104, 3576, 40):
        dr.line([(tx, sy0), (tx, sy0 + 496)], fill=(18, 19, 20), width=6)
        h_map[sy0:sy0 + 496, tx - 3:tx + 3] = -0.55
    rough[sy0:sy0 + 496, 3080:3576] = 0.88
    metal[sy0:sy0 + 496, 3080:3576] = 0.03
    dr.rectangle([3080, sy0 + 512, 3576, sy1], fill=(188, 192, 196))
    cx_h, cy_h = 3328, sy0 + 756
    dr.ellipse([cx_h - 185, cy_h - 185, cx_h + 185, cy_h + 185], fill=(216, 220, 224), outline=(72, 76, 80), width=14)
    dr.ellipse([cx_h - 68, cy_h - 68, cx_h + 68, cy_h + 68], fill=(122, 126, 130), outline=(55, 58, 62), width=10)
    for k in range(8):
        ang = math.radians(k * 45)
        bx_h, by_h = cx_h + int(122 * math.cos(ang)), cy_h + int(122 * math.sin(ang))
        dr.ellipse([bx_h - 17, by_h - 17, bx_h + 17, by_h + 17], fill=(64, 68, 72))
    rough[sy0 + 512:sy1, 3080:3576] = 0.28
    metal[sy0 + 512:sy1, 3080:3576] = 0.78
    # 7: Stylized California Bear Flag Decal (top half, clean geometric vector!) + Safety-Orange Wheel Chock (bot)
    dr.rectangle([3592, sy0, 4088, sy0 + 496], fill=COL_WHITE)
    fx0_f, fy0_f, fx1_f, fy1_f = 3624, sy0 + 76, 4056, sy0 + 420
    dr.rectangle([fx0_f, fy0_f, fx1_f, fy1_f], fill=COL_WHITE, outline=(145, 148, 152), width=6)
    dr.rectangle([fx0_f + 4, fy1_f - 68, fx1_f - 4, fy1_f - 4], fill=COL_RED)                  # Bottom red stripe
    dr.ellipse([fx0_f + 36, fy0_f + 30, fx0_f + 92, fy0_f + 86], fill=COL_RED)                # Red star
    dr.rectangle([fx0_f + 96, fy1_f - 102, fx1_f - 96, fy1_f - 78], fill=(64, 128, 56))       # Green grass plot
    dr.rounded_rectangle([fx0_f + 122, fy0_f + 98, fx1_f - 116, fy1_f - 102], radius=34, fill=(104, 62, 30))  # Bear body
    dr.ellipse([fx0_f + 92, fy0_f + 126, fx0_f + 162, fy0_f + 190], fill=(104, 62, 30))       # Bear head
    dr.rectangle([3592, sy0 + 512, 4088, sy1], fill=COL_CHOCK)
    rough[sy0 + 512:sy1, 3592:4088] = 0.62
    metal[sy0 + 512:sy1, 3592:4088] = 0.04

    arr = np.asarray(im, dtype=np.float32) / 255.0
    n = smooth_noise(S, S, step=64, seed=122)
    arr = np.clip(arr * (0.968 + 0.050 * n[:, :, None]), 0.0, 1.0)
    h_map += 0.04 * n
    nx, ny, nz = height_to_normal(h_map, strength=2.2)

    def u8(x):
        return np.clip(np.round(x * 255.0), 0, 255).astype(np.uint8)

    alb_u8 = u8(arr)
    lit_u8 = np.asarray(lit_im, dtype=np.uint8)
    nx_u8, ny_u8, nz_u8 = u8(nx * 0.5 + 0.5), u8(ny * 0.5 + 0.5), u8(nz * 0.5 + 0.5)
    met_u8, rgh_u8, gls_u8 = u8(metal), u8(rough), u8(1.0 - rough)

    xp_nml = np.stack([nx_u8, ny_u8, met_u8, gls_u8], axis=-1)
    rgb_nml = np.stack([nx_u8, ny_u8, nz_u8], axis=-1)

    tag = f"c130h_{tanker_num}"
    Image.fromarray(alb_u8, "RGB").save(OBJ_DIR / f"{tag}_alb.png")
    Image.fromarray(xp_nml, "RGBA").save(OBJ_DIR / f"{tag}_NML.png")
    Image.fromarray(lit_u8, "RGB").save(OBJ_DIR / f"{tag}_LIT.png")

    Image.fromarray(alb_u8, "RGB").save(TEX_DIR / f"{tag}_alb.png")
    Image.fromarray(lit_u8, "RGB").save(TEX_DIR / f"{tag}_LIT.png")
    Image.fromarray(rgb_nml, "RGB").save(TEX_DIR / f"{tag}_norm_rgb.png")
    Image.fromarray(rgh_u8, "L").save(TEX_DIR / f"{tag}_rough.png")
    Image.fromarray(met_u8, "L").save(TEX_DIR / f"{tag}_metal.png")

    Image.fromarray(alb_u8, "RGB").resize((1024, 1024), Image.LANCZOS).save(RENDER_DIR / f"{tag}_livery_atlas_preview.png")
    print(f"[Atlas] Generated non-mirrored 4K CAL FIRE C-130H Tanker {tanker_num} ({reg}) PBR/NML/LIT atlas!")


if __name__ == "__main__":
    generate_c130h_atlas("122", "N462DF")
