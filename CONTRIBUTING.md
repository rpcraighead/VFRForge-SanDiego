# Contributing to VFRForge / San Diego VFR Landmarks (Apache-2.0)

Thank you for helping build a **crowdsourced, open-source VFR reality for X-Plane 12**!

Everything in this repository is licensed under the **Apache License, Version 2.0** (see [LICENSE](LICENSE) and [NOTICE](NOTICE)).

---

## 1. Clean-Room & Trademark Rules (Required for All PRs)

1. **No commercial scenery derivatives:** Never import, convert, upscale, or extract meshes, textures, or placement DSFs from commercial flight simulator add-ons.
2. **Permissible public data sources:**
   - **USGS 3DEP LiDAR** (public domain, AWS S3 `usgs-lidar-public` EPT / The National Map)
   - **USGS NAIP Aerial Imagery** (public domain) or user-local orthophoto sampling (color classification only—do not commit copyrighted imagery tiles)
   - **OpenStreetMap / Overture Maps** building footprints (attribute appropriately in `NOTICE`)
   - Original 3D models sculpted in **Blender** or generated cleanly from real-world architectural references in **Artcraft** / AI tools
3. **No third-party brand claims:** Use neutral, descriptive project naming (`VFRForge`, regional style names like `SoCal_Regional_Atlas`).

---

## 2. Two Ways to Contribute

### Track A — Generate a New City / Metro Area with `VFRForge`
Anyone with a PC can generate LiDAR-accurate, roof-color-matched LoD 2.2 buildings for their home airport or metro area:

```powershell
# 1. Create virtual environment
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install "laspy[lazrs]" numpy scipy shapely pyproj pillow requests

# 2. Fetch public USGS 3DEP LiDAR (1m DSM/DTM/nDSM) + OSM building footprints for any 4x4 km bbox
.\.venv\Scripts\python.exe tools/vfrforge_fetch.py --bbox 32.8484,-117.2500,32.8844,-117.2072 --ept-dataset CA_SanDiegoQL2_2014 --out-dir data/my_area

# 3. Build batched XP12 OBJ8 chunks + regional PBR atlas + compiled DSF overlay
.\.venv\Scripts\python.exe tools/vfrforge_build.py --bbox 32.8484,-117.2500,32.8844,-117.2072 --data-dir data/my_area --prefix MyArea
```

**What to commit in a City PR:**
- Your region config JSON (`regions/<region_name>.json` with bbox, EPT dataset, and landmark exclusions)
- Any new **Regional PBR Texture Atlas** (e.g., `PNW_Regional_Atlas`, `Northeast_Brick_Atlas`, `Desert_SW_Atlas`) created in Blender/Artcraft
- Compiled scenery release assets (or GitHub Release `.zip` for large tiles)

### Track B — Contribute a Hero VFR Landmark (Blender + Artcraft)
For iconic VFR reporting points (temples, stadiums, bridges, towers, piers, lighthouses):

1. **Extract exact real-world dimensions from public LiDAR:**
   ```powershell
   .\.venv\Scripts\python.exe tools/ept_client.py
   .\.venv\Scripts\python.exe tools/measure_temple_lidar.py
   ```
2. **Model & texture cleanly in Blender 4.2 LTS + Artcraft:**
   - Real-world scale in meters (`Z`-up in Blender; CW winding on XP12 OBJ8 export)
   - Triangle budget: **300–2,500 tris** (standard landmarks) / **1,000–12,000 tris** (major hero structures)
   - Extend a **4–8 m sunken foundation** below `Z = 0` for hillside/coastal landmarks
   - Single power-of-two PBR texture set per asset (`2048×2048` or `4096×4096`):
     - `Asset.dds` (BC1/BC3 Albedo)
     - `Asset_NML.png` (XP12 `NORMAL_METALNESS`: R/G = normal, B = metalness, A = glossiness)
     - `Asset_LIT.dds` (Photometric night lighting)
   - Add `ATTR_LOD` and XP12 `LIGHT_NAMED` aviation obstruction beacons (`obs_red_night` / `obs_strobe_day`) where appropriate
3. **Register in `landmarks.json` (or `vfrforge_build.py`)** with exact WGS84 `(lat, lon)`, heading, and tight exclusion radius so `VFRForge` automatically carves out the footprint from the automated building layer.
4. **Verify in Blender & X-Plane 12** (day + night render preview and `0 missing texture references` check).

---

## 3. Recommended Open-Source / Free Toolstack
- **Blender 4.2 LTS** + **XPlane2Blender**
- **ArtCraft Suite** (`ArtCraft`, `MaterialCraft`, `TextureCraft`) for PBR materials & concept staging
- **WorldEditor (WED)** & **DSFTool** / **nvcompress** for X-Plane 12 packaging
- **Python 3.11+** (`laspy[lazrs]`, `shapely`, `pyproj`, `scipy`, `numpy`, `pillow`)
