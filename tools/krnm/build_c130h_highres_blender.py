#!/usr/bin/env python3
"""
High-Fidelity Clean-Room Apache-2.0 Blender 4.2 + X-Plane 12 OBJ8 Builder
for CAL FIRE Lockheed C-130H Hercules Large Air Tanker 122 (N462DF).

Blueprint-calibrated to Lockheed C-130H 3-Views (Ferrière Sections A–F) & real
CAL FIRE USCG-transfer C-130H Tanker 122 / 121 / 118 photo study:
  - Length: 29.79 m | Wingspan: 40.41 m | Overall Tail Height: 11.66 m
  - Wing Airfoil: NACA 64A318 (5.59 m root chord) -> NACA 64A412 (2.54 m tip chord),
    flat center wingbox + 2.50 deg positive outer dihedral, NO external wing fuel tanks!
  - Horizontal Tail Span: 16.05 m (z = 4.90 m, low tailcone mount, 0 deg dihedral)
  - Main Gear Track: 4.34 m (x = +/-2.17 m), tandem dual-wheel main bogies in streamlined
    white sponsons w/ CA Bear Flag + dual nosewheels + orange wheel chocks
  - 4 x Allison T56-A-15 nacelles (black upper cowl/exhaust + white lower chin scoop)
    w/ 4.11 m 4-blade Hamilton Standard 54H60 silver-bladed props (black cuffs, R-W-R tips)
  - Smooth custom vertex normals, watertight nose radome & tailcone, non-mirrored 4K
    CAL FIRE livery (upper wing "CAL  122  FIRE", lower wing "CAL  FIRE", sweeping rear
    red/black/black/red chevron bands, tall "CAL FIRE / 122 / N462DF" tail).

100% Original Clean-Room Work — Apache-2.0 License.
"""
import math
from pathlib import Path
import bpy
import bmesh
from mathutils import Vector

ROOT = Path(r"C:\Users\rpcra\.gemini\antigravity\scratch\KRNM_Ramona_Airport")
OBJ_DIR = ROOT / "scenery" / "KRNM_Ramona_Regional" / "objects"
TEX_DIR = ROOT / "blend" / "textures"
FLEET_BLEND = ROOT / "blend" / "KRNM_Ramona_With_CALFIRE_Fleet.blend"
C130_BLEND = ROOT / "blend" / "KRNM_C130H_HighRes_Study.blend"
RENDER_DIR = ROOT / "renders" / "c130h_highres"
RENDER_DIR.mkdir(parents=True, exist_ok=True)


def px_uv(px, py):
    return (max(0.0005, min(0.9995, px / 4096.0)), max(0.0005, min(0.9995, 1.0 - py / 4096.0)))


def swatch_uv(col_idx, u, v, half=None):
    x0 = col_idx * 512 + 18
    x1 = (col_idx + 1) * 512 - 18
    if half == "top":
        y0, y1 = 3092, 3566
    elif half == "bot":
        y0, y1 = 3600, 4076
    else:
        y0, y1 = 3092, 4076
    px = x0 + max(0.0, min(1.0, u)) * (x1 - x0)
    py = y1 - max(0.0, min(1.0, v)) * (y1 - y0)
    return px_uv(px, py)


def fuselage_uv(y_ac, z_ac, is_port=False):
    t = max(0.0, min(1.0, (y_ac - (-15.35)) / 29.79))
    if is_port:
        t = 1.0 - t
        px = 2048 + 8 + t * 2032.0
    else:
        px = 8 + t * 2032.0
    tz = max(0.0, min(1.0, (5.30 - z_ac) / 4.30))
    py = 8 + tz * 1008.0
    return px_uv(px, py)


def tail_uv(y_ac, z_ac, is_port=False):
    # Fin y_ac in [-14.20 (TE) .. -5.60 (dorsal LE)] -> span 8.60m
    t = max(0.0, min(1.0, (y_ac - (-14.20)) / 8.60))
    if is_port:
        t = 1.0 - t
        px = 1024 + 10 + t * 1004.0
    else:
        px = 10 + t * 1004.0
    tz = max(0.0, min(1.0, (11.66 - z_ac) / (11.66 - 4.50)))
    py = 1024 + 10 + tz * 1004.0
    return px_uv(px, py)


def nacelle_uv(y_ac, y0_nac, y1_nac, z_frac):
    t = max(0.0, min(1.0, (y_ac - y0_nac) / max(0.01, (y1_nac - y0_nac))))
    px = 2058 + t * 2028.0
    tz = max(0.0, min(1.0, 1.0 - z_frac))
    py = 1034 + tz * 1004.0
    return px_uv(px, py)


def wing_uv(x_ac, chord_frac, is_top=True):
    """Full-span wing UV: x_ac in [-20.20 (Port) .. +20.20 (Stbd)], chord_frac 0=LE -> 1=TE."""
    s = max(0.0, min(1.0, (x_ac + 20.20) / 40.40))
    c = max(0.0, min(1.0, chord_frac))
    x0 = 10 if is_top else 2058
    px = x0 + s * 2028.0
    py = 2060 + c * 1000.0
    return px_uv(px, py)


