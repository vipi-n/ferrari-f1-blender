"""
materials.py — Film-Grade Physically Based Automotive & Motorsport Material Library
for Ferrari SF-24 / SF-25 Self-Assembly Cinematic Project.

Engineered specifically for Blender Cycles + AgX color management:
- Deep blood-crimson Ferrari Rosso Corsa multilayer automotive lacquer (never orange/salmon!)
- True macro-grade 2x2 diagonal twill carbon fiber (gloss, matte & ultra-fine aero wheel cover)
- Hyper-realistic Pirelli-spec F1 slick racing rubber (deep jet-black vulcanized rubber,
  circumferential scrubbed tread grain, center mold seam, embossed sidewall rings & 2048x2048
  analytic-SDF racing yellow stripes + crisp P ZERO / SCUDERIA / 305/720-18 lettering)
- Precision machined metals (brushed/polished aluminum, titanium, stainless/machined steel,
  magnesium alloy, dark anodized, CNC gunmetal, heat-tinted Inconel exhaust, gold heat shield,
  carbon-carbon ventilated brake rotors)
- Architectural Maranello honed tiled concrete floor & dark fluted studio cladding
- Multi-scale basalt/granite aggregate F1 circuit asphalt with dual rubbered tire tracks,
  scuffed concrete racing curbs, smoked architectural glass, and backlit organic foliage
"""

import bpy
import math
import numpy as np


# ==============================================================================
# HELPER UTILITIES
# ==============================================================================

def _new_material(name):
    if name in bpy.data.materials:
        mat = bpy.data.materials[name]
        mat.node_tree.nodes.clear()
    else:
        mat = bpy.data.materials.new(name=name)
        mat.use_nodes = True
        mat.node_tree.nodes.clear()
    nt = mat.node_tree
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    out.location = (650, 0)
    bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
    bsdf.location = (280, 0)
    nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
    return mat, nt, bsdf, out


def _srgb_to_linear(c):
    if c <= 0.04045:
        return c / 12.92
    return ((c + 0.055) / 1.055) ** 2.4


def hex_to_linear(hex_str, alpha=1.0):
    hex_str = hex_str.lstrip('#')
    r = int(hex_str[0:2], 16) / 255.0
    g = int(hex_str[2:4], 16) / 255.0
    b = int(hex_str[4:6], 16) / 255.0
    return (_srgb_to_linear(r), _srgb_to_linear(g), _srgb_to_linear(b), alpha)


def _add_tex_coord_mapping(nt, loc=(-1200, 0), scale=(1.0, 1.0, 1.0), use_uv=False):
    tc = nt.nodes.new('ShaderNodeTexCoord')
    tc.location = (loc[0], loc[1])
    mp = nt.nodes.new('ShaderNodeMapping')
    mp.location = (loc[0] + 220, loc[1])
    mp.inputs['Scale'].default_value = scale
    out_sock = 'UV' if use_uv else 'Object'
    nt.links.new(tc.outputs[out_sock], mp.inputs['Vector'])
    return tc, mp


# ==============================================================================
# PROCEDURAL ANALYTIC-SDF TYPOGRAPHY & PACKED TEXTURES
# ==============================================================================

_FONT_5X7 = {
    '0': ["01110","10001","10011","10101","11001","10001","01110"],
    '1': ["00100","01100","00100","00100","00100","00100","01110"],
    '2': ["01110","10001","00001","00110","01000","10000","11111"],
    '3': ["01110","10001","00001","00110","00001","10001","01110"],
    '4': ["00010","00110","01010","10010","11111","00010","00010"],
    '5': ["11111","10000","11110","00001","00001","10001","01110"],
    '6': ["01110","10000","11110","10001","10001","10001","01110"],
    '7': ["11111","00001","00010","00100","01000","01000","01000"],
    '8': ["01110","10001","10001","01110","10001","10001","01110"],
    '9': ["01110","10001","10001","01111","00001","00010","01100"],
    'A': ["01110","10001","10001","11111","10001","10001","10001"],
    'B': ["11110","10001","10001","11110","10001","10001","11110"],
    'C': ["01110","10001","10000","10000","10000","10001","01110"],
    'D': ["11100","10010","10001","10001","10001","10010","11100"],
    'E': ["11111","10000","10000","11110","10000","10000","11111"],
    'F': ["11111","10000","10000","11110","10000","10000","10000"],
    'G': ["01110","10001","10000","10111","10001","10001","01110"],
    'H': ["10001","10001","10001","11111","10001","10001","10001"],
    'I': ["01110","00100","00100","00100","00100","00100","01110"],
    'K': ["10001","10010","10100","11000","10100","10010","10001"],
    'L': ["10000","10000","10000","10000","10000","10000","11111"],
    'M': ["10001","11011","10101","10001","10001","10001","10001"],
    'N': ["10001","11001","10101","10011","10001","10001","10001"],
    'O': ["01110","10001","10001","10001","10001","10001","01110"],
    'P': ["11110","10001","10001","11110","10000","10000","10000"],
    'R': ["11110","10001","10001","11110","10100","10010","10001"],
    'S': ["01111","10000","10000","01110","00001","00001","11110"],
    'T': ["11111","00100","00100","00100","00100","00100","00100"],
    'U': ["10001","10001","10001","10001","10001","10001","01110"],
    'V': ["10001","10001","10001","10001","10001","01010","00100"],
    'W': ["10001","10001","10001","10001","10101","11011","10001"],
    'X': ["10001","10001","01010","00100","01010","10001","10001"],
    'Y': ["10001","10001","01010","00100","00100","00100","00100"],
    'Z': ["11111","00001","00010","00100","01000","10000","11111"],
    '.': ["00000","00000","00000","00000","00000","01100","01100"],
    ':': ["00000","01100","01100","00000","01100","01100","00000"],
    '-': ["00000","00000","00000","11111","00000","00000","00000"],
    '+': ["00000","00100","00100","11111","00100","00100","00000"],
    '%': ["11001","11010","00100","00100","01011","10011","00000"],
    '/': ["00001","00010","00010","00100","01000","01000","10000"],
    ' ': ["00000","00000","00000","00000","00000","00000","00000"],
}


def _create_packed_image(name, rgba_array, colorspace='sRGB'):
    h, w, _ = rgba_array.shape
    if name in bpy.data.images:
        bpy.data.images.remove(bpy.data.images[name])
    img = bpy.data.images.new(name, width=w, height=h, alpha=True, float_buffer=False)
    # CRITICAL Blender 5.2 order: set colorspace BEFORE foreach_set so Blender does NOT
    # re-allocate/wipe the generated pixel buffer back to blank (0, 0, 0, 1)!
    img.colorspace_settings.name = colorspace
    img.pixels.foreach_set(np.clip(rgba_array, 0.0, 1.0).astype(np.float32).ravel())
    img.update()
    img.pack()
    return img


def _draw_text_rect(canvas, text, x0, y0, scale_x, scale_y, color, italic=0.0):
    h, w, _ = canvas.shape
    cursor_x = x0
    for ch in text.upper():
        glyph = _FONT_5X7.get(ch, _FONT_5X7[' '])
        for row_idx, row_str in enumerate(glyph):
            gy = y0 + (6 - row_idx) * scale_y
            shear = (6 - row_idx) * italic * scale_x
            for col_idx, bit in enumerate(row_str):
                if bit == '1':
                    gx = int(cursor_x + col_idx * scale_x + shear)
                    x1 = max(0, gx)
                    x2 = min(w, int(gx + scale_x + 1))
                    y1 = max(0, int(gy))
                    y2 = min(h, int(gy + scale_y + 1))
                    if x2 > x1 and y2 > y1:
                        canvas[y1:y2, x1:x2] = color
        cursor_x += 6.2 * scale_x


def _sdf_segment(px, py, ax, ay, bx, by):
    pax = px - ax
    pay = py - ay
    bax = bx - ax
    bay = by - ay
    h = np.clip((pax * bax + pay * bay) / max(bax * bax + bay * bay, 1e-8), 0.0, 1.0)
    dx = pax - bax * h
    dy = pay - bay * h
    return np.sqrt(dx * dx + dy * dy)


_VECTOR_GLYPHS = {
    'P': [((0.15, 0.05), (0.15, 0.95)), ((0.15, 0.95), (0.72, 0.95)), ((0.72, 0.95), (0.86, 0.80)),
          ((0.86, 0.80), (0.86, 0.62)), ((0.86, 0.62), (0.70, 0.50)), ((0.70, 0.50), (0.15, 0.50))],
    'C': [((0.85, 0.80), (0.70, 0.95)), ((0.70, 0.95), (0.28, 0.95)), ((0.28, 0.95), (0.14, 0.78)),
          ((0.14, 0.78), (0.14, 0.22)), ((0.14, 0.22), (0.28, 0.05)), ((0.28, 0.05), (0.70, 0.05)),
          ((0.70, 0.05), (0.85, 0.20))],
    'O': [((0.28, 0.95), (0.72, 0.95)), ((0.72, 0.95), (0.88, 0.78)), ((0.88, 0.78), (0.88, 0.22)),
          ((0.88, 0.22), (0.72, 0.05)), ((0.72, 0.05), (0.28, 0.05)), ((0.28, 0.05), (0.12, 0.22)),
          ((0.12, 0.22), (0.12, 0.78)), ((0.12, 0.78), (0.28, 0.95))],
    'R': [((0.15, 0.05), (0.15, 0.95)), ((0.15, 0.95), (0.72, 0.95)), ((0.72, 0.95), (0.86, 0.80)),
          ((0.86, 0.80), (0.86, 0.62)), ((0.86, 0.62), (0.70, 0.50)), ((0.70, 0.50), (0.15, 0.50)),
          ((0.52, 0.50), (0.88, 0.05))],
    'S': [((0.84, 0.82), (0.70, 0.95)), ((0.70, 0.95), (0.26, 0.95)), ((0.26, 0.95), (0.14, 0.80)),
          ((0.14, 0.80), (0.16, 0.62)), ((0.16, 0.62), (0.30, 0.52)), ((0.30, 0.52), (0.72, 0.48)),
          ((0.72, 0.48), (0.86, 0.36)), ((0.86, 0.36), (0.86, 0.18)), ((0.86, 0.18), (0.72, 0.05)),
          ((0.72, 0.05), (0.26, 0.05)), ((0.26, 0.05), (0.12, 0.18))],
    'A': [((0.12, 0.05), (0.50, 0.95)), ((0.50, 0.95), (0.88, 0.05)), ((0.24, 0.36), (0.76, 0.36))],
    'F': [((0.15, 0.05), (0.15, 0.95)), ((0.15, 0.95), (0.88, 0.95)), ((0.15, 0.52), (0.74, 0.52))],
    '1': [((0.28, 0.78), (0.55, 0.95)), ((0.55, 0.95), (0.55, 0.05)), ((0.22, 0.05), (0.86, 0.05))],
    'Z': [((0.12, 0.95), (0.88, 0.95)), ((0.88, 0.95), (0.12, 0.05)), ((0.12, 0.05), (0.88, 0.05))],
    'E': [((0.15, 0.05), (0.15, 0.95)), ((0.15, 0.95), (0.86, 0.95)),
          ((0.15, 0.50), (0.74, 0.50)), ((0.15, 0.05), (0.86, 0.05))],
    'I': [((0.50, 0.05), (0.50, 0.95)), ((0.26, 0.95), (0.74, 0.95)), ((0.26, 0.05), (0.74, 0.05))],
    'L': [((0.16, 0.95), (0.16, 0.05)), ((0.16, 0.05), (0.86, 0.05))],
    '0': [((0.28, 0.95), (0.72, 0.95)), ((0.72, 0.95), (0.86, 0.76)), ((0.86, 0.76), (0.86, 0.24)),
          ((0.86, 0.24), (0.72, 0.05)), ((0.72, 0.05), (0.28, 0.05)), ((0.28, 0.05), (0.14, 0.24)),
          ((0.14, 0.24), (0.14, 0.76)), ((0.14, 0.76), (0.28, 0.95))],
    '3': [((0.16, 0.95), (0.76, 0.95)), ((0.76, 0.95), (0.86, 0.76)), ((0.86, 0.76), (0.72, 0.52)),
          ((0.72, 0.52), (0.34, 0.52)), ((0.72, 0.52), (0.86, 0.28)), ((0.86, 0.28), (0.74, 0.05)),
          ((0.74, 0.05), (0.16, 0.05))],
    '5': [((0.84, 0.95), (0.16, 0.95)), ((0.16, 0.95), (0.16, 0.54)), ((0.16, 0.54), (0.72, 0.54)),
          ((0.72, 0.54), (0.86, 0.36)), ((0.86, 0.36), (0.86, 0.20)), ((0.86, 0.20), (0.72, 0.05)),
          ((0.72, 0.05), (0.16, 0.05))],
    '7': [((0.14, 0.95), (0.86, 0.95)), ((0.86, 0.95), (0.38, 0.05))],
    '2': [((0.16, 0.80), (0.32, 0.95)), ((0.32, 0.95), (0.74, 0.95)), ((0.74, 0.95), (0.86, 0.76)),
          ((0.86, 0.76), (0.14, 0.05)), ((0.14, 0.05), (0.88, 0.05))],
    '8': [((0.28, 0.95), (0.72, 0.95)), ((0.72, 0.95), (0.84, 0.76)), ((0.84, 0.76), (0.70, 0.52)),
          ((0.70, 0.52), (0.30, 0.52)), ((0.30, 0.52), (0.16, 0.76)), ((0.16, 0.76), (0.28, 0.95)),
          ((0.30, 0.52), (0.14, 0.24)), ((0.14, 0.24), (0.28, 0.05)), ((0.28, 0.05), (0.72, 0.05)),
          ((0.72, 0.05), (0.86, 0.24)), ((0.86, 0.24), (0.70, 0.52))],
    '-': [((0.20, 0.50), (0.80, 0.50))],
    '/': [((0.20, 0.05), (0.80, 0.95))],
    ' ': [],
}


