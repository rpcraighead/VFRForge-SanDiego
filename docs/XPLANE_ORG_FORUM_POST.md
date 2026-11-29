# X-Plane.org Scenery Development Forum Post (Ready to Copy & Paste)

> **Recommended Forum Section:** *X-Plane.org Forums → Scenery Development Forum* (or *X-Plane 12 Scenery*)  
> **Suggested Title:** `[OPEN-SOURCE / APACHE-2.0] VFRForge: Crowdsourcing MSFS-Caliber LiDAR Buildings & FAA TAC VFR Landmarks for X-Plane 12 (with AI Agent Workflows — San Diego Pilot Live!)`

---

Hey everyone — I wanted to share an open-source project I just put live on GitHub and invite scenery devs, pilots, and simmers from every region to help take it global:

**GitHub Repo (Apache-2.0, 100% Clean-Room):** https://github.com/rpcraighead/VFRForge-SanDiego

---

### Quick Background — Why I Built This

By day (9–5) I work in **cybersecurity and AI**. The rest of the time, I'm a **Certified Flight Instructor (CFI)**, flight-sim enthusiast, and pilot flying and teaching students across the **San Diego area and LA Basin**, including flying missions with a **Search & Rescue organization**.

Nothing beats **X-Plane 12** for flight dynamics, weather, lighting, and real-world instrument/VFR training. Pair XP12 with **Ortho4XP 1.40 (XP12 water)** and **simHeaven X-World**, and you get 80% of the way to breathtaking realism.

