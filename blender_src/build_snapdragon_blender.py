#!/usr/bin/env python3
"""
Blender Python (bpy) import & PBR setup script for Snapdragon Stadium (San Diego).
Licensed under the Apache License, Version 2.0 (see LICENSE).

Usage:
  blender --python blender_src/build_snapdragon_blender.py
"""
import os

try:
    import bpy
except ImportError:
    raise SystemExit("Run this script inside Blender: blender --python blender_src/build_snapdragon_blender.py")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
OBJ_PATH = os.path.join(BASE_DIR, "SD_Snapdragon_Stadium.obj")
TEX_DIR = os.path.abspath(os.path.join(BASE_DIR, "..", "scenery_pack", "SanDiego_VFR_Landmarks", "textures"))

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.wm.obj_import(filepath=OBJ_PATH, forward_axis="Y", up_axis="Z")

obj = bpy.context.selected_objects[0]
obj.name = "SD_Snapdragon_Stadium"

mat = bpy.data.materials.new(name="SD_Snapdragon_PBR")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links
bsdf = nodes.get("Principled BSDF")

alb_node = nodes.new("ShaderNodeTexImage")
alb_node.image = bpy.data.images.load(os.path.join(TEX_DIR, "SD_Snapdragon_Stadium.png"))
alb_node.location = (-500, 300)
links.new(alb_node.outputs["Color"], bsdf.inputs["Base Color"])

nml_img_node = nodes.new("ShaderNodeTexImage")
nml_img_node.image = bpy.data.images.load(os.path.join(TEX_DIR, "SD_Snapdragon_Stadium_NML.png"))
nml_img_node.image.colorspace_settings.name = "Non-Color"
nml_img_node.location = (-500, -50)

sep = nodes.new("ShaderNodeSeparateColor")
sep.location = (-250, -50)
links.new(nml_img_node.outputs["Color"], sep.inputs["Color"])
links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

inv = nodes.new("ShaderNodeMath")
inv.operation = "SUBTRACT"
inv.inputs[0].default_value = 1.0
inv.location = (-250, -220)
links.new(nml_img_node.outputs["Alpha"], inv.inputs[1])
links.new(inv.outputs["Value"], bsdf.inputs["Roughness"])

nml_map = nodes.new("ShaderNodeNormalMap")
nml_map.location = (-220, 80)
links.new(nml_img_node.outputs["Color"], nml_map.inputs["Color"])
links.new(nml_map.outputs["Normal"], bsdf.inputs["Normal"])

obj.data.materials.clear()
obj.data.materials.append(mat)

blend_out = os.path.join(BASE_DIR, "SD_Snapdragon_Stadium.blend")
bpy.ops.wm.save_as_mainfile(filepath=blend_out)
print(f"Saved Blender project: {blend_out}")