def _draw_sdf_text_strip(text, width=1024, height=140, stroke_r=0.095, italic=0.22):
    yy, xx = np.mgrid[0:height, 0:width].astype(np.float32)
    u = xx / float(width)
    v = yy / float(height)
    n = len(text)
    margin_x = 0.05
    margin_y = 0.16
    cell_w = (1.0 - 2.0 * margin_x) / max(n, 1)
    cell_h = 1.0 - 2.0 * margin_y
    min_d = np.full((height, width), 10.0, dtype=np.float32)

    for idx, ch in enumerate(text.upper()):
        segs = _VECTOR_GLYPHS.get(ch, [])
        if not segs:
            continue
        x0 = margin_x + idx * cell_w
        gy = (v - margin_y) / cell_h
        gx = (u - x0) / (cell_w * 0.80) - italic * (gy - 0.5)
        for (ax, ay), (bx, by) in segs:
            d = _sdf_segment(gx, gy, ax, ay, bx, by)
            min_d = np.minimum(min_d, d)

    return np.clip((stroke_r - min_d) / 0.025 + 0.5, 0.0, 1.0)


def _polar_warp_strip(theta, r, strip_alpha, center_ang, ang_span, r_min, r_max):
    sh, sw = strip_alpha.shape
    da = np.arctan2(np.sin(theta - center_ang), np.cos(theta - center_ang))
    tx = (da / ang_span + 0.5) * (sw - 1)
    ty = ((r - r_min) / (r_max - r_min)) * (sh - 1)
    valid = (tx >= 0) & (tx < sw - 1) & (ty >= 0) & (ty < sh - 1)
    out = np.zeros_like(r, dtype=np.float32)
    vx = tx[valid]; vy = ty[valid]
    x0 = vx.astype(np.int32); y0 = vy.astype(np.int32)
    fx = vx - x0; fy = vy - y0
    s00 = strip_alpha[y0, x0]
    s10 = strip_alpha[y0, x0 + 1]
    s01 = strip_alpha[y0 + 1, x0]
    s11 = strip_alpha[y0 + 1, x0 + 1]
    out[valid] = (s00 * (1 - fx) + s10 * fx) * (1 - fy) + (s01 * (1 - fx) + s11 * fx) * fy
    return out


def _build_tire_sidewall_textures(size=2048):
    """
    Generate dual 2048x2048 Pirelli-inspired F1 18-inch tire sidewall maps:
    1. Color+Alpha map: Sleek razor-sharp tapered racing-yellow compound arcs (#FFBA00),
       crisp italicized "P ZERO" + "CORSA F1" lettering, and subtle dark-grey embossed spec markings.
    2. Sidewall Height/Bump map: Molded concentric sidewall bead ribs, radial micro-fluting near rim,
       raised vulcanized letter embossing, and FIA tire barcode indentation!
    """
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    u = (xx + 0.5) / size - 0.5
    v = (yy + 0.5) / size - 0.5
    r = np.sqrt(u * u + v * v)
    theta = np.arctan2(v, u)
    px_w = 1.6 / size

    # --- 1. Sleek Tapered Yellow Pirelli-Style Compound Arcs (Left & Right, flanking top PIRELLI & bottom P ZERO!) ---
    ang_mod = np.mod(theta + 0.5 * np.pi, np.pi)
    d_ang = np.abs(ang_mod - 0.5 * np.pi) - 0.252 * np.pi
    d_ang_slant = d_ang + (r - 0.402) * 1.35
    d_r_main = np.abs(r - 0.402) - 0.0112
    d_r_thin = np.abs(r - 0.422) - 0.0028
    arc_main = np.clip(0.5 - np.maximum(d_ang_slant * 0.45, d_r_main) / px_w, 0.0, 1.0)
    arc_thin = np.clip(0.5 - np.maximum(d_ang_slant * 0.45, d_r_thin) / px_w, 0.0, 1.0)
    arc_alpha = np.maximum(arc_main, arc_thin)

    # --- 2. Crisp Bold Racing Typography ("PIRELLI" at top 12 o'clock, "P ZERO" at bottom 6 o'clock) ---
    strip_pirelli = _draw_sdf_text_strip("PIRELLI", width=1024, height=160, stroke_r=0.118, italic=0.22)
    strip_pzero = _draw_sdf_text_strip("P ZERO", width=1024, height=160, stroke_r=0.122, italic=0.24)
    strip_spec = _draw_sdf_text_strip("305/720-18", width=1024, height=120, stroke_r=0.092, italic=0.12)

    txt_top = _polar_warp_strip(theta, r, strip_pirelli, 0.5 * np.pi, 0.48, 0.376, 0.432)
    txt_bot = _polar_warp_strip(theta, r, strip_pzero, -0.5 * np.pi, 0.45, 0.376, 0.432)
    txt_spec_1 = _polar_warp_strip(theta, r, strip_spec, 0.0, 0.34, 0.346, 0.368)
    txt_spec_2 = _polar_warp_strip(theta, r, strip_spec, np.pi, 0.34, 0.346, 0.368)
    txt_spec = np.maximum(txt_spec_1, txt_spec_2)

    # --- 2b. Authentic FIA White/Black RFID Tire Barcode Sticker Patch on Sidewall! ---
    bc_theta = -0.22 * np.pi
    d_bc_a = np.arctan2(np.sin(theta - bc_theta), np.cos(theta - bc_theta))
    in_bc = (np.abs(d_bc_a) < 0.085) & (np.abs(r - 0.356) < 0.0115)
    bar_u = (d_bc_a / 0.085 + 1.0) * 14.0
    bar_pat = (np.sin(bar_u * 3.14159) > 0.08) & (np.abs(d_bc_a) < 0.072) & (np.abs(r - 0.356) < 0.0085)
    bc_white = in_bc.astype(np.float32) * (1.0 - 0.88 * bar_pat.astype(np.float32))
    bc_alpha = in_bc.astype(np.float32)

    # Iconic bright saturated Pirelli Medium Yellow (#FFCC00 calibrated for AgX punch!)
    yellow_mask = np.clip(np.maximum(arc_alpha, np.maximum(txt_top, txt_bot)), 0.0, 1.0)
    col_arr = np.zeros((size, size, 4), dtype=np.float32)
    base_r = 0.99 * yellow_mask + 0.13 * txt_spec * (1.0 - yellow_mask)
    base_g = 0.72 * yellow_mask + 0.13 * txt_spec * (1.0 - yellow_mask)
    base_b = 0.00 * yellow_mask + 0.13 * txt_spec * (1.0 - yellow_mask)
    col_arr[:, :, 0] = base_r * (1.0 - bc_alpha) + 0.84 * bc_white * bc_alpha
    col_arr[:, :, 1] = base_g * (1.0 - bc_alpha) + 0.84 * bc_white * bc_alpha
    col_arr[:, :, 2] = base_b * (1.0 - bc_alpha) + 0.82 * bc_white * bc_alpha
    col_arr[:, :, 3] = np.clip(yellow_mask + 0.32 * txt_spec + bc_alpha, 0.0, 1.0)

    # --- 3. Molded Rubber Sidewall Relief / Bump Height Map ---
    bump = np.full((size, size), 0.5, dtype=np.float32)
    for ring_r, rw, amp in [(0.332, 0.003, 0.24), (0.343, 0.002, 0.15),
                            (0.446, 0.0025, 0.18), (0.460, 0.003, 0.14)]:
        bump += amp * np.exp(-((r - ring_r) / rw) ** 2)
    radial_rib = np.sin(theta * 180.0) * 0.5 + 0.5
    rib_band = np.clip(1.0 - np.abs(r - 0.354) / 0.018, 0.0, 1.0)
    bump += 0.075 * radial_rib * rib_band
    # Outer molded shoulder buttress blocks (48 subtle sculpted sidewall shoulder notches!)
    sh_notch = (np.sin(theta * 48.0) > 0.15).astype(np.float32) * np.clip(1.0 - np.abs(r - 0.468) / 0.014, 0.0, 1.0)
    bump += 0.08 * sh_notch
    bump += 0.16 * yellow_mask + 0.10 * txt_spec
    seg_seam = np.exp(-((np.abs(np.sin(theta * 6.0))) / 0.012) ** 2) * ((r > 0.32) & (r < 0.48))
    bump += 0.05 * seg_seam

    bump_arr = np.zeros((size, size, 4), dtype=np.float32)
    b_clamped = np.clip(bump, 0.0, 1.0)
    bump_arr[:, :, 0] = b_clamped
    bump_arr[:, :, 1] = b_clamped
    bump_arr[:, :, 2] = b_clamped
    bump_arr[:, :, 3] = 1.0

    img_col = _create_packed_image("Tex_Tire_Sidewall", col_arr, colorspace='sRGB')
    img_bump = _create_packed_image("Tex_Tire_Sidewall_Bump", bump_arr, colorspace='Non-Color')
    return img_col, img_bump


def _build_telemetry_display_image(w=1024, h=512):
    arr = np.zeros((h, w, 4), dtype=np.float32)
    arr[:, :] = [0.010, 0.012, 0.016, 1.0]
    for i in range(15):
        cx = int(75 + i * 62)
        cy = h - 42
        col = [0.05, 0.95, 0.18, 1.0] if i < 5 else ([1.0, 0.08, 0.04, 1.0] if i < 10 else [0.08, 0.45, 1.0, 1.0])
        yy, xx = np.ogrid[0:h, 0:w]
        arr[(xx - cx) ** 2 + (yy - cy) ** 2 <= 16 ** 2] = col

    arr[h - 82:h - 77, 25:w - 25] = [0.85, 0.05, 0.05, 1.0]
    arr[96:101, 25:w - 25] = [0.22, 0.25, 0.30, 1.0]
    arr[102:h - 84, 320:324] = [0.20, 0.22, 0.26, 1.0]
    arr[102:h - 84, 700:704] = [0.20, 0.22, 0.26, 1.0]

    white = [0.96, 0.97, 0.98, 1.0]
    yellow = [1.0, 0.84, 0.05, 1.0]
    red = [1.0, 0.12, 0.08, 1.0]
    green = [0.10, 0.92, 0.35, 1.0]
    gray = [0.55, 0.60, 0.66, 1.0]

    _draw_text_rect(arr, "GEAR", 455, 365, 4.5, 4.0, gray)
    _draw_text_rect(arr, "1", 460, 175, 22.0, 24.0, yellow)
    _draw_text_rect(arr, "RPM  11450", 365, 120, 4.8, 4.5, white)
    _draw_text_rect(arr, "KMH", 45, 365, 4.5, 4.0, gray)
    _draw_text_rect(arr, "000", 45, 275, 11.0, 10.5, white)
    _draw_text_rect(arr, "DELTA", 45, 220, 4.2, 3.8, gray)
    _draw_text_rect(arr, "-0.14", 45, 155, 7.5, 7.0, green)
    _draw_text_rect(arr, "OIL 98C", 45, 112, 4.2, 4.0, white)
    _draw_text_rect(arr, "ERS", 730, 365, 4.5, 4.0, gray)
    _draw_text_rect(arr, "100%", 730, 285, 9.5, 9.0, green)
    arr[248:272, 730:975] = [0.12, 0.15, 0.18, 1.0]
    arr[251:269, 734:971] = [0.10, 0.92, 0.35, 1.0]
    _draw_text_rect(arr, "STRAT  RACE", 726, 185, 4.0, 4.2, red)
    _draw_text_rect(arr, "FL 92  FR 94", 726, 142, 3.6, 3.6, yellow)
    _draw_text_rect(arr, "RL 96  RR 95", 726, 108, 3.6, 3.6, yellow)
    arr[20:42, 40:105] = [0.0, 0.58, 0.25, 1.0]
    arr[20:42, 105:170] = [0.96, 0.96, 0.96, 1.0]
    arr[20:42, 170:235] = [0.88, 0.04, 0.05, 1.0]
    _draw_text_rect(arr, "PU  READY   •   HYBRID  ACTIVE", 265, 28, 4.2, 4.2, white)
    return _create_packed_image("Tex_F1_Telemetry_OLED", arr, colorspace='sRGB')


def _build_monitor_screen_image(w=1024, h=576):
    arr = np.zeros((h, w, 4), dtype=np.float32)
    arr[:, :] = [0.012, 0.016, 0.022, 1.0]
    arr[::32, :] = [0.03, 0.045, 0.065, 1.0]
    arr[:, ::32] = [0.03, 0.045, 0.065, 1.0]
    arr[h - 52:h, :] = [0.07, 0.015, 0.015, 1.0]
    arr[h - 54:h - 51, :] = [0.78, 0.03, 0.03, 1.0]
    _draw_text_rect(arr, "MARANELLO  AERO  CFD  -  SF25  GROUND  EFFECT", 24, h - 38, 2.7, 3.0, [0.92, 0.93, 0.95, 1.0])
    xs = np.arange(80, 680)
    for amp, phase, col in [
        (38, 0.0, [0.92, 0.14, 0.08, 1.0]),
        (55, 0.4, [0.98, 0.74, 0.08, 1.0]),
        (72, 0.8, [0.14, 0.78, 0.40, 1.0]),
        (92, 1.1, [0.18, 0.52, 0.90, 1.0]),
    ]:
        t = (xs - 80) / 600.0
        ys = (180 + amp * np.exp(-((t - 0.52) / 0.22) ** 2) + 22 * np.sin(t * 9.0 + phase)).astype(np.int32)
        for dy in range(-2, 3):
            arr[np.clip(ys + dy, 0, h - 1), xs] = col
    arr[30:h - 70, 710:714] = [0.18, 0.22, 0.28, 1.0]
    _draw_text_rect(arr, "DOWNFORCE  19.2 KN", 735, 430, 2.4, 2.8, [0.90, 0.91, 0.94, 1.0])
    _draw_text_rect(arr, "DRAG  COEFF  0.69", 735, 385, 2.4, 2.8, [1.0, 0.78, 0.10, 1.0])
    _draw_text_rect(arr, "V6  HYBRID  1000 HP", 735, 340, 2.4, 2.8, [0.92, 0.12, 0.08, 1.0])
    _draw_text_rect(arr, "CHASSIS  MASS  798 KG", 735, 295, 2.4, 2.8, [0.18, 0.85, 0.42, 1.0])
    for i in range(10):
        bh = int(40 + 110 * (0.4 + 0.6 * math.sin(i * 0.7 + 0.5) ** 2))
        bx = 735 + i * 26
        arr[65:65 + bh, bx:bx + 18] = [0.82, 0.06, 0.06, 1.0] if i > 6 else [0.20, 0.58, 0.85, 1.0]
    return _create_packed_image("Tex_Factory_Monitor", arr, colorspace='sRGB')


# ==============================================================================
# 1. DEEP LIQUID FERRARI ROSSO CORSA AUTOMOTIVE LACQUER (AGX CALIBRATED!)
# ==============================================================================

