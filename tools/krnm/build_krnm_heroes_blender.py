#!/usr/bin/env python3
"""
Blender 4.2 Clean-Room Hero Asset Builder, X-Plane 12 OBJ8 Exporter, and Cycles Preview Renderer
for Ramona Airport (KRNM, 33.0392, -116.9153).

- Builds 11 LiDAR-calibrated KRNM hero structures with CCW winding in Blender 4.2.
- Exports XP12 OBJ8 meshes with CW winding after (bx, bz, -by) axis transform,
  NORMAL_METALNESS PBR headers, aviation red obstruction lights, animated 12 RPM
  rotating green/white airport beacon, and photometric XP12 ramp floodlights.
- Saves master blend/KRNM_Ramona_Heroes.blend and renders Daytime (AgX, Nishita
  sky Strength=0.22, exposure=-1.75) and Nighttime Cycles previews.

100% Original Clean-Room Work — Apache-2.0 License.
"""
import json
import math
import os
import sys
from pathlib import Path
import bpy
import bmesh
from mathutils import Vector, Matrix

ROOT = Path(r"C:\Users\rpcra\.gemini\antigravity\scratch\KRNM_Ramona_Airport")
OBJ_DIR = ROOT / "scenery" / "KRNM_Ramona_Regional" / "objects"
TEX_DIR = ROOT / "blend" / "textures"
BLEND_PATH = ROOT / "blend" / "KRNM_Ramona_Heroes.blend"
RENDER_DIR = ROOT / "renders"
OBJ_DIR.mkdir(parents=True, exist_ok=True)
RENDER_DIR.mkdir(parents=True, exist_ok=True)

# 4x4 Atlas UV tile map (col, row) with row=0 at bottom (OpenGL/Blender/XP12 UV)
TILES = {
    "STUCCOTAN":           (0, 0),
    "CORR_WHITE":          (1, 0),
    "CORR_BEIGE":          (2, 0),
    "RETARDANT_RED":       (3, 0),
    "ROOF_WHITE_METAL":    (0, 1),
    "ROOF_SLATE_METAL":    (1, 1),
    "DOOR_FOREST_GREEN":   (2, 1),
    "DOOR_SLATE_BLUE":     (3, 1),
    "TOWER_GLASS":         (0, 2),
    "OFFICE_WINDOWS":      (1, 2),
    "HANGAR_CLERESTORY":   (2, 2),
    "DARK_STEEL":          (3, 2),
    "CONCRETE_PAD":        (0, 3),
    "SIGN_CLASSIC_ROTORS": (1, 3),
    "SIGN_CALFIRE_BASE":   (2, 3),
    "SIGN_FBO_RAMONA":     (3, 3),
}

PAD = 0.004  # UV inward bleed guard (16 px @ 4096)


def tile_uv(tile_name, u, v):
    col, row = TILES[tile_name]
    u0 = col * 0.25 + PAD
    v0 = row * 0.25 + PAD
    span = 0.25 - 2.0 * PAD
    # Clamp inside tile so tiled/clamped coords never bleed across atlas borders
    uc = max(0.0, min(1.0, u))
    vc = max(0.0, min(1.0, v))
    return (u0 + uc * span, v0 + vc * span)


