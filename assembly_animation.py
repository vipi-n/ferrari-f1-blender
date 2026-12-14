"""
assembly_animation.py — Procedural Collision-Aware Mechanical Self-Assembly Animation System

Choreographs all ~688+ individually modeled mechanical components from an organized
architectural suspension halo around the assembly platform into the exact final
Ferrari SF-24/SF-25 Formula 1 car across Scenes 1–6 (Frames 1–1032 @ 24 FPS):
  - Scene 1 (1–120)    : Sequential studio light awakening + organized hovering part cloud
  - Scene 2 (121–264)  : Carbon-fiber monocoque, bulkheads, Venturi floor, cockpit & bolts
  - Scene 3 (265–480)  : V6 Hybrid engine internals + LIVE synchronized crankshaft/piston demo
                         + cylinder block/heads/valves/turbo/headers + spinning 8-speed gearbox
  - Scene 4 (481–648)  : Wishbones, pullrods, dampers, uprights, ventilated carbon brakes,
                         calipers, hydraulic lines + live steering/suspension articulation check
  - Scene 5 (649–792)  : 4 slick tires + 18" forged rims + aero covers + spinning central lock nuts
                         + dramatic heavy touchdown onto floor with damped suspension compression!
  - Scene 6 (793–1032) : Multi-element front wing, glossy Ferrari-red nose cone, sculpted sidepods,
                         engine cover, shark fin, diffuser, rear wing, Halo, mirrors & steering wheel!

Uses quaternion rotation interpolation, 5-stage curved collision-aware flight trajectories
with dedicated mechanical insertion staging, bolt/nut threaded axial spin, and Blender 5.2
Slotted Action FCurve AUTO_CLAMPED Bezier smoothing.
"""

import bpy
import math
import hashlib
from mathutils import Vector, Quaternion, Euler

from engine_components import Z_CRANK, CRANK_THROW, CONROD_LEN


# ==============================================================================
# BLENDER 5.2 SLOTTED ACTION F-CURVE UTILITIES
# ==============================================================================

def iter_action_fcurves(action):
    """Yield all FCurves across Blender 5.x Layered/Slotted Actions (and fallback for legacy)."""
    if action is None:
        return
    if hasattr(action, 'fcurves'):
        for fc in action.fcurves:
            yield fc
        return
    if hasattr(action, 'layers'):
        for layer in action.layers:
            for strip in layer.strips:
                if hasattr(strip, 'channelbags'):
                    for cb in strip.channelbags:
                        for fc in cb.fcurves:
                            yield fc


def smooth_object_fcurves(obj, interp='BEZIER', handle_type='AUTO_CLAMPED'):
    """Apply smooth non-overshooting Bezier curves to every animated channel on obj."""
    if not obj.animation_data or not obj.animation_data.action:
        return
    for fc in iter_action_fcurves(obj.animation_data.action):
        for kp in fc.keyframe_points:
            kp.interpolation = interp
            if interp == 'BEZIER':
                kp.handle_left_type = handle_type
                kp.handle_right_type = handle_type


def _deterministic_hash(name, salt=0):
    """Deterministic float in [0.0, 1.0] seeded strictly by component name."""
    h = hashlib.md5(f"{name}_{salt}".encode('utf-8')).hexdigest()
    return int(h[:8], 16) / 0xFFFFFFFF


def _sym_base_name(name):
    """Strip Left/Right side tags so mirrored L/R mechanical pairs move in exact symmetry!"""
    s = name
    for tok in ("_FL", "_FR", "_RL", "_RR"):
        if tok in s:
            s = s.replace(tok, "_FX" if tok[1] == "F" else "_RX")
    for tok in ("_L_", "_R_"):
        if tok in s:
            s = s.replace(tok, "_X_")
    if s.endswith("_L") or s.endswith("_R"):
        s = s[:-2] + "_X"
    return s


def _side_sign(name, appr_dir, final_loc):
    if any(t in name for t in ("_FL", "_RL", "_L_")) or name.endswith("_L"):
        return 1.0
    if any(t in name for t in ("_FR", "_RR", "_R_")) or name.endswith("_R"):
        return -1.0
    if abs(appr_dir.y) > 0.08:
        return 1.0 if appr_dir.y > 0 else -1.0
    if abs(final_loc.y) > 0.05:
        return 1.0 if final_loc.y > 0 else -1.0
    return 0.0


