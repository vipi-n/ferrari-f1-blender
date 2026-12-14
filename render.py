"""
render.py — Master Autonomous Build, Hardware Detection, QA Inspection,
Hero Still Rendering, Resumable Animation Rendering & FFmpeg Video Encoding Pipeline.

Usage (inside Blender background mode):
  Blender -b --python render.py -- --build-blend
  Blender -b --python render.py -- --render-scene-qa
  Blender -b --python render.py -- --render-heroes
  Blender -b --python render.py -- --render-preview
  Blender -b --python render.py -- --render-final --res-x 1920 --res-y 1080 --samples 48
  Blender -b --python render.py -- --encode-final
"""

import os
import sys
import math
import time
import shutil
import argparse
import platform
import subprocess
import bpy
from mathutils import Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

BLEND_PATH = os.path.join(SCRIPT_DIR, "Ferrari_F1_Self_Assembly.blend")
AUDIO_PATH = os.path.join(SCRIPT_DIR, "Ferrari_F1_Soundtrack.wav")
FRAMES_DIR = os.path.join(SCRIPT_DIR, "frames")
PREVIEW_FRAMES_DIR = os.path.join(SCRIPT_DIR, "preview_frames")
QA_SCENE_DIR = os.path.join(SCRIPT_DIR, "qa_scenes")
PREVIEW_MP4 = os.path.join(SCRIPT_DIR, "preview_animation.mp4")
FINAL_MP4 = os.path.join(SCRIPT_DIR, "Ferrari_F1_Self_Assembly_Final.mp4")


# ==============================================================================
# 1. HARDWARE & TOOLING DETECTION
# ==============================================================================

def detect_system_resources():
    info = {
        'blender_version': bpy.app.version_string,
        'os': platform.platform(),
        'cpu_cores': os.cpu_count() or 1,
        'gpu_devices': [],
        'compute_backend': 'CPU',
        'ffmpeg': shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg",
        'ffprobe': shutil.which("ffprobe") or "/opt/homebrew/bin/ffprobe",
        'disk_free_gb': shutil.disk_usage(SCRIPT_DIR).free / (1024 ** 3),
    }
    prefs = bpy.context.preferences.addons['cycles'].preferences
    for backend in ('METAL', 'OPTIX', 'CUDA', 'HIP', 'ONEAPI'):
        try:
            prefs.compute_device_type = backend
            prefs.get_devices()
            gpus = [d for d in prefs.devices if d.type == backend]
            if gpus:
                info['compute_backend'] = backend
                info['gpu_devices'] = [d.name for d in gpus]
                break
        except Exception:
            pass
    print("=== SYSTEM & HARDWARE DETECTION ===")
    for k, v in info.items():
        print(f"  {k}: {v}")
    return info


def configure_cycles_render(res_x=1920, res_y=1080, samples=48, adaptive_thresh=0.025,
                            use_motion_blur=True, shutter=0.45):
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = 1.0

    prefs = bpy.context.preferences.addons['cycles'].preferences
    gpu_enabled = False
    for backend in ('METAL', 'OPTIX', 'CUDA', 'HIP'):
        try:
            prefs.compute_device_type = backend
            prefs.get_devices()
            gpus = [d for d in prefs.devices if d.type == backend]
            if gpus:
                for d in prefs.devices:
                    d.use = (d.type == backend)
                scene.cycles.device = 'GPU'
                gpu_enabled = True
                break
        except Exception:
            pass
    if not gpu_enabled:
        scene.cycles.device = 'CPU'

    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = adaptive_thresh
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = 'OPENIMAGEDENOISE'
    scene.cycles.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
    scene.cycles.denoising_prefilter = 'FAST'

    # Clean physically based GI bounces tuned for fast glossy automotive studio + outdoor rendering!
    scene.cycles.max_bounces = 5
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 3
    scene.cycles.transmission_bounces = 3
    scene.cycles.transparent_max_bounces = 4
    scene.cycles.volume_bounces = 0
    scene.cycles.sample_clamp_direct = 12.0
    scene.cycles.sample_clamp_indirect = 6.0
    scene.cycles.caustics_reflective = False
    scene.cycles.caustics_refractive = False

    # Eliminate redundant MIS light-tree overhead on emissive diffuser meshes (matching AREA lights drive diffuse!)
    for obj in bpy.data.objects:
        if any(k in obj.name for k in ('_Panel', 'Platform_LED_', 'MonitorScreen', 'WarmGlow')):
            obj.visible_diffuse = False
            obj.visible_shadow = False

    # Persistent data keeps static environment/BVH hot in GPU VRAM across sequential frames!
    scene.render.use_persistent_data = True
    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.resolution_percentage = 100
    scene.render.fps = 24
    scene.render.fps_base = 1.0
    scene.frame_start = 1
    scene.frame_end = 1440

    # Cinematic motion blur (off for static hero stills, on for animation!)
    scene.render.use_motion_blur = use_motion_blur
    scene.render.motion_blur_shutter = shutter

    # Color management: AgX Punchy with animated indoor -> outdoor exposure transition!
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Punchy'
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'
    scene.render.image_settings.color_depth = '8'


