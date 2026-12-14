"""
audio_design.py — Physically Modeled 48 kHz Stereo Motorsport & Cinema Acoustic Sound Designer

Synthesizes a 100% original, copyright-free, frame-synchronized 60.0-second stereo WAV
soundtrack driven by physical acoustics, modal impact synthesis, and stereo room/pit-lane
impulse-response convolution reverb:
- Stereo Convolution Spaces:
  1. Maranello Concrete Engineering Hall IR (1.30s natural concrete reflections & warm decay)
  2. Monza Pit-Lane & Concrete Wall Slap-Back IR (crisp exterior bounce + grandstand decay)
- Modal Mechanical Foley (Scenes 1–6):
  - Industrial 3-phase studio lighting breaker contactors & transformer hum
  - Hollow autoclave carbon-fiber structural locks & inharmonic titanium/steel seating clicks
  - Precision multi-tick torque-wrench bolt tightening & dry V6 reciprocating mechanical whir
  - Paoli F1 twin-hammer pneumatic wheel guns + compressed nitrogen hiss
  - Deep chest-thumping rubber-on-concrete touchdown & Ohlins hydraulic damper swoosh
  - Restrained dark luxury sub-bass cinema tension bed (Scenes 1–7), cutting to tense silence
    right before cockpit ignition!
- Physically Modeled 1.6L 90-Degree Ferrari V6 Turbo-Hybrid Acoustic Engine (Scenes 8–9):
  - Individual-cylinder Helmholtz exhaust pressure impulse train (6 cylinders, 3-into-1 bank
    asymmetry, stochastic cycle-to-cycle combustion energy jitter & micro-RPM idle chop)
  - 5-band metallic Inconel exhaust header formant resonator bank (NO synthetic sine buzz!)
  - Pneumatic F1 external starter crank -> violent cold-start flare (7,800 RPM) -> spitting
    choppy 4,400 RPM idle -> aggressive garage-door throttle blip (9,000 RPM) with overrun pops
  - Full-throttle 4-gear launch scream (12,800 RPM) with narrow-Q swept turbine air hiss,
    straight-cut gearbox mesh whine, 50ms ignition-cut exhaust BRAAAP-POP seamless shifts,
    sticky slick-tire asphalt roar, and stereo Monza pit-wall Doppler pass-by!
"""

import os
import wave
import math
import numpy as np

SR = 48000
FPS = 24.0
DURATION = 60.0
N_SAMPLES = int(SR * DURATION)


def _frame_to_sample(frame):
    return int(round(((frame - 1.0) / FPS) * SR))


def _add_stereo(buf_l, buf_r, start_idx, sig, pan=0.0, gain=1.0):
    """Mix mono signal into stereo buffers with constant-power panning (-1=L .. +1=R)."""
    if start_idx >= N_SAMPLES:
        return
    n = len(sig)
    if start_idx < 0:
        sig = sig[-start_idx:]
        start_idx = 0
        n = len(sig)
    end_idx = min(N_SAMPLES, start_idx + n)
    m = end_idx - start_idx
    if m <= 0:
        return
    ang = (pan * 0.5 + 0.5) * (math.pi * 0.5)
    buf_l[start_idx:end_idx] += sig[:m] * (math.cos(ang) * gain)
    buf_r[start_idx:end_idx] += sig[:m] * (math.sin(ang) * gain)


def _bandpass_fft(sig, f_lo, f_hi, slope=0.28):
    """Smooth zero-phase FFT bandpass filter."""
    n = len(sig)
    spec = np.fft.rfft(sig)
    freqs = np.fft.rfftfreq(n, 1.0 / SR)
    lo_t = max(2.0, f_lo * slope)
    hi_t = max(4.0, f_hi * slope)
    mask = np.clip((freqs - (f_lo - lo_t)) / (2.0 * lo_t), 0.0, 1.0) * \
           np.clip(((f_hi + hi_t) - freqs) / (2.0 * hi_t), 0.0, 1.0)
    return np.fft.irfft(spec * mask, n=n)


def _lowpass_fft(sig, f_cut):
    n = len(sig)
    spec = np.fft.rfft(sig)
    freqs = np.fft.rfftfreq(n, 1.0 / SR)
    mask = 1.0 / np.sqrt(1.0 + (freqs / max(10.0, f_cut)) ** 6)
    return np.fft.irfft(spec * mask, n=n)


def _fft_convolve_1d(sig, ir):
    """Fast FFT linear convolution truncated to len(sig)."""
    n_out = len(sig)
    n_fft = 1 << (n_out + len(ir) - 1).bit_length()
    S = np.fft.rfft(sig, n=n_fft)
    H = np.fft.rfft(ir, n=n_fft)
    return np.fft.irfft(S * H, n=n_fft)[:n_out]