def create_ferrari_red_paint(name="Mat_Ferrari_Rosso_Corsa", satin_matte=True):
    """
    Authentic modern Ferrari SF-24 / SF-25 Satin-Matte Deep Crimson Formula 1 Lacquer!
    Matches real Scuderia Ferrari matte-satin racing paint:
    - Deep velvety crimson-oxblood pigment (B > G so AgX NEVER shifts orange/salmon!)
    - Silky satin-matte clearcoat roll-off (NO harsh glossy plastic white hotspots!)
    - Ultra-fine automotive metallic-mica depth & delicate micro-orange-peel!
    """
    mat, nt, bsdf, _ = _new_material(name)
    _, mp = _add_tex_coord_mapping(nt, (-1350, 0), scale=(1.0, 1.0, 1.0))

    # Grazing angle depth via Layer Weight Facing (deepens into rich Maranello oxblood along silhouettes!)
    lw = nt.nodes.new('ShaderNodeLayerWeight'); lw.location = (-700, 320)
    lw.inputs['Blend'].default_value = 0.38

    mix_col = nt.nodes.new('ShaderNodeMix'); mix_col.data_type = 'RGBA'; mix_col.location = (-320, 280)
    # Official Ferrari SF-24 / SF-25 deep crimson satin-matte linear RGB
    mix_col.inputs['A'].default_value = (0.255, 0.0011, 0.0019, 1.0)  # Deep pure Ferrari Scuderia crimson
    mix_col.inputs['B'].default_value = (0.022, 0.0002, 0.0005, 1.0)  # Rich velvety oxblood-crimson shadow
    nt.links.new(lw.outputs['Facing'], mix_col.inputs['Factor'])

    # Ultra-fine automotive mica-pearl micro-roughness (creates silky satin-matte gradient!)
    flake_noise = nt.nodes.new('ShaderNodeTexNoise'); flake_noise.location = (-860, 60)
    flake_noise.inputs['Scale'].default_value = 3800.0
    flake_noise.inputs['Detail'].default_value = 2.0
    nt.links.new(mp.outputs['Vector'], flake_noise.inputs['Vector'])

    flake_map = nt.nodes.new('ShaderNodeMapRange'); flake_map.location = (-520, 60)
    flake_map.inputs['From Min'].default_value = 0.25
    flake_map.inputs['From Max'].default_value = 0.75
    flake_map.inputs['To Min'].default_value = 0.245 if satin_matte else 0.12
    flake_map.inputs['To Max'].default_value = 0.305 if satin_matte else 0.16
    nt.links.new(flake_noise.outputs['Fac'], flake_map.inputs['Value'])

    # Ultra-subtle satin lacquer surface micro-texture
    peel_noise = nt.nodes.new('ShaderNodeTexNoise'); peel_noise.location = (-860, -240)
    peel_noise.inputs['Scale'].default_value = 520.0
    peel_noise.inputs['Detail'].default_value = 3.0
    peel_noise.inputs['Roughness'].default_value = 0.48
    nt.links.new(mp.outputs['Vector'], peel_noise.inputs['Vector'])

    coat_bump = nt.nodes.new('ShaderNodeBump'); coat_bump.location = (-320, -240)
    coat_bump.inputs['Strength'].default_value = 0.007
    coat_bump.inputs['Distance'].default_value = 0.00022
    nt.links.new(peel_noise.outputs['Fac'], coat_bump.inputs['Height'])

    coat_r_noise = nt.nodes.new('ShaderNodeTexNoise'); coat_r_noise.location = (-860, -480)
    coat_r_noise.inputs['Scale'].default_value = 18.0
    coat_r_noise.inputs['Detail'].default_value = 4.0
    nt.links.new(mp.outputs['Vector'], coat_r_noise.inputs['Vector'])

    coat_rmap = nt.nodes.new('ShaderNodeMapRange'); coat_rmap.location = (-520, -480)
    coat_rmap.inputs['From Min'].default_value = 0.25
    coat_rmap.inputs['From Max'].default_value = 0.75
    coat_rmap.inputs['To Min'].default_value = 0.185 if satin_matte else 0.055
    coat_rmap.inputs['To Max'].default_value = 0.245 if satin_matte else 0.085
    nt.links.new(coat_r_noise.outputs['Fac'], coat_rmap.inputs['Value'])

    nt.links.new(mix_col.outputs['Result'], bsdf.inputs['Base Color'])
    bsdf.inputs['Metallic'].default_value = 0.15 if satin_matte else 0.08
    nt.links.new(flake_map.outputs['Result'], bsdf.inputs['Roughness'])
    bsdf.inputs['IOR'].default_value = 1.50
    bsdf.inputs['Specular IOR Level'].default_value = 0.42

    bsdf.inputs['Coat Weight'].default_value = 0.18 if satin_matte else 0.65
    bsdf.inputs['Coat IOR'].default_value = 1.48
    if 'Coat Tint' in bsdf.inputs:
        bsdf.inputs['Coat Tint'].default_value = (1.0, 0.64, 0.66, 1.0)
    nt.links.new(coat_rmap.outputs['Result'], bsdf.inputs['Coat Roughness'])
    nt.links.new(coat_bump.outputs['Normal'], bsdf.inputs['Coat Normal'])
    return mat


def create_livery_accent_material(name, hex_color, roughness=0.09, coat=0.95):
    mat, nt, bsdf, _ = _new_material(name)
    bsdf.inputs['Base Color'].default_value = hex_to_linear(hex_color)
    bsdf.inputs['Metallic'].default_value = 0.04
    bsdf.inputs['Roughness'].default_value = roughness
    bsdf.inputs['Coat Weight'].default_value = coat
    bsdf.inputs['Coat Roughness'].default_value = 0.035
    bsdf.inputs['Coat IOR'].default_value = 1.52
    return mat


# ==============================================================================
# 2. MACRO-GRADE 2x2 DIAGONAL TWILL CARBON FIBER
# ==============================================================================

def create_carbon_fiber_material(name="Mat_Carbon_Fiber_Gloss", gloss=True, weave_scale=520.0, stealth=False):
    """True 2D discrete 2x2 diagonal twill herringbone carbon fiber with fine ~2mm tows."""
    mat, nt, bsdf, _ = _new_material(name)
    _, mp = _add_tex_coord_mapping(nt, (-1800, 0), scale=(weave_scale, weave_scale, weave_scale))
    mp.inputs['Rotation'].default_value = (0.0, 0.0, math.radians(45.0))

    sep = nt.nodes.new('ShaderNodeSeparateXYZ'); sep.location = (-1380, 0)
    nt.links.new(mp.outputs['Vector'], sep.inputs['Vector'])

    mz = nt.nodes.new('ShaderNodeMath'); mz.operation = 'MULTIPLY'; mz.inputs[1].default_value = 0.65
    mz.location = (-1180, -140); nt.links.new(sep.outputs['Z'], mz.inputs[0])

    u_add = nt.nodes.new('ShaderNodeMath'); u_add.operation = 'ADD'; u_add.location = (-980, 140)
    nt.links.new(sep.outputs['X'], u_add.inputs[0]); nt.links.new(mz.outputs['Value'], u_add.inputs[1])

    v_sub = nt.nodes.new('ShaderNodeMath'); v_sub.operation = 'SUBTRACT'; v_sub.location = (-980, -40)
    nt.links.new(sep.outputs['Y'], v_sub.inputs[0]); nt.links.new(mz.outputs['Value'], v_sub.inputs[1])

    fl_u = nt.nodes.new('ShaderNodeMath'); fl_u.operation = 'FLOOR'; fl_u.location = (-780, 180)
    nt.links.new(u_add.outputs['Value'], fl_u.inputs[0])
    fl_v = nt.nodes.new('ShaderNodeMath'); fl_v.operation = 'FLOOR'; fl_v.location = (-780, 20)
    nt.links.new(v_sub.outputs['Value'], fl_v.inputs[0])

    sum_fl = nt.nodes.new('ShaderNodeMath'); sum_fl.operation = 'ADD'; sum_fl.location = (-600, 100)
    nt.links.new(fl_u.outputs['Value'], sum_fl.inputs[0]); nt.links.new(fl_v.outputs['Value'], sum_fl.inputs[1])

    mod4 = nt.nodes.new('ShaderNodeMath'); mod4.operation = 'FLOORED_MODULO'; mod4.inputs[1].default_value = 4.0
    mod4.location = (-420, 100); nt.links.new(sum_fl.outputs['Value'], mod4.inputs[0])

    is_warp = nt.nodes.new('ShaderNodeMath'); is_warp.operation = 'LESS_THAN'; is_warp.inputs[1].default_value = 2.0
    is_warp.location = (-240, 100); nt.links.new(mod4.outputs['Value'], is_warp.inputs[0])

    fr_u = nt.nodes.new('ShaderNodeMath'); fr_u.operation = 'FRACT'; fr_u.location = (-780, -180)
    nt.links.new(u_add.outputs['Value'], fr_u.inputs[0])
    fr_v = nt.nodes.new('ShaderNodeMath'); fr_v.operation = 'FRACT'; fr_v.location = (-780, -340)
    nt.links.new(v_sub.outputs['Value'], fr_v.inputs[0])

    pi_u = nt.nodes.new('ShaderNodeMath'); pi_u.operation = 'MULTIPLY'; pi_u.inputs[1].default_value = math.pi
    pi_u.location = (-600, -180); nt.links.new(fr_u.outputs['Value'], pi_u.inputs[0])
    arch_u = nt.nodes.new('ShaderNodeMath'); arch_u.operation = 'SINE'; arch_u.location = (-420, -180)
    nt.links.new(pi_u.outputs['Value'], arch_u.inputs[0])

    pi_v = nt.nodes.new('ShaderNodeMath'); pi_v.operation = 'MULTIPLY'; pi_v.inputs[1].default_value = math.pi
    pi_v.location = (-600, -340); nt.links.new(fr_v.outputs['Value'], pi_v.inputs[0])
    arch_v = nt.nodes.new('ShaderNodeMath'); arch_v.operation = 'SINE'; arch_v.location = (-420, -340)
    nt.links.new(pi_v.outputs['Value'], arch_v.inputs[0])

    mix_arch = nt.nodes.new('ShaderNodeMix'); mix_arch.data_type = 'FLOAT'; mix_arch.location = (-180, -240)
    nt.links.new(is_warp.outputs['Value'], mix_arch.inputs['Factor'])
    nt.links.new(arch_u.outputs['Value'], mix_arch.inputs['A'])
    nt.links.new(arch_v.outputs['Value'], mix_arch.inputs['B'])

    # Jet-black raw autoclave F1 carbon fiber (dielectric resin — NEVER bright metallic silver!)
    col_mix = nt.nodes.new('ShaderNodeMix'); col_mix.data_type = 'RGBA'; col_mix.location = (-40, 260)
    if stealth:
        col_mix.inputs['A'].default_value = (0.0022, 0.0024, 0.0027, 1.0)
        col_mix.inputs['B'].default_value = (0.0068, 0.0072, 0.0080, 1.0)
    else:
        col_mix.inputs['A'].default_value = (0.0030, 0.0032, 0.0036, 1.0)
        col_mix.inputs['B'].default_value = (0.0110, 0.0118, 0.0132, 1.0)
    nt.links.new(is_warp.outputs['Value'], col_mix.inputs['Factor'])

    crev_map = nt.nodes.new('ShaderNodeMapRange'); crev_map.location = (-40, 40)
    crev_map.inputs['To Min'].default_value = 0.45
    crev_map.inputs['To Max'].default_value = 1.08
    nt.links.new(mix_arch.outputs['Result'], crev_map.inputs['Value'])

    final_col = nt.nodes.new('ShaderNodeMix'); final_col.data_type = 'RGBA'; final_col.blend_type = 'MULTIPLY'
    final_col.inputs['Factor'].default_value = 1.0; final_col.location = (120, 200)
    nt.links.new(col_mix.outputs['Result'], final_col.inputs['A'])
    nt.links.new(crev_map.outputs['Result'], final_col.inputs['B'])

    rough_map = nt.nodes.new('ShaderNodeMapRange'); rough_map.location = (-40, -180)
    if stealth:
        rough_map.inputs['To Min'].default_value = 0.40
        rough_map.inputs['To Max'].default_value = 0.52
    else:
        rough_map.inputs['To Min'].default_value = 0.14 if gloss else 0.36
        rough_map.inputs['To Max'].default_value = 0.25 if gloss else 0.50
    nt.links.new(is_warp.outputs['Value'], rough_map.inputs['Value'])

    bump = nt.nodes.new('ShaderNodeBump'); bump.location = (60, -280)
    bump.inputs['Strength'].default_value = 0.10 if gloss else (0.14 if stealth else 0.16)
    bump.inputs['Distance'].default_value = 0.00022
    nt.links.new(mix_arch.outputs['Result'], bump.inputs['Height'])

    nt.links.new(final_col.outputs['Result'], bsdf.inputs['Base Color'])
    bsdf.inputs['Metallic'].default_value = 0.04 if gloss else 0.0
    nt.links.new(rough_map.outputs['Result'], bsdf.inputs['Roughness'])
    bsdf.inputs['Specular IOR Level'].default_value = 0.36 if gloss else (0.18 if stealth else 0.24)
    bsdf.inputs['Anisotropic'].default_value = 0.22 if gloss else 0.10
    nt.links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    bsdf.inputs['Coat Weight'].default_value = 0.85 if gloss else (0.04 if stealth else 0.10)
    bsdf.inputs['Coat Roughness'].default_value = 0.05 if gloss else 0.28
    bsdf.inputs['Coat IOR'].default_value = 1.52
    return mat


# ==============================================================================
# 3. HYPER-REALISTIC PIRELLI-SPEC F1 RACING TIRE RUBBER SHADER
# ==============================================================================

