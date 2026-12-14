"""
build_formula1.py — Procedural Photorealistic Ferrari SF-24 / SF-25 Formula 1 Car Builder

Builds a museum-grade, mechanically authentic modern ground-effect Formula 1 racing car
entirely from scratch using mathematical cross-section lofting, cambered NACA airfoils,
swept 3D Bezier curves, subdivision surfaces, and precision component placement.

Coordinate System (Car Local Space, parented to F1_Car_Root):
  +X : Forward (toward nose / front wing)
  -X : Rearward (toward rear wing / diffuser)
  +Y : Left (port side)
  -Y : Right (starboard side)
  +Z : Up (Z = 0.000 is the ground contact plane)

Key Real-World F1 Dimensions (Meters):
  Overall Length  : ~5.58 m  (X: -2.68 to +2.90)
  Overall Width   :  2.00 m  (Y: -1.00 to +1.00)
  Wheelbase       :  3.60 m  (Front axle X = +1.80, Rear axle X = -1.80)
  Tire Diameter   :  0.720 m (R = 0.360 m; axle height Z = 0.356 m w/ 4mm static deflection)
  Rim Diameter    :  18-inch (0.4572 m, R = 0.2286 m)
  Tire Widths     :  0.305 m front, 0.405 m rear
  Overall Height  :  ~1.07 m (airbox 0.965 m, T-cam 1.07 m)
"""

import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Euler


# ==============================================================================
# SHARED CAR CONSTANTS (IMPORTED BY ENGINE, ANIMATION & DYNAMICS MODULES)
# ==============================================================================

X_FRONT_AXLE = 1.800
X_REAR_AXLE = -1.800
Z_AXLE = 0.356
R_TIRE = 0.360
R_RIM = 0.2286
Y_FRONT_WHEEL = 0.840    # 305mm tire -> outer face at 0.9925 m
Y_REAR_WHEEL = 0.790     # 405mm tire -> outer face at 0.9925 m
W_FRONT_TIRE = 0.305
W_REAR_TIRE = 0.405


# ==============================================================================
# COLLECTION & OBJECT METADATA HELPERS
# ==============================================================================

def get_or_create_collection(name, parent_col=None):
    if name in bpy.data.collections:
        return bpy.data.collections[name]
    col = bpy.data.collections.new(name)
    if parent_col is None:
        bpy.context.scene.collection.children.link(col)
    else:
        parent_col.children.link(col)
    return col


def link_obj(obj, col, parent=None, mat=None, asm_group="chassis", asm_order=0.0,
             approach=(0.0, 0.0, 1.0), spin_turns=0.0, spin_axis='Z'):
    """Link object into collection, optionally parent, assign material & assembly metadata."""
    if obj.name not in col.objects:
        col.objects.link(obj)
    if parent is not None:
        obj.parent = parent
    if mat is not None:
        if obj.type == 'MESH':
            if len(obj.data.materials) == 0:
                obj.data.materials.append(mat)
            else:
                obj.data.materials[0] = mat
    obj['asm_group'] = asm_group
    obj['asm_order'] = float(asm_order)
    obj['asm_approach'] = list(approach)
    obj['asm_spin_turns'] = float(spin_turns)
    obj['asm_spin_axis'] = spin_axis
    return obj


def set_smooth(mesh_data):
    mesh_data.shade_smooth()


def add_subsurf(obj, levels=2, render_levels=2):
    mod = obj.modifiers.new("Subsurf", 'SUBSURF')
    mod.levels = levels
    mod.render_levels = render_levels
    mod.subdivision_type = 'CATMULL_CLARK'
    return mod


def add_bevel(obj, width=0.0025, segments=2, angle_limit=math.radians(32)):
    mod = obj.modifiers.new("Bevel", 'BEVEL')
    mod.width = width
    mod.segments = segments
    mod.limit_method = 'ANGLE'
    mod.angle_limit = angle_limit
    mod.harden_normals = False
    return mod


def add_solidify(obj, thickness=0.005, offset=0.0):
    mod = obj.modifiers.new("Solidify", 'SOLIDIFY')
    mod.thickness = thickness
    mod.offset = offset
    mod.use_even_offset = True
    return mod


# ==============================================================================
# PROCEDURAL GEOMETRY GENERATORS (LOFTING, AIRFOILS, SWEPT TUBES, FASTENERS)
# ==============================================================================

def superellipse_ring(n_pts, rx, rz, exp_y=2.0, exp_z=2.0, z_center=0.0, y_center=0.0,
                      bottom_flat=0.0, top_arch=0.0):
    """
    Generate a 2D (y, z) cross-section ring using a generalized superellipse.
    Allows sharp flat undersides (typical of F1 nose/chassis) and rounded sculpted crowns.
    """
    pts = []
    for i in range(n_pts):
        ang = 2.0 * math.pi * i / n_pts
        ca = math.cos(ang)
        sa = math.sin(ang)
        sy = math.copysign(abs(ca) ** (2.0 / exp_y), ca) * rx
        # Different exponent/flattening for lower half vs upper half
        ez = exp_z if sa >= 0 else (exp_z + bottom_flat * 3.0)
        sz = math.copysign(abs(sa) ** (2.0 / ez), sa) * rz
        if sa > 0 and top_arch != 0.0:
            sz += top_arch * (sa ** 2)
        pts.append((y_center + sy, z_center + sz))
    return pts


def create_lofted_mesh(name, rings, closed_ring=True, cap_start=True, cap_end=True,
                       crease_rings=None, smooth=True):
    """
    Create a clean all-quad lofted mesh from a list of 3D vertex rings.
    Each ring is a list of (x, y, z) tuples of identical length M.
    """
    bm = bmesh.new()
    n_rings = len(rings)
    m = len(rings[0])
    ring_verts = []
    for r in rings:
        ring_verts.append([bm.verts.new(v) for v in r])
    bm.verts.ensure_lookup_table()

    for i in range(n_rings - 1):
        r0 = ring_verts[i]
        r1 = ring_verts[i + 1]
        count = m if closed_ring else m - 1
        for j in range(count):
            jn = (j + 1) % m
            try:
                bm.faces.new((r0[j], r0[jn], r1[jn], r1[j]))
            except ValueError:
                pass

    if closed_ring and cap_start:
        # Fan cap around centroid for clean Subsurf poles
        c0 = sum((v.co for v in ring_verts[0]), Vector()) / m
        vc0 = bm.verts.new(c0)
        for j in range(m):
            jn = (j + 1) % m
            try:
                bm.faces.new((ring_verts[0][jn], ring_verts[0][j], vc0))
            except ValueError:
                pass

    if closed_ring and cap_end:
        c1 = sum((v.co for v in ring_verts[-1]), Vector()) / m
        vc1 = bm.verts.new(c1)
        for j in range(m):
            jn = (j + 1) % m
            try:
                bm.faces.new((ring_verts[-1][j], ring_verts[-1][jn], vc1))
            except ValueError:
                pass

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if smooth:
        set_smooth(me)
    obj = bpy.data.objects.new(name, me)
    return obj


def naca_airfoil_2d(chord, thickness_ratio=0.12, camber=0.06, camber_pos=0.4,
                    aoa_deg=0.0, n_pts=24, inverted=True):
    """
    Generate realistic cambered NACA 4-digit airfoil cross-section in (dx, dz) local coordinates.
    Leading edge at dx = 0, trailing edge at dx = -chord (pointing rearward in -X!).
    For F1 downforce wings, inverted=True creates downward-cambered high-downforce profiles!
    """
    half = n_pts // 2
    # Cosine spacing for crisp leading edge & trailing edge resolution
    betas = [math.pi * i / half for i in range(half + 1)]
    xs = [0.5 * (1.0 - math.cos(b)) for b in betas]  # 0 (LE) -> 1 (TE)

    upper = []
    lower = []
    m_c = camber
    p = max(0.05, min(0.95, camber_pos))
    t = thickness_ratio

    for xc in xs:
        # Thickness distribution (slightly thickened TE for real manufacturable carbon wing)
        yt = 5.0 * t * (0.2969 * math.sqrt(max(xc, 1e-6)) - 0.1260 * xc
                        - 0.3516 * xc**2 + 0.2843 * xc**3 - 0.095 * xc**4)
        if xc < p:
            yc = (m_c / (p * p)) * (2.0 * p * xc - xc * xc)
            dyc = (2.0 * m_c / (p * p)) * (p - xc)
        else:
            yc = (m_c / ((1.0 - p) ** 2)) * ((1.0 - 2.0 * p) + 2.0 * p * xc - xc * xc)
            dyc = (2.0 * m_c / ((1.0 - p) ** 2)) * (p - xc)
        theta = math.atan(dyc)
        if inverted:
            yc = -yc
            theta = -theta
        xu = xc - yt * math.sin(theta)
        zu = yc + yt * math.cos(theta)
        xl = xc + yt * math.sin(theta)
        zl = yc - yt * math.cos(theta)
        upper.append((xu * chord, zu * chord))
        lower.append((xl * chord, zl * chord))

    # Build closed ring: LE -> upper -> TE -> lower -> back to LE (exclude duplicate LE/TE)
    pts = upper + list(reversed(lower[1:-1]))
    aoa = math.radians(aoa_deg)
    ca, sa = math.cos(aoa), math.sin(aoa)
    out = []
    for x_local, z_local in pts:
        # Point LE at +X, TE toward -X; positive aoa_deg pitches TE UP (F1 downforce!)
        rx = -(x_local * ca - z_local * sa)
        rz = x_local * sa + z_local * ca
        out.append((rx, rz))
    return out


def create_wing_element(name, span_stations, n_profile=26, cap_ends=True):
    """
    Loft a 3D aerodynamic wing element across span stations.
    Each station dict: {y, x_le, z_le, chord, thickness, camber, aoa_deg, inverted}
    """
    rings = []
    for st in span_stations:
        prof = naca_airfoil_2d(
            chord=st['chord'],
            thickness_ratio=st.get('thickness', 0.11),
            camber=st.get('camber', 0.07),
            aoa_deg=st.get('aoa_deg', 8.0),
            n_pts=n_profile,
            inverted=st.get('inverted', True),
        )
        y = st['y']
        x0 = st['x_le']
        z0 = st['z_le']
        rings.append([(x0 + dx, y, z0 + dz) for dx, dz in prof])
    return create_lofted_mesh(name, rings, closed_ring=True, cap_start=cap_ends, cap_end=cap_ends, smooth=True)


def create_aero_strut(name, p1, p2, chord=0.052, thickness=0.015, n_prof=14):
    """
    Create a genuine aerodynamic carbon-fiber suspension arm / pushrod / strut
    connecting exact 3D endpoints p1 -> p2 with an elliptical airfoil cross-section
    aligned to the horizontal airflow (+X).
    """
    v1 = Vector(p1)
    v2 = Vector(p2)
    axis = v2 - v1
    length = axis.length
    if length < 1e-5:
        length = 1e-5
    t_dir = axis.normalized()

    # Align airfoil chord along horizontal forward flow (+X projected orthogonal to strut axis)
    flow = Vector((1.0, 0.0, 0.0))
    chord_dir = flow - t_dir * flow.dot(t_dir)
    if chord_dir.length < 1e-4:
        chord_dir = Vector((0.0, 1.0, 0.0))
    chord_dir.normalize()
    thick_dir = t_dir.cross(chord_dir).normalized()

    # Taper slightly right at the metallic clevis ends (first/last 6% of length)
    t_fracs = [0.0, 0.06, 0.25, 0.50, 0.75, 0.94, 1.0]
    scales = [0.45, 0.92, 1.0, 1.0, 1.0, 0.92, 0.45]

    rings = []
    for frac, sc in zip(t_fracs, scales):
        center = v1.lerp(v2, frac)
        ring = []
        for k in range(n_prof):
            ang = 2.0 * math.pi * k / n_prof
            # Teardrop/elliptical streamlined section
            cx = 0.5 * chord * sc * math.cos(ang)
            cz = 0.5 * thickness * sc * math.sin(ang) * (1.0 + 0.18 * math.cos(ang))
            pt = center + chord_dir * cx + thick_dir * cz
            ring.append((pt.x, pt.y, pt.z))
        rings.append(ring)

    return create_lofted_mesh(name, rings, closed_ring=True, cap_start=True, cap_end=True, smooth=True)


def create_swept_tube(name, points, radii, n_seg=16, cap_ends=True, oval_ratio=1.0):
    """
    Sweep a smooth circular or elliptical tube along a 3D polyline `points`.
    Uses Parallel Transport (Bishop frame) to avoid twisting artifacts!
    """
    pts = [Vector(p) for p in points]
    n = len(pts)
    if isinstance(radii, (int, float)):
        rads = [float(radii)] * n
    elif len(radii) != n:
        src = list(radii)
        m_r = len(src)
        rads = []
        for i in range(n):
            u = (i / max(1, n - 1)) * (m_r - 1)
            k0 = min(m_r - 1, int(u))
            k1 = min(m_r - 1, k0 + 1)
            f = u - k0
            rads.append(src[k0] * (1.0 - f) + src[k1] * f)
    else:
        rads = list(radii)

    tangents = []
    for i in range(n):
        if i == 0:
            t = (pts[1] - pts[0]).normalized()
        elif i == n - 1:
            t = (pts[-1] - pts[-2]).normalized()
        else:
            t = (pts[i + 1] - pts[i - 1]).normalized()
        tangents.append(t)

    # Initial frame
    up_ref = Vector((0.0, 0.0, 1.0))
    if abs(tangents[0].dot(up_ref)) > 0.92:
        up_ref = Vector((1.0, 0.0, 0.0))
    normal = tangents[0].cross(up_ref).normalized()
    binormal = tangents[0].cross(normal).normalized()

    rings = []
    for i in range(n):
        if i > 0:
            # Parallel transport rotation from tangents[i-1] to tangents[i]
            rot_q = tangents[i - 1].rotation_difference(tangents[i])
            normal = (rot_q @ normal).normalized()
            binormal = tangents[i].cross(normal).normalized()
        r = rads[i]
        ring = []
        for k in range(n_seg):
            ang = 2.0 * math.pi * k / n_seg
            v = pts[i] + normal * (r * math.cos(ang)) + binormal * (r * oval_ratio * math.sin(ang))
            ring.append((v.x, v.y, v.z))
        rings.append(ring)

    return create_lofted_mesh(name, rings, closed_ring=True, cap_start=cap_ends, cap_end=cap_ends, smooth=True)


def eval_catmull_rom(ctrl_pts, samples_per_seg=8):
    """Evaluate smooth Catmull-Rom 3D spline through control points."""
    pts = [Vector(p) for p in ctrl_pts]
    if len(pts) < 2:
        return pts
    ext = [pts[0] + (pts[0] - pts[1])] + pts + [pts[-1] + (pts[-1] - pts[-2])]
    out = []
    for i in range(1, len(ext) - 2):
        p0, p1, p2, p3 = ext[i - 1], ext[i], ext[i + 1], ext[i + 2]
        n_s = samples_per_seg if i < len(ext) - 3 else samples_per_seg + 1
        for j in range(n_s):
            t = j / float(samples_per_seg)
            t2 = t * t
            t3 = t2 * t
            v = 0.5 * (
                (2.0 * p1) +
                (-p0 + p2) * t +
                (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2 +
                (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
            )
            out.append(v)
    return out


def create_revolved_mesh(name, profile_rz, n_seg=64, axis='Y', center=(0.0, 0.0, 0.0),
                         uv_sidewall=False, max_r=0.360):
    """
    Revolve a 2D profile [(axis_coord, radius), ...] around axis ('X', 'Y', or 'Z').
    If uv_sidewall=True (for tires!), generates clean polar UVs mapped to the sidewall decal image!
    """
    bm = bmesh.new()
    m = len(profile_rz)
    cx, cy, cz = center
    rings = []
    for s in range(n_seg):
        ang = 2.0 * math.pi * s / n_seg
        ca, sa = math.cos(ang), math.sin(ang)
        ring = []
        for a_coord, rad in profile_rz:
            if axis == 'Y':
                x = cx + rad * ca
                y = cy + a_coord
                z = cz + rad * sa
            elif axis == 'X':
                x = cx + a_coord
                y = cy + rad * ca
                z = cz + rad * sa
            else:
                x = cx + rad * ca
                y = cy + rad * sa
                z = cz + a_coord
            ring.append(bm.verts.new((x, y, z)))
        rings.append(ring)

    bm.verts.ensure_lookup_table()
    uv_layer = bm.loops.layers.uv.new("UVMap") if uv_sidewall else None

    for s in range(n_seg):
        sn = (s + 1) % n_seg
        for j in range(m - 1):
            try:
                f = bm.faces.new((rings[s][j], rings[sn][j], rings[sn][j + 1], rings[s][j + 1]))
                if uv_sidewall:
                    # Apply polar sidewall UV cleanly across BOTH outer & inner sidewalls (r < 0.348)
                    # while keeping the slick contact crown at UV (0.01, 0.01) -> pure vulcanized tread rubber!
                    a0, r0 = profile_rz[j]
                    a1, r1 = profile_rz[j + 1]
                    r_mid = 0.5 * (r0 + r1)
                    is_sidewall = (r_mid < max_r - 0.012) and (r_mid > 0.220) and (abs(a0) > 0.08)
                    for loop in f.loops:
                        if is_sidewall:
                            vco = loop.vert.co
                            dx = (vco.x - cx) / (2.0 * max_r)
                            dz = (vco.z - cz) / (2.0 * max_r)
                            u = 0.5 + (dx if a0 > 0 else -dx)
                            v = 0.5 + dz
                            loop[uv_layer].uv = (u, v)
                        else:
                            loop[uv_layer].uv = (0.01, 0.01)
            except ValueError:
                pass

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    set_smooth(me)
    return bpy.data.objects.new(name, me)


def build_shared_bolt_mesh(name="Mesh_Shared_Hex_Bolt", radius=0.0055, head_h=0.0045, shank_len=0.014):
    """Reusable high-detail socket-head titanium motorsport bolt with washer flange."""
    if name in bpy.data.meshes:
        return bpy.data.meshes[name]
    bm = bmesh.new()
    # Washer flange
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=16,
                          radius1=radius * 1.45, radius2=radius * 1.40, depth=head_h * 0.35,
                          matrix=Matrix.Translation((0, 0, head_h * 0.175)))
    # Hex/flanged socket head
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=6,
                          radius1=radius * 1.10, radius2=radius * 1.05, depth=head_h,
                          matrix=Matrix.Translation((0, 0, head_h * 0.72)))
    # Threaded shank
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=12,
                          radius1=radius * 0.62, radius2=radius * 0.58, depth=shank_len,
                          matrix=Matrix.Translation((0, 0, -shank_len * 0.5)))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    set_smooth(me)
    return me


def build_shared_rod_end_mesh(name="Mesh_Shared_Rod_End", radius=0.015):
    """Reusable machined titanium spherical bearing rod-end joint for suspension pickups."""
    if name in bpy.data.meshes:
        return bpy.data.meshes[name]
    bm = bmesh.new()
    # Outer spherical housing ring
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=16,
                          radius1=radius, radius2=radius, depth=radius * 0.9,
                          matrix=Matrix.Rotation(math.pi * 0.5, 4, 'X'))
    # Inner steel bearing ball / bushing
    bmesh.ops.create_uvsphere(bm, u_segments=14, v_segments=10, radius=radius * 0.72)
    # Clevis pin passing through
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=12,
                          radius1=radius * 0.32, radius2=radius * 0.32, depth=radius * 2.2,
                          matrix=Matrix.Rotation(math.pi * 0.5, 4, 'X'))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    set_smooth(me)
    return me


def create_box_beveled(name, size, center=(0, 0, 0), rot=(0, 0, 0), bevel_w=0.003):
    bm = bmesh.new()
    sx, sy, sz = size
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Diagonal((sx, sy, sz, 1.0)))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    set_smooth(me)
    obj = bpy.data.objects.new(name, me)
    obj.location = center
    obj.rotation_euler = rot
    if bevel_w > 0:
        add_bevel(obj, width=bevel_w, segments=2)
    return obj


def create_cylinder(name, radius, depth, center=(0, 0, 0), rot=(0, 0, 0), segs=24, bevel_w=0.0):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs,
                          radius1=radius, radius2=radius, depth=depth)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    set_smooth(me)
    obj = bpy.data.objects.new(name, me)
    obj.location = center
    obj.rotation_euler = rot
    if bevel_w > 0:
        add_bevel(obj, width=bevel_w, segments=2)
    return obj


# ==============================================================================
# SECTION A: CARBON-FIBER MONOCOQUE CHASSIS & STRUCTURAL COMPONENTS
# ==============================================================================

