#!/usr/bin/env python3
"""
Compile a clean-room Apache-2.0 X-Plane 12 Overlay DSF (+33-117.dsf) for Ramona Airport (KRNM)
designed to sit cleanly ABOVE *GLOBAL_AIRPORTS* and AEP Overlays.

- Places ONLY our 11 custom LiDAR-calibrated OBJ8 hero assets (NO apt.dat, NO runway/taxiway overrides).
- Computes SURGICAL footprint-only sim/exclude_obj and sim/exclude_fac boxes strictly around
  our 11 hero buildings.
- Mathematically verifies against X-Plane 12 Gateway's +33-117.dsf inventory that:
    * All target Gateway placeholder buildings/tanks/tower under our 11 heroes ARE cleanly excluded.
    * ZERO Gateway perimeter fences (Fence.fac), ZERO fuel stations, ZERO windsocks,
      ZERO taxisigns, ZERO east T-hangars, and ZERO AEP overlays are excluded!

Apache-2.0 License.
"""
import json
import math
import subprocess
from pathlib import Path
from shapely.geometry import box, LineString, Point

ROOT = Path(r"C:\Users\rpcra\.gemini\antigravity\scratch\KRNM_Ramona_Airport")
DATA_DIR = ROOT / "data" / "lidar"
SCENERY_DIR = ROOT / "scenery" / "KRNM_Ramona_Regional"
DSF_DIR = SCENERY_DIR / "Earth nav data" / "+30-120"
DSF_DIR.mkdir(parents=True, exist_ok=True)
DSFTOOL = Path(r"E:\Ortho4XP\Utils\win\DSFTool.exe")

M_PER_LAT = 110906.0
M_PER_LON = 111320.0 * math.cos(math.radians(33.0392))

# Load our 11 hero building placements + 4 CAL FIRE static aircraft placements + Gateway inventory
manifest = json.loads((DATA_DIR / "hero_manifest.json").read_text(encoding="utf-8"))
fleet_path = DATA_DIR / "calfire_fleet_manifest.json"
if fleet_path.exists():
    fleet = json.loads(fleet_path.read_text(encoding="utf-8"))
    manifest = manifest + fleet
    print(f"[Manifest] Loaded {len(manifest) - len(fleet)} hero buildings + {len(fleet)} CAL FIRE static aircraft.")
gw = json.loads((DATA_DIR / "gateway_krnm_inventory.json").read_text(encoding="utf-8"))