def naca_64a_profile(t_ratio=0.16, camber=0.022, n_side=12):
    """Smooth 24-pt cambered NACA 64A airfoil perimeter [(fc, z_rel), ...]."""
    beta = [math.pi * k / n_side for k in range(n_side + 1)]
    xs = [0.5 * (1.0 - math.cos(b)) for b in beta]
    top_pts, bot_pts = [], []
    for x in xs:
        yt = 5.0 * t_ratio * (
            0.2969 * math.sqrt(max(x, 0.0))
            - 0.1260 * x
            - 0.3516 * x * x
            + 0.2843 * x * x * x
            - 0.1036 * x * x * x * x
        )
        yc = camber * 4.0 * x * (1.0 - x)
        top_pts.append((x, yc + yt))
        bot_pts.append((x, yc - yt))
    return top_pts + list(reversed(bot_pts[1:-1]))


class SmoothMeshBuilder:
    def __init__(self, name, tex_tag):
        self.name = name
        self.tex_tag = tex_tag
        self.verts = []
        self.normals = []
        self.uvs = []
        self.tris = []
        self.lights_named = []

    def add_smooth_grid(self, grid_pts, grid_uvs, flip=False):
        ni = len(grid_pts)
        nj = len(grid_pts[0])
        v_norms = [[Vector((0.0, 0.0, 0.0)) for _ in range(nj)] for _ in range(ni)]
        quads = []
        for i in range(ni - 1):
            for j in range(nj - 1):
                p00 = grid_pts[i][j]
                p10 = grid_pts[i + 1][j]
                p11 = grid_pts[i + 1][j + 1]
                p01 = grid_pts[i][j + 1]
                # Handle degenerate pole quads cleanly (either edge p10-p00 or p11-p01 may shrink at nose/tail!)
                e1 = (p10 - p00) + (p11 - p01)
                e2 = (p01 - p00) + (p11 - p10)
                fn = e1.cross(e2) * 0.25
                if flip:
                    fn = -fn
                if fn.length > 1e-10:
                    v_norms[i][j] += fn
                    v_norms[i + 1][j] += fn
                    v_norms[i + 1][j + 1] += fn
                    v_norms[i][j + 1] += fn
                    quads.append((i, j))

        for i in range(ni):
            for j in range(nj):
                if v_norms[i][j].length > 1e-10:
                    v_norms[i][j].normalize()
                else:
                    v_norms[i][j] = Vector((0.0, 0.0, 1.0))

        for i, j in quads:
            pts = [grid_pts[i][j], grid_pts[i + 1][j], grid_pts[i + 1][j + 1], grid_pts[i][j + 1]]
            nms = [v_norms[i][j], v_norms[i + 1][j], v_norms[i + 1][j + 1], v_norms[i][j + 1]]
            uvs = [grid_uvs[i][j], grid_uvs[i + 1][j], grid_uvs[i + 1][j + 1], grid_uvs[i][j + 1]]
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

    def add_tube(self, p_start, p_end, r0, r1, segs=16, swatch=0, half=None, cap0=True, cap1=True):
        a, b = Vector(p_start), Vector(p_end)
        axis = b - a
        L = axis.length
        if L < 1e-6:
            return
        u_ax = axis / L
        ref = Vector((0, 0, 1)) if abs(u_ax.z) < 0.9 else Vector((1, 0, 0))
        t1 = u_ax.cross(ref).normalized()
        t2 = u_ax.cross(t1).normalized()
        ring0, ring1, uv0_r, uv1_r = [], [], [], []
        for j in range(segs + 1):
            ang = 2.0 * math.pi * (j / segs)
            rad = t1 * math.cos(ang) + t2 * math.sin(ang)
            ring0.append(a + rad * r0)
            ring1.append(b + rad * r1)
            uv0_r.append(swatch_uv(swatch, j / segs, 0.05, half))
            uv1_r.append(swatch_uv(swatch, j / segs, 0.95, half))
        self.add_smooth_grid([ring0, ring1], [uv0_r, uv1_r], flip=True)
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
            f"# Clean-Room Apache-2.0 High-Detail CAL FIRE Lockheed C-130H: {self.name}",
            "# Calibrated to Ferriere C-130H 3-Views & CAL FIRE Tanker 122 (N462DF) Photos",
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
        lines.extend(["", "ATTR_LOD 0 12000", f"TRIS 0 {n_idx}", ""])
        for lname, bx, by, bz in self.lights_named:
            lines.append(f"LIGHT_NAMED {lname} {bx:.4f} {bz:.4f} {-by:.4f}")
        out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return len(vt_list), n_idx // 3


