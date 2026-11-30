#!/usr/bin/env python3
"""
High-Fidelity Clean-Room Apache-2.0 Blender 4.2 + X-Plane 12 OBJ8 Builder
for CAL FIRE Ramona Grumman / Marsh Aviation S-2T (S-2F3AT) Turbo Trackers:
  - Tanker 70 (N427DF) — Pit 1 North (33.040370, -116.911342, hdg 127.3)
  - Tanker 71 (N432DF) — Pit 2 South (33.039757, -116.911350, hdg 135.2)

Blueprint-calibrated to Grumman S-2E/G (Ferrière 3-view + Sections A–E) and
Marsh Aviation TPE331-14GR conversion specs:
  - Length: 13.26 m | Wingspan: 22.12 m | Overall Tail Height: 5.33 m
  - Main Gear Track: 5.64 m (x = +/-2.82 m) | Wheelbase: 4.65 m
  - Airfoil: NACA 63A420 root -> 63A415 tip, flat centerbox + 5.5 deg outer dihedral
  - Smooth vertex normals throughout, non-mirrored 4K PBR/NML/LIT liveries,
    recessed 6-pane stepped cockpit windshield, Marsh chin intakes & curved bronze
    outboard exhaust stacks, 5-blade twisted Hartzell props + mirror-chrome spinners,
    mid-high 9-deg dihedral horizontal stabilizer, dual nosewheels w/ numbered front
    gear door, and open main-gear bay doors.

100% Original Clean-Room Work — Apache-2.0 License.
"""
import json
import math
from pathlib import Path
import bpy
import bmesh
from mathutils import Vector, Matrix

ROOT = Path(r"C:\Users\rpcra\.gemini\antigravity\scratch\KRNM_Ramona_Airport")
OBJ_DIR = ROOT / "scenery" / "KRNM_Ramona_Regional" / "objects"
TEX_DIR = ROOT / "blend" / "textures"
FLEET_BLEND = ROOT / "blend" / "KRNM_Ramona_With_CALFIRE_Fleet.blend"
S2T_BLEND = ROOT / "blend" / "KRNM_S2T_HighRes_Study.blend"
RENDER_DIR = ROOT / "renders" / "s2t_highres"
RENDER_DIR.mkdir(parents=True, exist_ok=True)

# Helper converting Pillow pixel (px, py) on 4096x4096 atlas -> OpenGL/Blender/XP12 UV (u, v)
def px_uv(px, py):
    return (max(0.0005, min(0.9995, px / 4096.0)), max(0.0005, min(0.9995, 1.0 - py / 4096.0)))


def swatch_uv(col_idx, u, v, half=None):
    """Map (u,v) in [0,1] into Row 3 detail swatch col_idx (0..7). half='top'|'bot'|None."""
    x0 = col_idx * 512 + 18
    x1 = (col_idx + 1) * 512 - 18
    if half == "top":
        y0, y1 = 3092, 3566
    elif half == "bot":
        y0, y1 = 3600, 4076
    else:
        y0, y1 = 3092, 4076
    # v=1 -> top (y0), v=0 -> bot (y1)
    px = x0 + max(0.0, min(1.0, u)) * (x1 - x0)
    py = y1 - max(0.0, min(1.0, v)) * (y1 - y0)
    return px_uv(px, py)


def fuselage_uv(y_ac, z_ac, is_port=False):
    """Non-mirrored side projection UV for Row 0 Starboard (x:0..2048) / Port (x:2048..4096)."""
    t = max(0.0, min(1.0, (y_ac - (-6.70)) / 13.26))
    if is_port:
        t = 1.0 - t
        px = 2048 + 8 + t * 2032.0
    else:
        px = 8 + t * 2032.0
    tz = max(0.0, min(1.0, (3.15 - z_ac) / 2.50))
    py = 8 + tz * 1008.0
    return px_uv(px, py)


def tail_uv(y_ac, z_ac, is_port=False):
    """Non-mirrored side projection UV for Row 1 Starboard (0..1024) / Port (1024..2048) tail fin."""
    # Fin spans y_ac in [-6.75 (TE) .. -3.55 (LE)] -> span 3.20m
    t = max(0.0, min(1.0, (y_ac - (-6.75)) / 3.20))
    if is_port:
        t = 1.0 - t
        px = 1024 + 10 + t * 1004.0
    else:
        px = 10 + t * 1004.0
    tz = max(0.0, min(1.0, (5.33 - z_ac) / (5.33 - 2.05)))
    py = 1024 + 10 + tz * 1004.0
    return px_uv(px, py)


def nacelle_uv(y_ac, z_frac):
    """Side projection UV for Row 1 Right Marsh TPE331 nacelle (x: 2056..4088, y: 1032..2040)."""
    # y_ac in [-2.65 .. +3.90]
    t = max(0.0, min(1.0, (y_ac - (-2.65)) / 6.55))
    px = 2058 + t * 2028.0
    tz = max(0.0, min(1.0, 1.0 - z_frac))  # z_frac=1 top -> py=1034, z_frac=0 bot -> py=2038
    py = 1034 + tz * 1004.0
    return px_uv(px, py)


def wing_uv(span_frac, chord_frac, region="top"):
    """Plan projection UV for Row 2 Wing Top / Bottom Port ("CAL") / Bottom Stbd ("FIRE")."""
    s = max(0.0, min(1.0, span_frac))
    c = max(0.0, min(1.0, chord_frac))  # 0=LE, 1=TE
    if region == "top":
        x0, ww = 12, 1344
    elif region == "bot_port":
        # Looking from BELOW at Port (-X) wing: tip (-X) is RIGHT, root (0) is LEFT?
        # Wait: looking UP from below with nose (+Y) UP: Port (-X) is to the RIGHT!
        # Let's make "CAL" read left-to-right from below (root LEFT -> tip RIGHT)!
        x0, ww = 1380, 1344
    else:  # bot_stbd
        x0, ww = 2748, 1336
    px = x0 + s * ww
    py = 2060 + c * 1000.0
    return px_uv(px, py)


