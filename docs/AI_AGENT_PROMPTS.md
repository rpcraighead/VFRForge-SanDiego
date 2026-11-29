# VFRForge — AI Coding Agent Playbook (Google Antigravity, Claude Code & OpenAI Codex)

Want to bring your home city's **FAA VFR Sectional & Terminal Area Chart (TAC)** landmarks and **1-meter USGS 3DEP LiDAR** buildings into X-Plane 12 — even if you've never written a Python script or compiled a DSF before?

With modern agentic coding tools (**Google Antigravity**, **Claude Code**, or **OpenAI Codex**), you can act as the **local pilot / art director** while your AI agent handles tool installation, LiDAR streaming, mesh clamping, PBR texture generation, Blender exports, and X-Plane 12 DSF compilation.

> [!CAUTION]
> **STRICT CLEAN-ROOM & COPYRIGHT RULE (REQUIRED FOR ALL CONTRIBUTIONS):**
> Every prompt below includes an explicit intellectual-property guardrail. **Never** ask an AI agent to extract, rip, convert, trace, or copy 3D geometry, textures, photogrammetry, or data from Microsoft Flight Simulator, Orbx, Google Earth/Maps 3D, Apple Maps, Sketchfab non-free models, or any payware scenery. All contributions to `VFRForge` MUST be **100% original Apache-2.0 works** built strictly from public-domain government data (USGS 3DEP LiDAR, NOAA/NAIP), open-license geographic footprints (OpenStreetMap / Overture Maps with proper attribution), and original procedural/Blender/ArtCraft artwork.

---

## Prompt 1 — Auto-Install the VFRForge Toolchain on Your PC

Paste this into **Google Antigravity**, **Claude Code**, or **OpenAI Codex** inside a fresh workspace folder:

```text
Clone https://github.com/rpcraighead/VFRForge-SanDiego.git into a local folder and set up a clean Python 3.11+ virtual environment (.venv) with laspy[lazrs], numpy, scipy, shapely, pyproj, pillow, and requests.

Also check if Blender 4.2 LTS and the GitHub CLI (gh) are installed on my machine. If Blender isn't installed, install a portable Blender 4.2 LTS build into a local Tools folder without breaking my system Python.

STRICT LEGAL / CLEAN-ROOM RULE: Only install official open-source packages and public binaries. Do not touch or inspect any commercial flight-sim payware scenery packs on my disk. Verify everything works by running:
  .venv/Scripts/python.exe tools/validate_scenery.py
```

---

## Prompt 1B — Batch-Build 10 m USGS Bare-Earth Ortho4XP 1.40 Tiles for Your Region

Skip blurry 90 m SRTM ridges and build crisp **10 m USGS 3DEP bare-earth** ZL17/ZL16 tiles (with native XP12 water, Global Scenery seasonal/sound rasters, and automatic missing-DDS self-healing) in one unattended run:

```text
Install rasterio into my Ortho4XP 1.40 virtual environment so Ortho4XP can read 10 m USGS 3DEP GeoTIFF DEMs natively without needing Windows GDAL binaries.

Then use tools/ortho4xp_10m_batch.py with --patch-rasterio and --skip-existing to build ZL17 tiles around my home airports (<LIST YOUR AIRPORTS>) and ZL16 tiles for the transit corridors in between, automatically linking them into X-Plane 12/Custom Scenery and registering them in scenery_packs.ini.

STRICT COPYRIGHT & CLEAN-ROOM RULE: Use ONLY public-domain USGS 3DEP 1/3" bare-earth DEMs, OpenStreetMap coastlines/roads, and standard Ortho4XP 1.40 providers for personal non-redistributed tiles. Never redistribute imagery tiles on GitHub — only commit open-source Apache-2.0 scripts, clean-room landmarks, and VFRForge LiDAR building packs.
```

---

## Prompt 2 — Generate a `VFRForge` LiDAR LoD 2.2 City Slice Around Your Home Airport

Replace the airport name, bounding box (`south,west,north,east`), and nearest public AWS USGS 3DEP EPT dataset (ask your agent to look it up on `https://s3-us-west-2.amazonaws.com/usgs-lidar-public/`!):

