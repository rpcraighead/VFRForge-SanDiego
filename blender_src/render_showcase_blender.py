#!/usr/bin/env python3
"""
Build ready-to-edit Blender 4.2 LTS .blend scenes (Temple, Snapdragon, and Showcase)
and render high-resolution Blender Cycles/EEVEE beauty shots for visual inspection.

Licensed under the Apache License, Version 2.0 (see LICENSE).
"""
import math
import os
import bpy

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TEX_DIR = os.path.abspath(os.path.join(BASE_DIR, "..", "scenery_pack", "SanDiego_VFR_Landmarks", "textures"))
ARTIFACT_DIR = r"C:\Users\rpcra\.gemini\antigravity-cli\brain\daa4a84c-625b-495a-852d-5ba0d4316570"


def build_xp12_pbr_material(name: str, tex_base: str, emission_strength: float = 0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    bsdf = nodes.get("Principled BSDF")

    alb = nodes.new("ShaderNodeTexImage")
    alb.image = bpy.data.images.load(os.path.join(TEX_DIR, f"{tex_base}.png"))
    alb.location = (-600, 320)
    links.new(alb.outputs["Color"], bsdf.inputs["Base Color"])

    nml_tex = nodes.new("ShaderNodeTexImage")
    nml_tex.image = bpy.data.images.load(os.path.join(TEX_DIR, f"{tex_base}_NML.png"))
    nml_tex.image.colorspace_settings.name = "Non-Color"
    nml_tex.location = (-600, -40)

    sep = nodes.new("ShaderNodeSeparateColor")
    sep.location = (-320, -40)
    links.new(nml_tex.outputs["Color"], sep.inputs["Color"])
    links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    inv = nodes.new("ShaderNodeMath")
    inv.operation = "SUBTRACT"
    inv.inputs[0].default_value = 1.0
    inv.location = (-320, -210)
    links.new(nml_tex.outputs["Alpha"], inv.inputs[1])
    links.new(inv.outputs["Value"], bsdf.inputs["Roughness"])

    # Combine R, G, and 1.0 for valid tangent-space normal map (since XP12 packs Metallic into B)
    comb = nodes.new("ShaderNodeCombineColor")
    comb.location = (-320, 120)
    comb.inputs["Blue"].default_value = 1.0
    links.new(sep.outputs["Red"], comb.inputs["Red"])
    links.new(sep.outputs["Green"], comb.inputs["Green"])

    nmap = nodes.new("ShaderNodeNormalMap")
    nmap.inputs["Strength"].default_value = 0.65
    nmap.location = (-140, 120)
    links.new(comb.outputs["Color"], nmap.inputs["Color"])
    links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    # Wire _LIT emission map
    lit_tex = nodes.new("ShaderNodeTexImage")
    lit_tex.image = bpy.data.images.load(os.path.join(TEX_DIR, f"{tex_base}_LIT.png"))
    lit_tex.location = (-600, -340)
    links.new(lit_tex.outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat


def setup_world(night: bool = False):
    scene = bpy.context.scene
    world = bpy.data.worlds.new("SD_World")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    if night:
        bg.inputs["Color"].default_value = (0.010, 0.018, 0.045, 1.0)
        bg.inputs["Strength"].default_value = 0.30
        scene.view_settings.exposure = 0.0
    else:
        sky = nt.nodes.new("ShaderNodeTexSky")
        sky.sky_type = "NISHITA"
        sky.sun_disc = True
        sky.sun_elevation = math.radians(34.0)
        sky.sun_rotation = math.radians(142.0)
        sky.air_density = 1.1
        sky.dust_density = 0.4
        sky.ozone_density = 2.0  # Deep San Diego coastal cobalt-blue sky!
        nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
        bg.inputs["Strength"].default_value = 0.22
        scene.view_settings.exposure = -1.75
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])


def add_ground_plane(size: float = 900.0, z: float = 0.0):
    bpy.ops.mesh.primitive_plane_add(size=size, location=(0.0, 0.0, z))
    plane = bpy.context.active_object
    plane.name = "Ground_Reference"
    mat = bpy.data.materials.new("Ground_Mat")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.14, 0.16, 0.12, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.94
    plane.data.materials.append(mat)
    return plane


def add_camera(loc, target, lens=42.0):
    bpy.ops.object.camera_add(location=loc)
    cam = bpy.context.active_object
    cam.data.lens = lens
    cam.data.clip_end = 5000.0
    direction = (
        target[0] - loc[0],
        target[1] - loc[1],
        target[2] - loc[2],
    )
    import mathutils
    rot_quat = mathutils.Vector(direction).to_track_quat("-Z", "Y")
    cam.rotation_euler = rot_quat.to_euler()
    bpy.context.scene.camera = cam
    return cam


def configure_cycles_fast(res_x=1440, res_y=900, samples=48):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 2
    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.resolution_percentage = 100
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"


