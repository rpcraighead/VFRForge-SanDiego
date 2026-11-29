# VFRForge San Diego — Full Session Engineering Devlog & Video Production Script

**Creator:** Ron Craighead (`@rpcraighead`) — Cybersecurity & AI Professional (9–5), Certified Flight Instructor (CFI), Search & Rescue Pilot (San Diego & LA Basin), and Flight Sim Enthusiast  
**Repository:** https://github.com/rpcraighead/VFRForge-SanDiego  
**License:** Apache-2.0 (100% Clean-Room, Open-Source)

---

## Part 1 — Chronological Build Log (What We Actually Built in One Session)

### Act 1: Diagnosing the X-Plane 12 VFR Pain Point
1. **Desktop Sim Workflow Fix:** Repaired the Windows 11 taskbar shortcut (`Launch C172 Sim.lnk`) for the custom Arduino C172 hardware panel so launching the sim is one click from the taskbar.
2. **Diagnosed a Missing Ortho4XP Texture Crash:** Tracked down an X-Plane 12 startup crash in `zOrtho4XP_+32-118` to one missing water-masked DDS tile (`53072_22896_BI17.dds`). Regenerated it cleanly (22.3 MB BC3/DXT5 with XP12 water alpha mask) using Ortho4XP's own `MASK.needs_mask()` + `IMG.convert_texture()` pipeline and audited all **2,815 `.ter` files across 4 tiles → 0 missing textures**.
3. **Reclaimed ~160 GB of Disk Space:** Audited `C:\X-Plane 12\Custom Scenery\scenery_packs.ini`, backed it up, disabled redundant legacy commercial SoCal orthos/overlays, and paired **Ortho4XP 1.40 (XP12 water)** + **simHeaven X-World America** cleanly.
4. **The Realization:** Flying VFR out of San Diego (training students & SAR routes across San Diego and the LA Basin), generic autogen and outdated legacy scenery broke real-world sight pictures:
   - Demolished **Qualcomm Stadium** was still sitting in Mission Valley instead of **Snapdragon Stadium**.
   - Iconic **FAA TAC VFR reporting points** (San Diego California Temple along I-5, Mt. Soledad Cross, UCSD Geisel Library, Scripps Pier, SeaWorld Skytower, Del Mar Racetrack, Balboa Park California Tower, Petco Park, Convention Center Sails, Ocean Beach Pier, Crystal Pier) were missing or flat footprints.
   - Generic OSM autogen roofs didn't match Southern California's terracotta tile, dark shingle, white TPO, or exact LiDAR heights.

### Act 2: Building `VFRForge` — Clean-Room USGS 3DEP LiDAR LoD 2.2 Engine
5. **Streaming Public-Domain 1m LiDAR Directly from AWS S3:** Bypassed USGS `rockyweb` HTTP 429 throttling by querying the public AWS Open Data EPT bucket (`s3-us-west-2.amazonaws.com/usgs-lidar-public/CA_SanDiegoQL2_2014/`).
   - Streamed **6.54 million LiDAR points** over a **4×4 km UTC / La Jolla / UCSD slice** in **4.7 seconds** and rasterized 1.0 m DSM/DTM/nDSM grids (max measured building height: 82.0 m).
   - Discovered a crucial real-world data detail: the 2024 LiDAR survey caught temporary renovation scaffolding on the San Diego California Temple, whereas `CA_SanDiegoQL2_2014` captured the clean, un-scaffolded spires!
6. **Automated LoD 2.2 Reconstruction (`tools/vfrforge_build.py`):**
   - Fetched **5,866 OSM building footprints** (split into 2×2 km Overpass quadrants with mirror fallback to avoid 502 timeouts).
   - Sampled actual **Ortho4XP roof pixel colors** over every footprint to classify **terracotta Spanish tile (1,314)**, **dark shingle (2,679)**, **gray gravel (919)**, **white TPO (549)**, **brown tile (197)**, and **rooftop solar arrays (61)** (after tuning out false blue-shadow triggers!).
   - Reconstructed **5,719 buildings** (**3,827 pitched hipped-roof SoCal homes** + **1,892 flat parapet/HVAC commercial towers**) clamped millimeter-flush to `Data+32-118.mesh` with 4.5 m sunken terrain skirts.
   - Batched everything into **16 × 1 km² X-Plane 12 OBJ8 chunks** (272,119 tris total) with tight object/facade exclusions that keep simHeaven X-World 3D trees and roads untouched.