def _build_room_ir(rng, dur=1.30, rt60_lo=1.15, rt60_hi=0.45, early_taps=None):
    """Synthesize a realistic stereo acoustic room impulse response with early reflections + diffuse tail."""
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float64) / SR
    ir_l = np.zeros(n, dtype=np.float64)
    ir_r = np.zeros(n, dtype=np.float64)

    # Distinct stereo early reflections (walls, concrete floor, high steel ceiling)
    if early_taps is None:
        early_taps = [
            (0.0085, 0.34, 0.24), (0.0155, 0.22, 0.31), (0.0240, 0.25, 0.19),
            (0.0365, 0.16, 0.21), (0.0520, 0.14, 0.12), (0.0710, 0.09, 0.11),
        ]
    for td, gl, gr in early_taps:
        idx = int(td * SR)
        if idx < n:
            ir_l[idx] += gl
            ir_r[idx] += gr

    # Frequency-dependent diffuse reverberation tail (highs damp faster than concrete low-mids!)
    tail_onset = np.clip((t - 0.018) / 0.025, 0.0, 1.0)
    raw_l = rng.standard_normal(n) * tail_onset
    raw_r = rng.standard_normal(n) * tail_onset
    lo_l = _lowpass_fft(raw_l, 1200.0) * np.exp(-6.91 * t / rt60_lo)
    hi_l = _bandpass_fft(raw_l, 1200.0, 7500.0) * np.exp(-6.91 * t / rt60_hi)
    lo_r = _lowpass_fft(raw_r, 1200.0) * np.exp(-6.91 * t / rt60_lo)
    hi_r = _bandpass_fft(raw_r, 1200.0, 7500.0) * np.exp(-6.91 * t / rt60_hi)

    ir_l += 0.065 * (lo_l + 0.55 * hi_l)
    ir_r += 0.065 * (lo_r + 0.55 * hi_r)
    # Normalize IR energy cleanly
    norm = max(1e-6, math.sqrt(float(np.sum(ir_l ** 2) + np.sum(ir_r ** 2)) * 0.5))
    return ir_l / norm, ir_r / norm


# ==============================================================================
# 1. PHYSICALLY MODELED MODAL MECHANICAL FOLEY (SCENES 1–6)
# ==============================================================================

def _modal_hit(rng, f0=180.0, ratios=(1.0, 2.756, 5.404, 8.933),
               decays=(0.042, 0.022, 0.012, 0.006), amps=(1.0, 0.55, 0.30, 0.16),
               dur=0.28, noise_band=(700, 4800), noise_decay=0.008, noise_amp=0.55):
    """Physically modeled inharmonic modal impact (machined titanium, steel, or autoclave carbon)."""
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float64) / SR
    sig = np.zeros(n, dtype=np.float64)
    for r, d, a in zip(ratios, decays, amps):
        f = f0 * r
        if f < SR * 0.45:
            # Slight downward pitch drop on impact body transient
            ph = 2.0 * np.pi * f * (t + 0.003 * (1.0 - np.exp(-t / 0.006)))
            sig += a * np.exp(-t / d) * np.sin(ph + rng.uniform(0, 6.28))
    imp = _bandpass_fft(rng.standard_normal(n), noise_band[0], noise_band[1]) * np.exp(-t / noise_decay) * noise_amp
    return (sig + imp) * np.minimum(1.0, t / 0.0012)


def _make_breaker_relay(rng):
    """Heavy 3-phase industrial studio lighting breaker contactor clunk + relay spring chatter + ballast hum."""
    clunk = _modal_hit(rng, f0=118.0, ratios=(1.0, 2.31, 4.82, 7.6),
                       decays=(0.032, 0.016, 0.009, 0.004), amps=(0.95, 0.55, 0.35, 0.20),
                       dur=0.45, noise_band=(400, 3600), noise_decay=0.007, noise_amp=0.75)
    # Crisp 14ms secondary spring-latch snap
    n = len(clunk)
    t = np.arange(n, dtype=np.float64) / SR
    latch_idx = int(0.014 * SR)
    latch = _modal_hit(rng, f0=920.0, ratios=(1.0, 2.1, 3.8), decays=(0.008, 0.005, 0.003),
                       amps=(0.45, 0.30, 0.18), dur=0.06, noise_band=(1800, 6800), noise_decay=0.003, noise_amp=0.5)
    clunk[latch_idx:latch_idx + len(latch)] += latch * 0.65
    hum = 0.055 * (np.sin(2 * np.pi * 50.0 * t) + 0.45 * np.sin(2 * np.pi * 150.0 * t)) * \
          np.minimum(1.0, t / 0.03) * np.exp(-t / 0.32)
    return clunk + hum


def _make_carbon_seat(rng, heavy=True):
    """Hollow dry autoclave carbon-fiber structural panel lock (monocoque, floor, sidepods, wings)."""
    f0 = 76.0 if heavy else 132.0
    body = _modal_hit(rng, f0=f0, ratios=(1.0, 1.84, 3.22, 5.15),
                      decays=(0.065 if heavy else 0.032, 0.030, 0.015, 0.007),
                      amps=(1.0, 0.52, 0.28, 0.14), dur=0.34,
                      noise_band=(260, 2400), noise_decay=0.012, noise_amp=0.48)
    # Crisp precision mechanical latch pin click 22ms after seat!
    pin = _modal_hit(rng, f0=1480.0, ratios=(1.0, 2.74, 5.12), decays=(0.007, 0.004, 0.002),
                     amps=(0.45, 0.28, 0.16), dur=0.05, noise_band=(2400, 8200), noise_decay=0.003, noise_amp=0.4)
    p_i = int(0.022 * SR)
    body[p_i:p_i + len(pin)] += pin * 0.55
    return body


def _make_titanium_lock(rng, pitch=440.0, heavy=False):
    """CNC machined billet titanium/steel precision mechanical lock."""
    return _modal_hit(rng, f0=pitch, ratios=(1.0, 2.756, 5.404, 8.933),
                      decays=(0.040 if heavy else 0.024, 0.020, 0.011, 0.005),
                      amps=(0.85, 0.55, 0.32, 0.18), dur=0.26,
                      noise_band=(900, 6200), noise_decay=0.006, noise_amp=0.52)