def create_racing_tire_material(name="Mat_Racing_Tire"):
    """
    Ultra-photorealistic 18-inch F1 slick racing tire shader:
    - Deep rich jet-black vulcanized rubber (NOT washed-out grey plastic!)
    - Dual-zone roughness & texture: satin cured sidewall vs micro-scrubbed tread contact patch
    - Circumferential rubber belt striations + subtle center mold parting seam along Y=0
    - High-frequency micro-rubber pebble grain + molded sidewall ribs & raised yellow paint relief!
    """
    mat, nt, bsdf, _ = _new_material(name)
    img_col, img_bump = _build_tire_sidewall_textures(2048)

    tc = nt.nodes.new('ShaderNodeTexCoord'); tc.location = (-1700, 100)

    # 1. Sidewall Yellow Racing Graphics + Embossed Relief (UV mapped on sidewalls; alpha=0 on tread!)
    tex_col = nt.nodes.new('ShaderNodeTexImage'); tex_col.image = img_col; tex_col.extension = 'CLIP'
    tex_col.location = (-1180, 420)
    nt.links.new(tc.outputs['UV'], tex_col.inputs['Vector'])

    tex_sw_bump = nt.nodes.new('ShaderNodeTexImage'); tex_sw_bump.image = img_bump; tex_sw_bump.extension = 'CLIP'
    tex_sw_bump.location = (-1180, -480)
    nt.links.new(tc.outputs['UV'], tex_sw_bump.inputs['Vector'])

    # 2. Separate Object XYZ to distinguish Tread Contact Zone (high radius R_xz > 0.335) vs Sidewall!
    sep = nt.nodes.new('ShaderNodeSeparateXYZ'); sep.location = (-1420, 40)
    nt.links.new(tc.outputs['Object'], sep.inputs['Vector'])

    comb_xz = nt.nodes.new('ShaderNodeCombineXYZ'); comb_xz.location = (-1200, 100)
    nt.links.new(sep.outputs['X'], comb_xz.inputs['X'])
    nt.links.new(sep.outputs['Z'], comb_xz.inputs['Y'])

    rad_len = nt.nodes.new('ShaderNodeVectorMath'); rad_len.operation = 'LENGTH'; rad_len.location = (-980, 120)
    nt.links.new(comb_xz.outputs['Vector'], rad_len.inputs[0])

    # Tread mask: 0 on sidewall (r < 0.332), 1 on contact crown (r > 0.350)!
    tread_mask = nt.nodes.new('ShaderNodeMapRange'); tread_mask.location = (-760, 140)
    tread_mask.inputs['From Min'].default_value = 0.330
    tread_mask.inputs['From Max'].default_value = 0.352
    tread_mask.inputs['To Min'].default_value = 0.0
    tread_mask.inputs['To Max'].default_value = 1.0
    nt.links.new(rad_len.outputs['Value'], tread_mask.inputs['Value'])

    # 3. Broad Circumferential Factory Mold-Release & Scrubbed Slick Tread Sheen Bands!
    # Visible at BOTH macro AND wide studio hero distance (eliminates smooth matte grey clay look!)
    mp_tread = nt.nodes.new('ShaderNodeMapping'); mp_tread.location = (-1200, -140)
    mp_tread.inputs['Scale'].default_value = (4.5, 115.0, 4.5)  # Broad circumferential scrubbed rubber lanes!
    nt.links.new(tc.outputs['Object'], mp_tread.inputs['Vector'])

    n_scrub = nt.nodes.new('ShaderNodeTexNoise'); n_scrub.location = (-960, -140)
    n_scrub.inputs['Scale'].default_value = 1.65
    n_scrub.inputs['Detail'].default_value = 10.0
    n_scrub.inputs['Roughness'].default_value = 0.65
    nt.links.new(mp_tread.outputs['Vector'], n_scrub.inputs['Vector'])

    # Fine vulcanized rubber micro-pore grain
    n_pore = nt.nodes.new('ShaderNodeTexNoise'); n_pore.location = (-960, -340)
    n_pore.inputs['Scale'].default_value = 480.0
    n_pore.inputs['Detail'].default_value = 8.0
    n_pore.inputs['Roughness'].default_value = 0.72
    nt.links.new(tc.outputs['Object'], n_pore.inputs['Vector'])

    # Subtle Center Mold Parting Seam (thin raised flash ridge along Y = 0 on tread crown!)
    abs_y = nt.nodes.new('ShaderNodeMath'); abs_y.operation = 'ABSOLUTE'; abs_y.location = (-1180, -320)
    nt.links.new(sep.outputs['Y'], abs_y.inputs[0])
    seam_mask = nt.nodes.new('ShaderNodeMapRange'); seam_mask.location = (-760, -340)
    seam_mask.inputs['From Min'].default_value = 0.000
    seam_mask.inputs['From Max'].default_value = 0.0038
    seam_mask.inputs['To Min'].default_value = 1.0
    seam_mask.inputs['To Max'].default_value = 0.0
    nt.links.new(abs_y.outputs['Value'], seam_mask.inputs['Value'])

    # Authentic Pirelli F1 Molded Tread Wear-Indicator Holes (6 recessed dimple pits around tread at |Y| = 0.055m!)
    atan_xz = nt.nodes.new('ShaderNodeMath'); atan_xz.operation = 'ARCTAN2'; atan_xz.location = (-1180, -560)
    nt.links.new(sep.outputs['Z'], atan_xz.inputs[0]); nt.links.new(sep.outputs['X'], atan_xz.inputs[1])
    ang6 = nt.nodes.new('ShaderNodeMath'); ang6.operation = 'MULTIPLY'; ang6.inputs[1].default_value = 6.0
    ang6.location = (-980, -560); nt.links.new(atan_xz.outputs['Value'], ang6.inputs[0])
    cos6 = nt.nodes.new('ShaderNodeMath'); cos6.operation = 'COSINE'; cos6.location = (-800, -560)
    nt.links.new(ang6.outputs['Value'], cos6.inputs[0])
    dimp_a = nt.nodes.new('ShaderNodeMapRange'); dimp_a.location = (-620, -560)
    dimp_a.inputs['From Min'].default_value = 0.9968; dimp_a.inputs['From Max'].default_value = 0.9993
    nt.links.new(cos6.outputs['Value'], dimp_a.inputs['Value'])

    dy_wear = nt.nodes.new('ShaderNodeMath'); dy_wear.operation = 'SUBTRACT'; dy_wear.inputs[1].default_value = 0.055
    dy_wear.location = (-980, -720); nt.links.new(abs_y.outputs['Value'], dy_wear.inputs[0])
    abs_dyw = nt.nodes.new('ShaderNodeMath'); abs_dyw.operation = 'ABSOLUTE'; abs_dyw.location = (-800, -720)
    nt.links.new(dy_wear.outputs['Value'], abs_dyw.inputs[0])
    dimp_y = nt.nodes.new('ShaderNodeMapRange'); dimp_y.location = (-620, -720)
    dimp_y.inputs['From Min'].default_value = 0.0022; dimp_y.inputs['From Max'].default_value = 0.0046
    dimp_y.inputs['To Min'].default_value = 1.0; dimp_y.inputs['To Max'].default_value = 0.0
    nt.links.new(abs_dyw.outputs['Value'], dimp_y.inputs['Value'])

    dimp_m1 = nt.nodes.new('ShaderNodeMath'); dimp_m1.operation = 'MULTIPLY'; dimp_m1.location = (-440, -640)
    nt.links.new(dimp_a.outputs['Result'], dimp_m1.inputs[0]); nt.links.new(dimp_y.outputs['Result'], dimp_m1.inputs[1])
    dimp_mask = nt.nodes.new('ShaderNodeMath'); dimp_mask.operation = 'MULTIPLY'; dimp_mask.location = (-280, -640)
    nt.links.new(dimp_m1.outputs['Value'], dimp_mask.inputs[0]); nt.links.new(tread_mask.outputs['Result'], dimp_mask.inputs[1])

    # 4. Deep Velvety Obsidian Pirelli Vulcanized Racing Rubber (stays RICH BLACK even under overhead softboxes!)
    tread_col = nt.nodes.new('ShaderNodeMix'); tread_col.data_type = 'RGBA'; tread_col.location = (-520, 80)
    tread_col.inputs['A'].default_value = (0.0014, 0.0015, 0.0017, 1.0)
    tread_col.inputs['B'].default_value = (0.0044, 0.0046, 0.0052, 1.0)
    nt.links.new(n_scrub.outputs['Fac'], tread_col.inputs['Factor'])

    rubber_col = nt.nodes.new('ShaderNodeMix'); rubber_col.data_type = 'RGBA'; rubber_col.location = (-300, 160)
    rubber_col.inputs['A'].default_value = (0.0012, 0.0013, 0.0015, 1.0)  # True deep velvety Pirelli black!
    nt.links.new(tread_mask.outputs['Result'], rubber_col.inputs['Factor'])
    nt.links.new(tread_col.outputs['Result'], rubber_col.inputs['B'])

    # Darken inside the molded tread wear-indicator dimples
    rub_dimp_col = nt.nodes.new('ShaderNodeMix'); rub_dimp_col.data_type = 'RGBA'; rub_dimp_col.location = (-160, 210)
    rub_dimp_col.inputs['B'].default_value = (0.0004, 0.0004, 0.0005, 1.0)
    nt.links.new(dimp_mask.outputs['Value'], rub_dimp_col.inputs['Factor'])
    nt.links.new(rubber_col.outputs['Result'], rub_dimp_col.inputs['A'])

    # Layer crisp racing yellow sidewall paint + FIA barcode sticker over obsidian rubber
    final_col = nt.nodes.new('ShaderNodeMix'); final_col.data_type = 'RGBA'; final_col.location = (-10, 260)
    nt.links.new(tex_col.outputs['Alpha'], final_col.inputs['Factor'])
    nt.links.new(rub_dimp_col.outputs['Result'], final_col.inputs['A'])
    nt.links.new(tex_col.outputs['Color'], final_col.inputs['B'])

    # 5. Authentic Pirelli Matte-Satin Vulcanized Rubber Specular Roll-off (NO grey-silver glare on tread!)
    tr_rough = nt.nodes.new('ShaderNodeMapRange'); tr_rough.location = (-520, -120)
    tr_rough.inputs['From Min'].default_value = 0.24
    tr_rough.inputs['From Max'].default_value = 0.76
    tr_rough.inputs['To Min'].default_value = 0.54
    tr_rough.inputs['To Max'].default_value = 0.74
    nt.links.new(n_scrub.outputs['Fac'], tr_rough.inputs['Value'])

    rub_rough = nt.nodes.new('ShaderNodeMix'); rub_rough.data_type = 'FLOAT'; rub_rough.location = (-300, -80)
    rub_rough.inputs['A'].default_value = 0.48  # Dense silky cured vulcanized sidewall!
    nt.links.new(tread_mask.outputs['Result'], rub_rough.inputs['Factor'])
    nt.links.new(tr_rough.outputs['Result'], rub_rough.inputs['B'])

    final_rough = nt.nodes.new('ShaderNodeMix'); final_rough.data_type = 'FLOAT'; final_rough.location = (-40, -60)
    nt.links.new(tex_col.outputs['Alpha'], final_rough.inputs['Factor'])
    nt.links.new(rub_rough.outputs['Result'], final_rough.inputs['A'])
    final_rough.inputs['B'].default_value = 0.36

    # 6. Multi-Layer Rubber Bump: Sidewall Mold Relief + Scrubbed Tread Striations + Micro Pores + Center Seam - Wear Dimples!
    b_tread_mix = nt.nodes.new('ShaderNodeMix'); b_tread_mix.data_type = 'FLOAT'; b_tread_mix.location = (-460, -340)
    b_tread_mix.inputs['Factor'].default_value = 0.55
    nt.links.new(n_pore.outputs['Fac'], b_tread_mix.inputs['A'])
    nt.links.new(n_scrub.outputs['Fac'], b_tread_mix.inputs['B'])

    b_zone = nt.nodes.new('ShaderNodeMix'); b_zone.data_type = 'FLOAT'; b_zone.location = (-220, -360)
    nt.links.new(tread_mask.outputs['Result'], b_zone.inputs['Factor'])
    nt.links.new(tex_sw_bump.outputs['Color'], b_zone.inputs['A'])
    nt.links.new(b_tread_mix.outputs['Result'], b_zone.inputs['B'])

    b_seam_h = nt.nodes.new('ShaderNodeMath'); b_seam_h.operation = 'ADD'; b_seam_h.location = (-60, -360)
    nt.links.new(b_zone.outputs['Result'], b_seam_h.inputs[0])
    seam_w = nt.nodes.new('ShaderNodeMath'); seam_w.operation = 'MULTIPLY'; seam_w.inputs[1].default_value = 0.22
    seam_w.location = (-220, -520); nt.links.new(seam_mask.outputs['Result'], seam_w.inputs[0])
    nt.links.new(seam_w.outputs['Value'], b_seam_h.inputs[1])

    # Carve subtle realistic 3mm wear-indicator dimples into tread bump!
    b_final_h = nt.nodes.new('ShaderNodeMath'); b_final_h.operation = 'SUBTRACT'; b_final_h.location = (60, -360)
    nt.links.new(b_seam_h.outputs['Value'], b_final_h.inputs[0])
    dimp_d = nt.nodes.new('ShaderNodeMath'); dimp_d.operation = 'MULTIPLY'; dimp_d.inputs[1].default_value = 0.24
    dimp_d.location = (-100, -560); nt.links.new(dimp_mask.outputs['Value'], dimp_d.inputs[0])
    nt.links.new(dimp_d.outputs['Value'], b_final_h.inputs[1])

    bump = nt.nodes.new('ShaderNodeBump'); bump.location = (180, -320)
    bump.inputs['Strength'].default_value = 0.34
    bump.inputs['Distance'].default_value = 0.0020
    nt.links.new(b_final_h.outputs['Value'], bump.inputs['Height'])

    nt.links.new(final_col.outputs['Result'], bsdf.inputs['Base Color'])
    bsdf.inputs['Metallic'].default_value = 0.0
    nt.links.new(final_rough.outputs['Result'], bsdf.inputs['Roughness'])
    bsdf.inputs['Specular IOR Level'].default_value = 0.24
    bsdf.inputs['Coat Weight'].default_value = 0.0
    nt.links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    return mat


# ==============================================================================
# 4. PRECISION MECHANICAL METALS & BRAKE / HEAT-SHIELD MATERIALS
# ==============================================================================