class HeroBuilder:
    """Manifold CCW Blender geometry builder with exact per-face UV mapping & XP12 lights."""

    def __init__(self, name):
        self.name = name
        # Flat per-triangle vertex records for crisp hard/smooth normals in both Blender & XP12 OBJ8
        self.verts = []     # list of (x, y, z)
        self.normals = []   # list of (nx, ny, nz)
        self.uvs = []       # list of (u, v)
        self.tris = []      # list of (i0, i1, i2) in Blender CCW order
        self.lights_named = []   # (light_name, x, y, z) in Blender coords
        self.lights_param = []   # (param_name, x, y, z, params_list) in Blender coords
        self.beacon_pos = None   # (x, y, z) in Blender coords for animated rotating airport beacon

    def add_quad(self, p0, p1, p2, p3, tile, uv0=(0, 0), uv1=(1, 0), uv2=(1, 1), uv3=(0, 1)):
        """Add CCW quad (p0->p1->p2->p3 viewed from front) with flat outward normal."""
        v0, v1, v2, v3 = Vector(p0), Vector(p1), Vector(p2), Vector(p3)
        n = (v1 - v0).cross(v2 - v0)
        if n.length < 1e-9:
            return
        n.normalize()
        base = len(self.verts)
        pts = [v0, v1, v2, v3]
        uvs_in = [uv0, uv1, uv2, uv3]
        for pt, (uu, vv) in zip(pts, uvs_in):
            self.verts.append((pt.x, pt.y, pt.z))
            self.normals.append((n.x, n.y, n.z))
            self.uvs.append(tile_uv(tile, uu, vv))
        self.tris.append((base, base + 1, base + 2))
        self.tris.append((base, base + 2, base + 3))

    def add_tri(self, p0, p1, p2, tile, uv0=(0, 0), uv1=(1, 0), uv2=(0.5, 1)):
        v0, v1, v2 = Vector(p0), Vector(p1), Vector(p2)
        n = (v1 - v0).cross(v2 - v0)
        if n.length < 1e-9:
            return
        n.normalize()
        base = len(self.verts)
        for pt, (uu, vv) in zip([v0, v1, v2], [uv0, uv1, uv2]):
            self.verts.append((pt.x, pt.y, pt.z))
            self.normals.append((n.x, n.y, n.z))
            self.uvs.append(tile_uv(tile, uu, vv))
        self.tris.append((base, base + 1, base + 2))

    def add_box(self, cx, cy, z0, sx, sy, sz, wall_tile, top_tile=None, bot_tile=None,
                front_tile=None, back_tile=None, left_tile=None, right_tile=None,
                skip_bottom=False, skip_top=False, uv_scale_xy=None):
        """Axis-aligned box centered at (cx, cy), z from z0 to z0+sz. CCW outward."""
        x0, x1 = cx - sx * 0.5, cx + sx * 0.5
        y0, y1 = cy - sy * 0.5, cy + sy * 0.5
        z1 = z0 + sz
        t_top = top_tile or wall_tile
        t_bot = bot_tile or wall_tile
        t_s = front_tile or wall_tile   # -Y face
        t_n = back_tile or wall_tile    # +Y face
        t_w = left_tile or wall_tile    # -X face
        t_e = right_tile or wall_tile   # +X face

        # South (-Y): looking from -Y towards +Y: left is -X, right is +X
        self.add_quad((x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1), t_s)
        # North (+Y): looking from +Y towards -Y: left is +X, right is -X
        self.add_quad((x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1), t_n)
        # East (+X): looking from +X towards -X: left is -Y, right is +Y
        self.add_quad((x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1), t_e)
        # West (-X): looking from -X towards +X: left is +Y, right is -Y
        self.add_quad((x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1), t_w)
        if not skip_top:
            self.add_quad((x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1), t_top)
        if not skip_bottom:
            self.add_quad((x0, y1, z0), (x1, y1, z0), (x1, y0, z0), (x0, y0, z0), t_bot)

    def add_gable_roof(self, cx, cy, z_eave, z_ridge, sx, sy, roof_tile, gable_tile,
                       ridge_axis="X", overhang=0.45):
        """Pitched gable roof with crisp overhangs and closed triangular gable ends."""
        hx, hy = sx * 0.5, sy * 0.5
        hx_o, hy_o = hx + overhang, hy + overhang
        if ridge_axis == "X":
            # Ridge runs East-West along X at y = cy
            # South slope (normal faces -Y, +Z)
            self.add_quad(
                (cx - hx_o, cy - hy_o, z_eave), (cx + hx_o, cy - hy_o, z_eave),
                (cx + hx_o, cy, z_ridge),       (cx - hx_o, cy, z_ridge), roof_tile
            )
            # North slope (normal faces +Y, +Z)
            self.add_quad(
                (cx + hx_o, cy + hy_o, z_eave), (cx - hx_o, cy + hy_o, z_eave),
                (cx - hx_o, cy, z_ridge),       (cx + hx_o, cy, z_ridge), roof_tile
            )
            # Underside soffit strips (so looking up under eave is solid)
            self.add_quad(
                (cx + hx_o, cy - hy_o, z_eave), (cx - hx_o, cy - hy_o, z_eave),
                (cx - hx_o, cy - hy, z_eave),   (cx + hx_o, cy - hy, z_eave), "DARK_STEEL"
            )
            self.add_quad(
                (cx - hx_o, cy + hy_o, z_eave), (cx + hx_o, cy + hy_o, z_eave),
                (cx + hx_o, cy + hy, z_eave),   (cx - hx_o, cy + hy, z_eave), "DARK_STEEL"
            )
            # East (+X) gable triangle
            self.add_tri((cx + hx, cy - hy, z_eave), (cx + hx, cy + hy, z_eave), (cx + hx, cy, z_ridge), gable_tile)
            # West (-X) gable triangle
            self.add_tri((cx - hx, cy + hy, z_eave), (cx - hx, cy - hy, z_eave), (cx - hx, cy, z_ridge), gable_tile)
        else:
            # Ridge runs North-South along Y at x = cx
            # East slope (normal faces +X, +Z)
            self.add_quad(
                (cx + hx_o, cy - hy_o, z_eave), (cx + hx_o, cy + hy_o, z_eave),
                (cx, cy + hy_o, z_ridge),       (cx, cy - hy_o, z_ridge), roof_tile
            )
            # West slope (normal faces -X, +Z)
            self.add_quad(
                (cx - hx_o, cy + hy_o, z_eave), (cx - hx_o, cy - hy_o, z_eave),
                (cx, cy - hy_o, z_ridge),       (cx, cy + hy_o, z_ridge), roof_tile
            )
            # South (-Y) gable triangle
            self.add_tri((cx - hx, cy - hy, z_eave), (cx + hx, cy - hy, z_eave), (cx, cy - hy, z_ridge), gable_tile)
            # North (+Y) gable triangle
            self.add_tri((cx + hx, cy + hy, z_eave), (cx - hx, cy + hy, z_eave), (cx, cy + hy, z_ridge), gable_tile)

    def add_cylinder_v(self, cx, cy, z0, z1, r0, r1, segs, side_tile, top_tile=None, cone_h=0.0):
        """Vertical cylinder/frustum with optional conical cap. Smooth side normals."""
        top_t = top_tile or side_tile
        ang_step = 2.0 * math.pi / segs
        dz = z1 - z0
        dr = r0 - r1
        slope_len = math.hypot(dz, dr)
        nz_s = dr / slope_len if slope_len > 1e-6 else 0.0
        nr_s = dz / slope_len if slope_len > 1e-6 else 1.0

        for i in range(segs):
            a0 = i * ang_step
            a1 = (i + 1) * ang_step
            c0, s0 = math.cos(a0), math.sin(a0)
            c1, s1 = math.cos(a1), math.sin(a1)
            p00 = (cx + r0 * c0, cy + r0 * s0, z0)
            p10 = (cx + r0 * c1, cy + r0 * s1, z0)
            p11 = (cx + r1 * c1, cy + r1 * s1, z1)
            p01 = (cx + r1 * c0, cy + r1 * s0, z1)
            n0 = (c0 * nr_s, s0 * nr_s, nz_s)
            n1 = (c1 * nr_s, s1 * nr_s, nz_s)
            u0, u1 = i / segs, (i + 1) / segs
            base = len(self.verts)
            for pt, nm, (uu, vv) in [
                (p00, n0, (u0, 0.0)), (p10, n1, (u1, 0.0)),
                (p11, n1, (u1, 1.0)), (p01, n0, (u0, 1.0)),
            ]:
                self.verts.append(pt)
                self.normals.append(nm)
                self.uvs.append(tile_uv(side_tile, uu, vv))
            self.tris.append((base, base + 1, base + 2))
            self.tris.append((base, base + 2, base + 3))
            # Top cap / cone
            apex = (cx, cy, z1 + cone_h)
            self.add_tri(p01, p11, apex, top_t, (0.5 + 0.5 * c0, 0.5 + 0.5 * s0),
                         (0.5 + 0.5 * c1, 0.5 + 0.5 * s1), (0.5, 0.5))

    def add_cylinder_h_y(self, cx, cy, cz, radius, length, segs, tile, cap_segs=5):
        """Horizontal cylindrical tank running along Y with dished hemispherical end caps."""
        y0, y1 = cy - length * 0.5, cy + length * 0.5
        ang_step = 2.0 * math.pi / segs
        # Main barrel along Y (cross-section in XZ)
        for i in range(segs):
            a0 = i * ang_step
            a1 = (i + 1) * ang_step
            c0, s0 = math.cos(a0), math.sin(a0)
            c1, s1 = math.cos(a1), math.sin(a1)
            # Order CCW looking from outside (normal = (c, 0, s))
            p00 = (cx + radius * c0, y0, cz + radius * s0)
            p10 = (cx + radius * c0, y1, cz + radius * s0)
            p11 = (cx + radius * c1, y1, cz + radius * s1)
            p01 = (cx + radius * c1, y0, cz + radius * s1)
            n0 = (c0, 0.0, s0)
            n1 = (c1, 0.0, s1)
            v0_uv, v1_uv = i / segs, (i + 1) / segs
            base = len(self.verts)
            # Check normal: (p10-p00)=(0,L,0), (p01-p00)=(-s*r,0,c*r) -> cross = (c*r*L, 0, s*r*L) -> outward!
            # So CCW is (p00, p10, p11, p01)!
            for pt, nm, (uu, vv) in [
                (p00, n0, (0.0, v0_uv)), (p10, n0, (1.0, v0_uv)),
                (p11, n1, (1.0, v1_uv)), (p01, n1, (0.0, v1_uv)),
            ]:
                self.verts.append(pt)
                self.normals.append(nm)
                self.uvs.append(tile_uv(tile, uu, vv))
            self.tris.append((base, base + 1, base + 2))
            self.tris.append((base, base + 2, base + 3))

        # Dished end caps at y1 (+Y) and y0 (-Y)
        cap_depth = radius * 0.45
        for side_sign, y_base in [(+1.0, y1), (-1.0, y0)]:
            for k in range(cap_segs):
                phi0 = (k / cap_segs) * (math.pi * 0.5)
                phi1 = ((k + 1) / cap_segs) * (math.pi * 0.5)
                r0_c, dy0 = radius * math.cos(phi0), side_sign * cap_depth * math.sin(phi0)
                r1_c, dy1 = radius * math.cos(phi1), side_sign * cap_depth * math.sin(phi1)
                for i in range(segs):
                    a0 = i * ang_step
                    a1 = (i + 1) * ang_step
                    c0, s0 = math.cos(a0), math.sin(a0)
                    c1, s1 = math.cos(a1), math.sin(a1)
                    q00 = (cx + r0_c * c0, y_base + dy0, cz + r0_c * s0)
                    q01 = (cx + r0_c * c1, y_base + dy0, cz + r0_c * s1)
                    q11 = (cx + r1_c * c1, y_base + dy1, cz + r1_c * s1)
                    q10 = (cx + r1_c * c0, y_base + dy1, cz + r1_c * s0)
                    if side_sign > 0:
                        self.add_quad(q00, q10, q11, q01, tile, (0.1, 0.1), (0.2, 0.1), (0.2, 0.2), (0.1, 0.2))
                    else:
                        self.add_quad(q00, q01, q11, q10, tile, (0.1, 0.1), (0.2, 0.1), (0.2, 0.2), (0.1, 0.2))

    def add_prism_oct(self, cx, cy, z0, z1, r0, r1, side_tile, top_tile=None, rot_deg=22.5, skip_top=False):
        """Chamfered 8-sided (octagonal) prism / frustum (ideal for ATC cab)."""
        pts0, pts1 = [], []
        for i in range(8):
            a = math.radians(rot_deg + i * 45.0)
            pts0.append((cx + r0 * math.cos(a), cy + r0 * math.sin(a), z0))
            pts1.append((cx + r1 * math.cos(a), cy + r1 * math.sin(a), z1))
        for i in range(8):
            j = (i + 1) % 8
            self.add_quad(pts0[i], pts0[j], pts1[j], pts1[i], side_tile)
            if not skip_top:
                self.add_tri(pts1[i], pts1[j], (cx, cy, z1), top_tile or side_tile)

    def add_railing_rect(self, cx, cy, z0, sx, sy, h=1.05, tile="DARK_STEEL"):
        """Perimeter steel handrail with top rail, mid rail, and posts."""
        hx, hy = sx * 0.5, sy * 0.5
        t = 0.06
        for rz in (z0 + h * 0.5, z0 + h):
            self.add_box(cx, cy - hy, rz - t * 0.5, sx, t, t, tile)
            self.add_box(cx, cy + hy, rz - t * 0.5, sx, t, t, tile)
            self.add_box(cx - hx, cy, rz - t * 0.5, t, sy, t, tile)
            self.add_box(cx + hx, cy, rz - t * 0.5, t, sy, t, tile)
        # Posts every ~1.6m
        nx = max(2, int(round(sx / 1.6)))
        ny = max(2, int(round(sy / 1.6)))
        for i in range(nx + 1):
            px = cx - hx + sx * (i / nx)
            self.add_box(px, cy - hy, z0, t, t, h, tile)
            self.add_box(px, cy + hy, z0, t, t, h, tile)
        for j in range(1, ny):
            py = cy - hy + sy * (j / ny)
            self.add_box(cx - hx, py, z0, t, t, h, tile)
            self.add_box(cx + hx, py, z0, t, t, h, tile)

    def add_apron_flood(self, x, y, z, dx, dy, dz=-0.75, intensity=12000.0, width=0.55):
        """Add an XP12 photometric ramp floodlight spill + visible fixture housing."""
        # Small dark steel lamp fixture
        self.add_box(x, y, z, 0.45, 0.25, 0.22, "DARK_STEEL")
        # Normalize direction in Blender coords -> convert to XP12 (dx, dz, -dy) at export
        # XP12 photometric lights MUST include 'cd' unit suffix (bare float = meters radius!!).
        v = Vector((dx, dy, dz)).normalized()
        cd_spill = max(2500, min(6000, int(round(intensity * 0.42))))
        self.lights_param.append(("spot_params_sp_pm", x, y, z - 0.15,
                                  [1.0, 0.90, 0.72, 1.0, cd_spill, v.x, v.y, v.z, max(0.65, width)]))
        self.lights_param.append(("spot_params_bb_pm", x, y, z - 0.10,
                                  [1.0, 0.90, 0.72, 1800, v.x, v.y, v.z, 0.40]))

    def add_obs_red(self, x, y, z, small=False):
        self.add_cylinder_v(x, y, z - 0.25, z, 0.04, 0.04, 6, "DARK_STEEL")
        self.add_box(x, y, z, 0.14, 0.14, 0.18, "RETARDANT_RED")
        self.lights_named.append(("obs_red_night_sml" if small else "obs_red_night", x, y, z + 0.22))

    def to_blender_object(self, mat, collection):
        mesh = bpy.data.meshes.new(self.name + "_mesh")
        bm = bmesh.new()
        uv_layer = bm.loops.layers.uv.new("UVMap")
        bm_verts = [bm.verts.new(v) for v in self.verts]
        bm.verts.ensure_lookup_table()
        for i0, i1, i2 in self.tris:
            try:
                f = bm.faces.new((bm_verts[i0], bm_verts[i1], bm_verts[i2]))
                f.smooth = False
                for loop, idx in zip(f.loops, (i0, i1, i2)):
                    loop[uv_layer].uv = self.uvs[idx]
            except ValueError:
                pass
        bm.normal_update()
        bm.to_mesh(mesh)
        bm.free()
        mesh.materials.append(mat)
        obj = bpy.data.objects.new(self.name, mesh)
        collection.objects.link(obj)
        return obj

    def export_xp12_obj8(self, out_path: Path):
        """Export X-Plane 12 OBJ8 with CW winding after (bx, bz, -by) coordinate transform."""
        # Deduplicate vertices (pos, norm, uv) to keep OBJ8 compact
        v_map = {}
        vt_list = []
        idx_list = []
        for i0, i1, i2 in self.tris:
            # Blender CCW -> XP12 CW by reversing (i0, i1, i2) -> (i0, i2, i1)
            for idx in (i0, i2, i1):
                bx, by, bz = self.verts[idx]
                nx, ny, nz = self.normals[idx]
                u, v = self.uvs[idx]
                # XP12 coords: (x_xp, y_xp, z_xp) = (bx, bz, -by)
                key = (
                    round(bx, 4), round(bz, 4), round(-by, 4),
                    round(nx, 4), round(nz, 4), round(-ny, 4),
                    round(u, 5), round(v, 5),
                )
                vi = v_map.get(key)
                if vi is None:
                    vi = len(vt_list)
                    v_map[key] = vi
                    vt_list.append(key)
                idx_list.append(vi)

        lines = [
            "I",
            "800",
            "OBJ",
            "",
            f"# Clean-Room Apache-2.0 X-Plane 12 Hero Asset: {self.name}",
            "# Ramona Airport (KRNM) Regional Enhancement — USGS 3DEP 1m LiDAR Calibrated",
            "TEXTURE krnm_atlas.png",
            "TEXTURE_NORMAL krnm_atlas_NML.png",
            "TEXTURE_LIT krnm_atlas_LIT.png",
            "NORMAL_METALNESS",
            "GLOBAL_specular 1.0",
            f"POINT_COUNTS {len(vt_list)} 0 0 {len(idx_list)}",
            "",
        ]
        for x, y, z, nx, ny, nz, u, v in vt_list:
            lines.append(f"VT {x:.4f} {y:.4f} {z:.4f} {nx:.4f} {ny:.4f} {nz:.4f} {u:.5f} {v:.5f}")
        lines.append("")
        # Emit IDX10 / IDX
        i = 0
        n_idx = len(idx_list)
        while i + 10 <= n_idx:
            lines.append("IDX10 " + " ".join(str(k) for k in idx_list[i:i + 10]))
            i += 10
        while i < n_idx:
            lines.append(f"IDX {idx_list[i]}")
            i += 1
        lines.append("")
        lines.append("ATTR_LOD 0 12000")
        lines.append(f"TRIS 0 {n_idx}")
        lines.append("")

        # Aviation obstruction lights
        for lname, bx, by, bz in self.lights_named:
            lines.append(f"LIGHT_NAMED {lname} {bx:.4f} {bz:.4f} {-by:.4f}")

        # XP12 photometric ramp floodlights (candela 'cd' suffix required!)
        for pname, bx, by, bz, params in self.lights_param:
            if pname == "spot_params_sp_pm":
                r, g, b, a, inten, dx, dy, dz, w = params
                lines.append(
                    f"LIGHT_PARAM {pname} {bx:.4f} {bz:.4f} {-by:.4f} "
                    f"{r:.3f} {g:.3f} {b:.3f} {a:.2f} {int(round(inten))}cd {dx:.4f} {dz:.4f} {-dy:.4f} {w:.3f}"
                )
            elif pname == "spot_params_bb_pm":
                r, g, b, inten, dx, dy, dz, w = params
                lines.append(
                    f"LIGHT_PARAM {pname} {bx:.4f} {bz:.4f} {-by:.4f} "
                    f"{r:.3f} {g:.3f} {b:.3f} {int(round(inten))}cd {dx:.4f} {dz:.4f} {-dy:.4f} {w:.3f}"
                )
            elif pname == "apron_light_billboard":
                dx, dy, dz, w, inten = params
                lines.append(
                    f"LIGHT_PARAM {pname} {bx:.4f} {bz:.4f} {-by:.4f} "
                    f"{dx:.4f} {dz:.4f} {-dy:.4f} {w:.3f} {int(round(inten))}cd"
                )

        # Animated 12 RPM rotating civilian green/white airport beacon on Control Tower
        if self.beacon_pos is not None:
            bx, by, bz = self.beacon_pos
            lines.extend([
                "",
                "# Animated 12 RPM Civilian Airport Rotating Beacon (White/Green)",
                "ANIM_begin",
                f"ANIM_trans {bx:.4f} {bz:.4f} {-by:.4f} {bx:.4f} {bz:.4f} {-by:.4f} 0 0 none",
                "ANIM_rotate_begin 0 1 0 sim/time/total_running_time_sec",
                "ANIM_rotate_key 0.0 0.0",
                "ANIM_rotate_key 5.0 360.0",
                "ANIM_keyframe_loop 5.0",
                "ANIM_rotate_end",
                "LIGHT_NAMED apt_beacon_white_axial 0.0 0.0 0.0",
                "LIGHT_NAMED apt_beacon_green_axial 0.0 0.0 0.0",
                "ANIM_end",
            ])

        out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return len(vt_list), n_idx // 3


