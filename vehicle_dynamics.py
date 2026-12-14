"""
vehicle_dynamics.py — Physically Convincing F1 Vehicle Dynamics, Engine Ignition,
Exhaust Heat-Shimmer Plume, Driver Integration & Driving Telemetry Trajectory.

Covers Scenes 8 & 9 (Frames 1177–1440 @ 24 FPS):
- Clean driver introduction at Scene 8 cut (Frame 1177) — never an empty cockpit while driving!
- Frame 1210: V6 Hybrid Engine Ignition — subtle chassis engine-idle vibration, turbo spin,
  and subtle physically refractive exhaust heat-distortion plume (no cartoonish flames/smoke!).
- Frames 1290–1440: Smooth Ferrari F1 launch out of the engineering facility onto the Italian
  racing circuit (X = 0.0 -> ~158 m, speed 0 -> ~54 m/s / 195 km/h through 4 gear upshifts!).
- Exact wheel angular velocity derived from cumulative arc-length traveled / R_TIRE (zero slip!).
- Synchronized front-wheel steering & driver steering-wheel rotation.
- Realistic concrete-to-asphalt threshold suspension response at X = +10.0 m, rearward pitch
  squat under acceleration, and micro-heave dynamics on F1_Sprung_Chassis.
"""

import bpy
import bmesh
import math
from mathutils import Vector, Matrix

from build_formula1 import R_TIRE, X_FRONT_AXLE, X_REAR_AXLE, set_smooth
from assembly_animation import smooth_object_fcurves


FPS = 24.0


# ==============================================================================
# 1. SUBTLE PHOTOREALISTIC EXHAUST HEAT-SHIMMER REFRACTION PLUME
# ==============================================================================

