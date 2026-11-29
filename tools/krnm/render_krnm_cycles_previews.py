#!/usr/bin/env python3
"""
Fast Cycles CPU + OpenImageDenoise Daytime & Nighttime Preview Renderer
for KRNM_Ramona_Heroes.blend (AgX, Nishita sky Strength=0.22, exposure=-1.75).
Apache-2.0 License.
"""
import json
import math
from pathlib import Path
import bpy
from mathutils import Vector

ROOT = Path(r"C:\Users\rpcra\.gemini\antigravity\scratch\KRNM_Ramona_Airport")
BLEND_PATH = ROOT / "blend" / "KRNM_Ramona_Heroes.blend"
RENDER_DIR = ROOT / "renders"
RENDER_DIR.mkdir(parents=True, exist_ok=True)

bpy.ops.wm.open_mainfile(filepath=str(BLEND_PATH))
scene = bpy.context.scene
cam = scene.camera
mat = bpy.data.materials["KRNM_4K_PBR_Atlas"]
bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
night_lights = list(bpy.data.collections["KRNM_Night_Lights"].objects)

manifest = json.loads((ROOT / "data" / "lidar" / "hero_manifest.json").read_text(encoding="utf-8"))
pos = {m["name"]: (m["enu_x"], m["enu_y"]) for m in manifest}


def set_mode(night=False):
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 36 if not night else 48
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 2
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.render.image_settings.file_format = "PNG"

    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        scene.view_settings.look = "None"

    world = scene.world
    wnt = world.node_tree
    wnt.nodes.clear()
    wout = wnt.nodes.new("ShaderNodeOutputWorld")
    wbg = wnt.nodes.new("ShaderNodeBackground")
    wnt.links.new(wbg.outputs["Background"], wout.inputs["Surface"])

    if not night:
        sky = wnt.nodes.new("ShaderNodeTexSky")
        sky.sky_type = "NISHITA"
        sky.sun_disc = True
        sky.sun_elevation = math.radians(34.0)
        sky.sun_rotation = math.radians(218.0)
        sky.air_density = 1.15
        sky.dust_density = 1.35
        sky.ozone_density = 1.0
        wbg.inputs["Strength"].default_value = 0.22
        wnt.links.new(sky.outputs["Color"], wbg.inputs["Color"])
        scene.view_settings.exposure = -1.75
        bsdf.inputs["Emission Strength"].default_value = 0.0
        for lo in night_lights:
            lo.hide_render = True
    else:
        wbg.inputs["Color"].default_value = (0.008, 0.015, 0.036, 1.0)
        wbg.inputs["Strength"].default_value = 0.40
        scene.view_settings.exposure = 0.35
        bsdf.inputs["Emission Strength"].default_value = 4.2
        for lo in night_lights:
            lo.hide_render = False


def snap(loc, target, lens_mm, fname):
    cam.location = Vector(loc)
    cam.rotation_euler = (Vector(target) - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = lens_mm
    cam.data.clip_end = 5000.0
    out = RENDER_DIR / fname
    scene.render.filepath = str(out)
    bpy.ops.render.render(write_still=True)
    print(f"[Cycles] Saved {out}", flush=True)


twr_x, twr_y = pos["krnm_control_tower"]
cf_x, cf_y   = pos["krnm_calfire_tank_farm"]
mus_x, mus_y = pos["krnm_classic_rotors_museum"]
fbo_x, fbo_y = pos["krnm_north_fbo_office"]
wh_x, wh_y   = pos["krnm_west_hangar_south"]
sf_x, sf_y   = pos["krnm_south_fbo_hangar"]

# Daytime (AgX, Nishita Strength=0.22, exposure=-1.75)
set_mode(night=False)
snap((twr_x - 24, twr_y - 34, 13.0), (twr_x - 2, twr_y, 8.5), 42, "01_day_control_tower_closeup.png")
snap((cf_x + 42, cf_y - 46, 18.0), (cf_x - 4, cf_y + 4, 4.0), 38, "02_day_calfire_air_attack_base.png")
snap((mus_x - 42, mus_y - 78, 18.0), ((mus_x + fbo_x) * 0.5, (mus_y + fbo_y) * 0.5, 4.5), 38, "03_day_classic_rotors_and_north_fbo.png")
snap((sf_x - 85, sf_y + 72, 26.0), (sf_x - 18, sf_y + 4, 5.0), 38, "04_day_south_fbo_pacific.png")
snap((wh_x + 42, wh_y - 68, 17.0), (wh_x + 4, wh_y + 12, 4.5), 35, "05_day_west_hero_hangars.png")
snap((820.0, -340.0, 145.0), (240.0, 70.0, 6.0), 35, "06_day_airport_overview_rwy27.png")

# Nighttime (LIT emissive + red obstruction lights + rotating beacon + ramp floodlights)
set_mode(night=True)
snap((twr_x - 24, twr_y - 34, 13.0), (twr_x - 2, twr_y, 8.5), 42, "07_night_control_tower_lit.png")
snap((cf_x + 46, cf_y - 48, 20.0), (cf_x - 6, cf_y + 12, 4.5), 36, "08_night_calfire_and_museum_lit.png")
snap((sf_x - 85, sf_y + 72, 26.0), (sf_x - 18, sf_y + 4, 5.0), 38, "09_night_south_fbo_lit.png")
print("[DONE] All 9 Cycles daytime & nighttime previews rendered!", flush=True)
