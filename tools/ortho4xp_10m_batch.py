#!/usr/bin/env python3
"""
VFRForge — Portable Ortho4XP 1.40 Headless 10m USGS 3DEP Batch Tile Builder (Apache-2.0)

Build any list of mixed ZL17 (airports/hubs) and ZL16 (transit corridors) tiles using:
  - Public-domain USGS 3DEP 1/3" (~10 m) bare-earth DEM (sharp cliffs, canyons, sloped runways)
  - Native X-Plane 12 3D water & bathymetry + X-Plane 12 Global Scenery seasonal/sound rasters
  - Automatic coastal DDS texture audit & self-healing (prevents missing-DDS startup errors)
  - Automatic symlink/junction into X-Plane 12/Custom Scenery + scenery_packs.ini registration
  - Optional --patch-rasterio flag to add zero-hassle Windows GeoTIFF DEM support via `pip install rasterio`

Example Usage:
  python tools/ortho4xp_10m_batch.py ^
      --ortho-dir "E:\\Ortho4XP" ^
      --xp12-dir "C:\\X-Plane 12" ^
      --tiles "+33-119:17,+34-119:17,+35-120:16" ^
      --skip-existing

Licensed under the Apache License, Version 2.0 (see LICENSE).
"""
import argparse
import glob
import os
import platform
import re
import subprocess
import sys
import time
import traceback
from datetime import datetime

USGS_10M_DEFAULT = 'NED 1/3" (from USGS) - USA'


def patch_ortho4xp_rasterio(ortho_dir: str):
    """Add a clean rasterio GeoTIFF fallback to Ortho4XP's O4_DEM_Utils.py when GDAL isn't installed."""
    dem_py = os.path.join(ortho_dir, "src", "O4_DEM_Utils.py")
    if not os.path.isfile(dem_py):
        raise FileNotFoundError(f"Could not find {dem_py}")
    with open(dem_py, "r", encoding="utf-8") as f:
        src = f.read()
    if "has_rasterio" in src:
        print("O4_DEM_Utils.py already has rasterio GeoTIFF support.")
        return

    src = src.replace(
        "except:\n    has_gdal = False",
        "except:\n    has_gdal = False\ntry:\n    import rasterio\n    has_rasterio = True\nexcept:\n    has_rasterio = False",
        1,
    )
    fallback = """    elif has_rasterio:
        try:
            with rasterio.open(file_name) as ds:
                if not info_only:
                    alt_dem = ds.read(1).astype(numpy.float32)
                (nxdem, nydem) = (ds.width, ds.height)
                nodata = ds.nodata
                if nodata is None:
                    nodata = -32768
                else:
                    nodata = numpy.float32(nodata)
                    if not info_only:
                        alt_dem[alt_dem == nodata] = -32768
                    nodata = -32768
                epsg = ds.crs.to_epsg() if ds.crs else 4326
                if epsg is None:
                    epsg = 4326
                t = ds.transform
                x0 = t.c + 0.5 * t.a - lon
                y1 = t.f + 0.5 * t.e - lat
                x1 = x0 + (nxdem - 1) * t.a
                y0 = y1 + (nydem - 1) * t.e
        except Exception as e:
            UI.lvprint(1, "   ERROR: in reading ", file_name, f"({e}) -> replaced with zero altitude.")
            nxdem = nydem = base_if_error
            if not info_only:
                alt_dem = numpy.zeros((base_if_error, base_if_error), dtype=numpy.float32)
            x0 = y0 = 0
            x1 = y1 = 1
            epsg = 4326
            nodata = -32768
    elif not has_gdal:"""
    src = src.replace("    elif not has_gdal:", fallback, 1)
    with open(dem_py, "w", encoding="utf-8") as f:
        f.write(src)
    print(f"Patched {dem_py} with native rasterio GeoTIFF DEM support.")


def parse_tiles(spec: str):
    out = []
    for item in spec.split(","):
        item = item.strip()
        if not item:
            continue
        m = re.match(r"^([+-]\d{2})([+-]\d{3})(?::(\d+))?$", item)
        if not m:
            raise ValueError(f"Invalid tile spec '{item}'. Use format '+33-119:17' or '+35-120:16'.")
        out.append((int(m.group(1)), int(m.group(2)), int(m.group(3) or 17)))
    return out


def link_and_register(xp12_dir: str, tile_dir: str, folder_name: str):
    custom_scenery = os.path.join(xp12_dir, "Custom Scenery")
    dst = os.path.join(custom_scenery, folder_name)
    if not os.path.exists(dst):
        if platform.system() == "Windows":
            subprocess.run(
                ["powershell", "-NoProfile", "-Command",
                 f'New-Item -ItemType Junction -Path "{dst}" -Target "{tile_dir}" | Out-Null'],
                check=True,
            )
        else:
            os.symlink(tile_dir, dst)
        print(f"  Linked {dst} -> {tile_dir}")

    ini = os.path.join(custom_scenery, "scenery_packs.ini")
    if os.path.isfile(ini):
        entry = f"SCENERY_PACK Custom Scenery/{folder_name}/"
        with open(ini, "r", encoding="utf-8") as f:
            lines = [ln.rstrip("\r\n") for ln in f]
        if not any(folder_name in ln for ln in lines):
            lines.append(entry)
            with open(ini, "w", encoding="utf-8", newline="\n") as f:
                f.write("\n".join(lines) + "\n")
            print(f"  Registered in scenery_packs.ini: {entry}")