def build_chassis_structure(root, cols, mats):
    """
    Build the carbon-fiber monocoque tub, bulkheads, Venturi ground-effect floor,
    diffuser, side-impact structures, crash structures, roll hoop core, seat,
    harness, pedals, brackets, and structural titanium fasteners.
    """
    col = cols['chassis']
    objs = []

    # 1. Carbon-Fiber Monocoque Survival Cell Tub (X = -0.36 to +1.36)
    # Sculpted open-top tub behind cockpit opening, closed nose-root forward
    # Build two precision sections: Forward closed monocoque (X: 0.64 -> 1.38) & Cockpit tub shell (-0.36 -> 0.68)
    fwd_stations = [
        # (x, half_w, z_bot, z_top, exp_y, exp_z)
        (1.42, 0.185, 0.105, 0.495, 2.6, 2.4),
        (1.26, 0.215, 0.088, 0.530, 2.7, 2.5),
        (1.08, 0.242, 0.072, 0.562, 2.8, 2.6),
        (0.90, 0.262, 0.062, 0.585, 2.8, 2.6),
        (0.70, 0.272, 0.056, 0.592, 2.8, 2.6),
    ]
    n_ring = 28
    fwd_rings = []
    for x, hw, zb, zt, ey, ez in fwd_stations:
        zc = 0.5 * (zb + zt)
        rz = 0.5 * (zt - zb)
        r2d = superellipse_ring(n_ring, hw, rz, exp_y=ey, exp_z=ez, z_center=zc, bottom_flat=1.6)
        fwd_rings.append([(x, y, z) for y, z in r2d])
    mono_fwd = create_lofted_mesh("Chassis_Monocoque_Forward", fwd_rings, closed_ring=True, cap_start=True, cap_end=True)
    add_subsurf(mono_fwd, 1, 2)
    link_obj(mono_fwd, col, root, mats['carbon_gloss'], "chassis", 0.02, (0, 0, 1.4))
    objs.append(mono_fwd)

    # Cockpit Monocoque U-Shell (open top for driver cockpit, thick carbon coaming rim!)
    # Loft a thick U-shaped wall cross-section from X = -0.36 to X = +0.72
    u_stations = [
        # (x, outer_hw, inner_hw, z_bot, z_rim)
        (-0.36, 0.268, 0.210, 0.055, 0.645),
        (-0.18, 0.276, 0.220, 0.054, 0.655),
        (0.02,  0.280, 0.228, 0.054, 0.620),
        (0.24,  0.280, 0.228, 0.054, 0.595),
        (0.46,  0.278, 0.222, 0.055, 0.588),
        (0.66,  0.274, 0.208, 0.056, 0.590),
        (0.72,  0.272, 0.195, 0.056, 0.592),
    ]
    u_rings = []
    for x, ohw, ihw, zb, zr in u_stations:
        # Build closed U-section cross-section loop (outer left -> bottom -> outer right -> rim right -> inner right -> floor -> inner left -> rim left)
        zi = zb + 0.038
        pts2d = [
            (-ohw, zr - 0.01),
            (-ohw * 1.02, 0.5 * (zb + zr)),
            (-ohw * 0.94, zb + 0.05),
            (-ohw * 0.72, zb),
            (0.0, zb),
            (ohw * 0.72, zb),
            (ohw * 0.94, zb + 0.05),
            (ohw * 1.02, 0.5 * (zb + zr)),
            (ohw, zr - 0.01),
            (0.5 * (ohw + ihw), zr + 0.012),
            (ihw, zr - 0.008),
            (ihw * 0.98, 0.5 * (zi + zr)),
            (ihw * 0.85, zi + 0.03),
            (0.0, zi),
            (-ihw * 0.85, zi + 0.03),
            (-ihw * 0.98, 0.5 * (zi + zr)),
            (-ihw, zr - 0.008),
            (-0.5 * (ohw + ihw), zr + 0.012),
        ]
        u_rings.append([(x, y, z) for y, z in pts2d])
    mono_tub = create_lofted_mesh("Chassis_Monocoque_Cockpit_Tub", u_rings, closed_ring=True, cap_start=True, cap_end=True)
    add_subsurf(mono_tub, 1, 2)
    link_obj(mono_tub, col, root, mats['carbon_gloss'], "chassis", 0.00, (0, 0, 1.8))
    objs.append(mono_tub)

    # 2. Structural Front Bulkhead & Rear Engine-Mount Bulkhead (CNC Billet Titanium / Carbon)
    front_bh = create_box_beveled("Chassis_Front_Bulkhead", (0.042, 0.34, 0.35), (1.42, 0.0, 0.295), bevel_w=0.005)
    link_obj(front_bh, col, root, mats['titanium'], "chassis", 0.08, (2.2, 0, 0.4))
    objs.append(front_bh)

    rear_bh = create_box_beveled("Chassis_Rear_Bulkhead", (0.055, 0.49, 0.56), (-0.38, 0.0, 0.34), bevel_w=0.006)
    link_obj(rear_bh, col, root, mats['carbon_matte'], "chassis", 0.10, (-2.0, 0, 0.4))
    objs.append(rear_bh)

    # Fuel cell kevlar/carbon containment tank behind seat (X = -0.35 to -0.06)
    fuel_cell = create_box_beveled("Chassis_Fuel_Cell_Bay", (0.28, 0.41, 0.44), (-0.21, 0.0, 0.31), bevel_w=0.018)
    link_obj(fuel_cell, col, root, mats['carbon_matte'], "chassis", 0.12, (0, 0, 1.5))
    objs.append(fuel_cell)

    # Roll Hoop Structural Carbon Blade & Airbox Core (tucked cleanly inside sleek SF-24 airbox!)
    rh_rings = [
        [(-0.16, -0.15, 0.64), (-0.16, 0.15, 0.64), (-0.42, 0.13, 0.64), (-0.42, -0.13, 0.64)],
        [(-0.19, -0.11, 0.78), (-0.19, 0.11, 0.78), (-0.44, 0.09, 0.78), (-0.44, -0.09, 0.78)],
        [(-0.23, -0.052, 0.90), (-0.23, 0.052, 0.90), (-0.42, 0.048, 0.90), (-0.42, -0.048, 0.90)],
    ]
    roll_hoop = create_lofted_mesh("Chassis_Roll_Hoop_Structure", rh_rings, closed_ring=True, cap_start=True, cap_end=True)
    add_subsurf(roll_hoop, 1, 2)
    link_obj(roll_hoop, col, root, mats['carbon_gloss'], "chassis", 0.15, (0, 0, 1.8))
    objs.append(roll_hoop)

    # Internal structural ribs along cockpit / bulkhead (6 ribs)
    for idx, rx in enumerate([1.28, 1.10, 0.92, 0.74, -0.04, -0.30]):
        rib = create_box_beveled(f"Chassis_Internal_Rib_{idx+1:02d}", (0.018, 0.36, 0.045), (rx, 0.0, 0.092), bevel_w=0.002)
        link_obj(rib, col, root, mats['titanium'], "chassis", 0.16 + idx * 0.015, (0, 0, 1.2))
        objs.append(rib)

    # 3. Front Crash Structure Core (carbon honeycomb spar inside nose cone)
    crash_rings = []
    for x, hw, zb, zt in [
        (1.44, 0.145, 0.135, 0.445),
        (1.85, 0.115, 0.148, 0.365),
        (2.28, 0.082, 0.138, 0.258),
        (2.64, 0.056, 0.118, 0.172),
    ]:
        zc = 0.5 * (zb + zt)
        rz = 0.5 * (zt - zb)
        r2d = superellipse_ring(16, hw, rz, exp_y=2.4, exp_z=2.4, z_center=zc)
        crash_rings.append([(x, y, z) for y, z in r2d])
    front_crash = create_lofted_mesh("Chassis_Front_Crash_Structure", crash_rings, closed_ring=True, cap_start=True, cap_end=True)
    link_obj(front_crash, col, root, mats['carbon_matte'], "chassis", 0.20, (2.5, 0, 0.2))
    objs.append(front_crash)

    # 4. Side Impact Protection Structures (SIS Carbon Spars — tucked cleanly inside deep undercut!)
    for side, sgn in [('L', 1.0), ('R', -1.0)]:
        sis_up = create_aero_strut(f"Chassis_SIS_Upper_{side}",
                                   (0.38, sgn * 0.26, 0.43), (0.24, sgn * 0.64, 0.42),
                                   chord=0.062, thickness=0.028)
        link_obj(sis_up, col, root, mats['carbon_matte'], "chassis", 0.24, (0, sgn * 2.0, 0.2))
        objs.append(sis_up)

        sis_lo = create_aero_strut(f"Chassis_SIS_Lower_{side}",
                                   (0.30, sgn * 0.26, 0.15), (0.18, sgn * 0.42, 0.14),
                                   chord=0.056, thickness=0.024)
        link_obj(sis_lo, col, root, mats['carbon_matte'], "chassis", 0.26, (0, sgn * 2.0, -0.1))
        objs.append(sis_lo)

    # 5. Ground-Effect Underfloor, Venturi Tunnels, Plank & Edge Wings
    # Main sculpted floor pan (X = -2.18 to +1.02, Y = -0.80 to +0.80)
    floor_stations = [
        # (x, half_w, z_center, z_edge, tunnel_arch_z)
        (1.04, 0.18, 0.036, 0.042, 0.00),  # T-tray front bib
        (0.86, 0.76, 0.038, 0.056, 0.08),  # Venturi inlet leading arch
        (0.55, 0.795, 0.036, 0.048, 0.10), # Venturi throat
        (0.00, 0.795, 0.034, 0.045, 0.08), # Mid floor
        (-0.70, 0.790, 0.034, 0.045, 0.06),# Rear floor
        (-1.28, 0.740, 0.036, 0.050, 0.05),# Pre-rear-tire cutout taper
        (-1.48, 0.530, 0.038, 0.054, 0.04),# Narrowing between rear tires
        (-2.15, 0.515, 0.042, 0.060, 0.04),# Floor rear edge at diffuser
    ]
    n_y = 24
    fl_rings = []
    for x, hw, zc, ze, arch in floor_stations:
        ring = []
        # Top surface left -> right, then bottom surface right -> left (gives real thickness!)
        thick = 0.014
        ys = [-hw + 2.0 * hw * k / (n_y - 1) for k in range(n_y)]
        for y in ys:
            u = abs(y) / max(hw, 0.01)
            # Subtle Venturi tunnel crown bulge between u=0.35 and u=0.82
            tunnel = arch * math.sin(max(0.0, min(1.0, (u - 0.28) / 0.62)) * math.pi) if hw > 0.4 else 0.0
            z = zc + (ze - zc) * (u ** 2) + tunnel
            ring.append((x, y, z + thick))
        for y in reversed(ys):
            u = abs(y) / max(hw, 0.01)
            tunnel = arch * math.sin(max(0.0, min(1.0, (u - 0.28) / 0.62)) * math.pi) if hw > 0.4 else 0.0
            z = zc + (ze - zc) * (u ** 2) + tunnel
            ring.append((x, y, z))
        fl_rings.append(ring)
    floor_main = create_lofted_mesh("Chassis_Underfloor_Main", fl_rings, closed_ring=True, cap_start=True, cap_end=True)
    add_subsurf(floor_main, 1, 2)
    link_obj(floor_main, col, root, mats['carbon_matte'], "chassis", 0.30, (0, 0, -1.6))
    objs.append(floor_main)

    # Central FIA Reference Plank & Titanium Skid Block (Z = 0.026)
    plank = create_box_beveled("Chassis_Reference_Plank", (3.00, 0.30, 0.012), (-0.52, 0.0, 0.028), bevel_w=0.002)
    link_obj(plank, col, root, mats['dark_anodized'], "chassis", 0.32, (0, 0, -1.8))
    objs.append(plank)

    # 8 Curved Venturi Floor Fences (4 sleek strakes per side tucked sharply under sidepod undercut!)
    for side, sgn in [('L', 1.0), ('R', -1.0)]:
        for f_idx, y_in in enumerate([0.33, 0.46, 0.59, 0.72]):
            y_out = y_in + 0.038 * (f_idx + 1) * 0.35
            fence_rings = []
            for frac in [0.0, 0.33, 0.67, 1.0]:
                fx = 0.84 - frac * 0.44
                fy = sgn * (y_in + (y_out - y_in) * (frac ** 1.4))
                # Sleek tapered height: low leading lip rising slightly then tucking under floor!
                h = (0.072 + 0.014 * f_idx) * (1.0 - 0.35 * frac)
                zb = 0.038
                fence_rings.append([
                    (fx, fy - 0.003, zb),
                    (fx, fy + 0.003, zb),
                    (fx, fy + 0.0025, zb + h),
                    (fx, fy - 0.0025, zb + h),
                ])
            fence = create_lofted_mesh(f"Chassis_Venturi_Fence_{side}_{f_idx+1}", fence_rings,
                                       closed_ring=True, cap_start=True, cap_end=True)
            link_obj(fence, col, root, mats['carbon_gloss'], "chassis", 0.35 + f_idx * 0.015,
                     (0.4, sgn * 1.4, -0.5))
            objs.append(fence)

        # Sculpted Floor Edge Wing (curled outer aero blade along Y = +-0.805)
        ew_rings = []
        for fx, dz, tilt in [
            (0.54, 0.02, 0.02), (0.15, 0.045, 0.035), (-0.30, 0.052, 0.038),
            (-0.85, 0.048, 0.032), (-1.22, 0.028, 0.018)
        ]:
            yy = sgn * 0.802
            ew_rings.append([
                (fx, yy - sgn * 0.042, 0.046),
                (fx, yy + sgn * 0.008, 0.046 + dz),
                (fx, yy + sgn * 0.008, 0.056 + dz),
                (fx, yy - sgn * 0.042, 0.056),
            ])
        ew = create_lofted_mesh(f"Chassis_Floor_Edge_Wing_{side}", ew_rings, closed_ring=True, cap_start=True, cap_end=True)
        add_subsurf(ew, 1, 2)
        link_obj(ew, col, root, mats['carbon_gloss'], "chassis", 0.42, (0, sgn * 2.0, -0.4))
        objs.append(ew)

        # Sleek Matte-Carbon Floor Edge Micro-Stay Rod (tucked tightly near rear floor edge!)
        for st_idx, sx in enumerate([-0.96, -1.16]):
            stay = create_aero_strut(f"Chassis_Floor_Stay_{side}_{st_idx+1}",
                                     (sx, sgn * 0.72, 0.058), (sx - 0.06, sgn * 0.48, 0.175),
                                     chord=0.008, thickness=0.005, n_prof=8)
            link_obj(stay, col, root, mats['dark_anodized'], "chassis", 0.46, (0, sgn * 1.5, 0.5))
            objs.append(stay)

    # 6. Rear Crash Structure (Attenuator) & FIA Rear Safety Rain Light
    rcs_rings = [
        [(-1.90, -0.078, 0.19), (-1.90, 0.078, 0.19), (-1.90, 0.068, 0.34), (-1.90, -0.068, 0.34)],
        [(-2.14, -0.062, 0.20), (-2.14, 0.062, 0.20), (-2.14, 0.054, 0.32), (-2.14, -0.054, 0.32)],
        [(-2.35, -0.044, 0.21), (-2.35, 0.044, 0.21), (-2.35, 0.040, 0.305), (-2.35, -0.040, 0.305)],
    ]
    rcs = create_lofted_mesh("Chassis_Rear_Crash_Structure", rcs_rings, closed_ring=True, cap_start=True, cap_end=True)
    add_bevel(rcs, 0.005, 2)
    link_obj(rcs, col, root, mats['carbon_gloss'], "chassis", 0.50, (-2.2, 0, 0.1))
    objs.append(rcs)

    rain_bezel = create_box_beveled("Chassis_FIA_RainLight_Housing", (0.022, 0.064, 0.088), (-2.355, 0.0, 0.258), bevel_w=0.003)
    link_obj(rain_bezel, col, root, mats['dark_anodized'], "chassis", 0.53, (-2.4, 0, 0))
    objs.append(rain_bezel)

    rain_lens = create_box_beveled("Chassis_FIA_RainLight_LED", (0.008, 0.046, 0.072), (-2.366, 0.0, 0.258), bevel_w=0.001)
    link_obj(rain_lens, col, root, mats['rear_rain_light'], "chassis", 0.55, (-2.5, 0, 0))
    objs.append(rain_lens)

    # 7. Molded Carbon Driver Seat, Headrest Padding, Pedals & 6-Point Harness
    seat_pts = [
        (-0.02, 0.56), (0.04, 0.42), (0.12, 0.24), (0.20, 0.12),
        (0.34, 0.095), (0.52, 0.12), (0.66, 0.17)
    ]
    seat_rings = []
    for sx, sz in seat_pts:
        hw = 0.185 if sx < 0.45 else 0.155
        seat_rings.append([
            (sx, -hw, sz + 0.095), (sx, -hw * 0.72, sz + 0.015), (sx, 0.0, sz),
            (sx, hw * 0.72, sz + 0.015), (sx, hw, sz + 0.095),
            (sx, hw - 0.012, sz + 0.095), (sx, hw * 0.68, sz + 0.026), (sx, 0.0, sz + 0.014),
            (sx, -hw * 0.68, sz + 0.026), (sx, -hw + 0.012, sz + 0.095),
        ])
    seat = create_lofted_mesh("Chassis_Driver_Seat", seat_rings, closed_ring=True, cap_start=True, cap_end=True)
    add_subsurf(seat, 1, 2)
    link_obj(seat, col, root, mats['carbon_gloss'], "chassis", 0.58, (0, 0, 1.8))
    objs.append(seat)

    # Alcantara Cockpit Headrest Collar (left, right, rear surround)
    hr_pts = eval_catmull_rom([
        (0.26, 0.215, 0.575), (0.04, 0.218, 0.595), (-0.07, 0.155, 0.625),
        (-0.10, 0.0, 0.635),
        (-0.07, -0.155, 0.625), (0.04, -0.218, 0.595), (0.26, -0.215, 0.575)
    ], 5)
    headrest = create_swept_tube("Chassis_Cockpit_Headrest_Padding", hr_pts, 0.032, n_seg=14, oval_ratio=0.72)
    link_obj(headrest, col, root, mats['alcantara'], "chassis", 0.62, (0, 0, 1.5))
    objs.append(headrest)

    # 6-Point Racing Harness (2 shoulder belts, 2 lap belts, 2 crotch belts, camlock buckle)
    for side, sgn in [('L', 1.0), ('R', -1.0)]:
        sh_pts = eval_catmull_rom([(-0.02, sgn * 0.10, 0.52), (0.08, sgn * 0.11, 0.38), (0.24, sgn * 0.045, 0.22)], 5)
        belt = create_swept_tube(f"Chassis_Harness_Shoulder_{side}", sh_pts, 0.020, n_seg=10, oval_ratio=0.22)
        link_obj(belt, col, root, mats['harness_red'], "chassis", 0.65, (0, sgn * 0.4, 1.4))
        objs.append(belt)

        lap_pts = eval_catmull_rom([(0.16, sgn * 0.17, 0.16), (0.22, sgn * 0.10, 0.20), (0.26, sgn * 0.03, 0.21)], 4)
        lbelt = create_swept_tube(f"Chassis_Harness_Lap_{side}", lap_pts, 0.018, n_seg=10, oval_ratio=0.22)
        link_obj(lbelt, col, root, mats['harness_red'], "chassis", 0.67, (0, sgn * 0.5, 1.2))
        objs.append(lbelt)

    buckle = create_cylinder("Chassis_Harness_Buckle", 0.032, 0.016, (0.26, 0.0, 0.215), (0, math.radians(30), 0), segs=18, bevel_w=0.002)
    link_obj(buckle, col, root, mats['titanium'], "chassis", 0.69, (0, 0, 1.2))
    objs.append(buckle)

    # Machined Billet Accelerator & Brake Pedals + Pedal Box (inside forward monocoque)
    pedal_box = create_box_beveled("Chassis_Pedal_Box", (0.12, 0.26, 0.04), (1.16, 0.0, 0.145), bevel_w=0.003)
    link_obj(pedal_box, col, root, mats['magnesium_alloy'], "chassis", 0.70, (1.4, 0, 0.8))
    objs.append(pedal_box)

    brake_ped = create_box_beveled("Chassis_Brake_Pedal", (0.016, 0.072, 0.145), (1.14, 0.055, 0.235), (0, math.radians(-18), 0), bevel_w=0.002)
    link_obj(brake_ped, col, root, mats['brushed_aluminum'], "chassis", 0.72, (1.4, 0.3, 1.0))
    objs.append(brake_ped)

    accel_ped = create_box_beveled("Chassis_Accelerator_Pedal", (0.014, 0.056, 0.160), (1.16, -0.058, 0.240), (0, math.radians(-22), 0), bevel_w=0.002)
    link_obj(accel_ped, col, root, mats['brushed_aluminum'], "chassis", 0.73, (1.4, -0.3, 1.0))
    objs.append(accel_ped)

    # 8. Structural Mounting Brackets (16 precision machined aluminum brackets along monocoque & floor)
    bracket_coords = [
        (1.38, 0.17, 0.43), (1.38, -0.17, 0.43), (1.38, 0.17, 0.18), (1.38, -0.17, 0.18),
        (0.66, 0.26, 0.50), (0.66, -0.26, 0.50), (0.20, 0.27, 0.48), (0.20, -0.27, 0.48),
        (-0.36, 0.24, 0.52), (-0.36, -0.24, 0.52), (-0.36, 0.24, 0.16), (-0.36, -0.24, 0.16),
        (-0.80, 0.38, 0.09), (-0.80, -0.38, 0.09), (-1.40, 0.32, 0.11), (-1.40, -0.32, 0.11),
    ]
    for i, (bx, by, bz) in enumerate(bracket_coords):
        br = create_box_beveled(f"Chassis_Mount_Bracket_{i+1:02d}", (0.048, 0.032, 0.036), (bx, by, bz), bevel_w=0.003)
        sgn = 1.0 if by >= 0 else -1.0
        link_obj(br, col, root, mats['brushed_aluminum'], "chassis", 0.75 + i * 0.008, (0, sgn * 1.3, 0.7))
        objs.append(br)

    # 9. Structural Titanium Hex/Socket Fasteners (64 individually placed bolts that SPIN into place!)
    bolt_me = build_shared_bolt_mesh("Mesh_Chassis_Ti_Bolt", radius=0.006, head_h=0.005, shank_len=0.015)
    bolt_locs = []
    # Floor flange perimeter bolts (32)
    for k in range(16):
        fx = 0.72 - k * 0.135
        for sgn in (1.0, -1.0):
            bolt_locs.append(((fx, sgn * 0.27, 0.068), (0.0, 0.0, 0.0), (0.0, sgn * 0.25, 1.0)))
    # Bulkhead & monocoque structural flange bolts (32)
    for k in range(8):
        ang = 2.0 * math.pi * k / 8.0
        # Rear bulkhead ring (engine mounting studs!)
        by = 0.21 * math.cos(ang)
        bz = 0.32 + 0.20 * math.sin(ang)
        bolt_locs.append(((-0.405, by, bz), (0.0, -math.pi * 0.5, 0.0), (-1.4, by * 0.5, 0.2)))
        # Front bulkhead ring
        fby = 0.15 * math.cos(ang)
        fbz = 0.295 + 0.14 * math.sin(ang)
        bolt_locs.append(((1.445, fby, fbz), (0.0, math.pi * 0.5, 0.0), (1.4, fby * 0.5, 0.2)))
        # Cockpit rim & halo mount bolts
        for sgn in (1.0, -1.0):
            bolt_locs.append(((0.60 - k * 0.10, sgn * 0.245, 0.595), (0.0, 0.0, 0.0), (0.0, sgn * 0.3, 1.1)))

    for idx, (loc, rot, appr) in enumerate(bolt_locs):
        b_obj = bpy.data.objects.new(f"Chassis_Ti_Bolt_{idx+1:03d}", bolt_me)
        b_obj.location = loc
        b_obj.rotation_euler = rot
        link_obj(b_obj, col, root, mats['titanium'], "chassis", 0.86 + (idx / len(bolt_locs)) * 0.13,
                 approach=appr, spin_turns=3.0, spin_axis='Z')
        objs.append(b_obj)

    return objs


# ==============================================================================
# SECTION B: SUSPENSION, STEERING & CARBON-CARBON BRAKING SYSTEM
# ==============================================================================

def _build_cnc_upright(name, sgn, loc=(0, 0, 0)):
    """Build a realistic CNC-machined skeletonized F1 billet titanium/aluminum wheel upright (NO cube!)."""
    bm = bmesh.new()
    # Central machined cylindrical wheel-bearing housing bore along Y
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=24,
                          radius1=0.068, radius2=0.068, depth=0.056,
                          matrix=Matrix.Rotation(math.pi * 0.5, 4, 'X'))
    # Upper & lower tapered wishbone pickup clevis towers (+Z and -Z)
    for zs in (1.0, -1.0):
        bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=12,
                              radius1=0.044, radius2=0.022, depth=0.105,
                              matrix=Matrix.Translation((0.0, 0.0, zs * 0.095)) @
                              (Matrix.Rotation(math.pi, 4, 'X') if zs < 0 else Matrix.Identity(4)))
        # Machined spherical-bearing clevis fork ear at tip
        bmesh.ops.create_cube(bm, size=1.0,
                              matrix=Matrix.Translation((0.0, -sgn * 0.012, zs * 0.136)) @
                              Matrix.Diagonal((0.036, 0.038, 0.024, 1.0)))
    # Radial caliper mounting ears (+X and -X) & diagonal billet lightening struts!
    for xs, zs in [(0.062, -0.055), (-0.062, -0.045), (0.056, 0.050)]:
        bmesh.ops.create_cube(bm, size=1.0,
                              matrix=Matrix.Translation((xs, 0.0, zs)) @
                              Matrix.Rotation(math.atan2(zs, xs), 4, 'Y') @
                              Matrix.Diagonal((0.064, 0.028, 0.022, 1.0)))
        bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=12,
                              radius1=0.014, radius2=0.014, depth=0.044,
                              matrix=Matrix.Translation((xs * 1.15, 0.0, zs * 1.15)) @
                              Matrix.Rotation(math.pi * 0.5, 4, 'X'))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free(); set_smooth(me)
    obj = bpy.data.objects.new(name, me)
    obj.location = loc
    add_bevel(obj, 0.0022, 2)
    return obj