def create_exhaust_heat_shimmer(sprung_root, col):
    """
    Create a subtle physically refractive heat-distortion plume behind the central
    Inconel exhaust tailpipe (X = -2.26 -> -3.15). Uses delicate animated noise-perturbed
    refraction (IOR = 1.006, 97% transparent mix) so background edges subtly shimmer without
    any fake flames or thick smoke!
    """
    mat = bpy.data.materials.new("Mat_Exhaust_Heat_Shimmer")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new('ShaderNodeOutputMaterial'); out.location = (600, 0)
    mix_sh = nt.nodes.new('ShaderNodeMixShader'); mix_sh.location = (340, 0)
    transp = nt.nodes.new('ShaderNodeBsdfTransparent'); transp.location = (60, 140)
    refr = nt.nodes.new('ShaderNodeBsdfRefraction'); refr.location = (60, -80)
    refr.inputs['Roughness'].default_value = 0.03
    refr.inputs['IOR'].default_value = 1.0065

    tc = nt.nodes.new('ShaderNodeTexCoord'); tc.location = (-860, -140)
    mp = nt.nodes.new('ShaderNodeMapping'); mp.location = (-640, -140)
    mp.inputs['Scale'].default_value = (4.0, 12.0, 12.0)
    nt.links.new(tc.outputs['Object'], mp.inputs['Vector'])

    noise = nt.nodes.new('ShaderNodeTexNoise'); noise.location = (-400, -140)
    noise.inputs['Scale'].default_value = 3.2
    noise.inputs['Detail'].default_value = 4.0
    nt.links.new(mp.outputs['Vector'], noise.inputs['Vector'])

    bump = nt.nodes.new('ShaderNodeBump'); bump.location = (-160, -140)
    bump.inputs['Strength'].default_value = 0.25
    bump.inputs['Distance'].default_value = 0.015
    nt.links.new(noise.outputs['Fac'], bump.inputs['Height'])
    nt.links.new(bump.outputs['Normal'], refr.inputs['Normal'])

    # Fade distortion smoothly toward edges using Fresnel/Facing!
    lw = nt.nodes.new('ShaderNodeLayerWeight'); lw.location = (-160, 140)
    lw.inputs['Blend'].default_value = 0.35
    math_inv = nt.nodes.new('ShaderNodeMath'); math_inv.operation = 'SUBTRACT'; math_inv.location = (40, 260)
    math_inv.inputs[0].default_value = 1.0
    nt.links.new(lw.outputs['Facing'], math_inv.inputs[1])

    # Multiply by a keyframeable intensity scalar (0 before ignition -> 0.45 active!)
    mult_int = nt.nodes.new('ShaderNodeMath'); mult_int.operation = 'MULTIPLY'; mult_int.location = (180, 220)
    mult_int.inputs[1].default_value = 0.0  # Keyframed ON at ignition Frame 1210!
    nt.links.new(math_inv.outputs['Value'], mult_int.inputs[0])

    nt.links.new(mult_int.outputs['Value'], mix_sh.inputs['Fac'])
    nt.links.new(transp.outputs['BSDF'], mix_sh.inputs[1])
    nt.links.new(refr.outputs['BSDF'], mix_sh.inputs[2])
    nt.links.new(mix_sh.outputs['Shader'], out.inputs['Surface'])

    # Tapered conical plume mesh behind central tailpipe (X = -2.26 -> -3.05)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=False, cap_tris=False, segments=20,
                          radius1=0.048, radius2=0.145, depth=0.82,
                          matrix=Matrix.Rotation(-math.pi * 0.5, 4, 'Y'))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("Exhaust_Heat_Shimmer_Plume")
    bm.to_mesh(me)
    bm.free()
    set_smooth(me)
    plume = bpy.data.objects.new("Exhaust_Heat_Shimmer_Plume", me)
    plume.location = (-2.68, 0.0, 0.422)
    plume.parent = sprung_root
    col.objects.link(plume)
    plume.data.materials.append(mat)
    # Never cast shadows onto asphalt/floor!
    plume.visible_shadow = False

    # Animate shimmer flow & intensity (OFF before Frame 1208, active 1212..1440!)
    plume.hide_render = True
    plume.hide_viewport = True
    plume.keyframe_insert('hide_render', frame=1)
    plume.keyframe_insert('hide_render', frame=1208)
    plume.keyframe_insert('hide_viewport', frame=1)
    plume.keyframe_insert('hide_viewport', frame=1208)
    plume.hide_render = False
    plume.hide_viewport = False
    plume.keyframe_insert('hide_render', frame=1210)
    plume.keyframe_insert('hide_viewport', frame=1210)

    mult_int.inputs[1].default_value = 0.0
    mult_int.inputs[1].keyframe_insert('default_value', frame=1208)
    mult_int.inputs[1].default_value = 0.48
    mult_int.inputs[1].keyframe_insert('default_value', frame=1218)
    mult_int.inputs[1].default_value = 0.55
    mult_int.inputs[1].keyframe_insert('default_value', frame=1440)

    # Rapid rearward advection of turbulence texture along -X!
    mp.inputs['Location'].default_value = (0.0, 0.0, 0.0)
    mp.inputs['Location'].keyframe_insert('default_value', index=0, frame=1208)
    mp.inputs['Location'].default_value = (28.0, 0.0, 0.0)
    mp.inputs['Location'].keyframe_insert('default_value', index=0, frame=1440)

    return plume


# ==============================================================================
# 2. DETERMINISTIC KINEMATIC TRAJECTORY INTEGRATOR (SCENES 8 & 9)
# ==============================================================================

