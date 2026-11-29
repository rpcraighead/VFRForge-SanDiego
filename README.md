# VFRForge — San Diego VFR Landmarks & Open-Source X-Plane 12 Scenery

Open-source, clean-room **X-Plane 12** VFR landmarks and automated **USGS 3DEP LiDAR LoD 2.2** building pre-processor (**VFRForge**), built for real-world VFR pilots and designed to pair cleanly with **Ortho4XP 1.40 (XP12 water)** and **simHeaven X-World America**.

Licensed under the **Apache License, Version 2.0** (see [LICENSE](LICENSE), [NOTICE](NOTICE), and [CONTRIBUTING.md](CONTRIBUTING.md)).

---

## Showcase (Blender 4.2 Cycles Renders)

### San Diego California Temple (I-5 / La Jolla Village Dr — 4K PBR, 3,982 tris)
Measured directly from 180,928 public-domain USGS 3DEP LiDAR points (`32.866389, -117.228694`, W→E `94.15°` True, 40.18 m tower spacing, East spire + gold Angel Moroni 61.9 m).

| Daytime (4K Marblecrete PBR) | Night Illumination (`_LIT` + Obstruction Lights) |
| :---: | :---: |
| ![San Diego Temple Day](docs/images/temple_blender_day.png) | ![San Diego Temple Night](docs/images/temple_blender_night.png) |

### Snapdragon Stadium (Mission Valley — 4K PBR, 964 tris)
Replaces demolished Qualcomm Stadium with Gensler's open-air asymmetric SDSU bowl, 6 forward-leaning LED light masts, V-braced steel diagrid legs, dual diagonal videoboards, and standalone concourse pavilions.

| Daytime (4K PBR) | Game Night (`_LIT` + Floodlights) |
| :---: | :---: |
| ![Snapdragon Stadium Day](docs/images/snapdragon_blender_day.png) | ![Snapdragon Stadium Night](docs/images/snapdragon_blender_night.png) |

### La Jolla, Mission Bay & North County VFR Pack (5 Non-Overlapping Heroes)
Includes **UCSD Geisel Library**, **Mt. Soledad Veterans Memorial Cross**, **Scripps Pier (330 m)**, **SeaWorld Skytower (320 ft)**, and **Del Mar Racetrack Grandstand** *(leaves Hotel del Coronado & Point Loma Lighthouse untouched for custom `KSAN` packs)*.

![San Diego 5-Pack Landmarks](docs/images/sd_vfr_5pack_blender.png)

---

## What's Included in `+32-118.dsf`

1. **7 Hero San Diego VFR Landmarks** — Native X-Plane 12 OBJ8 + PBR (`_NML` normal/metalness/roughness) + `_LIT` night maps + aviation obstruction lights, plus ready-to-edit **Blender 4.2 LTS** `.blend` & Wavefront `.obj` sources in `blender_src/`.
2. **`VFRForge` 4×4 km LiDAR LoD 2.2 Slice (UTC / La Jolla / UCSD)** — **5,719 reconstructed buildings** (3,827 pitched hipped-roof SoCal homes + 1,892 parapet/HVAC commercial towers) driven by 1.0 m USGS 3DEP LiDAR heights, ortho roof-color matching (terracotta Spanish tile, shingle, white TPO, gravel, solar), baked eave/ground AO, exact Ortho4XP mesh clamping, batched into 16 × 1 km² draw-call chunks.

---

## Quick Install (X-Plane 12)

1. Copy (or symlink/junction) `scenery_pack/SanDiego_VFR_Landmarks/` into `X-Plane 12/Custom Scenery/SanDiego_VFR_Landmarks/`.
2. Place it in `Custom Scenery/scenery_packs.ini` **below** custom airports / `*GLOBAL_AIRPORTS*` and **above** `simHeaven_X-World_America-*` and `zOrtho4XP_*`:

```ini
SCENERY_PACK Custom Scenery/KNZY_Naval_Base_Coronado/
SCENERY_PACK Custom Scenery/KSAN_San_Diego_Int'l/
SCENERY_PACK Custom Scenery/KSEE/
SCENERY_PACK *GLOBAL_AIRPORTS*
SCENERY_PACK Custom Scenery/SanDiego_VFR_Landmarks/
SCENERY_PACK Custom Scenery/simHeaven_X-World_America-0-exclusions/
...
SCENERY_PACK Custom Scenery/zOrtho4XP_+32-118/
```

---

## Run `VFRForge` on Your Own City (Crowdsourced Reality)

See [CONTRIBUTING.md](CONTRIBUTING.md) for the complete guide to running `VFRForge` on any US metro area with public USGS 3DEP LiDAR or submitting a Blender/Artcraft hero landmark PR:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install "laspy[lazrs]" numpy scipy shapely pyproj pillow requests

# Fetch 1m USGS 3DEP LiDAR + OSM building footprints for any 4x4 km bbox
.\.venv\Scripts\python.exe tools/vfrforge_fetch.py --bbox 32.8484,-117.2500,32.8844,-117.2072 --ept-dataset CA_SanDiegoQL2_2014

# Build regional PBR atlas, batched LoD 2.2 XP12 OBJ8 chunks, and compiled DSF
.\.venv\Scripts\python.exe tools/vfrforge_build.py
```

---

## Clean-Room & Licensing

All models, textures, and code are original works licensed under **Apache-2.0**. Public-domain **USGS 3DEP LiDAR** and **OpenStreetMap** geographic data are used strictly as real-world dimensional references. No commercial flight simulator meshes or textures are included or used as derivative sources.