def build_suspension_and_brakes(root, cols, mats):
    """
    Build mechanically connected double-wishbone + pullrod front & rear suspension,
    steering rack/column, inboard rockers & coilover dampers, uprights, wheel hubs,
    brake ducts, front wheel-wake deflectors, cross-drilled carbon-carbon brake discs,
    6-piston Brembo-style calipers, brake pads, braided hydraulic lines, and 56 titanium
    spherical bearing rod-end joints.
    """
    col_s = cols['suspension']
    col_b = cols['brakes']
    objs = []

    rod_end_me = build_shared_rod_end_mesh("Mesh_Susp_Rod_End", radius=0.0115)
    bolt_me = build_shared_bolt_mesh("Mesh_Susp_Ti_Bolt", radius=0.0055, head_h=0.0045, shank_len=0.016)
    re_idx = 0

    def add_rod_end(pos, parent, order, sgn):
        nonlocal re_idx
        re_idx += 1
        ro = bpy.data.objects.new(f"Susp_Spherical_Joint_{re_idx:02d}", rod_end_me)
        ro.location = pos
        link_obj(ro, col_s, parent, mats['titanium'], "suspension", order, (0, sgn * 1.4, 0.4))
        objs.append(ro)

    # Create steering & wheel hub pivot hierarchy (used by Vehicle Dynamics!)
    pivots = {}

    # Steering Rack, Column & Quick-Release Hub
    steer_rack = create_cylinder("Susp_Steering_Rack", 0.022, 0.42, (1.70, 0.0, 0.275), (math.pi * 0.5, 0, 0), segs=18)
    link_obj(steer_rack, col_s, root, mats['machined_steel'], "suspension", 0.02, (0, 0, 1.4))
    objs.append(steer_rack)

    col_pts = [(1.70, 0.0, 0.275), (1.18, 0.0, 0.43), (0.50, 0.0, 0.545)]
    steer_col = create_swept_tube("Susp_Steering_Column", col_pts, 0.016, n_seg=14)
    link_obj(steer_col, col_s, root, mats['titanium'], "suspension", 0.04, (0.6, 0, 1.3))
    objs.append(steer_col)

    qr_hub = create_cylinder("Susp_Quick_Release_Hub", 0.028, 0.048, (0.48, 0.0, 0.548), (0, math.radians(78), 0), segs=16, bevel_w=0.002)
    link_obj(qr_hub, col_s, root, mats['anodized_gold'], "suspension", 0.06, (-0.5, 0, 1.0))
    objs.append(qr_hub)

    # Inboard Front & Rear Anti-Roll Bars, Rockers & Coilover Dampers (visible before bodywork closes!)
    for end_name, x_inb, z_rock, y_inb, ord_base in [
        ("Front", 1.56, 0.215, 0.145, 0.08),
        ("Rear", -1.60, 0.220, 0.155, 0.14),
    ]:
        arb = create_cylinder(f"Susp_{end_name}_AntiRollBar", 0.011, y_inb * 2.1, (x_inb - 0.06, 0.0, z_rock + 0.04),
                              (math.pi * 0.5, 0, 0), segs=14)
        link_obj(arb, col_s, root, mats['machined_steel'], "suspension", ord_base, (0, 0, 1.2))
        objs.append(arb)

        for side, sgn in [('L', 1.0), ('R', -1.0)]:
            rocker = create_box_beveled(f"Susp_{end_name}_Rocker_{side}", (0.065, 0.024, 0.072),
                                        (x_inb, sgn * y_inb, z_rock), (0, math.radians(20), 0), bevel_w=0.003)
            link_obj(rocker, col_s, root, mats['brushed_aluminum'], "suspension", ord_base + 0.02, (0, sgn * 1.2, 0.9))
            objs.append(rocker)

            # Coilover damper body + anodized red/gold collar
            damper = create_cylinder(f"Susp_{end_name}_Damper_{side}", 0.020, 0.18,
                                     (x_inb - 0.10, sgn * (y_inb * 0.72), z_rock + 0.02),
                                     (0, math.pi * 0.5, sgn * 0.12), segs=16)
            link_obj(damper, col_s, root, mats['anodized_gold'], "suspension", ord_base + 0.04, (0, sgn * 1.0, 1.1))
            objs.append(damper)

            # Helical coil spring around damper
            sp_pts = []
            for k in range(42):
                t = k / 41.0
                ang = t * 6.5 * 2.0 * math.pi
                sx = (x_inb - 0.165) + t * 0.13
                sy = sgn * (y_inb * 0.72) + 0.026 * math.cos(ang)
                sz = (z_rock + 0.02) + 0.026 * math.sin(ang)
                sp_pts.append((sx, sy, sz))
            spring = create_swept_tube(f"Susp_{end_name}_Spring_{side}", sp_pts, 0.0045, n_seg=8)
            link_obj(spring, col_s, root, mats['anodized_red'], "suspension", ord_base + 0.05, (0, sgn * 1.0, 1.2))
            objs.append(spring)

    # --- FRONT SUSPENSION & BRAKES (Left & Right) ---
    for side, sgn in [('L', 1.0), ('R', -1.0)]:
        # Front Steer Pivot Empty at kingpin axis (X_FRONT_AXLE, sgn * 0.74, Z_AXLE)
        steer_piv = bpy.data.objects.new(f"Pivot_Front_Steer_{side}", None)
        steer_piv.location = (X_FRONT_AXLE, sgn * 0.745, Z_AXLE)
        steer_piv.empty_display_size = 0.08
        link_obj(steer_piv, col_s, root, None, "pivot", 0.0)
        pivots[f'front_steer_{side}'] = steer_piv

        # Front Wheel Spin Pivot Empty (child of steer_piv!) at exact wheel center
        wheel_piv = bpy.data.objects.new(f"Pivot_Wheel_F{side}", None)
        wheel_piv.location = (0.0, sgn * (Y_FRONT_WHEEL - 0.745), 0.0)
        wheel_piv.empty_display_size = 0.08
        link_obj(wheel_piv, col_s, steer_piv, None, "pivot", 0.0)
        pivots[f'wheel_F{side}'] = wheel_piv

        # Exact chassis & upright pickup points (guaranteed physical connection!)
        up_out = (X_FRONT_AXLE - 0.01, sgn * 0.725, Z_AXLE + 0.135)
        lo_out = (X_FRONT_AXLE + 0.01, sgn * 0.730, Z_AXLE - 0.130)
        st_out = (X_FRONT_AXLE - 0.07, sgn * 0.720, Z_AXLE - 0.050)
        pr_out = (X_FRONT_AXLE - 0.02, sgn * 0.715, Z_AXLE + 0.118)

        up_in_f = (X_FRONT_AXLE + 0.16, sgn * 0.165, 0.425)
        up_in_r = (X_FRONT_AXLE - 0.30, sgn * 0.195, 0.440)
        lo_in_f = (X_FRONT_AXLE + 0.18, sgn * 0.155, 0.185)
        lo_in_r = (X_FRONT_AXLE - 0.32, sgn * 0.185, 0.175)
        st_in = (1.70, sgn * 0.195, 0.275)
        pr_in = (1.56, sgn * 0.155, 0.215)

        arms = [
            (f"Susp_F_Upper_Wishbone_Fwd_{side}", up_in_f, up_out, 0.078, 0.013, 0.22),
            (f"Susp_F_Upper_Wishbone_Rear_{side}", up_in_r, up_out, 0.078, 0.013, 0.24),
            (f"Susp_F_Lower_Wishbone_Fwd_{side}", lo_in_f, lo_out, 0.084, 0.014, 0.26),
            (f"Susp_F_Lower_Wishbone_Rear_{side}", lo_in_r, lo_out, 0.084, 0.014, 0.28),
            (f"Susp_F_Steering_TrackRod_{side}", st_in, st_out, 0.044, 0.011, 0.31),
            (f"Susp_F_Pullrod_{side}", pr_in, pr_out, 0.032, 0.012, 0.34),
        ]
        for aname, p1, p2, ch, th, aord in arms:
            arm = create_aero_strut(aname, p1, p2, chord=ch, thickness=th)
            link_obj(arm, col_s, root, mats['carbon_matte'], "suspension", aord, (0.3, sgn * 1.9, 0.4))
            objs.append(arm)
            add_rod_end(p1, root, aord + 0.01, sgn)
            add_rod_end(p2, root, aord + 0.015, sgn)

        # Front CNC-Machined Skeletonized Billet Upright (local to steer_piv — NO cube!)
        upright = _build_cnc_upright(f"Susp_F_Upright_{side}", sgn, loc=(0.0, -sgn * 0.012, 0.0))
        link_obj(upright, col_s, steer_piv, mats['titanium'], "suspension", 0.38, (0, sgn * 2.0, 0.2))
        objs.append(upright)

        # Wheel Hub & Spindle (local to wheel_piv so it spins cleanly with wheel!)
        hub = create_cylinder(f"Susp_F_Wheel_Hub_{side}", 0.068, 0.115, (0.0, -sgn * 0.035, 0.0),
                              (math.pi * 0.5, 0, 0), segs=24, bevel_w=0.003)
        link_obj(hub, col_s, wheel_piv, mats['titanium'], "suspension", 0.42, (0, sgn * 2.2, 0.1))
        objs.append(hub)

        # Wheel Bearing Rings
        for bi, by in enumerate([-0.065, -0.020]):
            brg = create_cylinder(f"Brake_F_Wheel_Bearing_{side}_{bi+1}", 0.056, 0.018,
                                  (0.0, sgn * by, 0.0), (math.pi * 0.5, 0, 0), segs=20)
            link_obj(brg, col_b, wheel_piv, mats['stainless_steel'], "brakes", 0.46 + bi * 0.02, (0, sgn * 2.1, 0))
            objs.append(brg)

        # Carbon-Carbon Ventilated Brake Disc + Machined Aluminum Bell (spins with wheel!)
        disc_objs = _build_brake_disc_assembly(f"F_{side}", wheel_piv, col_b, mats, sgn,
                                               y_local=-sgn * 0.075, order=0.52)
        objs.extend(disc_objs)

        # 6-Piston Machined Nickel-Aluminum Brake Caliper + Brake Pads (mounted on steer_piv!)
        cal_objs = _build_brake_caliper_assembly(f"F_{side}", steer_piv, col_b, mats, sgn,
                                                 y_local=sgn * 0.018, order=0.60)
        objs.extend(cal_objs)

        # Sculpted Carbon Brake Cooling Duct Scoop + Cake Tin Drum (mounted on steer_piv!)
        duct_rings = [
            [(0.11, -sgn * 0.088, 0.06), (0.11, -sgn * 0.042, 0.06), (0.11, -sgn * 0.042, -0.07), (0.11, -sgn * 0.088, -0.07)],
            [(0.02, -sgn * 0.072, 0.13), (0.02, -sgn * 0.025, 0.13), (0.02, -sgn * 0.025, -0.13), (0.02, -sgn * 0.072, -0.13)],
            [(-0.08, -sgn * 0.062, 0.11), (-0.08, -sgn * 0.028, 0.11), (-0.08, -sgn * 0.028, -0.11), (-0.08, -sgn * 0.062, -0.11)],
        ]
        duct = create_lofted_mesh(f"Brake_F_Aero_Duct_{side}", duct_rings, closed_ring=True, cap_start=False, cap_end=True)
        add_solidify(duct, 0.004)
        add_subsurf(duct, 1, 2)
        link_obj(duct, col_b, steer_piv, mats['carbon_gloss'], "brakes", 0.68, (0.5, sgn * 1.8, 0.2))
        objs.append(duct)

        # Inner Brake Drum ("Cake Tin") shrouding upper half of brake disc inside 18" rim
        drum = create_cylinder(f"Brake_F_Drum_Shroud_{side}", 0.188, 0.072, (0.0, sgn * 0.002, 0.0),
                               (math.pi * 0.5, 0, 0), segs=28)
        # Keep slim inner shroud backing so brake disc & caliper stay vividly visible from outside!
        drum.scale = (0.96, 0.28, 0.96)
        drum.location = (0.0, -sgn * 0.036, 0.0)
        link_obj(drum, col_b, steer_piv, mats['carbon_matte'], "brakes", 0.70, (0, sgn * 1.9, 0))
        objs.append(drum)

        # 2024/2025 Spec Wide Sculpted Carbon Front Wheel-Wake Deflector Brow + Crisp White Edge Stripe!
        brow_rings = []
        stripe_pts = []
        for k in range(15):
            ang = math.radians(-4.0 + k * 7.6)  # -4 deg to +102 deg smoothly hugging inner tire shoulder!
            r_b = R_TIRE + 0.011
            bx = r_b * math.cos(ang)
            bz = r_b * math.sin(ang)
            t_b = k / 14.0
            w_scale = 0.58 + 0.42 * math.sin(t_b * math.pi)
            y_in = -sgn * 0.135
            y_out = -sgn * (0.135 - 0.118 * w_scale)
            brow_rings.append([
                (bx, y_in, bz), (bx, y_out, bz + 0.004),
                (bx - 0.003, y_out, bz + 0.008), (bx - 0.003, y_in, bz + 0.004),
            ])
            if 1 <= k <= 13:
                stripe_pts.append((bx + 0.001, y_out, bz + 0.006))
        brow = create_lofted_mesh(f"Susp_F_Wheel_Wake_Deflector_{side}", brow_rings,
                                  closed_ring=True, cap_start=True, cap_end=True)
        add_subsurf(brow, 1, 2)
        link_obj(brow, col_s, steer_piv, mats['carbon_gloss'], "brakes", 0.74, (0.4, sgn * 1.6, 0.9))
        objs.append(brow)

        brow_st = create_swept_tube(f"Susp_F_Wheel_Wake_WhiteEdge_{side}", stripe_pts, 0.0022, n_seg=8, oval_ratio=0.5)
        link_obj(brow_st, col_s, brow, mats['livery_white'], "attached", 0.745)
        objs.append(brow_st)

        # Braided Stainless Hydraulic Brake Line running along lower wishbone into caliper
        hl_pts = eval_catmull_rom([
            (1.62, sgn * 0.17, 0.20),
            (1.72, sgn * 0.45, 0.22),
            (1.80, sgn * 0.69, 0.24),
            (1.88, sgn * 0.74, 0.26),
        ], 5)
        hline = create_swept_tube(f"Brake_F_Hydraulic_Line_{side}", hl_pts, 0.0055, n_seg=10)
        link_obj(hline, col_b, root, mats['braided_hose'], "brakes", 0.76, (0.2, sgn * 1.5, 0.6))
        objs.append(hline)

        # Banjo fittings (2 per brake line)
        for fi, fpos in enumerate([(1.62, sgn * 0.17, 0.20), (1.88, sgn * 0.74, 0.26)]):
            banjo = create_cylinder(f"Brake_F_Banjo_Fitting_{side}_{fi+1}", 0.009, 0.016, fpos, (0, 0, 0), segs=12)
            link_obj(banjo, col_b, root, mats['anodized_red'], "brakes", 0.78, (0, sgn * 1.4, 0.5))
            objs.append(banjo)

    # --- REAR SUSPENSION & BRAKES (Left & Right) ---
    for side, sgn in [('L', 1.0), ('R', -1.0)]:
        wheel_piv = bpy.data.objects.new(f"Pivot_Wheel_R{side}", None)
        wheel_piv.location = (X_REAR_AXLE, sgn * Y_REAR_WHEEL, Z_AXLE)
        wheel_piv.empty_display_size = 0.08
        link_obj(wheel_piv, col_s, root, None, "pivot", 0.0)
        pivots[f'wheel_R{side}'] = wheel_piv

        up_out = (X_REAR_AXLE + 0.02, sgn * 0.615, Z_AXLE + 0.135)
        lo_out = (X_REAR_AXLE - 0.01, sgn * 0.620, Z_AXLE - 0.135)
        toe_out = (X_REAR_AXLE - 0.08, sgn * 0.615, Z_AXLE - 0.060)
        pr_out = (X_REAR_AXLE + 0.03, sgn * 0.605, Z_AXLE + 0.120)

        up_in_f = (-1.46, sgn * 0.175, 0.435)
        up_in_r = (-1.94, sgn * 0.135, 0.425)
        lo_in_f = (-1.48, sgn * 0.165, 0.175)
        lo_in_r = (-1.96, sgn * 0.125, 0.180)
        toe_in = (-1.98, sgn * 0.120, 0.255)
        pr_in = (-1.60, sgn * 0.155, 0.220)

        r_arms = [
            (f"Susp_R_Upper_Wishbone_Fwd_{side}", up_in_f, up_out, 0.078, 0.013, 0.23),
            (f"Susp_R_Upper_Wishbone_Rear_{side}", up_in_r, up_out, 0.078, 0.013, 0.25),
            (f"Susp_R_Lower_Wishbone_Fwd_{side}", lo_in_f, lo_out, 0.086, 0.014, 0.27),
            (f"Susp_R_Lower_Wishbone_Rear_{side}", lo_in_r, lo_out, 0.086, 0.014, 0.29),
            (f"Susp_R_Toe_Link_{side}", toe_in, toe_out, 0.042, 0.011, 0.32),
            (f"Susp_R_Pullrod_{side}", pr_in, pr_out, 0.032, 0.012, 0.35),
        ]
        for aname, p1, p2, ch, th, aord in r_arms:
            arm = create_aero_strut(aname, p1, p2, chord=ch, thickness=th)
            link_obj(arm, col_s, root, mats['carbon_matte'], "suspension", aord, (-0.3, sgn * 1.9, 0.4))
            objs.append(arm)
            add_rod_end(p1, root, aord + 0.01, sgn)
            add_rod_end(p2, root, aord + 0.015, sgn)

        # Rear CNC-Machined Skeletonized Billet Upright (mounted to root at rear axle Y = sgn * 0.635)
        r_upright = _build_cnc_upright(f"Susp_R_Upright_{side}", sgn, loc=(X_REAR_AXLE, sgn * 0.635, Z_AXLE))
        link_obj(r_upright, col_s, root, mats['titanium'], "suspension", 0.39, (0, sgn * 2.0, 0.2))
        objs.append(r_upright)

        # Rear Wheel Hub (local to wheel_piv so it spins!)
        r_hub = create_cylinder(f"Susp_R_Wheel_Hub_{side}", 0.072, 0.145, (0.0, -sgn * 0.072, 0.0),
                                (math.pi * 0.5, 0, 0), segs=24, bevel_w=0.003)
        link_obj(r_hub, col_s, wheel_piv, mats['titanium'], "suspension", 0.43, (0, sgn * 2.2, 0.1))
        objs.append(r_hub)

        for bi, by in enumerate([-0.125, -0.065]):
            brg = create_cylinder(f"Brake_R_Wheel_Bearing_{side}_{bi+1}", 0.058, 0.018,
                                  (0.0, sgn * by, 0.0), (math.pi * 0.5, 0, 0), segs=20)
            link_obj(brg, col_b, wheel_piv, mats['stainless_steel'], "brakes", 0.47 + bi * 0.02, (0, sgn * 2.1, 0))
            objs.append(brg)

        # Rear Carbon-Carbon Ventilated Brake Disc (spins with rear wheel!)
        r_disc = _build_brake_disc_assembly(f"R_{side}", wheel_piv, col_b, mats, sgn,
                                            y_local=-sgn * 0.130, order=0.54)
        objs.extend(r_disc)

        # Rear 6-Piston Brake Caliper + Pads
        r_cal = _build_brake_caliper_assembly(f"R_{side}", root, col_b, mats, sgn,
                                              center_world=(X_REAR_AXLE, sgn * 0.660, Z_AXLE), order=0.62)
        objs.extend(r_cal)

        # Rear Carbon Brake Duct + Winglets
        r_duct_rings = [
            [(X_REAR_AXLE + 0.11, sgn * 0.545, Z_AXLE + 0.08), (X_REAR_AXLE + 0.11, sgn * 0.595, Z_AXLE + 0.08),
             (X_REAR_AXLE + 0.11, sgn * 0.595, Z_AXLE - 0.10), (X_REAR_AXLE + 0.11, sgn * 0.545, Z_AXLE - 0.10)],
            [(X_REAR_AXLE - 0.02, sgn * 0.560, Z_AXLE + 0.14), (X_REAR_AXLE - 0.02, sgn * 0.615, Z_AXLE + 0.14),
             (X_REAR_AXLE - 0.02, sgn * 0.615, Z_AXLE - 0.14), (X_REAR_AXLE - 0.02, sgn * 0.560, Z_AXLE - 0.14)],
            [(X_REAR_AXLE - 0.12, sgn * 0.565, Z_AXLE + 0.11), (X_REAR_AXLE - 0.12, sgn * 0.612, Z_AXLE + 0.11),
             (X_REAR_AXLE - 0.12, sgn * 0.612, Z_AXLE - 0.11), (X_REAR_AXLE - 0.12, sgn * 0.565, Z_AXLE - 0.11)],
        ]
        r_duct = create_lofted_mesh(f"Brake_R_Aero_Duct_{side}", r_duct_rings, closed_ring=True, cap_start=False, cap_end=True)
        add_solidify(r_duct, 0.004)
        add_subsurf(r_duct, 1, 2)
        link_obj(r_duct, col_b, root, mats['carbon_gloss'], "brakes", 0.69, (-0.3, sgn * 1.8, 0.2))
        objs.append(r_duct)

        r_drum = create_cylinder(f"Brake_R_Drum_Shroud_{side}", 0.188, 0.022,
                                 (X_REAR_AXLE, sgn * 0.612, Z_AXLE), (math.pi * 0.5, 0, 0), segs=28)
        link_obj(r_drum, col_b, root, mats['carbon_matte'], "brakes", 0.71, (0, sgn * 1.9, 0))
        objs.append(r_drum)

        # Rear Hydraulic Brake Line + Banjo Fittings
        rhl_pts = eval_catmull_rom([
            (-1.62, sgn * 0.16, 0.20),
            (-1.72, sgn * 0.40, 0.21),
            (-1.80, sgn * 0.58, 0.23),
            (-1.72, sgn * 0.65, 0.25),
        ], 5)
        rhline = create_swept_tube(f"Brake_R_Hydraulic_Line_{side}", rhl_pts, 0.0055, n_seg=10)
        link_obj(rhline, col_b, root, mats['braided_hose'], "brakes", 0.77, (-0.2, sgn * 1.5, 0.5))
        objs.append(rhline)

        for fi, fpos in enumerate([(-1.62, sgn * 0.16, 0.20), (-1.72, sgn * 0.65, 0.25)]):
            banjo = create_cylinder(f"Brake_R_Banjo_Fitting_{side}_{fi+1}", 0.009, 0.016, fpos, (0, 0, 0), segs=12)
            link_obj(banjo, col_b, root, mats['anodized_red'], "brakes", 0.79, (0, sgn * 1.4, 0.5))
            objs.append(banjo)

    # Suspension mounting bolts (16 bolts at chassis & gearbox clevises)
    susp_bolt_coords = [
        (1.96, 0.165, 0.425), (1.96, -0.165, 0.425), (1.50, 0.195, 0.440), (1.50, -0.195, 0.440),
        (1.98, 0.155, 0.185), (1.98, -0.155, 0.185), (1.48, 0.185, 0.175), (1.48, -0.185, 0.175),
        (-1.46, 0.175, 0.435), (-1.46, -0.175, 0.435), (-1.94, 0.135, 0.425), (-1.94, -0.135, 0.425),
        (-1.48, 0.165, 0.175), (-1.48, -0.165, 0.175), (-1.96, 0.125, 0.180), (-1.96, -0.125, 0.180),
    ]
    for i, pos in enumerate(susp_bolt_coords):
        sgn = 1.0 if pos[1] >= 0 else -1.0
        b = bpy.data.objects.new(f"Susp_Ti_Bolt_{i+1:02d}", bolt_me)
        b.location = pos
        b.rotation_euler = (math.pi * 0.5 * (-sgn), 0, 0)
        link_obj(b, col_s, root, mats['titanium'], "suspension", 0.85 + i * 0.008,
                 (0, sgn * 1.2, 0.3), spin_turns=3.0, spin_axis='Z')
        objs.append(b)

    return objs, pivots


