"""Procedural 3D builder for CAL FIRE OV-10A Bronco (Ramona Air Attack 330, N409DF).

Licensed under the Apache License, Version 2.0 (see LICENSE).

Generates 100% original procedural airframe geometry + 2048x2048 PBR textures:
  - objects/calfire/ramona_ov10a_330.png      (Albedo + Alpha)
  - objects/calfire/ramona_ov10a_330_nml.png  (Normal + Metalness + Glossiness)
  - objects/calfire/ramona_ov10a_330.obj      (Static X-Plane 12 OBJ8)
  - Ramona-330-Rendered.blend                 (Blender 5.3 scene, packed textures)
  - Ramona-330-Rendered.png                   (Cycles 1600x1000 hero render)

Run with:
  blender -b --python build_ramona_330.py
Optional env:
  RENDER_DIAGNOSTICS=1  to also render 6-view diagnostic sheet into build/realism-v4-views/
"""
import math
import os
import subprocess
import sys
from math import cos, pi, sin, sqrt
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parents[1]
sys.path.insert(0, str(SCRIPT_DIR))
import generate_ov10a_330_textures as uvlib

OBJ_DIR = REPO_ROOT / "scenery_pack/KRNM_Ramona_Regional/objects"
ALBEDO_PATH = OBJ_DIR / "krnm_calfire_ov10a_330.png"
NML_PATH = OBJ_DIR / "krnm_calfire_ov10a_330_nml.png"
OBJ_PATH = OBJ_DIR / "krnm_calfire_ov10a_330.obj"
BLEND_PATH = REPO_ROOT / "blender_src/KRNM_CALFIRE_OV10A_330.blend"
RENDER_PATH = REPO_ROOT / "docs/images/krnm/09_calfire_ov10a_330_bronco.png"

