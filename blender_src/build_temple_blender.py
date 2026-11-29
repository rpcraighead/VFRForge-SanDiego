#!/usr/bin/env python3
"""
Blender Python (bpy) import & PBR setup script for the San Diego California Temple.
Licensed under the Apache License, Version 2.0 (see LICENSE).

Usage:
  blender --python blender_src/build_temple_blender.py
or run inside Blender's Scripting workspace.
"""
import os

try:
    import bpy
except ImportError:
    raise SystemExit("Run this script inside Blender: blender --python blender_src/build_temple_blender.py")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
OBJ_PATH = os.path.join(BASE_DIR, "SD_California_Temple.obj")
TEX_DIR = os.path.abspath(os.path.join(BASE_DIR, "..", "scenery_pack", "SanDiego_VFR_Landmarks", "textures"))

# Clear default scene
bpy.ops.wm.read_factory_settings(use_empty=True)

# Import clean Wavefront OBJ (Z-up, meters)
bpy.ops.wm.obj_import(filepath=OBJ_PATH, forward_axis="Y", up_axis="Z")

obj = bpy.context.selected_objects[0]
obj.name = "SanDiego_California_Temple"

# Build Principled BSDF PBR material linked to our 2048x2048 Albedo + _NML + _LIT textures
mat = bpy.data.materials.new(name="SD_Temple_PBR")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links
bsdf = nodes.get("Principled BSDF")

alb_node = nodes.new("ShaderNodeTexImage")
alb_node.image = bpy.data.images.load(os.path.join(TEX_DIR, "SD_California_Temple.png"))
alb_node.location = (-500, 300)
links.new(alb_node.outputs["Color"], bsdf.inputs["Base Color"])

nml_img_node = nodes.new("ShaderNodeTexImage")
nml_img_node.image = bpy.data.images.load(os.path.join(TEX_DIR, "SD_California_Temple_NML.png"))
nml_img_node.image.colorspace_settings.name = "Non-Color"
nml_img_node.location = (-500, -50)

# Unpack XP12 _NML convention (B = Metallic, A = Glossiness = 1 - Roughness)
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

# Save ready-to-edit .blend file
blend_out = os.path.join(BASE_DIR, "SD_California_Temple.blend")
bpy.ops.wm.save_as_mainfile(filepath=blend_out)
print(f"Saved Blender project: {blend_out}")
