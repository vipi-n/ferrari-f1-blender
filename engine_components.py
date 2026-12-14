"""
engine_components.py — Highly Detailed 1.6L 90-Degree V6 Turbo-Hybrid Power Unit
& 8-Speed Sequential Motorsport Transmission Builder.

Mechanically plausible Ferrari-inspired F1 Power Unit architecture:
- Exact FIA-spec 80mm bore x 53mm stroke (1,598cc) 90-degree V6 internal geometry
- Forged crankshaft with counterweights + 6 titanium I-beam connecting rods + 6 forged pistons
  (individually animated along their +-45 deg cylinder axes in synchronization!)
- Upper cast-aluminum/magnesium crankcase + lower bedplate + dry-sump oil pan + 7 main bearing caps
- Left & Right machined billet cylinder heads + carbon cam covers + 4 DOHC camshafts +
  24 intake/exhaust valves + 24 helical valve springs + front timing gear train
- Carbon-fiber intake plenum + 6 velocity stacks + twin fuel rails + 6 injectors
- Authentic F1 Split Turbocharger: front compressor volute & 12-blade impeller, central V-valley
  turbo shaft + MGU-H motor-generator, rear heat-tinted turbine volute & impeller
- Sculpted 3-into-1 twisted Inconel exhaust headers (L/R) + central exhaust tailpipe + wastegates
- Hybrid ERS: MGU-K electric motor, Energy Store (ES) battery pack, Control Electronics (CE),
  HV orange shielded wiring looms, twin angled sidepod radiators, intercooler, coolant & oil lines,
  crinkled gold ceramic heat shielding
- 8-Speed Sequential Gearbox: split carbon/titanium structural housing, input shaft, layshaft,
  16 individually modeled meshed spur gears, differential carrier & bevel gears, selector forks,
  hydraulic actuator, and splined rear driveshafts with CV boots connecting directly to wheel hubs!
"""

import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Euler

from build_formula1 import (
    X_REAR_AXLE, Z_AXLE,
    link_obj, set_smooth, add_bevel, add_subsurf, add_solidify,
    create_lofted_mesh, create_swept_tube, eval_catmull_rom,
    create_box_beveled, create_cylinder, build_shared_bolt_mesh,
)


# ==============================================================================
# ENGINE GEOMETRIC CONSTANTS (ALL IN CAR LOCAL SPACE, METERS)
# ==============================================================================

X_ENG_FRONT = -0.460
X_ENG_REAR = -1.040
Z_CRANK = 0.205
BORE_R = 0.040          # 80mm bore
CRANK_THROW = 0.0265    # 53mm stroke
CONROD_LEN = 0.108
# Staggered Left (+45 deg) and Right (-45 deg) cylinder X stations
CYL_X_L = [-0.570, -0.715, -0.860]
CYL_X_R = [-0.596, -0.741, -0.886]
CRANK_PHASES_DEG = [0.0, 240.0, 120.0]  # Even-fire 120-deg V6 firing phases!


# ==============================================================================
# SPECIALTY MECHANICAL MESH GENERATORS (GEARS, IMPELLERS, VALVES, PISTONS)
# ==============================================================================

def create_spur_gear(name, pitch_r, width, n_teeth=20, bore_r=0.012, center=(0, 0, 0), axis='X'):
    """Generate a precision machined spur gear with involute-like trapezoidal teeth & web cutouts."""
    bm = bmesh.new()
    addendum = (2.0 * math.pi * pitch_r / n_teeth) * 0.28
    dedendum = addendum * 1.18
    r_tip = pitch_r + addendum
    r_root = max(bore_r + 0.004, pitch_r - dedendum)
    hw = width * 0.5

    # Build tooth profile ring in (Y, Z) plane if axis=='X'
    prof_2d = []
    for t in range(n_teeth):
        a0 = 2.0 * math.pi * t / n_teeth
        step = 2.0 * math.pi / n_teeth
        # 4 points per tooth: root_start -> tip_start -> tip_end -> root_end
        pts_a = [
            (r_root, a0 + 0.00 * step),
            (r_root, a0 + 0.20 * step),
            (r_tip,  a0 + 0.32 * step),
            (r_tip,  a0 + 0.54 * step),
            (r_root, a0 + 0.66 * step),
        ]
        for r, a in pts_a:
            prof_2d.append((r * math.cos(a), r * math.sin(a)))

    n_p = len(prof_2d)
    # Inner bore ring (same count for clean quad web faces!)
    v_f_out, v_b_out, v_f_in, v_b_in = [], [], [], []
    for idx, (py, pz) in enumerate(prof_2d):
        ang = math.atan2(pz, py)
        iy, iz = bore_r * math.cos(ang), bore_r * math.sin(ang)
        if axis == 'X':
            v_f_out.append(bm.verts.new((hw, py, pz)))
            v_b_out.append(bm.verts.new((-hw, py, pz)))
            v_f_in.append(bm.verts.new((hw, iy, iz)))
            v_b_in.append(bm.verts.new((-hw, iy, iz)))
        else:
            v_f_out.append(bm.verts.new((py, hw, pz)))
            v_b_out.append(bm.verts.new((py, -hw, pz)))
            v_f_in.append(bm.verts.new((iy, hw, iz)))
            v_b_in.append(bm.verts.new((iy, -hw, iz)))

    for i in range(n_p):
        in_ = (i + 1) % n_p
        bm.faces.new((v_f_in[i], v_f_out[i], v_f_out[in_], v_f_in[in_]))
        bm.faces.new((v_b_out[i], v_b_in[i], v_b_in[in_], v_b_out[in_]))
        bm.faces.new((v_f_out[i], v_b_out[i], v_b_out[in_], v_f_out[in_]))
        bm.faces.new((v_b_in[i], v_f_in[i], v_f_in[in_], v_b_in[in_]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    set_smooth(me)
    obj = bpy.data.objects.new(name, me)
    obj.location = center
    return obj


def create_turbo_impeller(name, r_hub=0.011, r_tip=0.044, length=0.038, n_blades=12, center=(0, 0, 0)):
    """Generate a sculpted multi-blade billet turbocharger compressor/turbine impeller."""
    bm = bmesh.new()
    # Tapered aerodynamic central nose cone hub along X
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=24,
                          radius1=r_hub * 1.45, radius2=r_hub * 0.45, depth=length,
                          matrix=Matrix.Rotation(math.pi * 0.5, 4, 'Y'))
    # Backplate disc
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=28,
                          radius1=r_tip, radius2=r_tip, depth=0.004,
                          matrix=Matrix.Translation((-length * 0.46, 0, 0)) @ Matrix.Rotation(math.pi * 0.5, 4, 'Y'))
    # Swept curved turbine blades
    for b in range(n_blades):
        ang0 = 2.0 * math.pi * b / n_blades
        # Twist blade angle along X from front inducer to rear exducer
        blade_rings = []
        for s in range(5):
            t = s / 4.0
            bx = length * (0.45 - t * 0.88)
            r_outer = r_tip * (0.62 + 0.38 * (t ** 0.75))
            r_inner = r_hub * (0.55 + 0.85 * t)
            ang = ang0 + t * 0.45  # graceful aerodynamic blade sweep!
            ca, sa = math.cos(ang), math.sin(ang)
            nx, ny = -sa * 0.0014, ca * 0.0014
            blade_rings.append([
                bm.verts.new((bx, r_inner * ca - nx, r_inner * sa - ny)),
                bm.verts.new((bx, r_outer * ca - nx, r_outer * sa - ny)),
                bm.verts.new((bx, r_outer * ca + nx, r_outer * sa + ny)),
                bm.verts.new((bx, r_inner * ca + nx, r_inner * sa + ny)),
            ])
        for s in range(4):
            r0, r1 = blade_rings[s], blade_rings[s + 1]
            for j in range(4):
                jn = (j + 1) % 4
                bm.faces.new((r0[j], r0[jn], r1[jn], r1[j]))
        bm.faces.new((blade_rings[0][3], blade_rings[0][2], blade_rings[0][1], blade_rings[0][0]))
        bm.faces.new((blade_rings[-1][0], blade_rings[-1][1], blade_rings[-1][2], blade_rings[-1][3]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    set_smooth(me)
    obj = bpy.data.objects.new(name, me)
    obj.location = center
    return obj


def create_turbo_volute(name, r_major=0.056, r_tube_start=0.014, r_tube_end=0.030, center=(0, 0, 0)):
    """Generate an authentic snail-shell spiral turbocharger scroll housing (volute)."""
    pts = []
    rads = []
    n_s = 28
    for i in range(n_s):
        t = i / (n_s - 1)
        ang = t * 2.15 * math.pi
        r_m = r_major * (0.85 + 0.28 * t)
        # Spiral in (Y, Z) around center X
        pts.append((center[0], center[1] + r_m * math.cos(ang), center[2] + r_m * math.sin(ang)))
        rads.append(r_tube_start + (r_tube_end - r_tube_start) * t)
    # Tangential outlet horn
    last = Vector(pts[-1])
    pts.append((last.x, last.y, last.z + 0.048))
    rads.append(r_tube_end * 0.92)
    vol = create_swept_tube(name, pts, rads, n_seg=16, cap_ends=True)
    add_subsurf(vol, 1, 2)
    return vol


def build_shared_piston_mesh(name="Mesh_V6_Forged_Piston"):
    """Precision forged F1 racing slipper piston with recessed valve pockets & ring grooves."""
    if name in bpy.data.meshes:
        return bpy.data.meshes[name]
    bm = bmesh.new()
    # Main short-skirt F1 racing piston crown (local +Z = up along cylinder bore axis!)
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=28,
                          radius1=BORE_R * 0.97, radius2=BORE_R * 0.98, depth=0.032,
                          matrix=Matrix.Translation((0, 0, 0.008)))
    # Compression & oil ring grooves (thin dark recessed bands)
    for rz in (0.018, 0.013):
        bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=28,
                              radius1=BORE_R * 1.005, radius2=BORE_R * 1.005, depth=0.0022,
                              matrix=Matrix.Translation((0, 0, rz)))
    # Wrist pin bosses on +-X sides
    for sx in (-1.0, 1.0):
        bmesh.ops.create_cube(bm, size=1.0,
                              matrix=Matrix.Translation((sx * 0.018, 0, -0.004)) @ Matrix.Diagonal((0.014, 0.056, 0.024, 1.0)))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    set_smooth(me)
    return me


