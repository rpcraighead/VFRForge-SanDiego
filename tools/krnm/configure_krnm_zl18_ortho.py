#!/usr/bin/env python3
"""
Configure a crisp ZL18 high-res Ortho4XP 1.40 zone (1.75 km radius around KRNM,
33.0392, -116.9153) on the existing 10 m USGS bare-earth +33-117 tile
(E:\\Ortho4XP\\Tiles\\zOrtho4XP_+33-117).

- Updates Ortho4XP_+33-117.cfg with a clean 1.75 km radius ZL18 polygon around KRNM
  using Bing (BI) imagery, preserving all existing 10 m USGS bare-earth mesh & ZL17 DDS!
- Pass `--build` to immediately stream the ZL18 imagery & recompile only the +33-117 DSF
  (reusing all existing ZL17 DDS textures outside the KRNM zone and preserving the 10 m mesh!).

Apache-2.0 License.
"""
import argparse
import math
import os
import sys
import time
from pathlib import Path

ORTHO_DIR = Path(r"E:\Ortho4XP")
TILE_LAT, TILE_LON = 33, -117
TILE_TAG = f"{TILE_LAT:+03d}{TILE_LON:+04d}"
TILE_DIR = ORTHO_DIR / "Tiles" / f"zOrtho4XP_{TILE_TAG}"
CFG_PATH = TILE_DIR / f"Ortho4XP_{TILE_TAG}.cfg"

KRNM_LAT = 33.0392
KRNM_LON = -116.9153
RADIUS_M = 1750.0  # 1.75 km radius (within requested 1.5-2.0 km) -> covers full RWY 9/27, aprons, pits & valley floor


def build_krnm_zl18_zone(radius_m=RADIUS_M, provider="BI", zl=18):
    """Build an Ortho4XP 1.40 zone_list entry: [[lat0, lon0, ..., lat0, lon0], zl, provider]."""
    dlat = radius_m / 110906.0
    dlon = radius_m / (111320.0 * math.cos(math.radians(KRNM_LAT)))
    # Elongate E-W slightly (+200m) along Runway 9/27 so both threshold approaches are razor-sharp ZL18
    dlon_ext = (radius_m + 200.0) / (111320.0 * math.cos(math.radians(KRNM_LAT)))
    s = round(KRNM_LAT - dlat, 6)
    n = round(KRNM_LAT + dlat, 6)
    w = round(KRNM_LON - dlon_ext, 6)
    e = round(KRNM_LON + dlon_ext, 6)
    poly = [s, w, s, e, n, e, n, w, s, w]
    return [poly, zl, provider]


def update_tile_config(provider="BI", zl=18, radius_m=RADIUS_M):
    if not CFG_PATH.exists():
        raise FileNotFoundError(f"Ortho4XP tile config not found: {CFG_PATH}")

    zone = build_krnm_zl18_zone(radius_m=radius_m, provider=provider, zl=zl)
    lines = CFG_PATH.read_text(encoding="utf-8").splitlines()
    new_lines = []
    updated_zone = False
    updated_dem = False

    for line in lines:
        if line.startswith("zone_list="):
            # Preserve any existing non-KRNM zones and append/replace our KRNM ZL18 zone
            try:
                existing = eval(line.split("=", 1)[1].strip())
                if not isinstance(existing, list):
                    existing = []
            except Exception:
                existing = []
            # Remove prior KRNM zone if re-running
            filtered = []
            for z in existing:
                if isinstance(z, (list, tuple)) and len(z) == 3 and len(z[0]) >= 4:
                    lats = z[0][0::2]
                    lons = z[0][1::2]
                    if min(lats) <= KRNM_LAT <= max(lats) and min(lons) <= KRNM_LON <= max(lons) and z[1] == zl:
                        continue
                filtered.append(z)
            filtered.append(zone)
            new_lines.append(f"zone_list={filtered!r}")
            updated_zone = True
        elif line.startswith("custom_dem=") and line.strip() == "custom_dem=":
            new_lines.append('custom_dem=NED 1/3" (from USGS) - USA')
            updated_dem = True
        else:
            new_lines.append(line)

    if not updated_zone:
        new_lines.append(f"zone_list={[zone]!r}")

    # Backup original cfg once
    bak = CFG_PATH.with_suffix(".cfg.bak_pre_krnm_zl18")
    if not bak.exists():
        bak.write_text(CFG_PATH.read_text(encoding="utf-8"), encoding="utf-8")
        print(f"[Backup] Saved original config -> {bak}")

    CFG_PATH.write_text("\n".join(new_lines) + "\n", encoding="utf-8")
    print(f"[Config] Updated {CFG_PATH}")
    print(f"         Added ZL{zl} ({provider}) zone covering KRNM ({radius_m:.0f} m radius): {zone}")
    if updated_dem:
        print('         Set custom_dem=NED 1/3" (from USGS) - USA (10 m bare-earth)')
    return zone


def build_zl18_tile():
    """Run Ortho4XP 1.40 Step 4 (Build Imagery/DSF) for +33-117 reusing existing 10m mesh & ZL17 DDS."""
    os.chdir(ORTHO_DIR)
    sys.path.insert(0, str(ORTHO_DIR / "src"))
    import O4_File_Names as FNAMES
    sys.path.append(FNAMES.Provider_dir)
    import O4_Imagery_Utils as IMG
    import O4_Config_Utils as CFG
    import O4_Tile_Utils as TILE

    IMG.initialize_extents_dict()
    IMG.initialize_color_filters_dict()
    IMG.initialize_providers_dict()
    IMG.initialize_combined_providers_dict()

    t0 = time.time()
    tile = CFG.Tile(TILE_LAT, TILE_LON, "")
    tile.read_from_config(str(CFG_PATH))
    tile.custom_overlay_src = "C:/X-Plane 12/Global Scenery/X-Plane 12 Global Scenery"
    print(f"[Ortho4XP] Building ZL18 patch for {TILE_TAG} (zones={len(tile.zone_list)}, default_zl={tile.default_zl})...", flush=True)
    TILE.build_tile(tile)
    print(f"[Ortho4XP] Finished ZL18 patch build in {time.time() - t0:.1f}s!", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Configure (and optionally build) KRNM ZL18 Ortho4XP patch on +33-117.")
    ap.add_argument("--provider", default="BI", help="Imagery provider code (default: BI)")
    ap.add_argument("--zl", type=int, default=18, help="Airport patch zoom level (default: 18)")
    ap.add_argument("--radius", type=float, default=RADIUS_M, help="Radius around KRNM in meters (default: 1750)")
    ap.add_argument("--build", action="store_true", help="Also run Ortho4XP Step 4 to download ZL18 DDS and recompile +33-117 DSF")
    args = ap.parse_args()

    update_tile_config(provider=args.provider, zl=args.zl, radius_m=args.radius)
    if args.build:
        build_zl18_tile()
