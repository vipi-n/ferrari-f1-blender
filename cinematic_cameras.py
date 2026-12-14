"""
cinematic_cameras.py — Multi-Camera Automotive Cinematography System (60s / 1440 Frames @ 24 FPS)

Creates 16 choreographed virtual cinema cameras with authentic focal lengths
(24mm, 35mm, 50mm, 65mm, 85mm, 100mm macro), controlled Depth of Field via animated
focus-target empties, smooth dolly/orbit/tracking curves, and Blender Timeline Camera
Markers spanning all 9 storyboard scenes cleanly from Frame 1 to Frame 1440.
"""

import bpy
import math
from mathutils import Vector

from build_formula1 import get_or_create_collection
from assembly_animation import smooth_object_fcurves


def _create_tracked_camera(name, col, lens=50.0, fstop=4.0, use_dof=True, sensor_w=36.0):
    """Create a cinema camera tracked smoothly to its own animated focus-target Empty."""
    cam_data = bpy.data.cameras.new(name)
    cam_data.lens = lens
    cam_data.sensor_width = sensor_w
    cam_data.clip_start = 0.02
    cam_data.clip_end = 1000.0
    cam_data.dof.use_dof = use_dof
    cam_data.dof.aperture_fstop = fstop

    cam_obj = bpy.data.objects.new(name, cam_data)
    col.objects.link(cam_obj)

    tgt = bpy.data.objects.new(f"{name}_Target", None)
    tgt.empty_display_type = 'PLAIN_AXES'
    tgt.empty_display_size = 0.12
    col.objects.link(tgt)

    # Track-To constraint for silky vibration-free automotive framing
    tr = cam_obj.constraints.new('TRACK_TO')
    tr.target = tgt
    tr.track_axis = 'TRACK_NEGATIVE_Z'
    tr.up_axis = 'UP_Y'

    # Bind DoF focus object directly to the target Empty so rack focus is always razor-sharp!
    if use_dof:
        cam_data.dof.focus_object = tgt

    return cam_obj, tgt


def _key_linear_move(cam, tgt, f0, f1, loc0, loc1, tgt0, tgt1, mid_loc=None, mid_tgt=None):
    """Keyframe smooth start -> (optional curved midpoint) -> end camera dolly/orbit move."""
    cam.location = loc0
    cam.keyframe_insert('location', frame=f0)
    tgt.location = tgt0
    tgt.keyframe_insert('location', frame=f0)

    if mid_loc is not None:
        fm = (f0 + f1) // 2
        cam.location = mid_loc
        cam.keyframe_insert('location', frame=fm)
        tgt.location = mid_tgt if mid_tgt is not None else Vector(tgt0).lerp(Vector(tgt1), 0.5)
        tgt.keyframe_insert('location', frame=fm)

    cam.location = loc1
    cam.keyframe_insert('location', frame=f1)
    tgt.location = tgt1
    tgt.keyframe_insert('location', frame=f1)

    smooth_object_fcurves(cam, interp='BEZIER', handle_type='AUTO_CLAMPED')
    smooth_object_fcurves(tgt, interp='BEZIER', handle_type='AUTO_CLAMPED')


def _bind_camera_marker(scene, name, frame, cam_obj):
    m = scene.timeline_markers.new(name, frame=frame)
    m.camera = cam_obj
    return m