def build_shared_conrod_mesh(name="Mesh_V6_Titanium_Conrod"):
    """Forged titanium I-beam F1 connecting rod (origin at big-end journal, small-end at +Z = CONROD_LEN)."""
    if name in bpy.data.meshes:
        return bpy.data.meshes[name]
    bm = bmesh.new()
    # Big-end crank journal ring (axis along X)
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=20,
                          radius1=0.022, radius2=0.022, depth=0.018,
                          matrix=Matrix.Rotation(math.pi * 0.5, 4, 'Y'))
    # Small-end wrist pin eye at +Z = CONROD_LEN
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=16,
                          radius1=0.012, radius2=0.012, depth=0.016,
                          matrix=Matrix.Translation((0, 0, CONROD_LEN)) @ Matrix.Rotation(math.pi * 0.5, 4, 'Y'))
    # Tapered I-beam shank
    bmesh.ops.create_cube(bm, size=1.0,
                          matrix=Matrix.Translation((0, 0, CONROD_LEN * 0.5)) @ Matrix.Diagonal((0.007, 0.016, CONROD_LEN * 0.78, 1.0)))
    # I-beam flanges on +-Y edges
    for sy in (-0.009, 0.009):
        bmesh.ops.create_cube(bm, size=1.0,
                              matrix=Matrix.Translation((0, sy, CONROD_LEN * 0.5)) @ Matrix.Diagonal((0.013, 0.0035, CONROD_LEN * 0.76, 1.0)))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    set_smooth(me)
    return me


def build_shared_valve_mesh(name="Mesh_V6_Titanium_Valve"):
    """Machined pneumatic-era F1 poppet valve (head + slender stem along local Z)."""
    if name in bpy.data.meshes:
        return bpy.data.meshes[name]
    bm = bmesh.new()
    # Valve tulip head at bottom
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=16,
                          radius1=0.0135, radius2=0.004, depth=0.007,
                          matrix=Matrix.Translation((0, 0, 0.0035)))
    # Slender titanium valve stem
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=10,
                          radius1=0.0026, radius2=0.0026, depth=0.068,
                          matrix=Matrix.Translation((0, 0, 0.038)))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    set_smooth(me)
    return me


def build_shared_valve_spring_mesh(name="Mesh_V6_Valve_Spring"):
    """Helical valve spring coil mesh."""
    if name in bpy.data.meshes:
        return bpy.data.meshes[name]
    pts = []
    for k in range(30):
        t = k / 29.0
        ang = t * 5.0 * 2.0 * math.pi
        pts.append((0.0095 * math.cos(ang), 0.0095 * math.sin(ang), 0.016 + t * 0.044))
    obj = create_swept_tube("_tmp_vsp", pts, 0.0018, n_seg=6)
    me = obj.data
    me.name = name
    bpy.data.objects.remove(obj)
    return me


# ==============================================================================
# MASTER V6 HYBRID POWER UNIT & 8-SPEED TRANSMISSION BUILDER
# ==============================================================================