def _build_brake_disc_assembly(tag, parent, col, mats, sgn, y_local, order):
    """
    Build a hyper-detailed 328mm carbon-carbon ventilated brake disc with:
    - Outer friction ring with modeled radial cooling vane slots + drilled ventilation holes
    - Inner machined billet titanium/aluminum brake bell with drive bobbins
    """
    objs = []
    # Carbon rotor with real recessed perimeter cooling vanes & drilled ventilation dimples!
    bm = bmesh.new()
    r_out = 0.164
    r_in = 0.096
    thick = 0.032
    n_seg = 48
    # Create dual friction cheeks separated by ventilated radial vane fins (authentic carbon-carbon F1 rotor!)
    for cheek_y in (-0.011, 0.011):
        # Annular ring mesh
        v_in_a, v_out_a, v_in_b, v_out_b = [], [], [], []
        for s in range(n_seg):
            ang = 2.0 * math.pi * s / n_seg
            ca, sa = math.cos(ang), math.sin(ang)
            v_in_a.append(bm.verts.new((r_in * ca, cheek_y - 0.005, r_in * sa)))
            v_out_a.append(bm.verts.new((r_out * ca, cheek_y - 0.005, r_out * sa)))
            v_in_b.append(bm.verts.new((r_in * ca, cheek_y + 0.005, r_in * sa)))
            v_out_b.append(bm.verts.new((r_out * ca, cheek_y + 0.005, r_out * sa)))
        for s in range(n_seg):
            sn = (s + 1) % n_seg
            bm.faces.new((v_in_a[s], v_out_a[s], v_out_a[sn], v_in_a[sn]))
            bm.faces.new((v_out_b[s], v_in_b[s], v_in_b[sn], v_out_b[sn]))
            bm.faces.new((v_out_a[s], v_out_b[s], v_out_b[sn], v_out_a[sn]))
            bm.faces.new((v_in_b[s], v_in_a[s], v_in_a[sn], v_in_b[sn]))

    # 36 internal radial cooling vane ribs between the two cheeks (gives unmistakable ventilated perimeter!)
    for v_idx in range(36):
        ang = 2.0 * math.pi * v_idx / 36.0
        mat_v = (Matrix.Rotation(ang, 4, 'Y') @
                 Matrix.Translation((0.5 * (r_in + r_out), 0.0, 0.0)) @
                 Matrix.Diagonal((r_out - r_in - 0.004, 0.014, 0.0045, 1.0)))
        bmesh.ops.create_cube(bm, size=1.0, matrix=mat_v)

    # Raised dark thermal cross-drill pin/groove accents around friction face (3 concentric rings x 24!)
    for ring_r in (0.114, 0.132, 0.148):
        for h_idx in range(24):
            ang = 2.0 * math.pi * (h_idx + 0.35 * (ring_r * 20)) / 24.0
            hx = ring_r * math.cos(ang)
            hz = ring_r * math.sin(ang)
            mat_h = Matrix.Translation((hx, 0.0, hz)) @ Matrix.Rotation(math.pi * 0.5, 4, 'X')
            bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=8,
                                  radius1=0.0028, radius2=0.0028, depth=thick + 0.001, matrix=mat_h)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(f"Brake_Disc_{tag}")
    bm.to_mesh(me)
    bm.free()
    set_smooth(me)
    disc_obj = bpy.data.objects.new(f"Brake_Disc_{tag}", me)
    disc_obj.location = (0.0, y_local, 0.0)
    link_obj(disc_obj, col, parent, mats['brake_disc'], "brakes", order, (0, sgn * 2.0, 0.1), spin_turns=1.0, spin_axis='Y')
    objs.append(disc_obj)

    # Machined Titanium/Aluminum Brake Bell + 10 drive bobbins
    bm2 = bmesh.new()
    bmesh.ops.create_cone(bm2, cap_ends=True, cap_tris=False, segments=28,
                          radius1=0.098, radius2=0.088, depth=0.036,
                          matrix=Matrix.Rotation(math.pi * 0.5, 4, 'X'))
    for b_idx in range(10):
        ang = 2.0 * math.pi * b_idx / 10.0
        bx, bz = 0.095 * math.cos(ang), 0.095 * math.sin(ang)
        bmesh.ops.create_cone(bm2, cap_ends=True, cap_tris=False, segments=10,
                              radius1=0.007, radius2=0.007, depth=0.042,
                              matrix=Matrix.Translation((bx, 0, bz)) @ Matrix.Rotation(math.pi * 0.5, 4, 'X'))
    bmesh.ops.recalc_face_normals(bm2, faces=bm2.faces)
    me2 = bpy.data.meshes.new(f"Brake_Bell_{tag}")
    bm2.to_mesh(me2)
    bm2.free()
    set_smooth(me2)
    bell_obj = bpy.data.objects.new(f"Brake_Bell_{tag}", me2)
    bell_obj.location = (0.0, y_local, 0.0)
    link_obj(bell_obj, col, parent, mats['titanium'], "brakes", order - 0.02, (0, sgn * 1.9, 0.1))
    objs.append(bell_obj)

    return objs


def _build_brake_caliper_assembly(tag, parent, col, mats, sgn, y_local=0.0, center_world=None, order=0.60):
    """Build sculpted 6-piston Brembo-style billet nickel-aluminum brake caliper + inner/outer pads."""
    objs = []
    # Caliper sits at low-front-bottom quadrant (4 o'clock / 5 o'clock — real low-CG F1 caliper position!)
    bm = bmesh.new()
    # Curved caliper body wrapping 78 degrees around brake disc perimeter
    n_arc = 10
    r_in_c = 0.105
    r_out_c = 0.178
    w_cal = 0.074
    rings = []
    for k in range(n_arc):
        ang = math.radians(-115 + k * (76.0 / (n_arc - 1)))
        ca, sa = math.cos(ang), math.sin(ang)
        # Sculpted C-clamp cross section straddling the disc
        rings.append([
            (r_in_c * ca, -w_cal * 0.5, r_in_c * sa),
            (r_out_c * ca, -w_cal * 0.45, r_out_c * sa),
            (r_out_c * ca, w_cal * 0.45, r_out_c * sa),
            (r_in_c * ca, w_cal * 0.5, r_in_c * sa),
            (r_in_c * ca, 0.022, r_in_c * sa),
            ((r_out_c - 0.018) * ca, 0.020, (r_out_c - 0.018) * sa),
            ((r_out_c - 0.018) * ca, -0.020, (r_out_c - 0.018) * sa),
            (r_in_c * ca, -0.022, r_in_c * sa),
        ])
    cal = create_lofted_mesh(f"Brake_Caliper_{tag}", rings, closed_ring=True, cap_start=True, cap_end=True)
    add_bevel(cal, 0.003, 2)
    if center_world is not None:
        cal.location = center_world
    else:
        cal.location = (0.0, y_local, 0.0)
    link_obj(cal, col, parent, mats['caliper_nickel'], "brakes", order, (0.4, sgn * 1.8, -0.7))
    objs.append(cal)

    # Inner & outer friction brake pads
    for pi, py_off in enumerate((-0.020, 0.020)):
        ang_mid = math.radians(-77.0)
        r_mid = 0.136
        pad = create_box_beveled(f"Brake_Pad_{tag}_{pi+1}", (0.115, 0.010, 0.048),
                                 (r_mid * math.cos(ang_mid) + (center_world[0] if center_world else 0.0),
                                  (center_world[1] if center_world else y_local) + py_off,
                                  r_mid * math.sin(ang_mid) + (center_world[2] if center_world else 0.0)),
                                 (0, math.radians(-13), 0), bevel_w=0.002)
        link_obj(pad, col, parent, mats['dark_anodized'], "brakes", order - 0.02, (0.3, sgn * 1.7, -0.6))
        objs.append(pad)

    return objs


# ==============================================================================
# SECTION C: 18-INCH WHEELS, AERO COVERS, LOCK NUTS & SLICK RACING TIRES
# ==============================================================================

def _add_tire_contact_patch_geonodes(tire_obj):
    """
    Add a Geometry Nodes modifier that smoothly flattens the bottom 4.5mm of the tire
    and slightly bulges the lower sidewall in WORLD/CAR space — so even while spinning
    at 250 km/h on the circuit, the realistic contact patch stays pinned to the road!
    """
    ng_name = "GN_Tire_Contact_Deform"
    if ng_name in bpy.data.node_groups:
        ng = bpy.data.node_groups[ng_name]
    else:
        ng = bpy.data.node_groups.new(ng_name, 'GeometryNodeTree')
        ng.interface.new_socket("Geometry", in_out='INPUT', socket_type='NodeSocketGeometry')
        ng.interface.new_socket("Geometry", in_out='OUTPUT', socket_type='NodeSocketGeometry')
        ng.interface.new_socket("Deflection", in_out='INPUT', socket_type='NodeSocketFloat')
        ng.interface.items_tree[-1].default_value = 0.006  # 6mm realistic load deflection!

        n_in = ng.nodes.new('NodeGroupInput'); n_in.location = (-900, 0)
        n_out = ng.nodes.new('NodeGroupOutput'); n_out.location = (600, 0)

        # Transform local position to World space? Wait: during assembly the tire flies in the air!
        # Using Self Object -> Object Info (RELATIVE? No, Original) -> Vector Transform Object->World
        # Wait: if Z_world < 0.005 (near ground Z=0), gently clamp Z_world up to 0.001!
        # That AUTOMATICALLY means: in midair (Z > 0.05) -> ZERO deformation!
        # The exact millisecond the tire lowers onto the concrete floor in Scene 5 -> realistic contact flat-spot!
        pos = ng.nodes.new('GeometryNodeInputPosition'); pos.location = (-900, -240)
        self_obj = ng.nodes.new('GeometryNodeSelfObject'); self_obj.location = (-900, -420)
        obj_info = ng.nodes.new('GeometryNodeObjectInfo'); obj_info.location = (-680, -420)
        obj_info.transform_space = 'ORIGINAL'
        ng.links.new(self_obj.outputs['Self Object'], obj_info.inputs['Object'])

        # Convert local vertex pos -> world space using Object Transform matrix
        xform_to_w = ng.nodes.new('FunctionNodeTransformPoint'); xform_to_w.location = (-440, -260)
        ng.links.new(pos.outputs['Position'], xform_to_w.inputs['Vector'])
        ng.links.new(obj_info.outputs['Transform'], xform_to_w.inputs['Transform'])

        sep = ng.nodes.new('ShaderNodeSeparateXYZ'); sep.location = (-220, -260)
        ng.links.new(xform_to_w.outputs['Vector'], sep.inputs['Vector'])

        # Contact squash amount: max(0, Deflection - Z_world) when Z_world in [-0.05, Deflection]
        sub = ng.nodes.new('ShaderNodeMath'); sub.operation = 'SUBTRACT'; sub.location = (-20, -180)
        ng.links.new(n_in.outputs['Deflection'], sub.inputs[0])
        ng.links.new(sep.outputs['Z'], sub.inputs[1])

        clmp = ng.nodes.new('ShaderNodeClamp'); clmp.location = (160, -180)
        clmp.inputs['Min'].default_value = 0.0
        clmp.inputs['Max'].default_value = 0.018
        ng.links.new(sub.outputs['Value'], clmp.inputs['Value'])

        # Add world +Z offset back into world position, then invert transform back to local!
        comb_off = ng.nodes.new('ShaderNodeCombineXYZ'); comb_off.location = (160, -340)
        ng.links.new(clmp.outputs['Result'], comb_off.inputs['Z'])

        add_w = ng.nodes.new('ShaderNodeVectorMath'); add_w.operation = 'ADD'; add_w.location = (320, -260)
        ng.links.new(xform_to_w.outputs['Vector'], add_w.inputs[0])
        ng.links.new(comb_off.outputs['Vector'], add_w.inputs[1])

        inv_m = ng.nodes.new('FunctionNodeInvertMatrix'); inv_m.location = (-20, -460)
        ng.links.new(obj_info.outputs['Transform'], inv_m.inputs['Matrix'])

        xform_to_l = ng.nodes.new('FunctionNodeTransformPoint'); xform_to_l.location = (440, -260)
        ng.links.new(add_w.outputs['Vector'], xform_to_l.inputs['Vector'])
        ng.links.new(inv_m.outputs['Matrix'], xform_to_l.inputs['Transform'])

        set_pos = ng.nodes.new('GeometryNodeSetPosition'); set_pos.location = (440, 20)
        ng.links.new(n_in.outputs['Geometry'], set_pos.inputs['Geometry'])
        ng.links.new(xform_to_l.outputs['Vector'], set_pos.inputs['Position'])
        ng.links.new(set_pos.outputs['Geometry'], n_out.inputs['Geometry'])

    mod = tire_obj.modifiers.new("TireContactDeform", 'NODES')
    mod.node_group = ng
    return mod


def build_wheels_and_tires(pivots, cols, mats):
    """
    Build all 4 ultra-realistic 18-inch F1 wheel & slick racing tire assemblies:
    - Revolved sculpted slick racing tires (305mm front, 405mm rear, 720mm OD) with yellow
      sidewall lettering & automatic world-space contact patch deformation
    - Forged 18-inch 10-spoke satin-black magnesium rims
    - Modern F1 sculpted satin-black aerodynamic wheel covers
    - Anodized central locking wheel nuts (Red Left, Gold Right) + retaining clips + valve stems
    """
    col = cols['wheels']
    objs = []

    wheel_specs = [
        ("FL", pivots['wheel_FL'],  1.0, W_FRONT_TIRE, 0.00),
        ("FR", pivots['wheel_FR'], -1.0, W_FRONT_TIRE, 0.00),
        ("RL", pivots['wheel_RL'],  1.0, W_REAR_TIRE,  0.04),
        ("RR", pivots['wheel_RR'], -1.0, W_REAR_TIRE,  0.04),
    ]

    for tag, piv, sgn, width, base_ord in wheel_specs:
        hw = width * 0.5
        # 1. Authentic 18-Inch Pirelli P Zero F1 Slick Tire Carcass Profile (30-point 128-seg carcass!)
        # Squarer modern F1 radial shoulder + flat wide contact patch + taut sidewall + molded rim-protector bead!
        prof = [
            (-hw + 0.026, R_RIM - 0.005),
            (-hw + 0.014, R_RIM + 0.002),
            (-hw + 0.006, R_RIM + 0.010),   # Deep recessed rim-bead groove
            (-hw - 0.001, R_RIM + 0.017),   # Molded rim-protector rib
            (-hw + 0.002, R_RIM + 0.024),
            (-hw - 0.003, R_RIM + 0.055),   # Taut stiff low-profile 18" F1 sidewall
            (-hw - 0.0045, R_RIM + 0.085),
            (-hw - 0.002, R_RIM + 0.108),
            (-hw + 0.006, R_TIRE - 0.016),  # Crisp squarer modern F1 radial shoulder!
            (-hw + 0.016, R_TIRE - 0.006),
            (-hw + 0.028, R_TIRE - 0.0012),
            (-hw * 0.72,  R_TIRE + 0.0002),
            (-hw * 0.30,  R_TIRE + 0.0010),
            (0.0,         R_TIRE + 0.0012), # Flat wide racing slick crown!
            (hw * 0.30,   R_TIRE + 0.0010),
            (hw * 0.72,   R_TIRE + 0.0002),
            (hw - 0.028,  R_TIRE - 0.0012),
            (hw - 0.016,  R_TIRE - 0.006),
            (hw - 0.006,  R_TIRE - 0.016),
            (hw + 0.002,  R_RIM + 0.108),
            (hw + 0.0045, R_RIM + 0.085),
            (hw + 0.003,  R_RIM + 0.055),
            (hw - 0.002,  R_RIM + 0.024),
            (hw + 0.001,  R_RIM + 0.017),   # Outer molded rim-protector rib!
            (hw - 0.006,  R_RIM + 0.010),   # Deep dark bead-lip shadow groove!
            (hw - 0.014,  R_RIM + 0.002),
            (hw - 0.026,  R_RIM - 0.005),
            (-hw + 0.026, R_RIM - 0.005),
        ]
        tire = create_revolved_mesh(f"Wheel_Tire_{tag}", prof, n_seg=128, axis='Y',
                                    uv_sidewall=True, max_r=R_TIRE)
        _add_tire_contact_patch_geonodes(tire)
        link_obj(tire, col, piv, mats['racing_tire'], "wheels", base_ord + 0.10,
                 (0, sgn * 2.6, 0.3), spin_turns=1.0, spin_axis='Y')
        objs.append(tire)

        # 2. Forged 18-Inch BBS-Spec Satin-Black Magnesium Rim with Exposed Stepped Outer Bead Lip!
        rim_prof = [
            (-hw + 0.014, R_RIM + 0.005),
            (-hw + 0.014, R_RIM - 0.009),
            (-hw + 0.042, R_RIM - 0.015),
            (hw - 0.045,  R_RIM - 0.015),
            (hw - 0.022,  R_RIM - 0.006),
            (hw - 0.011,  R_RIM + 0.004),   # Crisp exposed forged outer lip flange!
            (hw - 0.008,  R_RIM + 0.007),
            (hw - 0.016,  R_RIM + 0.007),
            (hw - 0.024,  R_RIM - 0.016),
            (hw - 0.036,  R_RIM - 0.020),
            (-hw + 0.036, R_RIM - 0.020),
            (-hw + 0.022, R_RIM + 0.005),
            (-hw + 0.014, R_RIM + 0.005),
        ]
        rim = create_revolved_mesh(f"Wheel_Rim_{tag}", rim_prof, n_seg=72, axis='Y')
        bm_r = bmesh.new()
        bm_r.from_mesh(rim.data)
        # Keep inner forged spokes tucked cleanly inboard behind concave aero cover bowl!
        y_face = sgn * (hw - 0.076)
        bmesh.ops.create_cone(bm_r, cap_ends=True, cap_tris=False, segments=32,
                              radius1=0.068, radius2=0.062, depth=0.036,
                              matrix=Matrix.Translation((0, y_face - sgn * 0.008, 0)) @ Matrix.Rotation(math.pi * 0.5, 4, 'X'))
        for sp in range(10):
            ang = 2.0 * math.pi * sp / 10.0
            for fork_off in (-0.08, 0.08):
                a2 = ang + fork_off
                mat_sp = (Matrix.Translation((0, y_face, 0)) @
                          Matrix.Rotation(a2, 4, 'Y') @
                          Matrix.Translation((0.142, 0, 0)) @
                          Matrix.Diagonal((0.135, 0.014, 0.011, 1.0)))
                bmesh.ops.create_cube(bm_r, size=1.0, matrix=mat_sp)
        bmesh.ops.recalc_face_normals(bm_r, faces=bm_r.faces)
        bm_r.to_mesh(rim.data)
        bm_r.free()
        set_smooth(rim.data)
        link_obj(rim, col, piv, mats['wheel_satin_black'], "wheels", base_ord + 0.04,
                 (0, sgn * 2.1, 0.2), spin_turns=1.0, spin_axis='Y')
        objs.append(rim)

        # 3. Iconic Ferrari SF-24 / SF-25 Sculpted Two-Tone Satin-Red & Carbon Aero Wheel Cover!
        #    Matches official Ferrari studio photos: outer dark carbon lip + bold Ferrari satin-crimson
        #    sculpted main disc + recessed dark-carbon central hub bowl!
        bm_cov = bmesh.new()
        n_ang = 80
        r_steps = [0.052, 0.064, 0.088, 0.098, 0.132, 0.168, 0.198, R_RIM - 0.012, R_RIM - 0.006]
        y_base = sgn * (hw - 0.020)
        y_depths = [-0.042, -0.036, -0.020, -0.010, -0.002, 0.001, -0.001, -0.008, -0.014]

        front_rings = []
        back_rings = []
        for s_i in range(n_ang):
            ang = 2.0 * math.pi * s_i / n_ang
            ca, sa = math.cos(ang), math.sin(ang)
            f_r, b_r = [], []
            for r_val, d_val in zip(r_steps, y_depths):
                band = math.sin(max(0.0, min(1.0, (r_val - 0.100) / 0.098)) * math.pi)
                scallop = -0.0038 * (band ** 1.4) * (0.5 + 0.5 * math.cos(5.0 * ang))
                yy = y_base + sgn * (d_val + scallop)
                f_r.append(bm_cov.verts.new((r_val * ca, yy, r_val * sa)))
                b_r.append(bm_cov.verts.new((r_val * ca, yy - sgn * 0.0045, r_val * sa)))
            front_rings.append(f_r)
            back_rings.append(b_r)

        m_rad = len(r_steps)
        for s_i in range(n_ang):
            sn = (s_i + 1) % n_ang
            for j in range(m_rad - 1):
                if sgn > 0:
                    f1 = bm_cov.faces.new((front_rings[s_i][j], front_rings[sn][j], front_rings[sn][j + 1], front_rings[s_i][j + 1]))
                    bm_cov.faces.new((back_rings[s_i][j + 1], back_rings[sn][j + 1], back_rings[sn][j], back_rings[s_i][j]))
                else:
                    f1 = bm_cov.faces.new((front_rings[s_i][j + 1], front_rings[sn][j + 1], front_rings[sn][j], front_rings[s_i][j]))
                    bm_cov.faces.new((back_rings[s_i][j], back_rings[sn][j], back_rings[sn][j + 1], back_rings[s_i][j + 1]))
                # Material index 1 = Ferrari Satin Crimson Red across sculpted mid-disc (j = 3, 4, 5: r 0.098..0.198)!
                if 3 <= j <= 5:
                    f1.material_index = 1
            bm_cov.faces.new((front_rings[s_i][0], back_rings[s_i][0], back_rings[sn][0], front_rings[sn][0]))
            bm_cov.faces.new((front_rings[s_i][-1], front_rings[sn][-1], back_rings[sn][-1], back_rings[s_i][-1]))

        bmesh.ops.recalc_face_normals(bm_cov, faces=bm_cov.faces)
        me_cov = bpy.data.meshes.new(f"Wheel_Aero_Cover_{tag}")
        bm_cov.to_mesh(me_cov)
        bm_cov.free()
        set_smooth(me_cov)
        cover = bpy.data.objects.new(f"Wheel_Aero_Cover_{tag}", me_cov)
        link_obj(cover, col, piv, mats['wheel_cover_carbon'], "wheels", base_ord + 0.24,
                 (0, sgn * 2.8, 0.15), spin_turns=1.0, spin_axis='Y')
        cover.data.materials.append(mats['wheel_cover_red'])
        objs.append(cover)

        # 4. Crisp Iconic Ferrari SF-24 / SF-25 White & Yellow Inner Concentric Hub Ring!
        y_wr = sgn * (hw - 0.027)
        white_prof = [
            (y_wr - sgn * 0.002, 0.088),
            (y_wr + sgn * 0.0025, 0.089),
            (y_wr + sgn * 0.0025, 0.099),
            (y_wr - sgn * 0.002, 0.100),
            (y_wr - sgn * 0.002, 0.088),
        ]
        white_ring = create_revolved_mesh(f"Wheel_White_Hub_Ring_{tag}", white_prof, n_seg=72, axis='Y')
        link_obj(white_ring, col, cover, mats['livery_white'], "attached", base_ord + 0.25)
        objs.append(white_ring)

        # Subtle dark machined outer accent collar bordering the red aero disc
        y_tr = sgn * (hw - 0.020)
        trim_prof = [
            (y_tr - sgn * 0.002, 0.197),
            (y_tr + sgn * 0.002, 0.198),
            (y_tr + sgn * 0.002, 0.204),
            (y_tr - sgn * 0.002, 0.205),
            (y_tr - sgn * 0.002, 0.197),
        ]
        trim_ring = create_revolved_mesh(f"Wheel_Rim_Accent_Ring_{tag}", trim_prof, n_seg=72, axis='Y')
        link_obj(trim_ring, col, cover, mats['livery_yellow'], "attached", base_ord + 0.26)
        objs.append(trim_ring)

        # 5. Authentic CNC-Machined Hollow-Bore 12-Point Racing Central Wheel Lock-Nut (NO CHROME BALL!)
        nut_mat = mats['anodized_red'] if sgn > 0 else mats['anodized_gold']
        bm_n = bmesh.new()
        # Stepped outer conical clamping washer + 12-point hollow hexagonal spline drive collar!
        n_sp = 24
        # Build hollow fluted 12-point socket nut around Y axis
        v_in_b, v_out_b, v_in_f, v_out_f = [], [], [], []
        for s_i in range(n_sp):
            ang = 2.0 * math.pi * s_i / n_sp
            ca, sa = math.cos(ang), math.sin(ang)
            r_flute = 0.036 + (0.0045 if (s_i % 2 == 0) else 0.0)
            r_bore = 0.022
            v_in_b.append(bm_n.verts.new((r_bore * ca, -sgn * 0.016, r_bore * sa)))
            v_out_b.append(bm_n.verts.new((0.052 * ca, -sgn * 0.016, 0.052 * sa)))
            v_in_f.append(bm_n.verts.new((r_bore * ca, sgn * 0.022, r_bore * sa)))
            v_out_f.append(bm_n.verts.new((r_flute * ca, sgn * 0.022, r_flute * sa)))
        for s_i in range(n_sp):
            sn = (s_i + 1) % n_sp
            bm_n.faces.new((v_out_b[s_i], v_out_f[s_i], v_out_f[sn], v_out_b[sn]))
            bm_n.faces.new((v_out_f[s_i], v_in_f[s_i], v_in_f[sn], v_out_f[sn]))
            bm_n.faces.new((v_in_f[s_i], v_in_b[s_i], v_in_b[sn], v_in_f[sn]))
            bm_n.faces.new((v_in_b[s_i], v_out_b[s_i], v_out_b[sn], v_in_b[sn]))
        bmesh.ops.recalc_face_normals(bm_n, faces=bm_n.faces)
        me_n = bpy.data.meshes.new(f"Wheel_Central_LockNut_{tag}")
        bm_n.to_mesh(me_n)
        bm_n.free()
        set_smooth(me_n)
        nut = bpy.data.objects.new(f"Wheel_Central_LockNut_{tag}", me_n)
        nut.location = (0.0, sgn * (hw - 0.052), 0.0)
        add_bevel(nut, 0.0012, 2)
        link_obj(nut, col, piv, nut_mat, "wheels", base_ord + 0.55,
                 (0, sgn * 3.1, 0.05), spin_turns=6.0, spin_axis='Y')
        objs.append(nut)

        # Recessed Dark-Gunmetal Axle Spindle + Spring-Loaded Locking Retainer Tabs inside hollow nut bore!
        clip = create_cylinder(f"Wheel_Nut_Retainer_{tag}", 0.019, 0.028,
                               (0.0, sgn * (hw - 0.054), 0.0), (math.pi * 0.5, 0, 0), segs=18, bevel_w=0.0015)
        link_obj(clip, col, piv, mats['dark_anodized'], "wheels", base_ord + 0.62, (0, sgn * 3.2, 0))
        objs.append(clip)

        valve = create_cylinder(f"Wheel_Valve_Stem_{tag}", 0.004, 0.020,
                                (0.205, sgn * (hw - 0.032), 0.0), (0, math.pi * 0.5, 0), segs=10)
        link_obj(valve, col, piv, mats['dark_anodized'], "wheels", base_ord + 0.30, (0, sgn * 2.4, 0))
        objs.append(valve)

    return objs