### Act 3: LiDAR-Measured & Photo-Researched Hero VFR Landmarks (12 Total!)
7. **San Diego California Temple (4K PBR, 3,982 tris):**
   - Measured directly from **180,928 public USGS 3DEP LiDAR points**: exact center (`32.866389, -117.228694`), W→E azimuth `94.15°` True, 40.18 m tower spacing, 61.92 m East spire + gold Angel Moroni, 56.43 m West spire, and all 8 inner/outer spirelets.
   - Caught an XP12 OBJ8 winding bug early by verifying against X-Plane 12's native `gateKeep_01.obj` (XP12 OBJ8 uses **CW triangle winding** with outward normals; Blender Wavefront `.obj` uses **CCW**).
   - Iterative photo-research pass upgraded the Temple to its real windowless precast marblecrete lower plinth, 3D upper colonnade fins, stained-glass lancets, and 4K `_NML` + `_LIT` maps.
8. **Snapdragon Stadium (4K PBR, 964 tris):**
   - Replaced demolished Qualcomm Stadium in Mission Valley with an exclusion zone + photo-researched rebuild of Gensler's open-air asymmetric SDSU bowl, 6 forward-leaning LED light masts, V-braced diagrid steel legs, dual diagonal videoboards, and perimeter concourse pavilions.
9. **La Jolla / Mission Bay / North County 5-Pack:**
   - Built **UCSD Geisel Library**, **Mt. Soledad Veterans Memorial Cross**, **Scripps Pier (330 m)**, **SeaWorld Skytower (320 ft)**, and **Del Mar Racetrack Grandstand** on a shared 2K PBR/NML/LIT atlas.
   - Intentionally **skipped Hotel del Coronado & Old Point Loma Lighthouse** (and removed their exclusions) so existing `KSAN_San_Diego_Int'l` custom scenery stays completely untouched!
10. **Downtown / KSAN RWY 27 Approach & Coastal TAC Batch 2 (5 More Heroes!):**
    - Built **Balboa Park California Tower & Polychrome Dome** (60 m, directly under KSAN RWY 27 final!), **Petco Park + red-brick Western Metal Supply Co. building**, **San Diego Convention Center Sails Pavilion** (5 soaring tensile sails), **Ocean Beach Pier** (600 m T-shaped concrete pier on KSAN RWY 27 departure), and **Crystal Pier** (266 m Pacific Beach pier lined with white & blue Cape Cod cottages) on a second shared 2K PBR/NML/LIT atlas.
11. **Optional San Diego Bay Tour Pack (`SanDiego_VFR_BayTour_Optional` — 4 Iconic Bay Heroes for Users Without Custom `KSAN`/`KNZY`!):**
    - Built **USS Midway Museum (CV-41)** (296 m angled-deck carrier at Navy Pier with parked naval jets & `"41"` island), **San Diego–Coronado Bridge** (3.4 km curved 200 ft sky-blue steel bay span on twin concrete portal towers), **Hotel del Coronado** (1888 Queen Anne Victorian crimson-turret resort), and **Old Point Loma Lighthouse** (1855 Cabrillo crest cottage & Fresnel cupola) into their own modular DSF pack so pilots without custom `KSAN`/`KNZY` get all **16 hero landmarks** while pilots with custom `KSAN`/`KNZY` stay 100% overlap-free!
    - Grand total across both modular packs: **32 X-Plane 12 OBJ8s** (**16 Hero TAC/Bay Landmarks + 16 VFRForge 1×1 km chunks**), **0 missing textures**.

### Act 4: Blender 4.2 Cycles Showcase, Clean-Room Open-Source Release & GitHub CI
11. **Installed Portable Blender 4.2.23 LTS** (`C:\Users\rpcra\Tools\Blender4.2`) + created a one-click Desktop showcase shortcut (`SanDiego_Showcase.blend` displaying all 12 landmarks side-by-side) and `tools/Install_Creator_Suite.bat` (FreeCAD, KiCad, OBS Studio, ArtCraft Suite).
12. **Dialed In AgX Cycles Daylight Exposure:** Fixed initial Nishita sky overexposure (`Strength=0.22`, `exposure=-1.75`, `ozone_density=2.0`) and rendered daytime + nighttime Cycles beauty shots for `README.md` and the forum showcase.
13. **Open-Sourced Clean-Room Repo on GitHub (`Apache-2.0`):**
    - Generalized the pipeline into **`VFRForge`** with **0 third-party trademark references**.
    - Authenticated via GitHub's official OAuth Device Flow (`gh auth login`), published **`https://github.com/rpcraighead/VFRForge-SanDiego`**, added discovery topics, wrote `tools/validate_scenery.py` + `tools/ortho4xp_10m_batch.py`, wrote the AI Agent Prompt Playbook (`docs/AI_AGENT_PROMPTS.md`), and drafted the X-Plane.org community launch post (`docs/XPLANE_ORG_FORUM_POST.md`).