def main():
    parser = argparse.ArgumentParser(description="Portable Ortho4XP 1.40 10m USGS Bare-Earth Batch Builder (Apache-2.0)")
    parser.add_argument("--ortho-dir", required=True, help="Path to your Ortho4XP 1.40 installation directory")
    parser.add_argument("--xp12-dir", required=True, help="Path to your X-Plane 12 installation directory")
    parser.add_argument("--tiles", required=True, help="Comma-separated tiles with optional :ZL, e.g. '+33-119:17,+35-120:16'")
    parser.add_argument("--provider", default="BI", help="Imagery provider code (default: BI)")
    parser.add_argument("--dem", default=USGS_10M_DEFAULT, help="Ortho4XP custom_dem source (default: USGS 1/3\" ~10m)")
    parser.add_argument("--curv-tol", type=float, default=1.2, help="Mesh curvature_tol (default: 1.2)")
    parser.add_argument("--limit-tris", type=float, default=4.0, help="Max triangles per tile in millions (default: 4.0)")
    parser.add_argument("--skip-existing", action="store_true", help="Skip tiles that already have a compiled DSF")
    parser.add_argument("--patch-rasterio", action="store_true", help="Patch O4_DEM_Utils.py to read USGS GeoTIFFs via rasterio")
    args = parser.parse_args()

    if args.patch_rasterio:
        patch_ortho4xp_rasterio(args.ortho_dir)

    tiles = parse_tiles(args.tiles)
    os.chdir(args.ortho_dir)
    sys.path.insert(0, os.path.join(args.ortho_dir, "src"))

    import O4_File_Names as FNAMES
    sys.path.append(FNAMES.Provider_dir)
    import O4_Imagery_Utils as IMG
    import O4_Vector_Map as VMAP
    import O4_Mesh_Utils as MESH
    import O4_Mask_Utils as MASK
    import O4_Tile_Utils as TILE
    import O4_Config_Utils as CFG

    IMG.initialize_extents_dict()
    IMG.initialize_color_filters_dict()
    IMG.initialize_providers_dict()
    IMG.initialize_combined_providers_dict()

    xp12_global = os.path.join(args.xp12_dir, "Global Scenery", "X-Plane 12 Global Scenery").replace("\\", "/")

    for lat, lon, zl in tiles:
        tag = f"{lat:+03d}{lon:+04d}"
        folder_name = f"zOrtho4XP_{tag}"
        tile_dir = os.path.join(FNAMES.Tile_dir, folder_name)
        dsf_path = os.path.join(tile_dir, "Earth nav data", FNAMES.round_latlon(lat, lon), f"{tag}.dsf")

        if args.skip_existing and os.path.isfile(dsf_path):
            print(f"[SKIP] {tag} already compiled.")
            link_and_register(args.xp12_dir, tile_dir, folder_name)
            continue

        print(f"\n[{datetime.now():%H:%M:%S}] === Building {tag} (ZL{zl}, {args.provider}, {args.dem}) ===", flush=True)
        t0 = time.time()
        try:
            tile = CFG.Tile(lat, lon, "")
            tile.default_website = args.provider
            tile.default_zl = zl
            tile.water_tech = "XP12"
            tile.imprint_masks_to_dds = True
            tile.distance_masks_too = True
            tile.use_decal_on_terrain = True
            tile.custom_dem = args.dem
            tile.custom_overlay_src = xp12_global
            tile.curvature_tol = args.curv_tol
            tile.apt_curv_tol = 0.3
            tile.coast_curv_tol = 0.5
            tile.limit_tris = args.limit_tris
            tile.apt_smoothing_pix = 8
            tile.cleaning_level = 1

            VMAP.build_poly_file(tile)
            MESH.build_mesh(tile)
            MASK.build_masks(tile)
            tile.write_to_config()
            TILE.build_tile(tile)

            # Audit & auto-heal any missing coastal DDS textures
            tex_dir = os.path.join(tile_dir, "textures")
            missing = set()
            for tp in glob.glob(os.path.join(tile_dir, "terrain", "*.ter")):
                txt = open(tp, "r", encoding="utf-8", errors="ignore").read()
                for m in re.finditer(r"BASE_TEX(?:_NOWRAP)?\s+\.\./textures/(\S+)", txt):
                    if not os.path.isfile(os.path.join(tex_dir, m.group(1))):
                        missing.add(m.group(1))
            for dds_name in sorted(missing):
                m = re.match(r"^(\d+)_(\d+)_([A-Za-z0-9]+?)(\d+)\.dds$", dds_name)
                if m:
                    til_y, til_x, prov, tzl = int(m.group(1)), int(m.group(2)), m.group(3), int(m.group(4))
                    MASK.needs_mask(tile, til_x, til_y, tzl, prov)
                    IMG.convert_texture(tile, til_x, til_y, tzl, prov, "dds")

            link_and_register(args.xp12_dir, tile_dir, folder_name)
            print(f"[DONE] {tag} built in {(time.time() - t0)/60:.1f} min.", flush=True)
        except Exception as exc:
            print(f"[FAIL] {tag}: {exc}")
            traceback.print_exc()


if __name__ == "__main__":
    main()