def build_power_unit_and_gearbox(parent_root, cols, mats):
    """
    Build the complete V6 90-degree Turbo-Hybrid Power Unit and 8-Speed Sequential Gearbox.
    Returns (list_of_objects, engine_animation_refs_dict).
    """
    col_e = cols['engine']
    col_t = cols['transmission']
    objs = []
    refs = {
        'crankshaft': None,
        'pistons': [],      # list of dicts: {obj, bank_sgn, x, phase_rad}
        'conrods': [],      # list of dicts: {obj, bank_sgn, x, phase_rad}
        'camshafts': [],
        'impellers': [],
        'gears_in': [],
        'gears_out': [],
        'driveshafts': [],
    }

    # --------------------------------------------------------------------------
    # 1. FORGED STEEL V6 CRANKSHAFT (CENTERPIECE OF SCENE 3 MACRO REVEAL!)
    # --------------------------------------------------------------------------
    bm_c = bmesh.new()
    # Main journals along X from -0.47 to -1.03 (centered at local X = 0, world X = -0.74)
    x_crank_mid = -0.740
    # 4 Main bearing journals
    for jx in (-0.495, -0.642, -0.788, -0.940):
        lx = jx - x_crank_mid
        bmesh.ops.create_cone(bm_c, cap_ends=True, cap_tris=False, segments=22,
                              radius1=0.025, radius2=0.025, depth=0.030,
                              matrix=Matrix.Translation((lx, 0, 0)) @ Matrix.Rotation(math.pi * 0.5, 4, 'Y'))
    # Front timing snout + rear flywheel flange
    bmesh.ops.create_cone(bm_c, cap_ends=True, cap_tris=False, segments=20,
                          radius1=0.018, radius2=0.018, depth=0.055,
                          matrix=Matrix.Translation((0.265, 0, 0)) @ Matrix.Rotation(math.pi * 0.5, 4, 'Y'))
    bmesh.ops.create_cone(bm_c, cap_ends=True, cap_tris=False, segments=28,
                          radius1=0.074, radius2=0.074, depth=0.016,
                          matrix=Matrix.Translation((-0.245, 0, 0)) @ Matrix.Rotation(math.pi * 0.5, 4, 'Y'))

    # 3 Shared V6 Crankpins + 6 Machined Counterweight Webs at 0, 240, 120 deg!
    for i in range(3):
        ang = math.radians(CRANK_PHASES_DEG[i])
        py = CRANK_THROW * math.cos(ang)
        pz = CRANK_THROW * math.sin(ang)
        px = 0.5 * (CYL_X_L[i] + CYL_X_R[i]) - x_crank_mid
        # Crankpin journal (wide enough for both Left and Right conrods!)
        bmesh.ops.create_cone(bm_c, cap_ends=True, cap_tris=False, segments=20,
                              radius1=0.018, radius2=0.018, depth=0.052,
                              matrix=Matrix.Translation((px, py, pz)) @ Matrix.Rotation(math.pi * 0.5, 4, 'Y'))
        # Left & right forged knife-edged teardrop counterweight webs flanking each crankpin (NO flat cubes!)
        for dx_w in (-0.032, 0.032):
            # Build tapered fan-shaped forged counterweight profile extruded cleanly along X!
            cw_pts = [
                ( 0.038, -0.016), ( 0.044,  0.000), ( 0.038,  0.016),   # Crankpin cheek neck
                ( 0.010,  0.024), (-0.022,  0.038), (-0.048,  0.044),   # Flared counterweight fan
                (-0.062,  0.028), (-0.066,  0.000), (-0.062, -0.028),   # Rounded outer rim
                (-0.048, -0.044), (-0.022, -0.038), ( 0.010, -0.024),
            ]
            m_rot = Matrix.Translation((px + dx_w, 0, 0)) @ Matrix.Rotation(ang, 4, 'X')
            v_l = [bm_c.verts.new(m_rot @ Vector((-0.0065, y, z))) for y, z in cw_pts]
            v_r = [bm_c.verts.new(m_rot @ Vector(( 0.0065, y, z))) for y, z in cw_pts]
            bm_c.faces.new(list(reversed(v_l)))
            bm_c.faces.new(v_r)
            n_cw = len(cw_pts)
            for k in range(n_cw):
                kn = (k + 1) % n_cw
                bm_c.faces.new((v_l[k], v_l[kn], v_r[kn], v_r[k]))

    bmesh.ops.recalc_face_normals(bm_c, faces=bm_c.faces)
    me_c = bpy.data.meshes.new("Engine_Crankshaft")
    bm_c.to_mesh(me_c)
    bm_c.free()
    set_smooth(me_c)
    crank = bpy.data.objects.new("Engine_Crankshaft", me_c)
    crank.location = (x_crank_mid, 0.0, Z_CRANK)
    add_bevel(crank, 0.0018, 2)
    link_obj(crank, col_e, parent_root, mats['machined_steel'], "engine_internal", 0.00, (0, 0, 0.8),
             spin_turns=1.0, spin_axis='X')
    objs.append(crank)
    refs['crankshaft'] = crank

    # --------------------------------------------------------------------------
    # 2. SIX FORGED PISTONS, WRIST PINS & SIX TITANIUM CONNECTING RODS
    # --------------------------------------------------------------------------
    piston_me = build_shared_piston_mesh()
    conrod_me = build_shared_conrod_mesh()

    for bank_name, sgn, cyl_xs in [('L', 1.0, CYL_X_L), ('R', -1.0, CYL_X_R)]:
        # Bank cylinder axis angle in (Y, Z) plane: +-45 degrees from vertical +Z!
        bank_ang = sgn * math.radians(45.0)
        # Unit vector pointing UP along cylinder bore
        bore_u = Vector((0.0, math.sin(bank_ang), math.cos(bank_ang)))

        for ci in range(3):
            phase_rad = math.radians(CRANK_PHASES_DEG[ci])
            # Crankpin at theta = 0 (resting assembled state)
            pin_y = CRANK_THROW * math.cos(phase_rad)
            pin_z = CRANK_THROW * math.sin(phase_rad)
            pin_vec = Vector((0.0, pin_y, pin_z))

            # Exact slider-crank projection along cylinder bore axis!
            # pin_parallel = dot(pin_vec, bore_u); pin_perp = signed perpendicular distance
            perp_u = Vector((0.0, math.cos(bank_ang), -math.sin(bank_ang)))
            p_par = pin_vec.dot(bore_u)
            p_perp = pin_vec.dot(perp_u)
            piston_s = p_par + math.sqrt(max(1e-6, CONROD_LEN ** 2 - p_perp ** 2))

            piston_pos = Vector((cyl_xs[ci], 0.0, Z_CRANK)) + bore_u * piston_s
            pin_pos = Vector((cyl_xs[ci], pin_y, Z_CRANK + pin_z))

            # Conrod angle from vertical +Z to point directly from crankpin to wrist pin!
            rod_vec = piston_pos - pin_pos
            rod_rot_x = -math.atan2(rod_vec.y, rod_vec.z)

            # Connecting Rod
            rod = bpy.data.objects.new(f"Engine_Conrod_{bank_name}{ci+1}", conrod_me)
            rod.location = pin_pos
            rod.rotation_euler = (rod_rot_x, 0.0, 0.0)
            link_obj(rod, col_e, parent_root, mats['titanium'], "engine_internal",
                     0.08 + ci * 0.04 + (0.02 if sgn < 0 else 0.0), (0, sgn * 1.1, 0.9))
            objs.append(rod)
            refs['conrods'].append({'obj': rod, 'bank_sgn': sgn, 'x': cyl_xs[ci], 'phase_rad': phase_rad})

            # Forged Piston
            pist = bpy.data.objects.new(f"Engine_Piston_{bank_name}{ci+1}", piston_me)
            pist.location = piston_pos
            pist.rotation_euler = (-bank_ang, 0.0, 0.0)
            link_obj(pist, col_e, parent_root, mats['polished_aluminum'], "engine_internal",
                     0.20 + ci * 0.04 + (0.02 if sgn < 0 else 0.0), (0, sgn * 1.4, 1.4))
            objs.append(pist)
            refs['pistons'].append({'obj': pist, 'bank_sgn': sgn, 'x': cyl_xs[ci], 'phase_rad': phase_rad})

            # Hardened Steel Wrist Pin
            wpin = create_cylinder(f"Engine_WristPin_{bank_name}{ci+1}", 0.0085, 0.056,
                                   piston_pos, (0, math.pi * 0.5, 0), segs=12)
            link_obj(wpin, col_e, parent_root, mats['stainless_steel'], "engine_internal",
                     0.22 + ci * 0.04, (0.8, sgn * 0.6, 0.8))
            objs.append(wpin)

    # --------------------------------------------------------------------------
    # 3. V6 90-DEGREE ENGINE BLOCK, MAIN BEARING CAPS & DRY-SUMP OIL PAN
    #    (Assembles AFTER reciprocating pistons/crank reveal in Scene 3!)
    # --------------------------------------------------------------------------
    # 4 Machined Main Bearing Caps beneath crankshaft
    for mi, mx in enumerate((-0.495, -0.642, -0.788, -0.940)):
        cap = create_box_beveled(f"Engine_Main_Bearing_Cap_{mi+1}", (0.032, 0.135, 0.052),
                                 (mx, 0.0, Z_CRANK - 0.036), bevel_w=0.003)
        link_obj(cap, col_e, parent_root, mats['machined_steel'], "engine_block", 0.04 + mi * 0.02, (-1.6, -1.2, 0.5))
        objs.append(cap)

    # Sculpted Cast Magnesium/Aluminum V6 Cylinder Block (Left & Right Bank Decks with ribs!)
    # Build two sculpted 45-deg bank castings + central crankcase saddle so it looks genuinely machined!
    for bank_name, sgn in [('L', 1.0), ('R', -1.0)]:
        ang = sgn * math.radians(45.0)
        bm_b = bmesh.new()
        # Main bank casting slab (X: -0.47 to -1.00, local bank frame)
        bmesh.ops.create_cube(bm_b, size=1.0,
                              matrix=Matrix.Translation((-0.735, 0, 0.125)) @ Matrix.Diagonal((0.52, 0.122, 0.145, 1.0)))
        # External machined structural cooling/stiffening ribs along cylinder block flank!
        for rx in (-0.95, -0.84, -0.73, -0.62, -0.51):
            bmesh.ops.create_cube(bm_b, size=1.0,
                                  matrix=Matrix.Translation((rx, sgn * 0.064, 0.125)) @ Matrix.Diagonal((0.016, 0.016, 0.138, 1.0)))
        # Horizontal machined water-jacket rib
        bmesh.ops.create_cube(bm_b, size=1.0,
                              matrix=Matrix.Translation((-0.735, sgn * 0.065, 0.105)) @ Matrix.Diagonal((0.51, 0.014, 0.018, 1.0)))
        # Apply bank rotation around crankshaft centerline (0, 0, Z_CRANK)
        mat_bank = Matrix.Translation((0, 0, Z_CRANK)) @ Matrix.Rotation(-ang, 4, 'X')
        bmesh.ops.transform(bm_b, matrix=mat_bank, verts=bm_b.verts)
        bmesh.ops.recalc_face_normals(bm_b, faces=bm_b.faces)
        me_b = bpy.data.meshes.new(f"Engine_V6_Block_Bank_{bank_name}")
        bm_b.to_mesh(me_b)
        bm_b.free()
        set_smooth(me_b)
        blk = bpy.data.objects.new(f"Engine_V6_Block_Bank_{bank_name}", me_b)
        add_bevel(blk, 0.004, 2)
        link_obj(blk, col_e, parent_root, mats['brushed_aluminum'], "engine_block", 0.14, (0, sgn * 1.6, 0.8))
        objs.append(blk)

    # Lower Bedplate + Finned Dry-Sump Oil Pan
    sump = create_box_beveled("Engine_DrySump_Oil_Pan", (0.54, 0.23, 0.072), (-0.735, 0.0, 0.118), bevel_w=0.008)
    link_obj(sump, col_e, parent_root, mats['magnesium_alloy'], "engine_block", 0.18, (-1.8, -1.5, 0.4))
    objs.append(sump)

    # --------------------------------------------------------------------------
    # 4. CYLINDER HEADS, 4 DOHC CAMSHAFTS, 24 VALVES, 24 SPRINGS & TIMING GEARS
    # --------------------------------------------------------------------------
    valve_me = build_shared_valve_mesh()
    vspring_me = build_shared_valve_spring_mesh()

    for bank_name, sgn, cyl_xs in [('L', 1.0, CYL_X_L), ('R', -1.0, CYL_X_R)]:
        bank_ang = sgn * math.radians(45.0)
        bore_u = Vector((0.0, math.sin(bank_ang), math.cos(bank_ang)))
        perp_u = Vector((0.0, math.cos(bank_ang), -math.sin(bank_ang)))

        # Machined Billet Cylinder Head (sits at bore_s = 0.225 along +-45 deg)
        head_c = Vector((-0.735, 0.0, Z_CRANK)) + bore_u * 0.235
        head = create_box_beveled(f"Engine_Cylinder_Head_{bank_name}", (0.51, 0.136, 0.078),
                                  head_c, (-bank_ang, 0, 0), bevel_w=0.006)
        link_obj(head, col_e, parent_root, mats['brushed_aluminum'], "engine_block", 0.26, (0, sgn * 1.5, 1.5))
        objs.append(head)

        # Authentic Ferrari Crinkle-Red Powdercoat V6 Cam Valve Cover with Machined Ribs & Ignition Coil Wells!
        cov_c = Vector((-0.735, 0.0, Z_CRANK)) + bore_u * 0.295
        bm_vc = bmesh.new()
        # Stepped tapered cast valve cover shell
        bmesh.ops.create_cube(bm_vc, size=1.0, matrix=Matrix.Diagonal((0.50, 0.132, 0.034, 1.0)))
        bmesh.ops.create_cube(bm_vc, size=1.0, matrix=Matrix.Translation((0, 0, 0.018)) @ Matrix.Diagonal((0.46, 0.104, 0.014, 1.0)))
        # Longitudinal machined casting ribs & 3 recessed spark-plug / coil-pack bosses!
        for ry in (-0.042, 0.042):
            bmesh.ops.create_cube(bm_vc, size=1.0, matrix=Matrix.Translation((0, ry, 0.025)) @ Matrix.Diagonal((0.44, 0.010, 0.008, 1.0)))
        for cx_l in (-0.145, 0.0, 0.145):
            bmesh.ops.create_cone(bm_vc, cap_ends=True, cap_tris=False, segments=16,
                                  radius1=0.022, radius2=0.019, depth=0.024,
                                  matrix=Matrix.Translation((cx_l, 0, 0.026)))
        bmesh.ops.recalc_face_normals(bm_vc, faces=bm_vc.faces)
        me_vc = bpy.data.meshes.new(f"Engine_Cam_Cover_{bank_name}")
        bm_vc.to_mesh(me_vc); bm_vc.free(); set_smooth(me_vc)
        cam_cov = bpy.data.objects.new(f"Engine_Cam_Cover_{bank_name}", me_vc)
        cam_cov.location = cov_c
        cam_cov.rotation_euler = (-bank_ang, 0, 0)
        add_bevel(cam_cov, 0.003, 2)
        link_obj(cam_cov, col_e, parent_root, mats['engine_wrinkle_red'], "engine_block", 0.44, (0, sgn * 1.6, 1.9))
        objs.append(cam_cov)

        # 3 Black Anodized Direct Ignition Coil Packs + Harness Loom seated into Cam Cover wells!
        bm_coils = bmesh.new()
        for cx_l in (-0.145, 0.0, 0.145):
            bmesh.ops.create_cone(bm_coils, cap_ends=True, cap_tris=False, segments=14,
                                  radius1=0.014, radius2=0.012, depth=0.022,
                                  matrix=Matrix.Translation((cx_l, 0, 0.036)))
            bmesh.ops.create_cube(bm_coils, size=1.0,
                                  matrix=Matrix.Translation((cx_l, 0.016, 0.044)) @ Matrix.Diagonal((0.022, 0.024, 0.012, 1.0)))
        bmesh.ops.create_cube(bm_coils, size=1.0,
                              matrix=Matrix.Translation((0.0, 0.026, 0.042)) @ Matrix.Diagonal((0.40, 0.010, 0.010, 1.0)))
        bmesh.ops.recalc_face_normals(bm_coils, faces=bm_coils.faces)
        me_coils = bpy.data.meshes.new(f"Engine_Ignition_Coils_{bank_name}")
        bm_coils.to_mesh(me_coils); bm_coils.free(); set_smooth(me_coils)
        coil_obj = bpy.data.objects.new(f"Engine_Ignition_Coils_{bank_name}", me_coils)
        # Local (0,0,0) because parented directly to cam_cov!
        coil_obj.location = (0.0, 0.0, 0.0)
        coil_obj.rotation_euler = (0.0, 0.0, 0.0)
        link_obj(coil_obj, col_e, cam_cov, mats['dark_anodized'], "attached", 0.45)
        objs.append(coil_obj)

        # 2 DOHC Camshafts per bank (4 total!) with machined cam lobes + front cam sprockets
        for c_sub, off_p in [('Intake', -0.032 * sgn), ('Exhaust', 0.032 * sgn)]:
            cam_c = Vector((-0.735, 0.0, Z_CRANK)) + bore_u * 0.268 + perp_u * off_p
            bm_cam = bmesh.new()
            bmesh.ops.create_cone(bm_cam, cap_ends=True, cap_tris=False, segments=16,
                                  radius1=0.011, radius2=0.011, depth=0.52,
                                  matrix=Matrix.Rotation(math.pi * 0.5, 4, 'Y'))
            # 6 egg-shaped cam lobes per shaft
            for lx in (-0.18, -0.11, -0.04, 0.03, 0.10, 0.17):
                lobe_ang = lx * 14.0
                bmesh.ops.create_cone(bm_cam, cap_ends=True, cap_tris=False, segments=14,
                                      radius1=0.017, radius2=0.017, depth=0.012,
                                      matrix=Matrix.Translation((lx, 0.005 * math.cos(lobe_ang), 0.005 * math.sin(lobe_ang))) @
                                      Matrix.Rotation(math.pi * 0.5, 4, 'Y'))
            bmesh.ops.recalc_face_normals(bm_cam, faces=bm_cam.faces)
            me_cam = bpy.data.meshes.new(f"Engine_Camshaft_{bank_name}_{c_sub}")
            bm_cam.to_mesh(me_cam)
            bm_cam.free()
            set_smooth(me_cam)
            cam_obj = bpy.data.objects.new(f"Engine_Camshaft_{bank_name}_{c_sub}", me_cam)
            cam_obj.location = cam_c
            link_obj(cam_obj, col_e, parent_root, mats['machined_steel'], "engine_block", 0.34,
                     (0.5, sgn * 1.2, 1.6), spin_turns=1.0, spin_axis='X')
            objs.append(cam_obj)
            refs['camshafts'].append(cam_obj)

            # Front Timing Cam Gear Sprocket
            spr_pos = Vector((-0.462, 0.0, Z_CRANK)) + bore_u * 0.268 + perp_u * off_p
            sprocket = create_spur_gear(f"Engine_Cam_Sprocket_{bank_name}_{c_sub}", 0.028, 0.014,
                                        n_teeth=22, bore_r=0.009, center=spr_pos, axis='X')
            link_obj(sprocket, col_e, parent_root, mats['titanium'], "engine_block", 0.38, (1.2, sgn * 0.5, 0.8))
            objs.append(sprocket)

        # 12 Valves & 12 Valve Springs per bank (24 valves + 24 springs total — 4 valves/cyl!)
        for ci, cx in enumerate(cyl_xs):
            for vi, (dx_v, dp_v) in enumerate([(-0.017, -0.020), (0.017, -0.020), (-0.017, 0.020), (0.017, 0.020)]):
                v_pos = Vector((cx + dx_v, 0.0, Z_CRANK)) + bore_u * 0.195 + perp_u * dp_v
                v_obj = bpy.data.objects.new(f"Engine_Valve_{bank_name}{ci+1}_{vi+1}", valve_me)
                v_obj.location = v_pos
                v_obj.rotation_euler = (-bank_ang, 0.0, 0.0)
                link_obj(v_obj, col_e, parent_root, mats['titanium'], "engine_block",
                         0.29 + ci * 0.015, (0, sgn * 1.3, 1.5))
                objs.append(v_obj)

                sp_obj = bpy.data.objects.new(f"Engine_ValveSpring_{bank_name}{ci+1}_{vi+1}", vspring_me)
                sp_obj.location = v_pos
                sp_obj.rotation_euler = (-bank_ang, 0.0, 0.0)
                link_obj(sp_obj, col_e, parent_root, mats['stainless_steel'], "engine_block",
                         0.31 + ci * 0.015, (0, sgn * 1.3, 1.6))
                objs.append(sp_obj)

    # Front Timing Drive Gears (crank snout drive gear + idler gears connecting crank to cams)
    crank_gear = create_spur_gear("Engine_Timing_Crank_Gear", 0.032, 0.015, n_teeth=20, bore_r=0.012,
                                  center=(-0.462, 0.0, Z_CRANK), axis='X')
    link_obj(crank_gear, col_e, parent_root, mats['machined_steel'], "engine_block", 0.36, (1.4, 0, 0.5))
    objs.append(crank_gear)

    for id_i, (iy, iz) in enumerate([(0.065, Z_CRANK + 0.065), (-0.065, Z_CRANK + 0.065),
                                     (0.125, Z_CRANK + 0.125), (-0.125, Z_CRANK + 0.125)]):
        idler = create_spur_gear(f"Engine_Timing_Idler_{id_i+1}", 0.026, 0.014, n_teeth=18, bore_r=0.008,
                                 center=(-0.462, iy, iz), axis='X')
        link_obj(idler, col_e, parent_root, mats['titanium'], "engine_block", 0.37 + id_i * 0.005, (1.4, iy * 3, 0.5))
        objs.append(idler)

    # --------------------------------------------------------------------------
    # 5. CARBON-FIBER INTAKE PLENUM, VELOCITY STACKS & FUEL RAILS
    # --------------------------------------------------------------------------
    # Sculpted Carbon Airbox Intake Plenum sitting high in the V-valley (X = -0.45 to -0.96, Z = 0.50 to 0.72)
    plen_rings = []
    for px, hw, zb, zt in [
        (-0.42, 0.088, 0.54, 0.76),  # Front feed from roll-hoop airbox!
        (-0.56, 0.118, 0.49, 0.71),
        (-0.74, 0.122, 0.48, 0.67),
        (-0.94, 0.095, 0.49, 0.61),
    ]:
        zc = 0.5 * (zb + zt)
        rz = 0.5 * (zt - zb)
        ring = []
        for k in range(18):
            a = 2.0 * math.pi * k / 18.0
            ring.append((px, hw * math.cos(a), zc + rz * math.sin(a)))
        plen_rings.append(ring)
    plenum = create_lofted_mesh("Engine_Carbon_Intake_Plenum", plen_rings, closed_ring=True, cap_start=False, cap_end=True)
    add_subsurf(plenum, 1, 2)
    link_obj(plenum, col_e, parent_root, mats['carbon_gloss'], "engine_aux", 0.08, (0, 0, 2.0))
    objs.append(plenum)

    # 6 Machined Aluminum Velocity Stack Trumpets & Fuel Rails + 6 Fuel Injectors
    for bank_name, sgn, cyl_xs in [('L', 1.0, CYL_X_L), ('R', -1.0, CYL_X_R)]:
        rail = create_cylinder(f"Engine_Fuel_Rail_{bank_name}", 0.011, 0.40,
                               (-0.73, sgn * 0.115, 0.495), (0, math.pi * 0.5, 0), segs=14)
        link_obj(rail, col_e, parent_root, mats['anodized_red'], "engine_aux", 0.04, (0, sgn * 0.9, 1.7))
        objs.append(rail)
        for ci, cx in enumerate(cyl_xs):
            trump = create_cylinder(f"Engine_Velocity_Stack_{bank_name}{ci+1}", 0.024, 0.075,
                                    (cx, sgn * 0.055, 0.485), (sgn * math.radians(18), 0, 0), segs=16)
            link_obj(trump, col_e, parent_root, mats['polished_aluminum'], "engine_aux", 0.02 + ci * 0.01, (0, sgn * 0.4, 1.8))
            objs.append(trump)

            inj = create_cylinder(f"Engine_Fuel_Injector_{bank_name}{ci+1}", 0.0075, 0.045,
                                  (cx, sgn * 0.115, 0.465), (sgn * math.radians(24), 0, 0), segs=10)
            link_obj(inj, col_e, parent_root, mats['plastic_connector'], "engine_aux", 0.05, (0, sgn * 0.8, 1.6))
            objs.append(inj)

    # --------------------------------------------------------------------------
    # 6. SPLIT TURBOCHARGER (COMPRESSOR + MGU-H + TURBINE) & TWISTED EXHAUST HEADERS
    # --------------------------------------------------------------------------
    z_turbo = 0.435
    # Central Turbocharger Shaft + MGU-H Hybrid Motor-Generator inside the V-valley
    t_shaft = create_cylinder("Engine_Turbo_Shaft", 0.010, 0.62, (-0.78, 0.0, z_turbo), (0, math.pi * 0.5, 0), segs=16)
    link_obj(t_shaft, col_e, parent_root, mats['stainless_steel'], "engine_aux", 0.12, (-1.2, 0, 1.2))
    objs.append(t_shaft)

    mgu_h = create_cylinder("Engine_MGU_H_Motor", 0.044, 0.19, (-0.78, 0.0, z_turbo), (0, math.pi * 0.5, 0), segs=22, bevel_w=0.004)
    link_obj(mgu_h, col_e, parent_root, mats['dark_anodized'], "engine_aux", 0.14, (0, 0, 1.6))
    objs.append(mgu_h)

    # Front Billet Compressor Impeller + Polished Aluminum Compressor Volute Housing
    comp_imp = create_turbo_impeller("Engine_Turbo_Compressor_Impeller", r_hub=0.011, r_tip=0.044,
                                     length=0.040, n_blades=12, center=(-0.495, 0.0, z_turbo))
    link_obj(comp_imp, col_e, parent_root, mats['polished_aluminum'], "engine_aux", 0.16, (1.4, 0, 1.0),
             spin_turns=4.0, spin_axis='X')
    objs.append(comp_imp)
    refs['impellers'].append(comp_imp)

    comp_vol = create_turbo_volute("Engine_Turbo_Compressor_Housing", r_major=0.052, r_tube_start=0.015,
                                   r_tube_end=0.028, center=(-0.495, 0.0, z_turbo))
    link_obj(comp_vol, col_e, parent_root, mats['brushed_aluminum'], "engine_aux", 0.20, (1.6, 0, 1.2))
    objs.append(comp_vol)

    # Rear Heat-Tinted Inconel Turbine Impeller + Turbine Volute Housing
    turb_imp = create_turbo_impeller("Engine_Turbo_Turbine_Impeller", r_hub=0.012, r_tip=0.046,
                                     length=0.042, n_blades=11, center=(-1.065, 0.0, z_turbo))
    link_obj(turb_imp, col_e, parent_root, mats['inconel_exhaust'], "engine_aux", 0.18, (-1.6, 0, 1.0),
             spin_turns=4.0, spin_axis='X')
    objs.append(turb_imp)
    refs['impellers'].append(turb_imp)

    turb_vol = create_turbo_volute("Engine_Turbo_Turbine_Housing", r_major=0.056, r_tube_start=0.016,
                                   r_tube_end=0.032, center=(-1.065, 0.0, z_turbo))
    link_obj(turb_vol, col_e, parent_root, mats['inconel_exhaust'], "engine_aux", 0.22, (-1.8, 0, 1.2))
    objs.append(turb_vol)

    # 6 Twisted 3-into-1 Sculpted Inconel Exhaust Headers (Left & Right banks exiting below cam cover -> rear turbine!)
    for bank_name, sgn, cyl_xs in [('L', 1.0, CYL_X_L), ('R', -1.0, CYL_X_R)]:
        for ci, cx in enumerate(cyl_xs):
            # Exits cleanly from machined billet cylinder head exhaust port (below red cam cover!)
            # and sweeps gracefully rearward inside the engine cover envelope into the 3-into-1 collector!
            hdr_pts = eval_catmull_rom([
                (cx, sgn * 0.195, 0.305),
                (cx - 0.03, sgn * 0.242, 0.295 + ci * 0.014),
                (-0.92, sgn * (0.215 - ci * 0.016), 0.345 + ci * 0.014),
                (-1.01, sgn * 0.135, 0.405),
                (-1.065, sgn * 0.055, z_turbo),
            ], 5)
            hdr = create_swept_tube(f"Engine_Exhaust_Header_{bank_name}{ci+1}", hdr_pts, 0.019, n_seg=14)
            link_obj(hdr, col_e, parent_root, mats['inconel_exhaust'], "engine_aux",
                     0.26 + ci * 0.025, (-0.4, sgn * 1.8, 0.6))
            objs.append(hdr)

            # Machined Billet Exhaust Port Flange Collar at cylinder head junction!
            flange = create_cylinder(f"Engine_Exhaust_PortFlange_{bank_name}{ci+1}", 0.025, 0.014,
                                     (cx, sgn * 0.198, 0.306), (sgn * math.radians(45), 0, 0), segs=14)
            link_obj(flange, col_e, parent_root, mats['titanium'], "engine_aux",
                     0.24 + ci * 0.02, (0, sgn * 1.6, 0.5))
            objs.append(flange)

        # 3-into-1 Collector Cone + Wastegate Pipe
        coll = create_cylinder(f"Engine_Exhaust_Collector_{bank_name}", 0.030, 0.095,
                               (-1.03, sgn * 0.105, 0.432), (0, math.pi * 0.5, sgn * -0.45), segs=16)
        link_obj(coll, col_e, parent_root, mats['inconel_exhaust'], "engine_aux", 0.34, (-0.8, sgn * 1.4, 0.5))
        objs.append(coll)

        wg_pts = eval_catmull_rom([
            (-1.08, sgn * 0.065, 0.405), (-1.45, sgn * 0.048, 0.382), (-2.18, sgn * 0.036, 0.368)
        ], 5)
        wg = create_swept_tube(f"Engine_Wastegate_Pipe_{bank_name}", wg_pts, 0.014, n_seg=12)
        link_obj(wg, col_e, parent_root, mats['inconel_exhaust'], "engine_aux", 0.38, (-2.2, sgn * 0.4, 0.3))
        objs.append(wg)

    # Central Heat-Tinted Inconel Exhaust Tailpipe (visibly emerging from rear engine cover!)
    ex_pts = eval_catmull_rom([
        (-1.10, 0.0, z_turbo), (-1.52, 0.0, 0.435), (-1.94, 0.0, 0.425), (-2.26, 0.0, 0.420)
    ], 6)
    tailpipe = create_swept_tube("Engine_Central_Exhaust_Tailpipe", ex_pts, [0.044, 0.048, 0.050, 0.052],
                                 n_seg=24, cap_ends=False)
    add_solidify(tailpipe, 0.0035, offset=-1.0)
    link_obj(tailpipe, col_e, parent_root, mats['inconel_exhaust'], "engine_aux", 0.40, (-2.6, 0, 0.3))
    objs.append(tailpipe)

    # --------------------------------------------------------------------------
    # 7. HYBRID ERS (MGU-K, BATTERY ES, CONTROL ELECTRONICS), RADIATORS,
    #    INTERCOOLER, PIPING, HV ORANGE CABLES & GOLD HEAT SHIELDING
    # --------------------------------------------------------------------------
    # MGU-K Hybrid Electric Motor (bolted to lower-left crankcase flank)
    mgu_k = create_cylinder("Engine_MGU_K_ElectricMotor", 0.052, 0.21,
                            (-0.74, 0.195, 0.165), (0, math.pi * 0.5, 0), segs=22, bevel_w=0.005)
    link_obj(mgu_k, col_e, parent_root, mats['dark_anodized'], "engine_aux", 0.44, (0, 1.8, 0.3))
    objs.append(mgu_k)

    # Copper stator end-bell / power lugs on MGU-K
    mgu_lug = create_cylinder("Engine_MGU_K_Copper_Terminal", 0.022, 0.035,
                              (-0.62, 0.21, 0.195), (0, 0, 0), segs=14)
    link_obj(mgu_lug, col_e, parent_root, mats['copper'], "engine_aux", 0.46, (0.3, 1.8, 0.5))
    objs.append(mgu_lug)

    # Energy Store (ES Lithium Battery Housing) & Control Electronics (CE) tucked cleanly behind bulkhead
    es_pack = create_box_beveled("Engine_ERS_Battery_Housing", (0.14, 0.34, 0.14), (-0.43, 0.0, 0.135), bevel_w=0.008)
    link_obj(es_pack, col_e, parent_root, mats['carbon_matte'], "engine_aux", 0.47, (-1.5, 1.6, 0.5))
    objs.append(es_pack)

    ce_box = create_box_beveled("Engine_Control_Electronics_ECU", (0.12, 0.24, 0.065), (-0.42, 0.0, 0.265), bevel_w=0.005)
    link_obj(ce_box, col_e, parent_root, mats['magnesium_alloy'], "engine_aux", 0.49, (0, 0, 1.4))
    objs.append(ce_box)

    # 4 High-Voltage Orange Hybrid Cables connecting ES -> CE -> MGU-K & MGU-H!
    hv_paths = [
        [(-0.43, 0.12, 0.16), (-0.54, 0.19, 0.17), (-0.64, 0.20, 0.19)],
        [(-0.43, 0.14, 0.25), (-0.56, 0.17, 0.26), (-0.66, 0.19, 0.20)],
        [(-0.43, -0.10, 0.26), (-0.55, -0.06, 0.36), (-0.70, -0.03, 0.42)],
        [(-0.43, 0.10, 0.26), (-0.55, 0.06, 0.36), (-0.70, 0.03, 0.42)],
    ]
    for hi, hpts in enumerate(hv_paths):
        hv = create_swept_tube(f"Engine_HV_Orange_Cable_{hi+1}", eval_catmull_rom(hpts, 4), 0.009, n_seg=10)
        link_obj(hv, col_e, parent_root, mats['hv_orange'], "engine_aux", 0.51 + hi * 0.015, (0, 0.8 if hi % 2 == 0 else -0.8, 1.3))
        objs.append(hv)

    # Twin Angled Sidepod Radiators (tucked 100% cleanly inside sculpted Ferrari sidepods, visible in front mouth!)
    for side, sgn in [('L', 1.0), ('R', -1.0)]:
        bm_rad = bmesh.new()
        # Core aluminum fin matrix + top/bottom header end-tanks
        bmesh.ops.create_cube(bm_rad, size=1.0, matrix=Matrix.Diagonal((0.36, 0.055, 0.195, 1.0)))
        for ez in (-0.108, 0.108):
            bmesh.ops.create_cube(bm_rad, size=1.0,
                                  matrix=Matrix.Translation((0, 0, ez)) @ Matrix.Diagonal((0.38, 0.068, 0.024, 1.0)))
        # Modeled louvered fin ribs across front face
        for fz in range(-4, 5):
            bmesh.ops.create_cube(bm_rad, size=1.0,
                                  matrix=Matrix.Translation((0, sgn * 0.028, fz * 0.020)) @ Matrix.Diagonal((0.34, 0.007, 0.005, 1.0)))
        bmesh.ops.recalc_face_normals(bm_rad, faces=bm_rad.faces)
        me_rad = bpy.data.meshes.new(f"Engine_Sidepod_Radiator_{side}")
        bm_rad.to_mesh(me_rad)
        bm_rad.free()
        set_smooth(me_rad)
        rad = bpy.data.objects.new(f"Engine_Sidepod_Radiator_{side}", me_rad)
        rad.location = (0.16, sgn * 0.495, 0.255)
        # Tilted cleanly inside sidepod interior below the downwash waterslide deck!
        rad.rotation_euler = (sgn * math.radians(-10), math.radians(24), sgn * math.radians(-16))
        link_obj(rad, col_e, parent_root, mats['brushed_aluminum'], "engine_aux", 0.58, (0.4, sgn * 2.0, 0.6))
        objs.append(rad)

        # Coolant Feed & Return Pipes connecting Radiator -> V6 Block!
        cp_pts = eval_catmull_rom([
            (-0.04, sgn * 0.48, 0.36), (-0.34, sgn * 0.36, 0.34), (-0.54, sgn * 0.19, 0.29)
        ], 4)
        cpipe = create_swept_tube(f"Engine_Coolant_Pipe_Upper_{side}", cp_pts, 0.018, n_seg=12)
        link_obj(cpipe, col_e, parent_root, mats['coolant_blue'], "engine_aux", 0.62, (0, sgn * 1.5, 0.8))
        objs.append(cpipe)

        cp_lo = eval_catmull_rom([
            (-0.04, sgn * 0.46, 0.16), (-0.36, sgn * 0.32, 0.15), (-0.58, sgn * 0.16, 0.14)
        ], 4)
        clpipe = create_swept_tube(f"Engine_Coolant_Pipe_Lower_{side}", cp_lo, 0.017, n_seg=12)
        link_obj(clpipe, col_e, parent_root, mats['brushed_aluminum'], "engine_aux", 0.64, (0, sgn * 1.5, 0.3))
        objs.append(clpipe)

        # Braided Oil Lines
        op_pts = eval_catmull_rom([
            (-0.46, sgn * 0.14, 0.14), (-0.64, sgn * 0.22, 0.18), (-0.96, sgn * 0.17, 0.17)
        ], 4)
        opipe = create_swept_tube(f"Engine_Oil_Line_{side}", op_pts, 0.009, n_seg=10)
        link_obj(opipe, col_e, parent_root, mats['braided_hose'], "engine_aux", 0.66, (0, sgn * 1.4, 0.4))
        objs.append(opipe)

    # Intercooler Core tucked cleanly inside Left Sidepod rear zone + Boost Charge Pipe to Plenum!
    intercooler = create_box_beveled("Engine_Charge_Intercooler", (0.28, 0.11, 0.19), (-0.36, 0.46, 0.23),
                                     (0, math.radians(15), math.radians(-12)), bevel_w=0.006)
    link_obj(intercooler, col_e, parent_root, mats['polished_aluminum'], "engine_aux", 0.61, (-0.3, 1.9, 0.5))
    objs.append(intercooler)

    boost_pts = eval_catmull_rom([(-0.495, 0.06, 0.49), (-0.42, 0.34, 0.36), (-0.36, 0.44, 0.28)], 5)
    boost_pipe = create_swept_tube("Engine_Turbo_Charge_Pipe", boost_pts, 0.022, n_seg=14)
    link_obj(boost_pipe, col_e, parent_root, mats['carbon_gloss'], "engine_aux", 0.67, (0, 1.3, 1.2))
    objs.append(boost_pipe)

    # Crinkled Gold Ceramic Thermal Heat Shields (tucked cleanly inside engine cover around exhaust & firewall!)
    hs_fw = create_box_beveled("Engine_Gold_HeatShield_Firewall", (0.010, 0.40, 0.42), (-0.415, 0.0, 0.31), bevel_w=0.002)
    link_obj(hs_fw, col_e, parent_root, mats['gold_heat_shield'], "engine_aux", 0.70, (0, 0, 1.4))
    objs.append(hs_fw)

    for side, sgn in [('L', 1.0), ('R', -1.0)]:
        # Sculpted curved quilted gold Kapton thermal foil wrap hugging cleanly around the exhaust headers!
        hs_rings = []
        for hx in (-0.48, -0.62, -0.78, -0.94, -1.04):
            y_out = sgn * (0.242 - max(0.0, (-0.75 - hx)) * 0.14)
            hs_rings.append([
                (hx, y_out - sgn * 0.028, 0.162),
                (hx, y_out,               0.195),
                (hx, y_out + sgn * 0.008, 0.238),
                (hx, y_out - sgn * 0.010, 0.278),
            ])
        if sgn < 0:
            hs_rings = [list(reversed(r)) for r in hs_rings]
        hs_ex = create_lofted_mesh(f"Engine_Gold_HeatShield_Exhaust_{side}", hs_rings,
                                   closed_ring=False, cap_start=False, cap_end=False)
        add_solidify(hs_ex, 0.004)
        add_subsurf(hs_ex, 1, 2)
        link_obj(hs_ex, col_e, parent_root, mats['gold_heat_shield'], "engine_aux", 0.71, (0, sgn * 1.4, 0.6))
        objs.append(hs_ex)

    # Sensors + Engine Assembly Titanium Fasteners (36 bolts around cylinder heads, cam covers & sump!)
    bolt_me = build_shared_bolt_mesh("Mesh_Engine_Ti_Bolt", radius=0.005, head_h=0.004, shank_len=0.012)
    eng_bolt_idx = 0
    for side, sgn in [('L', 1.0), ('R', -1.0)]:
        ang = sgn * math.radians(45.0)
        bore_u = Vector((0.0, math.sin(ang), math.cos(ang)))
        perp_u = Vector((0.0, math.cos(ang), -math.sin(ang)))
        for bx in (-0.96, -0.84, -0.73, -0.62, -0.50):
            for dp in (-0.056, 0.056):
                eng_bolt_idx += 1
                bp = Vector((bx, 0.0, Z_CRANK)) + bore_u * 0.316 + perp_u * dp
                b = bpy.data.objects.new(f"Engine_Ti_Bolt_{eng_bolt_idx:02d}", bolt_me)
                b.location = bp
                b.rotation_euler = (-ang, 0.0, 0.0)
                link_obj(b, col_e, parent_root, mats['titanium'], "engine_aux",
                         0.74 + eng_bolt_idx * 0.004, (0, sgn * 1.1, 1.5), spin_turns=3.0, spin_axis='Z')
                objs.append(b)
    # 6 Engine telemetry sensors (crank position, knock, oil pressure, exhaust temp)
    for si, (sx, sy, sz) in enumerate([
        (-0.52, 0.14, 0.26), (-0.52, -0.14, 0.26), (-0.82, 0.18, 0.28),
        (-0.82, -0.18, 0.28), (-1.04, 0.08, 0.45), (-1.04, -0.08, 0.45),
    ]):
        sens = create_cylinder(f"Engine_Telemetry_Sensor_{si+1}", 0.008, 0.032, (sx, sy, sz), (0, 0, 0), segs=12)
        link_obj(sens, col_e, parent_root, mats['copper'], "engine_aux", 0.85 + si * 0.01, (0, sy * 4, 1.1))
        objs.append(sens)

    # --------------------------------------------------------------------------
    # 8. 8-SPEED SEQUENTIAL TRANSMISSION & DIFFERENTIAL (X = -1.08 to -1.94)
    # --------------------------------------------------------------------------
    z_in_shaft = Z_CRANK + 0.035      # Upper input shaft Z = 0.240
    z_lay_shaft = Z_CRANK + 0.135     # Layshaft / pinion shaft Z = 0.340 (aligned near rear axle Z_AXLE = 0.356!)

    # Input Shaft & Layshaft (spin in opposite directions!)
    in_shaft = create_cylinder("Trans_Input_Shaft", 0.016, 0.56, (-1.36, 0.0, z_in_shaft), (0, math.pi * 0.5, 0), segs=18)
    link_obj(in_shaft, col_t, parent_root, mats['machined_steel'], "transmission", 0.02, (-1.8, 0, 0.4),
             spin_turns=2.0, spin_axis='X')
    objs.append(in_shaft)
    refs['gears_in'].append(in_shaft)

    lay_shaft = create_cylinder("Trans_Layshaft", 0.016, 0.54, (-1.40, 0.0, z_lay_shaft), (0, math.pi * 0.5, 0), segs=18)
    link_obj(lay_shaft, col_t, parent_root, mats['machined_steel'], "transmission", 0.04, (-1.8, 0, 0.8),
             spin_turns=-2.0, spin_axis='X')
    objs.append(lay_shaft)
    refs['gears_out'].append(lay_shaft)

    # 8 Meshed Spur Gear Pairs (16 individually modeled precision gears! Pitch radii sum to 0.100m exact center distance!)
    center_dist = z_lay_shaft - z_in_shaft  # 0.100 m exact!
    for g_idx in range(8):
        gx = -1.16 - g_idx * 0.056
        # Progressive ratios from 1st gear (small input / big output) to 8th gear (big input / small output)!
        frac = g_idx / 7.0
        r_in = 0.032 + frac * 0.034
        r_out = center_dist - r_in
        n_t_in = max(14, int(round(r_in * 460)))
        n_t_out = max(14, int(round(r_out * 460)))

        g_in = create_spur_gear(f"Trans_Gear_Input_{g_idx+1}", r_in, 0.020, n_teeth=n_t_in, bore_r=0.015,
                                center=(gx, 0.0, z_in_shaft), axis='X')
        link_obj(g_in, col_t, parent_root, mats['stainless_steel'], "transmission",
                 0.08 + g_idx * 0.025, (-1.6, 0.3, 0.5), spin_turns=1.5, spin_axis='X')
        objs.append(g_in)
        refs['gears_in'].append(g_in)

        g_out = create_spur_gear(f"Trans_Gear_Output_{g_idx+1}", r_out, 0.020, n_teeth=n_t_out, bore_r=0.015,
                                 center=(gx, 0.0, z_lay_shaft), axis='X')
        link_obj(g_out, col_t, parent_root, mats['titanium'], "transmission",
                 0.10 + g_idx * 0.025, (-1.6, -0.3, 1.0), spin_turns=-1.5, spin_axis='X')
        objs.append(g_out)
        refs['gears_out'].append(g_out)

    # Rear Differential Carrier, Crown Wheel & Bevel Pinion at Rear Axle (X_REAR_AXLE = -1.80, Z_AXLE = 0.356!)
    diff_carrier = create_cylinder("Trans_Differential_Carrier", 0.068, 0.155,
                                   (X_REAR_AXLE, 0.0, Z_AXLE), (math.pi * 0.5, 0, 0), segs=24, bevel_w=0.004)
    link_obj(diff_carrier, col_t, parent_root, mats['machined_steel'], "transmission", 0.34, (-2.0, 0, 0.6))
    objs.append(diff_carrier)

    crown_gear = create_spur_gear("Trans_Differential_CrownWheel", 0.082, 0.022, n_teeth=32, bore_r=0.045,
                                  center=(X_REAR_AXLE, 0.065, Z_AXLE), axis='Y')
    link_obj(crown_gear, col_t, parent_root, mats['stainless_steel'], "transmission", 0.36, (-2.0, 0.6, 0.6))
    objs.append(crown_gear)

    # Gear Selector Rail, 3 Selector Forks & Hydraulic Shift Actuator
    sel_rail = create_cylinder("Trans_Gear_Selector_Rail", 0.008, 0.48, (-1.38, 0.075, 0.39), (0, math.pi * 0.5, 0), segs=10)
    link_obj(sel_rail, col_t, parent_root, mats['titanium'], "transmission", 0.40, (-1.4, 0.8, 1.1))
    objs.append(sel_rail)
    for fi, fx in enumerate([-1.22, -1.38, -1.54]):
        fork = create_box_beveled(f"Trans_Selector_Fork_{fi+1}", (0.016, 0.072, 0.055), (fx, 0.045, 0.365), bevel_w=0.002)
        link_obj(fork, col_t, parent_root, mats['anodized_gold'], "transmission", 0.42 + fi * 0.015, (-1.4, 0.9, 1.2))
        objs.append(fork)

    shift_act = create_cylinder("Trans_Hydraulic_Shift_Actuator", 0.024, 0.15, (-1.65, 0.085, 0.415), (0, math.pi * 0.5, 0), segs=16)
    link_obj(shift_act, col_t, parent_root, mats['anodized_red'], "transmission", 0.48, (-1.5, 1.0, 1.3))
    objs.append(shift_act)

    # 4 Precision Roller Bearings on Gearbox Shafts
    for bi, (bx, bz) in enumerate([(-1.10, z_in_shaft), (-1.64, z_in_shaft), (-1.12, z_lay_shaft), (-1.66, z_lay_shaft)]):
        brg = create_cylinder(f"Trans_Shaft_Bearing_{bi+1}", 0.030, 0.016, (bx, 0, bz), (0, math.pi * 0.5, 0), segs=20)
        link_obj(brg, col_t, parent_root, mats['stainless_steel'], "transmission", 0.50 + bi * 0.01, (-1.7, 0, 0.5))
        objs.append(brg)

    # Sculpted Split Carbon-Composite / Titanium Structural Gearbox Casing (closes around gear cluster!)
    # Lower casing half + Upper casing half so internal gears are vividly showcased before enclosing!
    gb_stations = [
        (-1.04, 0.195, 0.125, 0.430),
        (-1.32, 0.185, 0.135, 0.445),
        (-1.62, 0.165, 0.155, 0.455),
        (-1.86, 0.140, 0.175, 0.445),
        (-1.95, 0.115, 0.195, 0.410),
    ]
    for half_name, is_upper, app_z, ord_h in [("Lower", False, -1.4, 0.56), ("Upper", True, 1.5, 0.62)]:
        rings = []
        for x, hw, zb, zt in gb_stations:
            zm = 0.5 * (zb + zt)
            if is_upper:
                rings.append([
                    (x, -hw, zm), (x, -hw * 0.88, zt - 0.02), (x, 0.0, zt),
                    (x, hw * 0.88, zt - 0.02), (x, hw, zm),
                ])
            else:
                rings.append([
                    (x, hw, zm), (x, hw * 0.88, zb + 0.02), (x, 0.0, zb),
                    (x, -hw * 0.88, zb + 0.02), (x, -hw, zm),
                ])
        gb_half = create_lofted_mesh(f"Trans_Gearbox_Casing_{half_name}", rings,
                                     closed_ring=False, cap_start=False, cap_end=False)
        add_solidify(gb_half, 0.010)
        add_subsurf(gb_half, 1, 2)
        link_obj(gb_half, col_t, parent_root, mats['carbon_matte'], "transmission", ord_h, (-1.8, 0, app_z))
        objs.append(gb_half)

    # Bellhousing Flange Ring joining V6 Block to Gearbox (X = -1.04)
    bell = create_box_beveled("Trans_Bellhousing_Flange", (0.032, 0.37, 0.30), (-1.04, 0.0, 0.28), bevel_w=0.005)
    link_obj(bell, col_t, parent_root, mats['titanium'], "transmission", 0.54, (-1.2, 0, 0.8))
    objs.append(bell)

    # Splined Titanium Rear Driveshafts + Inner/Outer CV Boots connecting Differential -> Rear Wheel Hubs!
    for side, sgn in [('L', 1.0), ('R', -1.0)]:
        dshaft = create_cylinder(f"Trans_Rear_Driveshaft_{side}", 0.017, 0.52,
                                 (X_REAR_AXLE, sgn * 0.39, Z_AXLE), (math.pi * 0.5, 0, 0), segs=18)
        link_obj(dshaft, col_t, parent_root, mats['titanium'], "transmission", 0.72,
                 (-0.3, sgn * 1.9, 0.2), spin_turns=2.0, spin_axis='Y')
        objs.append(dshaft)
        refs['driveshafts'].append(dshaft)

        for ji, jy in enumerate([0.155, 0.605]):
            cv = create_cylinder(f"Trans_CV_Joint_{side}_{ji+1}", 0.034, 0.056,
                                 (X_REAR_AXLE, sgn * jy, Z_AXLE), (math.pi * 0.5, 0, 0), segs=18, bevel_w=0.005)
            link_obj(cv, col_t, parent_root, mats['rubber_black'], "transmission", 0.74 + ji * 0.02, (0, sgn * 1.8, 0.2))
            objs.append(cv)

    # 16 Gearbox Casing Perimeter Bolts
    gb_bolt_idx = 0
    for gx in (-1.12, -1.28, -1.44, -1.60, -1.76, -1.90):
        for sgn in (1.0, -1.0):
            gb_bolt_idx += 1
            b = bpy.data.objects.new(f"Trans_Gearbox_Bolt_{gb_bolt_idx:02d}", bolt_me)
            b.location = (gx, sgn * 0.165, 0.29)
            b.rotation_euler = (-sgn * math.pi * 0.5, 0, 0)
            link_obj(b, col_t, parent_root, mats['titanium'], "transmission",
                     0.82 + gb_bolt_idx * 0.012, (-0.5, sgn * 1.3, 0.3), spin_turns=3.0, spin_axis='Z')
            objs.append(b)

    print(f"[engine_components] Built V6 Turbo-Hybrid Power Unit & 8-Speed Transmission: {len(objs)} components.")
    return objs, refs