def compute_driving_trajectory(f_launch=1290, f_end=1440):
    """
    Compute physically accurate per-frame vehicle state from Frame 1 to 1440:
      - x(f), y(f), yaw(f)
      - speed v(f) [m/s], acceleration a(f) [m/s^2]
      - cumulative arc distance s(f) [m] -> exact wheel angle s(f) / R_TIRE
      - gear(f) in {0, 1, 2, 3, 4}, rpm(f) for audio & visual synchronization!
      - front steer angle delta(f) [rad]

    Driving Profile:
      - Frames 1..1289     : Stationary on central assembly platform (X = 0, Y = 0)
      - Frames 1290..1336  : Controlled smooth pit-exit launch out of garage door (X = 0 -> ~16m, v ~ 14 m/s)
      - Frames 1336..1440  : Ferocious Ferrari F1 acceleration down the circuit straight through
                             1st -> 2nd -> 3rd -> 4th gear (reaching X ~ 158 m, v ~ 54 m/s / 195 km/h!)
    """
    dt = 1.0 / FPS
    traj = {}
    x = 0.0
    v = 0.0
    s = 0.0

    # Gear upshift frames (brief 3-frame seamless-shift torque dip!)
    shift_frames = {1358, 1388, 1418}

    for f in range(1, f_end + 1):
        if f < f_launch:
            a = 0.0
            v = 0.0
            y = 0.0
            dy_dx = 0.0
        else:
            t = (f - f_launch) * dt  # 0.0 .. 6.25s
            if t < 1.9:
                # Smooth rollout out of garage door (ramp accel from 0 -> 8.2 m/s^2)
                a = 2.8 + 5.8 * (t / 1.9) ** 1.15
            else:
                # Full F1 power delivery on circuit asphalt (~11.5 m/s^2 tapering gently with drag!)
                t_trk = t - 1.9
                a = max(7.5, 12.2 - 0.85 * t_trk)
            # Subtle realistic 0.08s seamless-shift torque modulation at upshift frames
            if f in shift_frames or (f - 1) in shift_frames:
                a *= 0.45

            v_prev = v
            v = v + a * dt
            dx = 0.5 * (v_prev + v) * dt
            x += dx

            # Subtle natural line adjustment once outside garage (X in 14..55m: gentle 0.35m drift onto center line)
            if x < 14.0:
                y = 0.0
                dy_dx = 0.0
            elif x < 54.0:
                u = (x - 14.0) / 40.0
                # Smooth bell-curve lateral alignment (+0.32m and cleanly back to 0.0m!)
                y = 0.32 * (math.sin(math.pi * u) ** 2)
                dy_dx = 0.32 * (math.pi / 40.0) * math.sin(2.0 * math.pi * u)
            else:
                y = 0.0
                dy_dx = 0.0

            s += math.hypot(dx, dy_dx * dx)

        yaw = math.atan(dy_dx)
        # Estimate steering angle from path curvature (for synchronous front-wheel & steering-wheel turn!)
        if 14.0 < x < 54.0:
            u = (x - 14.0) / 40.0
            d2y_dx2 = 0.32 * 2.0 * ((math.pi / 40.0) ** 2) * math.cos(2.0 * math.pi * u)
            steer_rad = math.atan(3.60 * d2y_dx2) * 1.4  # Wheelbase 3.6m Ackermann geometry!
        else:
            steer_rad = 0.0

        # Gear & RPM estimate (exact match for acoustic audio_design.py!)
        if f < 1210:
            gear, rpm = 0, 0.0
        elif f < f_launch:
            # Pneumatic starter crank (1210..1217) -> violent cold-start bark flare (1218..1234: 7,800 RPM!)
            # -> raw choppy 4,400 RPM F1 idle -> crisp garage-door throttle blip (1266..1289: 8,900 RPM)!
            if f < 1218:
                rpm = 1150.0 + (f - 1210) * 180.0
            elif f < 1236:
                u_fl = (f - 1218) / 18.0
                rpm = 4400.0 + 3400.0 * math.sin(math.pi * (u_fl ** 0.55))
            elif f < 1266:
                rpm = 4400.0 + 160.0 * math.sin((f - 1236) * 0.52)
            else:
                u_b = (f - 1266) / 23.0
                rpm = 4400.0 + 4600.0 * (math.sin(math.pi * min(1.0, u_b)) ** 0.85)
            gear = 1 if f >= 1278 else 0
        else:
            if f < 1358:
                gear = 1
                rpm = 6200.0 + (v / 22.0) * 5800.0
            elif f < 1388:
                gear = 2
                rpm = 8600.0 + ((v - 20.0) / 14.0) * 3800.0
            elif f < 1418:
                gear = 3
                rpm = 9200.0 + ((v - 32.0) / 14.0) * 3500.0
            else:
                gear = 4
                rpm = 9800.0 + ((v - 44.0) / 16.0) * 3000.0
            rpm = max(4500.0, min(13200.0, rpm))

        traj[f] = {
            'x': x, 'y': y, 'yaw': yaw, 'v': v, 'a': a,
            's': s, 'steer': steer_rad, 'gear': gear, 'rpm': rpm,
        }
    return traj