def _make_torque_ratchet(rng, dur=0.34):
    """Authentic precision CNC bolt spinning & final torque-wrench CLICK!"""
    n = int(dur * SR)
    sig = np.zeros(n, dtype=np.float64)
    times = [0.015, 0.052, 0.088, 0.122, 0.155, 0.186, 0.218, 0.265]
    for k, tk in enumerate(times):
        idx = int(tk * SR)
        is_final = (k == len(times) - 1)
        tick = _modal_hit(rng, f0=2100.0 + k * 140.0 if not is_final else 1350.0,
                          ratios=(1.0, 2.42, 4.95),
                          decays=(0.004, 0.0025, 0.0015) if not is_final else (0.014, 0.008, 0.004),
                          amps=(0.45, 0.30, 0.18) if not is_final else (0.95, 0.65, 0.35),
                          dur=0.045, noise_band=(2400, 9500), noise_decay=0.0025, noise_amp=0.55)
        m = min(len(tick), n - idx)
        if m > 0:
            sig[idx:idx + m] += tick[:m]
    return sig


def _make_paoli_wheel_gun(rng, dur=0.52):
    """Authentic Formula 1 Paoli pneumatic wheel gun: twin-hammer impacts + nitrogen blast + turbine rundown!"""
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float64) / SR
    sig = np.zeros(n, dtype=np.float64)

    # 1. Twin-hammer pneumatic impacts (54 Hz hammer rate for 0.32s, locking tight!)
    hammer_end = 0.32
    k = 0
    while True:
        th = 0.015 + k / 54.0
        if th >= hammer_end:
            break
        idx = int(th * SR)
        hit = _modal_hit(rng, f0=390.0 + k * 14.0, ratios=(1.0, 2.65, 5.1),
                         decays=(0.007, 0.004, 0.002), amps=(0.65, 0.45, 0.28),
                         dur=0.025, noise_band=(1400, 7200), noise_decay=0.004, noise_amp=0.65)
        m = min(len(hit), n - idx)
        if m > 0:
            sig[idx:idx + m] += hit[:m] * (0.7 + 0.3 * (th / hammer_end))
        k += 1

    # 2. High-pressure compressed nitrogen exhaust hiss + turbine vane rundown whine!
    air_env = np.minimum(1.0, t / 0.018) * np.exp(-np.maximum(0.0, t - 0.28) / 0.085)
    air_hiss = _bandpass_fft(rng.standard_normal(n), 2800.0, 10500.0) * air_env * 0.42
    # Filtered narrow-band turbine whine (sweeps up to 3.4kHz then spins down after trigger release!)
    f_turb = np.where(t < 0.30, 1950.0 + 1450.0 * (t / 0.30) ** 0.7, 3400.0 * np.exp(-(t - 0.30) / 0.14))
    ph_t = 2.0 * np.pi * np.cumsum(f_turb) / SR
    turb_env = np.minimum(1.0, t / 0.02) * np.clip((dur - t) / 0.06, 0.0, 1.0) * 0.14
    turb = turb_env * (np.sin(ph_t) + 0.35 * np.sin(2.0 * ph_t)) * (0.75 + 0.25 * rng.standard_normal(n))
    return sig + air_hiss + _bandpass_fft(turb, 1100.0, 7500.0)


def _make_aero_glide_lock(rng, dur=0.72, heavy=False):
    """Restrained sleek air-displacement glide into a tight carbon/Dzus lock."""
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float64) / SR
    env = np.sin(np.pi * np.clip(t / (dur * 0.88), 0.0, 1.0)) ** 1.8
    air = _bandpass_fft(rng.standard_normal(n), 110.0 if heavy else 190.0, 620.0 if heavy else 950.0) * env * 0.38
    lock = _make_carbon_seat(rng, heavy=heavy)
    idx = int(dur * 0.74 * SR)
    m = min(len(lock), n - idx)
    if m > 0:
        air[idx:idx + m] += lock[:m] * 0.75
    return air


# ==============================================================================
# 2. PHYSICALLY MODELED 1.6L 90-DEGREE FERRARI F1 V6 TURBO-HYBRID ENGINE!
# ==============================================================================

def _apply_exhaust_formants(raw_pulses, load_arr, rng):
    """
    Shape raw individual-cylinder combustion pressure pulses through a 5-band metallic
    Inconel 3-into-1 F1 exhaust header & tailpipe acoustic formant bank!
    Crossfades smoothly between deep hollow garage-bark EQ (idle) and screaming open-throttle
    titanium-header snarl (8k–13k RPM) — ZERO synthetic sine-wave kazoo sound!
    """
    n = len(raw_pulses)
    spec = np.fft.rfft(raw_pulses)
    freqs = np.fft.rfftfreq(n, 1.0 / SR)

    def _peak(fc, q, gain_lin):
        bw = max(15.0, fc / q)
        return gain_lin / np.sqrt(1.0 + ((freqs - fc) / bw) ** 2)

    # Idle/Low-load formant response: chesty 150-450Hz hollow collector bark + warm mids
    H_idle = (
        0.35 +
        _peak(145.0, 1.8, 1.65) +
        _peak(360.0, 2.4, 1.45) +
        _peak(780.0, 3.0, 0.95) +
        _peak(1650.0, 3.8, 0.55)
    ) / np.sqrt(1.0 + (freqs / 2600.0) ** 4)

    # Wide-Open-Throttle screaming Ferrari F1 V6 formant response: fierce metallic 950-4600Hz snarl!
    H_wot = (
        0.28 +
        _peak(210.0, 2.0, 1.10) +
        _peak(540.0, 2.8, 1.55) +
        _peak(1180.0, 3.6, 2.05) +
        _peak(2380.0, 4.2, 1.85) +
        _peak(4350.0, 4.5, 1.15)
    ) / np.sqrt(1.0 + (freqs / 7200.0) ** 4)

    # High-pass subsonic DC cut below 42 Hz
    hp = np.clip((freqs - 35.0) / 25.0, 0.0, 1.0)

    sig_idle = np.fft.irfft(spec * H_idle * hp, n=n)
    sig_wot = np.fft.irfft(spec * H_wot * hp, n=n)

    # Dynamic throttle-controlled crossfade + nonlinear hot-header asymmetric saturation!
    blended = sig_idle * (1.0 - load_arr) + sig_wot * load_arr
    # Asymmetric soft-clipping adds authentic rich even+odd combustion harmonic grit!
    drive = 1.65 + 1.55 * load_arr
    shaped = np.tanh((blended + 0.14 * (blended ** 2)) * drive)

    # Modulated turbulent high-velocity exhaust gas roar gated by instantaneous cylinder pressure!
    gas_noise = _bandpass_fft(rng.standard_normal(n), 380.0, 5600.0)
    env_p = np.minimum(1.0, np.abs(raw_pulses) * 1.4)
    shaped += gas_noise * (0.14 + 0.24 * load_arr) * (0.45 + 0.55 * env_p)
    return shaped