# =============================================================================
# HERO MODEL DEFINITIONS (100% USGS 3DEP 1m LiDAR + Visual Study Calibrated)
# =============================================================================

def build_control_tower():
    """KRNM ATCT: 4-story warm beige shaft, wrap-around catwalk, slanted cab, base shed, rotating beacon."""
    b = HeroBuilder("krnm_control_tower")
    # Foundation skirt + concrete pad
    b.add_box(0, 0, -1.0, 8.6, 8.6, 1.15, "CONCRETE_PAD")
    # 4-story square-chamfered tan stucco shaft (7.2 x 7.2 m, z = 0..10.8 m)
    b.add_box(0, 0, 0.0, 7.2, 7.2, 10.8, "STUCCOTAN", top_tile="ROOF_SLATE_METAL")
    # Subtle horizontal architectural floor reveal bands
    for fz in (3.1, 6.2, 9.2):
        b.add_box(0, 0, fz, 7.38, 7.38, 0.24, "DARK_STEEL")
    # Punched lower-story office windows on all 4 shaft faces (levels 2 & 3)
    for fz in (3.6, 6.7):
        b.add_box(0, -3.64, fz, 4.4, 0.14, 1.8, "OFFICE_WINDOWS")
        b.add_box(0, +3.64, fz, 4.4, 0.14, 1.8, "OFFICE_WINDOWS")
        b.add_box(+3.64, 0, fz, 0.14, 4.4, 1.8, "OFFICE_WINDOWS")
        b.add_box(-3.64, 0, fz, 0.14, 4.4, 1.8, "OFFICE_WINDOWS")
    # Ground entry door & overhang on north/rear side
    b.add_box(0, +3.65, 0.15, 1.4, 0.16, 2.3, "DARK_STEEL")
    b.add_box(0, +4.20, 2.45, 2.4, 1.2, 0.18, "DARK_STEEL")

    # Adjacent single-story flat-roofed beige generator/admin building to the West (-X)
    b.add_box(-7.6, 0.4, -0.8, 6.2, 4.4, 3.9, "STUCCOTAN", top_tile="ROOF_SLATE_METAL")
    b.add_box(-7.6, 0.4, 3.1, 6.45, 4.65, 0.22, "DARK_STEEL", top_tile="ROOF_SLATE_METAL")
    b.add_box(-7.6, -1.84, 1.2, 2.8, 0.14, 1.2, "OFFICE_WINDOWS")
    b.add_box(-10.74, 0.4, 0.1, 0.14, 1.8, 2.1, "DARK_STEEL")  # Generator louver door

    # Under-catwalk flared dark-steel collar & angled support brackets
    b.add_box(0, 0, 10.60, 7.8, 7.8, 0.35, "DARK_STEEL")
    b.add_box(0, 0, 10.95, 9.6, 9.6, 0.28, "DARK_STEEL", top_tile="CONCRETE_PAD")
    for sx_s in (-3.6, 0.0, 3.6):
        b.add_box(sx_s, -4.1, 10.1, 0.22, 1.4, 0.85, "DARK_STEEL")
        b.add_box(sx_s, +4.1, 10.1, 0.22, 1.4, 0.85, "DARK_STEEL")
        b.add_box(-4.1, sx_s, 10.1, 1.4, 0.22, 0.85, "DARK_STEEL")
        b.add_box(+4.1, sx_s, 10.1, 1.4, 0.22, 0.85, "DARK_STEEL")
    # Wrap-around exterior catwalk safety railing
    b.add_railing_rect(0, 0, 11.23, 9.45, 9.45, h=1.05, tile="DARK_STEEL")

    # Lower cab solid apron wall (z = 11.23..12.15 m)
    b.add_prism_oct(0, 0, 11.23, 12.15, 4.15, 4.25, "STUCCOTAN", skip_top=True)
    # Outward-slanted 8-sided dark-tinted glass cab (z = 12.15..14.55 m)
    b.add_prism_oct(0, 0, 12.15, 14.55, 4.25, 4.72, "TOWER_GLASS", top_tile="DARK_STEEL", skip_top=True)
    # Corner mullion ribs around cab
    for i in range(8):
        a = math.radians(22.5 + i * 45.0)
        mx, my = 4.48 * math.cos(a), 4.48 * math.sin(a)
        b.add_box(mx, my, 12.15, 0.16, 0.16, 2.40, "DARK_STEEL")

    # Thick overhanging white/cream flat roof cap & brow fascia (z = 14.55..15.75 m, matching 15.8m LiDAR!)
    b.add_prism_oct(0, 0, 14.55, 14.80, 4.78, 5.05, "DARK_STEEL", skip_top=True)
    b.add_prism_oct(0, 0, 14.80, 15.72, 5.05, 5.05, "CORR_WHITE", top_tile="ROOF_SLATE_METAL")
    # Rooftop mechanical HVAC box + comms antennas + wind anemometer
    b.add_box(-1.6, 1.4, 15.72, 1.5, 1.2, 0.72, "DARK_STEEL")
    for ax, ay, ah in [(2.5, 2.2, 2.3), (2.2, -2.4, 2.0), (-2.6, -2.0, 2.1), (-2.2, 2.5, 1.9)]:
        b.add_cylinder_v(ax, ay, 15.72, 15.72 + ah, 0.04, 0.02, 6, "DARK_STEEL")
    # Central beacon pedestal & rotating airport beacon (top ~18.0 m matching LiDAR max=18.02 m!)
    b.add_cylinder_v(0, 0, 15.72, 17.55, 0.22, 0.14, 10, "DARK_STEEL")
    b.add_cylinder_v(0, 0, 17.55, 17.95, 0.32, 0.32, 10, "CORR_WHITE", top_tile="DARK_STEEL")
    b.beacon_pos = (0.0, 0.0, 17.85)

    # 4 corner red aviation obstruction lights on roof parapet
    for ox, oy in [(-3.3, -3.3), (3.3, -3.3), (3.3, 3.3), (-3.3, 3.3)]:
        b.add_obs_red(ox, oy, 15.95, small=False)
    # Ramp security floodlights on tower base facing south (-Y) toward TWY A
    b.add_apron_flood(-2.2, -3.7, 4.2, 0.0, -0.8, -0.65, intensity=9000.0)
    b.add_apron_flood(+2.2, -3.7, 4.2, 0.0, -0.8, -0.65, intensity=9000.0)
    return b