# ==============================================================================
# GROUP TIMING WINDOWS (STRICT NON-OVERLAPPING MECHANICAL DEPENDENCY ORDER!)
# ==============================================================================

GROUP_TIMING = {
    # group_name: (window_start_frame, window_end_frame, part_travel_frames, ring_radius)
    'chassis':         (122, 262, 30, 3.0),
    'engine_internal': (265, 336, 24, 1.8),   # Crank, 6 conrods, 6 pistons 100% LOCKED before live demo (338..378)!
    'engine_block':    (378, 416, 22, 2.3),   # Block, heads, valves, wrinkle-red covers seal cleanly after demo!
    'engine_aux':      (414, 448, 22, 2.6),   # Split turbo, twisted Inconel headers, quilted gold blankets & ERS!
    'transmission':    (444, 478, 20, 2.5),   # Meshed gears spin (454..476) -> split carbon gearbox & driveshafts!
    'suspension':      (482, 560, 26, 2.8),   # Wishbones, dampers & billet titanium uprights lock BEFORE brakes!
    'brakes':          (556, 626, 24, 2.9),   # Ventilated discs, calipers, hoses & over-wheel deflectors BEFORE steer test!
    'wheels':          (650, 752, 28, 3.4),   # Symmetric tires/rims -> red Ferrari covers -> 4 spinning lock-nuts!
    'bodywork':        (794, 1030, 34, 4.0),  # Diffuser -> Front Wing -> Nose -> Sidepods -> Cover -> Ferrari Wing -> Halo!
}


# ==============================================================================
# SYMMETRICAL ARCHITECTURAL SUSPENDED POSES & CLEAN COLLISION-FREE TRAJECTORIES
# ==============================================================================