class SmoothMeshBuilder:
    """High-resolution smooth-shaded CCW Blender mesh builder with CW XP12 OBJ8 export."""

    def __init__(self, name, tex_tag):
        self.name = name
        self.tex_tag = tex_tag
        self.verts = []     # (x, y, z)
        self.normals = []   # (nx, ny, nz)
        self.uvs = []       # (u, v)
        self.tris = []      # (i0, i1, i2) CCW in Blender
        self.lights_named = []

    def add_smooth_grid(self, grid_pts, grid_uvs, close_u=False, flip=False):
        """
        Add a smooth-shaded parametric quad surface grid[i][j] with averaged vertex normals!
        grid_pts: list of N_i rows, each list of N_j Vectors.
        Outward normal for (p00, p10, p11, p01) = (p10-p00) x (p01-p00).
        """
        ni = len(grid_pts)
        nj = len(grid_pts[0])
        nj_eff = nj if not close_u else nj
        # Compute per-quad face normals then accumulate smooth vertex normals
        v_norms = [[Vector((0.0, 0.0, 0.0)) for _ in range(nj)] for _ in range(ni)]
        quads = []
        j_max = nj if close_u else nj - 1
        for i in range(ni - 1):
            for j in range(j_max):
                jn = (j + 1) % nj
                p00 = grid_pts[i][j]
                p10 = grid_pts[i + 1][j]
                p11 = grid_pts[i + 1][jn]
                p01 = grid_pts[i][jn]
                fn = (p10 - p00).cross(p01 - p00)
                if flip:
                    fn = -fn
                if fn.length > 1e-10:
                    # Area-weighted normal accumulation
                    v_norms[i][j] += fn
                    v_norms[i + 1][j] += fn
                    v_norms[i + 1][jn] += fn
                    v_norms[i][jn] += fn
                    quads.append((i, j, jn))

        for i in range(ni):
            for j in range(nj):
                if v_norms[i][j].length > 1e-10:
                    v_norms[i][j].normalize()
                else:
                    v_norms[i][j] = Vector((0.0, 0.0, 1.0))

        # Emit vertices (per-face UV safe so seam UVs never wrap backwards!)
        for i, j, jn in quads:
            pts = [grid_pts[i][j], grid_pts[i + 1][j], grid_pts[i + 1][jn], grid_pts[i][jn]]
            nms = [v_norms[i][j], v_norms[i + 1][j], v_norms[i + 1][jn], v_norms[i][jn]]
            uvs = [grid_uvs[i][j], grid_uvs[i + 1][j], grid_uvs[i + 1][jn], grid_uvs[i][jn]]
            base = len(self.verts)
            for p, n, uv in zip(pts, nms, uvs):
                self.verts.append((p.x, p.y, p.z))
                self.normals.append((n.x, n.y, n.z))
                self.uvs.append(uv)
            if not flip:
                self.tris.append((base, base + 1, base + 2))
                self.tris.append((base, base + 2, base + 3))
            else:
                self.tris.append((base, base + 2, base + 1))
                self.tris.append((base, base + 3, base + 2))

    def add_quad(self, p0, p1, p2, p3, uv0, uv1, uv2, uv3, flip=False):
        v0, v1, v2, v3 = Vector(p0), Vector(p1), Vector(p2), Vector(p3)
        fn = (v1 - v0).cross(v2 - v0)
        if flip:
            fn = -fn
        if fn.length < 1e-10:
            return
        fn.normalize()
        base = len(self.verts)
        for p, uv in zip([v0, v1, v2, v3], [uv0, uv1, uv2, uv3]):
            self.verts.append((p.x, p.y, p.z))
            self.normals.append((fn.x, fn.y, fn.z))
            self.uvs.append(uv)
        if not flip:
            self.tris.append((base, base + 1, base + 2))
            self.tris.append((base, base + 2, base + 3))
        else:
            self.tris.append((base, base + 2, base + 1))
            self.tris.append((base, base + 3, base + 2))

    def add_tri(self, p0, p1, p2, uv0, uv1, uv2):
        v0, v1, v2 = Vector(p0), Vector(p1), Vector(p2)
        fn = (v1 - v0).cross(v2 - v0)
        if fn.length < 1e-10:
            return
        fn.normalize()
        base = len(self.verts)
        for p, uv in zip([v0, v1, v2], [uv0, uv1, uv2]):
            self.verts.append((p.x, p.y, p.z))
            self.normals.append((fn.x, fn.y, fn.z))
            self.uvs.append(uv)
        self.tris.append((base, base + 1, base + 2))

    def add_tube(self, p_start, p_end, r0, r1, segs=16, swatch=4, half=None, cap0=True, cap1=True):
        """Smooth cylinder/cone tube between any two 3D points."""
        a, b = Vector(p_start), Vector(p_end)
        axis = b - a
        L = axis.length
        if L < 1e-6:
            return
        u_ax = axis / L
        ref = Vector((0, 0, 1)) if abs(u_ax.z) < 0.9 else Vector((1, 0, 0))
        t1 = u_ax.cross(ref).normalized()
        t2 = u_ax.cross(t1).normalized()

        ring0, ring1 = [], []
        uv0_r, uv1_r = [], []
        for j in range(segs + 1):
            ang = 2.0 * math.pi * (j / segs)
            ca, sa = math.cos(ang), math.sin(ang)
            rad_dir = t1 * ca + t2 * sa
            ring0.append(a + rad_dir * r0)
            ring1.append(b + rad_dir * r1)
            uv0_r.append(swatch_uv(swatch, j / segs, 0.05, half))
            uv1_r.append(swatch_uv(swatch, j / segs, 0.95, half))
        # Check normal: (ring1-ring0)=+u_ax, (next_j - j) = +t2 at ang=0 -> u_ax x t2 = -t1 (inward!) -> flip=True!
        self.add_smooth_grid([ring0, ring1], [uv0_r, uv1_r], close_u=False, flip=True)
        c_uv = swatch_uv(swatch, 0.5, 0.5, half)
        if cap0:
            for j in range(segs):
                self.add_tri(ring0[j], ring0[j + 1], a, uv0_r[j], uv0_r[j + 1], c_uv)
        if cap1:
            for j in range(segs):
                self.add_tri(ring1[j + 1], ring1[j], b, uv1_r[j + 1], uv1_r[j], c_uv)

    def add_box_swatch(self, cx, cy, z0, sx, sy, sz, swatch, half=None):
        x0, x1 = cx - sx * 0.5, cx + sx * 0.5
        y0, y1 = cy - sy * 0.5, cy + sy * 0.5
        z1 = z0 + sz
        u00 = swatch_uv(swatch, 0.05, 0.05, half)
        u10 = swatch_uv(swatch, 0.95, 0.05, half)
        u11 = swatch_uv(swatch, 0.95, 0.95, half)
        u01 = swatch_uv(swatch, 0.05, 0.95, half)
        self.add_quad((x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1), u00, u10, u11, u01)
        self.add_quad((x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1), u00, u10, u11, u01)
        self.add_quad((x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1), u00, u10, u11, u01)
        self.add_quad((x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1), u00, u10, u11, u01)
        self.add_quad((x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1), u00, u10, u11, u01)
        self.add_quad((x0, y1, z0), (x1, y1, z0), (x1, y0, z0), (x0, y0, z0), u00, u10, u11, u01)

    def to_blender_object(self, mat, collection):
        mesh = bpy.data.meshes.new(self.name + "_mesh")
        bm = bmesh.new()
        uv_layer = bm.loops.layers.uv.new("UVMap")
        bm_verts = [bm.verts.new(v) for v in self.verts]
        bm.verts.ensure_lookup_table()
        for i0, i1, i2 in self.tris:
            try:
                f = bm.faces.new((bm_verts[i0], bm_verts[i1], bm_verts[i2]))
                f.smooth = True
                for loop, idx in zip(f.loops, (i0, i1, i2)):
                    loop[uv_layer].uv = self.uvs[idx]
            except ValueError:
                pass
        bm.normal_update()
        bm.to_mesh(mesh)
        bm.free()
        # Apply exact custom split normals so Blender Cycles matches XP12 OBJ8 shading 1-to-1!
        try:
            mesh.normals_split_custom_set_from_vertices(self.normals)
        except Exception:
            pass
        mesh.materials.append(mat)
        obj = bpy.data.objects.new(self.name, mesh)
        collection.objects.link(obj)
        return obj

    def export_xp12_obj8(self, out_path: Path):
        v_map = {}
        vt_list = []
        idx_list = []
        for i0, i1, i2 in self.tris:
            # Blender CCW -> XP12 CW by reversing (i0, i1, i2) -> (i0, i2, i1)
            for idx in (i0, i2, i1):
                bx, by, bz = self.verts[idx]
                nx, ny, nz = self.normals[idx]
                u, v = self.uvs[idx]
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
            "I", "800", "OBJ", "",
            f"# Clean-Room Apache-2.0 High-Detail CAL FIRE S-2T (S-2F3AT): {self.name}",
            "# Calibrated to Grumman S-2E/G 3-Views & Marsh Aviation TPE331-14GR Conversion",
            f"TEXTURE {self.tex_tag}_alb.png",
            f"TEXTURE_NORMAL {self.tex_tag}_NML.png",
            f"TEXTURE_LIT {self.tex_tag}_LIT.png",
            "NORMAL_METALNESS",
            "GLOBAL_specular 1.0",
            f"POINT_COUNTS {len(vt_list)} 0 0 {len(idx_list)}", "",
        ]
        for x, y, z, nx, ny, nz, u, v in vt_list:
            lines.append(f"VT {x:.4f} {y:.4f} {z:.4f} {nx:.4f} {ny:.4f} {nz:.4f} {u:.5f} {v:.5f}")
        lines.append("")
        i, n_idx = 0, len(idx_list)
        while i + 10 <= n_idx:
            lines.append("IDX10 " + " ".join(str(k) for k in idx_list[i:i + 10]))
            i += 10
        while i < n_idx:
            lines.append(f"IDX {idx_list[i]}")
            i += 1
        lines.extend(["", "ATTR_LOD 0 10000", f"TRIS 0 {n_idx}", ""])
        for lname, bx, by, bz in self.lights_named:
            lines.append(f"LIGHT_NAMED {lname} {bx:.4f} {bz:.4f} {-by:.4f}")
        out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return len(vt_list), n_idx // 3