def build_calfire_tank_farm():
    """CAL FIRE / USFS Ramona Air Attack Base: Twin red Phos-Chek tanks, bulk silo, green canopy, loading manifolds."""
    b = HeroBuilder("krnm_calfire_tank_farm")
    # Poured concrete containment pad & apron curb (centered at 33.039990, -116.911610)
    b.add_box(0.0, 0.0, -0.6, 22.0, 38.0, 0.72, "CONCRETE_PAD")
    # Low containment berm curbs around retardant tank basin
    b.add_box(0.0, -20.2, 0.12, 19.0, 0.35, 0.35, "CONCRETE_PAD")
    b.add_box(-9.4, -12.5, 0.12, 0.35, 15.5, 0.35, "CONCRETE_PAD")
    b.add_box(+9.4, -12.5, 0.12, 0.35, 15.5, 0.35, "CONCRETE_PAD")

    # Twin Signal-Red Horizontal Cylindrical Phos-Chek Retardant Tanks (exact LiDAR positions & 3.0x13.0x3.44m dims!)
    for tx, ty in [(-4.4, -13.6), (+5.1, -12.8)]:
        # Tank barrel: radius 1.38m centered at z = 2.02m -> top = 3.40m (matches LiDAR 3.43m!)
        b.add_cylinder_h_y(tx, ty, 2.02, radius=1.38, length=12.4, segs=20, tile="RETARDANT_RED", cap_segs=4)
        # Red structural steel cradles & trailer chassis frame underneath
        for sy in (-4.8, -1.6, 1.6, 4.8):
            b.add_box(tx, ty + sy, 0.12, 2.4, 0.38, 1.25, "RETARDANT_RED")
        # Dual-axle trailer wheel assemblies on north end & landing gear jacks on south end (matching PC-10 photo!)
        for wx in (-1.05, +1.05):
            for wy in (-4.2, -5.2):
                b.add_box(tx + wx, ty + wy, 0.12, 0.38, 0.92, 0.92, "DARK_STEEL")
            b.add_box(tx + wx, ty + 4.4, 0.12, 0.24, 0.24, 1.15, "DARK_STEEL")
        # Top catwalk deck & tubular safety railings along full tank length
        b.add_box(tx, ty, 3.40, 1.05, 12.0, 0.08, "DARK_STEEL")
        b.add_railing_rect(tx, ty, 3.48, 1.05, 11.8, h=0.92, tile="RETARDANT_RED")
        # Side access ladder (east side)
        b.add_box(tx + 1.44, ty + 1.2, 0.12, 0.08, 0.08, 3.55, "RETARDANT_RED")
        b.add_box(tx + 1.44, ty + 1.7, 0.12, 0.08, 0.08, 3.55, "RETARDANT_RED")
        for rz in range(1, 11):
            b.add_box(tx + 1.44, ty + 1.45, rz * 0.33, 0.06, 0.50, 0.05, "RETARDANT_RED")
        # Black heavy-duty flexible manifold pipes coming off north end toward bulk tank
        for px in (-0.45, 0.0, 0.45):
            b.add_box(tx + px, ty + 7.2, 0.75, 0.18, 2.6, 0.18, "DARK_STEEL")

    # Bulk Vertical Cylindrical Storage Tank (light-beige corrugated bolted steel, exact LiDAR 33.040019, -116.911609 -> local (0.1, +3.2))
    b.add_cylinder_v(0.1, +3.2, 0.12, 4.65, 4.75, 4.75, 28, "CORR_BEIGE", top_tile="ROOF_WHITE_METAL", cone_h=0.55)
    # Top safety ring curb & vertical cage ladder on east side
    b.add_cylinder_v(0.1, +3.2, 4.65, 4.88, 4.82, 4.82, 28, "DARK_STEEL", top_tile="ROOF_WHITE_METAL")
    b.add_box(4.92, +3.2, 0.12, 0.28, 0.65, 4.85, "DARK_STEEL")
    # Overhead steel transfer pipe connecting bulk tank to mixing manifold
    b.add_box(0.1, +9.4, 2.45, 0.24, 7.6, 0.24, "DARK_STEEL")

    # Forest-Green Steel Loading Operations Canopy (exact LiDAR 33.040139, -116.911624 -> local (-1.3, +16.5), 15.0x11.0x2.95m!)
    cx_c, cy_c = -1.3, +16.5
    b.add_box(cx_c, cy_c, 2.95, 15.0, 11.0, 0.42, "DOOR_FOREST_GREEN", top_tile="ROOF_SLATE_METAL")
    # 6 Structural dark-steel H-columns
    for hx in (-6.6, 0.0, +6.6):
        for hy in (-4.6, +4.6):
            b.add_box(cx_c + hx, cy_c + hy, 0.12, 0.30, 0.30, 2.83, "DARK_STEEL")
    # Crisp clean-room "RAMONA AIR ATTACK BASE" fascia signboard on east & south canopy edges
    b.add_box(cx_c + 7.56, cy_c, 2.70, 0.12, 6.4, 1.35, "SIGN_CALFIRE_BASE")
    b.add_box(cx_c, cy_c - 5.56, 2.70, 6.4, 0.12, 1.35, "SIGN_CALFIRE_BASE")
    # Flagpole mast atop canopy roof (seen in Wikimedia Phos-Chek photo!)
    b.add_cylinder_v(cx_c + 2.0, cy_c - 2.0, 3.37, 7.2, 0.05, 0.03, 8, "DARK_STEEL")
    # Pump skid & valve manifold station under canopy
    b.add_box(cx_c - 2.0, cy_c, 0.12, 4.2, 2.4, 1.35, "RETARDANT_RED", top_tile="DARK_STEEL")
    b.add_box(cx_c + 2.5, cy_c + 1.2, 0.12, 2.4, 1.6, 1.20, "DARK_STEEL")

    # Pit 1 & Pit 2 Concrete & Steel Retardant Loading Manifold Pedestals on East Edge
    for py in (-10.0, +11.0):
        b.add_box(10.2, py, 0.12, 1.6, 3.0, 1.15, "CONCRETE_PAD")
        b.add_box(10.2, py, 1.27, 0.9, 1.8, 0.75, "RETARDANT_RED")
        b.add_box(10.7, py, 0.85, 0.35, 0.35, 0.95, "DARK_STEEL")

    # Photometric under-canopy & loading-pit work floodlights
    b.add_apron_flood(cx_c + 6.8, cy_c - 2.0, 2.90, +0.7, 0.0, -0.7, intensity=14000.0)
    b.add_apron_flood(cx_c + 6.8, cy_c + 2.0, 2.90, +0.7, 0.0, -0.7, intensity=14000.0)
    b.add_apron_flood(cx_c, cy_c - 4.8, 2.90, 0.0, -0.6, -0.8, intensity=12000.0)
    b.add_obs_red(cx_c + 2.0, cy_c - 2.0, 7.25, small=True)
    return b