# =============================================================================
# HIGH-FIDELITY CAL FIRE LOCKHEED C-130H HERCULES TANKER 122 (N462DF)
# =============================================================================
def build_highres_c130h():
    b = SmoothMeshBuilder("krnm_calfire_c130h_122", tex_tag="c130h_122")

    # -------------------------------------------------------------------------
    # 1. FUSELAGE (26 stations, Ferrière Sections A–F: circular crown + flat sides + flat belly!)
    #    y in [-15.35 (tailcone apex) .. +14.44 (white nose radome apex)] = 29.79 m!
    # -------------------------------------------------------------------------
    # (y, z_bot, z_top, half_w, flat_bot_exp, crown_exp)
    fuse_st = [
        (-15.35,  4.88,  4.94,  0.00,  2.0, 2.0),  # Watertight tailcone apex!
        (-15.00,  4.68,  5.08,  0.34,  2.0, 2.0),
        (-14.10,  4.30,  5.14,  0.76,  2.1, 2.0),  # Horizontal stabilizer station
        (-12.60,  3.75,  5.16,  1.18,  2.2, 2.0),
        (-10.80,  3.12,  5.18,  1.56,  2.3, 2.1),  # Upswept rear cargo ramp ("beavertail")
        (-9.00,   2.48,  5.18,  1.84,  2.5, 2.2),  # Swept red/black/red chevron bands!
        (-7.20,   1.82,  5.18,  2.00,  2.8, 2.2),  # Rear cargo ramp hinge
        (-5.40,   1.18,  5.18,  2.06,  3.2, 2.2),  # Paratroop door / end of constant flat belly
        (-3.20,   1.10,  5.18,  2.08,  3.4, 2.2),  # Constant main cargo cabin (Section E)
        (-0.80,   1.10,  5.18,  2.08,  3.4, 2.2),  # Main gear / RADS-XXL tank center (Section D)
        (+2.20,   1.10,  5.18,  2.08,  3.4, 2.2),  # Wingbox station
        (+5.20,   1.10,  5.18,  2.08,  3.2, 2.2),  # Section C
        (+7.80,   1.12,  5.16,  2.06,  3.0, 2.2),  # Forward "CAL FIRE" flank
        (+9.60,   1.16,  5.10,  2.02,  2.8, 2.2),  # Nose gear station
        (+10.80,  1.22,  5.00,  1.92,  2.6, 2.2),  # Aft cockpit side windows (Section B)
        (+11.65,  1.30,  4.84,  1.74,  2.4, 2.0),  # Smooth cockpit roof brow
        (+12.15,  1.38,  4.34,  1.52,  2.2, 2.0),  # Stepped windshield top recess
        (+12.65,  1.48,  3.62,  1.46,  2.1, 2.0),  # Windshield sill base!
        (+13.15,  1.60,  3.50,  1.32,  2.1, 2.0),  # Bulbous white nose radome join (Section A)
        (+13.65,  1.76,  3.30,  1.06,  2.0, 2.0),
        (+14.05,  1.96,  3.04,  0.72,  2.0, 2.0),
        (+14.30,  2.18,  2.78,  0.38,  2.0, 2.0),
        (+14.44,  2.42,  2.52,  0.00,  2.0, 2.0),  # Watertight rounded white radome apex!
    ]

    n_half = 20  # 40 circumferential segments for glassy smooth fuselage!
    for is_port in (False, True):
        gp, gu = [], []
        for y, zb, zt, hw, exp_b, exp_t in fuse_st:
            zc = 0.5 * (zb + zt)
            rz = 0.5 * (zt - zb)
            rp, ru = [], []
            for j in range(n_half + 1):
                th = -0.5 * math.pi + math.pi * (j / n_half)
                c, s = math.cos(th), math.sin(th)
                p_exp = exp_t if s >= 0 else exp_b
                e = 2.0 / p_exp
                sx_v = hw * (abs(c) ** e)
                sz_v = math.copysign(rz * (abs(s) ** e), s)
                x = -sx_v if is_port else +sx_v
                z = zc + sz_v
                rp.append(Vector((x, y, z)))
                ru.append(fuselage_uv(y, z, is_port=is_port))
            gp.append(rp); gu.append(ru)
        b.add_smooth_grid(gp, gu, flip=is_port)

    # -------------------------------------------------------------------------
    # 2. STEPPED 4-PANE FLAT C-130H FORWARD WINDSHIELD + EYEBROW PANES
    #    (Side sliding windows & dual lower chin observer windows sit flush on 4K skin!)
    # -------------------------------------------------------------------------
    g00 = swatch_uv(2, 0.06, 0.06)
    g10 = swatch_uv(2, 0.94, 0.06)
    g11 = swatch_uv(2, 0.94, 0.94)
    g01 = swatch_uv(2, 0.06, 0.94)

    for sgn in (+1.0, -1.0):
        fl = (sgn < 0)
        # Center-left & center-right main flat windshields (cleanly proud of recessed step!)
        p0 = (sgn * 0.05, 12.78, 3.68)
        p1 = (sgn * 0.78, 12.68, 3.68)
        p2 = (sgn * 0.72, 12.22, 4.40)
        p3 = (sgn * 0.05, 12.30, 4.44)
        b.add_quad(p0, p1, p2, p3, g00, g10, g11, g01, flip=fl)

        # Swept outer windshield pane wrapping cleanly toward cockpit side window
        p4 = (sgn * 1.48, 12.26, 3.72)
        p5 = (sgn * 1.38, 11.90, 4.36)
        b.add_quad(p1, p4, p5, p2, g00, g10, g11, g01, flip=fl)

        # Curved upper eyebrow panes tucked flush into cockpit brow!
        eb0 = (sgn * 0.08, 12.22, 4.44)
        eb1 = (sgn * 0.70, 12.14, 4.40)
        eb2 = (sgn * 0.62, 11.72, 4.74)
        eb3 = (sgn * 0.08, 11.74, 4.78)
        b.add_quad(eb0, eb1, eb2, eb3, g00, g10, g11, g01, flip=fl)

        eb4 = (sgn * 1.34, 11.86, 4.38)
        eb5 = (sgn * 1.20, 11.48, 4.64)
        b.add_quad(eb1, eb4, eb5, eb2, g00, g10, g11, g01, flip=fl)

        # Subtle nose pitot probes
        b.add_tube((sgn * 1.28, 12.95, 2.75), (sgn * 1.42, 13.15, 2.75), 0.018, 0.012, segs=8, swatch=5, half="bot")

    # Central windshield divider post & dorsal VHF/UHF/SATCOM antennas
    b.add_tube((0.0, 12.78, 3.66), (0.0, 12.30, 4.46), 0.055, 0.055, segs=8, swatch=0)
    b.add_box_swatch(0.0, 9.65, 5.06, 0.05, 0.42, 0.55, swatch=0)
    b.add_box_swatch(0.0, -5.80, 5.14, 0.05, 0.36, 0.46, swatch=0)
    b.add_tube((0.0, 7.20, 5.14), (0.0, 7.20, 5.34), 0.36, 0.24, segs=16, swatch=0)  # SATCOM dome

    # -------------------------------------------------------------------------
    # 3. STREAMLINED WHITE MAIN LANDING GEAR SPONSONS (x = +/-2.15m, y = -4.6..+4.2m)
    #    Flat-bottomed lower fuselage blister pods + CA Bear Flag accent!
    # -------------------------------------------------------------------------
    spon_st = [
        (-4.85,  1.26,  2.15,  0.00),  # Watertight aft taper
        (-4.20,  1.14,  2.55,  0.48),
        (-3.10,  1.06,  2.72,  0.72),
        (+1.80,  1.06,  2.72,  0.74),
        (+3.20,  1.16,  2.52,  0.54),
        (+4.30,  1.34,  2.12,  0.22),
        (+4.75,  1.52,  1.86,  0.00),  # Watertight forward taper
    ]
    for sgn in (+1.0, -1.0):
        fl_sp = (sgn < 0)
        gp, gu = [], []
        for y, zb, zt, rw in spon_st:
            zc, rz = 0.5 * (zb + zt), 0.5 * (zt - zb)
            rp, ru = [], []
            for j in range(15):
                th = -0.5 * math.pi + math.pi * (j / 14.0)
                c, s = math.cos(th), math.sin(th)
                x = sgn * (1.88 + rw * (abs(c) ** 0.72))
                z = zc + math.copysign(rz * (abs(s) ** 0.78), s)
                rp.append(Vector((x, y, z)))
                u_s = max(0.0, min(1.0, (y - (-4.85)) / 9.60))
                v_s = max(0.0, min(1.0, (z - 1.06) / 1.66))
                ru.append(swatch_uv(0, u_s, v_s))
            gp.append(rp); gu.append(ru)
        b.add_smooth_grid(gp, gu, flip=fl_sp)
        # Flush Stylized California Bear Flag Decal on Outer Mid-Forward Sponson Cheek!
        bf_x = sgn * 2.632
        bf_u0, bf_u1 = (0.04, 0.96) if sgn > 0 else (0.96, 0.04)
        b.add_quad(
            (bf_x, +0.42, 1.72), (bf_x, +1.52, 1.72),
            (bf_x, +1.52, 2.34), (bf_x, +0.42, 2.34),
            swatch_uv(7, bf_u0, 0.06, half="top"), swatch_uv(7, bf_u1, 0.06, half="top"),
            swatch_uv(7, bf_u1, 0.94, half="top"), swatch_uv(7, bf_u0, 0.94, half="top"),
            flip=(sgn < 0),
        )
        # Forward circular retardant-loading / GPU cheek port on sponson nose
        b.add_tube((sgn * 2.15, 3.65, 1.58), (sgn * 2.38, 3.85, 1.54), 0.24, 0.20, segs=14, swatch=4)
        # Open vertical outer main-gear door alongside tandem wheels!
        b.add_box_swatch(sgn * 2.58, -1.10, 0.92, 0.06, 3.10, 0.95, swatch=0)

    # -------------------------------------------------------------------------
    # 4. HIGH-MOUNTED NACA 64A318 (5.59m root) -> 64A412 (2.54m tip) WING (Span 40.41m!)
    #    Flat center wingbox (x=-5.08..+5.08m), 2.50 deg positive dihedral outboard!
    #    ZERO external wing fuel tanks (exact CAL FIRE USCG-transfer C-130H config!)
    # -------------------------------------------------------------------------
    wing_st = [
        # (x_abs, y_le,  z_c,   chord, t_ratio)
        (0.00,   +4.15,  4.86,  5.59,  0.180),  # Centerline (NACA 64A318, 220 in!)
        (2.10,   +4.15,  4.86,  5.59,  0.180),  # Fuselage shoulder
        (5.08,   +4.12,  4.86,  5.35,  0.172),  # Inboard engine #2/#3 (dihedral break!)
        (7.55,   +3.98,  4.97,  4.82,  0.162),  # Mid-wing "CAL" / "FIRE" zone
        (10.05,  +3.84,  5.08,  4.32,  0.152),  # Outboard engine #1/#4
        (12.60,  +3.68,  5.19,  3.82,  0.142),  # Outboard red/black wrap band
        (16.20,  +3.46,  5.35,  3.16,  0.130),
        (19.65,  +3.24,  5.50,  2.54,  0.120),  # Tip chord 100 in (NACA 64A412!)
        (20.05,  +3.08,  5.52,  1.88,  0.095),  # Rounded Hercules wingtip
        (20.20,  +2.85,  5.52,  0.65,  0.055),
    ]
    n_ws = 12
    for is_port in (False, True):
        tp_g, tu_g, bp_g, bu_g = [], [], [], []
        for x_abs, y_le, zc, chord, tr in wing_st:
            prof = naca_64a_profile(t_ratio=tr, camber=0.022, n_side=n_ws)
            top2d = prof[:n_ws + 1]
            bot2d = [prof[0]] + list(reversed(prof[n_ws + 1:])) + [prof[n_ws]]
            x = -x_abs if is_port else +x_abs
            tp, tu, bp, bu = [], [], [], []
            for fc, zr in top2d:
                tp.append(Vector((x, y_le - fc * chord, zc + zr * chord)))
                tu.append(wing_uv(x, fc, is_top=True))
            for fc, zr in bot2d:
                bp.append(Vector((x, y_le - fc * chord, zc + zr * chord)))
                bu.append(wing_uv(x, fc, is_top=False))
            tp_g.append(tp); tu_g.append(tu)
            bp_g.append(bp); bu_g.append(bu)
        b.add_smooth_grid(tp_g, tu_g, flip=(not is_port))
        b.add_smooth_grid(bp_g, bu_g, flip=is_port)

    # -------------------------------------------------------------------------
    # 5. 4 x ALLISON T56-A-15 TURBOPROP NACELLES & HAMILTON STANDARD 54H60 PROPS
    #    (x = +/-5.08m inboard, +/-10.05m outboard; prop diameter 4.11m -> r = 2.055m!)
    # -------------------------------------------------------------------------
    engines = [
        (-10.05, 3.84, 4.92),  # Engine #1
        (-5.08,  4.12, 4.72),  # Engine #2
        (+5.08,  4.12, 4.72),  # Engine #3
        (+10.05, 3.84, 4.92),  # Engine #4
    ]
    for idx_e, (ex, ey_le, ez) in enumerate(engines):
        # Smooth 28-segment Allison T56 nacelle loft from pointed aft jetpipe to front spinner ring
        y0_n = ey_le - 5.20
        y1_n = ey_le + 3.65
        nac_st = [
            # (y_rel_to_le, z_bot_rel, z_top_rel, hw, p_exp)
            (-5.20, -0.05, +0.25, 0.16, 2.0),  # Pointed cantilevered exhaust jetpipe
            (-4.20, -0.22, +0.34, 0.34, 2.0),
            (-2.50, -0.46, +0.46, 0.56, 2.2),  # Over/under wing fairing
            (-0.40, -0.68, +0.58, 0.68, 2.4),  # Main engine bay
            (+1.50, -0.74, +0.62, 0.68, 2.4),
            (+2.65, -0.68, +0.56, 0.62, 2.3),  # Forward cowling
            (+3.25, -0.52, +0.44, 0.50, 2.1),  # Intake shoulder
            (+3.65, -0.34, +0.34, 0.34, 2.0),  # Spinner backplate ring
        ]
        gp, gu = [], []
        n_ns = 28
        for yr, zbr, ztr, hw, pe in nac_st:
            y = ey_le + yr
            zb, zt = ez + zbr, ez + ztr
            zc, rz = 0.5 * (zb + zt), 0.5 * (zt - zb)
            rp, ru = [], []
            for j in range(n_ns + 1):
                th = 2.0 * math.pi * (j / n_ns)
                c, s = math.cos(th), math.sin(th)
                e = 2.0 / pe
                rp.append(Vector((ex + math.copysign(hw * (abs(c) ** e), c),
                                  y, zc + math.copysign(rz * (abs(s) ** e), s))))
                ru.append(nacelle_uv(y, y0_n, y1_n, 0.5 + 0.5 * s))
            gp.append(rp); gu.append(ru)
        b.add_smooth_grid(gp, gu, flip=False)

        # Recessed Lower Oil-Cooler Chin Scoop (white fairing + dark intake throat!)
        b.add_tube((ex, ey_le + 1.05, ez - 0.72), (ex, ey_le + 2.95, ez - 0.68), 0.32, 0.28, segs=14, swatch=0, cap1=False)
        b.add_tube((ex, ey_le + 2.86, ez - 0.68), (ex, ey_le + 2.96, ez - 0.68), 0.22, 0.20, segs=12, swatch=4)
        # Main turbine intake duct directly under spinner hub
        b.add_tube((ex, ey_le + 3.20, ez - 0.32), (ex, ey_le + 3.60, ez - 0.32), 0.22, 0.20, segs=14, swatch=4)
        # Aft Stainless Exhaust Jetpipe Nozzle extending cleanly past trailing edge
        b.add_tube((ex, ey_le - 5.15, ez + 0.10), (ex, ey_le - 5.55, ez + 0.08), 0.20, 0.18, segs=14, swatch=5, half="top")

        # Satin-Black Conical/Bullet Spinner (y = y1_n .. y1_n + 0.85m, r = 0.34m)
        sp_y = [0.0, 0.18, 0.40, 0.62, 0.78, 0.86]
        sp_r = [0.34, 0.32, 0.26, 0.17, 0.07, 0.00]
        sp_p, sp_u = [], []
        for dy_s, rr_s in zip(sp_y, sp_r):
            rp, ru = [], []
            for j in range(21):
                th = 2.0 * math.pi * (j / 20.0)
                rp.append(Vector((ex + rr_s * math.cos(th), y1_n + dy_s, ez + rr_s * math.sin(th))))
                ru.append(swatch_uv(4, j / 20.0, dy_s / 0.86))
            sp_p.append(rp); sp_u.append(ru)
        b.add_smooth_grid(sp_p, sp_u, flip=False)

        # 4 Wide-Chord Hamilton Standard 54H60 Paddle Blades (Diameter 4.11m -> r = 2.055m!)
        # Light Silver-White outer blades + thick BLACK inner de-icer root cuffs + RED-WHITE-RED tips!
        for kb in range(4):
            ang = math.radians(22.0 + kb * 90.0 + idx_e * 17.0)
            ca, sa = math.cos(ang), math.sin(ang)
            ur = Vector((ca, 0.0, sa))
            ut = Vector((-sa, 0.0, ca))
            hub = Vector((ex, y1_n + 0.24, ez))
            b_st = [
                # (r,     chord, thick, pitch_deg)
                (0.24,   0.18,  0.085, 56.0),
                (0.62,   0.38,  0.062, 44.0),
                (1.15,   0.44,  0.042, 33.0),  # Wide iconic 54H60 paddle chord!
                (1.68,   0.42,  0.028, 25.0),
                (1.98,   0.36,  0.018, 21.0),
                (2.055,  0.22,  0.010, 19.0),  # Blunt squared-rounded 54H60 tip!
            ]
            bp_g, bu_g = [], []
            for rr, ch, thk, pdeg in b_st:
                pr = math.radians(pdeg)
                c_dir = ut * math.cos(pr) + Vector((0, 1, 0)) * math.sin(pr)
                n_dir = -ut * math.sin(pr) + Vector((0, 1, 0)) * math.cos(pr)
                v_frac = (rr - 0.24) / (2.055 - 0.24)  # 0=root (black cuff) -> 1=tip (R-W-R!)
                rp, ru = [], []
                for jj in range(9):
                    ab = 2.0 * math.pi * (jj / 8.0)
                    rp.append(hub + ur * rr + c_dir * (0.5 * ch * math.cos(ab)) + n_dir * (0.5 * thk * math.sin(ab)))
                    ru.append(swatch_uv(3, jj / 8.0, v_frac))
                bp_g.append(rp); bu_g.append(ru)
            b.add_smooth_grid(bp_g, bu_g, flip=True)

    # -------------------------------------------------------------------------
    # 6. TOWERING SWEPT C-130H VERTICAL TAIL (Top z = 11.66m!) + DORSAL FILLET
    #    NON-MIRRORED Starboard / Port "CAL FIRE / 122 / N462DF" liveries!
    # -------------------------------------------------------------------------
    vtail_st = [
        # (z,      y_le,    y_te,   half_t)
        (4.65,   -5.70,  -14.12,  0.34),  # Long Hercules dorsal fin fillet base!
        (5.10,   -7.20,  -14.14,  0.32),
        (5.65,   -8.65,  -14.12,  0.30),  # White "N462DF" lower fin band
        (6.40,   -9.40,  -14.08,  0.29),
        (7.60,  -10.05,  -13.98,  0.26),  # Red "122" mid-fin
        (8.90,  -10.75,  -13.86,  0.23),
        (10.25, -11.45,  -13.72,  0.19),  # Black "CAL FIRE" top cap
        (11.15, -11.95,  -13.56,  0.15),
        (11.50, -12.22,  -13.34,  0.10),  # Rounded Hercules fin crown!
        (11.66, -12.50,  -13.08,  0.02),  # Exact 11.66 m height!
    ]
    n_vt = 12
    for is_port in (False, True):
        gp, gu = [], []
        for z, y_le, y_te, ht in vtail_st:
            chord = y_le - y_te
            rp, ru = [], []
            for j in range(n_vt + 1):
                fc = 0.5 * (1.0 - math.cos(math.pi * j / n_vt))
                yt = 5.0 * (0.2969 * math.sqrt(max(fc, 0.0)) - 0.1260 * fc - 0.3516 * fc * fc + 0.2843 * fc**3 - 0.1036 * fc**4)
                x = (-ht if is_port else +ht) * (yt / 0.50)
                y = y_le - fc * chord
                rp.append(Vector((x, y, z)))
                ru.append(tail_uv(y, z, is_port=is_port))
            gp.append(rp); gu.append(ru)
        b.add_smooth_grid(gp, gu, flip=is_port)

    # -------------------------------------------------------------------------
    # 7. WIDE HERCULES HORIZONTAL STABILIZER (Span 16.05 m -> +/-8.03 m, z = 4.90 m, 0 deg dihedral)
    # -------------------------------------------------------------------------
    htail_st = [
        (0.00,  -10.45,  4.90,  3.85,  0.12),
        (0.95,  -10.55,  4.90,  3.75,  0.12),
        (4.20,  -11.35,  4.90,  2.92,  0.11),
        (7.55,  -12.18,  4.90,  2.05,  0.10),
        (7.95,  -12.35,  4.90,  1.52,  0.08),
        (8.03,  -12.55,  4.90,  0.55,  0.05),
    ]
    for is_port in (False, True):
        tp_g, tu_g, bp_g, bu_g = [], [], [], []
        for x_abs, y_le, zc, chord, tr in htail_st:
            prof = naca_64a_profile(t_ratio=tr, camber=0.0, n_side=8)
            top2d = prof[:9]
            bot2d = [prof[0]] + list(reversed(prof[9:])) + [prof[8]]
            x = -x_abs if is_port else +x_abs
            tp, tu, bp, bu = [], [], [], []
            for fc, zr in top2d:
                tp.append(Vector((x, y_le - fc * chord, zc + zr * chord)))
                tu.append(swatch_uv(0, fc, x_abs / 8.03))
            for fc, zr in bot2d:
                bp.append(Vector((x, y_le - fc * chord, zc + zr * chord)))
                bu.append(swatch_uv(0, fc, x_abs / 8.03))
            tp_g.append(tp); tu_g.append(tu)
            bp_g.append(bp); bu_g.append(bu)
        b.add_smooth_grid(tp_g, tu_g, flip=(not is_port))
        b.add_smooth_grid(bp_g, bu_g, flip=is_port)

    # -------------------------------------------------------------------------
    # 8. DETAILED HERCULES LANDING GEAR: DUAL NOSEWHEELS + TANDEM MAIN BOGIES + CHOCKS
    # -------------------------------------------------------------------------
    def add_detailed_tire(cx, cy, r_tire, w_tire, chock=False):
        zc = r_tire
        n_rad = 24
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
        b.add_smooth_grid(gp, gu, flip=True)
        r_hub = r_tire * 0.54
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
            cw = w_tire * 1.15
            b.add_box_swatch(cx, cy + r_tire * 0.90, 0.0, cw, 0.30, 0.22, swatch=7, half="bot")
            b.add_box_swatch(cx, cy - r_tire * 0.90, 0.0, cw, 0.30, 0.22, swatch=7, half="bot")

    # 8a. Dual Nose Gear (y = +9.95m, heavy oleo + drag strut + split open nose gear doors!)
    ny_g = 9.95
    b.add_tube((0.0, ny_g, 1.45), (0.0, ny_g, 0.68), 0.11, 0.10, segs=14, swatch=0)
    b.add_tube((0.0, ny_g, 0.72), (0.0, ny_g, 0.44), 0.08, 0.08, segs=14, swatch=5, half="bot")
    b.add_tube((0.0, ny_g + 0.65, 1.40), (0.0, ny_g, 0.75), 0.055, 0.055, segs=10, swatch=0)
    b.add_tube((-0.34, ny_g, 0.44), (+0.34, ny_g, 0.44), 0.06, 0.06, segs=12, swatch=5, half="bot")
    add_detailed_tire(-0.24, ny_g, r_tire=0.44, w_tire=0.26, chock=True)
    add_detailed_tire(+0.24, ny_g, r_tire=0.44, w_tire=0.26, chock=False)
    for sgn in (+1.0, -1.0):
        b.add_box_swatch(sgn * 0.56, ny_g + 0.20, 0.72, 0.05, 1.45, 0.65, swatch=0)

    # 8b. Heavy Tandem Main Landing Gear Bogies (x = +/-2.17m, fore y=-0.35m & aft y=-1.85m!)
    for sgn in (+1.0, -1.0):
        mx = sgn * 2.17
        for my_w, add_ch in [(-0.35, True), (-1.85, False)]:
            b.add_tube((mx, my_w, 1.75), (mx, my_w, 0.64), 0.11, 0.095, segs=14, swatch=0)
            b.add_tube((mx, my_w, 0.92), (mx, my_w, 0.64), 0.085, 0.085, segs=12, swatch=5, half="bot")
            add_detailed_tire(mx, my_w, r_tire=0.64, w_tire=0.40, chock=add_ch)

    # Red anti-collision beacon atop vertical tail fin
    b.lights_named.append(("obs_red_night", 0.0, -12.78, 11.76))
    return b