def setup_cinema_compositor():
    """
    Build an authentic ARRI Alexa / 35mm Anamorphic Cinema Optical Compositor Pipeline (Blender 5.2 GPU):
    - Subtle warm optical highlight halation ('Fog Glow' above threshold 1.85) on studio softboxes,
      metallic glints, OLED telemetry, and golden-hour Italian sunset
    - Micro cinema lens curvature & subtle chromatic dispersion at frame corners
    - Organic feathered cinema lens vignette focusing the eye cleanly on the Ferrari
    - Subtle animated 4D 35mm fine film grain (breaks sterile waxy denoised CGI sheen!)
    - Kodak 2383-inspired Lift/Gamma/Gain theatrical film print grade
    """
    scene = bpy.context.scene
    if "Cinema_Optical_Post" in bpy.data.node_groups:
        bpy.data.node_groups.remove(bpy.data.node_groups["Cinema_Optical_Post"])
    ng = bpy.data.node_groups.new("Cinema_Optical_Post", 'CompositorNodeTree')
    scene.compositing_node_group = ng
    scene.render.use_compositing = True
    ng.interface.new_socket("Image", in_out='OUTPUT', socket_type='NodeSocketColor')

    rl = ng.nodes.new('CompositorNodeRLayers'); rl.location = (-900, 0)

    # 1. Optical Highlight Halation (Fog Glow only on bright highlights > 1.85!)
    glare = ng.nodes.new('CompositorNodeGlare'); glare.location = (-620, 40)
    glare.inputs['Type'].default_value = 'Fog Glow'
    glare.inputs['Threshold'].default_value = 1.85
    glare.inputs['Strength'].default_value = 0.16
    glare.inputs['Size'].default_value = 0.62
    glare.inputs['Tint'].default_value = (1.0, 0.94, 0.88, 1.0)
    ng.links.new(rl.outputs['Image'], glare.inputs['Image'])

    # 2. Subtle Cinema Optical Glass Dispersion & Micro-Barrel Curvature
    lens = ng.nodes.new('CompositorNodeLensdist'); lens.location = (-340, 40)
    lens.inputs['Distortion'].default_value = -0.006
    lens.inputs['Dispersion'].default_value = 0.0018
    lens.inputs['Fit'].default_value = True
    ng.links.new(glare.outputs['Image'], lens.inputs['Image'])

    # 3. Theatrical Kodak-Inspired Filmic Color Balance (cool deep blacks, warm golden highlights!)
    cb = ng.nodes.new('CompositorNodeColorBalance'); cb.location = (-60, 40)
    cb.inputs['Factor'].default_value = 0.85
    cb.inputs[4].default_value = (0.988, 0.992, 1.006, 1.0)   # Lift: deep velvety cool shadows
    cb.inputs[6].default_value = (1.004, 1.000, 0.994, 1.0)   # Gamma: balanced rich midtones
    cb.inputs[8].default_value = (1.018, 1.004, 0.986, 1.0)   # Gain: subtle warm cinema highlights
    ng.links.new(lens.outputs['Image'], cb.inputs['Image'])

    # 4. Feathered Optical Cinema Lens Vignette (gentle 13% corner falloff!)
    emask = ng.nodes.new('CompositorNodeEllipseMask'); emask.location = (-620, -340)
    emask.inputs['Size'].default_value = (0.88, 0.84)
    eblur = ng.nodes.new('CompositorNodeBlur'); eblur.location = (-360, -340)
    eblur.inputs['Size'].default_value = (340.0, 340.0)
    ng.links.new(emask.outputs['Mask'], eblur.inputs['Image'])

    vig_mix = ng.nodes.new('ShaderNodeMix'); vig_mix.data_type = 'RGBA'; vig_mix.blend_type = 'MULTIPLY'
    vig_mix.location = (220, 40)
    vig_mix.inputs[0].default_value = 0.14  # Subtle theatrical corner framing!
    ng.links.new(cb.outputs['Image'], vig_mix.inputs[6])
    ng.links.new(eblur.outputs['Image'], vig_mix.inputs[7])

    # 5. Subtle Animated 4D 35mm Cinema Film Grain (eliminates sterile waxy denoised CGI sheen!)
    grain_n = ng.nodes.new('ShaderNodeTexNoise'); grain_n.location = (-60, -340)
    grain_n.noise_dimensions = '4D'
    grain_n.inputs['Scale'].default_value = 680.0
    grain_n.inputs['Detail'].default_value = 2.0
    grain_n.inputs['Roughness'].default_value = 0.65
    drv = grain_n.inputs['W'].driver_add('default_value').driver
    drv.expression = "frame * 0.73"

    grain_mix = ng.nodes.new('ShaderNodeMix'); grain_mix.data_type = 'RGBA'; grain_mix.blend_type = 'SOFT_LIGHT'
    grain_mix.location = (480, 40)
    grain_mix.inputs[0].default_value = 0.042  # Ultra-fine organic 35mm cinema grain!
    ng.links.new(vig_mix.outputs[2], grain_mix.inputs[6])
    ng.links.new(grain_n.outputs['Factor'], grain_mix.inputs[7])

    out = ng.nodes.new('NodeGroupOutput'); out.location = (740, 40)
    ng.links.new(grain_mix.outputs[2], out.inputs['Image'])
    print("[render] Configured ARRI/35mm Cinema Optical Compositor (Halation + Lens + Vignette + 4D Grain + Grade).")