def create_metal_material(name, base_hex, roughness=0.22, rough_var=0.07,
                          aniso=0.35, bump_strength=0.04, noise_scale=(40.0, 260.0, 40.0),
                          metallic=1.0, coat=0.0):
    mat, nt, bsdf, _ = _new_material(name)
    _, mp = _add_tex_coord_mapping(nt, (-1100, 0), scale=noise_scale)
    noise = nt.nodes.new('ShaderNodeTexNoise'); noise.location = (-650, -80)
    noise.inputs['Scale'].default_value = 3.5; noise.inputs['Detail'].default_value = 8.0
    noise.inputs['Roughness'].default_value = 0.62
    nt.links.new(mp.outputs['Vector'], noise.inputs['Vector'])

    rmap = nt.nodes.new('ShaderNodeMapRange'); rmap.location = (-360, -20)
    rmap.inputs['From Min'].default_value = 0.25; rmap.inputs['From Max'].default_value = 0.75
    rmap.inputs['To Min'].default_value = max(0.02, roughness - rough_var)
    rmap.inputs['To Max'].default_value = min(0.95, roughness + rough_var)
    nt.links.new(noise.outputs['Fac'], rmap.inputs['Value'])

    col_base = hex_to_linear(base_hex)
    col_dark = (col_base[0] * 0.82, col_base[1] * 0.82, col_base[2] * 0.82, 1.0)
    cmix = nt.nodes.new('ShaderNodeMix'); cmix.data_type = 'RGBA'; cmix.location = (-360, 200)
    cmix.inputs['A'].default_value = col_dark; cmix.inputs['B'].default_value = col_base
    nt.links.new(noise.outputs['Fac'], cmix.inputs['Factor'])

    bump = nt.nodes.new('ShaderNodeBump'); bump.location = (-120, -220)
    bump.inputs['Strength'].default_value = bump_strength; bump.inputs['Distance'].default_value = 0.0004
    nt.links.new(noise.outputs['Fac'], bump.inputs['Height'])

    nt.links.new(cmix.outputs['Result'], bsdf.inputs['Base Color'])
    bsdf.inputs['Metallic'].default_value = metallic
    nt.links.new(rmap.outputs['Result'], bsdf.inputs['Roughness'])
    bsdf.inputs['Anisotropic'].default_value = aniso
    bsdf.inputs['Coat Weight'].default_value = coat
    bsdf.inputs['Coat Roughness'].default_value = 0.08
    nt.links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    return mat


def create_inconel_exhaust_material(name="Mat_Inconel_Exhaust"):
    mat, nt, bsdf, _ = _new_material(name)
    _, mp = _add_tex_coord_mapping(nt, (-1200, 0), scale=(4.5, 4.5, 4.5))
    noise = nt.nodes.new('ShaderNodeTexNoise'); noise.location = (-800, 120)
    noise.inputs['Scale'].default_value = 2.6; noise.inputs['Detail'].default_value = 6.0
    noise.inputs['Distortion'].default_value = 0.8
    nt.links.new(mp.outputs['Vector'], noise.inputs['Vector'])

    ramp = nt.nodes.new('ShaderNodeValToRGB'); ramp.location = (-460, 140)
    elems = ramp.color_ramp.elements
    elems[0].position = 0.20; elems[0].color = hex_to_linear('#8C857A')
    elems[1].position = 0.48; elems[1].color = hex_to_linear('#A88B5B')
    ramp.color_ramp.elements.new(0.68).color = hex_to_linear('#8F5C3E')
    ramp.color_ramp.elements.new(0.84).color = hex_to_linear('#5E5A78')
    nt.links.new(noise.outputs['Fac'], ramp.inputs['Fac'])

    rmap = nt.nodes.new('ShaderNodeMapRange'); rmap.location = (-460, -140)
    rmap.inputs['From Min'].default_value = 0.2; rmap.inputs['From Max'].default_value = 0.8
    rmap.inputs['To Min'].default_value = 0.22; rmap.inputs['To Max'].default_value = 0.42
    nt.links.new(noise.outputs['Fac'], rmap.inputs['Value'])

    bump = nt.nodes.new('ShaderNodeBump'); bump.location = (-160, -240)
    bump.inputs['Strength'].default_value = 0.05; bump.inputs['Distance'].default_value = 0.0005
    nt.links.new(noise.outputs['Fac'], bump.inputs['Height'])

    nt.links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])
    bsdf.inputs['Metallic'].default_value = 0.96
    nt.links.new(rmap.outputs['Result'], bsdf.inputs['Roughness'])
    bsdf.inputs['Anisotropic'].default_value = 0.3
    nt.links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    return mat


def create_carbon_brake_disc_material(name="Mat_Brake_Carbon_Disc"):
    mat, nt, bsdf, _ = _new_material(name)
    tc = nt.nodes.new('ShaderNodeTexCoord'); tc.location = (-1200, 0)
    wave = nt.nodes.new('ShaderNodeTexWave')
    wave.wave_type = 'RINGS'; wave.rings_direction = 'Y'
    wave.inputs['Scale'].default_value = 72.0; wave.inputs['Distortion'].default_value = 0.35
    wave.inputs['Detail'].default_value = 6.0; wave.location = (-600, -100)
    nt.links.new(tc.outputs['Object'], wave.inputs['Vector'])

    col_mix = nt.nodes.new('ShaderNodeMix'); col_mix.data_type = 'RGBA'; col_mix.location = (-220, 140)
    col_mix.inputs['A'].default_value = hex_to_linear('#1E2024')
    col_mix.inputs['B'].default_value = hex_to_linear('#44474E')
    nt.links.new(wave.outputs['Fac'], col_mix.inputs['Factor'])

    rmap = nt.nodes.new('ShaderNodeMapRange'); rmap.location = (-220, -60)
    rmap.inputs['To Min'].default_value = 0.22; rmap.inputs['To Max'].default_value = 0.44
    nt.links.new(wave.outputs['Fac'], rmap.inputs['Value'])

    bump = nt.nodes.new('ShaderNodeBump'); bump.location = (0, -220)
    bump.inputs['Strength'].default_value = 0.16; bump.inputs['Distance'].default_value = 0.0005
    nt.links.new(wave.outputs['Fac'], bump.inputs['Height'])

    nt.links.new(col_mix.outputs['Result'], bsdf.inputs['Base Color'])
    bsdf.inputs['Metallic'].default_value = 0.68
    nt.links.new(rmap.outputs['Result'], bsdf.inputs['Roughness'])
    bsdf.inputs['Anisotropic'].default_value = 0.65
    nt.links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    return mat


def create_gold_heat_shield_material(name="Mat_Gold_Heat_Shield"):
    """Authentic aerospace diamond-quilted & crinkled Kapton gold foil thermal barrier!"""
    mat, nt, bsdf, _ = _new_material(name)
    _, mp = _add_tex_coord_mapping(nt, (-1200, 0), scale=(32.0, 32.0, 32.0))
    vor = nt.nodes.new('ShaderNodeTexVoronoi'); vor.feature = 'F1'; vor.inputs['Scale'].default_value = 6.5
    vor.location = (-760, 80); nt.links.new(mp.outputs['Vector'], vor.inputs['Vector'])
    n_crink = nt.nodes.new('ShaderNodeTexNoise'); n_crink.inputs['Scale'].default_value = 28.0
    n_crink.inputs['Detail'].default_value = 10.0; n_crink.inputs['Roughness'].default_value = 0.72
    n_crink.location = (-760, -160); nt.links.new(mp.outputs['Vector'], n_crink.inputs['Vector'])

    h_mix = nt.nodes.new('ShaderNodeMix'); h_mix.data_type = 'FLOAT'; h_mix.location = (-440, -60)
    h_mix.inputs['Factor'].default_value = 0.55
    nt.links.new(vor.outputs['Distance'], h_mix.inputs['A'])
    nt.links.new(n_crink.outputs['Fac'], h_mix.inputs['B'])

    bump = nt.nodes.new('ShaderNodeBump'); bump.location = (-160, -140)
    bump.inputs['Strength'].default_value = 0.62; bump.inputs['Distance'].default_value = 0.0028
    nt.links.new(h_mix.outputs['Result'], bump.inputs['Height'])

    bsdf.inputs['Base Color'].default_value = hex_to_linear('#D89E28')
    bsdf.inputs['Metallic'].default_value = 1.0
    bsdf.inputs['Roughness'].default_value = 0.22
    bsdf.inputs['Anisotropic'].default_value = 0.35
    nt.links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    return mat


def create_wrinkle_red_material(name="Mat_Engine_Wrinkle_Red"):
    """Iconic Ferrari Maranello crinkle-finish matte Rosso powdercoat for V6 cylinder head cam covers!"""
    mat, nt, bsdf, _ = _new_material(name)
    _, mp = _add_tex_coord_mapping(nt, (-1200, 0), scale=(1.0, 1.0, 1.0))
    n_crink = nt.nodes.new('ShaderNodeTexNoise'); n_crink.location = (-780, -80)
    n_crink.inputs['Scale'].default_value = 1800.0
    n_crink.inputs['Detail'].default_value = 10.0
    n_crink.inputs['Roughness'].default_value = 0.78
    nt.links.new(mp.outputs['Vector'], n_crink.inputs['Vector'])

    cmix = nt.nodes.new('ShaderNodeMix'); cmix.data_type = 'RGBA'; cmix.location = (-360, 180)
    cmix.inputs['A'].default_value = (0.19, 0.0020, 0.0022, 1.0)
    cmix.inputs['B'].default_value = (0.29, 0.0035, 0.0035, 1.0)
    nt.links.new(n_crink.outputs['Fac'], cmix.inputs['Factor'])

    rmap = nt.nodes.new('ShaderNodeMapRange'); rmap.location = (-360, -40)
    rmap.inputs['To Min'].default_value = 0.44; rmap.inputs['To Max'].default_value = 0.62
    nt.links.new(n_crink.outputs['Fac'], rmap.inputs['Value'])

    bump = nt.nodes.new('ShaderNodeBump'); bump.location = (-120, -220)
    bump.inputs['Strength'].default_value = 0.55; bump.inputs['Distance'].default_value = 0.0007
    nt.links.new(n_crink.outputs['Fac'], bump.inputs['Height'])

    nt.links.new(cmix.outputs['Result'], bsdf.inputs['Base Color'])
    bsdf.inputs['Metallic'].default_value = 0.06
    nt.links.new(rmap.outputs['Result'], bsdf.inputs['Roughness'])
    bsdf.inputs['Specular IOR Level'].default_value = 0.36
    nt.links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    return mat


def create_shield_emblem_material(name="Mat_Racing_Shield_Emblem"):
    """
    Authentic Scuderia Ferrari Modena Yellow Racing Shield (1024x1024):
    - Classic Modena Yellow enamel field (#F9C800) with crisp black pinline border
    - Italian green / white / red tricolor crown bands
    - Analytically sculpted black Cavallino Rampante (Prancing Horse) silhouette
    - Crisp bold S F lettering flanking the lower shield base!
    """
    size = 1024
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    u = (xx + 0.5) / size * 2.0 - 1.0   # -1..+1
    v = (yy + 0.5) / size * 2.0 - 1.0   # -1..+1 (bottom to top)
    arr = np.zeros((size, size, 4), dtype=np.float32)
    # Classic Modena Yellow enamel field (#F9C800)
    arr[:, :] = [0.98, 0.78, 0.01, 1.0]
    # Crisp black outer pinline border
    border = (np.abs(u) > 0.89) | (v > 0.89) | (v < -0.90)
    arr[border] = [0.02, 0.02, 0.03, 1.0]
    # Italian tricolor crown across top of shield (v in 0.62..0.88)
    arr[(v > 0.79) & (v <= 0.88) & (np.abs(u) <= 0.89)] = [0.00, 0.56, 0.22, 1.0]
    arr[(v > 0.70) & (v <= 0.79) & (np.abs(u) <= 0.89)] = [0.96, 0.96, 0.95, 1.0]
    arr[(v > 0.61) & (v <= 0.70) & (np.abs(u) <= 0.89)] = [0.82, 0.04, 0.04, 1.0]
    arr[(v > 0.58) & (v <= 0.61) & (np.abs(u) <= 0.89)] = [0.02, 0.02, 0.03, 1.0]

    # Analytic SDF Cavallino Rampante (Prancing Horse silhouette — rearing left!)
    # Express each anatomical stroke as a smooth tapered capsule distance
    horse_d = np.full((size, size), 10.0, dtype=np.float32)
    strokes = [
        # Torso & chest (rearing diagonal up-left)
        ((0.10, -0.18), (-0.06, 0.16), 0.135),
        ((-0.06, 0.16), (-0.18, 0.34), 0.100),   # Arched muscular neck
        ((-0.18, 0.34), (-0.34, 0.38), 0.058),   # Head & muzzle
        ((-0.14, 0.42), (-0.17, 0.52), 0.024),   # Ears
        ((-0.02, 0.34), (0.04, 0.18), 0.052),    # Flowing mane
        # Raised Front Left Leg (bent high)
        ((-0.18, 0.14), (-0.42, 0.18), 0.042),
        ((-0.42, 0.18), (-0.54, 0.04), 0.030),
        # Raised Front Right Leg (extended higher)
        ((-0.12, 0.08), (-0.36, -0.02), 0.040),
        ((-0.36, -0.02), (-0.50, -0.16), 0.028),
        # Muscular Hindquarters & Standing Hind Leg
        ((0.14, -0.18), (0.20, -0.36), 0.125),
        ((0.18, -0.36), (0.06, -0.58), 0.055),
        ((0.06, -0.58), (0.08, -0.78), 0.035),   # Rear standing hoof
        # Secondary Kicking Hind Leg
        ((0.08, -0.28), (-0.10, -0.44), 0.050),
        ((-0.10, -0.44), (-0.22, -0.62), 0.032),
        # Iconic Sweeping S-Curved Raised Tail!
        ((0.26, -0.26), (0.44, -0.16), 0.042),
        ((0.44, -0.16), (0.50, 0.06), 0.044),
        ((0.50, 0.06), (0.42, 0.28), 0.036),
        ((0.42, 0.28), (0.54, 0.42), 0.024),
    ]
    for (ax, ay), (bx, by), rad in strokes:
        d = _sdf_segment(u, v, ax, ay, bx, by) - rad
        horse_d = np.minimum(horse_d, d)
    horse_mask = np.clip(0.5 - horse_d / 0.012, 0.0, 1.0)
    for ch_i, cv in enumerate([0.02, 0.02, 0.03]):
        arr[:, :, ch_i] = arr[:, :, ch_i] * (1.0 - horse_mask) + cv * horse_mask

    # Crisp bold "S" and "F" flanking bottom of shield
    _draw_text_rect(arr, "S", 215, 72, 16.0, 18.0, [0.02, 0.02, 0.03, 1.0])
    _draw_text_rect(arr, "F", 705, 72, 16.0, 18.0, [0.02, 0.02, 0.03, 1.0])

    img = _create_packed_image("Tex_Ferrari_Shield_Emblem", arr, colorspace='sRGB')
    mat, nt, bsdf, _ = _new_material(name)
    tc = nt.nodes.new('ShaderNodeTexCoord'); tc.location = (-600, 0)
    tex = nt.nodes.new('ShaderNodeTexImage'); tex.image = img; tex.location = (-320, 60)
    nt.links.new(tc.outputs['UV'], tex.inputs['Vector'])
    nt.links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
    bsdf.inputs['Roughness'].default_value = 0.14
    bsdf.inputs['Coat Weight'].default_value = 0.65
    bsdf.inputs['Coat Roughness'].default_value = 0.06
    return mat


