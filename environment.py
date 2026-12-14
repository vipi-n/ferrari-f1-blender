"""
environment.py — Photorealistic Maranello-Inspired Ferrari Engineering Studio
& Monza / Fiorano Golden-Hour Italian Formula 1 Racing Circuit (V2 Overhaul).

Architectural & Spatial Continuity:
- Sealed Maranello Engineering Bay: X in [-12.0, +10.0], Y in [-9.5, +9.5], Z in [0.0, 6.2]
  * Honed tiled concrete floor + flush dark-slate precision setup pad with recessed LED border
  * Fluted dark-metal architectural cladding, lower concrete plinth, true H-beam columns &
    open-web steel roof trusses, warm-lit smoked-glass mezzanine observation gallery
  * Realistic low-profile dark-steel rolling tool trolleys with subtle red drawer trims & casters,
    rolling 4-tire F1 slick tire rack, sleek carbon pit-wall telemetry carts, hydraulic lift gear
  * Articulated 6-panel ribbed insulated automatic garage door (X = +10.02) with tracks & roller drum
- Seamless Outdoor Italian F1 Racing Circuit: X = +10.0 -> +380.0 m
  * Multi-scale basalt aggregate asphalt with dual rubbered tracks, weathered white FIA F1 starting
    grid boxes, sawtooth red/white scuffed curbs, Jersey walls, double-wave Armco, Tecpro modules,
    distance boards & slanted FIA catch fencing
  * Architectural 2-story glass-and-steel F1 Pit & Paddock Club complex with warm backlit interior
    hospitality suites, cantilevered steel canopy & pit gantries
  * Detailed multi-tier Italian grandstands with cylindrical steel columns, open roof trusses,
    handrails, VIP skyboxes & dense batched rows of individual red & dark-slate stadium seats
  * Open-truss FIA Start/Finish timing bridge (X = 86 m) with 5 4-lamp start-light pods
  * 140 organic multi-cluster backlit Mediterranean cypress & Italian stone pine trees across
    sunlit Emilia-Romagna rolling hills beneath raking golden-hour sunlight!
"""

import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

from build_formula1 import (
    get_or_create_collection, set_smooth, add_bevel,
    create_box_beveled, create_cylinder, create_revolved_mesh,
    R_TIRE, R_RIM, W_FRONT_TIRE, W_REAR_TIRE,
)


def _add_mesh_obj(name, bm, col, mat, loc=(0, 0, 0), rot=(0, 0, 0), smooth=False):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if smooth:
        set_smooth(me)
    obj = bpy.data.objects.new(name, me)
    obj.location = loc
    obj.rotation_euler = rot
    col.objects.link(obj)
    if mat is not None:
        obj.data.materials.append(mat)
    return obj


def _make_box(name, size, loc, col, mat, rot=(0, 0, 0), bevel_w=0.0):
    bm = bmesh.new()
    sx, sy, sz = size
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Diagonal((sx, sy, sz, 1.0)))
    obj = _add_mesh_obj(name, bm, col, mat, loc=loc, rot=rot, smooth=(bevel_w > 0))
    if bevel_w > 0:
        add_bevel(obj, bevel_w, 2)
    return obj


def _bm_box(bm, size, loc=(0, 0, 0), rot=(0, 0, 0)):
    sx, sy, sz = size
    m = Matrix.Translation(loc)
    if rot != (0, 0, 0):
        m = m @ Matrix.Rotation(rot[2], 4, 'Z') @ Matrix.Rotation(rot[1], 4, 'Y') @ Matrix.Rotation(rot[0], 4, 'X')
    m = m @ Matrix.Diagonal((sx, sy, sz, 1.0))
    bmesh.ops.create_cube(bm, size=1.0, matrix=m)


def _bm_cyl(bm, radius, depth, loc=(0, 0, 0), rot=(0, 0, 0), segs=12):
    m = Matrix.Translation(loc)
    if rot != (0, 0, 0):
        m = m @ Matrix.Rotation(rot[2], 4, 'Z') @ Matrix.Rotation(rot[1], 4, 'Y') @ Matrix.Rotation(rot[0], 4, 'X')
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs,
                          radius1=radius, radius2=radius, depth=depth, matrix=m)


# ==============================================================================
# 1. PREMIUM MARANELLO-INSPIRED FERRARI ENGINEERING STUDIO FACILITY
# ==============================================================================