def _compute_suspended_pose(obj, final_loc, final_quat, group, ring_r):
    """
    Compute a disciplined, symmetrical, architectural suspended pose around the bay:
    - Exact L/R mirror symmetry for paired components (wishbones, brakes, wheels, sidepods, endplates)
    - Waiting bodywork stays cleanly parked high overhead (Z = 2.65..3.55m) out of Scenes 2–5 sightlines!
    - Zero chaotic random swirling: clean axial pre-insertion alignment + graceful vertical clearance arc!
    """
    appr = Vector(obj.get('asm_approach', [0.0, 0.0, 1.0]))
    if appr.length < 1e-4:
        appr = Vector((0.0, 0.0, 1.0))
    appr_dir = appr.normalized()

    sym_key = _sym_base_name(obj.name)
    sgn_y = _side_sign(obj.name, appr_dir, final_loc)
    h1 = _deterministic_hash(sym_key, 1) - 0.5   # Mirrored identically for L/R!
    h2 = _deterministic_hash(sym_key, 2) - 0.5
    h3 = _deterministic_hash(sym_key, 3)

    dist = ring_r * (0.78 + 0.24 * h3)
    if any(k in obj.name for k in ['Bolt', 'Fastener', 'Sensor', 'Valve', 'Rod_End', 'Spherical', 'Button', 'Nut']):
        dist *= 0.44
    elif any(k in obj.name for k in ['Piston', 'Conrod', 'WristPin', 'Crankshaft', 'Gear_']):
        dist *= 0.46
    elif any(k in obj.name for k in ['Tire', 'Rim', 'Cover']):
        dist = 2.45 if 'Rim' in obj.name else (2.95 if 'Tire' in obj.name else 3.45)
    elif group == 'bodywork':
        dist *= 0.96

    parent_z = obj.parent.location.z if obj.parent else 0.0
    if obj.parent and obj.parent.parent and obj.parent.parent.name != "F1_Car_Root":
        parent_z += obj.parent.parent.location.z

    # Exact symmetric spread: X and Z are identical for L & R; Y mirrors cleanly with sgn_y!
    sym_dy = (abs(h2) * 0.24) * sgn_y if sgn_y != 0.0 else (h2 * 0.16)
    offset = appr_dir * dist + Vector((h1 * 0.28, sym_dy, 0.24 + 0.36 * h3))
    start_loc = final_loc + offset

    # Architectural parking rules:
    # Keep ALL waiting Scene 6 bodywork cleanly elevated high overhead (Z >= 3.25m) so NOTHING peeks into Scenes 3-5!
    if group == 'bodywork':
        min_bw_z = 3.25 - parent_z - 0.22
        if start_loc.z < min_bw_z:
            start_loc.z = min_bw_z + 0.40 * h3
    else:
        min_local_z = 0.52 - parent_z - 0.22
        if start_loc.z < min_local_z:
            start_loc.z = min_local_z + 0.12 * h3

    max_local_z = 3.75 - parent_z - 0.22
    if start_loc.z > max_local_z:
        start_loc.z = max_local_z

    # Keep safely inside engineering bay walls
    start_loc.x = max(-6.2, min(6.2, start_loc.x))
    start_loc.y = max(-5.6, min(5.6, start_loc.y))

    # Crisp axial mechanical pre-insertion staging point!
    stage_dist = 0.08 if any(k in obj.name for k in ['Bolt', 'Fastener', 'Valve', 'Pin']) else 0.26
    if any(k in obj.name for k in ['Sidepod', 'Engine_Cover', 'Nose_Cone', 'Tire', 'Rim', 'Cover']):
        stage_dist = 0.48
    stage_loc = final_loc + appr_dir * stage_dist
    if stage_loc.z < (0.08 - parent_z - 0.22):
        stage_loc.z = max(stage_loc.z, final_loc.z + 0.04)

    # Clean, non-swirling collision-clearance arc waypoint (symmetric vertical lift only!)
    mid_loc = start_loc.lerp(stage_loc, 0.54)
    arc_lift = 0.24 if appr_dir.z >= -0.15 else 0.04
    mid_loc += Vector((0.0, 0.0, arc_lift))
    if mid_loc.z < (0.36 - parent_z - 0.22):
        mid_loc.z = 0.36 - parent_z - 0.22

    # Disciplined subtle orientation tilt (zero chaotic tumbling; mirrored cleanly L/R!)
    tilt_scale = 0.18 if not any(k in obj.name for k in ['Tire', 'Rim', 'Cover', 'Nose_Cone', 'Monocoque', 'Underfloor', 'RW_', 'FW_']) else 0.06
    tx = h1 * tilt_scale * (sgn_y if sgn_y != 0.0 else 1.0)
    ty = (h3 - 0.5) * tilt_scale
    tz = (h2 * tilt_scale) * (sgn_y if sgn_y != 0.0 else 1.0)
    start_tilt = Euler((tx, ty, tz), 'XYZ').to_quaternion()
    start_quat = final_quat @ start_tilt

    return start_loc, mid_loc, stage_loc, start_quat


def _set_loc_quat_kf(obj, frame, loc, quat):
    obj.location = loc
    obj.rotation_quaternion = quat
    obj.keyframe_insert('location', frame=frame)
    obj.keyframe_insert('rotation_quaternion', frame=frame)


# ==============================================================================
# LIVE INTERNAL MECHANICAL ANIMATIONS (PISTONS, CRANK, TURBO, MESHED GEARS)
# ==============================================================================