# =============================================================================
# TRUE NACA 63A4xx AIRFOIL GENERATOR (24 perimeter points)
# =============================================================================
def naca_63a_profile(t_ratio=0.18, camber=0.025, n_side=12):
    """Return closed smooth 24-pt cambered airfoil perimeter [(fc, z_rel), ...] LE->top->TE->bot->LE."""
    # Cosine clustering at LE & TE for silky smooth curved leading edge!
    beta = [math.pi * k / n_side for k in range(n_side + 1)]
    xs = [0.5 * (1.0 - math.cos(b)) for b in beta]
    top_pts, bot_pts = [], []
    for x in xs:
        # Classic NACA 4/6-series smooth thickness distribution
        yt = 5.0 * t_ratio * (
            0.2969 * math.sqrt(max(x, 0.0))
            - 0.1260 * x
            - 0.3516 * x * x
            + 0.2843 * x * x * x
            - 0.1036 * x * x * x * x
        )
        # Gentle reflex/63A camber line
        yc = camber * 4.0 * x * (1.0 - x)
        top_pts.append((x, yc + yt))
        bot_pts.append((x, yc - yt))
    # Perimeter: LE (0) -> top -> TE -> bot reversed (skip duplicate endpoints)
    return top_pts + list(reversed(bot_pts[1:-1]))