# ==============================================================================
# SECTION D: COCKPIT & HYPER-DETAILED F1 BUTTERFLY STEERING WHEEL
# ==============================================================================

def build_cockpit_and_steering(root, cols, mats):
    """
    Build the authentic Formula 1 carbon-fiber butterfly steering wheel with:
    - Ergonomic cutout suede side grips
    - Recessed glowing OLED digital telemetry display
    - Curved upper shift-LED visor hood
    - 3 central knurled thumb rotaries, 6 colored face dials, 10 tactile colored buttons
    - Rear carbon shift & dual clutch paddles
    - Cockpit telemetry antenna, pitot tube rake, and internal wiring looms
    """
    col = cols['cockpit']
    objs = []

    # Steering wheel pivot empty positioned naturally in front of driver
    sw_piv = bpy.data.objects.new("Pivot_Steering_Wheel", None)
    sw_piv.location = (0.445, 0.0, 0.552)
    # Tilted slightly backward toward driver's gaze (+16 deg around Y)
    sw_piv.rotation_euler = (0.0, math.radians(-16.0), 0.0)
    sw_piv.empty_display_size = 0.05
    link_obj(sw_piv, col, root, None, "pivot", 0.0)

    # 1. Sculpted Carbon-Fiber Butterfly Steering Wheel Plate (280mm wide x 155mm tall)
    bm = bmesh.new()
    # Sculpted F1 butterfly outline in (Y, Z), extruded in X (-0.014 to +0.014)
    outline_yz = [
        (-0.115,  0.072), (-0.065,  0.078), ( 0.000,  0.080), ( 0.065,  0.078), ( 0.115,  0.072),
        ( 0.142,  0.048), ( 0.144,  0.005), ( 0.138, -0.048), ( 0.112, -0.074),
        ( 0.078, -0.072), ( 0.062, -0.052), ( 0.000, -0.056), (-0.062, -0.052),
        (-0.078, -0.072), (-0.112, -0.074), (-0.138, -0.048), (-0.144,  0.005), (-0.142,  0.048),
    ]
    v_front = [bm.verts.new((-0.011, y, z)) for y, z in outline_yz]
    v_back = [bm.verts.new((0.014, y, z)) for y, z in outline_yz]
    n_o = len(outline_yz)
    bm.faces.new(list(reversed(v_front)))
    bm.faces.new(v_back)
    for k in range(n_o):
        kn = (k + 1) % n_o
        bm.faces.new((v_front[k], v_front[kn], v_back[kn], v_back[k]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me_sw = bpy.data.meshes.new("Cockpit_Steering_Wheel_Body")
    bm.to_mesh(me_sw)
    bm.free()
    set_smooth(me_sw)
    sw_body = bpy.data.objects.new("Cockpit_Steering_Wheel_Body", me_sw)
    add_bevel(sw_body, 0.004, 2)
    link_obj(sw_body, col, sw_piv, mats['carbon_gloss'], "bodywork", 0.94, (-0.3, 0, 1.4))
    objs.append(sw_body)

    # Left & Right Sculpted Alcantara Suede Side Grips (rigidly attached to steering wheel assembly!)
    for side, sgn in [('L', 1.0), ('R', -1.0)]:
        grip_pts = eval_catmull_rom([
            (-0.004, sgn * 0.122,  0.058),
            (-0.006, sgn * 0.138,  0.025),
            (-0.006, sgn * 0.138, -0.025),
            (-0.004, sgn * 0.118, -0.060),
        ], 4)
        grip = create_swept_tube(f"Cockpit_SW_Grip_{side}", grip_pts, 0.019, n_seg=14, oval_ratio=0.82)
        link_obj(grip, col, sw_body, mats['alcantara'], "attached", 0.945)
        objs.append(grip)

        spad = create_box_beveled(f"Cockpit_SW_Shift_Paddle_{side}", (0.005, 0.068, 0.028),
                                  (0.032, sgn * 0.095, 0.026), (0, 0, sgn * 0.18), bevel_w=0.0015)
        link_obj(spad, col, sw_body, mats['carbon_gloss'], "attached", 0.946)
        objs.append(spad)

        cpad = create_box_beveled(f"Cockpit_SW_Clutch_Paddle_{side}", (0.005, 0.062, 0.022),
                                  (0.034, sgn * 0.088, -0.022), (0, 0, sgn * 0.22), bevel_w=0.0015)
        link_obj(cpad, col, sw_body, mats['carbon_gloss'], "attached", 0.947)
        objs.append(cpad)

    # Recessed OLED Telemetry Display Bezel + UV-Mapped Glowing Screen!
    bezel = create_box_beveled("Cockpit_SW_Display_Bezel", (0.008, 0.114, 0.060), (-0.012, 0.0, 0.032), bevel_w=0.0015)
    link_obj(bezel, col, sw_body, mats['dark_anodized'], "attached", 0.948)
    objs.append(bezel)

    bm_sc = bmesh.new()
    uv_sc = bm_sc.loops.layers.uv.new("UVMap")
    sw_w, sw_h = 0.052, 0.026
    v0 = bm_sc.verts.new((-0.0165,  sw_w, 0.032 - sw_h))
    v1 = bm_sc.verts.new((-0.0165, -sw_w, 0.032 - sw_h))
    v2 = bm_sc.verts.new((-0.0165, -sw_w, 0.032 + sw_h))
    v3 = bm_sc.verts.new((-0.0165,  sw_w, 0.032 + sw_h))
    f_sc = bm_sc.faces.new((v0, v1, v2, v3))
    for loop, uv in zip(f_sc.loops, [(0, 0), (1, 0), (1, 1), (0, 1)]):
        loop[uv_sc].uv = uv
    me_sc = bpy.data.meshes.new("Cockpit_SW_Telemetry_Screen")
    bm_sc.to_mesh(me_sc)
    bm_sc.free()
    screen = bpy.data.objects.new("Cockpit_SW_Telemetry_Screen", me_sc)
    link_obj(screen, col, sw_body, mats['telemetry_oled'], "attached", 0.949)
    objs.append(screen)

    for r_idx, (ry, rmat) in enumerate([(-0.044, mats['btn_red']), (0.0, mats['btn_yellow']), (0.044, mats['btn_blue'])]):
        dial = create_cylinder(f"Cockpit_SW_Center_Rotary_{r_idx+1}", 0.012, 0.013,
                               (-0.016, ry, -0.028), (0, math.pi * 0.5, 0), segs=12, bevel_w=0.001)
        link_obj(dial, col, sw_body, rmat, "attached", 0.950)
        objs.append(dial)

    btn_specs = [
        ( 0.088,  0.044, mats['btn_red']),    ( 0.098,  0.018, mats['btn_yellow']),
        ( 0.092, -0.008, mats['btn_green']),  ( 0.085, -0.034, mats['btn_blue']),
        ( 0.068, -0.044, mats['btn_white']),
        (-0.088,  0.044, mats['btn_blue']),   (-0.098,  0.018, mats['btn_red']),
        (-0.092, -0.008, mats['btn_yellow']), (-0.085, -0.034, mats['btn_green']),
        (-0.068, -0.044, mats['btn_white']),
    ]
    for bi, (by, bz, bmat) in enumerate(btn_specs):
        btn = create_cylinder(f"Cockpit_SW_Button_{bi+1:02d}", 0.0068, 0.011,
                              (-0.015, by, bz), (0, math.pi * 0.5, 0), segs=12, bevel_w=0.001)
        link_obj(btn, col, sw_body, bmat, "attached", 0.951)
        objs.append(btn)

    for ti, (ty, tz) in enumerate([(0.098, 0.056), (-0.098, 0.056), (0.104, -0.048), (-0.104, -0.048)]):
        tr = create_cylinder(f"Cockpit_SW_Thumb_Encoder_{ti+1}", 0.008, 0.012,
                             (-0.013, ty, tz), (0, 0, 0), segs=12)
        link_obj(tr, col, sw_body, mats['titanium'], "attached", 0.952)
        objs.append(tr)

    # Cockpit Internal Wiring Harness + Nose Pitot Tube + Telemetry Whip Antenna
    for side, sgn in [('L', 1.0), ('R', -1.0)]:
        wpts = eval_catmull_rom([(0.65, sgn * 0.19, 0.28), (0.30, sgn * 0.21, 0.25), (-0.05, sgn * 0.19, 0.26)], 4)
        wire = create_swept_tube(f"Cockpit_Wiring_Harness_{side}", wpts, 0.008, n_seg=8)
        link_obj(wire, col, root, mats['cable_black'], "chassis", 0.74, (0, sgn * 0.8, 1.2))
        objs.append(wire)

    # Nose-top Pitot Tube Mast (authentic L-shaped F1 airspeed sensor at X = +1.34)
    pitot_pts = [(1.34, 0.0, 0.525), (1.34, 0.0, 0.615), (1.41, 0.0, 0.615)]
    pitot = create_swept_tube("Cockpit_Pitot_Tube", pitot_pts, [0.0045, 0.0038, 0.0028], n_seg=10)
    link_obj(pitot, col, root, mats['stainless_steel'], "bodywork", 0.95, (0.4, 0, 1.5))
    objs.append(pitot)

    # Telemetry Radio Antenna ahead of halo (X = +0.76)
    ant = create_cylinder("Cockpit_Telemetry_Antenna", 0.0032, 0.135, (0.76, 0.0, 0.648), (0, math.radians(-14), 0), segs=10)
    link_obj(ant, col, root, mats['carbon_gloss'], "bodywork", 0.96, (0, 0, 1.6))
    objs.append(ant)

    return objs, sw_piv


# ==============================================================================
# SECTION E: SCULPTED FERRARI SF-24 / SF-25 AERODYNAMIC BODYWORK & LIVERY
# ==============================================================================

_CACHED_RACING_FONT = None
_CACHED_FERRARI_FONT = None


def _get_racing_font():
    global _CACHED_RACING_FONT
    if _CACHED_RACING_FONT is not None:
        return _CACHED_RACING_FONT
    import os
    for path in [
        "/System/Library/Fonts/Supplemental/DIN Condensed Bold.ttf",
        "/System/Library/Fonts/Supplemental/Arial Bold Italic.ttf",
        "/System/Library/Fonts/Supplemental/Arial Black.ttf",
    ]:
        if os.path.exists(path):
            try:
                _CACHED_RACING_FONT = bpy.data.fonts.load(path, check_existing=True)
                return _CACHED_RACING_FONT
            except Exception:
                pass
    return None


def _get_ferrari_serif_font():
    """Bold slab-serif display font for iconic Ferrari rear-wing & body wordmarks."""
    global _CACHED_FERRARI_FONT
    if _CACHED_FERRARI_FONT is not None:
        return _CACHED_FERRARI_FONT
    import os
    for path in [
        "/System/Library/Fonts/Supplemental/Georgia Bold.ttf",
        "/System/Library/Fonts/Supplemental/Times New Roman Bold.ttf",
        "/System/Library/Fonts/Supplemental/Arial Black.ttf",
    ]:
        if os.path.exists(path):
            try:
                _CACHED_FERRARI_FONT = bpy.data.fonts.load(path, check_existing=True)
                return _CACHED_FERRARI_FONT
            except Exception:
                pass
    return _get_racing_font()


def create_vector_livery_text(name, text, loc, rot, size, col, parent, mat,
                              asm_order, approach, shear=0.22, extrude=0.0012,
                              rot_matrix=None, use_serif=False, char_space=1.08,
                              asm_group="attached"):
    """
    Create razor-sharp infinite-resolution motorsport typography mesh flush-mounted onto
    Ferrari bodywork — ZERO pixelation or mirroring, rigidly attached to parent panel!
    """
    fcurve = bpy.data.curves.new(name=f"{name}_Curve", type='FONT')
    fcurve.body = text
    fnt = _get_ferrari_serif_font() if use_serif else _get_racing_font()
    if fnt is not None:
        fcurve.font = fnt
    fcurve.size = size
    fcurve.align_x = 'CENTER'
    fcurve.align_y = 'CENTER'
    fcurve.shear = shear
    fcurve.space_character = char_space
    fcurve.extrude = extrude
    fcurve.bevel_depth = 0.0004
    fcurve.bevel_resolution = 1
    fcurve.resolution_u = 8

    tmp_obj = bpy.data.objects.new(name, fcurve)
    col.objects.link(tmp_obj)
    deps = bpy.context.evaluated_depsgraph_get()
    eval_obj = tmp_obj.evaluated_get(deps)
    me = bpy.data.meshes.new_from_object(eval_obj)
    me.name = f"{name}_Mesh"
    col.objects.unlink(tmp_obj)
    bpy.data.objects.remove(tmp_obj)
    bpy.data.curves.remove(fcurve)

    obj = bpy.data.objects.new(name, me)
    obj.location = loc
    if rot_matrix is not None:
        obj.rotation_euler = rot_matrix.to_euler()
    else:
        obj.rotation_euler = rot
    link_obj(obj, col, parent, mat, asm_group, asm_order, approach)
    return obj


def build_aerodynamic_bodywork(root, cols, mats):
    """
    Build every glossy Ferrari Rosso Corsa & exposed-carbon aerodynamic bodywork panel
    as separate physical, editable objects with believable wall thickness:
    - Sculpted Ferrari SF-24/SF-25 glossy red nose cone + camera pods + nose vanity stripe + #16 decal
    - 4-element curved cambered front wing + S-curved endplates + diveplanes + slot separators
    - Sculpted Ferrari undercut/downwash sidepods L/R + carbon radiator inlet cowls + yellow/white pinstripes
    - Glossy Ferrari-red engine cover (spine + flanks + bazooka shoulders + airbox fairing + shark fin
      + cooling louvre panels + T-Cam + Viking horn winglets)
    - Titanium Halo core + sculpted Ferrari-red aero Halo fairing + halo winglets
    - Sculpted Rear Diffuser + vertical strakes
    - Multi-element Rear Wing (dual beam wing + twin swan-neck pylons + spoon mainplane +
      DRS upper flap + DRS actuator pod + rounded 2024/2025 endplates + strakes)
    - Aerodynamic side mirrors & twin aero stays
    """
    col = cols['bodywork']
    objs = []

    # --------------------------------------------------------------------------
    # 1. RAZOR-THIN MULTI-ELEMENT FRONT WING (EXACT SF-24 CARBON / RED / CARBON BLOCKING!)
    # --------------------------------------------------------------------------
    fw1_stations = []
    for k in range(25):
        u = -1.0 + 2.0 * k / 24.0
        au = abs(u)
        y = u * 0.975
        x_le = 2.890 - 0.355 * (au ** 1.32)
        z_le = 0.068 + 0.036 * (au ** 1.38)
        chord = 0.255 - 0.042 * (au ** 1.6)
        fw1_stations.append({
            'y': y, 'x_le': x_le, 'z_le': z_le, 'chord': chord,
            'thickness': 0.068, 'camber': 0.052, 'aoa_deg': 4.0 + 2.0 * au, 'inverted': True,
        })
    fw_main = create_wing_element("Aero_FW_Element1_Mainplane", fw1_stations, n_profile=26)
    add_subsurf(fw_main, 1, 2)
    link_obj(fw_main, col, root, mats['carbon_gloss'], "bodywork", 0.14, (2.6, 0, -0.3))
    objs.append(fw_main)

    # Crisp white leading-edge lettering running SPANWISE along raw carbon Front Wing Mainplane (exact Photo 1 & 4!)
    for side, sgn in [('L', 1.0), ('R', -1.0)]:
        sw_a = math.radians(-16.0 * sgn)
        cs, ss = math.cos(sw_a), math.sin(sw_a)
        # Spanwise Left-to-Right from front (+X) is +Y rotated by wing sweep!
        fw1_basis = Matrix(((ss, -cs, 0.0), (cs, ss, 0.0), (0.0, 0.0, 1.0)))
        fw_dec = create_vector_livery_text(
            f"Body_Decal_FW_Main_{side}", "SCUDERIA  FERRARI",
            loc=(2.68, sgn * 0.54, 0.092), rot=(0, 0, 0), rot_matrix=fw1_basis,
            size=0.044, col=col, parent=fw_main, mat=mats['livery_white'],
            asm_order=0.15, approach=(2.6, sgn * 0.8, 0.2), shear=0.14, asm_group="attached"
        )
        objs.append(fw_dec)

    # Elements 2, 3, 4: Authentic SF-24 Alternating Ferrari Red (Elem 2) + Exposed Carbon (Elem 3 & 4)!
    flap_configs = [
        (2, 0.215, 0.018, 0.185, 0.162,  9.5, 12.5, 'ferrari_red',  0.18),
        (3, 0.360, 0.050, 0.155, 0.138, 16.0, 20.5, 'carbon_gloss', 0.22),
        (4, 0.482, 0.095, 0.132, 0.092, 22.0, 27.0, 'carbon_gloss', 0.26),
    ]
    for e_num, dx_b, dz_u, ch_in, ch_out, aoa_in, aoa_out, mkey, e_ord in flap_configs:
        for side, sgn in [('L', 1.0), ('R', -1.0)]:
            st_list = []
            for k in range(13):
                t = k / 12.0
                au = 0.068 + t * 0.907
                y = sgn * au * 0.995
                x_le = (2.890 - 0.355 * (au ** 1.32)) - dx_b * (1.0 - 0.14 * t)
                outwash_drop = 0.032 * (t ** 3) if e_num >= 3 else 0.0
                z_le = (0.068 + 0.036 * (au ** 1.38)) + dz_u - outwash_drop
                chord = ch_in + (ch_out - ch_in) * t
                aoa = aoa_in + (aoa_out - aoa_in) * t - (6.0 * (t ** 3) if e_num == 4 else 0.0)
                st_list.append({
                    'y': y, 'x_le': x_le, 'z_le': z_le, 'chord': chord,
                    'thickness': 0.064, 'camber': 0.060, 'aoa_deg': aoa, 'inverted': True,
                })
            if sgn < 0:
                st_list = list(reversed(st_list))
            flap = create_wing_element(f"Aero_FW_Element{e_num}_{side}", st_list, n_profile=24)
            add_subsurf(flap, 1, 2)
            link_obj(flap, col, root, mats[mkey], "bodywork", e_ord, (2.2, sgn * 1.4, 0.3))
            objs.append(flap)
            if e_num == 2:
                # Crisp white V-POWER lettering running SPANWISE along red Element 2 (exact Photo 1 & 4!)
                sa2, ca2 = 0.165, 0.986
                fw2_basis = Matrix(((0.0, -ca2, sa2), (1.0, 0.0, 0.0), (0.0, sa2, ca2)))
                f2_dec = create_vector_livery_text(
                    f"Body_Decal_FW_Elem2_{side}", "V-POWER",
                    loc=(2.46, sgn * 0.56, 0.116), rot=(0, 0, 0), rot_matrix=fw2_basis,
                    size=0.048, col=col, parent=flap, mat=mats['livery_white'],
                    asm_order=0.19, approach=(2.2, sgn * 1.4, 0.4), shear=0.16, asm_group="attached"
                )
                objs.append(f2_dec)

    # Razor-Thin Curved 2024/2025 Front Wing Endplates (Carbon outer / Ferrari Red inner + White Top Stripe!)
    for side, sgn in [('L', 1.0), ('R', -1.0)]:
        ep_rings = []
        ep_top_pts = []
        for k in range(10):
            t = k / 9.0
            x_f = 2.54 - t * 0.09
            x_r = 2.13 - t * 0.13
            z = 0.084 + t * 0.255
            y_base = sgn * (0.980 + 0.014 * math.sin(t * math.pi) - 0.038 * (t ** 2))
            ep_rings.append([
                (x_f, y_base - 0.0028, z), (x_f, y_base + 0.0028, z),
                (x_r, y_base + 0.0024, z), (x_r, y_base - 0.0024, z),
            ])
            if k == 9:
                ep_top_pts = [(x_f, y_base, z + 0.003), (0.5 * (x_f + x_r), y_base, z + 0.003), (x_r, y_base, z + 0.003)]
        ep = create_lofted_mesh(f"Aero_FW_Endplate_{side}", ep_rings, closed_ring=True, cap_start=True, cap_end=True)
        add_subsurf(ep, 1, 2)
        link_obj(ep, col, root, mats['carbon_gloss'], "bodywork", 0.28, (2.0, sgn * 2.2, 0.2))
        ep.data.materials.append(mats['ferrari_red'])
        for poly in ep.data.polygons:
            # Inner face painted Ferrari crimson, outer face sleek exposed raw carbon (exact Photo 1 & 4!)
            if (sgn > 0 and poly.normal.y < -0.3) or (sgn < 0 and poly.normal.y > 0.3):
                poly.material_index = 1
        objs.append(ep)

        # Crisp white racing graphic & top trim pinstripe on Front Wing Endplate!
        ep_trim = create_swept_tube(f"Aero_FW_Endplate_Trim_{side}", ep_top_pts, 0.0032, n_seg=8, oval_ratio=0.5)
        link_obj(ep_trim, col, ep, mats['livery_white'], "attached", 0.285)
        objs.append(ep_trim)

        ep_dec = create_vector_livery_text(
            f"Body_Decal_FW_Endplate_{side}", "SF-24",
            loc=(2.32, sgn * 0.992, 0.272),
            rot=(math.radians(90.0), 0.0, math.pi if sgn > 0 else 0.0),
            size=0.062, col=col, parent=ep, mat=mats['livery_white'],
            asm_order=0.29, approach=(2.0, sgn * 2.3, 0.2), shear=0.16, asm_group="attached"
        )
        objs.append(ep_dec)

        dp_pts = [(2.44, sgn * 0.996, 0.165), (2.28, sgn * 1.016, 0.215), (2.12, sgn * 1.002, 0.268)]
        dp = create_swept_tube(f"Aero_FW_Diveplane_{side}", dp_pts, 0.009, n_seg=10, oval_ratio=0.18)
        link_obj(dp, col, root, mats['carbon_gloss'], "bodywork", 0.30, (1.8, sgn * 2.4, 0.3))
        objs.append(dp)

        fp = create_box_beveled(f"Aero_FW_Endplate_Footplate_{side}", (0.42, 0.036, 0.010),
                                (2.34, sgn * 0.976, 0.078), (0, math.radians(-2.5), sgn * math.radians(-3.0)), bevel_w=0.002)
        link_obj(fp, col, root, mats['carbon_matte'], "bodywork", 0.29, (2.0, sgn * 2.3, 0.1))
        objs.append(fp)

        for ai, ay in enumerate([0.28, 0.56]):
            adj = create_cylinder(f"Aero_FW_FlapAdjuster_{side}_{ai+1}", 0.0045, 0.036,
                                  (2.38 - ay * 0.25, sgn * ay, 0.185 + ay * 0.015),
                                  (0, math.radians(38), 0), segs=10)
            link_obj(adj, col, root, mats['titanium'], "bodywork", 0.31, (2.3, sgn * 1.1, 0.6))
            objs.append(adj)

        pyl = create_aero_strut(f"Aero_FW_Nose_Pylon_{side}",
                                (2.56, sgn * 0.068, 0.120), (2.60, sgn * 0.068, 0.080),
                                chord=0.145, thickness=0.010, n_prof=12)
        link_obj(pyl, col, root, mats['carbon_gloss'], "bodywork", 0.27, (2.4, sgn * 0.4, -0.3))
        objs.append(pyl)

        for si, sy in enumerate([0.32, 0.58, 0.82]):
            for rj, (dx, dz) in enumerate([(0.22, 0.028), (0.38, 0.072)]):
                sep = create_box_beveled(f"Aero_FW_Separator_{side}_{si*2+rj+1}", (0.022, 0.003, 0.028),
                                         (2.74 - sy * 0.25 - dx, sgn * sy, 0.090 + dz), bevel_w=0.0006)
                link_obj(sep, col, root, mats['titanium'], "bodywork", 0.32, (2.2, sgn * 1.2, 0.5))
                objs.append(sep)

    # --------------------------------------------------------------------------
    # 2. CHISELED FLAT-TOPPED WEDGE FERRARI SF-24 NOSE CONE + AUTHENTIC LIVERY!
    # --------------------------------------------------------------------------
    nose_stations = [
        # (x, half_w, z_bot, z_top, exp_y, exp_z, bot_flat) -> sleek SF-24 wedge nose!
        (2.73, 0.054, 0.096, 0.130, 3.0, 2.8, 1.0),
        (2.64, 0.092, 0.098, 0.172, 3.4, 3.0, 1.4),
        (2.46, 0.122, 0.112, 0.225, 3.6, 3.2, 1.6),
        (2.22, 0.146, 0.132, 0.292, 3.8, 3.3, 1.7),
        (1.94, 0.168, 0.148, 0.372, 4.0, 3.4, 1.8),
        (1.66, 0.190, 0.128, 0.445, 4.0, 3.5, 1.8),
        (1.38, 0.222, 0.098, 0.510, 4.0, 3.6, 1.8),
        (1.10, 0.252, 0.072, 0.562, 4.0, 3.6, 1.8),
        (0.84, 0.275, 0.060, 0.594, 4.0, 3.6, 1.8),
        (0.66, 0.282, 0.058, 0.600, 4.0, 3.6, 1.8),
    ]
    nose_rings = []
    for x, hw, zb, zt, ey, ez, bf in nose_stations:
        zc = 0.5 * (zb + zt)
        rz = 0.5 * (zt - zb)
        r2d = superellipse_ring(36, hw, rz, exp_y=ey, exp_z=ez, z_center=zc, bottom_flat=bf, top_arch=0.004)
        nose_rings.append([(x, y, z) for y, z in r2d])
    nose_cone = create_lofted_mesh("Body_Ferrari_Nose_Cone", nose_rings, closed_ring=True, cap_start=True, cap_end=False)
    add_solidify(nose_cone, 0.004, offset=-1.0)
    add_subsurf(nose_cone, 1, 2)
    link_obj(nose_cone, col, root, mats['ferrari_red'], "bodywork", 0.36, (2.8, 0, 0.5))
    objs.append(nose_cone)

    naca_inlet = create_box_beveled("Body_Nose_NACA_Duct", (0.070, 0.048, 0.008), (2.63, 0.0, 0.172),
                                    (0, math.radians(14), 0), bevel_w=0.002)
    link_obj(naca_inlet, col, nose_cone, mats['carbon_matte'], "attached", 0.365)
    objs.append(naca_inlet)

    for side, sgn in [('L', 1.0), ('R', -1.0)]:
        cam_pod = create_aero_strut(f"Body_Nose_Camera_Pod_{side}",
                                    (2.06, sgn * 0.150, 0.285), (2.06, sgn * 0.232, 0.285),
                                    chord=0.082, thickness=0.022, n_prof=12)
        link_obj(cam_pod, col, nose_cone, mats['carbon_matte'], "attached", 0.37)
        objs.append(cam_pod)

    # BOLD Signature SF-24 Modena-Yellow & Crisp-White Nose Deck Double Racing Ribbons!
    for side, sgn in [('L', 1.0), ('R', -1.0)]:
        y_st_pts = eval_catmull_rom([
            (2.58, sgn * 0.076, 0.184), (2.10, sgn * 0.124, 0.324),
            (1.50, sgn * 0.172, 0.484), (0.86, sgn * 0.228, 0.594),
        ], 6)
        ystripe = create_swept_tube(f"Body_Livery_Nose_YellowStripe_{side}", y_st_pts, 0.011, n_seg=8, oval_ratio=0.14)
        link_obj(ystripe, col, nose_cone, mats['livery_yellow'], "attached", 0.372)
        objs.append(ystripe)

        w_st_pts = eval_catmull_rom([
            (2.56, sgn * 0.060, 0.189), (2.08, sgn * 0.106, 0.329),
            (1.48, sgn * 0.154, 0.489), (0.85, sgn * 0.208, 0.598),
        ], 6)
        wstripe = create_swept_tube(f"Body_Livery_Nose_WhiteStripe_{side}", w_st_pts, 0.0085, n_seg=8, oval_ratio=0.14)
        link_obj(wstripe, col, nose_cone, mats['livery_white'], "attached", 0.374)
        objs.append(wstripe)

    sa_n, ca_n = math.sin(math.radians(15.2)), math.cos(math.radians(15.2))
    nose_basis = Matrix(((0.0, -ca_n, sa_n), (1.0, 0.0, 0.0), (0.0, sa_n, ca_n)))
    nose_16 = create_vector_livery_text(
        "Body_Decal_Nose_16", "16",
        loc=(1.86, 0.0, 0.402), rot=(0, 0, 0), rot_matrix=nose_basis,
        size=0.195, col=col, parent=nose_cone, mat=mats['livery_white'],
        asm_order=0.38, approach=(2.0, 0, 1.2), asm_group="attached"
    )
    objs.append(nose_16)

    # Crisp white nose deck motorsport typography above & below #16 (exact SF-24 photo density!)
    sa_n2, ca_n2 = math.sin(math.radians(13.2)), math.cos(math.radians(13.2))
    nose_top_basis = Matrix(((0.0, -ca_n2, sa_n2), (1.0, 0.0, 0.0), (0.0, sa_n2, ca_n2)))
    objs.append(create_vector_livery_text(
        "Body_Decal_Nose_Scuderia", "SCUDERIA",
        loc=(1.50, 0.0, 0.491), rot=(0, 0, 0), rot_matrix=nose_top_basis,
        size=0.068, col=col, parent=nose_cone, mat=mats['livery_white'],
        asm_order=0.382, approach=(2.0, 0, 1.2), shear=0.18, asm_group="attached"
    ))
    objs.append(create_vector_livery_text(
        "Body_Decal_Nose_Pirelli", "PIRELLI",
        loc=(2.36, 0.0, 0.258), rot=(0, 0, 0), rot_matrix=nose_basis,
        size=0.044, col=col, parent=nose_cone, mat=mats['livery_yellow'],
        asm_order=0.384, approach=(2.0, 0, 1.2), shear=0.14, asm_group="attached"
    ))

    # Helper for UV-mapped enamel badge / alpha-cutout racing crest flush on bodywork
    def _make_shield_badge(bname, loc, rot_e, w_b, h_b, parent_obj, order_b, mat_badge=None, is_quad=False, rot_matrix=None):
        bm_sh = bmesh.new()
        uv_sh = bm_sh.loops.layers.uv.new("UVMap")
        if is_quad:
            pts_uv = [
                (-0.5, 0.5, 0.0, 1.0), (0.5, 0.5, 1.0, 1.0),
                (0.5, -0.5, 1.0, 0.0), (-0.5, -0.5, 0.0, 0.0),
            ]
        else:
            pts_uv = [
                (-0.5, 0.5, 0.0, 1.0), (0.5, 0.5, 1.0, 1.0),
                (0.5, -0.08, 1.0, 0.42), (0.28, -0.36, 0.78, 0.14),
                (0.0, -0.52, 0.5, 0.0), (-0.28, -0.36, 0.22, 0.14), (-0.5, -0.08, 0.0, 0.42),
            ]
        vs_sh = [bm_sh.verts.new((px * w_b, py * h_b, 0.0)) for px, py, _, _ in pts_uv]
        f_sh = bm_sh.faces.new(vs_sh)
        for lp, (_, _, uu, vv) in zip(f_sh.loops, pts_uv):
            lp[uv_sh].uv = (uu, vv)
        bmesh.ops.recalc_face_normals(bm_sh, faces=bm_sh.faces)
        me_sh = bpy.data.meshes.new(bname)
        bm_sh.to_mesh(me_sh); bm_sh.free()
        ob_sh = bpy.data.objects.new(bname, me_sh)
        ob_sh.location = loc
        ob_sh.rotation_euler = rot_matrix.to_euler() if rot_matrix is not None else rot_e
        if not is_quad:
            add_solidify(ob_sh, 0.0016, offset=1.0)
        link_obj(ob_sh, col, parent_obj, mat_badge or mats['shield_emblem'], "attached", order_b)
        return ob_sh

    # Authentic Scuderia Ferrari Yellow Shield (SF + Cavallino Rampante) FLUSH on Nose Tip (exact probed surface!)
    sa_tip, ca_tip = 0.280, 0.960
    nose_tip_basis = Matrix(((0.0, -ca_tip, sa_tip), (1.0, 0.0, 0.0), (0.0, sa_tip, ca_tip)))
    objs.append(_make_shield_badge("Body_Emblem_Nose_Shield", (2.507, 0.0, 0.220),
                                   (0, 0, 0), 0.062, 0.078, nose_cone, 0.386, rot_matrix=nose_tip_basis))
    # Bold Yellow/Red Scalloped Shell Crest FLUSH on Nose Top (exact probed surface + upright facing front!)
    sa_sh, ca_sh = 0.272, 0.962
    nose_shell_basis = Matrix(((0.0, -ca_sh, sa_sh), (1.0, 0.0, 0.0), (0.0, sa_sh, ca_sh)))
    objs.append(_make_shield_badge("Body_Emblem_Nose_Shell", (2.134, 0.0, 0.326),
                                   (0, 0, 0), 0.145, 0.145, nose_cone, 0.388,
                                   mat_badge=mats['shell_crest'], is_quad=True, rot_matrix=nose_shell_basis))
    # Flank Scuderia Ferrari Shields + Crisp White Cockpit-Cheek Typography (exact Photo 1 & 4!)
    for side, sgn in [('L', 1.0), ('R', -1.0)]:
        objs.append(_make_shield_badge(f"Body_Emblem_Flank_Shield_{side}", (0.94, sgn * 0.281, 0.452),
                                       (math.radians(90.0), 0.0, math.radians(180.0 if sgn > 0 else 0.0)),
                                       0.082, 0.104, nose_cone, 0.390))
        objs.append(create_vector_livery_text(
            f"Body_Decal_Nose_Flank_{side}", "SCUDERIA  FERRARI",
            loc=(1.28, sgn * 0.238, 0.422),
            rot=(math.radians(90.0), math.radians(-11.0 if sgn > 0 else 11.0),
                 math.radians(171.0 if sgn > 0 else 9.0)),
            size=0.044, col=col, parent=nose_cone, mat=mats['livery_white'],
            asm_order=0.392, approach=(1.3, sgn * 1.0, 0.5), shear=0.14, asm_group="attached"
        ))

    # Multi-Prong Titanium Pitot-Tube Airspeed Sensor Mast atop Nose Deck
    bm_pit = bmesh.new()
    bmesh.ops.create_cone(bm_pit, cap_ends=True, cap_tris=False, segments=8,
                          radius1=0.0032, radius2=0.0022, depth=0.082,
                          matrix=Matrix.Translation((0, 0, 0.041)))
    for pz in (0.056, 0.072, 0.082):
        bmesh.ops.create_cone(bm_pit, cap_ends=True, cap_tris=False, segments=8,
                              radius1=0.0016, radius2=0.0012, depth=0.048,
                              matrix=Matrix.Translation((0.022, 0, pz)) @ Matrix.Rotation(math.pi * 0.5, 4, 'Y'))
    bmesh.ops.recalc_face_normals(bm_pit, faces=bm_pit.faces)
    me_pit = bpy.data.meshes.new("Aero_Nose_Pitot_Rake")
    bm_pit.to_mesh(me_pit); bm_pit.free(); set_smooth(me_pit)
    pitot = bpy.data.objects.new("Aero_Nose_Pitot_Rake", me_pit)
    pitot.location = (1.36, 0.0, 0.514)
    link_obj(pitot, col, nose_cone, mats['titanium'], "attached", 0.394)
    objs.append(pitot)

    # Crisp Dark Recessed Panel-Gap Seam Collar at Removable Nose-to-Monocoque Bulkhead (X = +0.76)
    seam_rings = []
    for sx in (0.768, 0.752):
        r2d = superellipse_ring(32, 0.281, 0.268, exp_y=4.0, exp_z=3.6, z_center=0.330, bottom_flat=1.8, top_arch=0.004)
        seam_rings.append([(sx, y, z) for y, z in r2d])
    nose_seam = create_lofted_mesh("Body_Nose_Panel_Seam", seam_rings, closed_ring=True, cap_start=False, cap_end=False)
    link_obj(nose_seam, col, nose_cone, mats['carbon_matte'], "attached", 0.396)
    objs.append(nose_seam)

    # Dramatic Two-Tone Ferrari-Red Upper Cockpit Side Fairings (extends seamlessly back into Engine Cover!)
    cockpit_red_stations = [
        ( 0.76, 0.278, 0.205, 0.596),
        ( 0.50, 0.284, 0.235, 0.596),
        ( 0.20, 0.286, 0.265, 0.606),
        (-0.08, 0.288, 0.275, 0.665),
        (-0.24, 0.296, 0.280, 0.675),
    ]
    for side, sgn in [('L', 1.0), ('R', -1.0)]:
        cr_rings = []
        for x, hw, zb, zt in cockpit_red_stations:
            ring = []
            for k in range(11):
                t = k / 10.0
                z = zb + (zt - zb) * t
                y = sgn * (hw + 0.006 * math.sin(t * math.pi) - 0.012 * (t ** 2))
                ring.append((x, y, z))
            cr_rings.append(ring)
        c_cheek = create_lofted_mesh(f"Body_Cockpit_Fairing_{side}", cr_rings, closed_ring=False, cap_start=False, cap_end=False)
        add_solidify(c_cheek, 0.004, offset=-sgn)
        add_subsurf(c_cheek, 1, 2)
        link_obj(c_cheek, col, root, mats['ferrari_red'], "bodywork", 0.42, (0, sgn * 1.8, 0.8))
        objs.append(c_cheek)

        # Crisp white Venturi Floor-Edge livery wordmark on exposed carbon floor flank (exact Photo 1 & 4 VGW spot!)
        fl_dec = create_vector_livery_text(
            f"Body_Decal_FloorEdge_{side}", "MARANELLO",
            loc=(0.48, sgn * 0.802, 0.082),
            rot=(math.radians(82.0 if sgn > 0 else 98.0), 0.0, math.pi if sgn > 0 else 0.0),
            size=0.056, col=col, parent=root, mat=mats['livery_white'],
            asm_order=0.08, approach=(0.4, sgn * 1.6, -0.3), shear=0.18, asm_group="bodywork"
        )
        objs.append(fl_dec)

    # --------------------------------------------------------------------------
    # 3. CHISELED SWEPT-LEADING-EDGE FERRARI SF-24 / SF-25 SCULPTED SIDEPODS (L & R)
    # --------------------------------------------------------------------------
    for side, sgn in [('L', 1.0), ('R', -1.0)]:
        sp_stations = [
            ( 0.72, 0.280, 0.680, 0.640, 0.385, 0.495, 0.526, 0.000, 0.24),
            ( 0.58, 0.278, 0.742, 0.500, 0.265, 0.496, 0.536, 0.010, 0.16),
            ( 0.38, 0.274, 0.772, 0.445, 0.145, 0.486, 0.532, 0.026, 0.08),
            ( 0.14, 0.272, 0.775, 0.545, 0.115, 0.466, 0.512, 0.044, 0.02),
            (-0.14, 0.268, 0.742, 0.572, 0.105, 0.420, 0.468, 0.052, 0.00),
            (-0.46, 0.258, 0.668, 0.520, 0.098, 0.360, 0.405, 0.046, 0.00),
            (-0.78, 0.242, 0.558, 0.435, 0.094, 0.302, 0.342, 0.030, 0.00),
            (-1.10, 0.220, 0.422, 0.340, 0.096, 0.256, 0.286, 0.016, 0.00),
            (-1.40, 0.195, 0.292, 0.250, 0.105, 0.216, 0.236, 0.005, 0.00),
            (-1.60, 0.175, 0.226, 0.200, 0.115, 0.194, 0.208, 0.000, 0.00),
        ]
        sp_rings = []
        for x, yin, ysh, ylo, zb, zblt, zt, sc, sw in sp_stations:
            ymid = 0.5 * (yin + ysh)
            pts_2d = [
                (yin, zt - 0.02),
                (yin, 0.5 * (zb + zt)),
                (yin, zb + 0.01),
                (yin + (ylo - yin) * 0.45, zb),
                (ylo, zb + 0.015),
                (ylo + (ysh - ylo) * 0.22, zb + (zblt - zb) * 0.35),
                (ylo + (ysh - ylo) * 0.62, zb + (zblt - zb) * 0.72),
                (ysh, zblt - 0.024),
                (ysh + 0.006, zblt),
                (ysh - 0.018, zt - 0.008),
                (ysh - (ysh - yin) * 0.24, zt - sc * 0.55),
                (ymid, zt - sc),
                (yin + (ysh - yin) * 0.26, zt - sc * 0.65),
                (yin + 0.035, zt - 0.005),
            ]
            ring = []
            for py, pz in pts_2d:
                y_frac = max(0.0, min(1.0, (py - yin) / max(ysh - yin, 0.01)))
                x_local = x - sw * (y_frac ** 1.35)
                ring.append((x_local, sgn * py, pz))
            if sgn < 0:
                ring = list(reversed(ring))
            sp_rings.append(ring)

        sp_obj = create_lofted_mesh(f"Body_Ferrari_Sidepod_{side}", sp_rings,
                                    closed_ring=True, cap_start=False, cap_end=True)
        add_solidify(sp_obj, 0.004, offset=-1.0)
        add_subsurf(sp_obj, 1, 2)
        link_obj(sp_obj, col, root, mats['ferrari_red'], "bodywork", 0.50, (0.3, sgn * 2.5, 0.4))
        objs.append(sp_obj)

        # Swept Matte-Carbon Trapezoidal Shark-Mouth Overbite Radiator Intake Lip
        inlet_rings = [
            [(0.73, sgn * 0.295, 0.520), (0.51, sgn * 0.655, 0.508), (0.48, sgn * 0.635, 0.432), (0.68, sgn * 0.290, 0.425)],
            [(0.64, sgn * 0.290, 0.512), (0.44, sgn * 0.655, 0.500), (0.42, sgn * 0.625, 0.415), (0.62, sgn * 0.290, 0.405)],
            [(0.46, sgn * 0.290, 0.490), (0.34, sgn * 0.625, 0.478), (0.34, sgn * 0.600, 0.395), (0.46, sgn * 0.290, 0.385)],
        ]
        if sgn < 0:
            inlet_rings = [list(reversed(r)) for r in inlet_rings]
        inlet = create_lofted_mesh(f"Aero_Sidepod_Intake_Cowl_{side}", inlet_rings,
                                   closed_ring=True, cap_start=False, cap_end=True)
        add_solidify(inlet, 0.0045)
        link_obj(inlet, col, sp_obj, mats['carbon_matte'], "attached", 0.52)
        objs.append(inlet)

        # BOLD Signature SF-24 Yellow & White Sweeping Sidepod Double Ribbons (exact Photo 1 & 4 signature!)
        sp_y_pts = eval_catmull_rom([
            (0.47, sgn * 0.728, 0.494), (0.14, sgn * 0.783, 0.466),
            (-0.38, sgn * 0.694, 0.376), (-0.92, sgn * 0.505, 0.284), (-1.36, sgn * 0.312, 0.222),
        ], 6)
        sp_ystr = create_swept_tube(f"Body_Livery_Sidepod_YellowStripe_{side}", sp_y_pts, 0.015, n_seg=8, oval_ratio=0.16)
        link_obj(sp_ystr, col, sp_obj, mats['livery_yellow'], "attached", 0.53)
        objs.append(sp_ystr)

        sp_w_pts = eval_catmull_rom([
            (0.47, sgn * 0.731, 0.472), (0.14, sgn * 0.786, 0.443),
            (-0.38, sgn * 0.696, 0.354), (-0.92, sgn * 0.507, 0.264), (-1.36, sgn * 0.315, 0.205),
        ], 6)
        sp_wstr = create_swept_tube(f"Body_Livery_Sidepod_WhiteStripe_{side}", sp_w_pts, 0.012, n_seg=8, oval_ratio=0.16)
        link_obj(sp_wstr, col, sp_obj, mats['livery_white'], "attached", 0.535)
        objs.append(sp_wstr)

        # Iconic Yellow/Red Scalloped Shell Crest on Forward Sidepod Flank (zero overlap with FERRARI from any angle!)
        objs.append(_make_shield_badge(
            f"Body_Emblem_Sidepod_Shell_{side}",
            (0.24, sgn * 0.750, 0.340),
            (math.radians(78.0 if sgn > 0 else 102.0), math.radians(-4.0 if sgn > 0 else 4.0),
             math.radians(176.0 if sgn > 0 else 4.0)),
            0.172, 0.172, sp_obj, 0.54, mat_badge=mats['shell_crest'], is_quad=True
        ))

        # Crisp white motorsport livery wordmarks cleanly spaced behind Shell Crest!
        rot_z = math.radians(164.0) if sgn > 0 else math.radians(16.0)
        tilt_x = math.radians(78.0 if sgn > 0 else 102.0)
        sp_dec = create_vector_livery_text(
            f"Body_Decal_Sidepod_{side}", "FERRARI",
            loc=(-0.28, sgn * 0.692, 0.300),
            rot=(tilt_x, math.radians(-8.0 if sgn > 0 else 8.0), rot_z),
            size=0.088, col=col, parent=sp_obj, mat=mats['livery_white'],
            asm_order=0.55, approach=(0, sgn * 2.8, 0.4), use_serif=True, shear=0.12, asm_group="attached"
        )
        objs.append(sp_dec)

        sp_dec2 = create_vector_livery_text(
            f"Body_Decal_Sidepod_Sub_{side}", "CORSE  CLIENTI",
            loc=(-0.34, sgn * 0.650, 0.222),
            rot=(tilt_x, math.radians(-8.0 if sgn > 0 else 8.0), rot_z),
            size=0.042, col=col, parent=sp_obj, mat=mats['livery_white'],
            asm_order=0.555, approach=(0, sgn * 2.8, 0.3), shear=0.16, asm_group="attached"
        )
        objs.append(sp_dec2)

    # --------------------------------------------------------------------------
    # 4. TAUT SHRINK-WRAPPED FERRARI SF-24 ENGINE COVER, TRIANGULAR AIRBOX & SHARK FIN
    #    (NO bulbous whale hump! Crisp triangular roll hoop + sculpted recessed louver troughs!)
    # --------------------------------------------------------------------------
    ec_stations = [
        # (x, y_base, y_shelf, y_top_peak, z_bot, z_shelf, z_top)
        (-0.02, 0.284, 0.268, 0.140, 0.22, 0.56, 0.655),  # Seamless flush blend from cockpit coaming!
        (-0.14, 0.288, 0.265, 0.095, 0.18, 0.62, 0.855),  # Sleek narrow triangular roll-hoop rise
        (-0.24, 0.295, 0.275, 0.068, 0.16, 0.64, 0.945),  # Crisp Ferrari triangular airbox peak!
        (-0.48, 0.310, 0.298, 0.052, 0.16, 0.62, 0.915),  # Taut bazooka cooling shoulders over V6 heads
        (-0.80, 0.305, 0.290, 0.042, 0.16, 0.57, 0.825),
        (-1.14, 0.278, 0.260, 0.036, 0.17, 0.51, 0.725),
        (-1.48, 0.228, 0.205, 0.032, 0.19, 0.45, 0.618),
        (-1.76, 0.168, 0.145, 0.028, 0.23, 0.41, 0.530),
        (-1.95, 0.122, 0.105, 0.025, 0.28, 0.38, 0.482),  # Tight rear hot-air cooling exit!
    ]
    ec_rings = []
    for x, yb, ysh, ytop, zb, zsh, zt in ec_stations:
        # Sculpted taut gull-wing / triangular cross-section (16 points -> crisp triangular spine + muscular shelf!)
        pts_2d = [
            (0.0, zt),
            (ytop, zt - 0.022),
            (ytop + (ysh - ytop) * 0.42, zsh + (zt - zsh) * 0.45),  # Taut flat/concave dorsal slope!
            (ysh * 0.92, zsh + 0.035),
            (ysh, zsh),                                             # Crisp bazooka shelf shoulder!
            (yb, 0.5 * (zb + zsh)),
            (yb * 0.95, zb + 0.02),
            (0.0, zb),
            (-yb * 0.95, zb + 0.02),
            (-yb, 0.5 * (zb + zsh)),
            (-ysh, zsh),
            (-ysh * 0.92, zsh + 0.035),
            (-(ytop + (ysh - ytop) * 0.42), zsh + (zt - zsh) * 0.45),
            (-ytop, zt - 0.022),
        ]
        ec_rings.append([(x, py, pz) for py, pz in pts_2d])
    eng_cover = create_lofted_mesh("Body_Ferrari_Engine_Cover", ec_rings,
                                   closed_ring=True, cap_start=False, cap_end=False)
    add_solidify(eng_cover, 0.004, offset=-1.0)
    add_subsurf(eng_cover, 1, 2)
    link_obj(eng_cover, col, root, mats['ferrari_red'], "bodywork", 0.64, (-0.3, 0, 2.4))
    objs.append(eng_cover)

    # Signature SF-24 Sweeping White & Yellow Shoulder Ribbon along Engine Cover + Crisp SCUDERIA Wordmark!
    for side, sgn in [('L', 1.0), ('R', -1.0)]:
        ec_y_pts = eval_catmull_rom([
            (-0.20, sgn * 0.292, 0.635), (-0.56, sgn * 0.305, 0.610),
            (-1.08, sgn * 0.270, 0.525), (-1.56, sgn * 0.195, 0.438),
        ], 5)
        ec_ystr = create_swept_tube(f"Body_Livery_EngCover_YellowStripe_{side}", ec_y_pts, 0.011, n_seg=8, oval_ratio=0.18)
        link_obj(ec_ystr, col, eng_cover, mats['livery_yellow'], "attached", 0.642)
        objs.append(ec_ystr)

        ec_w_pts = eval_catmull_rom([
            (-0.20, sgn * 0.295, 0.618), (-0.56, sgn * 0.308, 0.593),
            (-1.08, sgn * 0.273, 0.508), (-1.56, sgn * 0.198, 0.422),
        ], 5)
        ec_wstr = create_swept_tube(f"Body_Livery_EngCover_WhiteStripe_{side}", ec_w_pts, 0.0085, n_seg=8, oval_ratio=0.18)
        link_obj(ec_wstr, col, eng_cover, mats['livery_white'], "attached", 0.644)
        objs.append(ec_wstr)

        objs.append(create_vector_livery_text(
            f"Body_Decal_EngCover_{side}", "SCUDERIA",
            loc=(-0.82, sgn * 0.305, 0.505),
            rot=(math.radians(85.0 if sgn > 0 else 95.0), math.radians(-10.0 if sgn > 0 else 10.0),
                 math.radians(171.0 if sgn > 0 else 9.0)),
            size=0.056, col=col, parent=eng_cover, mat=mats['livery_white'],
            asm_order=0.646, approach=(0, sgn * 1.4, 2.2), shear=0.14, asm_group="attached"
        ))

    # TRUE HOLLOW SCULPTED MATTE-CARBON TRIANGULAR FERRARI SF-24 AIRBOX INTAKE SCOOP + SPLITTER!
    ab_rings = [
        [(-0.155, -0.096, 0.780), (-0.155, 0.096, 0.780), (-0.155, 0.056, 0.938), (-0.155, -0.056, 0.938)],
        [(-0.220, -0.098, 0.778), (-0.220, 0.098, 0.778), (-0.220, 0.058, 0.942), (-0.220, -0.058, 0.942)],
        [(-0.360, -0.084, 0.774), (-0.360, 0.084, 0.774), (-0.360, 0.044, 0.916), (-0.360, -0.044, 0.916)],
    ]
    airbox_lip = create_lofted_mesh("Aero_Airbox_Intake_Lip", ab_rings, closed_ring=True, cap_start=False, cap_end=True)
    add_solidify(airbox_lip, 0.005)
    add_subsurf(airbox_lip, 1, 2)
    link_obj(airbox_lip, col, eng_cover, mats['carbon_matte'], "attached", 0.65)
    objs.append(airbox_lip)

    ab_throat = create_box_beveled("Aero_Airbox_Dark_Throat", (0.015, 0.165, 0.135), (-0.255, 0.0, 0.855), bevel_w=0.002)
    link_obj(ab_throat, col, airbox_lip, mats['alcantara'], "attached", 0.652)
    objs.append(ab_throat)
    ab_split = create_box_beveled("Aero_Airbox_Center_Splitter", (0.115, 0.012, 0.140), (-0.210, 0.0, 0.858), bevel_w=0.002)
    link_obj(ab_split, col, airbox_lip, mats['carbon_gloss'], "attached", 0.654)
    objs.append(ab_split)

    # Razor-Thin 4mm Dorsal Shark Fin
    sf_rings = [
        [(-0.42, -0.004, 0.87), (-0.42, 0.004, 0.87), (-0.42, 0.002, 0.925), (-0.42, -0.002, 0.925)],
        [(-0.98, -0.004, 0.75), (-0.98, 0.004, 0.75), (-0.98, 0.002, 0.895), (-0.98, -0.002, 0.895)],
        [(-1.48, -0.003, 0.60), (-1.48, 0.003, 0.60), (-1.48, 0.002, 0.825), (-1.48, -0.002, 0.825)],
        [(-1.76, -0.003, 0.50), (-1.76, 0.003, 0.50), (-1.76, 0.002, 0.680), (-1.76, -0.002, 0.680)],
    ]
    shark_fin = create_lofted_mesh("Body_Ferrari_Shark_Fin", sf_rings, closed_ring=True, cap_start=True, cap_end=True)
    add_bevel(shark_fin, 0.001, 2)
    link_obj(shark_fin, col, root, mats['ferrari_red'], "bodywork", 0.68, (-0.2, 0, 2.6))
    objs.append(shark_fin)

    for idx, (fx1, fx2, m_key) in enumerate([
        (-0.55, -0.82, 'livery_green'),
        (-0.82, -1.09, 'livery_white'),
        (-1.09, -1.36, 'livery_red_stripe'),
    ]):
        tri = create_box_beveled(f"Body_Livery_Italian_Tricolor_{idx+1}", (fx1 - fx2, 0.006, 0.014),
                                 (0.5 * (fx1 + fx2), 0.0, 0.902 - idx * 0.022), (0, math.radians(-5.5), 0), bevel_w=0.0006)
        link_obj(tri, col, shark_fin, mats[m_key], "attached", 0.685 + idx * 0.002)
        objs.append(tri)

    for side, sgn in [('L', 1.0), ('R', -1.0)]:
        rot_z = math.pi if sgn > 0 else 0.0
        sf_16 = create_vector_livery_text(
            f"Body_Decal_SharkFin_16_{side}", "16",
            loc=(-1.16, sgn * 0.005, 0.795), rot=(math.pi * 0.5, 0.0, rot_z),
            size=0.142, col=col, parent=shark_fin, mat=mats['livery_white'],
            asm_order=0.69, approach=(0, sgn * 0.8, 2.5), asm_group="attached"
        )
        objs.append(sf_16)

    # Signature Recessed Matte-Carbon Ferrari SF-24 Dorsal Cooling Louvre Bay + 8 Crisp Gill Blades!
    for side, sgn in [('L', 1.0), ('R', -1.0)]:
        bay_rings = []
        for k_b in range(6):
            tb = k_b / 5.0
            bx = -0.43 - tb * 0.74
            by = sgn * (0.165 - tb * 0.032)
            bz = 0.762 - tb * 0.158
            bay_rings.append([
                (bx, by - sgn * 0.038, bz + 0.038),
                (bx, by + sgn * 0.038, bz - 0.036),
                (bx, by + sgn * 0.034, bz - 0.042),
                (bx, by - sgn * 0.042, bz + 0.032),
            ])
        if sgn < 0:
            bay_rings = [list(reversed(r)) for r in bay_rings]
        lbay = create_lofted_mesh(f"Aero_Cooling_Louvre_Bay_{side}", bay_rings, closed_ring=True, cap_start=True, cap_end=True)
        link_obj(lbay, col, eng_cover, mats['alcantara'], "attached", 0.695)
        objs.append(lbay)

        for g_idx in range(8):
            t_g = g_idx / 7.0
            gx = -0.46 - t_g * 0.68
            gy = sgn * (0.168 - t_g * 0.030)
            gz = 0.758 - t_g * 0.148
            gill = create_box_beveled(f"Aero_Cooling_Louvre_{side}_{g_idx+1:02d}", (0.018, 0.092, 0.004),
                                      (gx, gy, gz), (sgn * math.radians(-48), math.radians(-12), sgn * math.radians(8)),
                                      bevel_w=0.0006)
            link_obj(gill, col, eng_cover, mats['carbon_gloss'], "attached", 0.70 + g_idx * 0.002)
            objs.append(gill)

        horn_pts = [(-0.24, sgn * 0.105, 0.72), (-0.28, sgn * 0.175, 0.715), (-0.34, sgn * 0.170, 0.685)]
        horn = create_swept_tube(f"Aero_RollHoop_Winglet_{side}", horn_pts, 0.007, n_seg=8, oval_ratio=0.22)
        link_obj(horn, col, eng_cover, mats['carbon_matte'], "attached", 0.71)
        objs.append(horn)

    tcam_mast = create_aero_strut("Aero_TCam_Mast", (-0.28, 0.0, 0.935), (-0.30, 0.0, 1.050),
                                  chord=0.070, thickness=0.012, n_prof=10)
    link_obj(tcam_mast, col, root, mats['carbon_matte'], "bodywork", 0.72, (0, 0, 2.8))
    objs.append(tcam_mast)

    tcam_bar = create_aero_strut("Aero_TCam_Pod", (-0.29, -0.125, 1.050), (-0.29, 0.125, 1.050),
                                 chord=0.048, thickness=0.018, n_prof=12)
    link_obj(tcam_bar, col, root, mats['carbon_matte'], "bodywork", 0.73, (0, 0, 2.9))
    objs.append(tcam_bar)
    for side, sgn in [('L', 1.0), ('R', -1.0)]:
        lens = create_cylinder(f"Aero_TCam_Lens_{side}", 0.0075, 0.008, (-0.268, sgn * 0.115, 1.050),
                               (0.0, math.pi * 0.5, 0.0), segs=14)
        link_obj(lens, col, tcam_bar, mats['mirror_chrome'], "attached", 0.732)
        objs.append(lens)

    # --------------------------------------------------------------------------
    # 5. TITANIUM HALO SAFETY STRUCTURE + SLEEK FERRARI-RED & CARBON FAIRING
    # --------------------------------------------------------------------------
    halo_pylon_pts = eval_catmull_rom([(0.64, 0.0, 0.585), (0.55, 0.0, 0.682), (0.43, 0.0, 0.766)], 6)
    halo_pylon = create_swept_tube("Chassis_Halo_Front_Pylon", halo_pylon_pts, 0.015, n_seg=16, oval_ratio=1.55)
    link_obj(halo_pylon, col, root, mats['titanium'], "bodywork", 0.88, (0.6, 0, 2.2))
    objs.append(halo_pylon)

    halo_hoop_pts = eval_catmull_rom([
        (-0.18, -0.256, 0.650), (0.04, -0.264, 0.724), (0.28, -0.218, 0.760),
        (0.43, 0.000, 0.768),
        (0.28, 0.218, 0.760), (0.04, 0.264, 0.724), (-0.18, 0.256, 0.650),
    ], 7)
    halo_core = create_swept_tube("Chassis_Halo_Titanium_Hoop", halo_hoop_pts, 0.020, n_seg=18, oval_ratio=0.80)
    link_obj(halo_core, col, root, mats['titanium'], "bodywork", 0.89, (0, 0, 2.4))
    objs.append(halo_core)

    halo_fairing = create_swept_tube("Body_Ferrari_Halo_Fairing", halo_hoop_pts, 0.0235, n_seg=18, oval_ratio=0.70)
    halo_fairing.location = (0.002, 0.0, 0.003)
    link_obj(halo_fairing, col, root, mats['ferrari_red'], "bodywork", 0.90, (0, 0, 2.6))
    objs.append(halo_fairing)

    for side, sgn in [('L', 1.0), ('R', -1.0)]:
        hw_pts = [(0.16, sgn * 0.242, 0.762), (0.02, sgn * 0.272, 0.748), (-0.12, sgn * 0.265, 0.698)]
        hw = create_swept_tube(f"Aero_Halo_Winglet_{side}", hw_pts, 0.009, n_seg=8, oval_ratio=0.20)
        link_obj(hw, col, halo_fairing, mats['carbon_matte'], "attached", 0.905)
        objs.append(hw)
        objs.append(create_vector_livery_text(
            f"Body_Decal_Halo_{side}", "FERRARI",
            loc=(0.14, sgn * 0.272, 0.742),
            rot=(math.radians(90.0), math.radians(10.0 if sgn > 0 else -10.0),
                 math.radians(164.0 if sgn > 0 else 16.0)),
            size=0.028, col=col, parent=halo_fairing, mat=mats['livery_white'],
            asm_order=0.908, approach=(0, sgn * 1.1, 2.5), use_serif=True, shear=0.10, asm_group="attached"
        ))

    # --------------------------------------------------------------------------
    # 6. SLEEK SWEPT HOLLOW AERODYNAMIC SIDE MIRRORS + REAL MIRROR GLASS
    # --------------------------------------------------------------------------
    for side, sgn in [('L', 1.0), ('R', -1.0)]:
        m_rings = [
            [(0.55, sgn * 0.455, 0.568), (0.50, sgn * 0.598, 0.574), (0.50, sgn * 0.588, 0.612), (0.55, sgn * 0.460, 0.608)],
            [(0.49, sgn * 0.448, 0.564), (0.45, sgn * 0.608, 0.570), (0.45, sgn * 0.598, 0.618), (0.49, sgn * 0.454, 0.614)],
            [(0.44, sgn * 0.455, 0.566), (0.41, sgn * 0.602, 0.572), (0.41, sgn * 0.594, 0.616), (0.44, sgn * 0.460, 0.612)],
        ]
        if sgn < 0:
            m_rings = [list(reversed(r)) for r in m_rings]
        mirror = create_lofted_mesh(f"Body_Side_Mirror_{side}", m_rings, closed_ring=True, cap_start=True, cap_end=False)
        add_solidify(mirror, 0.0035)
        add_bevel(mirror, 0.0025, 2)
        link_obj(mirror, col, root, mats['ferrari_red'], "bodywork", 0.92, (0.3, sgn * 1.9, 1.2))
        objs.append(mirror)

        mglass = create_box_beveled(f"Body_Side_Mirror_Glass_{side}", (0.003, 0.132, 0.036),
                                    (0.435, sgn * 0.526, 0.591), (0, 0, sgn * math.radians(-16)), bevel_w=0.001)
        link_obj(mglass, col, mirror, mats['mirror_chrome'], "attached", 0.925)
        objs.append(mglass)

        st1 = create_aero_strut(f"Aero_Mirror_Stay_Inboard_{side}",
                                (0.48, sgn * 0.28, 0.576), (0.48, sgn * 0.46, 0.590), chord=0.042, thickness=0.005)
        link_obj(st1, col, mirror, mats['carbon_matte'], "attached", 0.922)
        objs.append(st1)

        st2 = create_aero_strut(f"Aero_Mirror_Stay_Vertical_{side}",
                                (0.47, sgn * 0.53, 0.515), (0.47, sgn * 0.53, 0.570), chord=0.040, thickness=0.005)
        link_obj(st2, col, mirror, mats['carbon_matte'], "attached", 0.924)
        objs.append(st2)

    # --------------------------------------------------------------------------
    # 7. COMPLEX GROUND-EFFECT REAR DIFFUSER (Assembles first in Scene 6!)
    # --------------------------------------------------------------------------
    diff_rings = []
    for x, hw, z_floor, z_ramp in [
        (-1.45, 0.52, 0.036, 0.048), (-1.68, 0.52, 0.036, 0.095),
        (-1.92, 0.52, 0.036, 0.175), (-2.12, 0.51, 0.036, 0.255), (-2.22, 0.50, 0.036, 0.295),
    ]:
        pts = []
        for k in range(18):
            u = -1.0 + 2.0 * k / 17.0
            y = u * hw
            keel_dip = 0.065 * math.exp(-((u / 0.22) ** 2)) * ((z_ramp - 0.04) / 0.25)
            pts.append((x, y, z_ramp - keel_dip))
        diff_rings.append(pts)
    diffuser = create_lofted_mesh("Aero_Rear_Diffuser_Shell", diff_rings, closed_ring=False, cap_start=False, cap_end=False)
    add_solidify(diffuser, 0.005)
    add_subsurf(diffuser, 1, 2)
    link_obj(diffuser, col, root, mats['carbon_matte'], "bodywork", 0.02, (-2.2, 0, -0.5))
    objs.append(diffuser)

    for side, sgn in [('L', 1.0), ('R', -1.0)]:
        for d_idx, dy in enumerate([0.19, 0.38]):
            st_rings = [
                [(-1.55, sgn * dy - 0.003, 0.040), (-1.55, sgn * dy + 0.003, 0.040),
                 (-1.55, sgn * dy + 0.0025, 0.072), (-1.55, sgn * dy - 0.0025, 0.072)],
                [(-1.88, sgn * dy - 0.003, 0.045), (-1.88, sgn * dy + 0.003, 0.045),
                 (-1.88, sgn * dy + 0.0025, 0.165), (-1.88, sgn * dy - 0.0025, 0.165)],
                [(-2.21, sgn * dy - 0.003, 0.055), (-2.21, sgn * dy + 0.003, 0.055),
                 (-2.21, sgn * dy + 0.0025, 0.285), (-2.21, sgn * dy - 0.0025, 0.285)],
            ]
            strake = create_lofted_mesh(f"Aero_Diffuser_Strake_{side}_{d_idx+1}", st_rings,
                                        closed_ring=True, cap_start=True, cap_end=True)
            link_obj(strake, col, diffuser, mats['carbon_matte'], "attached", 0.04)
            objs.append(strake)

    # --------------------------------------------------------------------------
    # 8. AUTHENTIC SF-24 REAR WING: SINGLE SWAN-NECK PYLON, RED MAINPLANE,
    #    RAW CARBON DRS FLAP WITH ICONIC BOLD WHITE "Ferrari" WORDMARK!
    # --------------------------------------------------------------------------
    for bw_idx, (bx, bz, ch, aoa) in enumerate([(-2.18, 0.305, 0.20, 14.0), (-2.33, 0.385, 0.17, 24.0)]):
        bw_st = []
        for k in range(13):
            u = -1.0 + 2.0 * k / 12.0
            bw_st.append({
                'y': u * 0.475, 'x_le': bx, 'z_le': bz + 0.015 * (u * u),
                'chord': ch, 'thickness': 0.068, 'camber': 0.070, 'aoa_deg': aoa, 'inverted': True,
            })
        bw = create_wing_element(f"Aero_Beam_Wing_Elem{bw_idx+1}", bw_st, n_profile=20)
        add_subsurf(bw, 1, 2)
        link_obj(bw, col, root, mats['carbon_matte'], "bodywork", 0.74 + bw_idx * 0.01, (-2.5, 0, 0.2))
        objs.append(bw)

    # Iconic Ferrari SF-24 SINGLE Central Carbon Swan-Neck Rear Wing Pylon (exact Photos 1, 2, 4!)
    sn_pts = eval_catmull_rom([
        (-1.88, 0.0, 0.425), (-2.00, 0.0, 0.595),
        (-2.06, 0.0, 0.748), (-2.24, 0.0, 0.736),
    ], 8)
    sn = create_swept_tube("Aero_RW_SwanNeck_Pylon_Center", sn_pts, [0.022, 0.020, 0.017, 0.014], n_seg=14, oval_ratio=0.28)
    link_obj(sn, col, root, mats['carbon_matte'], "bodywork", 0.76, (-2.0, 0.0, 1.5))
    objs.append(sn)

    # Ferrari Satin-Red Spoon Mainplane (matches Photo 1 & 4 lower crimson plane under black DRS flap!)
    rw1_st = []
    for k in range(21):
        u = -1.0 + 2.0 * k / 20.0
        au = abs(u)
        z_spoon = 0.672 + 0.052 * (au ** 1.8)
        chord = 0.360 - 0.052 * (au ** 2.0)
        rw1_st.append({
            'y': u * 0.498, 'x_le': -2.14 - 0.025 * (au ** 2), 'z_le': z_spoon,
            'chord': chord, 'thickness': 0.072, 'camber': 0.088, 'aoa_deg': 16.0 - 3.5 * au, 'inverted': True,
        })
    rw_main = create_wing_element("Aero_RW_Mainplane", rw1_st, n_profile=26)
    add_subsurf(rw_main, 1, 2)
    link_obj(rw_main, col, root, mats['ferrari_red'], "bodywork", 0.78, (-2.5, 0, 1.5))
    objs.append(rw_main)

    # Raw Gloss Carbon Fiber DRS Upper Flap carrying iconic BOLD WHITE "Ferrari" Wordmark!
    rw2_st = []
    for k in range(21):
        u = -1.0 + 2.0 * k / 20.0
        au = abs(u)
        rw2_st.append({
            'y': u * 0.494, 'x_le': -2.38 - 0.015 * (au ** 2), 'z_le': 0.798 + 0.018 * (au ** 2),
            'chord': 0.242 - 0.024 * (au ** 2), 'thickness': 0.068, 'camber': 0.080,
            'aoa_deg': 31.0 - 4.0 * au, 'inverted': True,
        })
    rw_flap = create_wing_element("Aero_RW_DRS_Flap", rw2_st, n_profile=24)
    add_subsurf(rw_flap, 1, 2)
    link_obj(rw_flap, col, root, mats['carbon_gloss'], "bodywork", 0.81, (-2.7, 0, 1.8))
    objs.append(rw_flap)

    # Iconic Bold White Slab-Serif "Ferrari" + Signature Extended-F Top Crossbar — 100% RIGHT-SIDE-UP & FLUSH!
    # Rear/Bottom Face (viewed from behind -X): X_col=(0,-1,0), Y_col=(-0.855,0,0.519), Z_col=(-0.519,0,-0.855) -> det=+1!
    rw_rear_basis = Matrix((
        (0.0,  -0.855, -0.519),
        (-1.0,  0.000,  0.000),
        (0.0,   0.519, -0.855),
    ))
    rw_dr = create_vector_livery_text(
        "Body_Decal_RW_Rear_Ferrari", "Ferrari",
        loc=(-2.482, 0.0, 0.812), rot=(0, 0, 0), rot_matrix=rw_rear_basis,
        size=0.138, col=col, parent=rw_flap, mat=mats['livery_white'],
        asm_order=0.812, approach=(-2.8, 0, 1.9), extrude=0.0014, shear=0.08,
        use_serif=True, char_space=1.18, asm_group="attached"
    )
    objs.append(rw_dr)
    fbar_r = create_box_beveled("Body_Decal_RW_Rear_FBar", (0.55, 0.010, 0.0024), (0.03, 0.053, 0.001), bevel_w=0.0004)
    link_obj(fbar_r, col, rw_dr, mats['livery_white'], "attached", 0.813)
    objs.append(fbar_r)

    # Front/Top Face (viewed from front +X): X_col=(0,+1,0), Y_col=(-0.824,0,0.567), Z_col=(+0.567,0,+0.824) -> det=+1!
    rw_front_basis = Matrix((
        (0.0, -0.824, 0.567),
        (1.0,  0.000, 0.000),
        (0.0,  0.567, 0.824),
    ))
    rw_df = create_vector_livery_text(
        "Body_Decal_RW_Front_Ferrari", "Ferrari",
        loc=(-2.509, 0.0, 0.876), rot=(0, 0, 0), rot_matrix=rw_front_basis,
        size=0.138, col=col, parent=rw_flap, mat=mats['livery_white'],
        asm_order=0.814, approach=(-2.4, 0, 2.0), extrude=0.0014, shear=0.08,
        use_serif=True, char_space=1.18, asm_group="attached"
    )
    objs.append(rw_df)
    fbar_f = create_box_beveled("Body_Decal_RW_Front_FBar", (0.55, 0.010, 0.0024), (0.03, 0.053, 0.001), bevel_w=0.0004)
    link_obj(fbar_f, col, rw_df, mats['livery_white'], "attached", 0.815)
    objs.append(fbar_f)

    drs_pod_pts = [(-2.14, 0.0, 0.735), (-2.30, 0.0, 0.792), (-2.48, 0.0, 0.832)]
    drs_pod = create_swept_tube("Aero_RW_DRS_Actuator_Pod", drs_pod_pts, [0.015, 0.024, 0.014], n_seg=14, oval_ratio=0.72)
    link_obj(drs_pod, col, root, mats['carbon_matte'], "bodywork", 0.83, (-2.4, 0, 1.9))
    objs.append(drs_pod)

    # Razor-Thin 4.5mm Curved 2024/2025 Rear Wing Endplates (Exposed Carbon + Crimson Mid-Band Accent!)
    for side, sgn in [('L', 1.0), ('R', -1.0)]:
        rep_rings = []
        for k in range(12):
            t = k / 11.0
            z = 0.275 + t * 0.675
            x_f = -2.13 - 0.14 * (1.0 - t) ** 1.4
            x_r = -2.65 + 0.12 * ((1.0 - t) ** 2.0)
            y_w = sgn * (0.484 + 0.024 * math.sin(t * math.pi * 0.85))
            rep_rings.append([
                (x_f, y_w - 0.0024, z), (x_f, y_w + 0.0024, z),
                (x_r, y_w + 0.0022, z), (x_r, y_w - 0.0022, z),
            ])
        rep = create_lofted_mesh(f"Aero_RW_Endplate_{side}", rep_rings, closed_ring=True, cap_start=True, cap_end=True)
        add_subsurf(rep, 1, 2)
        link_obj(rep, col, root, mats['carbon_gloss'], "bodywork", 0.84, (-2.4, sgn * 1.9, 1.1))
        rep.data.materials.append(mats['ferrari_red'])
        for poly in rep.data.polygons:
            if 0.635 < poly.center.z < 0.805:
                poly.material_index = 1
        objs.append(rep)
        objs.append(create_vector_livery_text(
            f"Body_Decal_RW_Endplate_{side}", "V-POWER",
            loc=(-2.38, sgn * 0.511, 0.720),
            rot=(math.radians(90.0), 0.0, math.pi if sgn > 0 else 0.0),
            size=0.052, col=col, parent=rep, mat=mats['livery_white'],
            asm_order=0.845, approach=(-2.4, sgn * 2.0, 1.1), shear=0.16, asm_group="attached"
        ))

    # Bodywork quick-release Dzus fasteners (12 flush titanium quarter-turn fasteners along engine cover seam)
    bolt_me = build_shared_bolt_mesh("Mesh_Dzus_Fastener", radius=0.0045, head_h=0.0025, shank_len=0.008)
    for side, sgn in [('L', 1.0), ('R', -1.0)]:
        for di in range(6):
            dx = -0.35 - di * 0.25
            dy = sgn * (0.30 - di * 0.02)
            dz = 0.34 - di * 0.015
            f_obj = bpy.data.objects.new(f"Body_Dzus_Fastener_{side}_{di+1}", bolt_me)
            f_obj.location = (dx, dy, dz)
            f_obj.rotation_euler = (sgn * math.pi * 0.5, 0, 0)
            link_obj(f_obj, col, root, mats['titanium'], "bodywork", 0.93 + di * 0.01,
                     (0, sgn * 1.3, 0.5), spin_turns=2.0, spin_axis='Z')
            objs.append(f_obj)

    return objs


# ==============================================================================
# SECTION F: REALISTIC RACING DRIVER (FOR DRIVING SEQUENCE SCENES 8-9)
# ==============================================================================

def build_racing_driver(root, sw_piv, cols, mats):
    """
    Build a realistically proportioned Formula 1 driver seated naturally inside the cockpit
    with hands gripping the steering wheel, wearing a Ferrari red & white racing suit,
    gloves, HANS collar, and full-face Ferrari-red helmet with dark reflective iridium visor.
    """
    col = cols['driver']
    objs = []

    drv_root = bpy.data.objects.new("Driver_Root", None)
    drv_root.location = (0.0, 0.0, 0.0)
    link_obj(drv_root, col, root, None, "driver", 0.0)

    # Reclined Driver Torso & Shoulders (seated deep in F1 tub, X = 0.04 to 0.38)
    torso_pts = [(0.34, 0.0, 0.16), (0.20, 0.0, 0.23), (0.10, 0.0, 0.36), (0.05, 0.0, 0.49)]
    torso = create_swept_tube("Driver_Torso_Suit", torso_pts, [0.145, 0.155, 0.165, 0.155], n_seg=18, oval_ratio=0.68)
    add_subsurf(torso, 1, 2)
    link_obj(torso, col, drv_root, mats['driver_suit_red'], "driver", 0.0)
    objs.append(torso)

    # White Ferrari shoulder racing stripes & chest panel
    chest_w = create_box_beveled("Driver_Suit_White_Stripe", (0.045, 0.24, 0.15), (0.13, 0.0, 0.42),
                                 (0, math.radians(-38), 0), bevel_w=0.012)
    link_obj(chest_w, col, drv_root, mats['driver_suit_white'], "driver", 0.0)
    objs.append(chest_w)

    # HANS Carbon Collar around neck/shoulders
    hans_pts = eval_catmull_rom([(0.12, -0.11, 0.48), (0.01, -0.095, 0.545), (-0.01, 0.0, 0.565),
                                 (0.01, 0.095, 0.545), (0.12, 0.11, 0.48)], 4)
    hans = create_swept_tube("Driver_HANS_Device", hans_pts, 0.022, n_seg=12, oval_ratio=0.55)
    link_obj(hans, col, drv_root, mats['carbon_gloss'], "driver", 0.0)
    objs.append(hans)

    # Left & Right Arms + Racing Gloves gripping the exact steering wheel grip coordinates!
    for side, sgn in [('L', 1.0), ('R', -1.0)]:
        arm_pts = eval_catmull_rom([
            (0.08, sgn * 0.175, 0.475),   # Shoulder
            (0.24, sgn * 0.195, 0.415),   # Elbow tucked inside cockpit rim
            (0.36, sgn * 0.165, 0.485),   # Forearm
            (0.435, sgn * 0.136, 0.548),  # Wrist meeting steering wheel grip!
        ], 5)
        arm = create_swept_tube(f"Driver_Arm_{side}", arm_pts, [0.052, 0.044, 0.038, 0.032], n_seg=14)
        link_obj(arm, col, drv_root, mats['driver_suit_red'], "driver", 0.0)
        objs.append(arm)

        # Racing Glove wrapped around steering wheel grip (parented to sw_piv so hands steer with wheel!)
        glove = create_box_beveled(f"Driver_Glove_{side}", (0.058, 0.046, 0.082),
                                   (-0.008, sgn * 0.136, 0.0), (0, 0, sgn * 0.12), bevel_w=0.016)
        link_obj(glove, col, sw_piv, mats['driver_suit_white'], "driver", 0.0)
        objs.append(glove)

    # Sculpted Full-Face Motorsport Helmet (X = +0.06, Z = 0.655 — nicely framed beneath the Halo!)
    bm_h = bmesh.new()
    bmesh.ops.create_uvsphere(bm_h, u_segments=32, v_segments=20, radius=0.126)
    # Sculpt authentic motorsport helmet silhouette: slightly elongated chin bar forward (+X), aerodynamic rear spoiler!
    for v in bm_h.verts:
        # Elongate front-to-back
        v.co.x *= 1.18
        v.co.y *= 0.94
        v.co.z *= 1.03
        # Chin bar projection forward & slightly narrower
        if v.co.x > 0.04 and v.co.z < 0.02:
            v.co.x += 0.024 * ((v.co.x - 0.04) / 0.11)
            v.co.y *= 0.88
        # Subtle rear aero helmet lip
        if v.co.x < -0.06 and v.co.z > 0.01:
            v.co.x -= 0.018 * (1.0 - abs(v.co.z - 0.04) * 5.0)
    bmesh.ops.recalc_face_normals(bm_h, faces=bm_h.faces)
    me_h = bpy.data.meshes.new("Driver_Helmet_Shell")
    bm_h.to_mesh(me_h)
    bm_h.free()
    set_smooth(me_h)
    helmet = bpy.data.objects.new("Driver_Helmet_Shell", me_h)
    helmet.location = (0.075, 0.0, 0.648)
    helmet.rotation_euler = (0.0, math.radians(6.0), 0.0)
    add_subsurf(helmet, 1, 2)
    link_obj(helmet, col, drv_root, mats['helmet_red'], "driver", 0.0)
    objs.append(helmet)

    # Dark Reflective Iridium Helmet Visor (curved cylindrical wrap across front eyeport!)
    vis_rings = []
    for k in range(13):
        ang = math.radians(-68 + k * (136.0 / 12.0))
        r_v = 0.145
        vx = 0.088 + r_v * math.cos(ang) * 1.12
        vy = r_v * math.sin(ang) * 0.86
        vis_rings.append([(vx, vy, 0.625), (vx + 0.006, vy, 0.688)])
    visor = create_lofted_mesh("Driver_Helmet_Visor", vis_rings, closed_ring=False, cap_start=False, cap_end=False)
    add_solidify(visor, 0.004)
    add_subsurf(visor, 1, 2)
    link_obj(visor, col, drv_root, mats['helmet_visor'], "driver", 0.0)
    objs.append(visor)

    # White racing stripe across top of helmet
    h_stripe_pts = eval_catmull_rom([(0.16, 0.0, 0.745), (0.08, 0.0, 0.778), (-0.04, 0.0, 0.752)], 5)
    h_stripe = create_swept_tube("Driver_Helmet_Stripe", h_stripe_pts, 0.014, n_seg=8, oval_ratio=0.25)
    link_obj(h_stripe, col, drv_root, mats['livery_white'], "driver", 0.0)
    objs.append(h_stripe)

    return objs, drv_root


# ==============================================================================
# MASTER F1 CAR BUILDER ENTRY POINT
# ==============================================================================

def build_ferrari_f1_car(mats, include_engine=True):
    """
    Build the complete Ferrari SF-24 / SF-25 inspired Formula 1 car hierarchy under `F1_Car_Root`.
    Returns dictionary containing root empty, pivot empties, collections, and all component lists.
    """
    root_col = get_or_create_collection("Ferrari_F1_Car")
    cols = {
        'chassis':      get_or_create_collection("01_Chassis_Structure", root_col),
        'engine':       get_or_create_collection("02_V6_Power_Unit", root_col),
        'transmission': get_or_create_collection("03_Transmission", root_col),
        'suspension':   get_or_create_collection("04_Suspension_Steering", root_col),
        'brakes':       get_or_create_collection("05_Braking_System", root_col),
        'wheels':       get_or_create_collection("06_Wheels_Tires", root_col),
        'cockpit':      get_or_create_collection("07_Cockpit_Steering", root_col),
        'bodywork':     get_or_create_collection("08_Ferrari_Bodywork", root_col),
        'driver':       get_or_create_collection("09_Racing_Driver", root_col),
    }

    # Master Car Root Empty (used for vehicle driving dynamics & suspension heave/pitch!)
    car_root = bpy.data.objects.new("F1_Car_Root", None)
    car_root.empty_display_type = 'ARROWS'
    car_root.empty_display_size = 0.5
    root_col.objects.link(car_root)

    # Sprung Body Root (child of F1_Car_Root — allows realistic suspension compression/pitch
    # independently of wheel ground contact!)
    sprung_root = bpy.data.objects.new("F1_Sprung_Chassis", None)
    sprung_root.empty_display_size = 0.3
    sprung_root.parent = car_root
    root_col.objects.link(sprung_root)

    all_components = []

    chassis_objs = build_chassis_structure(sprung_root, cols, mats)
    all_components.extend(chassis_objs)

    engine_objs = []
    engine_refs = {}
    if include_engine:
        import engine_components
        engine_objs, engine_refs = engine_components.build_power_unit_and_gearbox(sprung_root, cols, mats)
        all_components.extend(engine_objs)

    susp_objs, pivots = build_suspension_and_brakes(sprung_root, cols, mats)
    all_components.extend(susp_objs)

    # Keep wheels parented properly to their steering/axle pivots (note: for vertical drop in Scene 5
    # and suspension compression, sprung_root heaves relative to car_root while wheel pivots sit on car_root!)
    # Reparent wheel steer/rear pivots to car_root so wheels stay planted on ground while sprung_root compresses!
    for k in ['front_steer_L', 'front_steer_R', 'wheel_RL', 'wheel_RR']:
        p = pivots[k]
        loc = p.location.copy()
        p.parent = car_root
        p.location = loc

    wheel_objs = build_wheels_and_tires(pivots, cols, mats)
    all_components.extend(wheel_objs)

    cockpit_objs, sw_piv = build_cockpit_and_steering(sprung_root, cols, mats)
    pivots['steering_wheel'] = sw_piv
    all_components.extend(cockpit_objs)

    body_objs = build_aerodynamic_bodywork(sprung_root, cols, mats)
    all_components.extend(body_objs)

    driver_objs, drv_root = build_racing_driver(sprung_root, sw_piv, cols, mats)
    pivots['driver_root'] = drv_root

    print(f"[build_formula1] Built Ferrari F1 Car: {len(all_components)} mechanical components "
          f"(+ {len(driver_objs)} driver components).")

    return {
        'car_root': car_root,
        'sprung_root': sprung_root,
        'pivots': pivots,
        'engine_refs': engine_refs,
        'cols': cols,
        'components': all_components,
        'driver_objs': driver_objs,
    }