def setup_c130h_material(tex_tag):
    mat = bpy.data.materials.new(f"Mat_{tex_tag}_4K_PBR")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.30
        bsdf.inputs["Coat Roughness"].default_value = 0.09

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
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    col = bpy.data.collections.new("CAL_FIRE_C130H_HighRes")
    scene.collection.children.link(col)

    mat122 = setup_c130h_material("c130h_122")
    b122 = build_highres_c130h()
    nv, nt_ = b122.export_xp12_obj8(OBJ_DIR / "krnm_calfire_c130h_122.obj")
    obj122 = b122.to_blender_object(mat122, col)
    print(f"[OBJ8] krnm_calfire_c130h_122 (HighRes): {nv:,d} verts, {nt_:,d} tris -> objects/krnm_calfire_c130h_122.obj", flush=True)

    # Clean light-concrete ramp pad for studio inspection
    bpy.ops.mesh.primitive_plane_add(size=320.0, location=(0.0, 0.0, 0.0))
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

    # Cycles CPU + OIDN, AgX, Nishita Strength=0.22, exposure=-1.75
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

    world = bpy.data.worlds.new("C130H_World")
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
    sky.sun_rotation = math.radians(225.0)
    sky.air_density = 1.15
    sky.dust_density = 1.25
    wbg.inputs["Strength"].default_value = 0.22
    wnt.links.new(sky.outputs["Color"], wbg.inputs["Color"])
    wnt.links.new(wbg.outputs["Background"], wout.inputs["Surface"])

    bpy.ops.wm.save_as_mainfile(filepath=str(C130_BLEND))
    print(f"[Blend] Saved high-res C-130H study file -> {C130_BLEND}", flush=True)

    def snap(loc, tgt, lens_mm, fname, sun_rot=225.0):
        sky.sun_rotation = math.radians(sun_rot)
        cam.location = Vector(loc)
        cam.rotation_euler = (Vector(tgt) - cam.location).to_track_quat("-Z", "Y").to_euler()
        cam.data.lens = lens_mm
        cam.data.clip_end = 3000.0
        out = RENDER_DIR / fname
        scene.render.filepath = str(out)
        bpy.ops.render.render(write_still=True)
        print(f"[Cycles] Saved {out}", flush=True)

    # 5 Dedicated Studio Inspection Angles of CAL FIRE C-130H Tanker 122 (N462DF)
    # 1. Front-Starboard 3/4 Hero (matching real GarnetFire T-121 ramp photo!)
    snap((+22.0, +25.0, 5.2), (0.0, 1.5, 4.4), 40, "01_c130h_front_stbd_3q.png", sun_rot=225.0)
    # 2. Pure Port Side Orthographic Profile (verify nose, cockpit, 4 T56 nacelles, sponson, chevrons, tail!)
    snap((-42.0, -0.5, 5.2), (0.0, -0.5, 5.2), 54, "02_c130h_port_side_profile.png", sun_rot=125.0)
    # 3. Rear-Starboard 3/4 Hero (verify "CAL FIRE / 122 / N462DF" tail, swept chevrons, cargo ramp, Bear Flag sponson!)
    snap((+24.0, -26.5, 6.2), (0.0, -3.5, 5.0), 40, "03_c130h_rear_stbd_3q.png", sun_rot=245.0)
    # 4. High Dorsal Aft-Port 3/4 Overview (reads upper wing "CAL  122  FIRE" right-side-up left-to-right!)
    snap((-12.0, -25.0, 26.5), (0.0, 1.5, 4.5), 34, "04_c130h_upper_wing_livery.png", sun_rot=205.0)
    # 5. Low Underside / Nose-Cockpit-Prop Close-Up (verify windshields, 54H60 silver props, Bear Flag, underwing "CAL"!)
    snap((+14.0, +18.2, 1.6), (+2.8, +4.2, 3.7), 38, "05_c130h_nose_props_underwing.png", sun_rot=225.0)

    # Update combined KRNM_Ramona_With_CALFIRE_Fleet.blend with High-Res C-130H Tanker 122!
    bpy.ops.wm.open_mainfile(filepath=str(FLEET_BLEND))
    fleet_col = bpy.data.collections["KRNM_CALFIRE_Static_Fleet"]
    if "krnm_calfire_c130h_122" in bpy.data.objects:
        bpy.data.objects.remove(bpy.data.objects["krnm_calfire_c130h_122"], do_unlink=True)
    m122_2 = setup_c130h_material("c130h_122")
    LAT0, LON0 = 33.0391667, -116.9152500
    M_PER_LAT = 110906.0
    M_PER_LON = 111320.0 * math.cos(math.radians(LAT0))
    o = b122.to_blender_object(m122_2, fleet_col)
    o.location = ((-116.917500 - LON0) * M_PER_LON, (33.041550 - LAT0) * M_PER_LAT, 0.0)
    o.rotation_euler = (0.0, 0.0, math.radians(-150.0))
    bpy.ops.wm.save_as_mainfile(filepath=str(FLEET_BLEND))
    print(f"[Blend] Updated {FLEET_BLEND} with High-Res C-130H Tanker 122!", flush=True)


if __name__ == "__main__":
    main()