# =============================================================================
# HIGH-FIDELITY GRUMMAN / MARSH AVIATION S-2T (S-2F3AT) BUILDER
# =============================================================================
def build_highres_s2t(tanker_num="70"):
    b = SmoothMeshBuilder(f"krnm_calfire_s2t_{tanker_num}", tex_tag=f"s2t_{tanker_num}")

    # -------------------------------------------------------------------------
    # 1. FUSELAGE (28 longitudinal stations following Ferrière Sections A–E)
    #    Each station: (y, z_bot, z_top, half_w, superellipse_exp_side)
    #    Built as two matched halves (Starboard +X and Port -X) so side UVs
    #    never mirror text!
    # -------------------------------------------------------------------------
    fuse_stations = [
        # (y,     z_bot, z_top, hw,    p_exp)
        (-6.70,   1.36,  2.26,  0.04,  2.0),  # Tailcone vertical wedge end
        (-6.35,   1.28,  2.30,  0.17,  2.0),  # Aft HOT LOAD bay
        (-5.70,   1.20,  2.34,  0.30,  2.1),  # Tail bumper station
        (-4.85,   1.12,  2.42,  0.46,  2.2),  # Registration N427DF / N432DF
        (-3.80,   1.02,  2.52,  0.62,  2.3),  # Dorsal fin fillet start
        (-2.85,   0.92,  2.62,  0.74,  2.4),  # Diagonal red bands
        (-1.80,   0.86,  2.72,  0.84,  2.5),  # Aft belly tank taper
        (-0.80,   0.84,  2.82,  0.89,  2.6),  # Section D
        (+0.30,   0.84,  2.92,  0.90,  2.7),  # Main gear / Wing TE (Section C)
        (+1.40,   0.84,  2.98,  0.90,  2.7),  # Mid wingbox
        (+2.40,   0.84,  3.02,  0.90,  2.7),  # Wing LE / aft cabin window
        (+3.25,   0.85,  3.03,  0.89,  2.6),  # Behind cockpit side windows (Section B)
        (+3.85,   0.88,  3.00,  0.87,  2.5),  # Cockpit roof / eyebrow top
        (+4.22,   0.90,  2.94,  0.85,  2.4),  # Windshield top header!
        (+4.68,   0.93,  2.42,  0.82,  2.3),  # Stepped windshield sill base!
        (+5.15,   0.98,  2.32,  0.78,  2.2),  # Upper nose curve ahead of windshield
        (+5.62,   1.06,  2.20,  0.69,  2.1),  # Bulbous Grumman nose (Section A)
        (+6.02,   1.18,  2.04,  0.54,  2.0),
        (+6.32,   1.32,  1.88,  0.34,  2.0),
        (+6.48,   1.44,  1.74,  0.17,  2.0),
        (+6.56,   1.57,  1.61,  0.00,  2.0),  # Watertight rounded nose tip apex!
    ]

    n_half = 18  # 18 segments per half -> 36 circumferential segments!
    for is_port in (False, True):
        grid_pts = []
        grid_uvs = []
        for y, zb, zt, hw, p_exp in fuse_stations:
            zc = 0.5 * (zb + zt)
            rz = 0.5 * (zt - zb)
            row_p, row_u = [], []
            for j in range(n_half + 1):
                # th from -pi/2 (bottom centerline) -> 0 (side) -> +pi/2 (top centerline)
                th = -0.5 * math.pi + math.pi * (j / n_half)
                c, s = math.cos(th), math.sin(th)
                # Superellipse gives Grumman's real slab-sided ovoid cross-section (Sections B-D)!
                e = 2.0 / p_exp
                sx_val = hw * (abs(c) ** e)
                sz_val = math.copysign(rz * (abs(s) ** e), s)
                x = -sx_val if is_port else +sx_val
                z = zc + sz_val
                row_p.append(Vector((x, y, z)))
                row_u.append(fuselage_uv(y, z, is_port=is_port))
            grid_pts.append(row_p)
            grid_uvs.append(row_u)
        # Starboard (+X): i increases +Y, j goes -Z->+X->+Z -> (d_i)x(d_j) = (+Y)x(+Z) = +X (OUTWARD)! flip=False
        # Port (-X): j goes -Z->-X->+Z -> (+Y)x(+Z) = +X (INWARD!) -> flip=True!
        b.add_smooth_grid(grid_pts, grid_uvs, close_u=False, flip=is_port)

    # -------------------------------------------------------------------------
    # 2. FLUSH-FAIRED CONFORMAL VENTRAL 1,200-GALLON RETARDANT TANK
    #    Subtly proud of belly (z_bot = 0.72m), painted CAL FIRE red underneath
    # -------------------------------------------------------------------------
    tank_st = [
        (-3.25, 0.90, 1.06, 0.14),
        (-2.60, 0.75, 1.02, 0.52),
        (-1.20, 0.72, 1.00, 0.62),
        (+1.80, 0.72, 1.00, 0.62),
        (+3.10, 0.76, 1.02, 0.50),
        (+3.75, 0.92, 1.06, 0.14),
    ]
    for is_port in (False, True):
        gp, gu = [], []
        for y, zb, zt, hw in tank_st:
            zc, rz = 0.5 * (zb + zt), 0.5 * (zt - zb)
            rp, ru = [], []
            for j in range(11):
                th = -0.5 * math.pi + math.pi * (j / 10.0)
                c, s = math.cos(th), math.sin(th)
                x = (-hw if is_port else +hw) * (abs(c) ** 0.75)
                z = zc + math.copysign(rz * (abs(s) ** 0.75), s)
                rp.append(Vector((x, y, z)))
                ru.append(fuselage_uv(y, min(z, 0.95), is_port=is_port))
            gp.append(rp)
            gu.append(ru)
        b.add_smooth_grid(gp, gu, close_u=False, flip=is_port)

    # -------------------------------------------------------------------------
    # 3. STEPPED 6-PANE FLAT-GLASS GRUMMAN COCKPIT WINDSHIELD + DEEP SIDE WINDOWS
    #    + EYEBROW WINDOWS + TWIN NOSE PITOTS + OVERHEAD ESCAPE HATCH
    # -------------------------------------------------------------------------
    g00 = swatch_uv(2, 0.06, 0.06)
    g10 = swatch_uv(2, 0.94, 0.06)
    g11 = swatch_uv(2, 0.94, 0.94)
    g01 = swatch_uv(2, 0.06, 0.94)

    # Sculpted dark-framed flat stepped windscreen proud cleanly over forehead
    # (Deep side sliding windows & eyebrow windows are painted flush on the 4K fuselage skin!)
    for sgn in (+1.0, -1.0):
        fl = (sgn < 0)
        # Main flat forward windshield pane (raked ~38 deg, cleanly clear of curved forehead!)
        p_in_bot  = (sgn * 0.04, 4.78, 2.40)
        p_out_bot = (sgn * 0.60, 4.63, 2.40)
        p_out_top = (sgn * 0.54, 4.20, 2.88)
        p_in_top  = (sgn * 0.04, 4.26, 2.91)
        b.add_quad(p_in_bot, p_out_bot, p_out_top, p_in_top, g00, g10, g11, g01, flip=fl)

        # Corner angled transition pane wrapping neatly toward side sliding window
        p_c_bot = (sgn * 0.83, 4.35, 2.38)
        p_c_top = (sgn * 0.78, 4.02, 2.80)
        b.add_quad(p_out_bot, p_c_bot, p_c_top, p_out_top, g00, g10, g11, g01, flip=fl)

        # Twin L-shaped pitot tubes just ahead of lower windshield sill!
        b.add_tube((sgn * 0.24, 4.92, 2.34), (sgn * 0.24, 4.92, 2.48), 0.014, 0.012, segs=8, swatch=4)
        b.add_tube((sgn * 0.24, 4.92, 2.47), (sgn * 0.24, 5.14, 2.47), 0.012, 0.008, segs=8, swatch=4)

    # Central vertical windshield divider mullion (white-painted Grumman nose bridge)
    b.add_tube((0.0, 4.78, 2.37), (0.0, 4.24, 2.90), 0.045, 0.045, segs=8, swatch=0)
    # Dorsal VHF blade antennas & GPS dome on cabin spine
    b.add_box_swatch(0.0, 1.85, 2.98, 0.03, 0.28, 0.36, swatch=0)
    b.add_box_swatch(0.0, -1.35, 2.74, 0.03, 0.24, 0.32, swatch=1)
    b.add_tube((0.0, 3.25, 3.02), (0.0, 3.25, 3.12), 0.16, 0.11, segs=12, swatch=0)

    # -------------------------------------------------------------------------
    # 4. HIGH-MOUNTED NACA 63A420 -> 63A415 TAPERED WING (Span 22.12m!)
    #    Flat center wingbox (x=0..2.82m), 5.5 deg positive dihedral outboard!
    # -------------------------------------------------------------------------
    wing_span_stations = [
        # (x,     y_le,  z_c,   chord, t_ratio)
        (0.00,   +2.36,  2.76,  3.10,  0.200),  # Centerline inside fuselage
        (0.90,   +2.36,  2.76,  3.08,  0.200),  # Fuselage wing root (red LE starts!)
        (2.82,   +2.32,  2.76,  2.88,  0.192),  # Nacelle centerline (dihedral break!)
        (3.85,   +2.26,  2.86,  2.66,  0.185),  # Wing-fold hinge line
        (5.60,   +2.14,  3.03,  2.34,  0.175),
        (7.30,   +2.02,  3.19,  2.02,  0.166),  # Red-white-red outboard band
        (8.90,   +1.90,  3.35,  1.72,  0.158),
        (10.45,  +1.78,  3.50,  1.42,  0.150),  # Start of rounded wingtip
        (10.82,  +1.66,  3.53,  1.12,  0.135),  # Rounded tip curve
        (11.02,  +1.44,  3.55,  0.66,  0.110),
        (11.06,  +1.26,  3.55,  0.22,  0.070),  # Tip apex
    ]
    n_side = 12  # 12 top + 12 bottom smooth airfoil stations!

    for is_port in (False, True):
        # Build Top Wing Surface & Bottom Wing Surface separately for crisp UV mapping!
        top_grid_p, top_grid_u = [], []
        bot_grid_p, bot_grid_u = [], []
        bot_reg = "bot_port" if is_port else "bot_stbd"
        for x_abs, y_le, zc, chord, tr in wing_span_stations:
            s_frac = x_abs / 11.06
            prof = naca_63a_profile(t_ratio=tr, camber=0.024, n_side=n_side)
            top_pts_2d = prof[:n_side + 1]             # LE (0) -> TE (n_side)
            bot_pts_2d = [prof[0]] + list(reversed(prof[n_side + 1:])) + [prof[n_side]]  # LE -> TE
            x = -x_abs if is_port else +x_abs
            tp, tu, bp, bu = [], [], [], []
            for fc, zr in top_pts_2d:
                tp.append(Vector((x, y_le - fc * chord, zc + zr * chord)))
                tu.append(wing_uv(s_frac, fc, "top"))
            for fc, zr in bot_pts_2d:
                bp.append(Vector((x, y_le - fc * chord, zc + zr * chord)))
                # Underwing lettering: on Port (-X), looking up from below with nose UP,
                # root (s=0) is LEFT and tip (s=1) is RIGHT -> s_frac works directly!
                # On Stbd (+X), looking up from below with nose UP, tip (s=1) is LEFT and root (s=0) is RIGHT -> flip s!
                su = s_frac if is_port else (1.0 - s_frac)
                # Keep red bands aligned to actual span_frac by ONLY flipping text? No, wing_uv has bands at 0.63..0.75!
                # Wait: on stbd bottom, bands MUST stay at s_frac=0.63..0.75 -> use s_frac directly (text is on underside!)
                bu.append(wing_uv(s_frac, fc, bot_reg))
            top_grid_p.append(tp); top_grid_u.append(tu)
            bot_grid_p.append(bp); bot_grid_u.append(bu)

        # Starboard (+X): i goes +X, j goes LE->TE (-Y) -> (+X)x(-Y) = -Z!
        # So Top surface (+Z outward) needs flip=True on Stbd, flip=False on Port!
        # Bottom surface (-Z outward) needs flip=False on Stbd, flip=True on Port!
        b.add_smooth_grid(top_grid_p, top_grid_u, close_u=False, flip=(not is_port))
        b.add_smooth_grid(bot_grid_p, bot_grid_u, close_u=False, flip=is_port)

        # 3 Underwing Flap-Track Canoe Fairings per wing (authentic Grumman S-2 detail!)
        for fx_abs, fy_te, fz_w in [(4.4, -0.35, 2.74), (6.4, -0.22, 2.94), (8.2, -0.08, 3.12)]:
            fx = -fx_abs if is_port else +fx_abs
            b.add_tube((fx, fy_te - 0.55, fz_w - 0.08), (fx, fy_te + 0.45, fz_w + 0.02), 0.03, 0.08, segs=8, swatch=0)

    # -------------------------------------------------------------------------
    # 5. MARSH AVIATION TPE331-14GR ENGINE NACELLES (x = +/-2.82m)
    #    Smooth 32-seg x 18-station loft w/ open chin scoop, gloss-black cheek panel,
    #    curved 3D bronze outboard exhaust stack, and streamlined aft tailcone!
    # -------------------------------------------------------------------------
    nac_stations = [
        # (y,     z_bot, z_top, hw,    p_exp)
        (-2.64,  2.28,  2.28,  0.00,  2.0),  # Watertight rounded aft bullet tailcone!
        (-2.48,  1.96,  2.56,  0.22,  2.0),
        (-2.05,  1.78,  2.72,  0.42,  2.2),
        (-1.30,  1.72,  2.82,  0.54,  2.4),  # Long aft gear-bay fairing
        (-0.20,  1.72,  2.92,  0.57,  2.5),  # Main gear wheel well
        (+0.95,  1.74,  2.98,  0.57,  2.5),  # Under wing
        (+1.95,  1.82,  3.00,  0.56,  2.4),  # Exhaust stack zone
        (+2.75,  1.92,  2.98,  0.54,  2.3),  # Forward cowling
        (+3.30,  2.04,  2.96,  0.48,  2.2),  # Chin intake shoulder
        (+3.68,  2.24,  2.92,  0.38,  2.0),  # Taper into spinner
        (+3.88,  2.46,  2.94,  0.25,  2.0),  # Spinner backplate ring (center z=2.70)
    ]

    for sgn in (+1.0, -1.0):
        nx_c = sgn * 2.82
        gp, gu = [], []
        n_seg = 32
        for y, zb, zt, hw, p_exp in nac_stations:
            zc, rz = 0.5 * (zb + zt), 0.5 * (zt - zb)
            rp, ru = [], []
            for j in range(n_seg + 1):
                th = 2.0 * math.pi * (j / n_seg)
                c, s = math.cos(th), math.sin(th)
                e = 2.0 / p_exp
                x = nx_c + math.copysign(hw * (abs(c) ** e), c)
                z = zc + math.copysign(rz * (abs(s) ** e), s)
                rp.append(Vector((x, y, z)))
                # Map top & bottom cleanly to white while flanks map onto black cheek panel!
                z_frac = 0.5 + 0.5 * math.sin(th)
                # Keep upper top deck (s > 0.72) & belly (s < -0.72) crisp white via nacelle_uv edges
                ru.append(nacelle_uv(y, z_frac))
            gp.append(rp)
            gu.append(ru)
        # i increases +Y, j goes +theta -> (+Y)x(tangent) = OUTWARD! flip=False
        b.add_smooth_grid(gp, gu, close_u=False, flip=False)

        # Sculpted Marsh TPE331 Chin Ram-Air Intake Scoop right beneath the spinner (y = +3.05..+3.84m, z = 2.08..2.48m)
        # Outer white/black rounded intake lip + dark recessed intake throat
        b.add_tube((nx_c, 3.05, 2.26), (nx_c, 3.80, 2.32), 0.24, 0.20, segs=16, swatch=0, cap1=False)
        b.add_tube((nx_c, 3.74, 2.32), (nx_c, 3.81, 2.32), 0.17, 0.16, segs=14, swatch=2, cap0=True, cap1=True)

        # Single Curved 3D Heat-Tinted Bronze/Stainless Outboard Exhaust Stack (EXCLUSIVELY outboard flank!)
        # Curves gently from inside nacelle flank out & aft along outboard black panel!
        ex_pts = [
            Vector((nx_c + sgn * 0.42, 2.22, 2.66)),
            Vector((nx_c + sgn * 0.57, 2.02, 2.65)),
            Vector((nx_c + sgn * 0.62, 1.72, 2.63)),
            Vector((nx_c + sgn * 0.60, 1.38, 2.60)),
        ]
        for k in range(len(ex_pts) - 1):
            b.add_tube(ex_pts[k], ex_pts[k + 1], 0.145, 0.135, segs=14, swatch=5, cap0=(k == 0), cap1=(k == len(ex_pts) - 2))

        # Polished Mirror-Chrome Ogive Spinner (y = +3.88..+4.54m, center z=2.70m)
        sp_y = [3.88, 3.98, 4.12, 4.26, 4.40, 4.50, 4.55]
        sp_r = [0.25, 0.245, 0.22, 0.175, 0.115, 0.055, 0.015]
        sp_p, sp_u = [], []
        for yy_s, rr_s in zip(sp_y, sp_r):
            rp, ru = [], []
            for j in range(25):
                th = 2.0 * math.pi * (j / 24.0)
                rp.append(Vector((nx_c + rr_s * math.cos(th), yy_s, 2.70 + rr_s * math.sin(th))))
                ru.append(swatch_uv(4, j / 24.0, (yy_s - 3.88) / 0.67))
            sp_p.append(rp); sp_u.append(ru)
        b.add_smooth_grid(sp_p, sp_u, close_u=False, flip=False)

        # 5-Blade Sculpted Twisted Hartzell Constant-Speed Propellers (Diameter 3.12m -> r = 1.56m!)
        # Medium gray with crisp WHITE-RED-WHITE outer tip stripes!
        for kb in range(5):
            ang = math.radians(15.0 + kb * 72.0 + (18.0 if sgn < 0 else 0.0))
            ca, sa = math.cos(ang), math.sin(ang)
            ur = Vector((ca, 0.0, sa))
            ut = Vector((-sa, 0.0, ca))
            hub = Vector((nx_c, 4.08, 2.70))
            # 6 radial blade stations with realistic Hartzell paddle chord & pitch twist!
            b_st = [
                # (r,    chord, thick, pitch_deg)
                (0.18,   0.10,  0.055, 58.0),
                (0.45,   0.19,  0.042, 46.0),
                (0.85,   0.24,  0.030, 34.0),
                (1.22,   0.23,  0.022, 26.0),
                (1.48,   0.17,  0.014, 21.0),
                (1.56,   0.07,  0.008, 19.0),
            ]
            bp_grid, bu_grid = [], []
            for rr, ch, thk, pdeg in b_st:
                pr = math.radians(pdeg)
                # Blade chord direction tilted by pitch angle around radial axis
                c_dir = ut * math.cos(pr) + Vector((0, 1, 0)) * math.sin(pr)
                n_dir = -ut * math.sin(pr) + Vector((0, 1, 0)) * math.cos(pr)
                v_frac = (rr - 0.18) / (1.56 - 0.18)  # 0 at root -> 1 at outer tip (top of swatch 3 = W-R-W!)
                rp, ru = [], []
                for jj in range(9):
                    # Closed 8-pt diamond-airfoil blade cross-section
                    a_b = 2.0 * math.pi * (jj / 8.0)
                    pt = hub + ur * rr + c_dir * (0.5 * ch * math.cos(a_b)) + n_dir * (0.5 * thk * math.sin(a_b))
                    rp.append(pt)
                    ru.append(swatch_uv(3, jj / 8.0, v_frac))
                bp_grid.append(rp); bu_grid.append(ru)
            b.add_smooth_grid(bp_grid, bu_grid, close_u=False, flip=True)

    # -------------------------------------------------------------------------
    # 6. BROAD GRUMMAN VERTICAL FIN & RUDDER (Top z = 5.33m!) + DORSAL FILLET
    #    Smooth symmetric airfoil loft with rounded top corners & NON-MIRRORED
    #    Starboard / Port CAL FIRE "70" / "71" liveries!
    # -------------------------------------------------------------------------
    vtail_st = [
        # (z,     y_le,   y_te,   half_t)
        (2.15,   -3.60,  -6.68,  0.22),  # Base + triangular dorsal fin fillet!
        (2.45,   -4.05,  -6.69,  0.20),
        (2.75,   -4.42,  -6.70,  0.19),
        (3.15,   -4.68,  -6.70,  0.18),  # Horizontal stabilizer junction
        (3.75,   -4.92,  -6.68,  0.16),
        (4.35,   -5.16,  -6.64,  0.14),
        (4.85,   -5.36,  -6.58,  0.12),
        (5.12,   -5.50,  -6.50,  0.095), # Broad Grumman rounded top cap curve!
        (5.26,   -5.68,  -6.36,  0.065),
        (5.33,   -5.88,  -6.18,  0.020), # Flat-rounded crown apex (exact 5.33m!)
    ]
    n_vt = 12
    for is_port in (False, True):
        gp, gu = [], []
        for z, y_le, y_te, ht in vtail_st:
            chord = y_le - y_te
            rp, ru = [], []
            for j in range(n_vt + 1):
                # fc from 0 (LE) to 1 (TE)
                fc = 0.5 * (1.0 - math.cos(math.pi * j / n_vt))
                # Symmetric NACA 00xx thickness factor
                yt = 5.0 * (0.2969 * math.sqrt(max(fc, 0.0)) - 0.1260 * fc - 0.3516 * fc * fc + 0.2843 * fc**3 - 0.1036 * fc**4)
                x = (-ht if is_port else +ht) * (yt / 0.50)
                y = y_le - fc * chord
                rp.append(Vector((x, y, z)))
                ru.append(tail_uv(y, z, is_port=is_port))
            gp.append(rp); gu.append(ru)
        # Starboard (+X): i goes +Z, j goes LE->TE (-Y) -> (+Z)x(-Y) = +X (OUTWARD)! flip=False
        # Port (-X): (+Z)x(-Y) = +X (INWARD!) -> flip=True!
        b.add_smooth_grid(gp, gu, close_u=False, flip=is_port)

    # -------------------------------------------------------------------------
    # 7. MID-HIGH HORIZONTAL STABILIZER (z_root = 3.04m, 9-DEG POSITIVE DIHEDRAL!)
    #    Span 7.80m (+/-3.90m), pure gloss white top & bottom!
    # -------------------------------------------------------------------------
    htail_st = [
        # (x,    y_le,   z_c,   chord, tr)
        (0.00,  -4.65,  3.04,  1.88,  0.12),
        (0.30,  -4.68,  3.08,  1.84,  0.12),
        (1.60,  -4.96,  3.29,  1.52,  0.11),
        (3.00,  -5.26,  3.51,  1.18,  0.10),
        (3.75,  -5.44,  3.63,  0.96,  0.09),
        (3.92,  -5.62,  3.65,  0.52,  0.06),
    ]
    for is_port in (False, True):
        tp_g, tu_g, bp_g, bu_g = [], [], [], []
        for x_abs, y_le, zc, chord, tr in htail_st:
            prof = naca_63a_profile(t_ratio=tr, camber=0.0, n_side=8)
            top2d = prof[:9]
            bot2d = [prof[0]] + list(reversed(prof[9:])) + [prof[8]]
            x = -x_abs if is_port else +x_abs
            tp, tu, bp, bu = [], [], [], []
            for fc, zr in top2d:
                tp.append(Vector((x, y_le - fc * chord, zc + zr * chord)))
                tu.append(swatch_uv(0, fc, x_abs / 3.92))
            for fc, zr in bot2d:
                bp.append(Vector((x, y_le - fc * chord, zc + zr * chord)))
                bu.append(swatch_uv(0, fc, x_abs / 3.92))
            tp_g.append(tp); tu_g.append(tu)
            bp_g.append(bp); bu_g.append(bu)
        b.add_smooth_grid(tp_g, tu_g, close_u=False, flip=(not is_port))
        b.add_smooth_grid(bp_g, bu_g, close_u=False, flip=is_port)

    # -------------------------------------------------------------------------
    # 8. VENTRAL TAIL BUMPER SKID & "HOT LOAD" FUELING COUPLING
    # -------------------------------------------------------------------------
    b.add_tube((0.0, -5.55, 1.24), (0.0, -5.82, 0.94), 0.04, 0.035, segs=8, swatch=0)
    b.add_tube((-0.05, -5.85, 0.92), (+0.05, -5.85, 0.92), 0.11, 0.11, segs=12, swatch=6, half="top")
    # Red HOT LOAD aft refueling port protruding beneath lower rudder
    b.add_tube((0.0, -6.48, 1.32), (0.0, -6.78, 1.24), 0.055, 0.065, segs=10, swatch=1)

    # -------------------------------------------------------------------------
    # 9. REALISTIC LANDING GEAR, WHEEL-WELL DOORS & ORANGE WHEEL CHOCKS
    # -------------------------------------------------------------------------
    def add_detailed_tire(cx, cy, r_tire, w_tire, chock=False):
        """Smooth 24-seg rounded-sidewall aircraft tire touching z=0.0 + spoked aluminum hub."""
        zc = r_tire
        n_rad = 24
        # Tire cross-section across width X (rounded tread shoulder)
        prof_x = [-0.50, -0.46, -0.32, 0.0, +0.32, +0.46, +0.50]
        prof_r = [0.56,  0.86,  0.98, 1.0,  0.98,  0.86,  0.56]
        gp, gu = [], []
        for fx_w, fr in zip(prof_x, prof_r):
            x = cx + fx_w * w_tire
            rr = r_tire * fr
            rp, ru = [], []
            for j in range(n_rad + 1):
                th = 2.0 * math.pi * (j / n_rad)
                rp.append(Vector((x, cy + rr * math.cos(th), zc + rr * math.sin(th))))
                ru.append(swatch_uv(6, fx_w + 0.5, j / n_rad, half="top"))
            gp.append(rp); gu.append(ru)
        # i goes +X, j goes +theta around X -> (+X)x(0,-s,c) = (0,-c,-s) INWARD -> flip=True!
        b.add_smooth_grid(gp, gu, close_u=False, flip=True)

        # Spoked aluminum wheel hubs on both faces
        r_hub = r_tire * 0.56
        for side_s in (+1.0, -1.0):
            xh = cx + side_s * (w_tire * 0.46)
            c_uv = swatch_uv(6, 0.5, 0.5, half="bot")
            for j in range(n_rad):
                a0 = 2.0 * math.pi * j / n_rad
                a1 = 2.0 * math.pi * (j + 1) / n_rad
                p0 = (xh, cy + r_hub * math.cos(a0), zc + r_hub * math.sin(a0))
                p1 = (xh, cy + r_hub * math.cos(a1), zc + r_hub * math.sin(a1))
                u0 = swatch_uv(6, 0.5 + 0.44 * math.cos(a0), 0.5 + 0.44 * math.sin(a0), half="bot")
                u1 = swatch_uv(6, 0.5 + 0.44 * math.cos(a1), 0.5 + 0.44 * math.sin(a1), half="bot")
                if side_s > 0:
                    b.add_tri((xh, cy, zc), p0, p1, c_uv, u0, u1)
                else:
                    b.add_tri((xh, cy, zc), p1, p0, c_uv, u1, u0)

        if chock:
            # Safety-orange triangular/block ramp chocks fore & aft of tire
            cw = w_tire * 1.15
            b.add_box_swatch(cx, cy + r_tire * 0.90, 0.0, cw, 0.22, 0.16, swatch=7, half="bot")
            b.add_box_swatch(cx, cy - r_tire * 0.90, 0.0, cw, 0.22, 0.16, swatch=7, half="bot")

    # 9a. NOSE GEAR (y = +4.95m): Chrome oleo strut, drag brace, TWIN small dual nosewheels,
    #     and iconic white front nose-gear door bearing bold red "70" / "71"!
    ny_g = 4.95
    b.add_tube((0.0, ny_g, 1.15), (0.0, ny_g, 0.42), 0.055, 0.052, segs=12, swatch=0)
    b.add_tube((0.0, ny_g, 0.48), (0.0, ny_g, 0.23), 0.040, 0.040, segs=12, swatch=4)  # Chrome oleo piston
    b.add_tube((0.0, ny_g - 0.55, 1.05), (0.0, ny_g, 0.50), 0.032, 0.032, segs=8, swatch=0)  # Aft drag brace
    b.add_tube((-0.20, ny_g, 0.23), (+0.20, ny_g, 0.23), 0.032, 0.032, segs=10, swatch=4)   # Dual wheel axle
    add_detailed_tire(-0.145, ny_g, r_tire=0.23, w_tire=0.125, chock=False)
    add_detailed_tire(+0.145, ny_g, r_tire=0.23, w_tire=0.125, chock=False)
    # Articulated White Front Nose Gear Door right ahead of strut w/ bold red "70"/"71"!
    d00 = swatch_uv(7, 0.04, 0.04, half="top")
    d10 = swatch_uv(7, 0.96, 0.04, half="top")
    d11 = swatch_uv(7, 0.96, 0.96, half="top")
    d01 = swatch_uv(7, 0.04, 0.96, half="top")
    # Forward-facing face (normal +Y, looking from +Y: left is +X, right is -X)
    b.add_quad((+0.25, ny_g + 0.14, 0.46), (-0.25, ny_g + 0.14, 0.46),
               (-0.28, ny_g + 0.30, 1.04), (+0.28, ny_g + 0.30, 1.04), d00, d10, d11, d01)
    # Back face of nose door (white)
    w00 = swatch_uv(0, 0.1, 0.1)
    b.add_quad((-0.25, ny_g + 0.12, 0.46), (+0.25, ny_g + 0.12, 0.46),
               (+0.28, ny_g + 0.28, 1.04), (-0.28, ny_g + 0.28, 1.04), w00, w00, w00, w00)
    # Twin open aft nose-bay side doors
    for sgn in (+1.0, -1.0):
        b.add_box_swatch(sgn * 0.34, ny_g - 0.55, 0.62, 0.03, 0.85, 0.40, swatch=0)

    # 9b. MAIN LANDING GEAR (x = +/-2.82m, y = +0.30m): Single large wheel per nacelle,
    #     oleo + diagonal drag brace + scissor links + long open white inboard gear-bay door!
    my_g = 0.30
    for sgn in (+1.0, -1.0):
        mx = sgn * 2.82
        b.add_tube((mx, my_g, 1.92), (mx, my_g, 0.72), 0.075, 0.070, segs=14, swatch=0)   # Upper white strut
        b.add_tube((mx, my_g, 0.76), (mx, my_g, 0.45), 0.052, 0.052, segs=14, swatch=4)   # Chrome oleo piston
        # Diagonal drag brace angled up & forward into nacelle bay
        b.add_tube((mx, my_g + 0.65, 1.85), (mx, my_g, 0.88), 0.042, 0.042, segs=10, swatch=0)
        # Side brace into wing/nacelle
        b.add_tube((mx - sgn * 0.36, my_g, 1.85), (mx, my_g, 1.02), 0.036, 0.036, segs=10, swatch=0)
        # Torque scissor link behind oleo
        b.add_tube((mx, my_g - 0.06, 0.88), (mx, my_g - 0.24, 0.70), 0.025, 0.025, segs=8, swatch=0)
        b.add_tube((mx, my_g - 0.24, 0.70), (mx, my_g - 0.05, 0.52), 0.025, 0.025, segs=8, swatch=0)
        # Large deep-tread single main tire (r = 0.45m, w = 0.28m) + orange chocks!
        add_detailed_tire(mx, my_g, r_tire=0.45, w_tire=0.28, chock=True)
        # Long rectangular white inboard wheel-well door hanging vertically along inner nacelle bay!
        b.add_box_swatch(mx - sgn * 0.42, my_g + 0.18, 1.08, 0.04, 1.48, 0.72, swatch=0)

    # Red anti-collision beacon atop black CAL FIRE fin cap
    b.lights_named.append(("obs_red_night_sml", 0.0, -6.02, 5.40))
    return b


