#!/usr/bin/env python3
"""
Compose crisp labeled Blender 4.2 Cycles showcase contact sheets for:
  - docs/images/sd_vfr_batch2_blender.png  (5 Downtown / Approach & Coastal TAC heroes)
  - docs/images/sd_vfr_baytour_blender.png (4 Iconic Bay Tour Optional Pack heroes)

Licensed under the Apache License, Version 2.0 (see LICENSE).
"""
import os
import shutil
from PIL import Image, ImageDraw, ImageFont

ROOT = r"C:\Users\rpcra\SanDiego_VFR_Landmarks"
DOCS_IMG = os.path.join(ROOT, "docs", "images")
ART_DIR = r"C:\Users\rpcra\.gemini\antigravity-cli\brain\daa4a84c-625b-495a-852d-5ba0d4316570"
B2_DIR = os.path.join(ART_DIR, "scratch", "renders_batch2")
BT_DIR = os.path.join(ART_DIR, "scratch", "renders_baytour")
os.makedirs(DOCS_IMG, exist_ok=True)


def get_font(size):
    for p in (r"C:\Windows\Fonts\segoeuib.ttf", r"C:\Windows\Fonts\arialbd.ttf"):
        if os.path.isfile(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def make_grid(items, cols, title_text, out_name):
    tw, th = 640, 416
    pad = 14
    header_h = 54
    rows = (len(items) + cols - 1) // cols
    W = cols * tw + (cols + 1) * pad
    H = header_h + rows * th + (rows + 1) * pad
    canvas = Image.new("RGB", (W, H), (18, 22, 28))
    draw = ImageDraw.Draw(canvas)
    f_title = get_font(24)
    f_lbl = get_font(18)
    draw.text((pad, 14), title_text, fill=(242, 245, 250), font=f_title)

    for idx, (path, label) in enumerate(items):
        r, c = divmod(idx, cols)
        x = pad + c * (tw + pad)
        y = header_h + pad + r * (th + pad)
        im = Image.open(path).convert("RGB").resize((tw, th), Image.LANCZOS)
        canvas.paste(im, (x, y))
        # Dark semi-opaque label strip at bottom
        draw.rectangle([x, y + th - 36, x + tw, y + th], fill=(14, 18, 24))
        draw.text((x + 12, y + th - 30), label, fill=(245, 248, 252), font=f_lbl)

    out_repo = os.path.join(DOCS_IMG, out_name)
    out_art = os.path.join(ART_DIR, out_name)
    canvas.save(out_repo, optimize=True)
    shutil.copy2(out_repo, out_art)
    print(f"Saved showcase sheet: {out_repo} ({W}x{H})")


def main():
    batch2_items = [
        (os.path.join(B2_DIR, "SD_Balboa_California_Tower.png"), "Balboa Park — California Tower & Dome (KSAN RWY 27 Final)"),
        (os.path.join(B2_DIR, "SD_Petco_Park.png"),              "Petco Park & Western Metal Supply Co. (East Village)"),
        (os.path.join(B2_DIR, "SD_Convention_Center.png"),       "San Diego Convention Center — Sails Pavilion"),
        (os.path.join(B2_DIR, "SD_Ocean_Beach_Pier.png"),        "Ocean Beach Pier (600 m T-Pier — KSAN RWY 27 Dep)"),
        (os.path.join(B2_DIR, "SD_Crystal_Pier.png"),            "Crystal Pier & Cape Cod Cottages (Pacific Beach)"),
    ]
    make_grid(batch2_items, 3, "VFRForge San Diego — Downtown, Approach & Coastal TAC Heroes (Blender 4.2 Cycles)", "sd_vfr_batch2_blender.png")

    baytour_items = [
        (os.path.join(BT_DIR, "SD_USS_Midway.png"),              "USS Midway Museum (CV-41 — Navy Pier)"),
        (os.path.join(BT_DIR, "SD_Coronado_Bridge.png"),         "San Diego–Coronado Bridge (3.4 km Curved 200 ft Span)"),
        (os.path.join(BT_DIR, "SD_Hotel_Del_Coronado.png"),      "Hotel del Coronado (1888 Queen Anne Victorian)"),
        (os.path.join(BT_DIR, "SD_Point_Loma_Lighthouse.png"),   "Old Point Loma Lighthouse (1855 Cabrillo Crest)"),
    ]
    make_grid(baytour_items, 2, "VFRForge San Diego — Optional Bay Tour Heroes (For Users Without Custom KSAN/KNZY)", "sd_vfr_baytour_blender.png")


if __name__ == "__main__":
    main()