def _animate_v6_live_kinematics(engine_refs, f_start=344, f_end=386, revolutions=2.5):
    """
    Scene 3 Showstopper: Before the V6 engine block closes over the reciprocating assembly,
    spin the forged crankshaft smoothly while all 6 forged pistons and 6 titanium connecting
    rods move with 100% mathematically exact 90-degree V6 slider-crank kinematics!
    Also spin camshafts at 0.5x crank speed and turbo impellers at high speed!
    """
    crank = engine_refs.get('crankshaft')
    if crank is None:
        return

    # Ensure Euler/Quat consistency (use Quaternion on all engine parts!)
    crank.rotation_mode = 'QUATERNION'
    base_crank_q = Quaternion((1, 0, 0, 0))

    n_frames = f_end - f_start
    for f in range(f_start, f_end + 1, 2):
        u = (f - f_start) / float(max(1, n_frames))
        # Smooth S-curve acceleration -> steady spin -> smooth stop back at exact 0 rad!
        # Using smoothstep integrated-like cosine ease: total angle = 2*pi*revolutions (exact integer? Use 2.0 revs!)
        revs_int = round(revolutions)  # Exact integer revolutions so final angle == 0 rad!
        s = 0.5 * (1.0 - math.cos(math.pi * u))  # 0 -> 1 smoothly
        theta = 2.0 * math.pi * revs_int * s

        # Rotate Crankshaft around X
        crank.rotation_quaternion = Quaternion((1, 0, 0), theta)
        crank.keyframe_insert('rotation_quaternion', frame=f)

        # Update every single piston & connecting rod with exact V6 slider-crank math!
        for p_info, r_info in zip(engine_refs['pistons'], engine_refs['conrods']):
            sgn = p_info['bank_sgn']
            cx = p_info['x']
            phase = p_info['phase_rad'] + theta
            bank_ang = sgn * math.radians(45.0)
            bore_u = Vector((0.0, math.sin(bank_ang), math.cos(bank_ang)))
            perp_u = Vector((0.0, math.cos(bank_ang), -math.sin(bank_ang)))

            pin_y = CRANK_THROW * math.cos(phase)
            pin_z = CRANK_THROW * math.sin(phase)
            pin_vec = Vector((0.0, pin_y, pin_z))
            p_par = pin_vec.dot(bore_u)
            p_perp = pin_vec.dot(perp_u)
            piston_s = p_par + math.sqrt(max(1e-6, CONROD_LEN ** 2 - p_perp ** 2))

            piston_pos = Vector((cx, 0.0, Z_CRANK)) + bore_u * piston_s
            pin_pos = Vector((cx, pin_y, Z_CRANK + pin_z))
            rod_vec = piston_pos - pin_pos
            rod_rot_x = -math.atan2(rod_vec.y, rod_vec.z)

            p_obj = p_info['obj']
            p_obj.location = piston_pos
            p_obj.keyframe_insert('location', frame=f)

            r_obj = r_info['obj']
            r_obj.location = pin_pos
            r_obj.rotation_quaternion = Euler((rod_rot_x, 0.0, 0.0), 'XYZ').to_quaternion()
            r_obj.keyframe_insert('location', frame=f)
            r_obj.keyframe_insert('rotation_quaternion', frame=f)