```text
I am a local pilot/simmer based near <YOUR AIRPORT, e.g., KSMO / KPAO / KSDL / KBOS>.
Help me build a clean-room Apache-2.0 VFRForge LiDAR LoD 2.2 scenery slice (4x4 km or 6x6 km) around <YOUR NEIGHBORHOOD / APPROACH CORRIDOR>.

1. Discover the best public-domain USGS 3DEP EPT LiDAR dataset covering this bounding box from the AWS Open Data bucket (https://s3-us-west-2.amazonaws.com/usgs-lidar-public/) — verify point density and avoid datasets with temporary construction scaffolding if multiple years exist.
2. Run tools/vfrforge_fetch.py to stream the 1.0 m DSM/DTM/nDSM height grids and OpenStreetMap building footprints (split Overpass queries into 2x2 km quadrants if needed to avoid timeouts).
3. Adapt a regional PBR texture atlas matching my local architecture (e.g., Pacific Northwest cedar/slate, Southwest stucco/terracotta, Northeast brick/brownstone, Florida pastel/metal roofs).
4. Clamp every building base to my local Ortho4XP mesh (with a 4.5 m sunken terrain skirt so nothing floats on hillsides) and batch the buildings into 1x1 km XP12 OBJ8 chunks with CW winding and outward normals.
5. Compile a pure overlay DSF with tight object/facade exclusions ONLY (leaving simHeaven X-World forests and road networks intact).

STRICT COPYRIGHT & CLEAN-ROOM RULES:
- Use ONLY public-domain USGS 3DEP LiDAR, OpenStreetMap footprints, and original procedural/PBR textures generated from scratch.
- NEVER extract, copy, convert, or derive meshes/textures from MSFS, Orbx, Google Earth 3D photogrammetry, or any commercial scenery.
- All code and assets must be original and licensed under Apache-2.0.
```

---

## Prompt 3 — Model an FAA VFR Sectional / TAC Hero Landmark (4K PBR + Blender + XP12)

Pick a real landmark printed in bold/magenta on your local **FAA Terminal Area Chart (TAC)** — a stadium, power-plant cooling tower, coastal pier, hilltop cross, bridge, water tower, university library, or prominent church/temple:

```text
Let's build a high-detail, clean-room Apache-2.0 X-Plane 12 hero VFR landmark for <LANDMARK NAME> at <LAT, LON>, which is an official FAA TAC / VFR visual reporting point near <YOUR AIRPORT>.

1. Research the real-world dimensions, orientation, roof shape, facade materials, and night lighting using ONLY public-domain USGS 3DEP LiDAR point clouds (to measure exact height, width, and true azimuth) and Wikimedia Commons / public architectural reference photos.
2. Write a clean Python generator script that creates:
   - An X-Plane 12 native OBJ8 mesh (Y-up, CW triangle winding, outward vertex normals, ATTR_LOD 0 24000, realistic aviation LIGHT_NAMED obstruction lights/floodlights, and sunken base skirt for sloped terrain).
   - A matching Blender 4.2 Wavefront .obj and .blend source file (Z-up, CCW winding) with Principled BSDF PBR nodes wired up so I can refine it visually in Blender or ArtCraft.
   - An original procedural 2K or 4K PBR texture suite: albedo (.png + BC1/BC3 .dds), XP12 normal/metalness/roughness (_NML.png with NORMAL_METALNESS), and realistic night illumination (_LIT.png + .dds).
3. Render daytime and nighttime beauty shots in Blender 4.2 Cycles (AgX view transform, Nishita sky at Strength=0.22, exposure=-1.75) and show me the renders so I can verify the visual silhouette against real-world pilot sight-pictures.
4. Add the landmark and a tight non-overlapping exclusion zone to our DSF overlay — checking first that it does not conflict with existing custom airport sceneries.

STRICT COPYRIGHT & CLEAN-ROOM RULES:
- ZERO copyright infringement: do NOT download, convert, trace, or copy any third-party 3D models, commercial flight-sim assets, payware textures, or Google/Apple 3D photogrammetry.
- All textures must be procedurally synthesized or painted from scratch (never paste copyrighted photographs directly into textures).
- License all scripts, meshes, and textures under Apache-2.0.
```

---

## Prompt 4 — Validate & Open a Clean-Room Pull Request on GitHub

Once your local landmarks look awesome in X-Plane 12 and Blender Cycles:

```text
Run tools/validate_scenery.py to verify 0 missing textures, valid XP12 OBJ8 headers, sensible triangle budgets, no oversized binaries or raw .laz/.npz caches staged, and 0 forbidden trademark terms.

Update LANDMARKS_CHECKLIST.md and README.md with my new landmarks and Blender Cycles preview renders in docs/images/.

Create a clean feature branch (e.g., feat/<city>-tac-landmarks), commit my Apache-2.0 work with a clear summary of coordinates and data sources, push to my fork, and open a Pull Request against https://github.com/rpcraighead/VFRForge-SanDiego with a note confirming 100% clean-room Apache-2.0 authorship and zero copyrighted assets.
```

---

## Prompt 5 — Enhance Any Regional GA Airport (FAA *"From the Flight Deck"* + *Outside the Cockpit* + 1 m LiDAR + ZL18 + AEP)

Pair X-Plane 12's Gateway layout + **Airport Enhancement Package (AEP)** (which already handles runways, taxiways, FAA taxisigns, and pavement grunge) with `VFRForge` **1 m USGS LiDAR**, **ZL18 Ortho4XP**, and **custom Blender 4.2 PBR hero buildings** for the signature 20% that gives your home airport its unmistakable real-world soul!