def _synthesize_f1_v6_hybrid_engine(traj, rng, ir_garage, ir_track):
    """
    Synthesize an authentically ferocious, broadcast-grade 1.6L Ferrari F1 V6 Turbo-Hybrid
    engine soundtrack from Starter Crank (f1208) -> Cold-Start Bark Flare -> Choppy Idle ->
    Garage-Door Throttle Blip & Overrun Crackle -> 4-Gear Full-Throttle Monza Launch Scream!
    """
    t_frames = np.arange(1, 1441, dtype=np.float64)
    rpm_f = np.array([traj[f]['rpm'] for f in range(1, 1441)], dtype=np.float64)
    spd_f = np.array([traj[f]['v'] for f in range(1, 1441)], dtype=np.float64)
    x_f = np.array([traj[f]['x'] for f in range(1, 1441)], dtype=np.float64)

    sample_frames = 1.0 + (np.arange(N_SAMPLES, dtype=np.float64) / SR) * FPS
    rpm_all = np.interp(sample_frames, t_frames, rpm_f)
    spd_all = np.interp(sample_frames, t_frames, spd_f)
    x_all = np.interp(sample_frames, t_frames, x_f)

    s_ign = _frame_to_sample(1208)
    s_end = N_SAMPLES
    n_eng = s_end - s_ign
    t_eng = np.arange(n_eng, dtype=np.float64) / SR
    rpm_e = rpm_all[s_ign:s_end].copy()
    spd_e = spd_all[s_ign:s_end]
    x_e = x_all[s_ign:s_end]
    f_cur = sample_frames[s_ign:s_end]

    # Realistic Doppler shift & distance air-absorption in Shot 16 (Frames 1393..1440)!
    u_fin = np.clip((f_cur - 1393.0) / 47.0, 0.0, 1.0)
    rel_v = 34.0 * (u_fin ** 1.25)
    doppler = 343.0 / (343.0 + rel_v)
    dist_gain = 1.0 / (1.0 + 2.6 * (u_fin ** 1.55))

    # Realistic stochastic micro-RPM lope (stronger raw chop at 4,400 RPM idle, crisp tight under WOT!)
    load_arr = np.clip((rpm_e - 4200.0) / 7600.0, 0.0, 1.0)
    # Also boost throttle load during active launch acceleration (f >= 1290)
    load_arr = np.maximum(load_arr, np.clip((f_cur - 1290.0) / 14.0, 0.0, 0.72))
    rpm_lope = _lowpass_fft(rng.standard_normal(n_eng), 18.0) * (120.0 * (1.0 - 0.75 * load_arr))
    rpm_inst = np.maximum(600.0, (rpm_e + rpm_lope) * doppler)

    # --- 1. INDIVIDUAL-CYLINDER 90-DEG V6 COMBUSTION IMPULSE TRAIN ---
    # 4-stroke cycle = 720 degrees (4*pi radians) of crankshaft rotation!
    crank_rad = np.cumsum(2.0 * np.pi * (rpm_inst / 60.0) / SR)
    # 6 cylinders with subtle 8-degree Left/Right 3-into-1 exhaust header path asymmetry!
    cyl_offsets_deg = [0.0, 120.0, 240.0, 368.0, 488.0, 608.0]
    raw_pulses = np.zeros(n_eng, dtype=np.float64)

    # Pre-build sharp asymmetric Helmholtz exhaust pressure pulse kernel (~1.8 ms crisp shock!)
    k_len = int(0.0028 * SR)
    tk = np.arange(k_len, dtype=np.float64) / SR
    # Steep compression shock + slight negative Helmholtz rarefaction dip
    pulse_k = (np.sin(np.pi * np.minimum(1.0, tk / 0.00055)) ** 1.4) * np.exp(-tk / 0.00048) \
              - 0.32 * np.exp(-((tk - 0.00105) / 0.00042) ** 2)
    pulse_k /= max(1e-6, np.max(np.abs(pulse_k)))

    cycle_rad = 4.0 * np.pi
    for c_idx, deg_off in enumerate(cyl_offsets_deg):
        ph = crank_rad + math.radians(deg_off)
        # Detect exact integer cycle crossings (firing instants!)
        cyc_num = np.floor(ph / cycle_rad).astype(np.int64)
        fire_idxs = np.flatnonzero(np.diff(cyc_num) > 0) + 1
        # Cycle-to-cycle combustion pressure variation (authentic raw F1 spitting idle chop!)
        # Bank L vs Bank R slight gain imbalance adds organic 90-deg V6 vocal growl!
        bank_g = 1.04 if c_idx < 3 else 0.96
        jitter_amp = 0.24 * (1.0 - 0.72 * load_arr[fire_idxs])
        energies = bank_g * np.clip(1.0 + rng.normal(0.0, 1.0, size=len(fire_idxs)) * jitter_amp, 0.45, 1.65)
        # Inject impulse spikes at firing samples
        raw_pulses[fire_idxs] += energies

    # Convolve impulse spike train with Helmholtz cylinder shock pulse!
    comb_pulses = _fft_convolve_1d(raw_pulses, pulse_k)
    # Pass through 5-band metallic Inconel 3-into-1 exhaust header formant bank!
    v6_exhaust = _apply_exhaust_formants(comb_pulses, load_arr, rng)

    # --- 2. EXTERNAL PNEUMATIC F1 STARTER MOTOR CRANK (Frames 1208..1218) ---
    # Real F1 cars spin up rapidly with a harsh high-speed pneumatic starter gun before firing!
    st_env = np.clip((f_cur - 1208.0) / 1.5, 0.0, 1.0) * np.clip((1219.5 - f_cur) / 2.2, 0.0, 1.0)
    f_st = 280.0 + 180.0 * np.clip((f_cur - 1208.0) / 10.0, 0.0, 1.0)
    ph_st = 2.0 * np.pi * np.cumsum(f_st) / SR
    comp_chug = 0.45 + 0.55 * (np.sin(2.0 * np.pi * 24.0 * t_eng) ** 2)
    starter = st_env * comp_chug * (
        0.38 * np.tanh(1.8 * np.sin(ph_st) + 0.9 * np.sin(2.0 * ph_st)) +
        0.24 * _bandpass_fft(rng.standard_normal(n_eng), 900.0, 4200.0)
    )

    # --- 3. VIOLENT COLD-START IGNITION CATCH BARK + GARAGE OVERRUN CRACKLES ---
    eng_env = np.clip((f_cur - 1216.2) / 1.8, 0.0, 1.0)
    bark_boost = 1.0 + 0.55 * np.exp(-((f_cur - 1220.0) / 3.5) ** 2)

    # Authentic unburnt-fuel overrun exhaust crackle pops on blip decel (Frames 1278..1288)
    overrun = np.zeros(n_eng, dtype=np.float64)
    for pf in (1279.5, 1282.2, 1284.8, 1286.6):
        p_idx = int(((pf - 1208.0) / FPS) * SR)
        pop = _modal_hit(rng, f0=155.0, ratios=(1.0, 2.2, 4.1), decays=(0.018, 0.009, 0.005),
                         amps=(0.9, 0.45, 0.25), dur=0.09, noise_band=(160, 2600), noise_decay=0.014, noise_amp=1.15)
        m = min(len(pop), n_eng - p_idx)
        if p_idx >= 0 and m > 0:
            overrun[p_idx:p_idx + m] += pop[:m] * 0.42

    # --- 4. SEAMLESS-SHIFT 50ms IGNITION-CUT BRAAAP-POP UPSHIFTS (1358, 1388, 1418) ---
    shift_mod = np.ones(n_eng, dtype=np.float64)
    shift_pops = np.zeros(n_eng, dtype=np.float64)
    for sf in (1358, 1388, 1418):
        dip = np.exp(-((f_cur - sf) / 0.48) ** 2)
        shift_mod *= (1.0 - 0.72 * dip)
        s_idx = int(((sf + 0.35 - 1208.0) / FPS) * SR)
        bang = _modal_hit(rng, f0=125.0, ratios=(1.0, 2.4, 4.8), decays=(0.025, 0.012, 0.006),
                          amps=(1.0, 0.55, 0.30), dur=0.14, noise_band=(95, 2200), noise_decay=0.018, noise_amp=1.35)
        m = min(len(bang), n_eng - s_idx)
        if s_idx >= 0 and m > 0:
            shift_pops[s_idx:s_idx + m] += bang[:m] * 0.72

    # --- 5. REAL BROADBAND SWEPT TURBOCHARGER AIR WHISTLE + MGU-K / STRAIGHT-CUT GEARBOX WHINE ---
    # Authentic turbocharger sounds like pressurized rushing turbine air (bandpass-filtered noise), NOT a pure beep!
    turbo_boost = np.clip((rpm_e - 4800.0) / 7200.0, 0.0, 1.0) ** 1.3
    t_noise = rng.standard_normal(n_eng)
    # Create dual swept narrow-Q air bands by ring-modulating low-passed noise onto sweeping turbine carrier!
    f_turb = (3400.0 + 4200.0 * turbo_boost) * doppler
    ph_tb = 2.0 * np.pi * np.cumsum(f_turb) / SR
    lp_n1 = _lowpass_fft(t_noise, 420.0)
    lp_n2 = _lowpass_fft(rng.standard_normal(n_eng), 420.0)
    turbo_air = turbo_boost * (0.14 * (lp_n1 * np.cos(ph_tb) + lp_n2 * np.sin(ph_tb)) + 0.028 * np.sin(ph_tb))

    # Straight-cut F1 carbon-gearbox mesh whine (proportional to road speed!)
    f_gb = (420.0 + spd_e * 44.0) * doppler
    ph_gb = 2.0 * np.pi * np.cumsum(f_gb) / SR
    gbox = 0.055 * np.clip(spd_e / 14.0, 0.0, 1.0) * (np.sin(ph_gb) + 0.3 * np.sin(2.0 * ph_gb))

    # --- 6. SLICK TIRE-ON-ASPHALT ROAD ROAR + MONZA WIND RUSH (ACTIVE ONCE X > 10m!) ---
    out_mask = np.clip((x_e - 8.5) / 5.5, 0.0, 1.0)
    road = _bandpass_fft(rng.standard_normal(n_eng), 75.0, 880.0) * np.clip(spd_e / 32.0, 0.0, 1.3) * out_mask * 0.30
    wind = _bandpass_fft(rng.standard_normal(n_eng), 200.0, 2600.0) * (np.clip(spd_e / 42.0, 0.0, 1.1) ** 1.6) * out_mask * 0.18

    # Dry engine mix
    dry_eng = (
        starter * 0.85 +
        eng_env * shift_mod * (v6_exhaust * 0.62 * bark_boost + turbo_air + gbox) +
        overrun + shift_pops
    )
    # Apply natural high-frequency air absorption as car recedes down Monza straight in Shot 16!
    dry_eng_far = _lowpass_fft(dry_eng, 2400.0)
    dry_eng = dry_eng * (1.0 - 0.65 * u_fin) + dry_eng_far * (0.65 * u_fin)

    # --- 7. REAL ACOUSTIC CONVOLUTION REVERB (MARANELLO GARAGE -> MONZA PIT-WALL SLAP-BACK!) ---
    wet_gar_l = _fft_convolve_1d(dry_eng, ir_garage[0])
    wet_gar_r = _fft_convolve_1d(dry_eng, ir_garage[1])
    wet_trk_l = _fft_convolve_1d(dry_eng, ir_track[0])
    wet_trk_r = _fft_convolve_1d(dry_eng, ir_track[1])

    # Smooth acoustic space crossfade as Ferrari drives out the garage door at X = +10m!
    pan_arr = np.where(f_cur < 1327, 0.06, np.where(f_cur < 1393, -0.22, 0.16))
    ang = (pan_arr * 0.5 + 0.5) * (math.pi * 0.5)

    # Inside garage: rich 42% concrete hall reverb; Outdoors: crisp 26% Monza pit-wall echo!
    eng_l = (
        dry_eng * np.cos(ang) * 0.78 +
        wet_gar_l * (1.0 - out_mask) * 0.56 +
        wet_trk_l * out_mask * 0.34 +
        (road + wind) * 0.72
    ) * dist_gain
    eng_r = (
        dry_eng * np.sin(ang) * 0.78 +
        wet_gar_r * (1.0 - out_mask) * 0.56 +
        wet_trk_r * out_mask * 0.34 +
        (np.roll(road, 95) + np.roll(wind, 140)) * 0.72
    ) * dist_gain

    out_l = np.zeros(N_SAMPLES, dtype=np.float64)
    out_r = np.zeros(N_SAMPLES, dtype=np.float64)
    out_l[s_ign:s_end] = eng_l
    out_r[s_ign:s_end] = eng_r
    return out_l, out_r