def animate_cinematic_exposure():
    """Smooth cinema iris/ND-filter exposure transition from dark Maranello studio to raking golden-hour sunset!"""
    vs = bpy.context.scene.view_settings
    # Indoors (Scenes 1–8): 0.00 exposure keeps Ferrari Rosso Corsa deep rich crimson with dramatic chiaroscuro!
    vs.exposure = 0.00
    vs.keyframe_insert('exposure', frame=1)
    vs.keyframe_insert('exposure', frame=1275)
    # Garage door opens -> smooth cinema ND iris pull into rich warm golden Italian sunset!
    vs.exposure = -0.18
    vs.keyframe_insert('exposure', frame=1326)
    vs.exposure = -0.22
    vs.keyframe_insert('exposure', frame=1360)
    vs.exposure = -0.62
    vs.keyframe_insert('exposure', frame=1400)
    vs.keyframe_insert('exposure', frame=1440)


# ==============================================================================
# 2. COMPLETE PROJECT BUILDER -> Ferrari_F1_Self_Assembly.blend
# ==============================================================================

def build_complete_blend():
    t0 = time.time()
    detect_system_resources()

    bpy.ops.wm.read_factory_settings(use_empty=True)
    configure_cycles_render(res_x=1920, res_y=1080, samples=48, use_motion_blur=True)

    import materials
    import build_formula1
    import environment
    import assembly_animation
    import vehicle_dynamics
    import cinematic_cameras
    import audio_design

    mats = materials.create_all_materials()
    car_data = build_formula1.build_ferrari_f1_car(mats, include_engine=True)
    env_refs = environment.build_engineering_facility(mats)
    environment.build_racing_circuit(mats)
    environment.setup_golden_hour_world()

    assembly_animation.apply_self_assembly_animation(car_data, env_refs, mats)
    traj = vehicle_dynamics.apply_vehicle_dynamics(car_data)
    cinematic_cameras.build_cinematic_cameras(traj)
    animate_cinematic_exposure()
    setup_cinema_compositor()

    # Generate synchronized 60s 48kHz stereo soundtrack WAV
    audio_design.generate_soundtrack(traj, AUDIO_PATH)

    # Pack all generated procedural textures inside the self-contained .blend file!
    bpy.ops.file.pack_all()
    bpy.context.scene.frame_set(1140)  # Default open frame: glorious fully-assembled Ferrari Hero!
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH)
    print(f"[render] Saved complete self-contained project: {BLEND_PATH} in {time.time() - t0:.2f}s")


# ==============================================================================
# 3. SCENE-BY-SCENE QA TEST FRAME RENDERER (ALL 9 SCENES!)
# ==============================================================================