def build_engineering_facility(mats):
    """
    Build the sealed architectural Maranello motorsport assembly studio with realistic
    industrial cladding, open-web roof trusses, warm-lit mezzanine observation gallery,
    low-profile motorsport tool trolleys, real 4-tire F1 slick rack, frameless carbon
    pit-wall telemetry carts, controlled cinema softbox lighting, and articulated garage door.
    """
    root_col = get_or_create_collection("Environment_Facility")
    refs = {
        'garage_door_root': None,
        'overhead_lights': [],
        'studio_fill_lights': [],
    }

    # --- 1. Honed Tiled Concrete Floor & Flush Dark-Slate Precision Setup Pad ---
    _make_box("Facility_Concrete_Floor", (22.4, 20.0, 0.20), (-1.0, 0.0, -0.100), root_col, mats['concrete_floor'])

    # Precision machined setup platform (7.4m x 3.9m, flush at Z = +0.0005)
    _make_box("Facility_Assembly_Platform", (7.4, 3.9, 0.020), (0.0, 0.0, -0.0095),
              root_col, mats['platform_dark'], bevel_w=0.003)

    # Flush machined aluminum corner alignment plates, wheel-scale pads & linear floor drainage grates!
    bm_pads = bmesh.new()
    for wx in (-1.80, 1.80):
        for wy in (-0.82, 0.82):
            _bm_box(bm_pads, (0.58, 0.48, 0.003), (wx, wy, 0.0018))
    for cx in (-3.45, 3.45):
        for cy in (-1.75, 1.75):
            _bm_box(bm_pads, (0.28, 0.28, 0.003), (cx, cy, 0.0016))
    # Linear industrial stainless drainage trench rails flanking the setup pad (Y = +-3.15m)
    for sgn in (1.0, -1.0):
        for dy_r in (-0.06, 0.06):
            _bm_box(bm_pads, (16.5, 0.016, 0.004), (-0.5, sgn * 3.15 + dy_r, 0.001))
        for gx_i in range(42):
            _bm_box(bm_pads, (0.04, 0.11, 0.003), (-8.4 + gx_i * 0.39, sgn * 3.15, 0.001))
    _add_mesh_obj("Facility_Platform_ScalePads", bm_pads, root_col, mats['ceiling_beam'])

    # Slim recessed white LED floor trim framing the setup pad
    led_strips = [
        ("Platform_LED_L", (7.46, 0.032, 0.003), (0.0,  1.97, 0.0012)),
        ("Platform_LED_R", (7.46, 0.032, 0.003), (0.0, -1.97, 0.0012)),
        ("Platform_LED_F", (0.032, 3.98, 0.003), ( 3.72, 0.0, 0.0012)),
        ("Platform_LED_B", (0.032, 3.98, 0.003), (-3.72, 0.0, 0.0012)),
    ]
    for lname, lsz, lpos in led_strips:
        _make_box(lname, lsz, lpos, root_col, mats['platform_led'])

    # Subtle industrial yellow safety lines flanking bay corridor & garage door threshold
    for sgn in (1.0, -1.0):
        _make_box(f"Facility_Safety_Line_{'L' if sgn > 0 else 'R'}", (18.5, 0.065, 0.002),
                  (-0.5, sgn * 4.55, 0.001), root_col, mats['safety_yellow'])
    _make_box("Facility_Safety_Line_Exit", (0.12, 7.6, 0.002), (9.35, 0.0, 0.001), root_col, mats['safety_yellow'])

    # --- 2. Sealed Architectural Enclosure + Fluted Metallic Wall Cladding & Plinth ---
    H = 6.2
    _make_box("Facility_Wall_Rear",  (0.45, 19.6, H + 0.4), (-12.0, 0.0, H * 0.5), root_col, mats['wall_dark'])
    _make_box("Facility_Wall_Left",  (22.6, 0.45, H + 0.4), (-1.0,  9.5, H * 0.5), root_col, mats['wall_dark'])
    _make_box("Facility_Wall_Right", (22.6, 0.45, H + 0.4), (-1.0, -9.5, H * 0.5), root_col, mats['wall_dark'])
    _make_box("Facility_Ceiling",    (22.8, 19.8, 0.45),    (-1.0,  0.0, H + 0.22), root_col, mats['wall_dark'])

    # Front Exit Wall (X = +10.0) with 7.6m wide x 4.5m tall Garage Portal
    _make_box("Facility_FrontWall_L",   (0.45, 5.9, H + 0.4), (10.0,  6.75, H * 0.5), root_col, mats['wall_dark'])
    _make_box("Facility_FrontWall_R",   (0.45, 5.9, H + 0.4), (10.0, -6.75, H * 0.5), root_col, mats['wall_dark'])
    _make_box("Facility_FrontWall_Top", (0.45, 8.0, 2.0),     (10.0,  0.0,  5.45),    root_col, mats['wall_dark'])

    # Architectural Fluted Wall Cladding Panels + Concrete Wainscot Plinth (real Maranello depth!)
    bm_clad = bmesh.new()
    # Left & Right wall architectural cassette panels (2.2m modules with 4cm shadow-gap reveals)
    for sgn in (1.0, -1.0):
        # Lower concrete/dark-steel wainscot kick-plinth (Z = 0..0.95m)
        _bm_box(bm_clad, (21.6, 0.14, 0.95), (-1.0, sgn * 9.22, 0.475))
        for px in range(-10, 10, 2):
            # Lower & upper architectural fluted cassettes
            _bm_box(bm_clad, (1.92, 0.08, 1.55), (px + 0.0, sgn * 9.24, 1.78))
            if sgn < 0 or px < -8 or px > 6:
                _bm_box(bm_clad, (1.92, 0.08, 2.40), (px + 0.0, sgn * 9.24, 3.92))
    # Rear wall architectural cassettes (X = -11.74)
    for py in range(-8, 9, 2):
        _bm_box(bm_clad, (0.09, 1.90, 2.30), (-11.73, float(py), 1.35))
        _bm_clad_top_z = 4.15
        _bm_box(bm_clad, (0.09, 1.90, 2.15), (-11.73, float(py), _bm_clad_top_z))
    _add_mesh_obj("Facility_Wall_Cladding_Panels", bm_clad, root_col, mats['wall_cladding'])

    # Refined Thin Ferrari-Red Architectural Recessed Feature Line (subtle, tasteful — NOT loud!)
    _make_box("Facility_Accent_Stripe_Rear",  (0.03, 18.4, 0.075), (-11.67, 0.0, 2.62), root_col, mats['tool_cabinet_red'])
    _make_box("Facility_Accent_Stripe_Right", (21.4, 0.03, 0.075), (-1.0, -9.18, 2.62), root_col, mats['tool_cabinet_red'])
    _make_box("Facility_Accent_Stripe_Front", (0.04, 7.6, 0.085),  (9.75, 0.0, 4.62),   root_col, mats['tool_cabinet_red'])

    # --- 3. True Structural Steel H-Columns, Open-Web Diagonal Roof Trusses & Cable Trays ---
    bm_steel = bmesh.new()
    col_xs = [-10.5, -6.8, -3.1, 0.6, 4.3, 8.0]
    for cx in col_xs:
        for sgn in (1.0, -1.0):
            cy = sgn * 9.04
            # True H-column profile: inner flange, outer flange, central web + bolted base plate!
            _bm_box(bm_steel, (0.28, 0.035, H), (cx, cy - sgn * 0.14, H * 0.5))
            _bm_box(bm_steel, (0.28, 0.035, H), (cx, cy + sgn * 0.14, H * 0.5))
            _bm_box(bm_steel, (0.035, 0.28, H), (cx, cy, H * 0.5))
            _bm_box(bm_steel, (0.44, 0.44, 0.045), (cx, cy, 0.022))

        # Open-Web Steel Roof Truss spanning full width (Z = 5.38..5.92)
        _bm_box(bm_steel, (0.18, 18.4, 0.09), (cx, 0.0, 5.90))   # Top chord
        _bm_box(bm_steel, (0.16, 18.4, 0.08), (cx, 0.0, 5.38))   # Bottom chord
        # Diagonal Warren truss web struts!
        for ti in range(-8, 8):
            y_mid = ti * 1.12 + 0.56
            ang_d = math.radians(28.0 if (ti % 2 == 0) else -28.0)
            _bm_box(bm_steel, (0.07, 0.07, 0.62), (cx, y_mid, 5.64), rot=(ang_d, 0.0, 0.0))

    # Longitudinal ceiling purlins, cable trays & overhead compressed-air piping
    for sgn in (1.0, -1.0):
        _bm_box(bm_steel, (21.5, 0.34, 0.06), (-1.0, sgn * 5.6, 5.22))
        _bm_box(bm_steel, (21.5, 0.06, 0.06), (-1.0, sgn * 3.1, 5.32))
        _bm_cyl(bm_steel, 0.032, 21.4, (-1.0, sgn * 6.2, 5.10), rot=(0.0, math.pi * 0.5, 0.0), segs=10)
    # Garage door side vertical guide rails & overhead roller barrel housing
    for sgn in (1.0, -1.0):
        _bm_box(bm_steel, (0.18, 0.16, 5.4), (9.86, sgn * 3.92, 2.7))
    _bm_cyl(bm_steel, 0.20, 7.9, (9.80, 0.0, 4.92), rot=(math.pi * 0.5, 0.0, 0.0), segs=16)

    _add_mesh_obj("Facility_Structural_Steel_Trusses", bm_steel, root_col, mats['ceiling_beam'])

    # --- 4. Warm-Lit Architectural Glass Mezzanine Observation Gallery (Left Wall Y = +8.6) ---
    # Smoked reflective architectural glass + dark steel mullions + warm lit interior office room behind!
    _make_box("Facility_Obs_Gallery_Glass", (14.4, 0.035, 2.35), (-1.2, 8.65, 3.85), root_col, mats['glass_wall'])
    bm_gal = bmesh.new()
    _bm_box(bm_gal, (14.6, 0.28, 0.16), (-1.2, 8.65, 2.64))   # Lower sill ledge
    _bm_box(bm_gal, (14.6, 0.28, 0.14), (-1.2, 8.65, 5.06))   # Upper header transom
    for mi in range(9):
        _bm_box(bm_gal, (0.065, 0.11, 2.42), (-8.4 + mi * 1.8, 8.65, 3.85))
    # Interior mezzanine architectural desk & acoustic ceiling slats visible dimly behind glass!
    _bm_box(bm_gal, (13.4, 0.60, 0.06), (-1.2, 9.05, 3.35))
    _add_mesh_obj("Facility_Obs_Gallery_Frames", bm_gal, root_col, mats['ceiling_beam'])

    # Warm indirect linear ceiling cove behind observation glass (gives authentic Maranello architectural warmth!)
    _make_box("Facility_Obs_WarmCove_Panel", (12.8, 0.16, 0.04), (-1.2, 9.10, 4.88),
              root_col, mats['warm_arch_light'])

    # --- 5. Articulated 6-Panel Insulated Ribbed Automatic Garage Door (X = +10.02) ---
    door_root = bpy.data.objects.new("Env_Garage_Door_Root", None)
    door_root.location = (10.02, 0.0, 0.0)
    root_col.objects.link(door_root)
    refs['garage_door_root'] = door_root

    for si in range(6):
        slat = _make_box(f"Env_Garage_Door_Slat_{si+1}", (0.14, 7.75, 0.74),
                         (0.0, 0.0, 0.38 + si * 0.76), root_col, mats['garage_door'], bevel_w=0.008)
        slat.parent = door_root
        rib = _make_box(f"Env_Garage_Door_Rib_{si+1}", (0.18, 7.70, 0.045),
                        (0.0, 0.0, 0.02 + si * 0.76), root_col, mats['ceiling_beam'])
        rib.parent = door_root
        # Slim smoked vision-slit window inset in upper door panel #4 (classic F1 factory door!)
        if si == 3:
            for wx in (-2.2, 0.0, 2.2):
                win = _make_box(f"Env_Garage_Door_Win_{wx:.0f}", (0.16, 1.45, 0.24),
                                (0.0, wx, 0.38 + si * 0.76), root_col, mats['glass_wall'])
                win.parent = door_root

    # --- 6. Realistic Low-Profile Motorsport Tool Trolleys (NO Giant Shiny Red Cubes!) ---
    # Batched by material (dark steel body, subtle red drawer trim, aluminum pulls, rubber casters)
    bm_tc_blk = bmesh.new()
    bm_tc_red = bmesh.new()
    bm_tc_alu = bmesh.new()
    bm_tc_rub = bmesh.new()

    trolley_specs = [
        (-7.4,  7.55,  1.0), (-2.0,  7.65,  1.0), ( 5.8,  7.55,  1.0),
        (-7.6, -7.55, -1.0), (-0.8, -7.65, -1.0), ( 2.6, -7.65, -1.0),
    ]
    for tx, ty, sgn in trolley_specs:
        # Dark satin powder-coated steel rolling chest (1.08m x 0.56m x 0.80m above casters)
        _bm_box(bm_tc_blk, (1.08, 0.56, 0.78), (tx, ty, 0.51))
        # Ribbed black rubber top mat + lipped edge
        _bm_box(bm_tc_rub, (1.10, 0.58, 0.028), (tx, ty, 0.915))
        # 4 rolling swivel casters underneath!
        for cx_off in (-0.44, 0.44):
            for cy_off in (-0.20, 0.20):
                _bm_cyl(bm_tc_rub, 0.055, 0.036, (tx + cx_off, ty + cy_off, 0.055),
                        rot=(math.pi * 0.5, 0.0, 0.0), segs=12)
                _bm_box(bm_tc_alu, (0.04, 0.04, 0.065), (tx + cx_off, ty + cy_off, 0.095))
        # Tubular push-bar side handle
        _bm_cyl(bm_tc_alu, 0.013, 0.46, (tx + 0.59, ty, 0.86), rot=(math.pi * 0.5, 0.0, 0.0), segs=10)
        for hy in (-0.20, 0.20):
            _bm_box(bm_tc_alu, (0.06, 0.02, 0.02), (tx + 0.56, ty + hy, 0.86))
        # 6 recessed drawer faces with subtle tasteful Ferrari-red trim & slim brushed aluminum pulls!
        for d in range(6):
            dz = 0.19 + d * 0.118
            _bm_box(bm_tc_blk, (0.96, 0.022, 0.102), (tx, ty - sgn * 0.286, dz))
            if d in (0, 5):  # Tasteful thin crimson accent band on top & bottom drawers only!
                _bm_box(bm_tc_red, (0.96, 0.026, 0.022), (tx, ty - sgn * 0.290, dz + 0.036))
            _bm_box(bm_tc_alu, (0.86, 0.018, 0.014), (tx, ty - sgn * 0.302, dz + 0.014))

    _add_mesh_obj("Facility_ToolTrolleys_Steel", bm_tc_blk, root_col, mats['tool_cabinet_black'])
    _add_mesh_obj("Facility_ToolTrolleys_RedTrim", bm_tc_red, root_col, mats['tool_cabinet_red'])
    _add_mesh_obj("Facility_ToolTrolleys_Aluminum", bm_tc_alu, root_col, mats['brushed_aluminum'])
    _add_mesh_obj("Facility_ToolTrolleys_Rubber", bm_tc_rub, root_col, mats['rubber_black'])

    # --- 7. Authentic Rolling F1 4-Tire Rack on Right Bay Flank (X = -4.5, Y = -7.25) ---
    # Instantly sells genuine Ferrari Maranello race bay!
    rack_x, rack_y = -4.5, -7.25
    bm_rk = bmesh.new()
    for sx in (-1.05, 1.05):
        _bm_cyl(bm_rk, 0.024, 1.38, (rack_x + sx, rack_y - 0.24, 0.72), segs=10)
        _bm_cyl(bm_rk, 0.024, 1.38, (rack_x + sx, rack_y + 0.24, 0.72), segs=10)
        _bm_box(bm_rk, (0.04, 0.56, 0.04), (rack_x + sx, rack_y, 0.12))
        _bm_box(bm_rk, (0.04, 0.56, 0.04), (rack_x + sx, rack_y, 1.38))
    for rz in (0.34, 1.05):
        for ry in (-0.22, 0.22):
            _bm_cyl(bm_rk, 0.020, 2.12, (rack_x, rack_y + ry, rz), rot=(0.0, math.pi * 0.5, 0.0), segs=10)
    _add_mesh_obj("Facility_F1_TireRack_Frame", bm_rk, root_col, mats['ceiling_beam'])

    # Place 4 real sculpted 18" Pirelli slick tires resting on the rack rails!
    hw_rack = W_FRONT_TIRE * 0.5
    rack_tire_prof = [
        (-hw_rack + 0.02, R_RIM), (-hw_rack, R_RIM + 0.04), (-hw_rack - 0.004, R_RIM + 0.085),
        (-hw_rack + 0.015, R_TIRE - 0.008), (0.0, R_TIRE), (hw_rack - 0.015, R_TIRE - 0.008),
        (hw_rack + 0.004, R_RIM + 0.085), (hw_rack, R_RIM + 0.04), (hw_rack - 0.02, R_RIM),
        (-hw_rack + 0.02, R_RIM),
    ]
    base_rack_tire = create_revolved_mesh("Facility_Spare_Tire_1", rack_tire_prof, n_seg=48, axis='Y',
                                          uv_sidewall=True, max_r=R_TIRE)
    base_rack_tire.data.materials.append(mats['racing_tire'])
    base_rack_tire.location = (rack_x - 0.66, rack_y, 0.64)
    base_rack_tire.rotation_euler = (0.0, 0.0, math.pi * 0.5)
    root_col.objects.link(base_rack_tire)
    for ti, dx_t in enumerate([-0.22, 0.22, 0.66], start=2):
        t_dup = bpy.data.objects.new(f"Facility_Spare_Tire_{ti}", base_rack_tire.data)
        t_dup.location = (rack_x + dx_t, rack_y, 0.64)
        t_dup.rotation_euler = (0.0, 0.0, math.pi * 0.5)
        root_col.objects.link(t_dup)

    # --- 8. Sleek Carbon Pit-Wall Telemetry Carts & Engineering Monitors (2 per side) ---
    for sgn, s_tag in [(1.0, 'L'), (-1.0, 'R')]:
        for wi, wx in enumerate([-4.6, 3.2] if sgn > 0 else [5.8]):
            wy = sgn * 7.45
            # Slim anodized aluminum & dark-carbon rolling telemetry desk
            _make_box(f"Facility_Desk_{s_tag}_{wi+1}", (1.65, 0.72, 0.045),
                      (wx, wy, 0.84), root_col, mats['carbon_matte'], bevel_w=0.004)
            for lx in (-0.72, 0.72):
                _make_box(f"Facility_DeskLeg_{s_tag}_{wi+1}_{lx:.1f}", (0.045, 0.62, 0.82),
                          (wx + lx, wy, 0.41), root_col, mats['ceiling_beam'])
            # Dual slim-bezel CAD/CFD displays angled cleanly toward the assembly pad!
            for mi, dx_m in enumerate([-0.39, 0.39]):
                mx = wx + dx_m
                my = wy - sgn * 0.08
                rot_z = sgn * math.radians(-12 if mi == 0 else 12)
                _make_box(f"Facility_MonitorFrame_{s_tag}_{wi+1}_{mi+1}", (0.72, 0.025, 0.42),
                          (mx, my, 1.24), root_col, mats['tool_cabinet_black'], rot=(0, 0, rot_z))
                _make_box(f"Facility_MonitorStand_{s_tag}_{wi+1}_{mi+1}", (0.045, 0.035, 0.22),
                          (mx, my + sgn * 0.03, 0.96), root_col, mats['brushed_aluminum'])
                bm_s = bmesh.new()
                uv_s = bm_s.loops.layers.uv.new("UVMap")
                w_m, h_m = 0.34, 0.195
                fy = -sgn * 0.016
                if sgn > 0:
                    vs = [bm_s.verts.new((-w_m, fy, -h_m)), bm_s.verts.new((w_m, fy, -h_m)),
                          bm_s.verts.new((w_m, fy, h_m)), bm_s.verts.new((-w_m, fy, h_m))]
                else:
                    vs = [bm_s.verts.new((w_m, fy, -h_m)), bm_s.verts.new((-w_m, fy, -h_m)),
                          bm_s.verts.new((-w_m, fy, h_m)), bm_s.verts.new((w_m, fy, h_m))]
                f_s = bm_s.faces.new(vs)
                for loop, uv in zip(f_s.loops, [(0, 0), (1, 0), (1, 1), (0, 1)]):
                    loop[uv_s].uv = uv
                _add_mesh_obj(f"Facility_MonitorScreen_{s_tag}_{wi+1}_{mi+1}", bm_s, root_col,
                              mats['factory_monitor'], loc=(mx, my, 1.24), rot=(0, 0, rot_z))

    # --- 9. Official Ferrari Studio Silk Softbox Scrims (Velvety Satin-Matte Crimson Gradients!) ---
    overhead_configs = [
        # (name, x, y, z, sx, sy, rot_x_deg, target_energy, color, spread_deg)
        ("Studio_Overhead_Bank_1", -5.0,  0.0, 4.55, 2.4, 3.8,  0.0, 240.0, (0.99, 0.99, 1.00), 84.0),
        ("Studio_Overhead_Bank_2", -2.1,  0.0, 4.45, 2.8, 3.6,  0.0, 370.0, (1.00, 0.99, 0.97), 84.0),
        ("Studio_Overhead_Bank_3",  0.7,  0.0, 4.38, 3.0, 3.6,  0.0, 420.0, (1.00, 0.99, 0.96), 82.0),
        ("Studio_Overhead_Bank_4",  3.5,  0.0, 4.45, 2.8, 3.6,  0.0, 330.0, (0.99, 0.99, 1.00), 84.0),
        ("Studio_Overhead_Bank_5",  6.4,  0.0, 4.55, 2.4, 3.8,  0.0, 210.0, (0.98, 0.99, 1.00), 86.0),
        # Long silky automotive side reflection scrims (carve sculpted SF-24 sidepod highlights!)
        ("Studio_SideStrip_Left",   0.2,  4.55, 2.35, 7.6, 0.85, -56.0, 260.0, (0.99, 0.99, 1.00), 78.0),
        ("Studio_SideStrip_Right",  0.2, -4.55, 2.35, 7.6, 0.85,  56.0, 235.0, (0.98, 0.99, 1.00), 78.0),
    ]

    for idx, (lname, lx, ly, lz, sx, sy, rxd, energy, color, spread_deg) in enumerate(overhead_configs):
        pmat = mats['studio_softbox'].copy()
        pmat.name = f"Mat_Softbox_{idx+1}"
        rot_e = (math.radians(rxd), 0.0, 0.0)
        _make_box(f"{lname}_Housing", (sx + 0.09, sy + 0.09, 0.075), (lx, ly, lz + 0.055),
                  root_col, mats['ceiling_beam'], rot=rot_e)
        _make_box(f"{lname}_Panel", (sx, sy, 0.018), (lx, ly, lz), root_col, pmat, rot=rot_e)

        ldata = bpy.data.lights.new(lname, type='AREA')
        ldata.shape = 'RECTANGLE'
        ldata.size = sx
        ldata.size_y = sy
        ldata.energy = energy
        ldata.color = color
        ldata.spread = math.radians(spread_deg)
        lobj = bpy.data.objects.new(lname, ldata)
        lobj.location = (lx, ly + (0.06 if rxd > 0 else (-0.06 if rxd < 0 else 0.0)), lz - 0.06)
        lobj.rotation_euler = rot_e
        root_col.objects.link(lobj)

        refs['overhead_lights'].append({
            'light_obj': lobj,
            'panel_mat': pmat,
            'target_energy': energy,
            'x': lx,
            'idx': idx,
        })

    # Sculpted Front-Quarter Key-Fill, Rim & Signature Deep-Crimson Maranello Gallery Wall-Wash Accents!
    accent_lights = [
        ("Studio_Front_Hero_Fill", (5.8,  2.3, 1.85), (math.radians(72), 0, math.radians(114)),
         2.8, 1.1, 175.0, (1.00, 0.98, 0.95), 86.0),
        ("Studio_Rear_Rim_Accent", (-5.8, -2.0, 2.05), (math.radians(68), 0, math.radians(-68)),
         3.2, 1.0, 210.0, (0.98, 0.99, 1.00), 78.0),
        # Subtle deep-crimson Ferrari Maranello studio architectural wall-wash aimed purely at far walls (NOT floor!)
        ("Studio_Crimson_Wash_Rear",  (-9.6,  0.0, 2.60), (math.radians(96), 0, math.radians(-90)),
         8.0, 1.8, 125.0, (1.00, 0.04, 0.03), 75.0),
        ("Studio_Crimson_Wash_Right", (-1.5, -7.8, 2.50), (math.radians(96), 0, math.radians(180)),
         9.0, 1.6,  90.0, (1.00, 0.04, 0.03), 72.0),
        ("Studio_Crimson_Wash_Left",  (-1.5,  7.8, 2.50), (math.radians(96), 0, math.radians(0)),
         8.0, 1.6,  75.0, (1.00, 0.05, 0.04), 72.0),
    ]
    for aname, aloc, arot, asx, asy, aen, acol, aspr in accent_lights:
        ld = bpy.data.lights.new(aname, type='AREA')
        ld.shape = 'RECTANGLE'
        ld.size = asx
        ld.size_y = asy
        ld.energy = aen
        ld.color = acol
        ld.spread = math.radians(aspr)
        lo = bpy.data.objects.new(aname, ld)
        lo.location = aloc
        lo.rotation_euler = arot
        root_col.objects.link(lo)
        refs['studio_fill_lights'].append({'light_obj': lo, 'target_energy': aen})

    return refs