def build_calfire_mix_plant():
    """CAL FIRE Retardant Mix Plant (way/904323147: 18.0x17.4m, 6.24m eave / 7.84m ridge) + West Ops Wing."""
    b = HeroBuilder("krnm_calfire_mix_plant")
    # Main mixing plant (N-S 18.0m, E-W 17.4m)
    b.add_box(0, 0, -0.8, 17.4, 18.0, 7.04, "CORR_BEIGE", skip_top=True)
    b.add_gable_roof(0, 0, 6.24, 7.84, 17.4, 18.0, "ROOF_SLATE_METAL", "CORR_BEIGE", ridge_axis="Y", overhang=0.55)
    # Dark green trim fascia along eaves
    b.add_box(+8.95, 0, 5.95, 0.25, 18.5, 0.45, "DOOR_FOREST_GREEN")
    b.add_box(-8.95, 0, 5.95, 0.25, 18.5, 0.45, "DOOR_FOREST_GREEN")
    # Roll-up industrial loading door on East face (+X) + clerestory light band
    b.add_box(+8.74, -2.0, 0.0, 0.16, 6.2, 4.6, "DOOR_FOREST_GREEN")
    b.add_box(+8.74, +4.5, 1.4, 0.16, 5.2, 2.2, "OFFICE_WINDOWS")
    b.add_box(+8.74, 0.0, 5.05, 0.14, 15.0, 0.85, "HANGAR_CLERESTORY")
    # Safety bollards flanking roll-up door
    for by in (-5.4, +1.4):
        b.add_cylinder_v(+9.2, by, 0.0, 1.05, 0.11, 0.11, 8, "RETARDANT_RED")
    # Rooftop powder cyclone/exhaust silo stack (reaches 9.0m matching LiDAR max=9.01m!)
    b.add_cylinder_v(-2.2, +2.0, 6.8, 9.0, 0.72, 0.65, 14, "DARK_STEEL", cone_h=0.25)
    # Attached lower West Operations/Pump Wing (way/910315066: 10.6x8.5x2.6m)
    b.add_box(-13.8, +2.8, -0.8, 10.4, 8.5, 3.45, "CORR_BEIGE", top_tile="ROOF_SLATE_METAL")
    b.add_box(-13.8, +2.8, 2.65, 10.8, 8.9, 0.28, "DOOR_FOREST_GREEN", top_tile="ROOF_SLATE_METAL")
    b.add_box(-13.8, -1.50, 0.9, 5.5, 0.14, 1.35, "OFFICE_WINDOWS")
    # Ramp floodlights
    b.add_apron_flood(+8.9, -2.0, 5.8, +0.8, 0.0, -0.6, intensity=12000.0)
    b.add_apron_flood(0.0, -9.1, 5.8, 0.0, -0.8, -0.6, intensity=10000.0)
    return b


def build_calfire_ops_hq():
    """CAL FIRE Air Attack Ready Room / Barracks (way/904323146: 31.6x11.2m, 5.39m eave / 6.13m ridge, az=10.4)."""
    b = HeroBuilder("krnm_calfire_ops_hq")
    b.add_box(0, 0, -0.8, 11.2, 31.6, 6.19, "STUCCOTAN", skip_top=True)
    b.add_gable_roof(0, 0, 5.39, 6.13, 11.2, 31.6, "ROOF_SLATE_METAL", "STUCCOTAN", ridge_axis="Y", overhang=0.65)
    # Dark green roof fascia & covered front walkway awning facing East (+X toward loading pits!)
    b.add_box(+5.85, 0, 5.05, 0.24, 32.4, 0.42, "DOOR_FOREST_GREEN")
    b.add_box(-5.85, 0, 5.05, 0.24, 32.4, 0.42, "DOOR_FOREST_GREEN")
    b.add_box(+6.95, 0, 3.15, 2.7, 26.0, 0.22, "DOOR_FOREST_GREEN", top_tile="ROOF_SLATE_METAL")
    for py in (-12.0, -6.0, 0.0, +6.0, +12.0):
        b.add_box(+8.15, py, 0.0, 0.18, 0.18, 3.15, "DARK_STEEL")
    # Illuminated ready-room & operations windows along East & West facades
    for wy in (-9.0, 0.0, +9.0):
        b.add_box(+5.64, wy, 1.35, 0.14, 6.4, 2.2, "OFFICE_WINDOWS")
        b.add_box(-5.64, wy, 1.55, 0.14, 5.6, 1.8, "OFFICE_WINDOWS")
    # Rooftop HVAC boxes
    for hy in (-7.0, +7.0):
        b.add_box(-1.5, hy, 5.7, 1.8, 1.6, 0.85, "DARK_STEEL")
    # Floodlights illuminating air attack walkway & apron
    for fy in (-10.0, 0.0, +10.0):
        b.add_apron_flood(+8.3, fy, 3.2, +0.75, 0.0, -0.65, intensity=9000.0)
    return b


def build_calfire_hangar():
    """NE CAL FIRE Apparatus / Maintenance Hangar (way/904323145: 18.9x18.3m, 7.18m eave / 8.35m ridge)."""
    b = HeroBuilder("krnm_calfire_hangar")
    b.add_box(0, 0, -0.8, 18.9, 18.3, 7.98, "CORR_BEIGE", skip_top=True)
    b.add_gable_roof(0, 0, 7.18, 8.35, 18.9, 18.3, "ROOF_SLATE_METAL", "CORR_BEIGE", ridge_axis="Y", overhang=0.50)
    # Signal-red CAL FIRE identity stripe band around upper walls
    b.add_box(0, 0, 6.45, 19.06, 18.46, 0.48, "RETARDANT_RED", skip_top=True, skip_bottom=True)
    # Tall main aircraft/apparatus doors on South face (-Y)
    b.add_box(0, -9.20, 0.0, 14.2, 0.20, 5.6, "DOOR_FOREST_GREEN")
    b.add_box(0, -9.24, 5.65, 14.4, 0.24, 0.35, "RETARDANT_RED")
    # Clerestory translucent window bands on East & West sides
    b.add_box(+9.50, 0, 5.2, 0.14, 14.0, 0.95, "HANGAR_CLERESTORY")
    b.add_box(-9.50, 0, 5.2, 0.14, 14.0, 0.95, "HANGAR_CLERESTORY")
    b.add_obs_red(0.0, 0.0, 8.55, small=True)
    b.add_apron_flood(-4.5, -9.3, 6.3, 0.0, -0.75, -0.65, intensity=12000.0)
    b.add_apron_flood(+4.5, -9.3, 6.3, 0.0, -0.75, -0.65, intensity=12000.0)
    return b


def build_classic_rotors_museum():
    """Classic Rotors Rare & Vintage Rotorcraft Museum (way/113756065: 32.0x31.0m, 6.84m eave / 7.40m ridge, az=10.1)."""
    b = HeroBuilder("krnm_classic_rotors_museum")
    b.add_box(0, 0, -0.8, 31.0, 32.0, 7.64, "CORR_WHITE", skip_top=True)
    b.add_gable_roof(0, 0, 6.84, 7.40, 31.0, 32.0, "ROOF_WHITE_METAL", "CORR_WHITE", ridge_axis="Y", overhang=0.55)
    # Crisp Royal-Blue Fascia Trim Band around full building perimeter
    b.add_box(0, 0, 6.30, 31.30, 32.30, 0.56, "DOOR_SLATE_BLUE", skip_top=True, skip_bottom=True)
    # Wide multi-panel sliding hangar doors on South face (-Y) opening to rotorcraft display apron
    b.add_box(0, -16.06, 0.0, 22.0, 0.22, 5.10, "DOOR_SLATE_BLUE")
    # Bold procedural clean-room "CLASSIC ROTORS" signboard centered above the main doors!
    b.add_box(0, -16.22, 5.15, 11.2, 0.16, 1.72, "SIGN_CLASSIC_ROTORS")
    # Visitor entry side office window & awning on SE corner
    b.add_box(+12.8, -16.08, 1.1, 3.8, 0.16, 2.2, "OFFICE_WINDOWS")
    b.add_box(+12.8, -16.90, 3.35, 4.4, 1.6, 0.18, "DOOR_SLATE_BLUE")
    # Translucent clerestory strips along East & West walls
    b.add_box(+15.56, 0, 5.05, 0.14, 26.0, 0.95, "HANGAR_CLERESTORY")
    b.add_box(-15.56, 0, 5.05, 0.14, 26.0, 0.95, "HANGAR_CLERESTORY")
    # Ramp security floodlights flanking signboard cleanly
    for fx in (-10.5, +10.5):
        b.add_apron_flood(fx, -16.2, 6.3, 0.0, -0.75, -0.65, intensity=11000.0)
    return b