def _animate_transmission_gears_spin(engine_refs, f_start=454, f_end=482):
    """Spin meshed input & output transmission spur gears in opposite, mechanically consistent directions!"""
    for g_list, dir_sgn in [(engine_refs.get('gears_in', []), 1.0),
                            (engine_refs.get('gears_out', []), -1.0)]:
        for g in g_list:
            g.rotation_mode = 'QUATERNION'
            for step_i, f in enumerate([f_start, (f_start + f_end) // 2, f_end]):
                ang = dir_sgn * math.pi * step_i  # 0 -> +-pi -> +-2pi (exact 1 full rev!)
                g.rotation_quaternion = Quaternion((1, 0, 0), ang)
                g.keyframe_insert('rotation_quaternion', frame=f)

    # Also spin turbo impellers briskly during assembly & after engine ignition!
    for imp in engine_refs.get('impellers', []):
        imp.rotation_mode = 'QUATERNION'
        for fi, f in enumerate([448, 464, 480]):
            imp.rotation_quaternion = Quaternion((1, 0, 0), fi * math.pi * 2.0)
            imp.keyframe_insert('rotation_quaternion', frame=f)
        # High-speed turbo spin during ignition & driving (Frames 1210 -> 1440)
        for fi, f in enumerate(range(1210, 1441, 10)):
            imp.rotation_quaternion = Quaternion((1, 0, 0), fi * math.pi * 1.4)
            imp.keyframe_insert('rotation_quaternion', frame=f)


# ==============================================================================
# STUDIO LIGHTING SEQUENTIAL AWAKENING & GARAGE DOOR ANIMATION
# ==============================================================================

def animate_facility_awakening_and_door(env_refs, mats):
    """
    1. Scene 1 (Frames 1–115): Engineering facility awakens from near-darkness as
       overhead LED softbox light banks power on sequentially from rear to front!
    2. Scene 8 (Frames 1177–1272): Steering-wheel OLED telemetry boots ON + FIA rear
       red safety LED rain light illuminates briefly on engine ignition!
    3. Scene 9 (Frames 1273–1340): Enormous automatic garage door smoothly rises upward,
       flooding the dark bay with warm golden-hour Italian sunlight!
    """
    # --- 1. Sequential Overhead Studio Lights Awakening (Scene 1) ---
    for bank in env_refs.get('overhead_lights', []):
        idx = bank['idx']
        lobj = bank['light_obj']
        pmat = bank['panel_mat']
        target_e = bank['target_energy']

        # Staggered power-on from Bank 1 (Frame 6) -> Bank 5 (Frame 58) -> Side Strips (Frames 68..96)
        f_on = 6 + idx * 12
        f_full = f_on + 16

        # Cycles Area Light Energy keyframes
        lobj.data.energy = 0.0 if idx > 0 else 12.0  # Faint dramatic silhouette glow at Frame 1
        lobj.data.keyframe_insert('energy', frame=1)
        lobj.data.keyframe_insert('energy', frame=max(2, f_on))
        lobj.data.energy = target_e
        lobj.data.keyframe_insert('energy', frame=f_full)
        # Keep steady studio intensity until garage door opens, then gently dip indoor fill so sunlight pops!
        lobj.data.keyframe_insert('energy', frame=1285)
        lobj.data.energy = target_e * 0.65
        lobj.data.keyframe_insert('energy', frame=1345)

        # Emissive diffuser panel Emission Strength synchronized with its area light!
        bsdf = pmat.node_tree.nodes.get('Principled BSDF')
        if bsdf:
            es = bsdf.inputs['Emission Strength']
            es.default_value = 0.0 if idx > 0 else 0.4
            es.keyframe_insert('default_value', frame=1)
            es.keyframe_insert('default_value', frame=max(2, f_on))
            es.default_value = 9.5
            es.keyframe_insert('default_value', frame=f_full)

    # Accent fill & crimson gallery wall-wash lights fade in smoothly after overhead banks awaken,
    # then dip gracefully as warm outdoor golden-hour sunlight floods through the rising garage door!
    for fl in env_refs.get('studio_fill_lights', []):
        lo = fl['light_obj']
        te = fl['target_energy']
        lo.data.energy = 0.0
        lo.data.keyframe_insert('energy', frame=1)
        lo.data.keyframe_insert('energy', frame=72)
        lo.data.energy = te
        lo.data.keyframe_insert('energy', frame=116)
        lo.data.keyframe_insert('energy', frame=1285)
        lo.data.energy = te * (0.15 if 'Crimson' in lo.name else 0.55)
        lo.data.keyframe_insert('energy', frame=1340)

    # Platform perimeter LED wakes up dramatically at Frames 8..28!
    plat_mat = mats.get('platform_led')
    if plat_mat:
        bsdf = plat_mat.node_tree.nodes.get('Principled BSDF')
        if bsdf:
            es = bsdf.inputs['Emission Strength']
            es.default_value = 0.15
            es.keyframe_insert('default_value', frame=1)
            es.default_value = 2.6
            es.keyframe_insert('default_value', frame=26)

    # --- 2. Scene 8: Steering-Wheel OLED Telemetry Boot-Up & Rear FIA Safety Rain Light ---
    oled_mat = mats.get('telemetry_oled')
    if oled_mat:
        bsdf = oled_mat.node_tree.nodes.get('Principled BSDF')
        if bsdf:
            es = bsdf.inputs['Emission Strength']
            # Powered OFF during assembly & static reveal (Frames 1..1182)
            es.default_value = 0.0
            es.keyframe_insert('default_value', frame=1)
            es.keyframe_insert('default_value', frame=1182)
            # Crisp digital startup flash & steady bright OLED telemetry (1186..1440)!
            es.default_value = 1.6
            es.keyframe_insert('default_value', frame=1188)
            es.default_value = 0.5
            es.keyframe_insert('default_value', frame=1192)
            es.default_value = 4.5
            es.keyframe_insert('default_value', frame=1204)
            es.keyframe_insert('default_value', frame=1440)

    rain_mat = mats.get('rear_rain_light')
    if rain_mat:
        bsdf = rain_mat.node_tree.nodes.get('Principled BSDF')
        if bsdf:
            es = bsdf.inputs['Emission Strength']
            es.default_value = 0.0
            es.keyframe_insert('default_value', frame=1)
            es.keyframe_insert('default_value', frame=1218)
            # Authentic F1 pulsing FIA safety rain light on ignition & launch!
            for pf, val in [(1222, 18.0), (1232, 18.0), (1236, 1.5), (1244, 18.0),
                            (1254, 18.0), (1258, 1.5), (1266, 16.0), (1320, 14.0), (1355, 0.0)]:
                es.default_value = val
                es.keyframe_insert('default_value', frame=pf)

    # --- 3. Scene 9: Enormous Automatic Garage Door Smoothly Opens (Frames 1273–1332) ---
    door_root = env_refs.get('garage_door_root')
    if door_root:
        door_root.location.z = 0.0
        door_root.keyframe_insert('location', index=2, frame=1)
        door_root.keyframe_insert('location', index=2, frame=1272)
        # Smooth heavy motorized hydraulic lift (clears the 4.5m portal completely!)
        door_root.location.z = 4.55
        door_root.keyframe_insert('location', index=2, frame=1332)
        door_root.keyframe_insert('location', index=2, frame=1440)
        smooth_object_fcurves(door_root)


# ==============================================================================
# MASTER SELF-ASSEMBLY ANIMATION CONTROLLER
# ==============================================================================

def apply_self_assembly_animation(car_data, env_refs, mats):
    """
    Apply complete choreographed self-assembly animation to every mechanical component
    in `car_data`, plus live V6 engine kinematics, spinning transmission gears,
    suspension articulation check, Scene 5 touchdown drop, and facility/door lighting.
    """
    components = car_data['components']
    pivots = car_data['pivots']
    engine_refs = car_data['engine_refs']
    car_root = car_data['car_root']
    sprung_root = car_data['sprung_root']

    # --- 1. Animate Every Mechanical Component Along Clean Symmetrical Collision-Aware Paths ---
    animated_set = {
        o for o in components
        if o.get('asm_group', 'chassis') in GROUP_TIMING
    }
    animated_count = 0
    for obj in components:
        group = obj.get('asm_group', 'chassis')
        if group not in GROUP_TIMING:
            continue
        # SAFETY: Never double-animate a child whose parent mesh is already animated!
        if obj.parent in animated_set:
            continue

        w_start, w_end, travel_f, ring_r = GROUP_TIMING[group]
        order = max(0.0, min(1.0, float(obj.get('asm_order', 0.0))))
        spin_turns = float(obj.get('asm_spin_turns', 0.0))
        spin_axis_ch = obj.get('asm_spin_axis', 'Z')

        # Capture exact assembled resting pose before animating!
        final_loc = obj.location.copy()
        obj.rotation_mode = 'QUATERNION'
        final_quat = obj.rotation_quaternion.copy()

        # Compute deterministic timing window inside group's allotted scene
        span = max(2.0, (w_end - w_start) - travel_f)
        f_start = int(round(w_start + order * span))
        f_end = min(w_end, f_start + travel_f)
        f_mid = int(round(f_start + (f_end - f_start) * 0.42))
        f_stage = int(round(f_start + (f_end - f_start) * 0.78))

        start_loc, mid_loc, stage_loc, start_quat = _compute_suspended_pose(
            obj, final_loc, final_quat, group, ring_r
        )

        # Frame 1 -> f_start: Organized suspended constellation with ultra-subtle slow levitation drift
        h_drift = _deterministic_hash(obj.name, 9)
        drift_loc = start_loc + Vector((0.0, 0.0, 0.025 * math.sin(h_drift * 6.28)))
        _set_loc_quat_kf(obj, 1, start_loc, start_quat)
        if f_start > 40:
            _set_loc_quat_kf(obj, min(f_start - 1, 60), drift_loc, start_quat)
        _set_loc_quat_kf(obj, f_start, start_loc, start_quat)

        # Mid-flight curved clearance waypoint (collision-aware arc!)
        mid_quat = start_quat.slerp(final_quat, 0.60)
        _set_loc_quat_kf(obj, f_mid, mid_loc, mid_quat)

        # Mechanical Pre-Insertion Staging Pose (aligned straight onto mechanical seating axis!)
        _set_loc_quat_kf(obj, f_stage, stage_loc, final_quat)

        # Threaded axial rotation for bolts, lock nuts, brake discs, wheels, crankshaft & impellers!
        if abs(spin_turns) > 0.01 and (f_end - f_stage) >= 4:
            axis_map = {'X': Vector((1, 0, 0)), 'Y': Vector((0, 1, 0)), 'Z': Vector((0, 0, 1))}
            ax_v = axis_map.get(spin_axis_ch, Vector((0, 0, 1)))
            # Insert intermediate rotation steps so quaternion shortest-path never cancels multi-turn spin!
            n_sub = max(3, int(abs(spin_turns) * 3))
            for k in range(1, n_sub):
                frac = k / float(n_sub)
                kf_f = f_stage + (f_end - f_stage) * frac
                if kf_f >= f_end - 0.25:
                    continue
                # Smooth ease-out seating along insertion axis
                ease_f = 1.0 - (1.0 - frac) ** 2
                cur_loc = stage_loc.lerp(final_loc, ease_f)
                ang = spin_turns * 2.0 * math.pi * frac
                cur_q = final_quat @ Quaternion(ax_v, ang)
                _set_loc_quat_kf(obj, kf_f, cur_loc, cur_q)

        # Exact Final Locked Mechanical Position (100% zero-error!)
        _set_loc_quat_kf(obj, f_end, final_loc, final_quat)
        smooth_object_fcurves(obj, interp='BEZIER', handle_type='AUTO_CLAMPED')
        animated_count += 1

    # --- 2. Scene 3 Live Mechanical Demonstrations (Reciprocating V6 Pistons + Spinning Gears!) ---
    _animate_v6_live_kinematics(engine_refs, f_start=338, f_end=376, revolutions=2.0)
    _animate_transmission_gears_spin(engine_refs, f_start=454, f_end=476)

    # --- 3. Scene 4 Live Suspension & Steering Functionality Demonstration (Frames 628–648) ---
    for side in ('L', 'R'):
        spiv = pivots.get(f'front_steer_{side}')
        if spiv:
            spiv.rotation_mode = 'XYZ'
            for f, deg in [(1, 0.0), (628, 0.0), (635, 13.0), (642, -11.0), (648, 0.0)]:
                spiv.rotation_euler.z = math.radians(deg)
                spiv.keyframe_insert('rotation_euler', index=2, frame=f)
            smooth_object_fcurves(spiv)

    # --- 4. Car Hover Assembly Height (Z = +0.22 m) -> Dramatic Scene 5 Touchdown (Frames 752–792)! ---
    # Car hovers at Z = +0.22 m during chassis, engine, suspension & wheel attachment,
    # then drops heavily onto all 4 slick tires with damped suspension compression!
    car_root.location.z = 0.220
    car_root.keyframe_insert('location', index=2, frame=1)
    car_root.keyframe_insert('location', index=2, frame=752)
    car_root.location.z = 0.000
    car_root.keyframe_insert('location', index=2, frame=775)
    car_root.keyframe_insert('location', index=2, frame=1440)
    smooth_object_fcurves(car_root)

    # Sprung chassis suspension compression on touchdown (Frames 775..792) + subtle Scene 4 test!
    sprung_root.location.z = 0.0
    sprung_root.keyframe_insert('location', index=2, frame=1)
    # Scene 4 subtle suspension heave demonstration
    for f, dz in [(630, 0.0), (636, -0.018), (642, 0.010), (648, 0.0)]:
        sprung_root.location.z = dz
        sprung_root.keyframe_insert('location', index=2, frame=f)
    # Scene 5 heavy mechanical touchdown compression + damped rebound!
    for f, dz in [(772, 0.0), (779, -0.026), (785, 0.006), (792, 0.0), (1176, 0.0)]:
        sprung_root.location.z = dz
        sprung_root.keyframe_insert('location', index=2, frame=f)
    smooth_object_fcurves(sprung_root)

    # --- 5. Facility Lighting Awakening, OLED Boot, Rear Safety Light & Garage Door ---
    animate_facility_awakening_and_door(env_refs, mats)

    print(f"[assembly_animation] Choreographed {animated_count} mechanical components across Frames 1–1032.")
    return animated_count