Paste this directly into the **Google Antigravity App** (with `/browser` enabled) — example pre-filled for **Ramona Airport (`KRNM`)**:

```text
/browser Let's build a clean-room Apache-2.0 X-Plane 12 Regional Airport Enhancement overlay for Ramona Airport (KRNM, 33.0392, -116.9153) — designed to sit cleanly ABOVE *GLOBAL_AIRPORTS* and AEP Overlays without breaking Gateway runways, taxiways, ATC routes, or AEP taxisigns.

1. VISUAL & AVIATION RESEARCH (Local Study Only):
   - Use the browser to find and inspect:
     a) The official FAA "From the Flight Deck" video for Ramona Airport (KRNM) on YouTube.
     b) The "Outside the Cockpit" YouTube spotlight ("The SECRET Inside Ramona Airport").
     c) Public Wikimedia Commons photos (e.g., CAL FIRE / USFS Ramona Air Attack Base Phos-Chek retardant tanks, Control Tower, Classic Rotors Museum) and the FAA Airport Diagram / Chart Supplement.
   - Scrub to key timestamps (Runway 9/27 approaches, Taxiway Alpha, Control Tower, CAL FIRE Air Attack Base retardant tanks & loading pits, Classic Rotors Museum, transient ramp & FBO/café) and save visual study screenshots strictly into the gitignored local folder data/ref/KRNM/.
   - Summarize the exact real-world architectural features, roof colors, tower geometry, retardant tank layout, and visual cues pilots actually see on downwind/base/final.

2. 1-METER USGS 3DEP LiDAR MEASUREMENT:
   - Stream public-domain USGS 3DEP 1 m LiDAR and OSM footprints over a 3x3 km box centered on KRNM (33.0392, -116.9153) to measure exact heights, footprints, and true azimuths of the Control Tower, CAL FIRE Air Attack Base hangars & Phos-Chek tanks, Classic Rotors Museum, main FBO/café, and surrounding valley obstacles.

3. BLENDER 4.2 + PROCEDURAL 4K PBR HERO BUILD (AEP-Compatible):
   - Build clean-room XP12 OBJ8 + Blender 4.2 .blend hero models for KRNM's signature structures (Control Tower, CAL FIRE Air Attack Base & retardant tanks/canopies, Classic Rotors Museum, main FBO/café, distinctive hangars) on a shared 4K procedural PBR/NML/LIT atlas (CW winding in XP12 OBJ8, CCW in Blender, aviation obstruction lights & ramp floodlights).
   - Compile an overlay DSF with SURGICAL footprint-only object/facade exclusions around ONLY our custom hero buildings — leaving Gateway runways/taxiways/lights and AEP pavement/grunge/taxisigns 100% untouched!
   - Render daytime and nighttime Blender 4.2 Cycles previews (AgX, Nishita sky Strength=0.22, exposure=-1.75) so I can review every silhouette against the real Ramona Airport before finalizing.

4. OPTIONAL ZL18 AIRPORT ORTHO PATCH:
   - Configure a ZL18 high-res zone (1.5-2 km radius around KRNM) on our 10 m USGS bare-earth Ortho4XP +33-117 tile so aprons, retardant loading pits, and runway edges are razor-sharp.

STRICT COPYRIGHT & CLEAN-ROOM RULES (NON-NEGOTIABLE):
- Reference screenshots saved in data/ref/KRNM/ are for visual architectural study ONLY — NEVER commit them to Git and NEVER crop, paste, or trace copyrighted video frames or photos into scenery textures.
- NEVER extract, convert, or copy 3D models or textures from MSFS, Orbx, Google Earth 3D photogrammetry, or any payware airport.
- All final scripts, meshes, and procedural/Blender PBR textures MUST be 100% original Apache-2.0 works verified by tools/validate_scenery.py.
```

---

## Pro Tips for Pilots Using AI Agents

- **Fly your own landmarks in the sim right after building:** Nothing beats hopping in a Cessna 172 at 1,500 ft AGL on your real-world TAC route and critiquing the silhouette like a CFI ("the west facade is windowless precast concrete, not glass" or "the stadium is open-air with 6 angled light masts, not a closed canopy"). Your local eyes + an AI agent's rapid rebuild loop is the superpower!
- **Respect existing custom airports:** Check your local custom airport sceneries first so your exclusion zones never stomp on another dev's hand-crafted terminal or harbor landmark.
- **Keep VRAM friendly:** Pack multiple coastal/approach landmarks onto a single shared 2K or 4K PBR atlas (`1 draw call per landmark`, low triangle count) so VR and 4K X-Plane 12 pilots stay locked at smooth framerates.