### Act 5: 10 m USGS Terrain Mesh Upgrade, AEP + X-World Pro & KRNM Regional Airport Proof-of-Concept
14. **Upgraded `+32-118` Terrain Mesh from 90 m SRTM → 10 m USGS 3DEP Bare-Earth DEM:**
    - Installed `rasterio` + patched Ortho4XP's `O4_DEM_Utils.py` for zero-hassle Windows GeoTIFF DEM support, wired `X-Plane 12 Global Scenery` seasonal/sound rasters, and rebuilt `+32-118` (**3.90M tris**, jumping from **4,523 → 43,184** vertices on KSAN RWY 27 approach and **7,346 → 130,224** vertices in UTC/La Jolla!) and re-clamped all 5,719 `VFRForge` buildings flush to the 10 m mesh.
    - Queued automated headless 10 m USGS Ortho4XP batch builders across the **LA Basin**, **Imperial County**, **Central Coast (Santa Barbara / SLO / Paso Robles)**, **Central Valley (Bakersfield / Fresno)**, **Monterey / Half Moon Bay / Bay Area**, **Sacramento**, and the full **4-tile Lake Tahoe / Truckee / Reno ZL17 block**.
15. **Regional GA Airport Enhancement Proof-of-Concept — Ramona Airport (`KRNM`):**
    - Tested **Prompt 5** live in the **Google Antigravity 2.0 App** using `/browser` on **FAA *"From the Flight Deck"*** + ***"Outside the Cockpit"*** + **3.37M USGS LiDAR points** (`CA_SanDiego_2015_C17_1`).
    - Produced **11 custom 4K PBR hero buildings** (Control Tower, CAL FIRE Air Attack Base twin signal-red Phos-Chek tanks, vertical bulk silo, forest-green loading canopy, Mix Plant, Ops HQ, Classic Rotors Museum, West Hangars, South FBO) with **surgical 12/292 Gateway exclusions** keeping Gateway runways/taxiways/T-hangars and **AEP Overlays** 100% untouched!

---

## Part 2 — Suggested YouTube / Devlog Video Structure (~8–12 Min)

### Beat 1: The Hook (0:00 – 1:15)
- **Visual:** Split-screen or quick cut in X-Plane 12 flying a C172 at 1,500 ft AGL over San Diego — show legacy flat/outdated scenery vs. our **4K PBR San Diego Temple**, **Snapdragon Stadium**, **Balboa Park California Tower on KSAN RWY 27 final**, and **5,719 LiDAR-extruded UTC/La Jolla buildings** sitting flush on Ortho4XP 1.40.
- **Voiceover:** Introduce yourself (Cybersecurity & AI pro 9–5, CFI & SAR pilot flying San Diego and the LA Basin the rest of the time). Explain why X-Plane 12's flight dynamics are unbeatable for student training and SAR visual navigation — and why crowdsourcing an **open-source, clean-room LiDAR + TAC VFR landmark ecosystem** can close the VFR scenery gap forever.

### Beat 2: Why VFR TAC Landmarks Matter to Real Pilots (1:15 – 2:45)
- **Visual:** Overlay an **FAA San Diego Terminal Area Chart (TAC)** highlighting real visual reporting points: *Mt. Soledad, Scripps Pier, SeaWorld, Crystal Pier, Ocean Beach Pier, Del Mar Racetrack, Balboa Park, Petco Park, Convention Center, Snapdragon Stadium, Temple along I-5*.
- **Voiceover:** Talk about teaching student pilots and running SAR visual orientation — when your sim shows a demolished stadium or generic flat boxes instead of the landmarks printed on the TAC, real-world chair-flying breaks down.