def create_shell_crest_material(name="Mat_Shell_Racing_Crest"):
    """
    Iconic Ferrari F1 Scalloped Motorsport Yellow-and-Red Pecten Racing Emblem (1024x1024 alpha-cutout)
    matching the iconic SF-24 / SF-25 sidepod & nose deck visual signature from the reference photos!
    """
    size = 1024
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    u = (xx + 0.5) / size * 2.0 - 1.0
    v = (yy + 0.5) / size * 2.0 - 1.0

    # Scalloped upper fan dome + tapered ribbed base
    cx, cy = 0.0, -0.18
    dx = u - cx
    dy = v - cy
    r = np.sqrt(dx * dx + dy * dy)
    ang = np.arctan2(dy, dx)  # -pi..pi

    # 7-lobe scalloped outer contour along upper fan (-15 deg to +195 deg)
    n_lobes = 7.0
    lobe_mod = 0.048 * np.abs(np.cos((ang - 0.5 * np.pi) * n_lobes * 0.52))
    r_outer = 0.80 + lobe_mod
    in_fan = (dy > -0.12) & (r < r_outer) & (np.abs(ang - 0.5 * np.pi) < 1.82)
    # Tapered trapezoid stem base
    in_base = (v <= -0.14) & (v >= -0.78) & (np.abs(u) < (0.36 + 0.36 * np.clip((v + 0.78) / 0.64, 0.0, 1.0)))
    # Outer silhouette distance mask
    shell_mask = (in_fan | in_base).astype(np.float32)

    # Inner yellow fill (inset by red outline border ~0.075!)
    r_inner = 0.71 + lobe_mod * 0.82
    in_fan_y = (dy > -0.05) & (r < r_inner) & (np.abs(ang - 0.5 * np.pi) < 1.72)
    in_base_y = (v <= -0.08) & (v >= -0.68) & (np.abs(u) < (0.27 + 0.34 * np.clip((v + 0.68) / 0.60, 0.0, 1.0)))
    yellow_fill = (in_fan_y | in_base_y).astype(np.float32)

    # Iconic radiating red ribs fanning cleanly from lower center (0, -0.58)
    rx = u
    ry = v + 0.58
    r_rib = np.sqrt(rx * rx + ry * ry)
    ang_rib = np.arctan2(ry, rx)
    rib_lines = np.zeros((size, size), dtype=np.float32)
    for k in range(-3, 4):
        target_a = 0.5 * np.pi + k * 0.255
        da = np.abs(ang_rib - target_a)
        rib_w = 0.024 / np.maximum(r_rib, 0.22)
        rib = (da < rib_w) & (r_rib > 0.26) & (r_rib < 1.08)
        rib_lines = np.maximum(rib_lines, rib.astype(np.float32))
    yellow_final = np.clip(yellow_fill * (1.0 - rib_lines), 0.0, 1.0)

    # Add crisp thin white halo keyline so red crest pops vibrantly against Ferrari red bodywork!
    r_white = 0.84 + lobe_mod
    in_fan_w = (dy > -0.15) & (r < r_white) & (np.abs(ang - 0.5 * np.pi) < 1.86)
    in_base_w = (v <= -0.14) & (v >= -0.82) & (np.abs(u) < (0.40 + 0.36 * np.clip((v + 0.82) / 0.68, 0.0, 1.0)))
    white_halo = np.clip((in_fan_w | in_base_w).astype(np.float32) - shell_mask, 0.0, 1.0)

    arr = np.zeros((size, size, 4), dtype=np.float32)
    red_c = np.array([0.85, 0.04, 0.04], dtype=np.float32)
    yel_c = np.array([0.99, 0.78, 0.01], dtype=np.float32)
    wht_c = np.array([0.96, 0.96, 0.95], dtype=np.float32)
    for c_i in range(3):
        arr[:, :, c_i] = (
            white_halo * wht_c[c_i] +
            shell_mask * (red_c[c_i] * (1.0 - yellow_final) + yel_c[c_i] * yellow_final)
        )
    arr[:, :, 3] = np.clip(shell_mask + white_halo, 0.0, 1.0)

    img = _create_packed_image("Tex_Shell_Racing_Crest", arr, colorspace='sRGB')
    mat, nt, bsdf, _ = _new_material(name)
    tc = nt.nodes.new('ShaderNodeTexCoord'); tc.location = (-600, 0)
    tex = nt.nodes.new('ShaderNodeTexImage'); tex.image = img; tex.location = (-320, 60)
    nt.links.new(tc.outputs['UV'], tex.inputs['Vector'])
    nt.links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
    nt.links.new(tex.outputs['Alpha'], bsdf.inputs['Alpha'])
    bsdf.inputs['Roughness'].default_value = 0.22
    bsdf.inputs['Coat Weight'].default_value = 0.22
    bsdf.inputs['Coat Roughness'].default_value = 0.16
    return mat


# ==============================================================================
# 5. SPECIALTY COCKPIT, GLASS, FABRIC & EMISSIVE MATERIALS
# ==============================================================================

def create_telemetry_screen_material(name="Mat_Telemetry_OLED"):
    mat, nt, bsdf, _ = _new_material(name)
    img = _build_telemetry_display_image(1024, 512)
    tc = nt.nodes.new('ShaderNodeTexCoord'); tc.location = (-700, 0)
    tex = nt.nodes.new('ShaderNodeTexImage'); tex.image = img; tex.location = (-420, 60)
    nt.links.new(tc.outputs['UV'], tex.inputs['Vector'])
    bsdf.inputs['Base Color'].default_value = (0.006, 0.007, 0.010, 1.0)
    bsdf.inputs['Roughness'].default_value = 0.05
    bsdf.inputs['Coat Weight'].default_value = 1.0
    bsdf.inputs['Coat Roughness'].default_value = 0.02
    nt.links.new(tex.outputs['Color'], bsdf.inputs['Emission Color'])
    bsdf.inputs['Emission Strength'].default_value = 3.5
    return mat


def create_emissive_material(name, hex_color, strength=8.0, base_hex='#200505'):
    mat, nt, bsdf, _ = _new_material(name)
    bsdf.inputs['Base Color'].default_value = hex_to_linear(base_hex)
    bsdf.inputs['Roughness'].default_value = 0.15
    bsdf.inputs['Emission Color'].default_value = hex_to_linear(hex_color)
    bsdf.inputs['Emission Strength'].default_value = strength
    return mat


def create_glass_material(name="Mat_Glass", tint='#B8C8D4', roughness=0.02, ior=1.52, trans=0.92):
    mat, nt, bsdf, _ = _new_material(name)
    bsdf.inputs['Base Color'].default_value = hex_to_linear(tint)
    bsdf.inputs['Roughness'].default_value = roughness
    bsdf.inputs['IOR'].default_value = ior
    bsdf.inputs['Transmission Weight'].default_value = trans
    bsdf.inputs['Coat Weight'].default_value = 0.6
    return mat


def create_smoked_architectural_glass(name="Mat_Smoked_Arch_Glass"):
    """Dark reflective modern motorsport pit-building smoked architectural curtain-wall glass."""
    mat, nt, bsdf, _ = _new_material(name)
    bsdf.inputs['Base Color'].default_value = hex_to_linear('#141A20')
    bsdf.inputs['Metallic'].default_value = 0.25
    bsdf.inputs['Roughness'].default_value = 0.03
    bsdf.inputs['IOR'].default_value = 1.54
    bsdf.inputs['Transmission Weight'].default_value = 0.55
    bsdf.inputs['Coat Weight'].default_value = 1.0
    bsdf.inputs['Coat Roughness'].default_value = 0.015
    return mat


def create_helmet_visor_material(name="Mat_Helmet_Visor"):
    mat, nt, bsdf, _ = _new_material(name)
    lw = nt.nodes.new('ShaderNodeLayerWeight'); lw.location = (-500, 200)
    lw.inputs['Blend'].default_value = 0.45
    cmix = nt.nodes.new('ShaderNodeMix'); cmix.data_type = 'RGBA'; cmix.location = (-200, 200)
    cmix.inputs['A'].default_value = hex_to_linear('#08080B')
    cmix.inputs['B'].default_value = hex_to_linear('#781208')
    nt.links.new(lw.outputs['Facing'], cmix.inputs['Factor'])
    nt.links.new(cmix.outputs['Result'], bsdf.inputs['Base Color'])
    bsdf.inputs['Metallic'].default_value = 0.85
    bsdf.inputs['Roughness'].default_value = 0.035
    bsdf.inputs['Coat Weight'].default_value = 1.0
    bsdf.inputs['Coat Roughness'].default_value = 0.012
    return mat


def create_fabric_material(name, hex_color, roughness=0.88, sheen=0.14, scale=480.0):
    mat, nt, bsdf, _ = _new_material(name)
    _, mp = _add_tex_coord_mapping(nt, (-1000, 0), scale=(scale, scale, scale))
    noise = nt.nodes.new('ShaderNodeTexNoise'); noise.location = (-600, -60)
    noise.inputs['Scale'].default_value = 2.0; noise.inputs['Detail'].default_value = 6.0
    nt.links.new(mp.outputs['Vector'], noise.inputs['Vector'])
    bump = nt.nodes.new('ShaderNodeBump'); bump.location = (-200, -140)
    bump.inputs['Strength'].default_value = 0.16; bump.inputs['Distance'].default_value = 0.0005
    nt.links.new(noise.outputs['Fac'], bump.inputs['Height'])
    bsdf.inputs['Base Color'].default_value = hex_to_linear(hex_color)
    bsdf.inputs['Roughness'].default_value = roughness
    bsdf.inputs['Sheen Weight'].default_value = sheen
    bsdf.inputs['Sheen Roughness'].default_value = 0.5
    nt.links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    return mat


def create_braided_hose_material(name="Mat_Braided_Hose"):
    mat, nt, bsdf, _ = _new_material(name)
    _, mp = _add_tex_coord_mapping(nt, (-1000, 0), scale=(120.0, 120.0, 120.0))
    wave1 = nt.nodes.new('ShaderNodeTexWave'); wave1.location = (-620, 80)
    wave1.inputs['Scale'].default_value = 6.0; wave1.inputs['Distortion'].default_value = 0.2
    nt.links.new(mp.outputs['Vector'], wave1.inputs['Vector'])
    bump = nt.nodes.new('ShaderNodeBump'); bump.location = (-220, -100)
    bump.inputs['Strength'].default_value = 0.35; bump.inputs['Distance'].default_value = 0.0008
    nt.links.new(wave1.outputs['Fac'], bump.inputs['Height'])
    bsdf.inputs['Base Color'].default_value = hex_to_linear('#9EA3AA')
    bsdf.inputs['Metallic'].default_value = 0.92
    bsdf.inputs['Roughness'].default_value = 0.30
    nt.links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    return mat


# ==============================================================================
# 6. ARCHITECTURAL MARANELLO STUDIO & MULTI-SCALE ITALIAN CIRCUIT MATERIALS
# ==============================================================================

def create_polished_concrete_material(name="Mat_Polished_Concrete"):
    """
    Authentic Maranello Gestione Sportiva honed dark-charcoal architectural concrete tiles:
    - Real 2.4m x 2.4m slab expansion joints (ShaderNodeTexBrick with zero offset!)
    - Multi-scale trowel mottling + fine mineral micro-grit breaking up reflections realistically
    - Rich dark slate tone (#141619..#22252A) with organic roughness (0.20..0.44) — NEVER CG plastic!
    """
    mat, nt, bsdf, _ = _new_material(name)
    tc = nt.nodes.new('ShaderNodeTexCoord'); tc.location = (-1500, 0)

    # 2.4m x 2.4m concrete floor expansion joints!
    brick = nt.nodes.new('ShaderNodeTexBrick'); brick.location = (-1080, 320)
    brick.offset = 0.0
    brick.inputs['Scale'].default_value = 0.42
    brick.inputs['Mortar Size'].default_value = 0.0045
    brick.inputs['Mortar Smooth'].default_value = 0.3
    brick.inputs['Brick Width'].default_value = 1.0
    brick.inputs['Row Height'].default_value = 1.0
    brick.inputs['Color1'].default_value = (1.0, 1.0, 1.0, 1.0)
    brick.inputs['Color2'].default_value = (0.93, 0.93, 0.94, 1.0)
    brick.inputs['Mortar'].default_value = (0.18, 0.19, 0.20, 1.0)
    nt.links.new(tc.outputs['Object'], brick.inputs['Vector'])

    # Macro concrete trowel mottling
    n_macro = nt.nodes.new('ShaderNodeTexNoise'); n_macro.location = (-1080, 40)
    n_macro.inputs['Scale'].default_value = 0.65
    n_macro.inputs['Detail'].default_value = 10.0
    n_macro.inputs['Roughness'].default_value = 0.68
    nt.links.new(tc.outputs['Object'], n_macro.inputs['Vector'])

    # Fine mineral grit micro-bump
    n_grit = nt.nodes.new('ShaderNodeTexNoise'); n_grit.location = (-1080, -240)
    n_grit.inputs['Scale'].default_value = 42.0
    n_grit.inputs['Detail'].default_value = 8.0
    n_grit.inputs['Roughness'].default_value = 0.72
    nt.links.new(tc.outputs['Object'], n_grit.inputs['Vector'])

    cmix = nt.nodes.new('ShaderNodeMix'); cmix.data_type = 'RGBA'; cmix.location = (-560, 120)
    cmix.inputs['A'].default_value = hex_to_linear('#0B0C0F')
    cmix.inputs['B'].default_value = hex_to_linear('#16181D')
    nt.links.new(n_macro.outputs['Fac'], cmix.inputs['Factor'])

    # Multiply subtle tile slab tone & dark grout seams into concrete color
    col_tiled = nt.nodes.new('ShaderNodeMix'); col_tiled.data_type = 'RGBA'; col_tiled.blend_type = 'MULTIPLY'
    col_tiled.inputs['Factor'].default_value = 0.85; col_tiled.location = (-240, 200)
    nt.links.new(cmix.outputs['Result'], col_tiled.inputs['A'])
    nt.links.new(brick.outputs['Color'], col_tiled.inputs['B'])

    # Organic honed roughness variation (0.20..0.44 + matte grout lines!)
    rmap = nt.nodes.new('ShaderNodeMapRange'); rmap.location = (-560, -80)
    rmap.inputs['From Min'].default_value = 0.25; rmap.inputs['From Max'].default_value = 0.75
    rmap.inputs['To Min'].default_value = 0.19; rmap.inputs['To Max'].default_value = 0.44
    nt.links.new(n_macro.outputs['Fac'], rmap.inputs['Value'])

    r_grout = nt.nodes.new('ShaderNodeMix'); r_grout.data_type = 'FLOAT'; r_grout.location = (-240, -60)
    r_grout.inputs['B'].default_value = 0.88
    nt.links.new(brick.outputs['Fac'], r_grout.inputs['Factor'])
    nt.links.new(rmap.outputs['Result'], r_grout.inputs['A'])

    # Combined bump: recessed tile expansion joints + mineral grit!
    b_comb = nt.nodes.new('ShaderNodeMix'); b_comb.data_type = 'FLOAT'; b_comb.location = (-260, -280)
    b_comb.inputs['Factor'].default_value = 0.72
    nt.links.new(n_grit.outputs['Fac'], b_comb.inputs['A'])
    nt.links.new(brick.outputs['Color'], b_comb.inputs['B'])

    bump = nt.nodes.new('ShaderNodeBump'); bump.location = (20, -260)
    bump.inputs['Strength'].default_value = 0.12
    bump.inputs['Distance'].default_value = 0.004
    nt.links.new(b_comb.outputs['Result'], bump.inputs['Height'])

    nt.links.new(col_tiled.outputs['Result'], bsdf.inputs['Base Color'])
    nt.links.new(r_grout.outputs['Result'], bsdf.inputs['Roughness'])
    bsdf.inputs['Coat Weight'].default_value = 0.26
    bsdf.inputs['Coat Roughness'].default_value = 0.18
    nt.links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    return mat