def set_viewport_material_preview():
    for area in bpy.context.screen.areas:
        if area.type == "VIEW_3D":
            for space in area.spaces:
                if space.type == "VIEW_3D":
                    space.shading.type = "MATERIAL"
                    space.clip_end = 5000.0


def build_and_render_single(obj_name, obj_file, tex_base, blend_name, day_png, night_png, cam_loc, cam_tgt, lens=42.0):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.wm.obj_import(filepath=os.path.join(BASE_DIR, obj_file), forward_axis="Y", up_axis="Z")
    obj = bpy.context.selected_objects[0]
    obj.name = obj_name
    mat = build_xp12_pbr_material(f"{obj_name}_PBR", tex_base, emission_strength=0.0)
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    add_ground_plane(size=1200.0, z=0.0)
    setup_world(night=False)
    add_camera(cam_loc, cam_tgt, lens=lens)
    configure_cycles_fast(res_x=1280, res_y=800, samples=40)

    # Save clean editable .blend file (daytime)
    blend_path = os.path.join(BASE_DIR, blend_name)
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    print(f"Saved {blend_path}", flush=True)

    # Render Daytime Cycles beauty shot
    bpy.context.scene.render.filepath = day_png
    bpy.ops.render.render(write_still=True)
    print(f"Rendered {day_png}", flush=True)

    # Switch to Night + _LIT emission and render Night Cycles beauty shot
    setup_world(night=True)
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Emission Strength"].default_value = 2.6
    bpy.context.scene.render.filepath = night_png
    bpy.ops.render.render(write_still=True)
    print(f"Rendered {night_png}", flush=True)


def build_combined_showcase():
    """Save a combined .blend with BOTH landmarks nicely arranged so the user can orbit both live in Blender!"""
    bpy.ops.wm.read_factory_settings(use_empty=True)

    # Import San Diego Temple at origin
    bpy.ops.wm.obj_import(filepath=os.path.join(BASE_DIR, "SD_California_Temple.obj"), forward_axis="Y", up_axis="Z")
    temple = bpy.context.selected_objects[0]
    temple.name = "SanDiego_California_Temple"
    temple.location = (-110.0, 0.0, 0.0)
    t_mat = build_xp12_pbr_material("SD_Temple_PBR", "SD_California_Temple", emission_strength=0.0)
    temple.data.materials.clear()
    temple.data.materials.append(t_mat)

    # Import Snapdragon Stadium alongside it (130m East so both are visible side-by-side at true real-world scale!)
    bpy.ops.wm.obj_import(filepath=os.path.join(BASE_DIR, "SD_Snapdragon_Stadium.obj"), forward_axis="Y", up_axis="Z")
    stad = bpy.context.selected_objects[0]
    stad.name = "SD_Snapdragon_Stadium"
    stad.location = (80.0, 0.0, 0.0)
    s_mat = build_xp12_pbr_material("SD_Snapdragon_PBR", "SD_Snapdragon_Stadium", emission_strength=0.0)
    stad.data.materials.clear()
    stad.data.materials.append(s_mat)

    add_ground_plane(size=1600.0, z=0.0)
    setup_world(night=False)
    add_camera(loc=(-10.0, -320.0, 145.0), target=(0.0, 0.0, 22.0), lens=38.0)

    # Add Sun lamp for crisp viewport preview in Material Preview / Solid mode
    bpy.ops.object.light_add(type="SUN", location=(100.0, -100.0, 200.0))
    sun = bpy.context.active_object
    sun.data.energy = 3.5
    sun.rotation_euler = (math.radians(52), math.radians(15), math.radians(-35))

    set_viewport_material_preview()
    showcase_path = os.path.join(BASE_DIR, "SanDiego_Showcase.blend")
    bpy.ops.wm.save_as_mainfile(filepath=showcase_path)
    print(f"Saved combined showcase: {showcase_path}", flush=True)


if __name__ == "__main__":
    build_and_render_single(
        "SanDiego_California_Temple",
        "SD_California_Temple.obj",
        "SD_California_Temple",
        "SD_California_Temple.blend",
        os.path.join(ARTIFACT_DIR, "temple_blender_day.png"),
        os.path.join(ARTIFACT_DIR, "temple_blender_night.png"),
        cam_loc=(-66.0, -96.0, 32.0),
        cam_tgt=(0.0, 0.0, 26.0),
        lens=40.0,
    )
    build_and_render_single(
        "SD_Snapdragon_Stadium",
        "SD_Snapdragon_Stadium.obj",
        "SD_Snapdragon_Stadium",
        "SD_Snapdragon_Stadium.blend",
        os.path.join(ARTIFACT_DIR, "snapdragon_blender_day.png"),
        os.path.join(ARTIFACT_DIR, "snapdragon_blender_night.png"),
        cam_loc=(190.0, -215.0, 128.0),
        cam_tgt=(0.0, 4.0, 14.0),
        lens=36.0,
    )
    build_combined_showcase()
