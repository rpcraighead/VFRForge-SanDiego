#!/usr/bin/env python3
"""
Render the 4 San Diego Bay Tour Optional Pack landmarks (USS Midway, Coronado Bridge,
Hotel del Coronado, Old Point Loma Lighthouse) in Blender 4.2 Cycles (AgX), save individual
.blend files, and update SanDiego_Showcase.blend with ALL 16 San Diego landmarks!

Licensed under the Apache License, Version 2.0 (see LICENSE).
"""
import math
import os
import bpy
import mathutils

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.abspath(os.path.join(BASE_DIR, ".."))
CORE_TEX_DIR = os.path.join(ROOT_DIR, "scenery_pack", "SanDiego_VFR_Landmarks", "textures")
BAY_TEX_DIR = os.path.join(ROOT_DIR, "scenery_pack", "SanDiego_VFR_BayTour_Optional", "textures")
SCRATCH_DIR = r"C:\Users\rpcra\.gemini\antigravity-cli\brain\daa4a84c-625b-495a-852d-5ba0d4316570\scratch\renders_baytour"
os.makedirs(SCRATCH_DIR, exist_ok=True)


def build_pbr_mat(name, tex_dir, tex_base):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    bsdf = nodes.get("Principled BSDF")

    alb = nodes.new("ShaderNodeTexImage")
    alb.image = bpy.data.images.load(os.path.join(tex_dir, f"{tex_base}.png"))
    links.new(alb.outputs["Color"], bsdf.inputs["Base Color"])

    nml_tex = nodes.new("ShaderNodeTexImage")
    nml_tex.image = bpy.data.images.load(os.path.join(tex_dir, f"{tex_base}_NML.png"))
    nml_tex.image.colorspace_settings.name = "Non-Color"

    sep = nodes.new("ShaderNodeSeparateColor")
    links.new(nml_tex.outputs["Color"], sep.inputs["Color"])
    links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    inv = nodes.new("ShaderNodeMath")
    inv.operation = "SUBTRACT"
    inv.inputs[0].default_value = 1.0
    links.new(nml_tex.outputs["Alpha"], inv.inputs[1])
    links.new(inv.outputs["Value"], bsdf.inputs["Roughness"])

    comb = nodes.new("ShaderNodeCombineColor")
    comb.inputs["Blue"].default_value = 1.0
    links.new(sep.outputs["Red"], comb.inputs["Red"])
    links.new(sep.outputs["Green"], comb.inputs["Green"])

    nmap = nodes.new("ShaderNodeNormalMap")
    nmap.inputs["Strength"].default_value = 0.65
    links.new(comb.outputs["Color"], nmap.inputs["Color"])
    links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    lit = nodes.new("ShaderNodeTexImage")
    lit.image = bpy.data.images.load(os.path.join(tex_dir, f"{tex_base}_LIT.png"))
    links.new(lit.outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 0.0
    return mat


def setup_scene_day(ground_color=(0.04, 0.14, 0.24, 1.0), ground_z=0.0):
    scene = bpy.context.scene
    world = bpy.data.worlds.new("SD_Sky")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    sky = nt.nodes.new("ShaderNodeTexSky")
    sky.sky_type = "NISHITA"
    sky.sun_disc = True
    sky.sun_elevation = math.radians(34.0)
    sky.sun_rotation = math.radians(140.0)
    sky.air_density = 1.1
    sky.dust_density = 0.4
    sky.ozone_density = 2.0
    nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 0.22
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    bpy.ops.mesh.primitive_plane_add(size=8000.0, location=(0.0, 0.0, ground_z))
    pl = bpy.context.active_object
    gm = bpy.data.materials.new("Ground")
    gm.use_nodes = True
    gbsdf = gm.node_tree.nodes.get("Principled BSDF")
    gbsdf.inputs["Base Color"].default_value = ground_color
    gbsdf.inputs["Roughness"].default_value = 0.88 if ground_color[2] < 0.22 else 0.16
    pl.data.materials.append(gm)

    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 28
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 4
    scene.render.resolution_x = 800
    scene.render.resolution_y = 520
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = -1.75


def add_cam(loc, tgt, lens=36.0):
    bpy.ops.object.camera_add(location=loc)
    cam = bpy.context.active_object
    cam.data.lens = lens
    cam.data.clip_end = 10000.0
    rot = mathutils.Vector((tgt[0] - loc[0], tgt[1] - loc[1], tgt[2] - loc[2])).to_track_quat("-Z", "Y")
    cam.rotation_euler = rot.to_euler()
    bpy.context.scene.camera = cam


SPECS = [
    ("SD_USS_Midway",            "USS Midway Museum (CV-41)",     (185, -210, 96),    (0, 0, 18),      38.0, (0.04, 0.14, 0.24, 1.0), 0.0),
    ("SD_Coronado_Bridge",       "San Diego-Coronado Bridge",     (650, -980, 290),   (-40, -140, 34), 32.0, (0.04, 0.15, 0.26, 1.0), 0.0),
    ("SD_Hotel_Del_Coronado",    "Hotel del Coronado (1888)",     (-145, -135, 62),   (-8, -6, 14),    38.0, (0.58, 0.50, 0.36, 1.0), 0.0),
    ("SD_Point_Loma_Lighthouse", "Old Point Loma Lighthouse",     (26, -30, 14),      (0, 0, 8),       40.0, (0.20, 0.22, 0.15, 1.0), 0.0),
]

for name, label, cam_loc, cam_tgt, lens, gcol, gz in SPECS:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.wm.obj_import(filepath=os.path.join(BASE_DIR, f"{name}.obj"), forward_axis="Y", up_axis="Z")
    obj = bpy.context.selected_objects[0]
    obj.name = name
    mat = build_pbr_mat(f"{name}_PBR", BAY_TEX_DIR, "SD_BayTour_Atlas")
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    setup_scene_day(ground_color=gcol, ground_z=gz)
    add_cam(cam_loc, cam_tgt, lens=lens)

    blend_out = os.path.join(BASE_DIR, f"{name}.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_out)
    png_out = os.path.join(SCRATCH_DIR, f"{name}.png")
    bpy.context.scene.render.filepath = png_out
    bpy.ops.render.render(write_still=True)
    print(f"Saved {blend_out} & rendered {png_out}", flush=True)

# Update SanDiego_Showcase.blend with ALL 15 architectural/maritime heroes (+ Bridge nearby!)
bpy.ops.wm.read_factory_settings(use_empty=True)
gallery = [
    ("SD_California_Temple",       CORE_TEX_DIR, "SD_California_Temple",   (-150,    0, 0)),
    ("SD_Snapdragon_Stadium",      CORE_TEX_DIR, "SD_Snapdragon_Stadium",  (  70,    0, 0)),
    ("SD_Del_Mar_Racetrack",       CORE_TEX_DIR, "SD_VFR_Landmarks_Atlas", (-140,  175, 0)),
    ("SD_Geisel_Library",          CORE_TEX_DIR, "SD_VFR_Landmarks_Atlas", (  25,  175, 0)),
    ("SD_SeaWorld_Skytower",       CORE_TEX_DIR, "SD_VFR_Landmarks_Atlas", ( 125,  175, 0)),
    ("SD_MtSoledad_Cross",         CORE_TEX_DIR, "SD_VFR_Landmarks_Atlas", (-240,   15, 0)),
    ("SD_Scripps_Pier",            CORE_TEX_DIR, "SD_VFR_Landmarks_Atlas", (  40, -150, 0)),
    ("SD_Balboa_California_Tower", CORE_TEX_DIR, "SD_TAC_Batch2_Atlas",    (-240,  175, 0)),
    ("SD_Petco_Park",              CORE_TEX_DIR, "SD_TAC_Batch2_Atlas",    ( 280,    0, 0)),
    ("SD_Convention_Center",       CORE_TEX_DIR, "SD_TAC_Batch2_Atlas",    ( 280,  260, 0)),
    ("SD_Ocean_Beach_Pier",        CORE_TEX_DIR, "SD_TAC_Batch2_Atlas",    (-180, -260, 0)),
    ("SD_Crystal_Pier",            CORE_TEX_DIR, "SD_TAC_Batch2_Atlas",    ( 240, -200, 0)),
    ("SD_USS_Midway",              BAY_TEX_DIR,  "SD_BayTour_Atlas",       (-360,    0, 0)),
    ("SD_Hotel_Del_Coronado",      BAY_TEX_DIR,  "SD_BayTour_Atlas",       (-360,  220, 0)),
    ("SD_Point_Loma_Lighthouse",   BAY_TEX_DIR,  "SD_BayTour_Atlas",       (-240,  -95, 0)),
    ("SD_Coronado_Bridge",         BAY_TEX_DIR,  "SD_BayTour_Atlas",       (   0,  620, 0)),
]
mat_cache = {}
for name, tdir, tex_base, loc in gallery:
    bpy.ops.wm.obj_import(filepath=os.path.join(BASE_DIR, f"{name}.obj"), forward_axis="Y", up_axis="Z")
    obj = bpy.context.selected_objects[0]
    obj.name = name
    obj.location = loc
    key = (tdir, tex_base)
    if key not in mat_cache:
        mat_cache[key] = build_pbr_mat(f"{tex_base}_PBR", tdir, tex_base)
    obj.data.materials.clear()
    obj.data.materials.append(mat_cache[key])

setup_scene_day(ground_color=(0.14, 0.16, 0.13, 1.0), ground_z=0.0)
add_cam(loc=(0, -640, 310), tgt=(0, 60, 20), lens=30.0)
bpy.ops.object.light_add(type="SUN", location=(120, -120, 250))
bpy.context.active_object.data.energy = 3.5
for area in bpy.context.screen.areas:
    if area.type == "VIEW_3D":
        for sp in area.spaces:
            if sp.type == "VIEW_3D":
                sp.shading.type = "MATERIAL"
                sp.clip_end = 10000.0
showcase_out = os.path.join(BASE_DIR, "SanDiego_Showcase.blend")
bpy.ops.wm.save_as_mainfile(filepath=showcase_out)
print(f"Updated 16-landmark showcase: {showcase_out}", flush=True)