### Beat 3: Inside `VFRForge` — 6.5 Million LiDAR Points in 4.7 Seconds (2:45 – 5:00)
- **Visual:** Screen-record terminal running `vfrforge_fetch.py` + `vfrforge_build.py`, show the **Temple LiDAR profile**, the **4×4 km roof-color classification map**, and explain the pipeline:
  1. Public-domain **USGS 3DEP 1m LiDAR** from AWS Open Data
  2. **OpenStreetMap** building footprints
  3. **Ortho4XP** roof color sampling (terracotta vs. shingle vs. TPO vs. solar) + exact `.mesh` elevation clamping
  4. 16 batched `1×1 km` draw-call chunks so framerates stay silky smooth

### Beat 4: Human Pilot + AI Agent Loop (5:00 – 7:30)
- **Visual:** Show **Blender 4.2 Cycles** renders + orbiting all 12 landmarks in `SanDiego_Showcase.blend`. Show the real before/after catch: how reviewing the first render caught the wrong stadium canopy and lower-plinth Temple windows, and how telling the AI agent (Google Antigravity / Claude Code / Codex) fixed both in minutes using Wikimedia reference research and 180,928 LiDAR points.
- **Emphasize Ethics & Clean-Room IP:** Explicitly state on camera: **0% ripped assets, 0% payware copying, 0% Google 3D photogrammetry** — 100% public-domain USGS LiDAR, OSM, and original Apache-2.0 procedural/Blender meshes verified by automated GitHub Actions CI.

### Beat 5: Live X-Plane 12 VFR Flight Showcase (7:30 – 9:30)
- **OBS Studio B-Roll Flight Plan (C172, Clear/Few Clouds, Golden Hour 16:30 local + Dusk/Night pass):**
  1. **UTC / I-5 Corridor (`32.8664, -117.2287`, 1,500 ft MSL, heading 180°):** Pass abeam the **San Diego California Temple** and **UCSD Geisel Library**, sweeping over the 5,719-building `VFRForge` LiDAR slice.
  2. **La Jolla Coast (`32.8669, -117.2540` → `32.8398, -117.2447`):** Fly past **Scripps Pier**, climb past **Mt. Soledad Cross**, then south past **Crystal Pier** and **SeaWorld Skytower**.
  3. **Mission Valley (`32.7845, -117.1229`, 1,200 ft MSL):** Orbit **Snapdragon Stadium** (day + game-night `_LIT` pass!).
  4. **KSAN Runway 27 Final Approach (`32.7315, -117.1523` → `32.7073, -117.1566` → `32.7495, -117.2546`):** Fly right over **Balboa Park's California Tower & polychrome dome**, glance left at **Petco Park** (Western Metal brick building!) and the **Convention Center Sails**, then depart RWY 27 over the **600 m T-shaped Ocean Beach Pier**!
  5. **North County Coastal Route (`32.9765, -117.2623`):** Fly abeam **Del Mar Racetrack Grandstand**.

### Beat 6: The Call to Action (9:30 – 10:30)
- **Visual:** Show `https://github.com/rpcraighead/VFRForge-SanDiego`, `docs/AI_AGENT_PROMPTS.md`, and the X-Plane.org forum thread.
- **Voiceover:** Challenge X-Plane 12 pilots and devs worldwide: *"You know your local airport and TAC better than any giant corporation ever will. Grab the repo, point Antigravity, Claude Code, or Codex at your home airport's USGS LiDAR and TAC checkpoints, keep it 100% clean-room Apache-2.0, and submit a PR. Let's crowdsource real-world VFR scenery for X-Plane 12 together!"*

---

## Part 3 — OBS Studio Quick Capture Checklist
- **Canvas / Output:** `2560×1440` or `1920×1080` at **60 fps** (NVENC H.264/HEVC, CQP 18 for crisp recording before editing).
- **X-Plane 12 Settings:** Pair `SanDiego_VFR_Landmarks` above `simHeaven_X-World_America-*` and `zOrtho4XP_+32-118`, toggle `Shift+4` / `Shift+8` external/chase views for hero orbits, and capture both **late afternoon (16:45 local)** and **civil twilight (19:30 local)** to showcase the `_LIT` night illumination and aviation obstruction lights.
- **Blender B-Roll:** Double-click **`Blender - San Diego Showcase`** on Desktop → press `Numpad 0` → `Z` → **Material Preview** (or Rendered) and slowly middle-mouse orbit the 12-landmark gallery!