**Where X-Plane still falls short for real-world VFR pilots — and where MSFS currently wins — is real-world visual navigation accuracy:**
- Outdated or flat autogen where real neighborhoods sit (wrong heights, wrong roof materials, buildings floating on hillsides).
- Demolished landmarks still standing (like San Diego's old Qualcomm Stadium instead of **Snapdragon Stadium**).
- Missing iconic **FAA VFR Sectional & Terminal Area Chart (TAC)** visual reporting points — the exact stadiums, piers, hilltop crosses, churches, towers, and bridges student pilots and SAR crews actually use to orient themselves out the windscreen.

I realized something while building this for my home airspace: **with public-domain 10-meter USGS bare-earth terrain DEMs, 1-meter USGS LiDAR, OpenStreetMap, Ortho4XP 1.40, Blender, and modern AI coding agents (Google Antigravity, Claude Code, OpenAI Codex), the X-Plane community can crowdsource our own open-source, clean-room equivalent of the MSFS terrain/building & VFR landmark layer — city by city, airport by airport — and own it forever under Apache-2.0. Literally the only thing it costs anyone to build their own home region is a ~$20 AI coding subscription and hard-drive space!**

Everything you need to generate your own region is already in the repo's `tools/` folder — including our portable **10 m USGS Ortho4XP 1.40 batch tile builder** (`tools/ortho4xp_10m_batch.py`, with built-in `rasterio` GeoTIFF DEM support, XP12 Global Scenery rasters, and automatic missing-DDS self-healing) and our portable **`VFRForge` LiDAR building generator** (`tools/vfrforge_fetch.py` + `tools/vfrforge_build.py --bbox ... --no-sd-heroes`).

---

### What We Built for San Diego (`+32-118`) in a Single Weekend

Everything below is live in our repo right now, built **100% clean-room from public data + original procedural/Blender PBR assets**, and verified with automated GitHub Actions CI (`0 missing textures`, zero overlap with custom `KSAN` / `KNZY` airport packs):

1. **`VFRForge` — Automated 1m USGS 3DEP LiDAR LoD 2.2 Building Engine (4×4 km UTC / La Jolla / UCSD Pilot Slice):**
   - Streams **6.54 million public-domain USGS 3DEP LiDAR points** directly from the AWS Open Data bucket in **4.7 seconds** to create 1.0 m DSM/DTM/nDSM height grids.
   - Combines LiDAR heights with **OpenStreetMap** footprints and samples your **Ortho4XP** imagery to classify actual regional roof colors (terracotta Spanish tile, dark shingle, white TPO, gravel, rooftop solar).
   - Reconstructs **5,719 buildings** (3,827 pitched hipped-roof SoCal homes + 1,892 flat parapet/HVAC commercial towers) clamped millimeter-flush to the Ortho4XP `.mesh` with 4.5 m sunken hillside skirts.
   - Batches all 5,719 buildings into just **16 × 1 km² XP12 OBJ8 draw-call chunks** with tight object/facade exclusions that leave **simHeaven X-World 3D forests and road networks completely intact**.

2. **16 San Diego FAA TAC & Bay Tour Hero Landmarks in a Modular 2-Pack Setup (4K/2K PBR + `_NML` + `_LIT` + Obstruction Lights + Blender `.blend` Sources):**
   - **Core Pack (`SanDiego_VFR_Landmarks` — 12 Non-Overlapping Heroes, safe alongside custom `KSAN`/`KNZY`):**
     - **San Diego California Temple** (I-5 / UTC — measured directly from **180,928 LiDAR points**: exact 40.18 m tower spacing, 94.15° true azimuth, 61.9 m East spire + Angel Moroni, 3,982 tris, 4K PBR/NML/LIT)
     - **Snapdragon Stadium** (Mission Valley — replaces demolished Qualcomm Stadium with an exclusion zone + open-air Gensler bowl, 6 forward-leaning LED masts, dual videoboards, 4K PBR/NML/LIT)
     - **Balboa Park — California Tower & Polychrome Dome** (60 m icon directly under **KSAN RWY 27 final**!)
     - **Petco Park & Historic Western Metal Supply Co. Brick Building** (downtown KSAN RWY 27 approach)
     - **San Diego Convention Center (Sails Pavilion)** (5 soaring white tensile sails along the bayfront)
     - **Ocean Beach Pier** (600 m T-shaped concrete pier on KSAN RWY 27 departure)
     - **Crystal Pier** (Pacific Beach pier lined with white & blue Cape Cod cottages)
     - **UCSD Geisel Library**, **Mt. Soledad Veterans Memorial Cross**, **Scripps Pier (330 m)**, **SeaWorld Skytower (320 ft)**, and **Del Mar Racetrack Grandstand**.
   - **Optional Bay Tour Pack (`SanDiego_VFR_BayTour_Optional` — 4 Iconic Bay Heroes for folks WITHOUT custom `KSAN`/`KNZY`!):**
     - **USS Midway Museum (CV-41)** (296 m angled-deck carrier at Navy Pier with deck jets & `"41"` island)
     - **San Diego–Coronado Bridge** (iconic 3.4 km curved 200 ft arched sky-blue steel bay bridge!)
     - **Hotel del Coronado** (1888 Queen Anne Victorian white resort & crimson conical turrets)
     - **Old Point Loma Lighthouse** (1855 Cabrillo crest keeper's cottage & black Fresnel cupola)

*(Preview renders from Blender 4.2 Cycles — all 16 `.blend` files and XP12 OBJ8s are included in the repo!)*

- Temple Day: `https://raw.githubusercontent.com/rpcraighead/VFRForge-SanDiego/main/docs/images/temple_blender_day.png`
- Temple Night: `https://raw.githubusercontent.com/rpcraighead/VFRForge-SanDiego/main/docs/images/temple_blender_night.png`
- Snapdragon Day: `https://raw.githubusercontent.com/rpcraighead/VFRForge-SanDiego/main/docs/images/snapdragon_blender_day.png`
- Snapdragon Night: `https://raw.githubusercontent.com/rpcraighead/VFRForge-SanDiego/main/docs/images/snapdragon_blender_night.png`
- Coastal 5-Pack: `https://raw.githubusercontent.com/rpcraighead/VFRForge-SanDiego/main/docs/images/sd_vfr_5pack_blender.png`
- Downtown & Approach Batch 2 (Petco Park, Balboa Tower, Convention Center, OB Pier, Crystal Pier): `https://raw.githubusercontent.com/rpcraighead/VFRForge-SanDiego/main/docs/images/sd_vfr_batch2_blender.png`
- Optional Bay Tour Pack (USS Midway, Coronado Bridge, Hotel del Coronado, Old Point Loma Lighthouse): `https://raw.githubusercontent.com/rpcraighead/VFRForge-SanDiego/main/docs/images/sd_vfr_baytour_blender.png`

3. **NEW Proof-of-Concept — Regional GA Airport Enhancement (`KRNM` Ramona Airport, AEP-Compatible!):**
   - Using **Prompt 5** in the repo (combining **FAA *"From the Flight Deck"*** + ***"Outside the Cockpit"*** visual study + **3.37M USGS 3DEP LiDAR points** + **surgical 12/292 Gateway exclusions**), we enhanced default **KRNM** with **11 custom 4K PBR hero buildings** (Ramona Control Tower, CAL FIRE Air Attack Base twin signal-red Phos-Chek tanks, vertical bulk silo, forest-green loading canopy, Mix Plant, Ops HQ, Classic Rotors Museum, West Hangars, South FBO) while leaving Gateway runways/taxiways/T-hangars and **AEP** pavement grunge & taxisigns 100% untouched!
   - KRNM Control Tower (Day): `https://raw.githubusercontent.com/rpcraighead/VFRForge-SanDiego/main/docs/images/krnm/01_day_control_tower_closeup.png`
   - KRNM CAL FIRE Air Attack Base & Classic Rotors (Day): `https://raw.githubusercontent.com/rpcraighead/VFRForge-SanDiego/main/docs/images/krnm/02_day_calfire_air_attack_base.png`
   - KRNM Control Tower (Night): `https://raw.githubusercontent.com/rpcraighead/VFRForge-SanDiego/main/docs/images/krnm/07_night_control_tower_lit.png`
   - KRNM CAL FIRE Base & Classic Rotors (Night): `https://raw.githubusercontent.com/rpcraighead/VFRForge-SanDiego/main/docs/images/krnm/08_night_calfire_and_museum_lit.png`

---

### Call to Action: Model YOUR Local Area (Focus on FAA VFR Sectionals & TACs!)

No single studio can hand-craft every local visual checkpoint across the country — **but local pilots and scenery devs can!** You already know which water tower marks base leg at your home airport, which stadium sits on your downwind, which bridge or pier is the official TAC reporting point, and what color the roofs actually are in your town.

**Where to focus first:**
1. Pull up your local **FAA Terminal Area Chart (TAC)** or **VFR Sectional** (or international VFR chart if outside the US!).
2. List the **bold/magenta VFR reporting points and visual checkpoints** around your home Class B/C/D airspace (stadiums, piers, cooling towers, crosses, bridges, racetracks, antenna farms, prominent domes/temples, coastal resorts) that aren't already covered by custom airport packs.
3. Run `VFRForge` on your local LiDAR tile + build your local TAC hero landmarks, verify them in X-Plane 12, and submit a PR (or spin up a matching `VFRForge-<YourCity>` repo!).

---

### STRICT COPYRIGHT & CLEAN-ROOM POLICY (NON-NEGOTIABLE)

Because I work in cybersecurity and want this open-source project to survive and thrive long-term without a single DMCA takedown or legal cloud:

- **100% Clean-Room Apache-2.0 ONLY.** Every mesh, texture, and script contributed must be original work.
- **ZERO Copyright Infringement:** NEVER rip, convert, trace, scrape, or extract 3D geometry, textures, or photogrammetry from **MSFS**, **Orbx**, **Google Earth / Google Maps 3D**, **Apple Maps**, **Sketchfab non-free models**, or **any payware/commercial scenery pack**.
- **Approved Data Sources ONLY:**
  - Public-domain government elevation/LiDAR data (**USGS 3DEP LiDAR**, NOAA/state public GIS, EU open LiDAR portals).
  - Open-license geographic footprints (**OpenStreetMap**, **Overture Maps**) with proper attribution in `NOTICE`.
  - Original procedural PBR textures or original hand-painted Blender/ArtCraft textures visually inspired by real-world architectural proportions and Wikimedia Commons / public reference photos (never paste copyrighted photos directly onto textures).
- Automated **GitHub Actions CI** (`tools/validate_scenery.py`) validates every PR for missing textures, triangle budgets, Apache-2.0 headers, and clean-room rules.

---

### How to Build Your Local City Using AI Coding Agents (Google Antigravity, Claude Code, or OpenAI Codex)

Even if you're a pilot who has never coded a DSF compiler or Python PBR generator before, you can act as the **local pilot & art director** while **Google Antigravity**, **Claude Code**, or **OpenAI Codex** does the heavy engineering.

Here are the exact **copy-paste prompts** (full playbook also in `docs/AI_AGENT_PROMPTS.md` in the repo — every prompt bakes in the clean-room copyright rule):

#### Step 1 — Prompt Your AI Agent to Install the Toolchain
```text
Clone https://github.com/rpcraighead/VFRForge-SanDiego.git into a local folder and set up a clean Python 3.11+ virtual environment (.venv) with laspy[lazrs], numpy, scipy, shapely, pyproj, pillow, and requests.

Check if Blender 4.2 LTS and the GitHub CLI (gh) are installed. If Blender isn't installed, download and extract a portable Blender 4.2 LTS build into a local Tools folder without touching my system Python.

STRICT COPYRIGHT & CLEAN-ROOM RULE: Only install official open-source packages and public binaries. Do not inspect, copy, or reference any commercial flight-sim payware scenery packs on my disk. Verify the install by running tools/validate_scenery.py.
```

#### Step 2 — Prompt Your AI Agent to Generate a `VFRForge` LiDAR Building Slice for Your Home Airport
```text
I fly VFR near <YOUR AIRPORT, e.g. KSMO / KPAO / KSDL / KBOS>. Help me build a clean-room Apache-2.0 VFRForge LiDAR LoD 2.2 scenery slice (4x4 km) around <YOUR NEIGHBORHOOD / APPROACH CORRIDOR>.

1. Find the best public-domain USGS 3DEP EPT LiDAR dataset covering this bbox on AWS Open Data (https://s3-us-west-2.amazonaws.com/usgs-lidar-public/).
2. Run tools/vfrforge_fetch.py to stream 1.0 m DSM/DTM/nDSM grids and OpenStreetMap building footprints.
3. Generate an original regional PBR texture atlas matching local roof/facade styles in my area.
4. Clamp every building base to my local Ortho4XP mesh (with a 4.5 m sunken skirt) and batch into 1x1 km XP12 OBJ8 chunks (CW winding, outward normals).
5. Compile a pure overlay DSF with tight object/facade exclusions ONLY (keeping simHeaven X-World trees & roads intact).

STRICT COPYRIGHT & CLEAN-ROOM RULES: Use ONLY public-domain USGS 3DEP LiDAR, OpenStreetMap footprints, and original procedural/PBR textures generated from scratch. NEVER rip, convert, or derive meshes/textures from MSFS, Orbx, Google Earth 3D photogrammetry, or any commercial scenery. License all work under Apache-2.0.
```

#### Step 3 — Prompt Your AI Agent to Build an Official FAA TAC VFR Hero Landmark
```text
Build a high-detail, clean-room Apache-2.0 X-Plane 12 VFR hero landmark for <TAC LANDMARK NAME> at <LAT, LON> near <YOUR AIRPORT>.

1. Measure exact real-world dimensions, heights, and true azimuth from public-domain USGS 3DEP LiDAR point clouds and study architectural proportions from Wikimedia Commons / public reference photos.
2. Generate both an X-Plane 12 OBJ8 mesh (Y-up, CW winding, outward normals, ATTR_LOD 0 24000, LIGHT_NAMED obstruction/flood lights, sunken base skirt) and a matching Blender 4.2 .obj + .blend source file (Z-up, CCW winding) with Principled BSDF PBR nodes.
3. Synthesize original procedural 2K or 4K PBR textures: albedo (.png + .dds), XP12 normal/metalness/roughness (_NML.png), and night illumination (_LIT.png + .dds).
4. Render daytime and nighttime Blender 4.2 Cycles previews (AgX, Nishita sky Strength=0.22, exposure=-1.75) so I can inspect the real-world VFR sight picture before adding it to the DSF.
5. Check that it does not overlap existing custom airport sceneries.

STRICT COPYRIGHT & CLEAN-ROOM RULES: ZERO copyright infringement. Do NOT download, convert, trace, or copy any third-party 3D models, payware flight-sim assets, or Google/Apple 3D photogrammetry. Never paste copyrighted photos directly into textures — synthesize or hand-paint all textures cleanly under Apache-2.0.
```

#### Step 4 — Fly It, Critique It Like a Pilot, and Open a PR!
Fire up X-Plane 12, fly your real-world TAC route in a C172 at 1,500 ft AGL, tell your AI agent what needs adjusting ("that roof is open-air, not covered", "the tower has warm uplighting at night"), run `python tools/validate_scenery.py`, and open a Pull Request!

---

### Let's Build This Together

Drop a comment below with **your home airport / TAC region** if you want to claim a city or try running `VFRForge` on your local LiDAR tile! Happy to help troubleshoot USGS EPT dataset lookups, Ortho4XP mesh clamping, Blender PBR setups, or PRs.

Blue skies & clean approaches,  
**Ron (`@rpcraighead`)** — CFI / SAR Pilot / Cybersecurity & AI  
https://github.com/rpcraighead/VFRForge-SanDiego