def build_cinematic_cameras(traj):
    """
    Build all 16 cinema cameras across Scenes 1–9 (Frames 1–1440) and bind timeline markers.
    `traj` is the per-frame driving trajectory dict returned by vehicle_dynamics.apply_vehicle_dynamics().
    Returns dictionary of cameras for easy hero-still and QA rendering.
    """
    scene = bpy.context.scene
    scene.timeline_markers.clear()
    col = get_or_create_collection("Cinematic_Cameras")
    cams = {}

    # --------------------------------------------------------------------------
    # SCENE 1 — THE FACTORY AWAKENS (Frames 1–120, 0–5s)
    # --------------------------------------------------------------------------
    # Shot 1 (1–72): 24mm wide dramatic push-in through awakening Italian facility
    c1, t1 = _create_tracked_camera("Cam_01_Factory_Awakens", col, lens=24.0, fstop=5.6, use_dof=False)
    _key_linear_move(c1, t1, 1, 72,
                     loc0=(-8.2, 2.6, 1.38), loc1=(-5.4, 1.75, 1.15),
                     tgt0=(0.4, 0.0, 0.85),  tgt1=(0.6, 0.0, 0.82))
    _bind_camera_marker(scene, "S1_Factory_Awakens", 1, c1)
    cams['s1_wide'] = c1

    # Shot 2 (73–120): 85mm macro glide past suspended precision wheels, brake discs & titanium parts
    c2, t2 = _create_tracked_camera("Cam_02_Suspended_Macro", col, lens=72.0, fstop=4.0, use_dof=True)
    _key_linear_move(c2, t2, 73, 120,
                     loc0=(5.1, 3.8, 1.55), loc1=(3.8, 3.3, 1.32),
                     tgt0=(1.8, 1.8, 1.18), tgt1=(1.4, 1.4, 1.05))
    _bind_camera_marker(scene, "S1_Macro_Parts", 73, c2)
    cams['s1_macro'] = c2

    # --------------------------------------------------------------------------
    # SCENE 2 — BIRTH OF THE CARBON-FIBER CHASSIS (Frames 121–264, 5–11s)
    # --------------------------------------------------------------------------
    # Shot 3 (121–204): 35mm curved orbital glide safely INSIDE the suspended wheel ring around rising monocoque!
    c3, t3 = _create_tracked_camera("Cam_03_Chassis_Birth", col, lens=35.0, fstop=4.0, use_dof=True)
    _key_linear_move(c3, t3, 121, 204,
                     loc0=(3.75, 2.30, 1.15), loc1=(1.65, 2.45, 1.32),
                     mid_loc=(2.75, 2.55, 1.24),
                     tgt0=(0.20, 0.0, 0.56), tgt1=(0.08, 0.0, 0.54))
    _bind_camera_marker(scene, "S2_Chassis_Birth", 121, c3)
    cams['s2_chassis'] = c3

    # Shot 4 (205–264): 65mm close-up of carbon monocoque cockpit rim, carbon seat/harness & spinning Ti bolts!
    c4, t4 = _create_tracked_camera("Cam_04_Chassis_Bolts", col, lens=65.0, fstop=3.5, use_dof=True)
    _key_linear_move(c4, t4, 205, 264,
                     loc0=(1.65, 1.72, 1.52), loc1=(0.55, 1.58, 1.42),
                     tgt0=(0.28, 0.08, 0.80), tgt1=(0.08, 0.06, 0.78))
    _bind_camera_marker(scene, "S2_Chassis_Bolts", 205, c4)
    cams['s2_bolts'] = c4

    # --------------------------------------------------------------------------
    # SCENE 3 — ASSEMBLY OF THE V6 HYBRID ENGINE (Frames 265–480, 11–20s)
    # --------------------------------------------------------------------------
    # Shot 5 (265–384): 85mm unobstructed rear-side macro of crankshaft, 6 pistons, conrods & LIVE reciprocating demo!
    c5, t5 = _create_tracked_camera("Cam_05_V6_Internals", col, lens=80.0, fstop=3.2, use_dof=True)
    _key_linear_move(c5, t5, 265, 384,
                     loc0=(-1.22, 0.96, 0.86), loc1=(-1.05, 0.88, 0.74),
                     mid_loc=(-1.15, 0.94, 0.80),
                     tgt0=(-0.74, 0.0, 0.48), tgt1=(-0.74, 0.0, 0.48))
    _bind_camera_marker(scene, "S3_V6_Internals", 265, c5)
    cams['s3_internals'] = c5

    # Shot 6 (385–480): 50mm sweeping showcase over V6 heads, red cam covers, turbo, headers & spinning gearbox!
    c6, t6 = _create_tracked_camera("Cam_06_Engine_Gearbox", col, lens=48.0, fstop=3.8, use_dof=True)
    _key_linear_move(c6, t6, 385, 480,
                     loc0=(-0.15, 1.78, 1.24), loc1=(-2.05, 1.82, 1.05),
                     mid_loc=(-1.12, 1.88, 1.15),
                     tgt0=(-0.82, 0.0, 0.56), tgt1=(-1.32, 0.0, 0.52))
    _bind_camera_marker(scene, "S3_Engine_Gearbox", 385, c6)
    cams['s3_gearbox'] = c6

    # --------------------------------------------------------------------------
    # SCENE 4 — SUSPENSION AND BRAKE ASSEMBLY (Frames 481–648, 20–27s)
    # --------------------------------------------------------------------------
    # Shot 7 (481–648): 65mm macro -> 50mm front-left wishbones, rod-ends, carbon brake disc, caliper & steer check!
    c7, t7 = _create_tracked_camera("Cam_07_Suspension_Brakes", col, lens=60.0, fstop=3.5, use_dof=True)
    _key_linear_move(c7, t7, 481, 648,
                     loc0=(3.28, 1.52, 0.84), loc1=(2.58, 1.98, 0.78),
                     mid_loc=(3.02, 1.82, 0.82),
                     tgt0=(1.76, 0.52, 0.58), tgt1=(1.80, 0.68, 0.56))
    _bind_camera_marker(scene, "S4_Suspension_Brakes", 481, c7)
    cams['s4_suspension'] = c7

    # --------------------------------------------------------------------------
    # SCENE 5 — WHEELS, TIRES & DRAMATIC TOUCHDOWN (Frames 649–792, 27–33s)
    # --------------------------------------------------------------------------
    # Shot 8 (649–792): 35mm low-angle heroic shot as 4 tires/rims/lock-nuts assemble & car drops to floor!
    c8, t8 = _create_tracked_camera("Cam_08_Wheels_Touchdown", col, lens=38.0, fstop=4.0, use_dof=True)
    _key_linear_move(c8, t8, 649, 792,
                     loc0=(4.15, 2.65, 0.62), loc1=(4.65, 2.55, 0.34),
                     mid_loc=(4.45, 2.70, 0.50),
                     tgt0=(0.85, 0.35, 0.52), tgt1=(0.55, 0.25, 0.36))
    _bind_camera_marker(scene, "S5_Wheels_Touchdown", 649, c8)
    cams['s5_wheels'] = c8

    # --------------------------------------------------------------------------
    # SCENE 6 — THE FERRARI RED BODYWORK REVEAL (Frames 793–1032, 33–43s)
    # --------------------------------------------------------------------------
    # Shot 9 (793–916): 50mm front-to-side sweeping reveal of Front Wing, Glossy Red Nose & Sculpted Sidepods!
    c9, t9 = _create_tracked_camera("Cam_09_Red_Nose_Sidepods", col, lens=50.0, fstop=4.0, use_dof=True)
    _key_linear_move(c9, t9, 793, 916,
                     loc0=(4.95, 2.45, 0.86), loc1=(2.15, 3.65, 1.02),
                     mid_loc=(3.85, 3.30, 0.94),
                     tgt0=(1.25, 0.15, 0.38), tgt1=(0.25, 0.35, 0.44))
    _bind_camera_marker(scene, "S6_Red_Nose_Sidepods", 793, c9)
    cams['s6_nose_sidepods'] = c9

    # Shot 10 (917–1032): 50mm rear-quarter-to-flank reveal of Engine Cover, Shark Fin, Rear Wing, Halo & Steering Wheel!
    c10, t10 = _create_tracked_camera("Cam_10_Red_Cover_Wing_Halo", col, lens=48.0, fstop=4.0, use_dof=True)
    _key_linear_move(c10, t10, 917, 1032,
                     loc0=(-3.65, 2.75, 1.25), loc1=(-1.55, 3.35, 1.18),
                     mid_loc=(-2.75, 3.25, 1.24),
                     tgt0=(-0.85, 0.0, 0.58), tgt1=(-0.15, 0.0, 0.56))
    _bind_camera_marker(scene, "S6_EngineCover_Wing", 917, c10)
    cams['s6_cover_wing'] = c10

    # --------------------------------------------------------------------------
    # SCENE 7 — FINAL FERRARI HERO REVEAL (Frames 1033–1176, 43–49s)
    # --------------------------------------------------------------------------
    # Shot 11 (1033–1108): 55mm luxury Ferrari commercial low-angle sweeping reveal along full crimson flank!
    c11, t11 = _create_tracked_camera("Cam_11_Hero_Beauty_Slide", col, lens=55.0, fstop=4.0, use_dof=True)
    _key_linear_move(c11, t11, 1033, 1108,
                     loc0=(3.65, 3.15, 0.86), loc1=(-2.25, 3.35, 0.96),
                     mid_loc=(0.75, 3.65, 0.88),
                     tgt0=(0.65, 0.10, 0.44), tgt1=(-0.45, 0.05, 0.50))
    _bind_camera_marker(scene, "S7_Hero_Beauty", 1033, c11)
    cams['s7_beauty'] = c11

    # Shot 12 (1109–1176): 50mm iconic front three-quarter Ferrari studio commercial wallpaper hero!
    c12, t12 = _create_tracked_camera("Cam_12_Hero_Wide_Front34", col, lens=52.0, fstop=5.6, use_dof=False)
    _key_linear_move(c12, t12, 1109, 1176,
                     loc0=(5.35, 2.85, 1.05), loc1=(4.75, 3.25, 1.16),
                     mid_loc=(5.10, 3.08, 1.10),
                     tgt0=(0.15, 0.0, 0.44), tgt1=(0.10, 0.0, 0.45))
    _bind_camera_marker(scene, "S7_Hero_Wide", 1109, c12)
    cams['s7_hero_wide'] = c12

    # --------------------------------------------------------------------------
    # SCENE 8 — ENGINE IGNITION (Frames 1177–1272, 49–53s)
    # --------------------------------------------------------------------------
    # Shot 13 (1177–1226): 85mm intimate cockpit macro on OLED telemetry boot-up + driver hands + ignition!
    c13, t13 = _create_tracked_camera("Cam_13_Cockpit_Ignition", col, lens=72.0, fstop=3.2, use_dof=True)
    _key_linear_move(c13, t13, 1177, 1226,
                     loc0=(-0.04, 0.24, 0.80), loc1=(0.06, 0.18, 0.74),
                     tgt0=(0.44, 0.0, 0.56),   tgt1=(0.44, 0.0, 0.56))
    _bind_camera_marker(scene, "S8_Cockpit_Ignition", 1177, c13)
    cams['s8_cockpit'] = c13

    # Shot 14 (1227–1326): 35mm dramatic low-angle rear shot: pulsing FIA rain light, exhaust shimmer,
    # AND enormous automatic garage door rising to flood the facility with golden sunlight as car launches!
    c14, t14 = _create_tracked_camera("Cam_14_Rear_Door_Open", col, lens=35.0, fstop=4.5, use_dof=False)
    _key_linear_move(c14, t14, 1227, 1326,
                     loc0=(-4.45, -1.85, 0.62), loc1=(-3.15, -2.35, 0.86),
                     mid_loc=(-3.85, -2.15, 0.72),
                     tgt0=(1.50, 0.0, 0.56),   tgt1=(6.50, 0.0, 0.82))
    _bind_camera_marker(scene, "S8_Rear_Door_Open", 1227, c14)
    cams['s8_rear_door'] = c14

    # --------------------------------------------------------------------------
    # SCENE 9 — GARAGE EXIT & GOLDEN-HOUR RACING CIRCUIT (Frames 1327–1440, 55.3–60s)
    # --------------------------------------------------------------------------
    # Shot 15 (1327–1392): 35mm exhilarating low-angle front-quarter tracking camera racing alongside car!
    c15, t15 = _create_tracked_camera("Cam_15_Circuit_Tracking", col, lens=35.0, fstop=5.6, use_dof=False)
    for f in range(1327, 1393, 2):
        st = traj[f]
        u = (f - 1327) / float(1392 - 1327)
        cx = st['x'] + (4.9 - 1.5 * u)
        cy = st['y'] - (3.3 + 0.7 * u)
        cz = 0.56 + 0.16 * u
        c15.location = (cx, cy, cz)
        c15.keyframe_insert('location', frame=f)
        t15.location = (st['x'] + 0.25, st['y'], 0.46)
        t15.keyframe_insert('location', frame=f)
    smooth_object_fcurves(c15)
    smooth_object_fcurves(t15)
    _bind_camera_marker(scene, "S9_Circuit_Tracking", 1327, c15)
    cams['s9_tracking'] = c15

    # Shot 16 (1393–1440): 50mm breathtaking rear three-quarter chase -> wide golden-hour sunset finale!
    # Camera chases cleanly through Start/Finish gantry then gracefully eases back as the red Ferrari
    # rockets away down the sunlit Italian circuit toward the glowing sunset horizon!
    c16, t16 = _create_tracked_camera("Cam_16_Sunset_Finale", col, lens=50.0, fstop=5.6, use_dof=False)
    for f in range(1393, 1441, 2):
        st = traj[f]
        u = (f - 1393) / float(1440 - 1393)
        # Sunlit rear-right three-quarter chase -> wide golden-hour sunset finale (illuminates Ferrari crimson flank!)
        lag = 4.8 + 29.5 * (u ** 1.75)
        cx = st['x'] - lag
        cy = st['y'] - (2.85 + 2.25 * u)
        cz = 0.92 + 1.55 * (u ** 1.3)
        c16.location = (cx, cy, cz)
        c16.keyframe_insert('location', frame=f)
        # Look slightly ahead of the receding car toward the sunlit track horizon
        t16.location = (st['x'] + 2.5 * u, st['y'], 0.55 + 0.45 * u)
        t16.keyframe_insert('location', frame=f)
    smooth_object_fcurves(c16)
    smooth_object_fcurves(t16)
    _bind_camera_marker(scene, "S9_Sunset_Finale", 1393, c16)
    cams['s9_finale'] = c16

    # Set initial active camera
    scene.camera = c1
    print(f"[cinematic_cameras] Created {len(cams)} choreographed cinema cameras across Frames 1–1440.")
    return cams