# ==============================================================================
# 2. PHOTOREALISTIC ITALIAN OUTDOOR FORMULA 1 RACING CIRCUIT (MONZA / FIORANO)
# ==============================================================================

def build_racing_circuit(mats):
    """
    Build a genuinely photorealistic Italian Formula 1 racing circuit extending seamlessly
    from the Maranello garage exit (X = +10 m) to X = +380 m beneath golden-hour sunlight:
    - Multi-scale aggregate F1 asphalt straight + weathered FIA starting grid boxes
    - Scuffed sawtooth alternating red & white racing curbs + concrete drainage verge
    - Jersey walls, double-wave Armco guardrails, Tecpro barriers, distance boards & catch fence
    - Architectural 2-story glass-and-steel Pit & Paddock Club complex with warm interior glow
    - Multi-tier seated Italian grandstands with cylindrical steel columns, roof trusses & seats
    - Open-truss FIA Start/Finish timing bridge (X = 86 m) with 5 4-lamp start-light pods
    - 140 organic multi-cluster backlit Mediterranean cypress & Italian stone pine trees!
    """
    col = get_or_create_collection("Environment_Racing_Circuit")

    # 1. Main Asphalt Straight & Pit-Exit Apron (X = +10.0 to +380.0, Y in [-8.4, +8.4], Z = 0.000)
    bm_a = bmesh.new()
    n_x = 48
    x0, x1 = 10.0, 380.0
    hw = 8.4
    rows = []
    for i in range(n_x + 1):
        x = x0 + (x1 - x0) * (i / n_x)
        rows.append([
            bm_a.verts.new((x, -hw, 0.0)),
            bm_a.verts.new((x, 0.0, 0.0)),
            bm_a.verts.new((x,  hw, 0.0)),
        ])
    for i in range(n_x):
        bm_a.faces.new((rows[i][0], rows[i + 1][0], rows[i + 1][1], rows[i][1]))
        bm_a.faces.new((rows[i][1], rows[i + 1][1], rows[i + 1][2], rows[i][2]))
    _add_mesh_obj("Circuit_Main_Asphalt", bm_a, col, mats['asphalt'])

    # Paved pit-exit apron directly outside garage building (X = 10..34, Y = -20..+20)
    _make_box("Circuit_Pit_Apron", (24.0, 38.0, 0.04), (22.0, 0.0, -0.022), col, mats['asphalt'])

    # 2. Painted White Track Lines + Authentic Staggered FIA F1 Starting Grid Boxes & Start Line!
    bm_lines = bmesh.new()
    for sgn in (1.0, -1.0):
        _bm_box(bm_lines, (360.0, 0.16, 0.004), (194.0, sgn * 6.45, 0.002))
    # Start/Finish thick white timing line across track right under gantry (X = 86 m)
    _bm_box(bm_lines, (0.42, 12.9, 0.004), (86.0, 0.0, 0.0022))
    # Staggered white F1 starting grid U-boxes (leading up to gantry X = 40..82m & past it!)
    for gi in range(8):
        gx = 80.0 - gi * 8.0
        gy = 2.65 if (gi % 2 == 0) else -2.65
        if gx > 26.0:
            _bm_box(bm_lines, (0.14, 2.35, 0.004), (gx, gy, 0.0022))            # Front stop bar
            _bm_box(bm_lines, (1.45, 0.12, 0.004), (gx - 0.72, gy + 1.12, 0.0022))
            _bm_box(bm_lines, (1.45, 0.12, 0.004), (gx - 0.72, gy - 1.12, 0.0022))
    # Pit-exit dashed blend line near X = 18..56m
    for di in range(9):
        _bm_box(bm_lines, (2.2, 0.12, 0.004), (18.0 + di * 4.2, 4.45, 0.002))
    _add_mesh_obj("Circuit_Track_Markings", bm_lines, col, mats['track_line_white'])

    # 3. Sculpted Alternating Red & White Scuffed Sawtooth Racing Curbs (X = 24 -> 360)
    bm_cr = bmesh.new()
    bm_cw = bmesh.new()
    curb_len = 1.65
    n_curbs = 200
    for sgn in (1.0, -1.0):
        for ci in range(n_curbs):
            cx = 24.0 + ci * curb_len
            cy = sgn * 7.08
            target_bm = bm_cr if (ci % 2 == 0) else bm_cw
            mat_c = (Matrix.Translation((cx, cy, 0.018)) @
                     Matrix.Rotation(sgn * math.radians(3.8), 4, 'X') @
                     Matrix.Diagonal((curb_len - 0.025, 0.98, 0.044, 1.0)))
            bmesh.ops.create_cube(target_bm, size=1.0, matrix=mat_c)
    _add_mesh_obj("Circuit_Curbs_Red", bm_cr, col, mats['curb_red'])
    _add_mesh_obj("Circuit_Curbs_White", bm_cw, col, mats['curb_white'])

    # 4. Concrete Jersey Barriers, Ribbed Double-Wave Armco, Tecpro Modules & FIA Catch Fencing
    # Start cleanly from X = 10.6 on both sides (closing pit-exit apron cleanly right into the garage wings!)
    bm_conc = bmesh.new()
    bm_armco = bmesh.new()
    bm_bred = bmesh.new()
    for sgn in (1.0, -1.0):
        x_start = 10.8 if sgn < 0 else 22.0
        wall_len = 376.0 - x_start
        wall_cx = 0.5 * (x_start + 376.0)
        _bm_box(bm_conc, (wall_len, 0.56, 1.02), (wall_cx, sgn * 11.45, 0.51))
        _bm_box(bm_armco, (wall_len, 0.12, 0.15), (wall_cx, sgn * 11.08, 0.80))
        _bm_box(bm_armco, (wall_len, 0.12, 0.15), (wall_cx, sgn * 11.08, 0.54))
        n_bpanels = int(wall_len // 7.8)
        for bi in range(n_bpanels):
            bx = x_start + 3.9 + bi * 7.8
            if bi % 2 == 0:
                _bm_box(bm_bred, (7.6, 0.07, 0.22), (bx, sgn * 11.12, 1.12))
            else:
                _bm_box(bm_conc, (7.6, 0.07, 0.22), (bx, sgn * 11.12, 1.12))
        n_fposts = int(wall_len // 4.5)
        for fi in range(n_fposts):
            fx = x_start + 1.5 + fi * 4.5
            _bm_box(bm_armco, (0.075, 0.075, 2.95), (fx, sgn * 11.58, 2.38),
                    rot=(sgn * math.radians(-9.0), 0.0, 0.0))
            _bm_box(bm_armco, (0.075, 0.72, 0.075), (fx, sgn * 11.24, 3.80),
                    rot=(sgn * math.radians(18.0), 0.0, 0.0))
        for cz in (1.55, 2.05, 2.55, 3.05, 3.55):
            _bm_box(bm_armco, (wall_len, 0.022, 0.022), (wall_cx, sgn * 11.46, cz))

    # Trackside Marshal Light Panels / Distance Marker Boards (X = 130, 180, 230)
    for dx in (130.0, 180.0, 230.0):
        _bm_box(bm_armco, (0.08, 0.08, 1.9), (dx, -11.3, 0.95))
        _bm_box(bm_bred, (0.09, 0.95, 0.65), (dx, -10.8, 1.65))

    _add_mesh_obj("Circuit_Barriers_Concrete", bm_conc, col, mats['barrier_concrete'])
    _add_mesh_obj("Circuit_Armco_And_CatchFence", bm_armco, col, mats['barrier_armco'])
    _add_mesh_obj("Circuit_Barriers_RedTrim", bm_bred, col, mats['pit_building_red'])

    # 5. Architectural Maranello / Monza Glass-and-Steel Garage Exterior & Pit Complex (NO Flat Boxes!)
    bm_pclad = bmesh.new()
    bm_psteel = bmesh.new()
    bm_pglass = bmesh.new()
    bm_pred = bmesh.new()
    bm_pwarm = bmesh.new()

    # Main Garage Exit Facade surrounding the X=+10.0m automatic door portal:
    # Architectural corrugated metal pilasters, louver panels & slim linear canopy LEDs (NO flat brown wall!)
    _bm_box(bm_pclad, (0.95, 24.0, 2.55), (10.35, 0.0, 5.80))
    _bm_box(bm_pred,  (1.05, 44.0, 0.34), (10.38, 0.0, 6.82))
    # Architectural corrugated vertical louver fins flanking the garage exit doorway (X = 10.38, Y = +-4.1..+-9.5)!
    for sgn in (1.0, -1.0):
        _bm_box(bm_pclad, (0.35, 6.0, 4.7), (10.22, sgn * 6.85, 2.35))
        for ri in range(10):
            ry = sgn * (4.15 + ri * 0.58)
            _bm_box(bm_psteel, (0.14, 0.07, 4.65), (10.42, ry, 2.32))
        # Dark anodized concrete plinth curb & horizontal expansion reveal lines on garage exit cheeks!
        _bm_box(bm_psteel, (0.22, 6.0, 0.45), (10.38, sgn * 6.85, 0.22))
        _bm_box(bm_psteel, (0.12, 5.8, 0.08), (10.42, sgn * 6.85, 2.40))
    # Cantilevered architectural steel entry canopy projecting out over pit apron (X = 10.4 -> 13.8m, Z = 4.72m)
    _bm_box(bm_psteel, (3.6, 22.0, 0.24), (12.1, 0.0, 4.75))
    # Slim architectural linear recessed LED light channels under canopy (NO big glowing square slab!)
    for wy in (-7.2, -3.6, 3.6, 7.2):
        _bm_box(bm_pwarm, (2.4, 0.14, 0.025), (12.0, wy, 4.61))
    # Architectural dark-slate retaining wall behind right pit-exit barrier (100% replaces bare hill wedge in f1360!)
    _bm_box(bm_pclad, (54.0, 0.65, 5.4), (35.0, -14.2, 2.70))
    _bm_box(bm_pred,  (54.2, 0.72, 0.28), (35.0, -14.2, 5.45))
    for pi in range(11):
        _bm_box(bm_psteel, (0.24, 0.85, 5.55), (10.5 + pi * 5.0, -14.2, 2.78))

    # Flanking Garage Exterior Architectural Wings (Left & Right of Portal: Y = +-15.8m)
    for sgn in (1.0, -1.0):
        wy = sgn * 15.8
        _bm_box(bm_pclad, (14.2, 12.2, 7.1), (3.4, wy, 3.55))
        _bm_box(bm_pred,  (14.5, 12.5, 0.34), (3.4, wy, 7.18))
        # Recessed Smoked Glass 2nd-Floor Hospitality Windows + Warm Interior Ceiling Glow + Vertical Mullions!
        _bm_box(bm_pglass, (0.08, 9.8, 2.75), (10.52, wy, 4.55))
        _bm_box(bm_pwarm,  (0.06, 9.2, 0.28), (10.18, wy, 5.62))   # Warm interior glow visible through glass!
        _bm_box(bm_psteel, (0.38, 10.4, 0.20), (10.56, wy, 3.12))  # Steel balcony slab
        _bm_box(bm_psteel, (0.38, 10.4, 0.20), (10.56, wy, 5.95))
        for mi in range(7):
            _bm_box(bm_psteel, (0.14, 0.09, 2.90), (10.56, wy - 4.8 + mi * 1.6, 4.55))
        # Ground-floor architectural steel louver bays & columns
        for ci in range(4):
            _bm_box(bm_psteel, (0.30, 0.28, 7.1), (10.55, wy - 4.8 + ci * 3.2, 3.55))

    # Trackside 2-Story Modern F1 Pit & Paddock Club Building along Left Straight (X = 24..82m, Y = +21.5m!)
    pit_x0, pit_x1 = 24.0, 82.0
    pit_len = pit_x1 - pit_x0
    pit_cx = 0.5 * (pit_x0 + pit_x1)
    # Main architectural dark-clad volume
    _bm_box(bm_pclad, (pit_len, 11.5, 10.4), (pit_cx, 22.8, 5.20))
    # Cantilevered pit-lane roof deck & upper Paddock Club sunshade roof
    _bm_box(bm_psteel, (pit_len + 2.0, 4.2, 0.28), (pit_cx, 15.6, 4.45))   # Pit garage overhang canopy
    _bm_box(bm_psteel, (pit_len + 2.6, 14.5, 0.36), (pit_cx, 21.8, 10.55)) # Upper cantilevered roof
    _bm_box(bm_pred,   (pit_len + 2.7, 0.32, 0.44), (pit_cx, 14.65, 10.72))# Sleek Ferrari-red roofline trim!
    # 2nd-story continuous smoked-glass Paddock Club curtain wall + warm glowing hospitality ceilings!
    _bm_box(bm_pglass, (pit_len - 2.0, 0.08, 4.20), (pit_cx, 16.95, 7.15))
    _bm_box(bm_pwarm,  (pit_len - 4.0, 0.25, 0.25), (pit_cx, 17.65, 8.95))
    # Glass balcony balustrade along 2nd floor terrace (Y = 14.1m)
    _bm_box(bm_pglass, (pit_len, 0.04, 1.05), (pit_cx, 13.75, 5.10))
    _bm_box(bm_psteel, (pit_len, 0.08, 0.06), (pit_cx, 13.75, 5.64))
    # Rhythmic vertical architectural steel H-columns & pit garage bay dividers every 6.0 m!
    for bx in range(25, 83, 6):
        _bm_box(bm_psteel, (0.28, 0.35, 10.4), (float(bx), 16.92, 5.20))   # Main facade structural column
        _bm_box(bm_psteel, (0.16, 0.16, 4.45), (float(bx), 13.90, 2.22))   # Canopy support column
        # Individual illuminated recessed pit garage bay doors + warm pit-box glow!
        if bx < 79:
            _bm_box(bm_pglass, (4.8, 0.06, 3.15), (bx + 3.0, 17.02, 1.65))
            _bm_box(bm_pwarm,  (4.0, 0.30, 0.08), (bx + 3.0, 15.80, 4.28))

    # Race Control Glass Tower rising cleanly near Start/Finish line (X = 76m, Y = +20.5m)
    _bm_box(bm_pclad,  (9.0, 8.0, 15.2), (76.5, 21.5, 7.60))
    _bm_box(bm_pglass, (8.6, 0.10, 3.2), (76.5, 17.42, 13.0))
    _bm_box(bm_psteel, (9.6, 8.8, 0.32), (76.5, 21.5, 15.25))
    _bm_box(bm_pred,   (9.7, 0.30, 0.36), (76.5, 17.15, 15.42))

    _add_mesh_obj("Circuit_PitComplex_Cladding", bm_pclad, col, mats['pit_facade_clad'])
    _add_mesh_obj("Circuit_PitComplex_Steel",    bm_psteel, col, mats['ceiling_beam'])
    _add_mesh_obj("Circuit_PitComplex_Glass",    bm_pglass, col, mats['glass_wall'])
    _add_mesh_obj("Circuit_PitComplex_RedTrim",  bm_pred, col, mats['pit_building_red'])
    _add_mesh_obj("Circuit_PitComplex_WarmGlow", bm_pwarm, col, mats['warm_arch_light'])

    # 6. Open-Truss FIA Start/Finish Overhead Timing Gantry & 5 Start-Light Pods (X = +86.0 m)
    gx = 86.0
    bm_gsteel = bmesh.new()
    bm_gdark = bmesh.new()
    bm_gred = bmesh.new()
    for sgn in (1.0, -1.0):
        # Twin cylindrical steel support legs + diagonal cross-bracing on each side!
        for dx_l in (-0.55, 0.55):
            _bm_cyl(bm_gsteel, 0.18, 8.6, (gx + dx_l, sgn * 12.25, 4.30), segs=12)
        for hz in (2.0, 4.4, 6.8):
            _bm_box(bm_gsteel, (1.25, 0.14, 0.14), (gx, sgn * 12.25, hz))
            _bm_box(bm_gsteel, (1.45, 0.10, 0.10), (gx, sgn * 12.25, hz - 1.1), rot=(0.0, math.radians(42), 0.0))
    # Sleek tapered overhead timing bridge deck + red architectural header & underside steel truss!
    _bm_box(bm_gdark,  (1.55, 25.6, 1.32), (gx, 0.0, 7.45))
    _bm_box(bm_gred,   (1.66, 25.4, 0.26), (gx, 0.0, 8.05))
    _bm_box(bm_gsteel, (1.70, 25.6, 0.14), (gx, 0.0, 6.72))
    # 5 Detailed FIA Start-Light Pods suspended cleanly at Z = 6.08m (plenty of headroom over car & cams!)
    for li in range(-2, 3):
        py = li * 1.65
        _bm_box(bm_gsteel, (0.12, 0.12, 0.65), (gx - 0.52, py, 6.45))
        _bm_box(bm_gdark,  (0.32, 0.44, 0.88), (gx - 0.58, py, 5.95))

    # 6b. Distant Monza-Style Overhead Sponsor Bridge at X = +255 m & Distant Turn-1 Tire Wall (X = +362 m)!
    # Gives epic real-circuit vanishing-point depth to the final golden-hour sunset shot!
    gx2 = 255.0
    for sgn in (1.0, -1.0):
        _bm_cyl(bm_gsteel, 0.24, 9.2, (gx2, sgn * 12.6, 4.60), segs=12)
        _bm_box(bm_gsteel, (1.4, 0.18, 9.0), (gx2, sgn * 12.6, 4.50))
    _bm_box(bm_gdark, (2.2, 26.8, 1.85), (gx2, 0.0, 8.20))
    _bm_box(bm_gred,  (2.35, 26.6, 0.52), (gx2, 0.0, 8.72))
    # Distant Turn-1 red & white braking barrier wall curving across end of straight (X = 368 m)
    _bm_box(bm_gdark, (1.2, 28.0, 1.45), (368.0, 0.0, 0.72))
    _bm_box(bm_gred,  (1.25, 28.0, 0.48), (367.8, 0.0, 1.15))

    _add_mesh_obj("Circuit_Gantry_Steel", bm_gsteel, col, mats['ceiling_beam'])
    _add_mesh_obj("Circuit_Gantry_Bridge", bm_gdark, col, mats['wall_dark'])
    _add_mesh_obj("Circuit_Gantry_RedTrim", bm_gred, col, mats['pit_building_red'])

    # 7. Detailed Multi-Tier Seated Italian Grandstands (31.5m right run-off keeps entire track bathed in golden sun!)
    grandstand_specs = [
        ("Grandstand_R1",  78.0, -31.5, 46.0,  1.0),
        ("Grandstand_R2", 148.0, -31.5, 50.0,  1.0),
        ("Grandstand_R3", 220.0, -31.5, 50.0,  1.0),
        ("Grandstand_L1", 124.0,  26.5, 52.0, -1.0),
        ("Grandstand_L2", 200.0,  26.5, 52.0, -1.0),
    ]
    bm_gs_conc = bmesh.new()
    bm_gs_steel = bmesh.new()
    bm_gs_roof = bmesh.new()
    bm_gs_red = bmesh.new()
    bm_gs_sred = bmesh.new()
    bm_gs_sslate = bmesh.new()
    bm_gs_glass = bmesh.new()

    for gname, gsx, gsy, g_len, face_sgn in grandstand_specs:
        # Front parapet wall + steel safety railing along trackside edge
        y_front = gsy + face_sgn * 5.65
        _bm_box(bm_gs_conc,  (g_len, 0.32, 1.55), (gsx, y_front, 0.78))
        _bm_box(bm_gs_steel, (g_len, 0.06, 0.06), (gsx, y_front, 2.05))
        for rx_i in range(int(g_len // 3.5) + 1):
            rx = gsx - g_len * 0.5 + rx_i * 3.5
            _bm_box(bm_gs_steel, (0.05, 0.05, 0.55), (rx, y_front, 1.78))

        # 11 concrete tiered spectator terraces + batched individual stadium seats (with stair aisles!)
        for step in range(11):
            sy = gsy - face_sgn * (step * 0.90 - 4.95)
            sz_top = 1.45 + step * 0.54
            _bm_box(bm_gs_conc, (g_len, 0.92, 0.34), (gsx, sy, sz_top - 0.17))

            # Seat rows across grandstand length (alternating red Ferrari Tifosi center blocks & slate flanks!)
            n_seats_blocks = int(g_len // 0.68)
            for si in range(n_seats_blocks):
                sx_local = -g_len * 0.5 + 0.60 + si * 0.68
                # Leave 3 clean vertical concrete stair aisles every 14m!
                if abs((sx_local + g_len * 0.5) % 15.0 - 7.5) < 0.75:
                    continue
                is_red_section = (abs(sx_local) < g_len * 0.28) or (step in (3, 4, 7, 8))
                target_s = bm_gs_sred if is_red_section else bm_gs_sslate
                # Seat backrest + cushion pan
                _bm_box(target_s, (0.48, 0.12, 0.44), (gsx + sx_local, sy - face_sgn * 0.22, sz_top + 0.26))
                _bm_box(target_s, (0.48, 0.38, 0.09), (gsx + sx_local, sy + face_sgn * 0.02, sz_top + 0.08))

        # Sloped under-bowl raker beams + cylindrical rear steel columns supporting cantilevered roof trusses!
        y_rear = gsy - face_sgn * 6.35
        _bm_box(bm_gs_conc, (g_len, 0.48, 10.6), (gsx, y_rear, 5.30))
        # Glass-fronted VIP Skybox strip recessed beneath rear roof overhang!
        _bm_box(bm_gs_glass, (g_len - 4.0, 0.08, 2.15), (gsx, y_rear + face_sgn * 0.55, 8.85))
        n_bays = 7
        for bi in range(n_bays):
            bx = gsx - g_len * 0.47 + (g_len * 0.94) * (bi / (n_bays - 1))
            # Tall rear cylindrical steel roof mast + diagonal cantilevered truss boom!
            _bm_cyl(bm_gs_steel, 0.22, 12.2, (bx, y_rear + face_sgn * 0.35, 6.10), segs=10)
            _bm_box(bm_gs_steel, (0.24, 13.6, 0.36), (bx, gsy - face_sgn * 0.15, 11.45),
                    rot=(face_sgn * math.radians(7.0), 0.0, 0.0))
            # Diagonal tension stay strut bracing canopy boom back to mast!
            _bm_box(bm_gs_steel, (0.14, 5.2, 0.14), (bx, y_rear + face_sgn * 2.4, 9.85),
                    rot=(face_sgn * math.radians(-24.0), 0.0, 0.0))

        # Sculpted aerodynamic silver-metallic cantilevered roof deck + sleek Ferrari-red fascia
        _bm_box(bm_gs_roof, (g_len + 2.4, 14.0, 0.30), (gsx, gsy - face_sgn * 0.15, 11.82),
                rot=(face_sgn * math.radians(7.0), 0.0, 0.0))
        _bm_box(bm_gs_red,  (g_len + 2.5, 0.28, 0.46), (gsx, gsy + face_sgn * 6.72, 12.68))

    _add_mesh_obj("Circuit_Grandstands_Concrete", bm_gs_conc, col, mats['grandstand_concrete'])
    _add_mesh_obj("Circuit_Grandstands_Steel",    bm_gs_steel, col, mats['ceiling_beam'])
    _add_mesh_obj("Circuit_Grandstands_Roof",     bm_gs_roof, col, mats['grandstand_roof'])
    _add_mesh_obj("Circuit_Grandstands_RedTrim",  bm_gs_red, col, mats['pit_building_red'])
    _add_mesh_obj("Circuit_Grandstands_SeatsRed", bm_gs_sred, col, mats['seat_red'])
    _add_mesh_obj("Circuit_Grandstands_SeatsSlt", bm_gs_sslate, col, mats['seat_slate'])
    _add_mesh_obj("Circuit_Grandstands_VIPGlass", bm_gs_glass, col, mats['glass_wall'])

    # 8. Rolling Emilia-Romagna Italian Countryside Hills (Low Open Sunset Horizon!)
    bm_t = bmesh.new()
    nx_t, ny_t = 72, 52
    verts_grid = []
    for ix in range(nx_t + 1):
        row = []
        tx = -40.0 + (ix / nx_t) * 540.0
        for iy in range(ny_t + 1):
            ty = -260.0 + (iy / ny_t) * 520.0
            dist_track = max(0.0, abs(ty) - 26.0)
            if tx < 14.0 and abs(ty) < 26.0:
                tz = -0.18
            elif abs(ty) < 16.0 and tx < 380.0:
                tz = -0.055  # Flat green grass trackside verge flush beneath curbs
            else:
                hill_y = (dist_track / 205.0) ** 1.55 * 21.0
                horizon_dip = 0.20 + 0.80 * min(1.0, abs(ty) / 100.0)
                hill_x = max(0.0, (tx - 380.0) / 145.0) ** 1.45 * 9.5 * horizon_dip
                undul = (
                    2.5 * math.sin(tx * 0.017 + ty * 0.013) +
                    1.5 * math.cos(tx * 0.031 - ty * 0.023)
                ) * min(1.0, (dist_track + max(0.0, tx - 380.0)) / 42.0)
                tz = -0.05 + hill_y + hill_x + undul
            row.append(bm_t.verts.new((tx, ty, tz)))
        verts_grid.append(row)

    for ix in range(nx_t):
        for iy in range(ny_t):
            bm_t.faces.new((
                verts_grid[ix][iy], verts_grid[ix + 1][iy],
                verts_grid[ix + 1][iy + 1], verts_grid[ix][iy + 1]
            ))
    _add_mesh_obj("Circuit_Italian_Terrain", bm_t, col, mats['terrain_grass'], smooth=True)

    # 9. Natural Multi-Layered Mediterranean Woodland Clusters & Tuscan Cypresses (Smooth Organic Canopies!)
    # Kept cleanly outside the track corridor (|Y| >= 22m) so sunset sky glows cleanly through the sponsor bridge!
    rng = random.Random(2026)
    bm_trunks = bmesh.new()
    bm_foliage = bmesh.new()

    def _add_organic_puff(bm, center, rx, ry, rz, subdiv=3):
        ret = bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=1.0)
        verts = ret['verts']
        cx, cy, cz = center
        for v in verts:
            # Gentle smooth organic foliage undulation (NO sharp jagged rock facets!)
            n_bump = (0.92 + 0.08 * math.sin(v.co.x * 3.8 + cx * 0.7) * math.cos(v.co.y * 4.2 + cy * 0.5)
                      + 0.05 * math.sin(v.co.z * 4.8 + cz))
            v.co.x = cx + v.co.x * rx * n_bump
            v.co.y = cy + v.co.y * ry * n_bump
            v.co.z = cz + v.co.z * rz * n_bump

    for ti in range(175):
        if ti < 16:
            # Manicured Tuscan Cypress line crowning behind the right architectural pit-exit wall!
            tx = 12.0 + ti * 3.2 + rng.uniform(-0.5, 0.5)
            ty = -19.5 - rng.uniform(0.0, 6.0)
            is_cypress = True
        elif ti < 56:
            # Distant Monza woodland treeline flanking BOTH sides of far straight (keeping central sunset arch OPEN!)
            tx = rng.uniform(320.0, 440.0)
            side_s = 1.0 if (ti % 2 == 0) else -1.0
            ty = side_s * rng.uniform(22.0, 115.0)
            is_cypress = (ti % 3 == 0)
        else:
            tx = rng.uniform(36.0, 385.0)
            side_s = 1.0 if (ti % 2 == 0) else -1.0
            ty = side_s * rng.uniform(44.0, 148.0)
            if abs(ty) < 50.0 and tx < 260.0:
                ty = side_s * rng.uniform(51.0, 132.0)
            is_cypress = (ti % 3 != 0)

        dist_track = max(0.0, abs(ty) - 26.0)
        horizon_dip = 0.20 + 0.80 * min(1.0, abs(ty) / 100.0)
        hill_x = max(0.0, (tx - 380.0) / 145.0) ** 1.45 * 9.5 * horizon_dip
        base_z = (dist_track / 205.0) ** 1.55 * 21.0 + hill_x - 0.8

        if not is_cypress:
            h_tree = rng.uniform(7.5, 13.0)
            r_can = rng.uniform(3.4, 5.8)
            _bm_cyl(bm_trunks, rng.uniform(0.26, 0.40), h_tree * 0.45, (tx, ty, base_z + h_tree * 0.22), segs=7)
            for ci in range(7):
                ang = ci * (2.0 * math.pi / 6.0) + rng.uniform(-0.4, 0.4)
                off_r = r_can * rng.uniform(0.28, 0.62) if ci > 0 else 0.0
                z_lobe = base_z + h_tree * (0.42 + 0.35 * (1.0 if ci == 0 else rng.uniform(0.0, 0.85)))
                _add_organic_puff(
                    bm_foliage,
                    (tx + off_r * math.cos(ang), ty + off_r * math.sin(ang), z_lobe),
                    r_can * rng.uniform(0.45, 0.68), r_can * rng.uniform(0.45, 0.68),
                    h_tree * rng.uniform(0.28, 0.40), subdiv=3
                )
        else:
            h_tree = rng.uniform(7.5, 14.0)
            r_base = rng.uniform(1.05, 1.75)
            _bm_cyl(bm_trunks, r_base * 0.16, h_tree * 0.35, (tx, ty, base_z + h_tree * 0.16), segs=6)
            for pi in range(6):
                frac = pi / 5.0
                pz = base_z + h_tree * (0.16 + 0.74 * frac)
                pr = r_base * (1.0 - 0.70 * (frac ** 1.15)) * rng.uniform(0.88, 1.12)
                _add_organic_puff(
                    bm_foliage,
                    (tx + rng.uniform(-0.22, 0.22), ty + rng.uniform(-0.22, 0.22), pz),
                    pr, pr * rng.uniform(0.88, 1.12), h_tree * 0.17, subdiv=2
                )

    _add_mesh_obj("Circuit_Tree_Trunks", bm_trunks, col, mats['wall_dark'], smooth=True)
    _add_mesh_obj("Circuit_Mediterranean_Trees", bm_foliage, col, mats['tree_foliage'], smooth=True)

    return col


# ==============================================================================
# 3. GOLDEN-HOUR RAKING PHYSICAL SUNLIGHT + WISPY SUNSET CLOUDS SKY SHADER
# ==============================================================================

def setup_golden_hour_world():
    """
    Configure physically based Cycles MULTIPLE_SCATTERING golden-hour Italian sunset sky
    layered with high-altitude ray-projected wispy backlit amber-peach sunset clouds!
    """
    world = bpy.context.scene.world
    if world is None:
        world = bpy.data.worlds.new("World_Ferrari_Italian_GoldenHour")
        bpy.context.scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()

    out = nt.nodes.new('ShaderNodeOutputWorld'); out.location = (820, 0)
    bg = nt.nodes.new('ShaderNodeBackground'); bg.location = (560, 0)

    # 1. Physical MULTIPLE_SCATTERING Italian Golden-Hour Sky
    sky = nt.nodes.new('ShaderNodeTexSky'); sky.location = (-360, 220)
    sky.sky_type = 'MULTIPLE_SCATTERING'
    sky.sun_disc = True
    sky.sun_size = math.radians(1.1)
    sky.sun_intensity = 1.48
    sky.sun_elevation = math.radians(8.6)
    sky.sun_rotation = math.radians(104.0)
    sky.altitude = 140.0
    sky.air_density = 1.45
    sky.aerosol_density = 3.85
    sky.ozone_density = 2.6

    # 2. High-Altitude Ray-Projected Procedural Wispy Sunset Cloud Deck (zero extra render cost!)
    tc = nt.nodes.new('ShaderNodeTexCoord'); tc.location = (-1350, -260)
    sep = nt.nodes.new('ShaderNodeSeparateXYZ'); sep.location = (-1140, -260)
    nt.links.new(tc.outputs['Generated'], sep.inputs['Vector'])

    # Perspective plane projection: (X, Y) / max(Z + 0.14, 0.14) -> authentic vanishing cloud perspective!
    z_add = nt.nodes.new('ShaderNodeMath'); z_add.operation = 'ADD'; z_add.inputs[1].default_value = 0.14
    z_add.location = (-940, -400); nt.links.new(sep.outputs['Z'], z_add.inputs[0])
    z_clmp = nt.nodes.new('ShaderNodeMath'); z_clmp.operation = 'MAXIMUM'; z_clmp.inputs[1].default_value = 0.14
    z_clmp.location = (-760, -400); nt.links.new(z_add.outputs['Value'], z_clmp.inputs[0])

    ux = nt.nodes.new('ShaderNodeMath'); ux.operation = 'DIVIDE'; ux.location = (-560, -180)
    nt.links.new(sep.outputs['X'], ux.inputs[0]); nt.links.new(z_clmp.outputs['Value'], ux.inputs[1])
    uy = nt.nodes.new('ShaderNodeMath'); uy.operation = 'DIVIDE'; uy.location = (-560, -340)
    nt.links.new(sep.outputs['Y'], uy.inputs[0]); nt.links.new(z_clmp.outputs['Value'], uy.inputs[1])

    comb = nt.nodes.new('ShaderNodeCombineXYZ'); comb.location = (-380, -260)
    nt.links.new(ux.outputs['Value'], comb.inputs['X'])
    nt.links.new(uy.outputs['Value'], comb.inputs['Y'])

    mp_cl = nt.nodes.new('ShaderNodeMapping'); mp_cl.location = (-200, -260)
    mp_cl.inputs['Scale'].default_value = (0.32, 0.95, 1.0)  # Swept Mediterranean wind-streaked cirrus!
    mp_cl.inputs['Location'].default_value = (1.7, 0.8, 0.0)
    nt.links.new(comb.outputs['Vector'], mp_cl.inputs['Vector'])

    n_cl = nt.nodes.new('ShaderNodeTexNoise'); n_cl.location = (0, -260)
    n_cl.inputs['Scale'].default_value = 1.65
    n_cl.inputs['Detail'].default_value = 9.0
    n_cl.inputs['Roughness'].default_value = 0.64
    n_cl.inputs['Distortion'].default_value = 0.35
    nt.links.new(mp_cl.outputs['Vector'], n_cl.inputs['Vector'])

    # Soft wispy cloud alpha mask (only above horizon Z in 0.04..0.55)
    cl_ramp = nt.nodes.new('ShaderNodeMapRange'); cl_ramp.location = (180, -220)
    cl_ramp.inputs['From Min'].default_value = 0.52; cl_ramp.inputs['From Max'].default_value = 0.82
    cl_ramp.inputs['To Min'].default_value = 0.0; cl_ramp.inputs['To Max'].default_value = 0.42
    nt.links.new(n_cl.outputs['Fac'], cl_ramp.inputs['Value'])

    hor_fade = nt.nodes.new('ShaderNodeMapRange'); hor_fade.location = (180, -440)
    hor_fade.inputs['From Min'].default_value = 0.03; hor_fade.inputs['From Max'].default_value = 0.18
    nt.links.new(sep.outputs['Z'], hor_fade.inputs['Value'])

    cl_fac = nt.nodes.new('ShaderNodeMath'); cl_fac.operation = 'MULTIPLY'; cl_fac.location = (360, -280)
    nt.links.new(cl_ramp.outputs['Result'], cl_fac.inputs[0])
    nt.links.new(hor_fade.outputs['Result'], cl_fac.inputs[1])

    # Blend warm backlit golden-peach sunset cloud tint cleanly into the physical sky!
    sky_mix = nt.nodes.new('ShaderNodeMix'); sky_mix.data_type = 'RGBA'; sky_mix.location = (360, 120)
    sky_mix.inputs['B'].default_value = (2.6, 1.15, 0.55, 1.0)  # Warm backlit Italian sunset cirrus glow!
    nt.links.new(cl_fac.outputs['Value'], sky_mix.inputs['Factor'])
    nt.links.new(sky.outputs['Color'], sky_mix.inputs['A'])

    bg.inputs['Strength'].default_value = 0.44
    nt.links.new(sky_mix.outputs['Result'], bg.inputs['Color'])
    nt.links.new(bg.outputs['Background'], out.inputs['Surface'])

    return world, sky, bg