def build_north_fbo_office():
    """North Ramp FBO / Operations Office (way/904323148: 19.1x8.8m, 4.45m eave / 5.45m ridge)."""
    b = HeroBuilder("krnm_north_fbo_office")
    b.add_box(0, 0, -0.8, 19.1, 8.8, 5.25, "CORR_WHITE", skip_top=True)
    b.add_gable_roof(0, 0, 4.45, 5.45, 19.1, 8.8, "ROOF_SLATE_METAL", "CORR_WHITE", ridge_axis="X", overhang=0.65)
    # Navy-blue FBO fascia & shaded south entry canopy facing TWY A / transient ramp
    b.add_box(0, 0, 4.05, 19.4, 9.1, 0.45, "DOOR_SLATE_BLUE", skip_top=True, skip_bottom=True)
    b.add_box(0, -5.50, 2.85, 12.0, 2.2, 0.22, "DOOR_SLATE_BLUE", top_tile="ROOF_SLATE_METAL")
    for px in (-5.5, -1.8, +1.8, +5.5):
        b.add_box(px, -6.45, 0.0, 0.18, 0.18, 2.85, "DARK_STEEL")
    # Warm-lit glazed pilot lounge storefront on South (-Y) & North (+Y)
    b.add_box(0, -4.46, 0.45, 14.5, 0.16, 2.35, "OFFICE_WINDOWS")
    b.add_box(0, +4.46, 1.15, 11.0, 0.16, 1.85, "OFFICE_WINDOWS")
    # Crisp clean-room "RAMONA AIRPORT • KRNM • FBO" signboard above entry canopy
    b.add_box(0, -4.60, 3.25, 7.6, 0.16, 1.15, "SIGN_FBO_RAMONA")
    # Rooftop HVAC
    b.add_box(-4.0, 1.0, 4.9, 1.6, 1.4, 0.72, "DARK_STEEL")
    b.add_box(+4.0, 1.0, 4.9, 1.6, 1.4, 0.72, "DARK_STEEL")
    # Apron floodlights
    b.add_apron_flood(-5.5, -6.5, 2.85, 0.0, -0.7, -0.7, intensity=10000.0)
    b.add_apron_flood(+5.5, -6.5, 2.85, 0.0, -0.7, -0.7, intensity=10000.0)
    return b


def build_west_hangar_south():
    """Signature West Ramp Hangar South (way/113756069: 58.8x31.3m, 6.55m ridge) w/ 2-story office & forest-green doors."""
    b = HeroBuilder("krnm_west_hangar_south")
    # Main white corrugated box hangar (58.8 m E-W along X, 31.3 m N-S along Y)
    b.add_box(0, 0, -0.8, 58.8, 31.3, 6.70, "CORR_WHITE", skip_top=True)
    b.add_gable_roof(0, 0, 5.90, 6.60, 58.8, 31.3, "ROOF_WHITE_METAL", "CORR_WHITE", ridge_axis="X", overhang=0.45)
    # Dark forest-green roof trim fascia
    b.add_box(0, 0, 5.60, 59.1, 31.6, 0.35, "DOOR_FOREST_GREEN", skip_top=True, skip_bottom=True)
    # Signature DARK FOREST-GREEN sliding hangar doors on South (-Y, facing TWY A) & East (+X)
    b.add_box(-12.5, -15.70, 0.0, 26.0, 0.22, 5.10, "DOOR_FOREST_GREEN")
    b.add_box(+29.46, 0.0, 0.0, 0.22, 22.0, 5.10, "DOOR_FOREST_GREEN")
    # Iconic Two-Story White Office Wing on SE face (facing TWY A, matching OTC 46:51 video!)
    b.add_box(+16.5, -15.85, 0.0, 22.0, 0.45, 5.75, "CORR_WHITE")
    b.add_box(+16.5, -16.12, 0.85, 19.5, 0.14, 4.40, "OFFICE_WINDOWS")
    # Clerestory translucent window strips on North & West walls
    b.add_box(0.0, +15.70, 4.65, 50.0, 0.14, 0.85, "HANGAR_CLERESTORY")
    b.add_box(-29.46, 0.0, 4.65, 0.14, 24.0, 0.85, "HANGAR_CLERESTORY")
    # Ramp floodlights along TWY A side
    for fx in (-20.0, -5.0, +15.0):
        b.add_apron_flood(fx, -16.0, 5.7, 0.0, -0.75, -0.65, intensity=12000.0)
    return b


def build_west_hangar_north():
    """Signature West Ramp Hangar North (way/113756046: 37.0x31.7m, 7.01m ridge) w/ forest-green doors."""
    b = HeroBuilder("krnm_west_hangar_north")
    b.add_box(0, 0, -0.8, 37.0, 31.7, 7.15, "CORR_WHITE", skip_top=True)
    b.add_gable_roof(0, 0, 6.35, 7.05, 37.0, 31.7, "ROOF_WHITE_METAL", "CORR_WHITE", ridge_axis="X", overhang=0.45)
    b.add_box(0, 0, 6.02, 37.3, 32.0, 0.36, "DOOR_FOREST_GREEN", skip_top=True, skip_bottom=True)
    # Tall forest-green sliding hangar doors on East (+X) & South (-Y)
    b.add_box(+18.56, 0.0, 0.0, 0.22, 23.0, 5.45, "DOOR_FOREST_GREEN")
    b.add_box(0.0, -15.90, 0.0, 24.0, 0.22, 5.45, "DOOR_FOREST_GREEN")
    # Clerestory & office windows
    b.add_box(-18.56, 0.0, 4.95, 0.14, 24.0, 0.90, "HANGAR_CLERESTORY")
    b.add_box(0.0, +15.90, 4.95, 28.0, 0.14, 0.90, "HANGAR_CLERESTORY")
    b.add_apron_flood(+18.8, -6.0, 6.1, +0.75, 0.0, -0.65, intensity=11000.0)
    b.add_apron_flood(+18.8, +6.0, 6.1, +0.75, 0.0, -0.65, intensity=11000.0)
    return b


def build_south_fbo_hangar():
    """South Ramp Main FBO Hangar — Pacific Executive Aviation (way/113756093: 50.3x37.6m, 7.64m eave / 8.47m ridge)."""
    b = HeroBuilder("krnm_south_fbo_hangar")
    # THE prominent bright-white pitched-roof corporate hangar on left final for RWY 27!
    b.add_box(0, 0, -0.8, 50.3, 37.6, 8.44, "CORR_WHITE", skip_top=True)
    b.add_gable_roof(0, 0, 7.64, 8.50, 50.3, 37.6, "ROOF_WHITE_METAL", "CORR_WHITE", ridge_axis="X", overhang=0.55)
    # Crisp navy-blue fascia accent band
    b.add_box(0, 0, 7.15, 50.6, 37.9, 0.52, "DOOR_SLATE_BLUE", skip_top=True, skip_bottom=True)
    # Wide bi-fold corporate hangar doors facing North (+Y toward RWY 27 & Taxiway B!)
    b.add_box(0, +18.86, 0.0, 38.0, 0.24, 6.20, "DOOR_SLATE_BLUE")
    # Bold FBO header signboard facing RWY 27
    b.add_box(0, +19.04, 6.38, 12.0, 0.16, 1.30, "SIGN_FBO_RAMONA")
    # Translucent clerestory strips on East, West, South sides
    b.add_box(+25.22, 0, 5.85, 0.14, 30.0, 0.95, "HANGAR_CLERESTORY")
    b.add_box(-25.22, 0, 5.85, 0.14, 30.0, 0.95, "HANGAR_CLERESTORY")
    b.add_box(0, -18.86, 5.85, 42.0, 0.14, 0.95, "HANGAR_CLERESTORY")
    # Aviation obstruction lights on roof ridge ends (right next to RWY 27 approach!)
    b.add_obs_red(-24.5, 0.0, 8.70, small=True)
    b.add_obs_red(+24.5, 0.0, 8.70, small=True)
    # Apron floodlights facing North (+Y), flanking the signboard cleanly
    for fx in (-16.0, -8.0, +8.0, +16.0):
        b.add_apron_flood(fx, +19.0, 7.2, 0.0, +0.75, -0.65, intensity=12000.0)
    return b