def render_scene_qa(res_x=1280, res_y=720, samples=32):
    os.makedirs(QA_SCENE_DIR, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=BLEND_PATH)
    configure_cycles_render(res_x=res_x, res_y=res_y, samples=samples, adaptive_thresh=0.03, use_motion_blur=True)

    # Comprehensive V4 Official Ferrari SF-24 Cinema & Assembly Consistency QA!
    qa_frames = [
        (98,   "s1_02_exploded_constellation"),
        (356,  "s3_05_v6_pistons_crank"),
        (540,  "s4_07_cnc_upright_brakes"),
        (740,  "s5_08_wheels_locknuts_clean"),
        (912,  "s6_09_sidepods_symmetrical"),
        (1060, "s7_11_hero_beauty_flank"),
        (1140, "s7_12_hero_wide"),
        (1360, "s9_15_circuit_tracking"),
        (1440, "s9_16_sunset_finale"),
    ]
    scene = bpy.context.scene
    for f, label in qa_frames:
        t1 = time.time()
        scene.frame_set(f)
        # Ensure active marker camera is selected for single-frame render!
        active_cam = None
        best_mf = -1
        for m in scene.timeline_markers:
            if m.camera and m.frame <= f and m.frame >= best_mf:
                best_mf = m.frame
                active_cam = m.camera
        if active_cam:
            scene.camera = active_cam
        out_p = os.path.join(QA_SCENE_DIR, f"f{f:04d}_{label}.png")
        scene.render.filepath = out_p
        bpy.ops.render.render(write_still=True)
        print(f"[QA] Rendered Frame {f:04d} ({label}) in {time.time() - t1:.2f}s -> {out_p}")


# ==============================================================================
# 4. REQUIRED DELIVERABLE HERO STILLS (ULTRA HIGH QUALITY!)
# ==============================================================================

def _aim_temp_cam(name, loc, tgt, lens=52.0, fstop=3.5, use_dof=False):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.clip_start = 0.02
    cd.clip_end = 500.0
    cd.dof.use_dof = use_dof
    cd.dof.aperture_fstop = fstop
    co = bpy.data.objects.new(name, cd)
    bpy.context.scene.collection.objects.link(co)
    co.location = loc
    d = Vector(tgt) - Vector(loc)
    co.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    if use_dof:
        cd.dof.focus_distance = d.length
    return co


def render_deliverable_heroes(res_x=2560, res_y=1440, samples=72):
    """
    Render the 5 required high-resolution still deliverables:
    - hero_front.png
    - hero_rear.png
    - engine_closeup.png
    - carbon_fiber_closeup.png
    - exploded_view.png
    """
    bpy.ops.wm.open_mainfile(filepath=BLEND_PATH)
    configure_cycles_render(res_x=res_x, res_y=res_y, samples=samples, adaptive_thresh=0.018, use_motion_blur=False)
    scene = bpy.context.scene
    # Clear timeline camera markers in memory so custom hero cameras are NOT overridden by animation markers!
    scene.timeline_markers.clear()

    # 1. hero_front.png (Frame 1140 — fully assembled gleaming Ferrari SF-24/25 on illuminated platform!)
    scene.frame_set(1140)
    c_hf = _aim_temp_cam("Hero_Front", (5.15, 2.85, 1.08), (0.12, 0.0, 0.44), lens=52.0, use_dof=False)
    scene.camera = c_hf
    scene.render.filepath = os.path.join(SCRIPT_DIR, "hero_front.png")
    bpy.ops.render.render(write_still=True)

    # 2. hero_rear.png (Frame 1140 — dramatic rear three-quarter hero!)
    c_hr = _aim_temp_cam("Hero_Rear", (-4.85, -2.75, 1.18), (-0.15, 0.0, 0.45), lens=52.0, use_dof=False)
    scene.camera = c_hr
    scene.render.filepath = os.path.join(SCRIPT_DIR, "hero_rear.png")
    bpy.ops.render.render(write_still=True)

    # 3. carbon_fiber_closeup.png (Frame 1140 — ultra-crisp 2x2 twill carbon & Rosso Corsa cockpit/wheel macro!)
    c_cf = _aim_temp_cam("Hero_Carbon", (-0.30, 0.36, 0.96), (0.38, 0.02, 0.56), lens=65.0, fstop=3.2, use_dof=True)
    if "Mat_Telemetry_OLED" in bpy.data.materials:
        oled_nt = bpy.data.materials["Mat_Telemetry_OLED"].node_tree
        oled_nt.animation_data_clear()
        oled_nt.nodes['Principled BSDF'].inputs['Emission Strength'].default_value = 3.6
    scene.camera = c_cf
    scene.render.filepath = os.path.join(SCRIPT_DIR, "carbon_fiber_closeup.png")
    bpy.ops.render.render(write_still=True)

    # 4. engine_closeup.png (Frame 458 — exposed V6 Hybrid Power Unit, red cam covers, turbo, headers & meshed gears!)
    scene.frame_set(458)
    c_eng = _aim_temp_cam("Hero_Engine", (-0.18, 1.15, 1.04), (-0.90, 0.0, 0.56), lens=65.0, fstop=3.0, use_dof=True)
    scene.camera = c_eng
    scene.render.filepath = os.path.join(SCRIPT_DIR, "engine_closeup.png")
    bpy.ops.render.render(write_still=True)

    # 5. exploded_view.png (Frame 98 — complete mechanical exploded constellation cleanly framed inside studio!)
    scene.frame_set(98)
    c_exp = _aim_temp_cam("Hero_Exploded", (5.95, 3.60, 2.22), (0.0, 0.0, 1.15), lens=28.0, use_dof=False)
    scene.camera = c_exp
    scene.render.filepath = os.path.join(SCRIPT_DIR, "exploded_view.png")
    bpy.ops.render.render(write_still=True)

    print("[render] Rendered all 5 high-resolution hero stills successfully!")