def create_asphalt_material(name="Mat_Track_Asphalt"):
    """
    Hyper-realistic world-space multi-scale Formula 1 Italian circuit asphalt:
    - World Position mapping so Pit Apron & Main Straight blend with zero seam!
    - Dual dark rubbered racing wheel grooves along Y = +-0.90m + longitudinal tire-streak lanes
    - Meso-scale weathered bitumen patches + coarse basalt/granite aggregate pebbles (34 & 145)
    - Crisp multi-scale bump (Strength 0.90) & broken specular roughness surviving high-speed motion blur!
    """
    mat, nt, bsdf, _ = _new_material(name)
    geom = nt.nodes.new('ShaderNodeNewGeometry'); geom.location = (-1860, 0)

    # 1. Dual Rubbered Racing Line Grooves along Y = +-0.90m!
    sep = nt.nodes.new('ShaderNodeSeparateXYZ'); sep.location = (-1560, 440)
    nt.links.new(geom.outputs['Position'], sep.inputs['Vector'])
    abs_y = nt.nodes.new('ShaderNodeMath'); abs_y.operation = 'ABSOLUTE'; abs_y.location = (-1360, 440)
    nt.links.new(sep.outputs['Y'], abs_y.inputs[0])
    dist_track = nt.nodes.new('ShaderNodeMath'); dist_track.operation = 'SUBTRACT'; dist_track.inputs[1].default_value = 0.90
    dist_track.location = (-1160, 440); nt.links.new(abs_y.outputs['Value'], dist_track.inputs[0])
    abs_dt = nt.nodes.new('ShaderNodeMath'); abs_dt.operation = 'ABSOLUTE'; abs_dt.location = (-960, 440)
    nt.links.new(dist_track.outputs['Value'], abs_dt.inputs[0])
    rubber_groove = nt.nodes.new('ShaderNodeMapRange'); rubber_groove.location = (-760, 440)
    rubber_groove.inputs['From Min'].default_value = 0.14
    rubber_groove.inputs['From Max'].default_value = 0.88
    rubber_groove.inputs['To Min'].default_value = 0.0   # dark tire-rubbered racing groove
    rubber_groove.inputs['To Max'].default_value = 1.0   # normal aggregate asphalt
    nt.links.new(abs_dt.outputs['Value'], rubber_groove.inputs['Value'])

    # 2. Longitudinal Stretched Tire-Streak & Paving-Lane Weathering (survives distance & motion blur!)
    mp_lane = nt.nodes.new('ShaderNodeMapping'); mp_lane.location = (-1560, 180)
    mp_lane.inputs['Scale'].default_value = (0.14, 1.45, 1.0)
    nt.links.new(geom.outputs['Position'], mp_lane.inputs['Vector'])

    n_macro = nt.nodes.new('ShaderNodeTexNoise'); n_macro.location = (-1300, 180)
    n_macro.inputs['Scale'].default_value = 1.35
    n_macro.inputs['Detail'].default_value = 10.0
    n_macro.inputs['Roughness'].default_value = 0.68
    nt.links.new(mp_lane.outputs['Vector'], n_macro.inputs['Vector'])

    # 3. Medium-Coarse Basalt Stone Aggregate (visible crisp grain at low tracking angle!)
    vor_pebble = nt.nodes.new('ShaderNodeTexVoronoi'); vor_pebble.location = (-1300, -100)
    vor_pebble.inputs['Scale'].default_value = 34.0
    nt.links.new(geom.outputs['Position'], vor_pebble.inputs['Vector'])

    # 4. Fine Granite Grit / Micro-Mineral Sparkle
    vor_grit = nt.nodes.new('ShaderNodeTexVoronoi'); vor_grit.location = (-1300, -340)
    vor_grit.inputs['Scale'].default_value = 145.0
    nt.links.new(geom.outputs['Position'], vor_grit.inputs['Vector'])

    # High-contrast Grade-1 FIA dark basalt bitumen vs sparkling granite aggregate chips (NO artificial Voronoi crack grids!)
    stone_ramp = nt.nodes.new('ShaderNodeValToRGB'); stone_ramp.location = (-960, -100)
    stone_ramp.color_ramp.elements[0].position = 0.16; stone_ramp.color_ramp.elements[0].color = hex_to_linear('#101114')
    stone_ramp.color_ramp.elements[1].position = 0.72; stone_ramp.color_ramp.elements[1].color = hex_to_linear('#3C3F46')
    nt.links.new(vor_pebble.outputs['Distance'], stone_ramp.inputs['Fac'])

    # Modulate with weathered longitudinal asphalt paving & rubber-marbles streaks
    patch_mix = nt.nodes.new('ShaderNodeMix'); patch_mix.data_type = 'RGBA'; patch_mix.location = (-600, 80)
    patch_mix.inputs['A'].default_value = hex_to_linear('#131418')
    nt.links.new(n_macro.outputs['Fac'], patch_mix.inputs['Factor'])
    nt.links.new(stone_ramp.outputs['Color'], patch_mix.inputs['B'])

    # Darken twin rubbered racing wheel tracks
    final_col = nt.nodes.new('ShaderNodeMix'); final_col.data_type = 'RGBA'; final_col.location = (-220, 180)
    final_col.inputs['A'].default_value = hex_to_linear('#0B0C0F')
    nt.links.new(rubber_groove.outputs['Result'], final_col.inputs['Factor'])
    nt.links.new(patch_mix.outputs['Result'], final_col.inputs['B'])

    # Roughness: rubbered track sheen (0.36..0.50) vs coarse matte basalt aggregate (0.86)!
    rmap = nt.nodes.new('ShaderNodeMapRange'); rmap.location = (-560, -160)
    rmap.inputs['From Min'].default_value = 0.18; rmap.inputs['From Max'].default_value = 0.78
    rmap.inputs['To Min'].default_value = 0.36; rmap.inputs['To Max'].default_value = 0.86
    nt.links.new(n_macro.outputs['Fac'], rmap.inputs['Value'])

    # Combine pebble + fine grit height field for crisp physical road relief!
    h_mix = nt.nodes.new('ShaderNodeMix'); h_mix.data_type = 'FLOAT'; h_mix.location = (-560, -340)
    h_mix.inputs['Factor'].default_value = 0.45
    nt.links.new(vor_pebble.outputs['Distance'], h_mix.inputs['A'])
    nt.links.new(vor_grit.outputs['Distance'], h_mix.inputs['B'])

    bump = nt.nodes.new('ShaderNodeBump'); bump.location = (-140, -280)
    bump.inputs['Strength'].default_value = 0.90
    bump.inputs['Distance'].default_value = 0.014
    nt.links.new(h_mix.outputs['Result'], bump.inputs['Height'])

    nt.links.new(final_col.outputs['Result'], bsdf.inputs['Base Color'])
    nt.links.new(rmap.outputs['Result'], bsdf.inputs['Roughness'])
    bsdf.inputs['Specular IOR Level'].default_value = 0.42
    nt.links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    return mat


def create_scuffed_curb_material(name, hex_color):
    """Weathered painted concrete F1 apex curb with dark tire-rubber scuff streaks & stone texture."""
    mat, nt, bsdf, _ = _new_material(name)
    tc = nt.nodes.new('ShaderNodeTexCoord'); tc.location = (-1200, 0)
    n_scuff = nt.nodes.new('ShaderNodeTexNoise'); n_scuff.location = (-860, 120)
    n_scuff.inputs['Scale'].default_value = 1.8; n_scuff.inputs['Detail'].default_value = 8.0
    nt.links.new(tc.outputs['Object'], n_scuff.inputs['Vector'])

    n_grain = nt.nodes.new('ShaderNodeTexNoise'); n_grain.location = (-860, -140)
    n_grain.inputs['Scale'].default_value = 65.0; n_grain.inputs['Detail'].default_value = 7.0
    nt.links.new(tc.outputs['Object'], n_grain.inputs['Vector'])

    ramp = nt.nodes.new('ShaderNodeValToRGB'); ramp.location = (-560, 120)
    ramp.color_ramp.elements[0].position = 0.52; ramp.color_ramp.elements[0].color = (0, 0, 0, 1)
    ramp.color_ramp.elements[1].position = 0.76; ramp.color_ramp.elements[1].color = (0.55, 0.55, 0.55, 1)
    nt.links.new(n_scuff.outputs['Fac'], ramp.inputs['Fac'])

    cmix = nt.nodes.new('ShaderNodeMix'); cmix.data_type = 'RGBA'; cmix.location = (-220, 140)
    cmix.inputs['A'].default_value = hex_to_linear(hex_color)
    cmix.inputs['B'].default_value = hex_to_linear('#18191C')  # rubber scuff mark!
    nt.links.new(ramp.outputs['Color'], cmix.inputs['Factor'])

    bump = nt.nodes.new('ShaderNodeBump'); bump.location = (-140, -180)
    bump.inputs['Strength'].default_value = 0.36; bump.inputs['Distance'].default_value = 0.006
    nt.links.new(n_grain.outputs['Fac'], bump.inputs['Height'])

    nt.links.new(cmix.outputs['Result'], bsdf.inputs['Base Color'])
    bsdf.inputs['Roughness'].default_value = 0.76
    nt.links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    return mat


def create_factory_monitor_material(name="Mat_Factory_Monitor"):
    mat, nt, bsdf, _ = _new_material(name)
    img = _build_monitor_screen_image(1024, 576)
    tc = nt.nodes.new('ShaderNodeTexCoord'); tc.location = (-600, 0)
    tex = nt.nodes.new('ShaderNodeTexImage'); tex.image = img; tex.location = (-320, 60)
    nt.links.new(tc.outputs['UV'], tex.inputs['Vector'])
    nt.links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
    nt.links.new(tex.outputs['Color'], bsdf.inputs['Emission Color'])
    bsdf.inputs['Emission Strength'].default_value = 1.4
    bsdf.inputs['Roughness'].default_value = 0.08
    return mat


def create_grass_terrain_material(name="Mat_Italian_Terrain"):
    """Rich multi-scale Italian Emilia-Romagna golden-hour grass & dry earth meadow."""
    mat, nt, bsdf, _ = _new_material(name)
    tc = nt.nodes.new('ShaderNodeTexCoord'); tc.location = (-1300, 0)
    n1 = nt.nodes.new('ShaderNodeTexNoise'); n1.location = (-900, 140)
    n1.inputs['Scale'].default_value = 0.06; n1.inputs['Detail'].default_value = 10.0; n1.inputs['Roughness'].default_value = 0.72
    nt.links.new(tc.outputs['Object'], n1.inputs['Vector'])

    n2 = nt.nodes.new('ShaderNodeTexNoise'); n2.location = (-900, -140)
    n2.inputs['Scale'].default_value = 1.8; n2.inputs['Detail'].default_value = 9.0; n2.inputs['Roughness'].default_value = 0.78
    nt.links.new(tc.outputs['Object'], n2.inputs['Vector'])

    cmix = nt.nodes.new('ShaderNodeMix'); cmix.data_type = 'RGBA'; cmix.location = (-460, 140)
    cmix.inputs['A'].default_value = hex_to_linear('#26351C')
    cmix.inputs['B'].default_value = hex_to_linear('#54592C')
    nt.links.new(n1.outputs['Fac'], cmix.inputs['Factor'])

    cmix2 = nt.nodes.new('ShaderNodeMix'); cmix2.data_type = 'RGBA'; cmix2.location = (-200, 140)
    cmix2.inputs['B'].default_value = hex_to_linear('#4B4429')  # warm sunlit dry meadow grass
    nt.links.new(n2.outputs['Fac'], cmix2.inputs['Factor'])
    nt.links.new(cmix.outputs['Result'], cmix2.inputs['A'])

    bump = nt.nodes.new('ShaderNodeBump'); bump.location = (-140, -160)
    bump.inputs['Strength'].default_value = 0.45; bump.inputs['Distance'].default_value = 0.08
    nt.links.new(n2.outputs['Fac'], bump.inputs['Height'])

    nt.links.new(cmix2.outputs['Result'], bsdf.inputs['Base Color'])
    bsdf.inputs['Roughness'].default_value = 0.90
    nt.links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    return mat