def setup_s2t_material(tex_tag):
    mat = bpy.data.materials.new(f"Mat_{tex_tag}_4K_PBR")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    # Subtle automotive/aviation clearcoat for realistic gloss white & red aircraft paint!
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.35
        bsdf.inputs["Coat Roughness"].default_value = 0.08

    tex_alb = nt.nodes.new("ShaderNodeTexImage")
    tex_alb.image = bpy.data.images.load(str(TEX_DIR / f"{tex_tag}_alb.png"))
    tex_alb.image.colorspace_settings.name = "sRGB"
    nt.links.new(tex_alb.outputs["Color"], bsdf.inputs["Base Color"])

    tex_rgh = nt.nodes.new("ShaderNodeTexImage")
    tex_rgh.image = bpy.data.images.load(str(TEX_DIR / f"{tex_tag}_rough.png"))
    tex_rgh.image.colorspace_settings.name = "Non-Color"
    nt.links.new(tex_rgh.outputs["Color"], bsdf.inputs["Roughness"])

    tex_met = nt.nodes.new("ShaderNodeTexImage")
    tex_met.image = bpy.data.images.load(str(TEX_DIR / f"{tex_tag}_metal.png"))
    tex_met.image.colorspace_settings.name = "Non-Color"
    nt.links.new(tex_met.outputs["Color"], bsdf.inputs["Metallic"])

    tex_nrm = nt.nodes.new("ShaderNodeTexImage")
    tex_nrm.image = bpy.data.images.load(str(TEX_DIR / f"{tex_tag}_norm_rgb.png"))
    tex_nrm.image.colorspace_settings.name = "Non-Color"
    nrm = nt.nodes.new("ShaderNodeNormalMap")
    nrm.inputs["Strength"].default_value = 0.65
    nt.links.new(tex_nrm.outputs["Color"], nrm.inputs["Color"])
    nt.links.new(nrm.outputs["Normal"], bsdf.inputs["Normal"])

    tex_lit = nt.nodes.new("ShaderNodeTexImage")
    tex_lit.image = bpy.data.images.load(str(TEX_DIR / f"{tex_tag}_LIT.png"))
    tex_lit.image.colorspace_settings.name = "sRGB"
    nt.links.new(tex_lit.outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 0.0
    return mat


def main():
    # 1. Build clean standalone studio study blend for S-2T Tanker 70 (for crisp 5-angle inspection!)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    col = bpy.data.collections.new("CAL_FIRE_S2T_HighRes")
    scene.collection.children.link(col)

    mat70 = setup_s2t_material("s2t_70")
    mat71 = setup_s2t_material("s2t_71")

    b70 = build_highres_s2t("70")
    nv70, nt70 = b70.export_xp12_obj8(OBJ_DIR / "krnm_calfire_s2t_70.obj")
    obj70 = b70.to_blender_object(mat70, col)
    print(f"[OBJ8] krnm_calfire_s2t_70 (HighRes): {nv70:,d} verts, {nt70:,d} tris -> objects/krnm_calfire_s2t_70.obj", flush=True)

    b71 = build_highres_s2t("71")
    nv71, nt71 = b71.export_xp12_obj8(OBJ_DIR / "krnm_calfire_s2t_71.obj")
    print(f"[OBJ8] krnm_calfire_s2t_71 (HighRes): {nv71:,d} verts, {nt71:,d} tris -> objects/krnm_calfire_s2t_71.obj", flush=True)

    # Clean light-concrete ramp plane for uncluttered 5-angle aircraft inspection!
    bpy.ops.mesh.primitive_plane_add(size=220.0, location=(0.0, 0.0, 0.0))
    gnd = bpy.context.active_object
    mg = bpy.data.materials.new("RampConcrete")
    mg.use_nodes = True
    mg.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.56, 0.53, 0.47, 1.0)
    mg.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.88
    gnd.data.materials.append(mg)

    cam_d = bpy.data.cameras.new("StudyCam")
    cam = bpy.data.objects.new("StudyCam", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam

    # Configure Cycles (CPU + OIDN, AgX, Nishita Strength=0.22, exposure=-1.75)
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 56
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 6
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        scene.view_settings.look = "None"
    scene.view_settings.exposure = -1.75

    world = bpy.data.worlds.new("S2T_World")
    scene.world = world
    world.use_nodes = True
    wnt = world.node_tree
    wnt.nodes.clear()
    wout = wnt.nodes.new("ShaderNodeOutputWorld")
    wbg = wnt.nodes.new("ShaderNodeBackground")
    sky = wnt.nodes.new("ShaderNodeTexSky")
    sky.sky_type = "NISHITA"
    sky.sun_disc = True
    sky.sun_elevation = math.radians(34.0)
    sky.sun_rotation = math.radians(228.0)  # Warm California afternoon sun lighting front/port & starboard cleanly
    sky.air_density = 1.15
    sky.dust_density = 1.25
    wbg.inputs["Strength"].default_value = 0.22
    wnt.links.new(sky.outputs["Color"], wbg.inputs["Color"])
    wnt.links.new(wbg.outputs["Background"], wout.inputs["Surface"])

    bpy.ops.wm.save_as_mainfile(filepath=str(S2T_BLEND))
    print(f"[Blend] Saved high-res S-2T study file -> {S2T_BLEND}", flush=True)

    def snap(loc, tgt, lens_mm, fname, sun_rot=228.0):
        sky.sun_rotation = math.radians(sun_rot)
        cam.location = Vector(loc)
        cam.rotation_euler = (Vector(tgt) - cam.location).to_track_quat("-Z", "Y").to_euler()
        cam.data.lens = lens_mm
        cam.data.clip_end = 2000.0
        out = RENDER_DIR / fname
        scene.render.filepath = str(out)
        bpy.ops.render.render(write_still=True)
        print(f"[Cycles] Saved {out}", flush=True)

    # 5 Dedicated Studio Inspection Views of Tanker 70 (N427DF)
    # 1. Front-Port 3/4 Hero (matching real Ramona N427DF & N432DF angle!)
    snap((-12.5, +13.0, 3.6), (0.0, 0.4, 2.3), 45, "01_s2t_front_port_3q.png", sun_rot=145.0)
    # 2. Pure Port Side Orthographic Profile (verify fuselage, nacelle, exhaust, tail, gear vs N432DF photo!)
    snap((-21.5, 0.0, 2.55), (0.0, 0.0, 2.55), 62, "02_s2t_port_side_profile.png", sun_rot=125.0)
    # 3. Front-Starboard Close-Up (cockpit windshield, chin intake, chrome spinner, 5-blade props, nose gear "70" door!)
    snap((+7.2, +11.2, 2.4), (+0.4, +2.6, 2.0), 48, "03_s2t_nose_cockpit_nacelle_closeup.png", sun_rot=235.0)
    # 4. Rear-Starboard 3/4 Tail & Nacelle Exhaust View (verify tail "CAL FIRE 70", 9-deg dihedral H-stab, bronze exhaust!)
    snap((+13.2, -12.5, 4.2), (0.0, -1.2, 2.6), 44, "04_s2t_rear_stbd_3q.png", sun_rot=245.0)
    # 5. Low Underside / Banking Belly & Underwing "CAL / FIRE" View
    snap((+11.0, +4.5, 0.9), (0.0, 0.0, 2.7), 34, "05_s2t_belly_underwing_view.png", sun_rot=210.0)

    # 2. Also update the combined KRNM_Ramona_With_CALFIRE_Fleet.blend with both high-res S-2Ts!
    bpy.ops.wm.open_mainfile(filepath=str(FLEET_BLEND))
    scene2 = bpy.context.scene
    fleet_col = bpy.data.collections["KRNM_CALFIRE_Static_Fleet"]
    for old_nm in ("krnm_calfire_s2t_70", "krnm_calfire_s2t_71"):
        if old_nm in bpy.data.objects:
            old_o = bpy.data.objects[old_nm]
            bpy.data.objects.remove(old_o, do_unlink=True)
    m70_2 = setup_s2t_material("s2t_70")
    m71_2 = setup_s2t_material("s2t_71")

    LAT0, LON0 = 33.0391667, -116.9152500
    M_PER_LAT = 110906.0
    M_PER_LON = 111320.0 * math.cos(math.radians(LAT0))
    for builder, mat_s, lat, lon, hdg in [
        (b70, m70_2, 33.040370, -116.911342, 127.3),
        (b71, m71_2, 33.039757, -116.911350, 135.2),
    ]:
        o = builder.to_blender_object(mat_s, fleet_col)
        o.location = ((lon - LON0) * M_PER_LON, (lat - LAT0) * M_PER_LAT, 0.0)
        o.rotation_euler = (0.0, 0.0, math.radians(-hdg))
    bpy.ops.wm.save_as_mainfile(filepath=str(FLEET_BLEND))
    print(f"[Blend] Updated {FLEET_BLEND} with High-Res S-2T Tanker 70 & Tanker 71!", flush=True)


if __name__ == "__main__":
    main()