def build_south_fbo_terminal():
    """South Ramp FBO Terminal & Office (way/113756085: 46.9x19.5m, 5.06m eave / 5.67m ridge)."""
    b = HeroBuilder("krnm_south_fbo_terminal")
    # Charcoal-slate roofed FBO terminal flanked right beside the big white hangar!
    b.add_box(0, 0, -0.8, 46.9, 19.5, 5.86, "STUCCOTAN", skip_top=True)
    b.add_gable_roof(0, 0, 5.06, 5.70, 46.9, 19.5, "ROOF_SLATE_METAL", "STUCCOTAN", ridge_axis="X", overhang=0.65)
    # Slate roof trim fascia
    b.add_box(0, 0, 4.70, 47.2, 19.8, 0.40, "DARK_STEEL", skip_top=True, skip_bottom=True)
    # Executive glass lobby storefront & shaded porte-cochere facing North (+Y toward ramp!)
    b.add_box(-4.0, +9.82, 0.45, 22.0, 0.16, 3.10, "OFFICE_WINDOWS")
    b.add_box(-4.0, +11.40, 3.65, 16.0, 3.2, 0.24, "DARK_STEEL", top_tile="ROOF_SLATE_METAL")
    for px in (-11.0, -4.0, +3.0):
        b.add_box(px, +12.80, 0.0, 0.24, 0.24, 3.65, "DARK_STEEL")
    # Side shop hangar bay on East end (+X)
    b.add_box(+15.0, +9.82, 0.0, 12.0, 0.20, 4.20, "DOOR_SLATE_BLUE")
    # Rear parking lot windows
    b.add_box(0, -9.82, 1.25, 28.0, 0.16, 2.20, "OFFICE_WINDOWS")
    # Rooftop HVAC units
    for hx in (-10.0, +2.0, +14.0):
        b.add_box(hx, -2.0, 5.3, 2.0, 1.8, 0.78, "DARK_STEEL")
    # Apron floodlights facing North (+Y)
    for fx in (-12.0, 0.0, +14.0):
        b.add_apron_flood(fx, +10.0, 4.7, 0.0, +0.75, -0.65, intensity=11000.0)
    return b


# Exact USGS 3DEP 1m LiDAR + OSM Placement Manifest
PLACEMENTS = [
    ("krnm_control_tower",         build_control_tower,         33.040650, -116.916700, 10.0),
    ("krnm_calfire_tank_farm",     build_calfire_tank_farm,     33.039990, -116.911610,  0.0),
    ("krnm_calfire_mix_plant",     build_calfire_mix_plant,     33.040200, -116.911826,  0.0),
    ("krnm_calfire_ops_hq",        build_calfire_ops_hq,        33.040613, -116.911789, 10.4),
    ("krnm_calfire_hangar",        build_calfire_hangar,        33.040933, -116.911528,  0.0),
    ("krnm_classic_rotors_museum", build_classic_rotors_museum, 33.040839, -116.912215, 10.1),
    ("krnm_north_fbo_office",      build_north_fbo_office,      33.040388, -116.912966,  0.5),
    ("krnm_west_hangar_south",     build_west_hangar_south,     33.040383, -116.914931, 10.2),
    ("krnm_west_hangar_north",     build_west_hangar_north,     33.040796, -116.914644, 10.0),
    ("krnm_south_fbo_hangar",      build_south_fbo_hangar,      33.036689, -116.909518,  9.6),
    ("krnm_south_fbo_terminal",    build_south_fbo_terminal,    33.036853, -116.910079,  9.7),
]


def setup_pbr_material(emission_strength=0.0):
    mat = bpy.data.materials.new("KRNM_4K_PBR_Atlas")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    # Albedo
    tex_alb = nt.nodes.new("ShaderNodeTexImage")
    tex_alb.image = bpy.data.images.load(str(TEX_DIR / "krnm_atlas.png"))
    tex_alb.image.colorspace_settings.name = "sRGB"
    nt.links.new(tex_alb.outputs["Color"], bsdf.inputs["Base Color"])

    # Roughness
    tex_rgh = nt.nodes.new("ShaderNodeTexImage")
    tex_rgh.image = bpy.data.images.load(str(TEX_DIR / "krnm_atlas_rough.png"))
    tex_rgh.image.colorspace_settings.name = "Non-Color"
    nt.links.new(tex_rgh.outputs["Color"], bsdf.inputs["Roughness"])

    # Metallic
    tex_met = nt.nodes.new("ShaderNodeTexImage")
    tex_met.image = bpy.data.images.load(str(TEX_DIR / "krnm_atlas_metal.png"))
    tex_met.image.colorspace_settings.name = "Non-Color"
    nt.links.new(tex_met.outputs["Color"], bsdf.inputs["Metallic"])

    # Normal
    tex_nrm = nt.nodes.new("ShaderNodeTexImage")
    tex_nrm.image = bpy.data.images.load(str(TEX_DIR / "krnm_atlas_norm_rgb.png"))
    tex_nrm.image.colorspace_settings.name = "Non-Color"
    nrm_node = nt.nodes.new("ShaderNodeNormalMap")
    nrm_node.inputs["Strength"].default_value = 0.85
    nt.links.new(tex_nrm.outputs["Color"], nrm_node.inputs["Color"])
    nt.links.new(nrm_node.outputs["Normal"], bsdf.inputs["Normal"])

    # Night Emissive (_LIT)
    tex_lit = nt.nodes.new("ShaderNodeTexImage")
    tex_lit.image = bpy.data.images.load(str(TEX_DIR / "krnm_atlas_LIT.png"))
    tex_lit.image.colorspace_settings.name = "sRGB"
    nt.links.new(tex_lit.outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = emission_strength

    return mat, bsdf


def setup_context_ground(scene_col):
    """Build subtle Ramona valley ground, Runway 9/27, Taxiway Alpha, and aprons ONLY for Cycles review renders."""
    # Valley dirt/dry chaparral floor
    bpy.ops.mesh.primitive_plane_add(size=2400, location=(180, -30, -0.08))
    gnd = bpy.context.active_object
    gnd.name = "_RenderContext_ValleyFloor"
    mg = bpy.data.materials.new("Ctx_ValleyDirt")
    mg.use_nodes = True
    bsdf = mg.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.31, 0.25, 0.17, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.94
    gnd.data.materials.append(mg)

    # Dark asphalt material for RWY 9/27, TWY A, & aprons
    ma = bpy.data.materials.new("Ctx_Asphalt")
    ma.use_nodes = True
    bsdf_a = ma.node_tree.nodes["Principled BSDF"]
    bsdf_a.inputs["Base Color"].default_value = (0.075, 0.078, 0.082, 1.0)
    bsdf_a.inputs["Roughness"].default_value = 0.84

    # Runway 9/27 (1524 x 45.7 m centered at 33.03916, -116.91526, azimuth 100.0 deg)
    rwy_rot = math.radians(-10.0)
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0.0, 0.0, -0.02))
    rwy = bpy.context.active_object
    rwy.name = "_RenderContext_RWY09_27"
    rwy.scale = (1524.0, 45.7, 1.0)
    rwy.rotation_euler = (0, 0, rwy_rot)
    rwy.data.materials.append(ma)

    # Taxiway Alpha parallel 95m north of RWY
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(16.0, 96.0, -0.03))
    twy = bpy.context.active_object
    twy.name = "_RenderContext_TWY_A"
    twy.scale = (1524.0, 14.0, 1.0)
    twy.rotation_euler = (0, 0, rwy_rot)
    twy.data.materials.append(ma)

    # North & South paved aprons
    for nm, loc, sc in [
        ("_RenderContext_NorthApron", (240.0, 155.0, -0.04), (680.0, 140.0, 1.0)),
        ("_RenderContext_WestApron",  (-190.0, 165.0, -0.04), (170.0, 110.0, 1.0)),
        ("_RenderContext_SouthApron", (510.0, -275.0, -0.04), (175.0, 115.0, 1.0)),
    ]:
        bpy.ops.mesh.primitive_plane_add(size=1.0, location=loc)
        ap = bpy.context.active_object
        ap.name = nm
        ap.scale = sc
        ap.rotation_euler = (0, 0, rwy_rot)
        ap.data.materials.append(ma)

    # Light-tan poured concrete CAL FIRE retardant ramp pad
    mc = bpy.data.materials.new("Ctx_CalFireConcrete")
    mc.use_nodes = True
    mc.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.58, 0.54, 0.47, 1.0)
    mc.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.88
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(355.0, 95.0, -0.01))
    cfp = bpy.context.active_object
    cfp.name = "_RenderContext_CalFirePad"
    cfp.scale = (88.0, 130.0, 1.0)
    cfp.data.materials.append(mc)


