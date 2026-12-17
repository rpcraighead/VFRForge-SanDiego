# VFRForge — San Diego VFR Landmarks & Open-Source X-Plane 12 Scenery

[![Validate VFRForge Scenery Pack](https://github.com/rpcraighead/VFRForge-SanDiego/actions/workflows/validate_scenery.yml/badge.svg)](https://github.com/rpcraighead/VFRForge-SanDiego/actions/workflows/validate_scenery.yml)
[![License: Apache-2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)

Open-source, **X-Plane 12** FAA TAC VFR landmarks (**16 hero models**) and automated **USGS 3DEP 1m LiDAR LoD 2.2** building generator (**VFRForge**), built by a CFI / SAR pilot & cybersecurity/AI engineer for real-world VFR pilots and designed to pair cleanly with **Ortho4XP 1.40 (XP12 water)** and **simHeaven X-World America**.

- **AI Coding Agent Playbook (Antigravity / Claude Code / Codex):** [docs/AI_AGENT_PROMPTS.md](docs/AI_AGENT_PROMPTS.md)
- **X-Plane.org Community Launch Post:** [docs/XPLANE_ORG_FORUM_POST.md](docs/XPLANE_ORG_FORUM_POST.md)
- **Full Build Log & Video Script:** [docs/VIDEO_DEVLOG.md](docs/VIDEO_DEVLOG.md)
- **Contributor & Clean-Room Guidelines:** [CONTRIBUTING.md](CONTRIBUTING.md) | [LICENSE](LICENSE) | [NOTICE](NOTICE)

---

## Build pipeline and review

Public elevation data and building footprints feed a mesh-generation step; landmark assets and terrain tiles are then packaged separately for X-Plane. Validate texture references and object formats before testing the result in a clean simulator install. An automated format check is not a license review or a visual acceptance test.

Use AI tooling for implementation and repeatable checks. The maintainer should approve data sources and asset provenance, review the diff, and validate the scenery in the simulator before release. Record any third-party inputs and license obligations rather than treating generated assets as automatically clear for redistribution.

## Showcase (Blender 4.2 Cycles Renders — All 16 Hero Landmarks Included as `.blend` + XP12 OBJ8)

### 1. San Diego California Temple (I-5 / La Jolla Village Dr — 4K PBR, 3,982 tris)
Measured directly from 180,928 public-domain USGS 3DEP LiDAR points (`32.866389, -117.228694`, W→E `94.15°` True, 40.18 m tower spacing, East spire + gold Angel Moroni 61.9 m).

| Daytime (4K Marblecrete PBR) | Night Illumination (`_LIT` + Obstruction Lights) |
| :---: | :---: |
| ![San Diego Temple Day](docs/images/temple_blender_day.png) | ![San Diego Temple Night](docs/images/temple_blender_night.png) |

### 2. Snapdragon Stadium (Mission Valley — 4K PBR, 964 tris)
Replaces demolished Qualcomm Stadium with Gensler's open-air asymmetric SDSU bowl, 6 forward-leaning LED light masts, V-braced steel diagrid legs, dual diagonal videoboards, and standalone concourse pavilions.

| Daytime (4K PBR) | Game Night (`_LIT` + Floodlights) |
| :---: | :---: |
| ![Snapdragon Stadium Day](docs/images/snapdragon_blender_day.png) | ![Snapdragon Stadium Night](docs/images/snapdragon_blender_night.png) |

### 3. La Jolla, Mission Bay & North County Coastal Pack (5 Non-Overlapping Heroes)
**UCSD Geisel Library**, **Mt. Soledad Veterans Memorial Cross**, **Scripps Pier (330 m)**, **SeaWorld Skytower (320 ft)**, and **Del Mar Racetrack Grandstand**.

![San Diego 5-Pack Landmarks](docs/images/sd_vfr_5pack_blender.png)

### 4. Downtown, KSAN RWY 27 Approach & Coastal TAC Heroes (5 More Non-Overlapping Heroes)
**Balboa Park California Tower & Polychrome Dome** (directly under KSAN RWY 27 final), **Petco Park & Western Metal Supply Co.**, **San Diego Convention Center Sails Pavilion**, **Ocean Beach Pier (600 m T-Pier)**, and **Crystal Pier & Cape Cod Cottages**.

![San Diego Batch 2 TAC Heroes](docs/images/sd_vfr_batch2_blender.png)

### 5. Optional San Diego Bay Tour Pack (`SanDiego_VFR_BayTour_Optional` — 4 Iconic Bay Heroes)
For pilots **without** custom `KSAN` / `KNZY` airport sceneries: **USS Midway Museum (CV-41)**, **San Diego–Coronado Bridge (3.4 km curved 200 ft span)**, **Hotel del Coronado (1888)**, and **Old Point Loma Lighthouse (1855)**.

![San Diego Bay Tour Optional Heroes](docs/images/sd_vfr_baytour_blender.png)

### 6. Regional GA Airport Enhancement Proof-of-Concept: Ramona Airport (`KRNM`)
Built using **Prompt 5** ([docs/AI_AGENT_PROMPTS.md](docs/AI_AGENT_PROMPTS.md)), **3.37M USGS 3DEP LiDAR points**, FAA *"From the Flight Deck"* + *"Outside the Cockpit"* visual study, and **surgical 12/292 Gateway exclusions** (preserving 280/292 Gateway objects + all runways/taxiways + **AEP Overlays** intact!). Includes **11 custom hero buildings** on a shared 4K procedural PBR/NML/LIT atlas (Control Tower, CAL FIRE Air Attack Base twin signal-red Phos-Chek tanks, vertical bulk silo, forest-green loading canopy, Mix Plant, Ops HQ, Apparatus Hangar, Classic Rotors Museum, West Hangars, and South FBO) **plus a complete 4-aircraft clean-room static CAL FIRE Air Attack fleet** parked on exact Ramona ramp pads:
- **2× Grumman S-2T Turbo Trackers (`Tanker 70 / N427DF` & `Tanker 71 / N432DF`)** (`8,988` tris each, dedicated non-mirrored 4K PBR/NML/LIT atlases, Honeywell TPE331 nacelles, 5-blade props, NACA 63A wing, flush belly retardant bay) parked in Retardant Loading Pits 1 & 2.
- **1× Lockheed C-130H Hercules (`Tanker 122 / N462DF`)** (`11,236` tris, dedicated non-mirrored 4K PBR/NML/LIT atlas, NACA 64A318→64A412 wing with no external tanks, 4× Allison T56-A-15 nacelles, 4-blade Hamilton Standard 54H60 props, white Bear Flag sponsons, rear swept red/black/red chevrons) parked on the West Heavy Tanker Ramp (`33.041550, -116.917500`, `150°` True).
- **1× Rockwell OV-10A Bronco (`Air Attack 330 / N409DF`)** (`21,424` tris, 2K PBR albedo + normal/metalness/glossiness, transparent bulged greenhouse canopy with tandem cockpit interior, NACA 64A315 wing, Garrett T76 brow intakes, and trailing-arm landing gear) parked on its exact USGS NAIP ramp pad at KRNM (`33.040018, -116.911904`, `228°` True).

| Ramona Control Tower (Day 4K PBR) | CAL FIRE Air Attack Base & Classic Rotors (Day 4K PBR) |
| :---: | :---: |
| ![KRNM Control Tower Day](docs/images/krnm/01_day_control_tower_closeup.png) | ![KRNM CAL FIRE Base Day](docs/images/krnm/02_day_calfire_air_attack_base.png) |

| Ramona Control Tower (Night `_LIT`) | CAL FIRE Base & Classic Rotors (Night `_LIT`) |
| :---: | :---: |
| ![KRNM Control Tower Night](docs/images/krnm/07_night_control_tower_lit.png) | ![KRNM CAL FIRE Base Night](docs/images/krnm/08_night_calfire_and_museum_lit.png) |

| CAL FIRE S-2T Turbo Tracker (`Tanker 70 / N427DF`, 4K PBR) | CAL FIRE S-2T Rear 3/4 & Twin Pit Markings |
| :---: | :---: |
| ![CAL FIRE S-2T Tanker 70 Front](docs/images/krnm/10_calfire_s2t_70_front_3q.png) | ![CAL FIRE S-2T Tanker 70 Rear](docs/images/krnm/11_calfire_s2t_70_rear_3q.png) |

| CAL FIRE Lockheed C-130H Hercules (`Tanker 122 / N462DF`, 4K PBR) | CAL FIRE C-130H Upper Wing `CAL 122 FIRE` Livery |
| :---: | :---: |
| ![CAL FIRE C-130H Tanker 122 Front](docs/images/krnm/12_calfire_c130h_122_front_3q.png) | ![CAL FIRE C-130H Tanker 122 Upper Wing](docs/images/krnm/13_calfire_c130h_122_upper_wing.png) |

| Static CAL FIRE OV-10A Bronco (`Air Attack 330 / N409DF`, 2K PBR) |
| :---: |
| ![CAL FIRE OV-10A Bronco Air Attack 330](docs/images/krnm/09_calfire_ov10a_330_bronco.png) |

---

## Modular Three-Pack Architecture (`+32-118.dsf` & `+33-117.dsf`)

1. **`scenery_pack/KRNM_Ramona_Regional/` (AEP-Compatible GA Airport Hero Overlay — place ABOVE `*GLOBAL_AIRPORTS*` & `AEP Overlays`):**
   - **11 LiDAR-measured KRNM Hero Buildings + Full 4-Aircraft CAL FIRE Air Attack Fleet** (Control Tower, CAL FIRE Air Attack Base Phos-Chek tanks & canopy, `2× S-2T Turbo Trackers 70 & 71`, `C-130H Hercules Tanker 122`, `OV-10A Bronco Air Attack 330`, Classic Rotors Museum, FBOs, West Hangars) with surgical footprint-only exclusions leaving Gateway runways/taxiways/T-hangars and AEP pavement/taxisigns 100% intact.
2. **`scenery_pack/SanDiego_VFR_Landmarks/` (Core — Safe for Everyone):**
   - **12 Non-Overlapping Hero San Diego TAC Landmarks** (zero conflict with custom `KSAN` or `KNZY`).
   - **`VFRForge` 4×4 km LiDAR LoD 2.2 Slice (UTC / La Jolla / UCSD)** — **5,719 reconstructed buildings** clamped to **10 m USGS 3DEP** Ortho4XP terrain, batched into 16 × 1 km² draw-call chunks.
3. **`scenery_pack/SanDiego_VFR_BayTour_Optional/` (Optional Bay Tour — For Pilots Without Custom KSAN/KNZY):**
   - **USS Midway Museum (CV-41)**, **San Diego–Coronado Bridge**, **Hotel del Coronado**, and **Old Point Loma Lighthouse**.

---

## Quick Install (X-Plane 12)

1. Copy (or symlink/junction) `scenery_pack/SanDiego_VFR_Landmarks/` into `X-Plane 12/Custom Scenery/`.
2. *(Optional — if you do NOT own custom `KSAN` / `KNZY` scenery)* also copy `scenery_pack/SanDiego_VFR_BayTour_Optional/` into `X-Plane 12/Custom Scenery/`.
3. Place them in `Custom Scenery/scenery_packs.ini` **below** custom airports / `*GLOBAL_AIRPORTS*` and **above** `simHeaven_X-World_America-*` and `zOrtho4XP_*`:

```ini
SCENERY_PACK Custom Scenery/KNZY_Naval_Base_Coronado/
SCENERY_PACK Custom Scenery/KSAN_San_Diego_Int'l/
SCENERY_PACK *GLOBAL_AIRPORTS*
SCENERY_PACK Custom Scenery/SanDiego_VFR_Landmarks/
# Optional (enable if you don't use custom KSAN/KNZY bay landmarks):
# SCENERY_PACK Custom Scenery/SanDiego_VFR_BayTour_Optional/
SCENERY_PACK Custom Scenery/simHeaven_X-World_America-0-exclusions/
...
SCENERY_PACK Custom Scenery/zOrtho4XP_+32-118/
```

---

## Crowdsource Your Local Area with `VFRForge` + AI Coding Agents

**All it costs is a $20 AI coding subscription and drive space** — every tool and data source in the stack is 100% free and open (**USGS 3DEP 10 m bare-earth DEM + 1 m LiDAR**, **OpenStreetMap**, **Ortho4XP 1.40**, **Blender 4.2 LTS**, and **Apache-2.0 Python scripts**).

See **[docs/AI_AGENT_PROMPTS.md](docs/AI_AGENT_PROMPTS.md)** for copy-paste prompts for **Google Antigravity**, **Claude Code**, and **OpenAI Codex**, or run the portable CLI tools directly:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install "laspy[lazrs]" numpy scipy shapely pyproj pillow requests

# 1. (Optional) Batch-build 10m USGS bare-earth Ortho4XP 1.40 tiles (mixed ZL17 hubs + ZL16 connectors!)
python tools/ortho4xp_10m_batch.py --ortho-dir "E:\Ortho4XP" --xp12-dir "C:\X-Plane 12" --tiles "+33-119:17,+34-119:17,+35-120:16" --patch-rasterio --skip-existing

# 2. Fetch 1m USGS 3DEP LiDAR + OSM building footprints for ANY US city bbox
.\.venv\Scripts\python.exe tools/vfrforge_fetch.py --bbox 32.8484,-117.2500,32.8844,-117.2072 --ept-dataset CA_SanDiegoQL2_2014

# 3. Build regional PBR atlas, batched LoD 2.2 XP12 OBJ8 chunks, and compiled DSF (add --no-sd-heroes for other cities!)
.\.venv\Scripts\python.exe tools/vfrforge_build.py --bbox 32.8484,-117.2500,32.8844,-117.2072 --out-pack scenery_pack/MyCity_VFR_Landmarks --no-sd-heroes

# 4. Validate 0 missing textures, OBJ8 headers, and clean-room rules before opening a PR
.\.venv\Scripts\python.exe tools/validate_scenery.py
```

---

## Asset provenance and contribution policy

Contribute only materials you have the right to distribute. Document each non-original input, its license, attribution, and the output it was used to produce. Follow the project license for original contributions. Public-domain **USGS 3DEP LiDAR** and **OpenStreetMap** geographic footprints are used strictly as real-world dimensional references. **Never** extract, convert, trace, or copy assets from MSFS, Orbx, Google Earth/Maps 3D photogrammetry, Apple Maps, or any commercial scenery pack. Every PR is automatically checked by GitHub Actions CI ([tools/validate_scenery.py](tools/validate_scenery.py)).