def create_foliage_material(name="Mat_Tree_Foliage"):
    """Organic Mediterranean cypress/pine/olive foliage with golden-hour warm translucency."""
    mat, nt, bsdf, _ = _new_material(name)
    tc = nt.nodes.new('ShaderNodeTexCoord'); tc.location = (-1100, 0)
    n = nt.nodes.new('ShaderNodeTexNoise'); n.location = (-720, 80)
    n.inputs['Scale'].default_value = 1.4; n.inputs['Detail'].default_value = 8.0
    nt.links.new(tc.outputs['Object'], n.inputs['Vector'])

    cmix = nt.nodes.new('ShaderNodeMix'); cmix.data_type = 'RGBA'; cmix.location = (-360, 100)
    cmix.inputs['A'].default_value = hex_to_linear('#1A2914')
    cmix.inputs['B'].default_value = hex_to_linear('#354B22')
    nt.links.new(n.outputs['Fac'], cmix.inputs['Factor'])

    bump = nt.nodes.new('ShaderNodeBump'); bump.location = (-160, -160)
    bump.inputs['Strength'].default_value = 0.55; bump.inputs['Distance'].default_value = 0.12
    nt.links.new(n.outputs['Fac'], bump.inputs['Height'])

    nt.links.new(cmix.outputs['Result'], bsdf.inputs['Base Color'])
    bsdf.inputs['Roughness'].default_value = 0.78
    bsdf.inputs['Subsurface Weight'].default_value = 0.22
    bsdf.inputs['Subsurface Scale'].default_value = 0.04
    nt.links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    return mat


# ==============================================================================
# MASTER MATERIAL LIBRARY INITIALIZER
# ==============================================================================

def create_all_materials():
    mats = {}

    # --- Primary Livery & Bodywork ---
    mats['ferrari_red'] = create_ferrari_red_paint("Mat_Ferrari_Rosso_Corsa", satin_matte=True)
    mats['wheel_cover_red'] = create_ferrari_red_paint("Mat_Wheel_Cover_Red", satin_matte=True)
    mats['carbon_gloss'] = create_carbon_fiber_material("Mat_Carbon_Fiber_Gloss", gloss=True, weave_scale=520.0)
    mats['carbon_matte'] = create_carbon_fiber_material("Mat_Carbon_Fiber_Matte", gloss=False, weave_scale=560.0)
    mats['wheel_cover_carbon'] = create_carbon_fiber_material("Mat_Wheel_Cover_Carbon", gloss=False, weave_scale=680.0, stealth=True)
    mats['livery_yellow'] = create_livery_accent_material("Mat_Livery_Yellow", '#FFCC00', roughness=0.22, coat=0.22)
    mats['livery_white'] = create_livery_accent_material("Mat_Livery_White", '#F2F2F0', roughness=0.20, coat=0.22)
    mats['livery_green'] = create_livery_accent_material("Mat_Livery_Italian_Green", '#007E3A', roughness=0.20, coat=0.22)
    mats['livery_red_stripe'] = create_livery_accent_material("Mat_Livery_Italian_Red", '#B81414', roughness=0.20, coat=0.22)

    # --- Mechanical Metals ---
    mats['brushed_aluminum'] = create_metal_material("Mat_Brushed_Aluminum", '#C4C9CE', roughness=0.24, rough_var=0.06,
                                                     aniso=0.55, bump_strength=0.045, noise_scale=(30.0, 280.0, 30.0))
    mats['polished_aluminum'] = create_metal_material("Mat_Polished_Aluminum", '#DCE0E5', roughness=0.09, rough_var=0.03,
                                                      aniso=0.20, bump_strength=0.015, noise_scale=(80.0, 80.0, 80.0))
    mats['titanium'] = create_metal_material("Mat_Titanium", '#96928A', roughness=0.22, rough_var=0.06,
                                             aniso=0.40, bump_strength=0.035, noise_scale=(60.0, 220.0, 60.0))
    mats['stainless_steel'] = create_metal_material("Mat_Stainless_Steel", '#B5BAC0', roughness=0.18, rough_var=0.05,
                                                    aniso=0.35, bump_strength=0.03)
    mats['machined_steel'] = create_metal_material("Mat_Machined_Steel", '#777C84', roughness=0.26, rough_var=0.07,
                                                   aniso=0.50, bump_strength=0.05, noise_scale=(40.0, 320.0, 40.0))
    mats['magnesium_alloy'] = create_metal_material("Mat_Magnesium_Alloy", '#4A4B50', roughness=0.36, rough_var=0.08,
                                                    aniso=0.15, bump_strength=0.07, noise_scale=(140.0, 140.0, 140.0))
    mats['dark_anodized'] = create_metal_material("Mat_Dark_Anodized", '#1B1D22', roughness=0.26, rough_var=0.05,
                                                  aniso=0.30, bump_strength=0.025)
    mats['wheel_satin_black'] = create_metal_material("Mat_Wheel_Satin_Black", '#121316', roughness=0.28, rough_var=0.05,
                                                      aniso=0.25, bump_strength=0.02, metallic=0.88, coat=0.22)
    mats['anodized_red'] = create_metal_material("Mat_Anodized_Red", '#8E0A0A', roughness=0.22, rough_var=0.04,
                                                 aniso=0.38, bump_strength=0.02)
    mats['anodized_gold'] = create_metal_material("Mat_Anodized_Gold", '#B88924', roughness=0.24, rough_var=0.04,
                                                  aniso=0.38, bump_strength=0.02)
    mats['copper'] = create_metal_material("Mat_Copper", '#C47040', roughness=0.20, rough_var=0.05,
                                           aniso=0.35, bump_strength=0.03)
    mats['caliper_nickel'] = create_metal_material("Mat_Caliper_Nickel", '#A99C88', roughness=0.19, rough_var=0.04,
                                                   aniso=0.30, bump_strength=0.025)
    mats['mirror_chrome'] = create_metal_material("Mat_Mirror_Chrome", '#E5E8EC', roughness=0.015, rough_var=0.005,
                                                  aniso=0.0, bump_strength=0.0, metallic=1.0)
    mats['inconel_exhaust'] = create_inconel_exhaust_material("Mat_Inconel_Exhaust")
    mats['gold_heat_shield'] = create_gold_heat_shield_material("Mat_Gold_Heat_Shield")
    mats['engine_wrinkle_red'] = create_wrinkle_red_material("Mat_Engine_Wrinkle_Red")
    mats['shield_emblem'] = create_shield_emblem_material("Mat_Racing_Shield_Emblem")
    mats['shell_crest'] = create_shell_crest_material("Mat_Shell_Racing_Crest")
    mats['brake_disc'] = create_carbon_brake_disc_material("Mat_Brake_Carbon_Disc")
    mats['braided_hose'] = create_braided_hose_material("Mat_Braided_Hose")

    # --- Tires, Rubber, Plastics, Cables ---
    mats['racing_tire'] = create_racing_tire_material("Mat_Racing_Tire")
    mats['rubber_black'] = create_fabric_material("Mat_Rubber_Black", '#0D0E10', roughness=0.62, sheen=0.0, scale=320.0)
    mats['hv_orange'] = create_livery_accent_material("Mat_HV_Orange_Cable", '#E85200', roughness=0.35, coat=0.15)
    mats['cable_black'] = create_livery_accent_material("Mat_Cable_Black", '#141518', roughness=0.42, coat=0.10)
    mats['coolant_blue'] = create_livery_accent_material("Mat_Silicone_Hose_Dark", '#182433', roughness=0.38, coat=0.15)
    mats['plastic_connector'] = create_livery_accent_material("Mat_Plastic_Connector", '#1E2025', roughness=0.45, coat=0.05)

    # --- Cockpit, Steering Wheel & Driver ---
    mats['alcantara'] = create_fabric_material("Mat_Alcantara_Black", '#08090B', roughness=0.92, sheen=0.12, scale=560.0)
    mats['harness_red'] = create_fabric_material("Mat_Harness_Red", '#8F0606', roughness=0.84, sheen=0.22, scale=360.0)
    mats['driver_suit_red'] = create_fabric_material("Mat_Driver_Suit_Red", '#9E0606', roughness=0.80, sheen=0.25, scale=320.0)
    mats['driver_suit_white'] = create_fabric_material("Mat_Driver_Suit_White", '#E6E6E2', roughness=0.80, sheen=0.22, scale=320.0)
    mats['helmet_red'] = create_ferrari_red_paint("Mat_Helmet_Ferrari_Red")
    mats['helmet_visor'] = create_helmet_visor_material("Mat_Helmet_Visor")
    mats['telemetry_oled'] = create_telemetry_screen_material("Mat_Telemetry_OLED")

    mats['btn_red'] = create_livery_accent_material("Mat_Btn_Red", '#CC1414', roughness=0.25, coat=0.3)
    mats['btn_yellow'] = create_livery_accent_material("Mat_Btn_Yellow", '#EEBC00', roughness=0.25, coat=0.3)
    mats['btn_green'] = create_livery_accent_material("Mat_Btn_Green", '#0EA62E', roughness=0.25, coat=0.3)
    mats['btn_blue'] = create_livery_accent_material("Mat_Btn_Blue", '#145AD4', roughness=0.25, coat=0.3)
    mats['btn_white'] = create_livery_accent_material("Mat_Btn_White", '#E5E5E5', roughness=0.25, coat=0.3)

    # Emissives
    mats['rear_rain_light'] = create_emissive_material("Mat_Rear_Rain_Light", '#FF0802', strength=0.0, base_hex='#300202')
    mats['platform_led'] = create_emissive_material("Mat_Platform_LED", '#F2F5FA', strength=2.2, base_hex='#FFFFFF')
    mats['studio_softbox'] = create_emissive_material("Mat_Studio_Softbox", '#F7FAFF', strength=8.5, base_hex='#FFFFFF')
    mats['warm_arch_light'] = create_emissive_material("Mat_Warm_Arch_Light", '#FFD29A', strength=3.2, base_hex='#FFE4BE')
    mats['factory_monitor'] = create_factory_monitor_material("Mat_Factory_Monitor")

    # --- Environment: Maranello Engineering Facility & Italian Racing Circuit ---
    mats['concrete_floor'] = create_polished_concrete_material("Mat_Polished_Concrete")
    mats['platform_dark'] = create_metal_material("Mat_Platform_Dark_Slate", '#0A0B0E', roughness=0.24, rough_var=0.05,
                                                  aniso=0.22, bump_strength=0.02, metallic=0.38, coat=0.35)
    mats['wall_dark'] = create_metal_material("Mat_Factory_Wall_Dark", '#14161A', roughness=0.58, rough_var=0.08,
                                              aniso=0.15, bump_strength=0.05, metallic=0.30)
    mats['wall_cladding'] = create_metal_material("Mat_Factory_Cladding", '#1E2127', roughness=0.42, rough_var=0.06,
                                                  aniso=0.35, bump_strength=0.03, metallic=0.68)
    mats['ceiling_beam'] = create_metal_material("Mat_Ceiling_Beam", '#202328', roughness=0.48, rough_var=0.06,
                                                 aniso=0.2, bump_strength=0.03, metallic=0.78)
    mats['tool_cabinet_red'] = create_livery_accent_material("Mat_Tool_Cabinet_Red", '#8A0808', roughness=0.26, coat=0.45)
    mats['tool_cabinet_black'] = create_livery_accent_material("Mat_Tool_Cabinet_Black", '#141619', roughness=0.34, coat=0.25)
    mats['safety_yellow'] = create_livery_accent_material("Mat_Safety_Yellow", '#C99800', roughness=0.48, coat=0.05)
    mats['glass_wall'] = create_smoked_architectural_glass("Mat_Factory_Glass")
    mats['garage_door'] = create_metal_material("Mat_Garage_Door_Slate", '#22252B', roughness=0.40, rough_var=0.06,
                                                aniso=0.45, bump_strength=0.04, metallic=0.82)

    # Outdoor Italian Racing Circuit
    mats['asphalt'] = create_asphalt_material("Mat_Track_Asphalt")
    mats['curb_red'] = create_scuffed_curb_material("Mat_Curb_Red", '#A61818')
    mats['curb_white'] = create_scuffed_curb_material("Mat_Curb_White", '#CCC9BF')
    mats['track_line_white'] = create_scuffed_curb_material("Mat_Track_Line_White", '#D8D6CE')
    mats['barrier_concrete'] = create_metal_material("Mat_Barrier_Concrete", '#6D7075', roughness=0.88, rough_var=0.08,
                                                     aniso=0.0, bump_strength=0.22, metallic=0.0)
    mats['barrier_armco'] = create_metal_material("Mat_Barrier_Armco", '#959AA2', roughness=0.36, rough_var=0.08,
                                                  aniso=0.45, bump_strength=0.06, metallic=0.88)
    mats['grandstand_concrete'] = create_metal_material("Mat_Grandstand_Concrete", '#2E3138', roughness=0.88, rough_var=0.08,
                                                        aniso=0.0, bump_strength=0.22, noise_scale=(4.0, 4.0, 4.0), metallic=0.0)
    mats['grandstand_roof'] = create_metal_material("Mat_Grandstand_Roof", '#9EA4AC', roughness=0.38, rough_var=0.06,
                                                    aniso=0.3, bump_strength=0.04, metallic=0.75)
    mats['terrain_grass'] = create_grass_terrain_material("Mat_Italian_Terrain")
    mats['tree_foliage'] = create_foliage_material("Mat_Tree_Foliage")
    mats['pit_building_red'] = create_livery_accent_material("Mat_Pit_Building_Red", '#7C0808', roughness=0.36, coat=0.22)
    # Rich architectural corrugated dark titanium-graphite facade cladding (NO flat brown slabs!)
    mats['pit_facade_clad'] = create_metal_material("Mat_Pit_Facade_Clad", '#1D2026', roughness=0.44, rough_var=0.09,
                                                    aniso=0.42, bump_strength=0.14, noise_scale=(1.5, 42.0, 1.5), metallic=0.72)
    mats['seat_red'] = create_fabric_material("Mat_Grandstand_Seat_Red", '#4D0505', roughness=0.78, sheen=0.0, scale=80.0)
    mats['seat_slate'] = create_fabric_material("Mat_Grandstand_Seat_Slate", '#13151A', roughness=0.82, sheen=0.0, scale=80.0)

    return mats
