# Ferrari F1 Self-Assembly — Procedural Blender 5.2 Cinematic

Built entirely from scratch in **Blender** using Python procedural modeling, physically based Cycles shaders, symmetrical mechanical animation, and physically modeled V6 turbo-hybrid acoustics — **no premade 3D models, textures, or stock footage**.

![Ferrari F1 Front Three-Quarter Hero](media/hero_front.png)

## Overview

A complete 60-second (`1,440` frames @ `24 FPS`) cinematic animation generated purely from Python scripts:

- **743 individually editable mechanical components** (+ 10-part racing driver) forming a modern Ferrari SF-24 / SF-25 inspired ground-effect Formula 1 car (`5.535 m × 2.056 m × 1.067 m`, `3.600 m` wheelbase, 18-inch wheels).
- **Satin-matte Ferrari crimson lacquer** (`AgX` calibrated), 2×2 diagonal twill carbon fiber, CNC-machined billet titanium uprights, Ferrari red wheel aero covers with white/yellow concentric rings, and `2048×2048` packed Pirelli `P ZERO` slick tire sidewall maps with Geometry Nodes contact-patch deformation.
- **228-part 1.6L 90° V6 Turbo-Hybrid Power Unit & 8-speed gearbox** with live slider-crank piston/crankshaft kinematics, wrinkle-red ribbed cam covers with direct ignition coils, contoured quilted gold thermal blankets, Inconel 3-into-1 exhaust headers, split turbocharger, and opposite-spinning meshed transmission gears.
- **Symmetrical collision-aware self-assembly** inside a dark-crimson Maranello-style studio, transitioning through a rising automatic garage door onto a golden-hour Italian racing circuit with realistic 4-gear launch acceleration (`0 → 195.5 km/h`).
- **Physically modeled 48 kHz stereo soundtrack** (`audio_design.py`) featuring an individual-cylinder 90° V6 Helmholtz exhaust impulse train, 5-band metallic exhaust header formant resonators, Paoli twin-hammer pneumatic wheel guns, modal metallic/carbon foley, and stereo Maranello hall → Monza pit-wall convolution reverb.
- **Native Blender 5.2 GPU ARRI/35mm optical compositor** (`Fog Glow` halation, subtle lens curvature/dispersion, Kodak-inspired grade, optical vignette, and animated 4D film grain).

---

## Screenshots From the Rendered Film

| Monza Pit-Exit Launch (Golden Hour) | Studio Flank Beauty Reveal |
|---|---|
| ![Monza Pit-Exit Launch](media/scene_monza_launch.png) | ![Studio Flank Reveal](media/scene_flank_reveal.png) |

| Wheel & Brake Self-Assembly | Golden-Hour Sunset Finale |
|---|---|
| ![Wheel Assembly](media/scene_wheels_assembly.png) | ![Sunset Finale](media/scene_sunset_finale.png) |

| Rear Three-Quarter Studio Hero | Exposed V6 Hybrid Power Unit |
|---|---|
| ![Hero Rear](media/hero_rear.png) | ![Engine Closeup](media/engine_closeup.png) |

| Cockpit Carbon Weave & OLED | 743-Part Exploded Constellation |
|---|---|
| ![Carbon Fiber Closeup](media/carbon_fiber_closeup.png) | ![Exploded View](media/exploded_view.png) |

### Full 60-Second Sequence Storyboard (24 Keyframes, 0s → 60s)

![Full 60-Second Storyboard Contact Sheet](media/storyboard_contact_sheet.png)

---

## Codebase Structure

| File | Description |
|---|---|
| `build_formula1.py` | Procedural geometry for chassis, Venturi floor, suspension, CNC billet uprights, ventilated carbon brakes, 18" wheels/tires/red aero covers, butterfly steering wheel, sculpted SF-24 bodywork, livery decals & racing driver. |
| `engine_components.py` | Procedural 228-component 1.6L 90° V6 turbo-hybrid power unit, forged knife-edge crankshaft, pistons, conrods, wrinkle-red cam covers, split turbocharger, Inconel headers, quilted gold blankets & 8-speed gearbox. |
| `materials.py` | Physically based Cycles AgX material library & procedural `1024×1024` / `2048×2048` packed textures (satin-matte crimson paint, 2×2 twill carbon, Pirelli slick tires, Ferrari shield, Shell crest, OLED telemetry, studio concrete & Monza asphalt). |
| `environment.py` | Maranello engineering bay (honed concrete, drainage grates, steel roof trusses, smoked-glass mezzanine, tool trolleys, spare tire rack, silk softboxes, crimson gallery wall-wash, rising garage door) connected to a 370 m golden-hour Italian circuit. |
| `assembly_animation.py` | Symmetrical Left/Right collision-aware self-assembly choreography, elevated staging, live V6 piston & meshed-gear demos, steering check, heavy floor touchdown & lighting/door animation. |
| `vehicle_dynamics.py` | Driver entry, ignition vibration, refractive exhaust heat shimmer, cold-start RPM flare, 4-gear launch trajectory, exact distance-derived wheel spin & acceleration squat. |
| `cinematic_cameras.py` | 16 choreographed virtual cinema cameras (`24 mm – 85 mm`) with Timeline Markers, smooth Bezier dolly/orbit/tracking motion & focus-target Depth of Field. |
| `audio_design.py` | Pure-NumPy 48 kHz stereo acoustic synthesizer (Helmholtz V6 exhaust model, header formants, modal mechanical foley, Paoli wheel guns & FFT room/track convolution reverb). |
| `render.py` | Hardware auto-detection, self-contained `.blend` builder, ARRI/35mm GPU compositor setup, hero still renderer, atomic resumable Cycles sequence renderer & FFmpeg H.264/AAC encoder. |

---

## Running Locally

### Requirements
- **Blender 5.2 LTS** (includes Python 3.13 + NumPy)
- **FFmpeg / FFprobe** (for MP4 video + AAC audio encoding)

### Commands

```bash
# macOS default Blender path (adjust for Linux/Windows)
BLENDER="/Applications/Blender.app/Contents/MacOS/Blender"

# 1. Build complete self-contained .blend project & 60s stereo WAV soundtrack
"$BLENDER" -b --python render.py -- --build-blend

# 2. Render all five 2560x1440 hero stills
"$BLENDER" -b --python render.py -- --render-heroes

# 3. Render resumable 1,440-frame Full HD sequence into frames/ (supports 4K via --res-x 3840 --res-y 2160)
"$BLENDER" -b --python render.py -- --render-final --res-x 1920 --res-y 1080 --samples 20 --adaptive 0.045

# 4. Encode final H.264 + 256kbps AAC MP4 video
"$BLENDER" -b --python render.py -- --encode-final --crf 16
```

You can also open the generated `Ferrari_F1_Self_Assembly.blend` directly in Blender to inspect and edit any of the 743 individual mechanical objects or scrub all 1,440 frames interactively.