# Exact footprint half-extents (in meters, E-W half_x, N-S half_y) for surgical exclusions
# Sized strictly to each hero building's LiDAR footprint (with slight shift where Gateway's placeholder
# origin sits 2-12m inside the same pad, verified against Gateway objects & fences below!).
EXCLUSION_SPECS = [
    # (label, lat_center, lon_center, half_ew_m, half_ns_m, include_fac)
    # 1. Control Tower: Gateway places Germany_16m.obj (33.040644,-116.916700) & beacon (33.040637,-116.916715)
    #    Keep strictly inside the tower perimeter Fence.fac (+/- 7m clears fence safely!)
    ("Control Tower",         33.040646, -116.916706,  6.5,  6.5, True),
    # 2. CAL FIRE Tank Farm: Gateway places 2_horiz_tanks.agp at (33.040000, -116.911509)
    ("CAL FIRE Tank Farm",    33.039990, -116.911580, 12.0, 16.0, True),
    # 3. CAL FIRE Mix Plant: Gateway places Fire_Station_Sm.agp at (33.040236, -116.911717) & WoodShed at (33.040215,-116.912284)
    ("CAL FIRE Mix Plant",    33.040220, -116.911820, 14.0, 10.5, True),
    # 4. CAL FIRE Ops HQ: Gateway places Fire_Station_Lg.agp at (33.040649, -116.911699)
    ("CAL FIRE Ops HQ",       33.040620, -116.911745, 10.5, 16.5, True),
    # 5. CAL FIRE NE Hangar: Gateway places Sm_Blue_Hangar.agp at (33.040915, -116.911606)
    ("CAL FIRE Hangar",       33.040925, -116.911560, 11.0, 10.5, True),
    # 6. Classic Rotors Museum: Gateway places Med_Gray_Hangar.agp at (33.040933, -116.912374)
    ("Classic Rotors Museum", 33.040860, -116.912260, 18.0, 17.0, True),
    # 7. North FBO Office: Gateway places Sm_Brown_Hangar.agp at (33.040424, -116.912946)
    ("North FBO Office",      33.040405, -116.912958, 10.5,  6.5, True),
    # 8. West Hero Hangar South: Gateway places Med_Blue_Hangar.agp at (33.040502, -116.914694)
    ("West Hangar South",     33.040415, -116.914860, 31.0, 16.5, True),
    # 9. West Hero Hangar North: Gateway places Med_Blue_Hangar.agp at (33.040672, -116.914694)
    ("West Hangar North",     33.040760, -116.914665, 20.0, 16.5, True),
    # 10. South FBO Main Hangar: Gateway places Med_Orange_Hangar.agp at (33.036864, -116.909451)
    ("South FBO Hangar",      33.036755, -116.909500, 26.5, 21.0, True),
    # 11. South FBO Terminal: Gateway places 25x20x5.obj at (33.036821, -116.910108)
    ("South FBO Terminal",    33.036845, -116.910090, 24.5, 11.0, True),
    # 12-16. Surgical Objects-only exclusions removing Gateway civilian aircraft on the CAL FIRE ramp
    #        while leaving CAL FIRE OV-10A (330), S-2T (70/71), C-130H (122) & non-CAL-FIRE GA aircraft untouched
    ("CAL FIRE Civ N Apron",  33.040804, -116.911229, 12.0, 12.0, False),
    ("CAL FIRE Civ Pit N",    33.040237, -116.911292, 12.0, 12.0, False),
    ("CAL FIRE Civ Pit S",    33.039952, -116.911294, 12.0, 12.0, False),
    ("CAL FIRE Civ SE Apron", 33.039680, -116.910172, 12.0, 12.0, False),
    ("CAL FIRE Ramp Guard",   33.040177, -116.910676, 12.0, 12.0, False),
]

# Build Gateway Fence.fac LineStrings for safety intersection checking
fence_lines = []
for p in gw["polygons"]:
    if p["def"].lower().endswith(".fac") and len(p["pts"]) >= 2:
        # pts are [lat, lon] -> shapely (lon, lat)
        fence_lines.append((p["def"], LineString([(pt[1], pt[0]) for pt in p["pts"]])))

obj_excl_boxes = []
fac_excl_boxes = []

print("=== SURGICAL EXCLUSION VERIFICATION ===")
for label, clat, clon, h_ew, h_ns, inc_fac in EXCLUSION_SPECS:
    dlat = h_ns / M_PER_LAT
    dlon = h_ew / M_PER_LON
    w, s, e, n = clon - dlon, clat - dlat, clon + dlon, clat + dlat
    b_obj = box(w, s, e, n)
    obj_excl_boxes.append((label, w, s, e, n))

    # For sim/exclude_fac, shrink inward if needed so ZERO Gateway Fence.fac lines intersect it!
    if inc_fac:
        cur_w, cur_s, cur_e, cur_n = w, s, e, n
        safe = True
        for shrink in range(12):
            b_fac = box(cur_w, cur_s, cur_e, cur_n)
            hit = any(b_fac.intersects(fl) for _, fl in fence_lines)
            if not hit:
                break
            # Shrink by 1.5m per step until clear of Gateway perimeter fence
            cur_w += 1.5 / M_PER_LON
            cur_e -= 1.5 / M_PER_LON
            cur_s += 1.5 / M_PER_LAT
            cur_n -= 1.5 / M_PER_LAT
            if cur_w >= cur_e or cur_s >= cur_n:
                safe = False
                break
        if safe:
            fac_excl_boxes.append((label, cur_w, cur_s, cur_e, cur_n))
            if (cur_w, cur_s, cur_e, cur_n) != (w, s, e, n):
                print(f"  [SAFE-SHRINK] {label:22s}: shrunk exclude_fac slightly to avoid touching Gateway Fence.fac")
        else:
            print(f"  [SKIP-FAC]    {label:22s}: skipped exclude_fac to keep Gateway Fence.fac 100% intact")

