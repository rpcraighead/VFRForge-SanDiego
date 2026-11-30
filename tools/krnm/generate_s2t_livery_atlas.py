#!/usr/bin/env python3
"""
Generate dedicated 100% original, clean-room Apache-2.0 4096x4096 PBR/NML/LIT
livery atlases for CAL FIRE Ramona Grumman / Marsh Aviation S-2T (S-2F3AT)
Tanker 70 (N427DF) and Tanker 71 (N432DF), with independent NON-MIRRORED
Starboard & Port fuselage and vertical tail regions!

4096x4096 Atlas Layout (Pillow Y=0 TOP; OpenGL UV v = 1 - y/4096):
  Row 0 (y:    0..1024, v: 0.75..1.00):
    [x:    0..2048] STARBOARD FUSELAGE (tail LEFT x=0 -> nose RIGHT x=2048)
    [x: 2048..4096] PORT FUSELAGE      (nose LEFT x=2048 -> tail RIGHT x=4096)
  Row 1 (y: 1024..2048, v: 0.50..0.75):
    [x:    0..1024] STARBOARD TAIL FIN (TE LEFT x=0 -> LE RIGHT x=1024)
    [x: 1024..2048] PORT TAIL FIN      (LE LEFT x=1024 -> TE RIGHT x=2048)
    [x: 2048..4096] NACELLE SIDE       (aft LEFT x=2048 -> front RIGHT x=4096)
  Row 2 (y: 2048..3072, v: 0.25..0.50):
    [x:    0..1360] WING TOP           (root LEFT -> tip RIGHT; LE TOP, TE BOT)
    [x: 1368..2728] WING BOTTOM PORT   ("CAL", root LEFT -> tip RIGHT)
    [x: 2736..4096] WING BOTTOM STBD   ("FIRE", root LEFT -> tip RIGHT)
  Row 3 (y: 3072..4096, v: 0.00..0.25):
    8 x 512px Detail Swatches:
      0: Gloss White       4: Mirror Chrome Spinner/Oleo
      1: Signal Red        5: Bronze Heat-Tinted Exhaust
      2: Cockpit Glass     6: Rubber Tire (top) + Spoked Hub (bot)
      3: Gray Prop W-R-W   7: Nose Gear Door ("70"/"71" top) + Orange Chock (bot)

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
COL_RED = (206, 24, 20)
COL_BLACK = (20, 22, 24)
COL_PROP_GRAY = (84, 88, 92)
COL_CHROME = (226, 230, 234)
COL_BRONZE = (142, 104, 66)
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


def smooth_noise(h, w, step=64, seed=42):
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


def generate_s2t_atlas(tanker_num="70", reg="N427DF", station="Ramona"):
    im = Image.new("RGB", (S, S), COL_WHITE)
    dr = ImageDraw.Draw(im)
    rough = np.full((S, S), 0.22, dtype=np.float32)
    metal = np.full((S, S), 0.14, dtype=np.float32)
    h_map = np.zeros((S, S), dtype=np.float32)
    lit_im = Image.new("RGB", (S, S), (0, 0, 0))
    lit_dr = ImageDraw.Draw(lit_im)

    # =========================================================================
    # ROW 0: STARBOARD (x: 0..2048) & PORT (x: 2048..4096) FUSELAGE (y: 0..1024)
    #   y_ac in [-6.70, +6.56] (L=13.26m), z_ac in [0.65, 3.15] (H=2.50m)
    # =========================================================================
    def paint_fuselage_side(x_off, flip_x=False):
        w_reg = 2048

        def fx(y_ac):
            t = (y_ac - (-6.70)) / 13.26
            if flip_x:
                t = 1.0 - t
            return x_off + int(round(t * (w_reg - 16))) + 8

        def fz(z_ac):
            return int(round((3.15 - z_ac) / 2.50 * 1008)) + 8

        # Subtle aircraft skin station seams & stringer lines
        for yy_s in np.linspace(-6.0, 5.8, 22):
            px = fx(yy_s)
            dr.line([(px, 8), (px, 1016)], fill=(220, 222, 222), width=2)
            h_map[8:1016, max(x_off, px - 1):min(x_off + w_reg, px + 2)] = -0.32
        for zz_s in [1.10, 1.65, 2.25, 2.75]:
            py = fz(zz_s)
            dr.line([(x_off + 8, py), (x_off + w_reg - 8, py)], fill=(222, 224, 224), width=2)
            h_map[py - 1:py + 2, x_off + 8:x_off + w_reg - 8] = -0.28

        # Red ventral retardant tank underside (z < 1.02m, y=-3.4..+3.6m)
        x_a, x_b = sorted([fx(-3.4), fx(+3.6)])
        dr.rectangle([x_a, fz(1.02), x_b, 1016], fill=COL_RED)
        for zz_d in [0.88, 0.76]:
            py = fz(zz_d)
            xd0, xd1 = sorted([fx(-2.6), fx(+2.8)])
            dr.line([(xd0, py), (xd1, py)], fill=(125, 18, 16), width=3)
            h_map[py - 1:py + 2, xd0:xd1] = -0.50

        # 3 Sweeping Diagonal Aft Red Bands (thin-wide-thin + aft black edge accent!)
        def diag(y0, y1, slope_y=1.18, col=COL_RED):
            pts = [
                (fx(y0), fz(0.68)), (fx(y1), fz(0.68)),
                (fx(y1 + slope_y), fz(2.85)), (fx(y0 + slope_y), fz(2.85)),
            ]
            dr.polygon(pts, fill=col)

        diag(-3.82, -3.76, col=COL_BLACK)
        diag(-3.76, -3.57, col=COL_RED)
        diag(-3.47, -2.76, col=COL_RED)
        diag(-2.66, -2.47, col=COL_RED)

        # Vertical red-white-red PROPELLER warning stripe (y = +3.92m)
        px_p = fx(3.92)
        dr.rectangle([px_p - 10, fz(2.68), px_p + 10, fz(1.12)], fill=COL_RED)
        dr.rectangle([px_p - 3, fz(2.66), px_p + 3, fz(1.14)], fill=COL_WHITE)

        # Stacked bold red "CAL / FIRE" + "Ramona" station name on nose flank (NON-MIRRORED on both sides!)
        cx_cf = fx(4.92)
        draw_outlined_text(dr, (cx_cf, fz(1.66)), "CAL", font_italic(102), COL_RED, COL_BLACK, width=5)
        draw_outlined_text(dr, (cx_cf, fz(1.34)), "FIRE", font_italic(102), COL_RED, COL_BLACK, width=5)
        dr.text((cx_cf, fz(1.92)), station, font=font_italic(38), fill=COL_BLACK, anchor="mm")

        # Aft FAA Registration ("N427DF" / "N432DF") + "HOT LOAD" (NON-MIRRORED on both sides!)
        dr.text((fx(-4.72), fz(1.52)), reg, font=font_bold(76), fill=COL_BLACK, anchor="mm")
        hl_txt = "← HOT LOAD" if flip_x else "HOT LOAD →"
        dr.text((fx(-5.90), fz(1.30)), hl_txt, font=font_bold(26), fill=COL_RED, anchor="mm")

        # Small vertical aft cabin window behind cockpit side sliding window
        wx_a, wx_b = sorted([fx(2.58), fx(2.96)])
        dr.rounded_rectangle([wx_a, fz(2.56), wx_b, fz(2.08)], radius=12, fill=COL_GLASS, outline=COL_BLACK, width=5)
        rough[fz(2.56):fz(2.08), wx_a:wx_b] = 0.05
        lit_dr.rounded_rectangle([wx_a + 3, fz(2.54), wx_b - 3, fz(2.10)], radius=9, fill=(44, 58, 42))

        # Iconic deep-cut Grumman rounded-corner side sliding cockpit window (flush on curved skin, ZERO z-clip!)
        sx_a, sx_b = sorted([fx(3.40), fx(4.30)])
        sy_top, sy_bot = fz(2.74), fz(1.96)
        dr.rounded_rectangle([sx_a, sy_top, sx_b, sy_bot], radius=24, fill=COL_GLASS, outline=COL_BLACK, width=9)
        rough[sy_top:sy_bot, sx_a:sx_b] = 0.05
        metal[sy_top:sy_bot, sx_a:sx_b] = 0.16
        lit_dr.rounded_rectangle([sx_a + 8, sy_top + 18, sx_b - 8, sy_bot - 10], radius=16, fill=(42, 54, 40))

        # Curved upper cockpit eyebrow window flush in the upper cabin brow
        ex_a, ex_b = sorted([fx(3.74), fx(4.18)])
        ey_top, ey_bot = fz(3.01), fz(2.83)
        dr.rounded_rectangle([ex_a, ey_top, ex_b, ey_bot], radius=14, fill=COL_GLASS, outline=COL_BLACK, width=6)
        rough[ey_top:ey_bot, ex_a:ex_b] = 0.05

    paint_fuselage_side(0, flip_x=False)     # Starboard: tail left -> nose right
    paint_fuselage_side(2048, flip_x=True)   # Port: nose left -> tail right

    # =========================================================================
    # ROW 1 LEFT: STARBOARD (x: 0..1024) & PORT (x: 1024..2048) VERTICAL TAIL (y: 1024..2048)
    #   z_ac in [2.05, 5.33]
    # =========================================================================
    def paint_tail_side(x_off, is_port=False):
        ty0 = 1024

        def tz(z_ac):
            return ty0 + int(round((5.33 - z_ac) / (5.33 - 2.05) * 1008)) + 8

        x0, x1 = x_off + 8, x_off + 1016
        # Gloss white lower fin base (below horizontal stabilizer)
        dr.rectangle([x0, tz(3.14), x1, ty0 + 1016], fill=COL_WHITE)
        # Crisp black-white horizontal lower trim bar
        dr.rectangle([x0, tz(3.26), x1, tz(3.18)], fill=COL_BLACK)
        dr.rectangle([x0, tz(3.18), x1, tz(3.12)], fill=COL_WHITE)
        # Main solid Signal-Red fin/rudder field
        dr.rectangle([x0, tz(4.74), x1, tz(3.26)], fill=COL_RED)
        # Crisp white horizontal pinstripe
        dr.rectangle([x0, tz(4.82), x1, tz(4.74)], fill=COL_WHITE)
        # Gloss black top cap w/ italic white "CAL FIRE"
        dr.rectangle([x0, ty0 + 8, x1, tz(4.82)], fill=COL_BLACK)

        # Center text strictly over the upper vertical fin + rudder chord (y=-6.64..-5.00 -> t ~ 0.27!)
        cx_t = x_off + (755 if is_port else 270)
        dr.text((cx_t, tz(5.05)), "CAL FIRE", font=font_italic(64), fill=COL_WHITE, anchor="mm")
        draw_outlined_text(dr, (cx_t, tz(4.02)), tanker_num, font_italic(255), COL_WHITE, COL_BLACK, width=12)
        # Rudder hinge seam (at y ~ -5.98 -> t ~ 0.24)
        rx = x_off + (782 if is_port else 242)
        dr.line([(rx, ty0 + 8), (rx, ty0 + 1016)], fill=(45, 45, 45), width=4)
        h_map[ty0 + 8:ty0 + 1016, rx - 2:rx + 2] = -0.60

    paint_tail_side(0, is_port=False)
    paint_tail_side(1024, is_port=True)

    # =========================================================================
    # ROW 1 RIGHT: MARSH AVIATION TPE331-14GR NACELLE SIDE (x: 2048..4096, y: 1024..2048)
    #   x=2048 aft tailcone (-2.60m) -> x=4096 front spinner ring (+3.90m)
    # =========================================================================
    nx0, nx1 = 2056, 4088
    ny0, ny1 = 1032, 2040
    nh = ny1 - ny0
    dr.rectangle([nx0, ny0, nx1, ny1], fill=COL_WHITE)
    bx0, bx1 = nx0 + 360, nx1
    by0, by1 = ny0 + int(nh * 0.14), ny0 + int(nh * 0.78)
    dr.polygon([
        (bx1, by0 + 16), (bx1, by1 - 12),
        (bx0 + 60, by1 - 12), (bx0, by0 + int((by1 - by0) * 0.54)),
        (bx0 + 40, by0 + 42),
    ], fill=COL_BLACK)
    # Signature crisp white pinstripe bordering the gloss-black Marsh nacelle cheek panel
    dr.line([(bx1 - 12, by0 + 36), (bx0 + 58, by0 + 60), (bx0 + 22, by0 + int((by1 - by0) * 0.54)),
             (bx0 + 75, by1 - 30), (bx1 - 12, by1 - 30)], fill=COL_WHITE, width=11)
    # Subtle warm-brown exhaust soot behind exhaust trough
    for k in range(28):
        xx_s = nx0 + 690 + k * 15
        dr.ellipse([xx_s - 55, ny0 + int(nh * 0.36) - 22, xx_s + 55, ny0 + int(nh * 0.36) + 22], fill=(38, 30, 24))
    for px in (nx0 + 360, nx0 + 820, nx0 + 1280, nx0 + 1680):
        dr.line([(px, ny0), (px, ny1)], fill=(210, 212, 214), width=2)
        h_map[ny0:ny1, px - 1:px + 2] = -0.35

    # =========================================================================
    # ROW 2: WING TOP (x: 0..1360), WING BOT PORT "CAL" (1368..2728), WING BOT STBD "FIRE" (2736..4096)
    #   y: 2056..3064 (LE TOP y=2056 -> TE BOT y=3064), root LEFT -> tip RIGHT
    # =========================================================================
    wy0, wy1 = 2056, 3064
    wh = wy1 - wy0
    wing_specs = [
        (8,    1352, None),
        (1376, 1352, "CAL"),
        (2744, 1344, "FIRE"),
    ]
    for wx0, ww, label in wing_specs:
        dr.rectangle([wx0, wy0, wx0 + ww, wy1], fill=COL_WHITE)
        # Inboard signal-red leading edge (fuselage to nacelle: 5%..27% span)
        dr.rectangle([wx0 + int(ww * 0.05), wy0, wx0 + int(ww * 0.27), wy0 + int(wh * 0.42)], fill=COL_RED)
        # Outboard red-white-red chordwise wrap band (~63%..75% span, white rounded tips outboard!)
        dr.rectangle([wx0 + int(ww * 0.63), wy0, wx0 + int(ww * 0.72), wy1], fill=COL_RED)
        dr.rectangle([wx0 + int(ww * 0.72), wy0, wx0 + int(ww * 0.732), wy1], fill=COL_WHITE)
        dr.rectangle([wx0 + int(ww * 0.732), wy0, wx0 + int(ww * 0.752), wy1], fill=COL_RED)
        # Black pneumatic de-ice leading-edge boot outboard of nacelle
        dr.rectangle([wx0 + int(ww * 0.27), wy0, wx0 + int(ww * 0.92), wy0 + int(wh * 0.11)], fill=COL_BLACK)
        rough[wy0:wy0 + int(wh * 0.11), wx0 + int(ww * 0.27):wx0 + int(ww * 0.92)] = 0.72
        # Flap/aileron & wing-fold seam lines
        dr.line([(wx0, wy0 + int(wh * 0.72)), (wx0 + ww, wy0 + int(wh * 0.72))], fill=(185, 188, 190), width=4)
        xf = wx0 + int(ww * 0.34)
        dr.line([(xf, wy0), (xf, wy1)], fill=(154, 158, 162), width=5)
        h_map[wy0:wy1, xf - 2:xf + 3] = -0.58
        if label:
            # Render label onto temporary RGBA patch so Starboard underside ("FIRE") can be
            # horizontally mirrored in UV space so it reads 100% left-to-right from underneath!
            txt_im = Image.new("RGBA", (620, 340), (0, 0, 0, 0))
            tdr = ImageDraw.Draw(txt_im)
            draw_outlined_text(tdr, (310, 170), label, font_bold(220), COL_RED, COL_BLACK, width=9)
            if label == "FIRE":
                txt_im = txt_im.transpose(Image.FLIP_LEFT_RIGHT)
            im.paste(txt_im, (wx0 + int(ww * 0.455) - 310, wy0 + int(wh * 0.50) - 170), txt_im)

    # =========================================================================
    # ROW 3: 8x DETAIL SWATCHES (y: 3080..4088, 8 columns of 512px)
    # =========================================================================
    sy0, sy1 = 3080, 4088
    # 0: Gloss White
    dr.rectangle([8, sy0, 504, sy1], fill=COL_WHITE)
    # 1: Signal Red
    dr.rectangle([520, sy0, 1016, sy1], fill=COL_RED)
    # 2: Cockpit Glass w/ black frame
    dr.rectangle([1032, sy0, 1528, sy1], fill=COL_GLASS)
    dr.rectangle([1032, sy0, 1528, sy0 + 26], fill=COL_BLACK)
    dr.rectangle([1032, sy1 - 26, 1528, sy1], fill=COL_BLACK)
    dr.rectangle([1032, sy0, 1054, sy1], fill=COL_BLACK)
    dr.rectangle([1506, sy0, 1528, sy1], fill=COL_BLACK)
    rough[sy0 + 26:sy1 - 26, 1054:1506] = 0.05
    metal[sy0 + 26:sy1 - 26, 1054:1506] = 0.16
    lit_dr.rectangle([1060, sy0 + 520, 1500, sy1 - 44], fill=(38, 52, 36))
    # 3: 5-Blade Medium-Gray Prop w/ WHITE-RED-WHITE Tip Stripes (tip at TOP sy0!)
    dr.rectangle([1544, sy0, 2040, sy1], fill=COL_PROP_GRAY)
    dr.rectangle([1544, sy0, 2040, sy0 + 68], fill=COL_WHITE)
    dr.rectangle([1544, sy0 + 68, 2040, sy0 + 132], fill=COL_RED)
    dr.rectangle([1544, sy0 + 132, 2040, sy0 + 186], fill=COL_WHITE)
    rough[sy0:sy1, 1544:2040] = 0.30
    metal[sy0:sy1, 1544:2040] = 0.55
    # 4: Polished Mirror-Chrome Spinner & Oleo Strut
    dr.rectangle([2056, sy0, 2552, sy1], fill=COL_CHROME)
    rough[sy0:sy1, 2056:2552] = 0.06
    metal[sy0:sy1, 2056:2552] = 0.96
    # 5: Heat-Tinted Bronze/Stainless Turboprop Exhaust Stack
    dr.rectangle([2568, sy0, 3064, sy1], fill=COL_BRONZE)
    rough[sy0:sy1, 2568:3064] = 0.32
    metal[sy0:sy1, 2568:3064] = 0.86
    # 6: Rubber Tire (top half) + Spoked Aluminum Hub (bottom half)
    dr.rectangle([3080, sy0, 3576, sy0 + 496], fill=COL_TIRE)
    for tx in range(3104, 3576, 40):
        dr.line([(tx, sy0), (tx, sy0 + 496)], fill=(18, 19, 20), width=6)
        h_map[sy0:sy0 + 496, tx - 3:tx + 3] = -0.55
    rough[sy0:sy0 + 496, 3080:3576] = 0.88
    metal[sy0:sy0 + 496, 3080:3576] = 0.03
    dr.rectangle([3080, sy0 + 512, 3576, sy1], fill=(188, 192, 196))
    cx_h, cy_h = 3328, sy0 + 756
    dr.ellipse([cx_h - 185, cy_h - 185, cx_h + 185, cy_h + 185], fill=(210, 214, 218), outline=(72, 76, 80), width=14)
    dr.ellipse([cx_h - 68, cy_h - 68, cx_h + 68, cy_h + 68], fill=(122, 126, 130), outline=(55, 58, 62), width=10)
    for k in range(8):
        ang = math.radians(k * 45)
        bx_h, by_h = cx_h + int(122 * math.cos(ang)), cy_h + int(122 * math.sin(ang))
        dr.ellipse([bx_h - 17, by_h - 17, bx_h + 17, by_h + 17], fill=(64, 68, 72))
    rough[sy0 + 512:sy1, 3080:3576] = 0.28
    metal[sy0 + 512:sy1, 3080:3576] = 0.78
    # 7: White Nose Gear Front Door w/ Bold Red "70"/"71" (top) + Safety-Orange Wheel Chock (bot)
    dr.rectangle([3592, sy0, 4088, sy0 + 496], fill=COL_WHITE, outline=(190, 194, 196), width=8)
    draw_outlined_text(dr, (3840, sy0 + 248), tanker_num, font_italic(220), COL_RED, COL_BLACK, width=10)
    dr.rectangle([3592, sy0 + 512, 4088, sy1], fill=COL_CHOCK)
    rough[sy0 + 512:sy1, 3592:4088] = 0.62
    metal[sy0 + 512:sy1, 3592:4088] = 0.04

    arr = np.asarray(im, dtype=np.float32) / 255.0
    n = smooth_noise(S, S, step=64, seed=70 + int(tanker_num))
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

    tag = f"s2t_{tanker_num}"
    Image.fromarray(alb_u8, "RGB").save(OBJ_DIR / f"{tag}_alb.png")
    Image.fromarray(xp_nml, "RGBA").save(OBJ_DIR / f"{tag}_NML.png")
    Image.fromarray(lit_u8, "RGB").save(OBJ_DIR / f"{tag}_LIT.png")

    Image.fromarray(alb_u8, "RGB").save(TEX_DIR / f"{tag}_alb.png")
    Image.fromarray(lit_u8, "RGB").save(TEX_DIR / f"{tag}_LIT.png")
    Image.fromarray(rgb_nml, "RGB").save(TEX_DIR / f"{tag}_norm_rgb.png")
    Image.fromarray(rgh_u8, "L").save(TEX_DIR / f"{tag}_rough.png")
    Image.fromarray(met_u8, "L").save(TEX_DIR / f"{tag}_metal.png")

    if tanker_num == "70":
        Image.fromarray(alb_u8, "RGB").resize((1024, 1024), Image.LANCZOS).save(RENDER_DIR / "s2t_70_livery_atlas_preview.png")
    print(f"[Atlas] Generated non-mirrored 4K CAL FIRE S-2T Tanker {tanker_num} ({reg}) atlas!")


if __name__ == "__main__":
    generate_s2t_atlas("70", "N427DF", "Ramona")
    generate_s2t_atlas("71", "N432DF", "Ramona")