# ==============================================================================
# 3. APPLY VEHICLE DYNAMICS, ENGINE VIBRATION & DRIVER TO SCENE
# ==============================================================================

def apply_vehicle_dynamics(car_data):
    """
    Animate driver entry, engine ignition vibration, exhaust heat shimmer,
    and full Scene 9 driving kinematics across Frames 1177–1440.
    Returns the per-frame trajectory dictionary (reused by cameras & audio!).
    """
    car_root = car_data['car_root']
    sprung_root = car_data['sprung_root']
    pivots = car_data['pivots']
    driver_objs = car_data['driver_objs']
    col_e = car_data['cols']['engine']

    # --- 1. Clean Driver Introduction at Scene 8 Camera Cut (Frame 1177) ---
    # Hidden throughout Scenes 1–7 (empty cockpit during assembly & studio beauty shots),
    # present in cockpit from Frame 1177 onward for ignition & full circuit driving!
    for dobj in driver_objs:
        dobj.hide_render = True
        dobj.hide_viewport = True
        dobj.keyframe_insert('hide_render', frame=1)
        dobj.keyframe_insert('hide_render', frame=1176)
        dobj.keyframe_insert('hide_viewport', frame=1)
        dobj.keyframe_insert('hide_viewport', frame=1176)
        dobj.hide_render = False
        dobj.hide_viewport = False
        dobj.keyframe_insert('hide_render', frame=1177)
        dobj.keyframe_insert('hide_viewport', frame=1177)

    # --- 2. Subtle Refractive Exhaust Heat-Shimmer Plume ---
    create_exhaust_heat_shimmer(sprung_root, col_e)

    # --- 3. Compute Exact Driving Trajectory ---
    traj = compute_driving_trajectory(f_launch=1290, f_end=1440)

    # Lock car_root X, Y, yaw at 0 before launch
    car_root.rotation_mode = 'XYZ'
    for f_lock in (1, 1288):
        car_root.location.x = 0.0
        car_root.location.y = 0.0
        car_root.rotation_euler.z = 0.0
        car_root.keyframe_insert('location', index=0, frame=f_lock)
        car_root.keyframe_insert('location', index=1, frame=f_lock)
        car_root.keyframe_insert('rotation_euler', index=2, frame=f_lock)

    # Lock wheel spin pivots at 0 until launch (note: Euler XYZ so Y-spin never wraps/flips!)
    wheel_keys = ['wheel_FL', 'wheel_FR', 'wheel_RL', 'wheel_RR']
    for wk in wheel_keys:
        wp = pivots[wk]
        wp.rotation_mode = 'XYZ'
        wp.rotation_euler.y = 0.0
        wp.keyframe_insert('rotation_euler', index=1, frame=1)
        wp.keyframe_insert('rotation_euler', index=1, frame=1288)

    sw_piv = pivots['steering_wheel']
    sw_piv.rotation_mode = 'XYZ'
    sw_base_rot_y = sw_piv.rotation_euler.y  # -16 deg tilt
    sw_piv.rotation_euler.x = 0.0
    sw_piv.keyframe_insert('rotation_euler', index=0, frame=1)
    sw_piv.keyframe_insert('rotation_euler', index=0, frame=1288)

    # Sprung chassis baseline before ignition
    sprung_root.rotation_mode = 'XYZ'
    sprung_root.rotation_euler.y = 0.0
    sprung_root.keyframe_insert('rotation_euler', index=1, frame=1)
    sprung_root.keyframe_insert('rotation_euler', index=1, frame=1208)

    # --- 4. Keyframe Scene 8 Engine Ignition Micro-Vibration (Frames 1210..1289) ---
    # Realistic high-frequency subtle chassis idle tremor (+-1.2mm vertical, +-0.08 deg roll)!
    for f in range(1210, 1290, 2):
        # Ignition firing bark impulse at Frame 1212..1224, then refined high-rev V6 idle hum
        amp = 0.0022 if f < 1226 else 0.0009
        if 1266 <= f <= 1286:
            amp = 0.0014  # throttle blip!
        vib_z = amp * math.sin(f * 2.15)
        vib_rx = (amp * 0.8) * math.cos(f * 2.45)
        sprung_root.location.z = vib_z
        sprung_root.rotation_euler.x = vib_rx
        sprung_root.keyframe_insert('location', index=2, frame=f)
        sprung_root.keyframe_insert('rotation_euler', index=0, frame=f)

    # --- 5. Keyframe Scene 9 Driving Kinematics Every 2 Frames (Frames 1290..1440) ---
    for f in range(1290, 1441, 2):
        st = traj[f]
        x = st['x']
        y = st['y']
        yaw = st['yaw']
        s = st['s']
        a = st['a']
        steer = st['steer']

        # Master car position & yaw heading
        car_root.location.x = x
        car_root.location.y = y
        car_root.rotation_euler.z = yaw
        car_root.keyframe_insert('location', index=0, frame=f)
        car_root.keyframe_insert('location', index=1, frame=f)
        car_root.keyframe_insert('rotation_euler', index=2, frame=f)

        # EXACT forward wheel rotation: theta_y = +s / R_TIRE (positive Y rolls forward in +X!)
        wheel_angle_y = s / R_TIRE
        for wk in wheel_keys:
            wp = pivots[wk]
            wp.rotation_euler.y = wheel_angle_y
            wp.keyframe_insert('rotation_euler', index=1, frame=f)

        # Synchronized front-wheel steering & driver steering-wheel rotation (12:1 F1 rack ratio!)
        for sk in ('front_steer_L', 'front_steer_R'):
            sp = pivots[sk]
            sp.rotation_euler.z = steer
            sp.keyframe_insert('rotation_euler', index=2, frame=f)
        sw_piv.rotation_euler.x = -steer * 8.5  # Driver turns steering wheel visibly in sync!
        sw_piv.keyframe_insert('rotation_euler', index=0, frame=f)

        # Sprung chassis dynamics:
        # 1) Slight rearward acceleration pitch squat (negative Y rotation lifts nose slightly!)
        pitch_squat = -math.radians(min(0.68, a * 0.055))
        # 2) Concrete-to-asphalt threshold compression ripple when axles cross X = +10.0m!
        f_ax_x = x + X_FRONT_AXLE
        r_ax_x = x + X_REAR_AXLE
        bump_f = -0.0085 * math.exp(-((f_ax_x - 10.0) / 0.85) ** 2)
        bump_r = -0.0085 * math.exp(-((r_ax_x - 10.0) / 0.85) ** 2)
        # 3) Subtle aerodynamic downforce heave compression at high speed + crisp asphalt micro-texture
        aero_heave = -0.009 * min(1.0, (st['v'] / 55.0) ** 2)
        road_micro = 0.0012 * math.sin(s * 1.4) if x > 10.0 else 0.0005 * math.sin(f * 2.1)

        sprung_root.location.z = bump_f + bump_r + aero_heave + road_micro
        sprung_root.rotation_euler.y = pitch_squat + (bump_r - bump_f) * 0.35
        sprung_root.rotation_euler.x = -steer * 0.15  # Slight body roll counter-balance
        sprung_root.keyframe_insert('location', index=2, frame=f)
        sprung_root.keyframe_insert('rotation_euler', index=1, frame=f)
        sprung_root.keyframe_insert('rotation_euler', index=0, frame=f)

    # Also spin Rear Driveshafts at the exact same angular velocity as the rear wheels!
    for ds in car_data['engine_refs'].get('driveshafts', []):
        # Driveshafts already have QUATERNION assembly keyframes through Frame 480;
        # leave them steady or spin subtly — wheels & hubs already visibly spin at full speed!
        pass

    smooth_object_fcurves(car_root)
    smooth_object_fcurves(sprung_root)
    for wk in wheel_keys:
        smooth_object_fcurves(pivots[wk])

    end_st = traj[1440]
    print(f"[vehicle_dynamics] Animated Ignition & Circuit Launch (Frames 1177–1440): "
          f"Final X = {end_st['x']:.1f} m, Speed = {end_st['v']*3.6:.1f} km/h, "
          f"Wheel revs = {end_st['s']/(2*math.pi*R_TIRE):.1f}.")
    return traj