# ==============================================================================
# 5. RESUMABLE IMAGE-SEQUENCE RENDERER & FFMPEG H.264 + AAC ENCODER
# ==============================================================================

def render_sequence_resumable(out_dir, start_f=1, end_f=1440, step=1,
                              res_x=1920, res_y=1080, samples=18, adaptive_thresh=0.05,
                              use_motion_blur=True, selective_mb=True):
    """
    Resumable frame-by-frame Cycles GPU renderer:
    - Skips already-rendered valid PNG frames (> 10 KB)
    - Automatically switches active camera via Timeline Markers on every frame
    - Enables cinematic motion blur selectively on rapid-motion windows (wheel lock-nuts &
      high-speed circuit driving) for maximum visual authenticity + 2x faster studio rendering!
    - Writes via temporary path then atomic os.replace() so interrupted runs never corrupt frames!
    """
    os.makedirs(out_dir, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=BLEND_PATH)
    configure_cycles_render(res_x=res_x, res_y=res_y, samples=samples,
                            adaptive_thresh=adaptive_thresh, use_motion_blur=False)
    scene = bpy.context.scene

    # Pre-sort camera markers for instant lookup
    cam_markers = sorted(
        [(m.frame, m.camera) for m in scene.timeline_markers if m.camera is not None],
        key=lambda x: x[0]
    )

    total_frames = len(range(start_f, end_f + 1, step))
    rendered = 0
    skipped = 0
    t_batch = time.time()

    for f in range(start_f, end_f + 1, step):
        final_png = os.path.join(out_dir, f"frame_{f:04d}.png")
        if os.path.exists(final_png) and os.path.getsize(final_png) > 8000:
            skipped += 1
            continue

        t1 = time.time()
        # Selective cinematic motion blur: active during spinning wheel-nuts & high-speed driving!
        if use_motion_blur:
            if selective_mb:
                scene.render.use_motion_blur = (725 <= f <= 786) or (1290 <= f <= 1440)
            else:
                scene.render.use_motion_blur = True
        else:
            scene.render.use_motion_blur = False

        scene.frame_set(f)
        # Switch active camera from timeline markers
        active_cam = cam_markers[0][1]
        for mf, mcam in cam_markers:
            if mf <= f:
                active_cam = mcam
            else:
                break
        scene.camera = active_cam

        tmp_png = os.path.join(out_dir, f".tmp_frame_{f:04d}.png")
        scene.render.filepath = tmp_png
        bpy.ops.render.render(write_still=True)
        os.replace(tmp_png, final_png)
        rendered += 1

        if rendered % 20 == 0 or rendered == 1:
            elapsed = time.time() - t_batch
            avg = elapsed / rendered
            rem = (total_frames - skipped - rendered) * avg
            print(f"[render] Frame {f:04d}/{end_f} ({time.time()-t1:.2f}s | avg {avg:.2f}s/f | "
                  f"done {rendered+skipped}/{total_frames} | ETA {rem/60:.1f} min)", flush=True)

    print(f"[render] Sequence complete: {rendered} rendered, {skipped} skipped in {(time.time()-t_batch)/60:.2f} min.")