# Generate fresh 2048x2048 PBR textures via system python3 (PIL + numpy)
subprocess.run(["python3", str(SCRIPT_DIR / "generate_ov10a_330_textures.py")], check=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

air_col = bpy.data.collections.new("AIRCRAFT | Ramona Air Attack 330")
sc.collection.children.link(air_col)

# Track mesh objects split by blend bucket for X-Plane OBJ8 export
OPAQUE_OBJS = []
GLASS_OBJS = []


def link_air(obj, is_glass=False):
    for col in list(obj.users_collection):
        col.objects.unlink(obj)
    air_col.objects.link(obj)
    (GLASS_OBJS if is_glass else OPAQUE_OBJS).append(obj)
    return obj


# ---------------------------------------------------------------------------
# Cycles PBR Materials (using the exact same 2048x2048 atlas as X-Plane OBJ8)
# ---------------------------------------------------------------------------
img_albedo = bpy.data.images.load(str(ALBEDO_PATH))
img_albedo.colorspace_settings.name = "sRGB"
img_nml = bpy.data.images.load(str(NML_PATH))
img_nml.colorspace_settings.name = "Non-Color"


def build_pbr_material():
    m = bpy.data.materials.new("OV10A_PBR_Atlas")
    nt = m.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tex_col = nt.nodes.new("ShaderNodeTexImage")
    tex_col.image = img_albedo
    nt.links.new(tex_col.outputs["Color"], bsdf.inputs["Base Color"])

    tex_nml = nt.nodes.new("ShaderNodeTexImage")
    tex_nml.image = img_nml

    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(tex_nml.outputs["Color"], sep.inputs["Color"])

    # Reconstruct full tangent normal (R, G, 1.0) for Cycles Normal Map node
    comb = nt.nodes.new("ShaderNodeCombineColor")
    comb.inputs["Blue"].default_value = 1.0
    nt.links.new(sep.outputs["Red"], comb.inputs["Red"])
    nt.links.new(sep.outputs["Green"], comb.inputs["Green"])

    nml_node = nt.nodes.new("ShaderNodeNormalMap")
    nml_node.inputs["Strength"].default_value = 0.85
    nt.links.new(comb.outputs["Color"], nml_node.inputs["Color"])
    nt.links.new(nml_node.outputs["Normal"], bsdf.inputs["Normal"])

    # Blue channel of NML = Metalness
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    # Alpha channel of NML = Glossiness -> Roughness = 1 - Glossiness
    inv_r = nt.nodes.new("ShaderNodeMath")
    inv_r.operation = "SUBTRACT"
    inv_r.inputs[0].default_value = 1.0
    nt.links.new(tex_nml.outputs["Alpha"], inv_r.inputs[1])
    nt.links.new(inv_r.outputs["Value"], bsdf.inputs["Roughness"])

    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.18
        bsdf.inputs["Coat Roughness"].default_value = 0.12
    return m


def build_glass_material():
    m = bpy.data.materials.new("OV10A_Canopy_Glass")
    nt = m.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    mix_shad = nt.nodes.new("ShaderNodeMixShader")
    lp = nt.nodes.new("ShaderNodeLightPath")
    transp_shad = nt.nodes.new("ShaderNodeBsdfTransparent")
    transp_shad.inputs["Color"].default_value = (0.85, 0.90, 0.94, 1.0)

    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (0.10, 0.22, 0.28, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.04
    bsdf.inputs["IOR"].default_value = 1.49
    bsdf.inputs["Alpha"].default_value = 0.34
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.45
        bsdf.inputs["Coat Roughness"].default_value = 0.03

    nt.links.new(lp.outputs["Is Shadow Ray"], mix_shad.inputs["Fac"])
    nt.links.new(bsdf.outputs["BSDF"], mix_shad.inputs[1])
    nt.links.new(transp_shad.outputs["BSDF"], mix_shad.inputs[2])
    nt.links.new(mix_shad.outputs["Shader"], out.inputs["Surface"])
    return m


MAT_PBR = build_pbr_material()
MAT_GLASS = build_glass_material()


# ---------------------------------------------------------------------------
# UV-aware Procedural Mesh Primitives
# ---------------------------------------------------------------------------
def build_mesh(name, verts, faces, uv_func, smooth=True, is_glass=False, closed=True):
    """Create a mesh object with explicit per-loop UVs and verified outward normals."""
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    me.materials.append(MAT_GLASS if is_glass else MAT_PBR)

    if closed:
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.to_mesh(me)
        bm.free()

    uv_layer = me.uv_layers.new(name="UVMap")
    for poly in me.polygons:
        poly.use_smooth = smooth and len(poly.vertices) <= 4
        fn = poly.normal
        # Pass face centroid and normal to uv_func for smart side/top/bottom selection
        fc = poly.center
        for li in poly.loop_indices:
            vi = me.loops[li].vertex_index
            co = me.vertices[vi].co
            uv_layer.data[li].uv = uv_func(co, fc, fn)

    obj = bpy.data.objects.new(name, me)
    return link_air(obj, is_glass=is_glass)


def loft_rings(name, rings, uv_func, smooth=True, caps=True, is_glass=False):
    n = len(rings[0])
    assert all(len(r) == n for r in rings)
    verts = [p for ring in rings for p in ring]
    faces = []
    for i in range(len(rings) - 1):
        for a in range(n):
            b = (a + 1) % n
            faces.append((i * n + a, (i + 1) * n + a, (i + 1) * n + b, i * n + b))
    if caps:
        faces.append(tuple(reversed(range(n))))
        faces.append(tuple(range(len(verts) - n, len(verts))))
    return build_mesh(name, verts, faces, uv_func, smooth=smooth, is_glass=is_glass, closed=caps)


def tube_uv(name, pts, r, uv_reg, sides=10, cap_ends=True):
    rings = []
    for i, p in enumerate(pts):
        p = Vector(p)
        p0 = Vector(pts[max(i - 1, 0)])
        p1 = Vector(pts[min(i + 1, len(pts) - 1)])
        d = (p1 - p0)
        if d.length < 1e-8:
            d = Vector((0, 1, 0))
        d.normalize()
        guide = Vector((0, 0, 1)) if abs(d.z) < 0.9 else Vector((1, 0, 0))
        a = d.cross(guide).normalized()
        b = d.cross(a).normalized()
        rad = r[i] if isinstance(r, (list, tuple)) else r
        rings.append([p + rad * (cos(j * 2 * pi / sides) * a + sin(j * 2 * pi / sides) * b) for j in range(sides)])
    cuv = uvlib.region_center_uv(uv_reg)
    return loft_rings(name, rings, lambda co, fc, fn: cuv, smooth=True, caps=cap_ends)


def box_uv(name, center, size, uv_reg, rot_euler=(0, 0, 0)):
    cx, cy, cz = center
    sx, sy, sz = size
    hx, hy, hz = sx * 0.5, sy * 0.5, sz * 0.5
    raw = [
        Vector((-hx, -hy, -hz)), Vector((hx, -hy, -hz)), Vector((hx, hy, -hz)), Vector((-hx, hy, -hz)),
        Vector((-hx, -hy, hz)), Vector((hx, -hy, hz)), Vector((hx, hy, hz)), Vector((-hx, hy, hz)),
    ]
    from mathutils import Euler
    mat_r = Euler(rot_euler, "XYZ").to_matrix()
    verts = [Vector(center) + (mat_r @ v) for v in raw]
    faces = [
        (0, 3, 2, 1), (4, 5, 6, 7),
        (0, 1, 5, 4), (2, 3, 7, 6),
        (1, 2, 6, 5), (3, 0, 4, 7),
    ]
    if callable(uv_reg):
        uf = uv_reg
    else:
        cuv = uvlib.region_center_uv(uv_reg)
        uf = lambda co, fc, fn: cuv
    return build_mesh(name, verts, faces, uf, smooth=False, closed=True)


def slab_shell(name, pts, offset, uv_reg, smooth=False):
    v = [Vector(p) for p in pts]
    n = len(v)
    off = Vector(offset)
    verts = v + [p + off for p in v]
    faces = [tuple(range(n)), tuple(reversed(range(n, 2 * n)))]
    faces += [(j, (j + 1) % n, (j + 1) % n + n, j + n) for j in range(n)]
    cuv = uvlib.region_center_uv(uv_reg)
    return build_mesh(name, verts, faces, lambda co, fc, fn: cuv, smooth=smooth, closed=True)


def axial_lathe(name, x, y, z, profile, uv_reg, segs=24, axis="x"):
    rings = []
    for v, r in profile:
        if axis == "x":
            rings.append([(x + v, y + r * cos(2 * pi * j / segs), z + r * sin(2 * pi * j / segs)) for j in range(segs)])
        elif axis == "y":
            rings.append([(x + r * cos(2 * pi * j / segs), y + v, z + r * sin(2 * pi * j / segs)) for j in range(segs)])
        else:
            rings.append([(x + r * cos(2 * pi * j / segs), y + r * sin(2 * pi * j / segs), z + v) for j in range(segs)])
    if callable(uv_reg):
        uf = uv_reg
    else:
        cuv = uvlib.region_center_uv(uv_reg)
        uf = lambda co, fc, fn: cuv
    return loft_rings(name, rings, uf, smooth=True, caps=True)


# ---------------------------------------------------------------------------
# 1. CENTRAL FUSELAGE POD (Flat-Bottomed No-Sponson CAL FIRE Configuration)
# ---------------------------------------------------------------------------
def superellipse_ring(y, hw, z_bot, z_top, exp_bot=3.4, exp_top=2.4, n=36, xc=0.0):
    """Create a ring with flat belly, vertical slab sides, and rounded chines/crown."""
    z_mid = 0.5 * (z_bot + z_top)
    hh = max(0.005, 0.5 * (z_top - z_bot))
    pts = []
    for k in range(n):
        a = 2.0 * pi * k / n
        ca, sa = cos(a), sin(a)
        p_exp = exp_top if sa >= 0 else exp_bot
        inv = 1.0 / p_exp
        px = xc + hw * (abs(ca) ** (2.0 * inv)) * (1 if ca >= 0 else -1)
        pz = z_mid + hh * (abs(sa) ** (2.0 * inv)) * (1 if sa >= 0 else -1)
        pts.append((px, y, pz))
    return pts


# Stations (y, hw, z_bot, z_top, exp_bot, exp_top) from aft cargo pod to blunt nose
POD_STATIONS = [
    (-2.35, 0.015, 1.84, 1.90, 2.0, 2.0),
    (-2.28, 0.105, 1.73, 2.00, 2.2, 2.0),
    (-2.05, 0.235, 1.54, 2.18, 2.4, 2.1),
    (-1.60, 0.360, 1.32, 2.38, 2.7, 2.2),
    (-1.05, 0.440, 1.13, 2.54, 3.1, 2.4),
    (-0.45, 0.482, 1.02, 2.66, 3.6, 2.8),
    (0.05,  0.485, 1.00, 2.79, 3.8, 3.0),
    (0.85,  0.485, 1.00, 2.84, 3.8, 3.0),
    (1.42,  0.485, 1.00, 2.72, 3.8, 2.8),
    (1.62,  0.485, 1.00, 2.34, 3.8, 3.0),
    (2.35,  0.485, 1.01, 2.18, 3.8, 3.2),
    (3.35,  0.485, 1.03, 2.01, 3.8, 3.2),
    (4.25,  0.474, 1.05, 1.89, 3.6, 3.0),
    (4.78,  0.446, 1.07, 1.84, 3.4, 2.6),
    (5.22,  0.382, 1.10, 1.74, 3.0, 2.2),
    (5.58,  0.285, 1.15, 1.60, 2.5, 2.0),
    (5.82,  0.175, 1.22, 1.48, 2.2, 2.0),
    (5.91,  0.095, 1.27, 1.41, 2.0, 2.0),
    (5.93,  0.045, 1.30, 1.37, 2.0, 2.0),
]

pod_rings = [superellipse_ring(*row) for row in POD_STATIONS]
loft_rings(
    "Central_Fuselage_Pod",
    pod_rings,
    lambda co, fc, fn: uvlib.map_fuselage_uv(co.y, co.z, fc.x),
    smooth=True,
    caps=True,
)

# Recessed nose landing light (flush embedded bezel + dish + lens) & starboard pitot boom
axial_lathe(
    "Nose_Landing_Light_Bezel",
    0.0, 5.895, 1.335,
    [(0.0, 0.082), (0.048, 0.078), (0.058, 0.062)],
    "ALLOY_METAL",
    segs=20,
    axis="y",
)
axial_lathe(
    "Nose_Landing_Light_Lens",
    0.0, 5.938, 1.335,
    [(0.0, 0.062), (0.012, 0.048), (0.018, 0.004)],
    "LIGHT_WHITE",
    segs=18,
    axis="y",
)
tube_uv(
    "Nose_Pitot_Boom",
    [(0.11, 5.86, 1.445), (0.11, 6.18, 1.45), (0.11, 6.48, 1.45)],
    [0.013, 0.009, 0.005],
    "ALLOY_METAL",
    sides=8,
)

# Smoothly tapered wing-root fillets fairing central torso into high wing
for sgn in (-1, 1):
    fillet_rings = []
    for y_f, dx, z_b, z_t in [
        (1.74, 0.005, 2.55, 2.63),
        (1.32, 0.11, 2.46, 2.74),
        (0.75, 0.16, 2.40, 2.76),
        (0.15, 0.12, 2.40, 2.70),
        (-0.34, 0.005, 2.48, 2.55),
    ]:
        x0 = sgn * 0.46
        x1 = sgn * (0.475 + dx)
        if sgn < 0:
            ring = [(x0, y_f, z_b), (x1, y_f, z_b + 0.03), (x1, y_f, z_t - 0.02), (x0, y_f, z_t)]
        else:
            ring = [(x0, y_f, z_t), (x1, y_f, z_t - 0.02), (x1, y_f, z_b + 0.03), (x0, y_f, z_b)]
        fillet_rings.append(ring)
    loft_rings(
        f"Wing_Root_Fillet_{'R' if sgn > 0 else 'L'}",
        fillet_rings,
        lambda co, fc, fn: uvlib.region_center_uv("GLOSS_WHITE"),
        smooth=True,
        caps=True,
    )


# ---------------------------------------------------------------------------
# 2. BULGED GREENHOUSE CANOPY, 3-PANE WINDSHIELD & TANDEM COCKPIT INTERIOR
# ---------------------------------------------------------------------------
# Canopy stations: (y, hw_sill, hw_bulge, z_sill, z_crown)
CANOPY_STATIONS = [
    (1.45, 0.485, 0.515, 2.36, 2.85),  # Aft bulkhead under wing LE
    (1.85, 0.485, 0.538, 2.28, 2.90),  # Aft quarter-glass bow
    (2.26, 0.485, 0.550, 2.21, 2.93),
    (2.68, 0.485, 0.556, 2.13, 2.94),  # Mid cockpit divider arch
    (3.16, 0.485, 0.555, 2.05, 2.94),
    (3.65, 0.485, 0.552, 1.98, 2.92),  # Front door / quarter-glass bow
    (3.88, 0.481, 0.544, 1.945, 2.89),
    (4.10, 0.476, 0.532, 1.91, 2.85),  # Windshield header arch
]

# Smooth 21-point bulged arch profile (b_fac, pz_norm, x_fac)
# Starboard sill (0) -> crown (10) -> port sill (20); flat pane indices = 8..12
ARCH_SPEC = [
    (0.00, 0.00,  1.00),   # 0: stbd sill
    (0.70, 0.11,  1.00),   # 1
    (0.96, 0.23,  1.00),   # 2
    (1.00, 0.36,  0.99),   # 3: peak outward bulge
    (0.91, 0.50,  0.96),   # 4
    (0.73, 0.64,  0.90),   # 5
    (0.49, 0.77,  0.81),   # 6
    (0.24, 0.88,  0.69),   # 7
    (0.00, 0.955, 0.54),   # 8: A-pillar / flat-pane edge (stbd)
    (-0.18, 0.988, 0.27),  # 9: roof mid-right
    (-0.28, 1.00, 0.00),   # 10: crown center
    (-0.18, 0.988, -0.27), # 11: roof mid-left
    (0.00, 0.955, -0.54),  # 12: A-pillar / flat-pane edge (port)
    (0.24, 0.88, -0.69),   # 13
    (0.49, 0.77, -0.81),   # 14
    (0.73, 0.64, -0.90),   # 15
    (0.91, 0.50, -0.96),   # 16
    (1.00, 0.36, -0.99),   # 17: peak outward bulge
    (0.96, 0.23, -1.00),   # 18
    (0.70, 0.11, -1.00),   # 19
    (0.00, 0.00, -1.00),   # 20: port sill
]


def canopy_ring(y, hw_sill, hw_bulge, z_sill, z_crown, expand=0.0):
    pts = []
    for b_fac, pz_n, x_fac in ARCH_SPEC:
        if b_fac >= 0:
            w = hw_sill + b_fac * (hw_bulge - hw_sill)
            x = w * x_fac
        else:
            x = hw_sill * x_fac
        z = z_sill + (z_crown - z_sill) * pz_n
        if expand != 0.0:
            n_dir = Vector((x, 0.0, z - z_sill)).normalized()
            p = Vector((x, y, z)) + expand * n_dir
            pts.append((p.x, p.y, p.z))
        else:
            pts.append((x, y, z))
    return pts


def windshield_ring(t, expand=0.0):
    hdr = [Vector(p) for p in canopy_ring(*CANOPY_STATIONS[-1], expand=expand)]
    sill_y = 4.78
    sill_z = 1.84
    hw_nose = 0.446 + expand
    sill_pts = []
    for k, (_, _, x_fac) in enumerate(ARCH_SPEC):
        if 8 <= k <= 12:
            frac = (k - 10) / 2.0
            x = (0.252 + expand * 0.5) * (-frac)
            z = sill_z + expand * 0.6
            y = sill_y + expand * 0.7
        else:
            side = 1.0 if k < 8 else -1.0
            dist_from_apillar = abs(x_fac) - 0.54
            u = max(0.0, min(1.0, dist_from_apillar / 0.46))
            x = side * (0.252 + u * (hw_nose - 0.252))
            y = sill_y - 0.26 * (u ** 1.3) + expand * 0.6
            z = sill_z + 0.03 * u + expand * 0.4
        sill_pts.append(Vector((x, y, z)))

    k_bow = sin(pi * t)
    ring = []
    for j, (a, b) in enumerate(zip(hdr, sill_pts)):
        q = a.lerp(b, t)
        if j < 8 or j > 12:
            side = 1.0 if j < 8 else -1.0
            edge = max(0.0, (abs(ARCH_SPEC[j][2]) - 0.54) / 0.46)
            q.x += side * 0.036 * k_bow * edge
            q.y += 0.056 * k_bow * edge
            q.z += 0.040 * k_bow * edge
        ring.append((q.x, q.y, q.z))
    return ring


ws_steps = (0.0, 0.14, 0.28, 0.43, 0.58, 0.73, 0.87, 1.0)
glass_rings = [canopy_ring(*row) for row in CANOPY_STATIONS] + [windshield_ring(t) for t in ws_steps[1:]]

n_arch = len(ARCH_SPEC)
g_verts = [p for r in glass_rings for p in r]
g_faces = []
for i in range(len(glass_rings) - 1):
    for j in range(n_arch - 1):
        g_faces.append((i * n_arch + j, (i + 1) * n_arch + j, (i + 1) * n_arch + j + 1, i * n_arch + j + 1))

c_glass_uv = uvlib.region_center_uv("CANOPY_GLASS")
build_mesh(
    "Canopy_Bulged_Glazing",
    g_verts,
    g_faces,
    lambda co, fc, fn: c_glass_uv,
    smooth=True,
    is_glass=True,
    closed=False,
)

gl_obj = bpy.data.objects["Canopy_Bulged_Glazing"]
bm = bmesh.new()
bm.from_mesh(gl_obj.data)
center_ref = Vector((0.0, 3.0, 2.0))
for f in bm.faces:
    fc = f.calc_center_median()
    if f.normal.dot(fc - center_ref) < 0:
        f.normal_flip()
bm.to_mesh(gl_obj.data)
bm.free()
gl_obj.data.update()

# Smooth slim structural canopy framing (NO center windshield mullion)
for idx_sill, lbl in [(0, "R"), (n_arch - 1, "L")]:
    pts = [canopy_ring(*row, expand=0.008)[idx_sill] for row in CANOPY_STATIONS] + [
        windshield_ring(t, expand=0.008)[idx_sill] for t in ws_steps[1:]
    ]
    tube_uv(f"Canopy_Sill_Rail_{lbl}", pts, 0.018, "GLOSS_WHITE", sides=10)

for idx_st, rad, lbl in [
    (0, 0.019, "Aft_Bulkhead_Bow"),
    (1, 0.015, "Rear_Quarter_Bow"),
    (3, 0.019, "Center_Cockpit_Arch"),
    (5, 0.016, "Front_Door_Bow"),
    (7, 0.021, "Windshield_Header_Arch"),
]:
    tube_uv(f"Canopy_{lbl}", canopy_ring(*CANOPY_STATIONS[idx_st], expand=0.010), rad, "GLOSS_WHITE", sides=10, cap_ends=False)

for idx_rail, rad, lbl in [(10, 0.021, "Center_Spine_Rail"), (7, 0.014, "Door_Hinge_R"), (13, 0.014, "Door_Hinge_L")]:
    pts = [canopy_ring(*row, expand=0.010)[idx_rail] for row in CANOPY_STATIONS]
    tube_uv(f"Canopy_{lbl}", pts, rad, "GLOSS_WHITE", sides=10)

for idx_ap, lbl in [(8, "R"), (12, "L")]:
    pts = [windshield_ring(t, expand=0.012)[idx_ap] for t in ws_steps]
    tube_uv(f"Windshield_APillar_{lbl}", pts, 0.019, "GLOSS_WHITE", sides=12)

tube_uv("Windshield_Lower_Frame", windshield_ring(1.0, expand=0.008), 0.016, "GLOSS_WHITE", sides=10, cap_ends=False)
tube_uv(
    "Windshield_Wiper",
    [(-0.225, 4.77, 1.875), (-0.205, 4.55, 2.22), (-0.190, 4.435, 2.40)],
    0.008,
    "GLOSS_BLACK",
    sides=6,
)

# Contoured Tandem Cockpit Interior (visible through tinted glass)
box_uv("Cockpit_Floor_Tub", (0.0, 3.05, 1.88), (0.74, 3.00, 0.12), "MATTE_DARK")
box_uv("Cockpit_Console_L", (-0.33, 3.05, 2.02), (0.13, 2.75, 0.22), "MATTE_DARK")
box_uv("Cockpit_Console_R", (0.33, 3.05, 2.02), (0.13, 2.75, 0.22), "MATTE_DARK")
box_uv("Cockpit_Rear_Bulkhead", (0.0, 1.56, 2.34), (0.80, 0.08, 0.80), "MATTE_DARK")

# Rounded glare shields & avionics panels
axial_lathe("Front_Glare_Shield", 0.0, 4.24, 2.13, [(-0.25, 0.02), (-0.18, 0.12), (0.18, 0.12), (0.25, 0.02)], "MATTE_DARK", segs=14, axis="x")
box_uv("Front_Instrument_Panel", (0.0, 4.10, 2.03), (0.50, 0.10, 0.24), "INST_PANEL", rot_euler=(-0.22, 0, 0))
axial_lathe("Rear_Glare_Shield", 0.0, 2.98, 2.29, [(-0.23, 0.02), (-0.16, 0.10), (0.16, 0.10), (0.23, 0.02)], "MATTE_DARK", segs=14, axis="x")
box_uv("Rear_Instrument_Panel", (0.0, 2.88, 2.19), (0.48, 0.09, 0.22), "INST_PANEL", rot_euler=(-0.20, 0, 0))

# Sculpted ergonomic tandem crew seats (rounded backrest, tapered headrest + CAL FIRE trim)
for lbl, y_s, z_s in [("Pilot", 3.45, 2.01), ("Observer", 2.28, 2.12)]:
    box_uv(f"Seat_{lbl}_Pan", (0.0, y_s + 0.10, z_s), (0.38, 0.40, 0.09), "MATTE_DARK")
    def seat_uv(co, fc, fn, z0=z_s, z1=z_s + 0.62):
        v_loc = (co.z - z0) / (z1 - z0)
        return uvlib.region_uv("COCKPIT_SEAT", 0.5, v_loc, pad_px=4.0)
    seat_rings = [
        superellipse_ring(y_s - 0.09, 0.185, z_s + 0.02, z_s + 0.14, 2.4, 2.4, n=16),
        superellipse_ring(y_s - 0.12, 0.195, z_s + 0.20, z_s + 0.34, 2.4, 2.4, n=16),
        superellipse_ring(y_s - 0.15, 0.175, z_s + 0.38, z_s + 0.50, 2.2, 2.2, n=16),
        superellipse_ring(y_s - 0.17, 0.120, z_s + 0.50, z_s + 0.62, 2.0, 2.0, n=16),
    ]
    # Reorient seat rings vertically (thin in Y, wide in X) by building direct backrest loft
    back_rings = []
    for yb, hw_b, zb_c, hy_b in [
        (y_s - 0.08, 0.185, z_s + 0.05, 0.055),
        (y_s - 0.11, 0.195, z_s + 0.24, 0.058),
        (y_s - 0.14, 0.175, z_s + 0.44, 0.052),
        (y_s - 0.16, 0.115, z_s + 0.57, 0.048),
        (y_s - 0.165, 0.095, z_s + 0.63, 0.040),
    ]:
        back_rings.append([(hw_b * cos(2 * pi * k / 16), yb + hy_b * sin(2 * pi * k / 16), zb_c) for k in range(16)])
    loft_rings(f"Seat_{lbl}_Backrest", back_rings, seat_uv, smooth=True, caps=True)
    tube_uv(f"Control_Stick_{lbl}", [(0.0, y_s + 0.24, z_s + 0.03), (0.0, y_s + 0.27, z_s + 0.28)], 0.014, "GLOSS_BLACK", sides=6)


# ---------------------------------------------------------------------------
# 3. HIGH WING (NACA 64A315, 12.192m span, 2.22m chord, +3.0 deg incidence)
# ---------------------------------------------------------------------------
def naca_64a315_points(n_half=16):
    """Generate closed 32-point cambered 15% thick semi-laminar NACA 64A315 profile.

    u in [0, 1] from LE (0) to TE (1). Returns list starting at LE, over upper surface
    to TE, and back along lower surface to LE.
    """
    pts_u = []
    pts_l = []
    for k in range(n_half + 1):
        # Cosine clustering for smooth LE curvature
        theta = pi * k / n_half
        u = 0.5 * (1.0 - cos(theta))
        # Thickness peaking near 38% chord (~15% thickness)
        yt = 5.0 * 0.15 * (
            0.2969 * sqrt(max(u, 0.0))
            - 0.1260 * u
            - 0.3516 * (u ** 2)
            + 0.2843 * (u ** 3)
            - 0.1015 * (u ** 4)
        )
        # Shift thickness peak slightly aft toward 38% for 6-series feel
        yt *= (0.94 + 0.14 * sin(pi * (u ** 0.75)))
        # Mild aft-loaded camber (cl_i ~ 0.3)
        yc = 0.022 * sin(pi * (u ** 0.85))
        pts_u.append((u, yc + yt))
        pts_l.append((u, yc - yt))
    # Combine LE -> upper -> TE -> lower (excluding duplicate LE & TE)
    return pts_u + pts_l[-2:0:-1]


AF_WING = naca_64a315_points(16)
INCIDENCE = math.radians(3.0)


def wing_ring(x, y_le, chord, z_le, thick_scale=1.0):
    ring = []
    c_i, s_i = cos(INCIDENCE), sin(INCIDENCE)
    for u, v in AF_WING:
        dx_local = chord * u
        dz_local = chord * v * thick_scale
        # Rotate by +3 deg nose-up (LE up, TE down)
        y = y_le - (dx_local * c_i + dz_local * s_i)
        z = z_le + (dz_local * c_i - dx_local * s_i)
        ring.append((x, y, z))
    return ring


# Semi-span stations: constant 2.22m chord out to 5.80m, then sculpted rounded fiberglass tips to 6.096m
WING_SEMI = [
    (0.00,  1.85, 2.22, 2.62, 1.00),
    (1.80,  1.85, 2.22, 2.62, 1.00),
    (2.65,  1.85, 2.22, 2.62, 1.00),
    (4.60,  1.85, 2.22, 2.62, 1.00),
    (5.80,  1.84, 2.20, 2.62, 0.96),
    (5.94,  1.79, 2.02, 2.61, 0.78),
    (6.04,  1.66, 1.66, 2.59, 0.48),
    (6.096, 1.44, 1.12, 2.57, 0.16),
]
WING_STATIONS = [(-x, y, c, z, ts) for x, y, c, z, ts in WING_SEMI[:0:-1]] + WING_SEMI
wing_rings = [wing_ring(*st) for st in WING_STATIONS]

loft_rings(
    "High_Wing_NACA64A315",
    wing_rings,
    lambda co, fc, fn: uvlib.map_wing_uv(co.x, co.y, top=(fn.z >= 0)),
    smooth=True,
    caps=True,
)

# Underwing flap-track hinge canoes (4 per side: 2 inboard, 2 outboard) + wingtip lights + static wicks
for sgn in (-1, 1):
    for cx_f in (0.82, 1.56, 2.78, 3.62):
        axial_lathe(
            f"Flap_Track_Canoe_{'R' if sgn > 0 else 'L'}_{cx_f:.2f}",
            sgn * cx_f, -0.05, 2.40,
            [(-0.42, 0.008), (-0.28, 0.030), (0.05, 0.036), (0.34, 0.022), (0.44, 0.006)],
            "GLOSS_WHITE",
            segs=10,
            axis="y",
        )
    # Recessed Wingtip Navigation Light (red port, green stbd) + White trailing strobe
    axial_lathe(
        f"Wingtip_Nav_Light_{'R' if sgn > 0 else 'L'}",
        sgn * 6.085, 1.25, 2.565,
        [(-0.08, 0.008), (0.0, 0.032), (0.08, 0.008)],
        "LIGHT_GREEN" if sgn > 0 else "LIGHT_RED",
        segs=10,
        axis="y",
    )
    axial_lathe(
        f"Wingtip_Strobe_{'R' if sgn > 0 else 'L'}",
        sgn * 6.085, 0.42, 2.525,
        [(-0.05, 0.006), (0.0, 0.024), (0.05, 0.006)],
        "LIGHT_WHITE",
        segs=8,
        axis="y",
    )
    # Trailing-edge static discharge wicks on outer wing
    for wx_wick in (4.20, 5.15, 5.75):
        tube_uv(
            f"Wing_Static_Wick_{'R' if sgn > 0 else 'L'}_{wx_wick:.2f}",
            [(sgn * wx_wick, -0.36, 2.50), (sgn * wx_wick, -0.52, 2.495)],
            0.004,
            "GLOSS_BLACK",
            sides=5,
        )


# ---------------------------------------------------------------------------
# 4. ENGINE NACELLES, BROW AIR INTAKES, OUTBOARD EXHAUSTS & TAILBOOMS
# ---------------------------------------------------------------------------
# Stations (y, hw, z_bot, z_top, exp_bot, exp_top)
BOOM_STATIONS = [
    (-6.05, 0.018, 2.38, 2.48, 2.0, 2.0),
    (-5.78, 0.078, 2.28, 2.55, 2.2, 2.1),
    (-5.15, 0.128, 2.20, 2.55, 2.2, 2.1),
    (-4.20, 0.175, 2.11, 2.55, 2.2, 2.1),
    (-3.10, 0.222, 2.01, 2.55, 2.3, 2.2),
    (-2.00, 0.268, 1.88, 2.56, 2.4, 2.3),
    (-1.25, 0.320, 1.72, 2.58, 2.5, 2.4),
    (-0.60, 0.378, 1.58, 2.68, 2.7, 2.5),
    (-0.20, 0.402, 1.54, 2.74, 2.9, 2.6),
    (0.55,  0.412, 1.53, 2.78, 3.0, 2.7),
    (1.30,  0.408, 1.55, 2.75, 2.9, 2.7),
    (1.88,  0.372, 1.62, 2.66, 2.6, 2.5),
    (2.22,  0.310, 1.74, 2.52, 2.3, 2.2),
    (2.44,  0.222, 1.90, 2.34, 2.0, 2.0),
]

PROP_CTR_Z = 2.12
PROP_CTR_Y = 2.45
BOOM_X = 2.222

for sgn in (-1, 1):
    xc = sgn * BOOM_X
    lbl = "R" if sgn > 0 else "L"
    b_rings = [superellipse_ring(*row, n=28, xc=xc) for row in BOOM_STATIONS]

    def boom_uv_fn(co, fc, fn, s=sgn, x_c=xc):
        is_outboard = (fc.x - x_c) * s >= -0.02
        return uvlib.map_boom_uv(co.y, co.z, s, outboard=is_outboard)

    loft_rings(f"Nacelle_Tailboom_{lbl}", b_rings, boom_uv_fn, smooth=True, caps=True)

    # Iconic Garrett T76 BROW AIR INTAKE ABOVE SPINNER (Z=2.32..2.64, Y=1.85..2.48)
    brow_rings = [
        superellipse_ring(1.85, 0.21, 2.42, 2.71, 2.4, 2.4, n=20, xc=xc),
        superellipse_ring(2.14, 0.195, 2.38, 2.69, 2.4, 2.4, n=20, xc=xc),
        superellipse_ring(2.38, 0.175, 2.34, 2.64, 2.5, 2.5, n=20, xc=xc),
        superellipse_ring(2.47, 0.160, 2.35, 2.61, 2.6, 2.6, n=20, xc=xc),
    ]
    loft_rings(
        f"Brow_Intake_Cowl_{lbl}",
        brow_rings,
        lambda co, fc, fn, s=sgn: uvlib.map_boom_uv(co.y, co.z, s, outboard=False),
        smooth=True,
        caps=True,
    )
    # Dark recessed intake mouth & horizontal splitter vane
    box_uv(f"Brow_Intake_Cavity_{lbl}", (xc, 2.472, 2.48), (0.24, 0.05, 0.16), "MATTE_DARK")
    box_uv(f"Brow_Intake_Splitter_{lbl}", (xc, 2.478, 2.48), (0.26, 0.06, 0.018), "GLOSS_WHITE")

    # Small recessed lower-inboard oil-cooler scoop (visible in 49870857073.jpg)
    box_uv(f"Oil_Cooler_Scoop_{lbl}", (xc - sgn * 0.25, 2.15, 1.94), (0.09, 0.22, 0.10), "GLOSS_BLACK")
    box_uv(f"Oil_Cooler_Face_{lbl}", (xc - sgn * 0.25, 2.26, 1.94), (0.06, 0.03, 0.07), "MATTE_DARK")

    # SINGLE SCULPTED OUTBOARD EXHAUST STACK per nacelle (tucked shroud + open aft bore)
    tube_uv(
        f"Outboard_Exhaust_Pipe_{lbl}",
        [(xc + sgn * 0.31, 1.15, 2.12), (xc + sgn * 0.395, 1.00, 2.115), (xc + sgn * 0.44, 0.80, 2.10)],
        [0.078, 0.072, 0.066],
        "EXHAUST_METAL",
        sides=14,
    )
    axial_lathe(
        f"Outboard_Exhaust_Bore_{lbl}",
        xc + sgn * 0.442, 0.795, 2.10,
        [(-0.01, 0.048), (0.015, 0.048)],
        "MATTE_DARK",
        segs=12,
        axis="y",
    )

    # Dark recessed main wheel bay pocket under nacelle
    box_uv(f"Main_Wheel_Bay_{lbl}", (xc, 0.38, 1.54), (0.38, 1.15, 0.08), "MATTE_DARK")


# ---------------------------------------------------------------------------
# 5. POINTED OGIVE SPINNERS & COUNTER-ROTATING 3-BLADE PROPELLERS
# ---------------------------------------------------------------------------
for sgn in (-1, 1):
    xc = sgn * BOOM_X
    lbl = "R" if sgn > 0 else "L"

    # Pointed ogive gloss-black spinner (0.46m long, base r=0.22m)
    spin_prof = []
    for k in range(13):
        t = k / 12.0  # 0 at backplate, 1 at tip
        vy = 2.43 + t * 0.46
        r = 0.222 * ((1.0 - (t ** 1.45)) ** 0.62)
        spin_prof.append((vy - PROP_CTR_Y, max(0.005, r)))
    axial_lathe(f"Ogive_Spinner_{lbl}", xc, PROP_CTR_Y, PROP_CTR_Z, spin_prof, "GLOSS_BLACK", segs=24, axis="y")

    # 3 broad-chord counter-rotating Hamilton Standard blades (D = 2.59m -> R = 1.295m)
    for j in range(3):
        ang = 2.0 * pi * j / 3.0 + (0.28 if sgn > 0 else -0.28)
        ur = Vector((sin(ang), 0.0, cos(ang)))
        ut = Vector((cos(ang), 0.0, -sin(ang)))
        ctr = Vector((xc, 2.57, PROP_CTR_Z))

        # Stations (radial_m, half_chord_m, half_thick_m, pitch_deg)
        # Counter-rotating: flip pitch sign by sgn so port & stbd mirror aerodynamically
        blade_st = [
            (0.16, 0.046, 0.042, 42.0),
            (0.32, 0.082, 0.032, 34.0),
            (0.55, 0.106, 0.022, 26.0),
            (0.82, 0.108, 0.015, 20.0),
            (1.06, 0.098, 0.011, 16.0),
            (1.22, 0.082, 0.008, 13.5),
            (1.285, 0.056, 0.006, 12.0),
            (1.298, 0.020, 0.003, 11.5),
        ]
        b_rings = []
        for r_d, hc, ht, p_deg in blade_st:
            pitch = sgn * math.radians(p_deg)
            cp, sp = cos(pitch), sin(pitch)
            chord_dir = ut * cp + Vector((0, 1, 0)) * sp
            thick_dir = Vector((0, 1, 0)) * cp - ut * sp
            ring = []
            for k in range(12):
                th = 2.0 * pi * k / 12.0
                # Airfoil-like blade cross section
                xc_b = hc * cos(th)
                yt_b = ht * sin(th) * (1.0 - 0.25 * cos(th))
                ring.append(ctr + ur * r_d + chord_dir * xc_b + thick_dir * yt_b)
            b_rings.append(ring)

        def prop_uv_fn(co, fc, fn, c_hub=ctr):
            r_pos = (co - c_hub).length
            t_r = (r_pos - 0.16) / (1.30 - 0.16)
            return uvlib.region_uv("PROP_BLADE", t_r, 0.5, pad_px=4.0)

        loft_rings(f"Prop_Blade_{lbl}_{j}", b_rings, prop_uv_fn, smooth=True, caps=True)


# ---------------------------------------------------------------------------
# 6. TWIN VERTICAL FINS, DORSAL FILLETS, BULLET CAPS & HIGH HORIZONTAL STAB
# ---------------------------------------------------------------------------
def naca_sym_points(ratio=0.11, n_half=14):
    pts_u = []
    pts_l = []
    for k in range(n_half + 1):
        u = 0.5 * (1.0 - cos(pi * k / n_half))
        yt = 5.0 * ratio * (0.2969 * sqrt(max(u, 0.0)) - 0.1260 * u - 0.3516 * (u ** 2) + 0.2843 * (u ** 3) - 0.1015 * (u ** 4))
        pts_u.append((u, yt))
        pts_l.append((u, -yt))
    return pts_u + pts_l[-2:0:-1]


AF_TAIL = naca_sym_points(0.11, 12)

# Fin stations (z, y_le, chord, thick_scale) — includes curved dorsal fillet at base
FIN_STATIONS = [
    (2.38, -3.95, 1.85, 0.55),
    (2.54, -4.45, 1.56, 0.85),
    (2.74, -4.68, 1.44, 0.96),
    (3.35, -5.00, 1.36, 1.00),
    (4.05, -5.36, 1.26, 1.00),
    (4.48, -5.58, 1.18, 0.95),
]

for sgn in (-1, 1):
    xc = sgn * BOOM_X
    lbl = "R" if sgn > 0 else "L"
    f_rings = [[(xc + c * v, y_le - c * u, z) for u, v in AF_TAIL] for z, y_le, c, _ in FIN_STATIONS]

    def fin_uv_fn(co, fc, fn, s=sgn, x_c=xc):
        is_outboard = (fc.x - x_c) * s >= -0.005
        return uvlib.map_fin_uv(co.y, co.z, s, outboard=is_outboard)

    loft_rings(f"Vertical_Fin_{lbl}", f_rings, fin_uv_fn, smooth=True, caps=True)

    # Sleek Bullet / Canoe Fin Tip Fairing (Z = 4.46..4.61m, Y = -5.42..-6.78m)
    bullet_prof = [
        (0.00, 0.008),
        (0.10, 0.052),
        (0.30, 0.088),
        (0.65, 0.092),
        (1.00, 0.068),
        (1.26, 0.032),
        (1.36, 0.008),
    ]
    axial_lathe(
        f"Fin_Bullet_Cap_{lbl}",
        xc, -5.42, 4.52,
        [(-d, r) for d, r in bullet_prof],
        "GLOSS_BLACK",
        segs=16,
        axis="y",
    )
    # Top anti-collision red beacon (Z_top = 4.62m)
    axial_lathe(
        f"Fin_Beacon_{lbl}",
        xc, -6.05, 4.60,
        [(-0.02, 0.032), (0.015, 0.028), (0.030, 0.008)],
        "LIGHT_RED",
        segs=12,
        axis="z",
    )

# High Horizontal Stabilizer (span 4.444m between booms, Z = 4.30m, chord 1.30m)
h_rings = [[(x, -4.90 - 1.30 * u, 4.30 + 1.30 * v) for u, v in AF_TAIL] for x in (-2.22, -1.10, 0.0, 1.10, 2.22)]
loft_rings(
    "High_Horizontal_Stabilizer",
    h_rings,
    lambda co, fc, fn: uvlib.map_hstab_uv(co.x, co.y, top=(fn.z >= 0)),
    smooth=True,
    caps=True,
)
# Ventral elevator mass-balance / horn pods under horizontal stabilizer (matching Rim_Fire.jpg)
for sgn in (-1, 1):
    axial_lathe(
        f"HStab_Ventral_Pod_{'R' if sgn > 0 else 'L'}",
        sgn * 0.72, -5.72, 4.21,
        [(-0.18, 0.008), (-0.06, 0.038), (0.14, 0.034), (0.28, 0.010)],
        "RED_PAINT",
        segs=10,
        axis="y",
    )


# ---------------------------------------------------------------------------
# 7. AUTHENTIC TRAILING-ARM MAIN & NOSE LANDING GEAR (Grounded at Z = 0.000m)
# ---------------------------------------------------------------------------
def build_wheel(name, x, y, r, w):
    # Tire profile touches Z = 0.000 exactly at bottom (center Z = r)
    tire_prof = [
        (-0.50 * w, 0.56 * r),
        (-0.52 * w, 0.76 * r),
        (-0.44 * w, 0.92 * r),
        (-0.28 * w, 0.994 * r),
        (-0.15 * w, r),
        (0.15 * w, r),
        (0.28 * w, 0.994 * r),
        (0.44 * w, 0.92 * r),
        (0.52 * w, 0.76 * r),
        (0.50 * w, 0.56 * r),
    ]

    def tire_uv(co, fc, fn, xc_w=x, hw_w=w):
        u_loc = (co.x - (xc_w - 0.52 * hw_w)) / (1.04 * hw_w)
        return uvlib.region_uv("TIRE", u_loc, 0.5, pad_px=4.0)

    axial_lathe(f"{name}_Tire", x, y, r, tire_prof, tire_uv, segs=30, axis="x")

    # Cast deep-dish white/alloy wheel hub & brake assembly
    for side in (-1, 1):
        axial_lathe(
            f"{name}_Rim_{side}",
            x, y, r,
            [(side * 0.48 * w, 0.57 * r), (side * 0.58 * w, 0.57 * r), (side * 0.60 * w, 0.45 * r), (side * 0.52 * w, 0.36 * r)],
            "ALLOY_METAL",
            segs=24,
            axis="x",
        )
        axial_lathe(
            f"{name}_Hub_Dish_{side}",
            x, y, r,
            [(side * 0.52 * w, 0.36 * r), (side * 0.55 * w, 0.24 * r)],
            "MATTE_DARK",
            segs=20,
            axis="x",
        )
        axial_lathe(
            f"{name}_Axle_Cap_{side}",
            x, y, r,
            [(side * 0.55 * w, 0.24 * r), (side * 0.68 * w, 0.19 * r), (side * 0.72 * w, 0.12 * r)],
            "GLOSS_WHITE",
            segs=16,
            axis="x",
        )
        for k in range(6):
            th = k * pi / 3.0
            by = y + 0.34 * r * cos(th)
            bz = r + 0.34 * r * sin(th)
            tube_uv(f"{name}_Lug_{side}_{k}", [(x + side * 0.55 * w, by, bz), (x + side * 0.61 * w, by, bz)], 0.032 * r, "ALLOY_METAL", sides=6)


# Main Trailing-Arm Gear (Axle at X = +/-2.18m, Y = +0.28m, Z = 0.365m)
MAIN_R = 0.365
MAIN_W = 0.275
for sgn in (-1, 1):
    lbl = "R" if sgn > 0 else "L"
    x_whl = sgn * 2.18
    x_leg = sgn * 2.28  # strut sits slightly outboard of tire, just like real OV-10A!
    build_wheel(f"Main_{lbl}", x_whl, 0.28, MAIN_R, MAIN_W)

    # Upper trunnion + stout nearly-vertical leg descending to lower trailing-arm pivot knuckle
    tube_uv(f"Main_Trunnion_{lbl}", [(x_leg, 0.76, 1.72), (x_leg, 0.70, 1.48)], 0.115, "GLOSS_WHITE", sides=14)
    tube_uv(f"Main_Upper_Leg_{lbl}", [(x_leg, 0.70, 1.50), (x_leg, 0.62, 0.92), (x_leg, 0.60, 0.56)], 0.076, "GLOSS_WHITE", sides=14)
    axial_lathe(f"Main_Pivot_Knuckle_{lbl}", x_leg, 0.60, 0.56, [(-0.08, 0.082), (0.08, 0.082)], "ALLOY_METAL", segs=12, axis="x")

    # Cast trailing arm sweeping rearward from pivot knuckle (0.60, 0.56) to axle (0.28, 0.365)
    tube_uv(f"Main_Trailing_Arm_{lbl}", [(x_leg, 0.60, 0.56), (x_leg, 0.44, 0.46), (x_leg, 0.28, MAIN_R)], [0.068, 0.062, 0.056], "GLOSS_WHITE", sides=12)
    axial_lathe(f"Main_Axle_{lbl}", (x_whl + x_leg) * 0.5, 0.28, MAIN_R, [(-0.22, 0.052), (0.22, 0.052)], "ALLOY_METAL", segs=12, axis="x")

    # Diagonal trailing-arm oleo shock absorber (upper-rear leg -> trailing arm near axle)
    tube_uv(f"Main_Oleo_Barrel_{lbl}", [(x_leg - sgn * 0.03, 0.58, 1.24), (x_leg - sgn * 0.03, 0.46, 0.88)], 0.054, "GLOSS_WHITE", sides=12)
    tube_uv(f"Main_Oleo_Chrome_{lbl}", [(x_leg - sgn * 0.03, 0.47, 0.92), (x_leg - sgn * 0.03, 0.34, 0.47)], 0.036, "CHROME_OLEO", sides=12)
    axial_lathe(f"Main_Oleo_UpperLug_{lbl}", x_leg, 0.61, 1.26, [(-0.06, 0.055), (0.06, 0.055)], "ALLOY_METAL", segs=10, axis="x")

    # Aft folding retraction drag brace
    tube_uv(f"Main_Drag_Brace_{lbl}", [(x_leg - sgn * 0.08, -0.05, 1.56), (x_leg - sgn * 0.05, 0.24, 1.18), (x_leg, 0.62, 0.82)], 0.038, "GLOSS_WHITE", sides=10)
    # Brake hydraulic line
    tube_uv(
        f"Main_Brake_Line_{lbl}",
        [(x_leg + sgn * 0.07, 0.65, 1.44), (x_leg + sgn * 0.07, 0.58, 0.62), (x_leg + sgn * 0.04, 0.30, 0.42)],
        0.010,
        "GLOSS_BLACK",
        sides=6,
    )

    # Two contoured rounded-corner open main bay doors along nacelle bay edges
    for side in (-1, 1):
        xd = BOOM_X * sgn + side * 0.24
        slab_shell(
            f"Main_Bay_Door_{lbl}_{side}",
            [
                (xd, -0.14, 1.56),
                (xd, 0.92, 1.56),
                (xd + side * 0.032, 0.92, 1.32),
                (xd + side * 0.040, 0.82, 1.23),
                (xd + side * 0.040, -0.04, 1.23),
                (xd + side * 0.032, -0.14, 1.32),
            ],
            (-side * 0.016, 0.0, 0.0),
            "GLOSS_WHITE",
        )
        for hy in (0.02, 0.76):
            tube_uv(f"Main_Door_Hinge_{lbl}_{side}_{hy:.2f}", [(xd, hy - 0.06, 1.55), (xd, hy + 0.06, 1.55)], 0.016, "ALLOY_METAL", sides=6)


# Nose Trailing-Link Gear (Axle at X = 0, Y = +4.22m, Z = 0.295m)
NOSE_R = 0.295
NOSE_W = 0.190
build_wheel("Nose", 0.0, 4.22, NOSE_R, NOSE_W)
tube_uv("Nose_Upper_Strut", [(0.0, 4.50, 1.15), (0.0, 4.46, 0.66)], 0.072, "GLOSS_WHITE", sides=14)
tube_uv("Nose_Exposed_Oleo", [(0.0, 4.465, 0.68), (0.0, 4.435, 0.44)], 0.048, "CHROME_OLEO", sides=12)
axial_lathe("Nose_Pivot_Collar", 0.0, 4.435, 0.45, [(-0.09, 0.062), (0.09, 0.062)], "ALLOY_METAL", segs=12, axis="x")
for sgn in (-1, 1):
    tube_uv(
        f"Nose_Trailing_Fork_{'R' if sgn > 0 else 'L'}",
        [(sgn * 0.055, 4.43, 0.45), (sgn * 0.115, 4.32, 0.36), (sgn * 0.115, 4.22, NOSE_R)],
        0.036,
        "GLOSS_WHITE",
        sides=10,
    )
axial_lathe("Nose_Axle", 0.0, 4.22, NOSE_R, [(-0.15, 0.040), (0.15, 0.040)], "ALLOY_METAL", segs=12, axis="x")
tube_uv("Nose_Drag_Brace", [(0.0, 3.85, 1.06), (0.0, 4.14, 0.78), (0.0, 4.44, 0.56)], 0.034, "ALLOY_METAL", sides=10)
tube_uv("Nose_Torque_Scissor", [(0.0, 4.48, 0.74), (0.0, 4.62, 0.60), (0.0, 4.44, 0.46)], 0.022, "GLOSS_WHITE", sides=8)

# Signature forward nose gear bay door + contoured side bay doors
box_uv("Nose_Wheel_Bay_Recess", (0.0, 4.38, 1.06), (0.34, 0.92, 0.08), "MATTE_DARK")
slab_shell(
    "Nose_Forward_Bay_Door",
    [(-0.155, 4.56, 1.07), (0.155, 4.56, 1.07), (0.150, 5.14, 1.01), (0.11, 5.25, 0.995), (-0.11, 5.25, 0.995), (-0.150, 5.14, 1.01)],
    (0.0, 0.0, -0.020),
    "GLOSS_WHITE",
)
for sgn in (-1, 1):
    xd = sgn * 0.175
    slab_shell(
        f"Nose_Side_Door_{'R' if sgn > 0 else 'L'}",
        [(xd, 3.92, 1.06), (xd, 4.55, 1.07), (xd + sgn * 0.035, 4.55, 0.87), (xd + sgn * 0.038, 4.46, 0.81), (xd + sgn * 0.038, 4.00, 0.81), (xd + sgn * 0.035, 3.92, 0.87)],
        (-sgn * 0.015, 0.0, 0.0),
        "GLOSS_WHITE",
    )


# ---------------------------------------------------------------------------
# 8. CAL FIRE AIR ATTACK 330 ANTENNAS & GPS PUCK
# ---------------------------------------------------------------------------
def blade_antenna(name, base_xyz, tip_xyz, c_base, c_tip, uv_reg="GLOSS_WHITE"):
    bx, by, bz = base_xyz
    tx, ty, tz = tip_xyz
    pts = [
        (bx - 0.008, by + c_base * 0.5, bz),
        (bx - 0.008, by - c_base * 0.5, bz),
        (tx - 0.005, ty - c_tip * 0.5, tz),
        (tx - 0.005, ty + c_tip * 0.5, tz),
    ]
    slab_shell(name, pts, (0.016, 0.0, 0.0), uv_reg)


# 3 swept comms blades on port tailboom spine (matching Rim_Fire.jpg)
for idx_a, y_ant in enumerate((-1.45, -2.55, -3.55)):
    blade_antenna(f"Port_Boom_VHF_{idx_a}", (-BOOM_X, y_ant, 2.53), (-BOOM_X, y_ant - 0.18, 2.86), 0.15, 0.06, "GLOSS_WHITE")

# Dorsal fuselage VHF blade behind wing + belly UHF/transponder blades + GPS puck
blade_antenna("Dorsal_Fuselage_VHF", (0.0, -0.68, 2.58), (0.0, -0.92, 3.04), 0.18, 0.07, "GLOSS_WHITE")
blade_antenna("Belly_UHF_Fwd", (0.06, 2.45, 1.01), (0.06, 2.34, 0.77), 0.16, 0.06, "GLOSS_BLACK")
blade_antenna("Belly_Transponder_Blade", (-0.08, 0.95, 1.00), (-0.08, 0.87, 0.84), 0.12, 0.05, "GLOSS_WHITE")
axial_lathe("Wing_GPS_Puck", 0.0, 1.05, 2.82, [(0.0, 0.068), (0.018, 0.058), (0.026, 0.012)], "GLOSS_WHITE", segs=16, axis="z")


# ---------------------------------------------------------------------------
# 9. X-PLANE 12 OBJ8 EXPORT (with PBR NORMAL_METALNESS & Sorted ATTR_blend)
# ---------------------------------------------------------------------------
def xp(v):
    return (v.x, v.z, -v.y)


def fields(v):
    return tuple(round(float(i), 6) for i in v)


vt = []
v_index = {}
ix_opaque = []
ix_glass = []
dg = bpy.context.evaluated_depsgraph_get()


def emit_bucket(objs, target_ix):
    for o in objs:
        src = o.evaluated_get(dg)
        me = src.to_mesh()
        me.calc_loop_triangles()
        uv_layer = me.uv_layers.active
        tx = o.matrix_world
        nt = tx.to_3x3().inverted().transposed()
        for tr in me.loop_triangles:
            pts = [tx @ me.vertices[i].co for i in tr.vertices]
            a, b, c = map(Vector, [fields(xp(v)) for v in pts])
            fn = (b - a).cross(c - a)
            if fn.length < 1e-9:
                continue
            vs = []
            for v, l in zip(pts, tr.loops):
                n = (nt @ me.corner_normals[l].vector).normalized()
                xn = Vector(xp(n))
                if xn.dot(fn) <= 0.001 * fn.length:
                    xn = fn.normalized()
                uv_co = uv_layer.data[l].uv
                u = max(0.0, min(1.0, float(uv_co[0])))
                vv = max(0.0, min(1.0, float(uv_co[1])))
                vs.append(fields(xp(v)) + fields(xn) + (round(u, 6), round(vv, 6)))
            # Reverse loop order (0, 2, 1) -> CW front face in X-Plane OBJ8
            for j in (0, 2, 1):
                row = vs[j]
                if row not in v_index:
                    v_index[row] = len(vt)
                    vt.append(row)
                target_ix.append(v_index[row])
        src.to_mesh_clear()


emit_bucket(OPAQUE_OBJS, ix_opaque)
emit_bucket(GLASS_OBJS, ix_glass)
all_ix = ix_opaque + ix_glass

assert min(row[1] for row in vt) >= -0.001, f"Ground penetration: {min(row[1] for row in vt)}"

with OBJ_PATH.open("w") as f:
    f.write("I\n800\nOBJ\n\n")
    f.write(f"TEXTURE {ALBEDO_PATH.name}\n")
    f.write(f"TEXTURE_NORMAL {NML_PATH.name}\n")
    f.write("NORMAL_METALNESS\n")
    f.write("GLOBAL_specular 1.0\n")
    f.write(f"POINT_COUNTS {len(vt)} 0 0 {len(all_ix)}\n")
    for row in vt:
        f.write("VT " + " ".join(f"{val:.6f}" for val in row) + "\n")

    def write_indices(ix_list):
        for i in range(0, len(ix_list), 10):
            part = ix_list[i:i + 10]
            if len(part) == 10:
                f.write("IDX10 " + " ".join(map(str, part)) + "\n")
            else:
                for j in part:
                    f.write(f"IDX {j}\n")

    write_indices(all_ix)
    f.write("\nATTR_no_blend\n")
    f.write(f"TRIS 0 {len(ix_opaque)}\n")
    if ix_glass:
        f.write("ATTR_blend\n")
        f.write(f"TRIS {len(ix_opaque)} {len(ix_glass)}\n")

span = max(v[0] for v in vt) - min(v[0] for v in vt)
height_m = max(v[1] for v in vt) - min(v[1] for v in vt)
length_m = max(v[2] for v in vt) - min(v[2] for v in vt)
print(
    f"STATIC OBJ8: {len(vt)} verts, {len(all_ix)//3} tris "
    f"(opaque={len(ix_opaque)//3}, glass={len(ix_glass)//3}), "
    f"span={span:.3f}m, height={height_m:.3f}m, length={length_m:.3f}m, ground={min(v[1] for v in vt):.4f}m",
    flush=True,
)


# ---------------------------------------------------------------------------
# 10. STUDIO LIGHTING, HERO RENDER & OPTIONAL 6-VIEW DIAGNOSTIC SHEET
# ---------------------------------------------------------------------------
studio = bpy.data.collections.new("STUDIO | preview only")
sc.collection.children.link(studio)

bpy.ops.mesh.primitive_plane_add(size=200)
ground = bpy.context.object
for col in list(ground.users_collection):
    col.objects.unlink(ground)
studio.objects.link(ground)
ground.name = "Ramp_Surface"
g_mat = bpy.data.materials.new("Studio_Concrete")
g_mat.diffuse_color = (0.145, 0.162, 0.180, 1.0)
g_b = g_mat.node_tree.nodes.get("Principled BSDF")
g_b.inputs["Base Color"].default_value = (0.145, 0.162, 0.180, 1.0)
g_b.inputs["Roughness"].default_value = 0.86
ground.data.materials.append(g_mat)


def add_area_light(name, xyz, aim, watts, size, col):
    d = bpy.data.lights.new(name, "AREA")
    d.energy = watts
    d.shape = "DISK"
    d.size = size
    d.color = col
    o = bpy.data.objects.new(name, d)
    studio.objects.link(o)
    o.location = xyz
    o.rotation_euler = (Vector(aim) - o.location).to_track_quat("-Z", "Y").to_euler()


add_area_light("North_Sky_Key", (4.0, 10.0, 14.0), (0.0, 0.5, 2.0), 3200, 12.0, (0.95, 0.98, 1.0))
add_area_light("Warm_Side_Fill", (12.0, 4.0, 5.5), (0.0, 0.5, 2.0), 1900, 10.0, (1.0, 0.92, 0.85))
add_area_light("Rim_Back_Fill", (-10.0, -9.0, 7.0), (0.0, 0.0, 2.0), 1400, 9.0, (0.86, 0.93, 1.0))

sun_d = bpy.data.lights.new("Sun", "SUN")
sun_d.energy = 3.2
sun_d.angle = 0.04
sun_o = bpy.data.objects.new("Sun", sun_d)
studio.objects.link(sun_o)
sun_o.rotation_euler = (0.62, -0.45, -0.42)

sc.world = bpy.data.worlds.new("Ramona_Day_Sky")
bg = sc.world.node_tree.nodes.get("Background")
bg.inputs[0].default_value = (0.44, 0.56, 0.74, 1.0)
bg.inputs[1].default_value = 0.52

cam_data = bpy.data.cameras.new("Hero_Camera")
cam_obj = bpy.data.objects.new("Hero_Camera", cam_data)
studio.objects.link(cam_obj)
cam_obj.location = (13.4, 16.6, 6.2)
cam_obj.rotation_euler = (Vector((0.0, 0.2, 2.05)) - cam_obj.location).to_track_quat("-Z", "Y").to_euler()
cam_data.lens = 50
sc.camera = cam_obj

sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"
sc.cycles.samples = 48
sc.cycles.use_denoising = True
sc.render.resolution_x = 1600
sc.render.resolution_y = 1000
sc.render.resolution_percentage = 100
sc.render.image_settings.file_format = "PNG"
sc.render.filepath = str(RENDER_PATH)
bpy.ops.render.render(write_still=True)

if os.environ.get("RENDER_DIAGNOSTICS") == "1":
    diag_dir = REPO_ROOT / "build/ov10a-views"
    diag_dir.mkdir(parents=True, exist_ok=True)
    sc.cycles.samples = 28
    sc.render.resolution_x = 1280
    sc.render.resolution_y = 800
    views = [
        ("01_side_starboard", (21.0, -0.2, 2.2), (0.0, -0.2, 2.2), 55, "PERSP"),
        ("02_front_profile", (0.0, 21.0, 2.25), (0.0, 0.0, 2.25), 55, "PERSP"),
        ("03_top_planform", (0.0, -0.2, 24.0), (0.0, -0.2, 0.0), 50, "ORTHO"),
        ("04_rear_left_34", (-13.5, -13.5, 6.0), (0.0, -0.5, 2.0), 48, "PERSP"),
        ("05_closeup_canopy_nose", (5.2, 8.8, 2.7), (0.0, 3.6, 2.15), 55, "PERSP"),
        ("06_closeup_nacelle_gear", (6.2, 3.8, 1.55), (2.2, 0.7, 1.35), 55, "PERSP"),
    ]
    for vname, loc, aim, lens, ctype in views:
        cam_data.type = ctype
        if ctype == "ORTHO":
            cam_data.ortho_scale = 18.0
        cam_data.lens = lens
        cam_obj.location = loc
        cam_obj.rotation_euler = (Vector(aim) - cam_obj.location).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = str(diag_dir / f"{vname}.png")
        bpy.ops.render.render(write_still=True)

    # Restore hero camera
    cam_data.type = "PERSP"
    cam_data.lens = 50
    cam_obj.location = (13.4, 16.6, 6.2)
    cam_obj.rotation_euler = (Vector((0.0, 0.2, 2.05)) - cam_obj.location).to_track_quat("-Z", "Y").to_euler()

im = bpy.data.images.load(str(RENDER_PATH), check_existing=True)
im.name = "RAMONA 330 | High-Realism PBR OV-10A"
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH))
