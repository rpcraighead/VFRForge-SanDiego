# San Diego VFR Landmarks — Build Checklist

Prioritized list of real-world San Diego VFR landmarks and aviation visual checkpoints (tiles `+32-118`, `+32-117`, `+33-118`). Coordinates are approximate WGS84 reference points—verify exact alignment against ortho imagery in WED.

Legend: `[ ]` Not started | `[~]` In progress | `[x]` Exported & verified in XP12

---

## Phase 1 — Pilot Test (Missing / Outdated in Legacy Scenery)
*Best first targets to dial in the Artcraft → Blender (`XPlane2Blender`) → WED → XP12 pipeline.*

| Status | Landmark | Approx. Lat, Lon | Track | VFR Significance |
| :---: | :--- | :--- | :--- | :--- |
| [x] | **Snapdragon Stadium** *(replaces demolished Qualcomm Stadium)* | `32.7845, -117.1229` | 4K PBR (Blender + XP12) | Mission Valley VFR checkpoint — open-air Gensler bowl live in `+32-118.dsf` (964 tris) |
| [x] | **San Diego California Temple** *(I-5 / La Jolla Village Dr)* | `32.8664, -117.2287` | 4K PBR (LiDAR + Blender + XP12) | Iconic bright-white 10-spire VFR reporting point along I-5 — live in `+32-118.dsf` (3,982 tris) |
| [x] | **Mt. Soledad Veterans Memorial Cross** | `32.8398, -117.2447` | 2K PBR (Blender + XP12) | Classic La Jolla hilltop VFR reference — live in `+32-118.dsf` |
| [x] | **UCSD Geisel Library** | `32.8811, -117.2376` | 2K PBR (Blender + XP12) | Iconic brutalist cantilevered library inside 4×4 km UTC slice — live in `+32-118.dsf` |
| [x] | **Scripps Pier** *(La Jolla Shores)* | `32.8669, -117.2540` | 2K PBR (Blender + XP12) | 330 m coastal research pier & pump house — live in `+32-118.dsf` |
| [x] | **SeaWorld Skytower** *(Mission Bay)* | `32.7656, -117.2292` | 2K PBR (Blender + XP12) | 320 ft turquoise/white observation spire & rotating gondola — live in `+32-118.dsf` |
| [x] | **Del Mar Racetrack Grandstand** | `32.9765, -117.2623` | 2K PBR (Blender + XP12) | North County coastal VFR reporting point — live in `+32-118.dsf` |
| [~] | **Old Point Loma Lighthouse** *(covered by KSAN scenery)* | `32.6717, -117.2411` | Skipped (KSAN) | Left to `KSAN_San_Diego_Int'l` (no overlap) |

---

## Phase 2 — San Diego Bay, Coastline & Approach Heroes
*High-visibility landmarks on KSAN RWY 27 / RWY 09 and KNZY approaches + coastal VFR corridor.*

| Status | Landmark | Approx. Lat, Lon | Track | VFR Significance |
| :---: | :--- | :--- | :--- | :--- |
| [ ] | **San Diego–Coronado Bridge** | `32.6897, -117.1525` | Track B (Blender spline + Artcraft PBR) | Iconic curved bay bridge; include deck lights + aviation obstruction lights |
| [ ] | **USS Midway Museum** *(Navy Pier)* | `32.7137, -117.1751` | Track A (Artcraft + Blender) | Prominent waterfront hero landmark on KSAN/KNZY Bay Tour |
| [ ] | **Hotel del Coronado** | `32.6808, -117.1784` | Track A (Artcraft + Blender) | Signature red-roofed beachfront landmark right off KNZY |
| [ ] | **Petco Park** | `32.7073, -117.1566` | Track A (Artcraft + Blender) | Prominent downtown stadium on KSAN RWY 27 approach |
| [ ] | **San Diego Convention Center** | `32.7068, -117.1631` | Track B (Blender + Artcraft sails/PBR) | Distinctive white sail-roof waterfront landmark |
| [ ] | **SeaWorld Skytower & Mission Bay** | `32.7654, -117.2266` | Track B (Blender + obstruction strobe) | Tall Mission Bay VFR tower immediately north of KSAN |
| [ ] | **Balboa Park — California Tower** | `32.7315, -117.1522` | Track A (Artcraft + Blender) | Distinctive dome/bell tower directly under KSAN RWY 27 final |
| [ ] | **Ocean Beach Pier** | `32.7495, -117.2546` | Track B (Blender + Artcraft PBR) | Coastal VFR checkpoint near KSAN departure |
| [ ] | **Crystal Pier** *(Pacific Beach)* | `32.7963, -117.2564` | Track B (Blender + Artcraft PBR) | Coastal VFR reference |
| [ ] | **Scripps Pier** *(La Jolla)* | `32.8669, -117.2557` | Track B (Blender + Artcraft PBR) | Coastal VFR reference south of Torrey Pines |
| [ ] | **Del Mar Racetrack** | `32.9756, -117.2623` | Track A/B | Major North County coastal VFR reporting point (KCRQ / Coastal Route) |
| [ ] | **Oceanside Pier** *(+33-118)* | `33.1930, -117.3872` | Track B (Blender + Artcraft PBR) | Coastal VFR reference near KOKB / Camp Pendleton |

---

## Phase 3 — Downtown San Diego Skyline (Shared Texture Atlas)
*Box-modeled in Blender from exact OSM footprints + real heights, packed onto 1–2 shared 4K PBR/LIT texture atlases.*

| Status | Landmark | Approx. Lat, Lon | Approx. Height | Notes |
| :---: | :--- | :--- | :---: | :--- |
| [ ] | **One America Plaza** | `32.7160, -117.1684` | 152 m (500 ft) | Tallest building in SD; iconic obelisk crown + obstruction light |
| [ ] | **Symphony Towers** | `32.7185, -117.1573` | 152 m (499 ft) | Prominent tower on RWY 27 approach corridor |
| [ ] | **Manchester Grand Hyatt** *(twin towers)* | `32.7100, -117.1682` | 151 m / 136 m | Waterfront anchor near Seaport Village |
| [ ] | **Emerald Plaza** | `32.7151, -117.1674` | 137 m (450 ft) | Cluster of hexagonal green-lit glass towers (very recognizable at night) |
| [ ] | **Marriott Marquis San Diego Marina** *(twin curved towers)* | `32.7085, -117.1665` | 110 m | Curved twin waterfront towers next to Convention Center |
| [ ] | **Hilton San Diego Bayfront** | `32.7037, -117.1587` | 117 m | Curved waterfront tower beside Petco Park & Convention Center |
| [ ] | **San Diego Central Library** *(lattice dome)* | `32.7089, -117.1541` | 45 m | Iconic white lattice dome right by Petco Park |
| [ ] | **Pechanga Arena** *(Sports Arena)* | `32.7553, -117.2122` | 25 m | Round arena immediately northwest of KSAN RWY 27/09 |

---

## Phase 4 — Optional Expansion (LA / OC / Inland Empire)
Once the San Diego pack is proven, expand north tile-by-tile alongside new Ortho4XP tiles (`+33-119`, `+34-119`, `+34-118`, `+34-120`):
- Catalina Island (Avalon Casino, Wrigley Memorial)
- Huntington Beach / Newport / Santa Monica Piers
- Angel Stadium, SoFi Stadium, Dodger Stadium, Rose Bowl
- Griffith Observatory, Hollywood Sign, Downtown LA Skyline, Queen Mary / Port of Long Beach