def encode_mp4(frames_dir, out_mp4, crf=17, fps=24, with_audio=True):
    """Encode PNG frame sequence + synchronized WAV audio into high-bitrate H.264/AAC MP4 & verify with ffprobe."""
    ffmpeg = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
    ffprobe = shutil.which("ffprobe") or "/opt/homebrew/bin/ffprobe"
    pattern = os.path.join(frames_dir, "frame_%04d.png")

    cmd = [
        ffmpeg, "-y",
        "-framerate", str(fps),
        "-i", pattern,
    ]
    if with_audio and os.path.exists(AUDIO_PATH):
        cmd.extend(["-i", AUDIO_PATH])
    cmd.extend([
        "-c:v", "libx264",
        "-preset", "slow",
        "-crf", str(crf),
        "-pix_fmt", "yuv420p",
        "-movflags", "+faststart",
    ])
    if with_audio and os.path.exists(AUDIO_PATH):
        cmd.extend(["-c:a", "aac", "-b:a", "256k", "-shortest"])
    cmd.append(out_mp4)

    print("[encode] Running:", " ".join(cmd))
    subprocess.run(cmd, check=True)

    # Verify with ffprobe!
    probe = subprocess.run(
        [ffprobe, "-v", "error", "-show_format", "-show_streams", out_mp4],
        capture_output=True, text=True, check=True
    )
    print(f"=== FFPROBE VERIFICATION ({os.path.basename(out_mp4)}) ===")
    for line in probe.stdout.splitlines():
        if any(k in line for k in ("codec_name=", "width=", "height=", "r_frame_rate=",
                                    "nb_frames=", "duration=", "bit_rate=", "size=")):
            print(" ", line)


# ==============================================================================
# CLI ENTRY POINT
# ==============================================================================

def parse_args():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    else:
        argv = []
    p = argparse.ArgumentParser(description="Ferrari F1 Self-Assembly Build & Render Pipeline")
    p.add_argument("--build-blend", action="store_true")
    p.add_argument("--render-scene-qa", action="store_true")
    p.add_argument("--render-heroes", action="store_true")
    p.add_argument("--render-preview", action="store_true")
    p.add_argument("--render-final", action="store_true")
    p.add_argument("--encode-preview", action="store_true")
    p.add_argument("--encode-final", action="store_true")
    p.add_argument("--start", type=int, default=1)
    p.add_argument("--end", type=int, default=1440)
    p.add_argument("--step", type=int, default=1)
    p.add_argument("--res-x", type=int, default=1920)
    p.add_argument("--res-y", type=int, default=1080)
    p.add_argument("--samples", type=int, default=48)
    p.add_argument("--adaptive", type=float, default=0.025)
    p.add_argument("--crf", type=int, default=17)
    return p.parse_args(argv)


def main():
    args = parse_args()
    if args.build_blend:
        build_complete_blend()
    if args.render_scene_qa:
        render_scene_qa(res_x=1280, res_y=720, samples=32)
    if args.render_heroes:
        render_deliverable_heroes(res_x=2560, res_y=1440, samples=72)
    if args.render_preview:
        render_sequence_resumable(PREVIEW_FRAMES_DIR, start_f=args.start, end_f=args.end, step=args.step,
                                  res_x=640, res_y=360, samples=8, adaptive_thresh=0.08,
                                  use_motion_blur=False, selective_mb=False)
        if args.start == 1 and args.end == 1440 and args.step == 1:
            encode_mp4(PREVIEW_FRAMES_DIR, PREVIEW_MP4, crf=22, fps=24, with_audio=True)
    if args.encode_preview:
        encode_mp4(PREVIEW_FRAMES_DIR, PREVIEW_MP4, crf=23, fps=24, with_audio=True)
    if args.render_final:
        render_sequence_resumable(FRAMES_DIR, start_f=args.start, end_f=args.end, step=args.step,
                                  res_x=args.res_x, res_y=args.res_y, samples=args.samples,
                                  adaptive_thresh=args.adaptive, use_motion_blur=True)
    if args.encode_final:
        encode_mp4(FRAMES_DIR, FINAL_MP4, crf=args.crf, fps=24, with_audio=True)


if __name__ == "__main__":
    main()