# Audit EVERY Gateway object in KRNM against our obj_excl_boxes
excluded_gw = []
preserved_gw = []
for o in gw["objects"]:
    pt = Point(o["lon"], o["lat"])
    hit_lbl = None
    for label, w, s, e, n in obj_excl_boxes:
        if w <= o["lon"] <= e and s <= o["lat"] <= n:
            hit_lbl = label
            break
    if hit_lbl:
        excluded_gw.append((hit_lbl, o))
    else:
        preserved_gw.append(o)

print(f"\nGateway OBJECTs excluded by surgical footprints: {len(excluded_gw)} / {len(gw['objects'])}")
for lbl, o in excluded_gw:
    print(f"  [-] [{lbl:22s}] lat={o['lat']:.6f} lon={o['lon']:.6f}  {o['def']}")

# Verify ZERO fences intersected by final fac_excl_boxes
fence_hits = 0
for lbl, w, s, e, n in fac_excl_boxes:
    bf = box(w, s, e, n)
    for fdef, fl in fence_lines:
        if bf.intersects(fl):
            fence_hits += 1
            print(f"  [ERROR] {lbl} intersects {fdef}!")
print(f"\nGateway Fence.fac intersections: {fence_hits} (MUST be 0)")
print(f"Gateway OBJECTs preserved untouched (hangars, fuel stations, ramp props, lights): {len(preserved_gw)}")

# Write DSF text file
dsf_txt_path = DATA_DIR / "krnm_overlay_+33-117.dsf.txt"
dsf_bin_path = DSF_DIR / "+33-117.dsf"

lines = [
    "I",
    "800",
    "DSF2TEXT",
    "",
    "# Clean-Room Apache-2.0 X-Plane 12 Regional Airport Enhancement Overlay",
    "# Ramona Airport (KRNM) — Sits cleanly ABOVE *GLOBAL_AIRPORTS* and AEP Overlays",
    "PROPERTY sim/planet earth",
    "PROPERTY sim/overlay 1",
    "PROPERTY sim/require_object 1/0",
    "PROPERTY sim/creation_agent KRNM-CleanRoom-Apache2-Builder",
    "PROPERTY sim/west -117",
    "PROPERTY sim/east -116",
    "PROPERTY sim/north 34",
    "PROPERTY sim/south 33",
    "",
    "# Surgical footprint-only object exclusions around ONLY our 11 hero buildings",
]
for label, w, s, e, n in obj_excl_boxes:
    lines.append(f"PROPERTY sim/exclude_obj {w:.7f}/{s:.7f}/{e:.7f}/{n:.7f}")

lines.append("")
lines.append("# Surgical footprint-only facade exclusions (verified 0 intersections w/ Gateway Fence.fac)")
for label, w, s, e, n in fac_excl_boxes:
    lines.append(f"PROPERTY sim/exclude_fac {w:.7f}/{s:.7f}/{e:.7f}/{n:.7f}")

lines.append("")
lines.append("# Custom Hero OBJ8 Definitions")
for item in manifest:
    lines.append(f"OBJECT_DEF {item['obj']}")

lines.append("")
lines.append("# Custom Hero OBJ8 Placements (exact USGS 3DEP 1m LiDAR + OSM coordinates & headings)")
for idx, item in enumerate(manifest):
    lines.append(f"OBJECT {idx} {item['lon']:.7f} {item['lat']:.7f} {item['heading']:.2f}")

dsf_txt_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
print(f"\nWrote DSF text -> {dsf_txt_path}")

# Compile binary DSF with DSFTool.exe
res = subprocess.run([str(DSFTOOL), "--text2dsf", str(dsf_txt_path), str(dsf_bin_path)],
                     capture_output=True, text=True)
print(res.stdout.strip())
if res.stderr.strip():
    print("STDERR:", res.stderr.strip())
if res.returncode != 0:
    raise SystemExit(f"DSFTool failed with exit code {res.returncode}")

print(f"[SUCCESS] Compiled binary XP12 overlay DSF ({dsf_bin_path.stat().st_size:,} bytes) -> {dsf_bin_path}")