# ==============================================================================
# 3. MASTER 60-SECOND SYNCHRONIZED CINEMA SOUNDTRACK GENERATOR
# ==============================================================================

def generate_soundtrack(traj, output_wav_path):
    """
    Generate complete 60.0-second 48 kHz 16-bit stereo acoustic soundtrack WAV file.
    """
    rng = np.random.default_rng(2025)
    t = np.arange(N_SAMPLES, dtype=np.float64) / SR

    # Synthesize real stereo acoustic impulse responses for Maranello Hall & Monza Pit Straight!
    ir_garage = _build_room_ir(rng, dur=1.30, rt60_lo=1.20, rt60_hi=0.42)
    ir_track = _build_room_ir(
        rng, dur=0.55, rt60_lo=0.42, rt60_hi=0.20,
        early_taps=[(0.019, 0.42, 0.16), (0.044, 0.14, 0.28), (0.072, 0.12, 0.15)]
    )

    # Separate dry indoor mechanical foley bus so ALL Scenes 1-8 sounds live in the real Maranello Hall!
    foley_l = np.zeros(N_SAMPLES, dtype=np.float64)
    foley_r = np.zeros(N_SAMPLES, dtype=np.float64)

    # --- 1. Scene 1 (Frames 6–108): Sequential Overhead Studio Light Breaker Contactors ---
    for idx in range(7):
        f_on = 6 + idx * 12
        pan = -0.35 + (idx / 6.0) * 0.70
        _add_stereo(foley_l, foley_r, _frame_to_sample(f_on), _make_breaker_relay(rng), pan=pan, gain=0.44)

    # --- 2. Scene 2 (Frames 122–262): Carbon Underfloor, Monocoque, Bulkheads & Symmetrical Ti Bolts ---
    for f_hit, heavy, pan in [(148, True, 0.0), (176, True, 0.0), (196, True, -0.25),
                              (206, True, 0.25), (222, False, -0.2), (234, False, 0.2)]:
        _add_stereo(foley_l, foley_r, _frame_to_sample(f_hit), _make_carbon_seat(rng, heavy=heavy),
                    pan=pan, gain=0.46)
    for bi in range(6):
        f_b = 224 + bi * 6
        _add_stereo(foley_l, foley_r, _frame_to_sample(f_b), _make_torque_ratchet(rng, dur=0.28),
                    pan=-0.35 if bi % 2 == 0 else 0.35, gain=0.24)

    # --- 3. Scene 3 (Frames 265–478): V6 Crank, Pistons, Live Reciprocating Whir, Heads, Turbo & Gears ---
    for ci in range(6):
        f_p = 286 + ci * 7
        _add_stereo(foley_l, foley_r, _frame_to_sample(f_p),
                    _make_titanium_lock(rng, pitch=480.0 + ci * 42.0, heavy=False),
                    pan=-0.28 if ci % 2 == 0 else 0.28, gain=0.34)
    # Live reciprocating V6 crankshaft/pistons dry precision mechanical lubrication/pumping whir (338..376)
    s_v6 = _frame_to_sample(338)
    n_v6 = _frame_to_sample(378) - s_v6
    tv = np.arange(n_v6) / SR
    v6_env = np.sin(np.pi * tv / (n_v6 / SR)) ** 1.2
    v6_whir = v6_env * (
        0.22 * _bandpass_fft(rng.standard_normal(n_v6), 240.0, 2200.0) * (0.45 + 0.55 * np.sin(2 * np.pi * 12.0 * tv)) +
        0.10 * np.sin(2 * np.pi * 78.0 * tv)
    )
    _add_stereo(foley_l, foley_r, s_v6, v6_whir, pan=0.0, gain=0.52)

    # Engine block, billet heads, wrinkle-red cam covers, turbo, headers & gearbox casing
    for f_m, p_hz, hv, is_carb in [(388, 220, True, False), (402, 310, True, False),
                                   (418, 520, False, False), (434, 640, False, False),
                                   (452, 390, False, False), (470, 140, True, True)]:
        sig_m = _make_carbon_seat(rng, heavy=hv) if is_carb else _make_titanium_lock(rng, pitch=p_hz, heavy=hv)
        _add_stereo(foley_l, foley_r, _frame_to_sample(f_m), sig_m, pan=rng.uniform(-0.3, 0.3), gain=0.40)
    # Meshed steel transmission gears dry precision gear-mesh roll (454..476)
    s_gb = _frame_to_sample(454)
    n_gb = _frame_to_sample(476) - s_gb
    tg = np.arange(n_gb) / SR
    gb_whir = np.sin(np.pi * tg / (n_gb / SR)) * (
        0.14 * _bandpass_fft(rng.standard_normal(n_gb), 850.0, 3400.0) * (0.55 + 0.45 * np.sin(2 * np.pi * 28.0 * tg)) +
        0.05 * np.sin(2 * np.pi * 620.0 * tg)
    )
    _add_stereo(foley_l, foley_r, s_gb, gb_whir, pan=0.08, gain=0.46)

    # --- 4. Scene 4 (Frames 482–648): Symmetrical Carbon Wishbones, Billet Uprights, Carbon Brakes & Steer Check ---
    for f_s, is_c, p_hz in [(498, True, 180), (514, True, 210), (534, False, 420), (552, False, 520),
                            (572, True, 260), (590, False, 580), (610, True, 290)]:
        sig_l = _make_carbon_seat(rng, heavy=False) if is_c else _make_titanium_lock(rng, pitch=p_hz, heavy=False)
        sig_r = _make_carbon_seat(rng, heavy=False) if is_c else _make_titanium_lock(rng, pitch=p_hz * 1.03, heavy=False)
        _add_stereo(foley_l, foley_r, _frame_to_sample(f_s), sig_l, pan=-0.42, gain=0.30)
        _add_stereo(foley_l, foley_r, _frame_to_sample(f_s + 1), sig_r, pan=0.42, gain=0.30)

    # Hydraulic steering articulation subtle pressurized fluid hiss (628..648)
    s_st = _frame_to_sample(628)
    n_st = _frame_to_sample(648) - s_st
    tst = np.arange(n_st) / SR
    st_hiss = np.sin(np.pi * tst / (n_st / SR)) * _bandpass_fft(rng.standard_normal(n_st), 1400.0, 5400.0) * 0.22
    _add_stereo(foley_l, foley_r, s_st, st_hiss, pan=0.0, gain=0.42)

    # --- 5. Scene 5 (Frames 650–792): Symmetrical Wheel Mount + Paoli F1 Wheel Guns + Heavy Touchdown! ---
    for fw_s in (688, 704):
        _add_stereo(foley_l, foley_r, _frame_to_sample(fw_s), _make_carbon_seat(rng, heavy=True), pan=-0.4, gain=0.34)
        _add_stereo(foley_l, foley_r, _frame_to_sample(fw_s + 1), _make_carbon_seat(rng, heavy=True), pan=0.4, gain=0.34)
    # 4 authentic Paoli F1 pneumatic wheel-nut guns!
    for fw, pan in [(726, -0.48), (728, 0.48), (736, -0.36), (738, 0.36)]:
        _add_stereo(foley_l, foley_r, _frame_to_sample(fw), _make_paoli_wheel_gun(rng, dur=0.46), pan=pan, gain=0.36)

    # Heavy chest-thumping rubber-on-concrete touchdown + Ohlins suspension oil compression at f775!
    s_td = _frame_to_sample(774)
    n_td = int(0.75 * SR)
    ttd = np.arange(n_td) / SR
    td_thud = (
        1.15 * np.exp(-ttd / 0.095) * np.sin(2 * np.pi * (46.0 * np.exp(-ttd * 2.2) + 22.0) * ttd) +
        0.52 * np.exp(-ttd / 0.036) * np.sin(2 * np.pi * 102.0 * ttd) +
        0.32 * _bandpass_fft(rng.standard_normal(n_td), 180.0, 1800.0) * np.exp(-ttd / 0.075)
    )
    _add_stereo(foley_l, foley_r, s_td, td_thud, pan=0.0, gain=0.78)

    # --- 6. Scene 6 (Frames 794–1030): Ordered Ferrari SF-24 Red Bodywork Panel Glides & Locks! ---
    panel_events = [
        (812,  0.0, True),    # Rear Diffuser
        (842,  0.0, True),    # 4-Element Carbon/Red Front Wing
        (878,  0.0, True),    # Iconic Ferrari Red Nose Cone
        (912, -0.48, True),   # Left Sculpted Sidepod
        (913,  0.48, True),   # Right Sculpted Sidepod (symmetrical!)
        (946,  0.0, True),    # Engine Cover & Carbon Airbox
        (978,  0.0, False),   # Single-Pylon Carbon/White Ferrari Rear Wing
        (1002, 0.0, False),   # Ferrari Red/Carbon Halo
        (1022, 0.0, False),   # F1 Butterfly Steering Wheel quick-release snap!
    ]
    for fp, pan, hv in panel_events:
        _add_stereo(foley_l, foley_r, _frame_to_sample(fp), _make_aero_glide_lock(rng, dur=0.68, heavy=hv),
                    pan=pan, gain=0.42)

    # --- 7. Scene 8 (Frames 1184–1204): Crisp Subtle F1 Cockpit Telemetry Boot Clicks ---
    for fc, f_hz in [(1185, 1320.0), (1192, 1760.0), (1198, 2200.0)]:
        nc = int(0.08 * SR)
        tc = np.arange(nc) / SR
        ping = np.exp(-tc / 0.018) * np.sin(2 * np.pi * f_hz * tc)
        _add_stereo(foley_l, foley_r, _frame_to_sample(fc), ping, pan=0.0, gain=0.14)

    # --- 8. Scene 9 (Frames 1273–1332): Enormous Motorized Hydraulic Garage Door Opening Rumble ---
    s_dr = _frame_to_sample(1273)
    n_dr = _frame_to_sample(1332) - s_dr
    tdr = np.arange(n_dr) / SR
    dr_env = np.minimum(1.0, tdr / 0.25) * np.clip(((n_dr / SR) - tdr) / 0.30, 0.0, 1.0)
    dr_rumble = dr_env * (
        0.42 * _bandpass_fft(rng.standard_normal(n_dr), 44.0, 210.0) +
        0.12 * _bandpass_fft(rng.standard_normal(n_dr), 420.0, 1350.0)
    )
    _add_stereo(foley_l, foley_r, s_dr, dr_rumble, pan=0.0, gain=0.46)

    # Convolve ALL indoor mechanical foley with the authentic Maranello Concrete Assembly Bay IR!
    wet_f_l = _fft_convolve_1d(foley_l, ir_garage[0])
    wet_f_r = _fft_convolve_1d(foley_r, ir_garage[1])
    buf_l = foley_l * 0.78 + wet_f_l * 0.44
    buf_r = foley_r * 0.78 + wet_f_r * 0.44

    # --- 9. Quiet Real Room Ambience + Subtle Luxury Dark Sub-Bass Cinema Pulse (Scenes 1–7 -> Dead Silence for S8!) ---
    room_noise = _bandpass_fft(rng.standard_normal(N_SAMPLES), 38.0, 240.0) * 0.036
    indoor_env = np.clip((55.5 - t) / 2.2, 0.0, 1.0)
    outdoor_env = np.clip((t - 53.2) / 2.0, 0.0, 1.0)
    outdoor_air = _bandpass_fft(rng.standard_normal(N_SAMPLES), 160.0, 1500.0) * 0.042 * outdoor_env

    # Subtle expensive cinema sub-drone (D1=36.7Hz + A1=55.0Hz, fades cleanly to silence at 48.2s right before ignition!)
    bed_env = np.clip(t / 2.5, 0.0, 1.0) * np.clip((48.6 - t) / 1.4, 0.0, 1.0)
    breathe = 0.75 + 0.25 * np.sin(2.0 * np.pi * 0.125 * t)
    sub_bed = bed_env * breathe * (
        0.042 * np.sin(2.0 * np.pi * 36.71 * t) +
        0.026 * np.sin(2.0 * np.pi * 55.00 * t + 0.4) +
        0.014 * np.sin(2.0 * np.pi * 73.42 * t + 1.1)
    )
    buf_l += (room_noise * indoor_env) + outdoor_air + sub_bed
    buf_r += (np.roll(room_noise, 210) * indoor_env) + np.roll(outdoor_air, 330) + sub_bed

    # --- 10. Scenes 8 & 9: Physically Modeled Ferrari 1.6L V6 Turbo-Hybrid Acoustic Engine! ---
    eng_l, eng_r = _synthesize_f1_v6_hybrid_engine(traj, rng, ir_garage, ir_track)
    buf_l += eng_l
    buf_r += eng_r

    # Clean Cinema Master Limiter & Fade In/Out (-1.0 dBFS broadcast headroom)
    fade_in = np.linspace(0.0, 1.0, int(0.30 * SR))
    fade_out = np.linspace(1.0, 0.0, int(0.65 * SR))
    buf_l[:len(fade_in)] *= fade_in
    buf_r[:len(fade_in)] *= fade_in
    buf_l[-len(fade_out):] *= fade_out
    buf_r[-len(fade_out):] *= fade_out

    buf_l = np.tanh(buf_l * 1.18)
    buf_r = np.tanh(buf_r * 1.18)
    peak = max(1e-6, float(np.max(np.abs(buf_l))), float(np.max(np.abs(buf_r))))
    norm = 0.90 / peak
    buf_l *= norm
    buf_r *= norm

    stereo = np.empty((N_SAMPLES, 2), dtype=np.int16)
    stereo[:, 0] = np.clip(buf_l * 32767.0, -32768, 32767).astype(np.int16)
    stereo[:, 1] = np.clip(buf_r * 32767.0, -32768, 32767).astype(np.int16)

    os.makedirs(os.path.dirname(os.path.abspath(output_wav_path)), exist_ok=True)
    with wave.open(output_wav_path, 'wb') as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(stereo.tobytes())

    print(f"[audio_design] Generated 48kHz stereo physically-modeled soundtrack: {output_wav_path} ({DURATION:.1f}s)")
    return output_wav_path