def configure_cycles(scene, night=False, bsdf=None, night_lights=None):
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 36 if not night else 48
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 2
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"

    # AgX Color Management (exact user spec!)
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        scene.view_settings.look = "None"

    world = scene.world or bpy.data.worlds.new("KRNM_World")
    scene.world = world
    world.use_nodes = True
    wnt = world.node_tree
    wnt.nodes.clear()
    wout = wnt.nodes.new("ShaderNodeOutputWorld")
    wbg = wnt.nodes.new("ShaderNodeBackground")
    wnt.links.new(wbg.outputs["Background"], wout.inputs["Surface"])

    if not night:
        # EXACT USER SPEC: Nishita sky Strength=0.22, exposure=-1.75
        sky = wnt.nodes.new("ShaderNodeTexSky")
        sky.sky_type = "NISHITA"
        sky.sun_disc = True
        sky.sun_elevation = math.radians(34.0)
        sky.sun_rotation = math.radians(218.0)  # Crisp late-afternoon SoCal SW sun illuminating south/west faces!
        sky.air_density = 1.15
        sky.dust_density = 1.35
        sky.ozone_density = 1.0
        wbg.inputs["Strength"].default_value = 0.22
        wnt.links.new(sky.outputs["Color"], wbg.inputs["Color"])
        scene.view_settings.exposure = -1.75
        if bsdf is not None:
            bsdf.inputs["Emission Strength"].default_value = 0.0
        if night_lights:
            for lobj in night_lights:
                lobj.hide_render = True
    else:
        # Deep astronomical blue-hour / nighttime sky so LIT windows, red obs lights, & ramp floodlights pop!
        wbg.inputs["Color"].default_value = (0.008, 0.014, 0.032, 1.0)
        wbg.inputs["Strength"].default_value = 0.35
        scene.view_settings.exposure = 0.25
        if bsdf is not None:
            bsdf.inputs["Emission Strength"].default_value = 3.8
        if night_lights:
            for lobj in night_lights:
                lobj.hide_render = False


def render_view(scene, cam, loc, target, lens_mm, out_path):
    cam.location = Vector(loc)
    direction = Vector(target) - cam.location
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = lens_mm
    cam.data.clip_end = 5000.0
    scene.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)
    print(f"[Render] Saved {out_path}")


def main():
    # Clean scene
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    mat, bsdf = setup_pbr_material(emission_strength=0.0)

    hero_col = bpy.data.collections.new("KRNM_Hero_Models")
    scene.collection.children.link(hero_col)
    light_col = bpy.data.collections.new("KRNM_Night_Lights")
    scene.collection.children.link(light_col)

    LAT0, LON0 = 33.0391667, -116.9152500
    M_PER_LAT = 110906.0
    M_PER_LON = 111320.0 * math.cos(math.radians(LAT0))

    manifest = []
    world_positions = {}
    night_lights = []

    for name, fn, lat, lon, hdg in PLACEMENTS:
        builder = fn()
        n_v, n_t = builder.export_xp12_obj8(OBJ_DIR / f"{name}.obj")
        obj = builder.to_blender_object(mat, hero_col)

        # Place in Blender Site Assembly at exact real-world ENU meters & heading
        ex = (lon - LON0) * M_PER_LON
        ey = (lat - LAT0) * M_PER_LAT
        obj.location = (ex, ey, 0.0)
        # X-Plane heading rotates CW around Up -> Blender Z rotation is -hdg!
        obj.rotation_euler = (0.0, 0.0, math.radians(-hdg))
        world_positions[name] = (ex, ey, hdg)

        # Add Cycles physical lights matching XP12 LIGHT_NAMED / LIGHT_PARAM for night preview
        rot_m = Matrix.Rotation(math.radians(-hdg), 3, "Z")
        for lname, bx, by, bz in builder.lights_named:
            wp = Vector((ex, ey, 0.0)) + rot_m @ Vector((bx, by, bz))
            ld = bpy.data.lights.new(f"{name}_obs", type="POINT")
            ld.color = (1.0, 0.06, 0.03)
            ld.energy = 850.0 if "sml" not in lname else 450.0
            ld.shadow_soft_size = 0.25
            lo = bpy.data.objects.new(f"{name}_obs", ld)
            lo.location = wp
            light_col.objects.link(lo)
            night_lights.append(lo)

        if builder.beacon_pos is not None:
            bx, by, bz = builder.beacon_pos
            wp = Vector((ex, ey, 0.0)) + rot_m @ Vector((bx, by, bz))
            ld = bpy.data.lights.new(f"{name}_beacon", type="POINT")
            ld.color = (0.45, 1.0, 0.72)
            ld.energy = 3200.0
            ld.shadow_soft_size = 0.35
            lo = bpy.data.objects.new(f"{name}_beacon", ld)
            lo.location = wp
            light_col.objects.link(lo)
            night_lights.append(lo)

        for pname, bx, by, bz, params in builder.lights_param:
            if pname == "spot_params_sp_pm":
                wp = Vector((ex, ey, 0.0)) + rot_m @ Vector((bx, by, bz))
                dx, dy, dz = params[5], params[6], params[7]
                wd = (rot_m @ Vector((dx, dy, dz))).normalized()
                ld = bpy.data.lights.new(f"{name}_flood", type="SPOT")
                ld.color = (1.0, 0.86, 0.65)
                ld.energy = 16000.0
                ld.spot_size = math.radians(105.0)
                ld.spot_blend = 0.45
                ld.shadow_soft_size = 0.35
                lo = bpy.data.objects.new(f"{name}_flood", ld)
                lo.location = wp
                lo.rotation_euler = wd.to_track_quat("-Z", "Y").to_euler()
                light_col.objects.link(lo)
                night_lights.append(lo)

        manifest.append({
            "name": name,
            "obj": f"objects/{name}.obj",
            "lat": lat, "lon": lon, "heading": hdg,
            "enu_x": round(ex, 2), "enu_y": round(ey, 2),
            "xp12_verts": n_v, "xp12_tris": n_t,
            "obs_lights": len(builder.lights_named),
            "flood_lights": sum(1 for p in builder.lights_param if p[0] == "spot_params_sp_pm"),
        })
        print(f"[OBJ8] {name:28s}: {n_v:5d} verts, {n_t:5d} tris -> objects/{name}.obj")

    (ROOT / "data" / "lidar" / "hero_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    # Add render context ground & camera
    setup_context_ground(scene.collection)
    cam_data = bpy.data.cameras.new("PreviewCam")
    cam = bpy.data.objects.new("PreviewCam", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam

    # Save master Blender 4.2 .blend file BEFORE rendering
    configure_cycles(scene, night=False, bsdf=bsdf, night_lights=night_lights)
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH))
    print(f"[Blend] Saved Blender 4.2 scene -> {BLEND_PATH}")

    # Shortcuts to ENU positions for crisp hero framing
    twr_x, twr_y, _ = world_positions["krnm_control_tower"]
    cf_x, cf_y, _   = world_positions["krnm_calfire_tank_farm"]
    mus_x, mus_y, _ = world_positions["krnm_classic_rotors_museum"]
    fbo_x, fbo_y, _ = world_positions["krnm_north_fbo_office"]
    wh_x, wh_y, _   = world_positions["krnm_west_hangar_south"]
    sf_x, sf_y, _   = world_positions["krnm_south_fbo_hangar"]

    # --- DAYTIME CYCLES PREVIEWS (AgX, Nishita Strength=0.22, exposure=-1.75) ---
    configure_cycles(scene, night=False, bsdf=bsdf, night_lights=night_lights)
    render_view(scene, cam,
                (twr_x - 24, twr_y - 34, 13.0), (twr_x - 2, twr_y, 8.5), 42,
                RENDER_DIR / "01_day_control_tower_closeup.png")
    render_view(scene, cam,
                (cf_x + 42, cf_y - 46, 18.0), (cf_x - 4, cf_y + 4, 4.0), 38,
                RENDER_DIR / "02_day_calfire_air_attack_base.png")
    render_view(scene, cam,
                (mus_x - 32, mus_y - 68, 16.0), (mus_x - 18, mus_y - 10, 4.5), 32,
                RENDER_DIR / "03_day_classic_rotors_and_north_fbo.png")
    render_view(scene, cam,
                (sf_x - 85, sf_y + 72, 26.0), (sf_x - 18, sf_y + 4, 5.0), 38,
                RENDER_DIR / "04_day_south_fbo_pacific.png")
    render_view(scene, cam,
                (wh_x + 42, wh_y - 68, 17.0), (wh_x + 4, wh_y + 12, 4.5), 35,
                RENDER_DIR / "05_day_west_hero_hangars.png")
    render_view(scene, cam,
                (820.0, -340.0, 145.0), (240.0, 70.0, 6.0), 35,
                RENDER_DIR / "06_day_airport_overview_rwy27.png")

    # --- NIGHTTIME CYCLES PREVIEWS (LIT emissive + obstruction lights + apron floodlights) ---
    configure_cycles(scene, night=True, bsdf=bsdf, night_lights=night_lights)
    render_view(scene, cam,
                (twr_x - 24, twr_y - 34, 13.0), (twr_x - 2, twr_y, 8.5), 42,
                RENDER_DIR / "07_night_control_tower_lit.png")
    render_view(scene, cam,
                (cf_x + 46, cf_y - 48, 20.0), (cf_x - 6, cf_y + 12, 4.5), 36,
                RENDER_DIR / "08_night_calfire_and_museum_lit.png")
    render_view(scene, cam,
                (sf_x - 85, sf_y + 72, 26.0), (sf_x - 18, sf_y + 4, 5.0), 38,
                RENDER_DIR / "09_night_south_fbo_lit.png")

    print("[DONE] All 11 KRNM hero OBJ8 assets, .blend scene, and 9 Cycles previews complete!")


if __name__ == "__main__":
    main()
