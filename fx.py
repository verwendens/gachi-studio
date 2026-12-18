"""Studio DSP effects chain (pure NumPy/SciPy) for Gachi Studio clips.

All effects render to standard 44.1 kHz stereo float32 arrays so processed clips
embed natively as standard assets inside upstream-compatible .gachi (v1) archives.
"""
import math

import numpy as np
from scipy.signal import butter, lfilter, sosfilt

from audio import RATE


def _to_stereo(data):
    arr = np.asarray(data, dtype=np.float32)
    if arr.ndim == 1:
        return np.stack([arr, arr], axis=1)
    return arr.copy()


def apply_fade(data, in_ms=0.0, out_ms=0.0):
    out = _to_stereo(data)
    fi = min(len(out) // 2, int(max(0.0, float(in_ms)) * 0.001 * RATE))
    fo = min(len(out) // 2, int(max(0.0, float(out_ms)) * 0.001 * RATE))
    if fi > 1:
        out[:fi] *= (0.5 * (1.0 - np.cos(np.linspace(0.0, np.pi, fi, dtype=np.float32))))[:, None]
    if fo > 1:
        out[-fo:] *= (0.5 * (1.0 + np.cos(np.linspace(0.0, np.pi, fo, dtype=np.float32))))[:, None]
    return out


def apply_pan(data, pan=0.0, width=1.0):
    """Constant-power stereo pan (-1 left .. +1 right) and mid/side width (0..2)."""
    out = _to_stereo(data)
    if abs(width - 1.0) > 1e-4:
        mid = 0.5 * (out[:, 0] + out[:, 1])
        side = 0.5 * (out[:, 0] - out[:, 1]) * float(width)
        out[:, 0] = mid + side
        out[:, 1] = mid - side
    pan = max(-1.0, min(1.0, float(pan)))
    if abs(pan) > 1e-4:
        angle = (pan + 1.0) * 0.25 * math.pi
        g_l = math.cos(angle) * math.sqrt(2.0)
        g_r = math.sin(angle) * math.sqrt(2.0)
        # Blend gently toward mono before panning so centered vocals pan cleanly
        mono = 0.5 * (out[:, 0] + out[:, 1])
        mix = abs(pan) * 0.65
        l_src = out[:, 0] * (1.0 - mix) + mono * mix
        r_src = out[:, 1] * (1.0 - mix) + mono * mix
        out[:, 0] = l_src * g_l
        out[:, 1] = r_src * g_r
    return out


def apply_filter(data, hp_hz=None, lp_hz=None, order=2):
    """Apply crisp Butterworth high-pass and/or low-pass filtering."""
    out = _to_stereo(data)
    nyq = RATE * 0.5
    if hp_hz is not None and 15.0 < float(hp_hz) < nyq * 0.92:
        sos = butter(int(order), float(hp_hz) / nyq, btype='highpass', output='sos')
        out[:, 0] = sosfilt(sos, out[:, 0]).astype(np.float32)
        out[:, 1] = sosfilt(sos, out[:, 1]).astype(np.float32)
    if lp_hz is not None and 80.0 < float(lp_hz) < nyq * 0.95:
        sos = butter(int(order), float(lp_hz) / nyq, btype='lowpass', output='sos')
        out[:, 0] = sosfilt(sos, out[:, 0]).astype(np.float32)
        out[:, 1] = sosfilt(sos, out[:, 1]).astype(np.float32)
    return out


def apply_filter_sweep(data, lp_sweep=None, hp_sweep=None, order=2):
    """Time-varying crossfaded filter sweep for smooth EDM risers."""
    out = _to_stereo(data)
    n = len(out)
    if n < 512:
        return out
    steps = 12
    hop = max(256, n // steps)
    acc = np.zeros_like(out)
    norm = np.zeros(n, dtype=np.float32)
    for k in range(steps + 1):
        center = min(n, k * hop)
        start = max(0, center - hop)
        end = min(n, center + hop)
        if end - start < 64:
            continue
        frac = k / float(steps)
        lp = (lp_sweep[0] * ((lp_sweep[1] / max(lp_sweep[0], 50.0)) ** frac)) if lp_sweep else None
        hp = (hp_sweep[0] * ((hp_sweep[1] / max(hp_sweep[0], 20.0)) ** frac)) if hp_sweep else None
        filtered = apply_filter(out[start:end], hp_hz=hp, lp_hz=lp, order=order)
        w = np.hanning(end - start).astype(np.float32)
        acc[start:end] += filtered * w[:, None]
        norm[start:end] += w
    mask = norm > 1e-5
    out[mask] = acc[mask] / norm[mask, None]
    return out


def apply_drive(data, amount=2.0, mix=1.0, tone_hz=None):
    """Warm tanh soft-clip saturation for punchy, present hype shouts and slaps."""
    out = _to_stereo(data)
    amt = max(0.5, float(amount))
    norm_factor = math.tanh(amt)
    wet = np.tanh(out * amt) / max(norm_factor, 1e-4)
    if tone_hz:
        wet = apply_filter(wet, lp_hz=tone_hz, order=1)
    m = max(0.0, min(1.0, float(mix)))
    return (out * (1.0 - m) + wet * m).astype(np.float32)


def apply_compress(data, threshold_db=-16.0, ratio=4.0, makeup_db=0.0, ceiling_db=-1.0):
    """Fast punchy vocal/drum compressor + transparent soft ceiling limiter."""
    out = _to_stereo(data)
    if not len(out):
        return out
    # Fast peak envelope via block-smoothed absolute amplitude (5ms attack, 45ms release)
    mono_abs = np.max(np.abs(out), axis=1)
    win = max(1, int(0.008 * RATE))
    kernel = np.ones(win, dtype=np.float32) / win
    env = np.convolve(mono_abs, kernel, mode='same')
    # Smooth release tail via 1-pole IIR
    rel_a = math.exp(-1.0 / (0.045 * RATE))
    env = lfilter([1.0 - rel_a], [1.0, -rel_a], np.maximum(env, mono_abs * 0.7)).astype(np.float32)
    env_db = 20.0 * np.log10(np.maximum(env, 1e-6))
    over = np.maximum(0.0, env_db - float(threshold_db))
    gain_red_db = over * (1.0 - 1.0 / max(1.0, float(ratio)))
    gain_lin = (10.0 ** ((float(makeup_db) - gain_red_db) / 20.0)).astype(np.float32)
    out = out * gain_lin[:, None]

    # Transparent soft-knee ceiling protection
    ceil = 10.0 ** (float(ceiling_db) / 20.0)
    pk = float(np.max(np.abs(out)))
    if pk > ceil:
        # Soft-saturate only peaks above 0.85 * ceiling
        knee = ceil * 0.82
        mag = np.abs(out)
        excess = np.maximum(0.0, mag - knee)
        limited = knee + (ceil - knee) * np.tanh(excess / max(ceil - knee, 1e-4))
        out = np.sign(out) * np.where(mag > knee, limited, mag)
    return out.astype(np.float32)


def _comb_filter(x, delay_samples, feedback, damp=0.35):
    """Fast vectorized block-exact feedback comb filter with HF damping."""
    n = len(x)
    d = max(1, int(delay_samples))
    y = np.zeros(n, dtype=np.float32)
    fb = float(feedback)
    dm = float(damp)
    # Process in chunks of delay length d — pure NumPy vector ops (super fast!)
    y[:min(d, n)] = x[:min(d, n)]
    prev_tail = np.zeros(d, dtype=np.float32)
    for start in range(d, n, d):
        end = min(n, start + d)
        seg_len = end - start
        delayed = y[start - d:start - d + seg_len]
        # Simple 1-tap HF low-pass damping across delay line
        damped = delayed * (1.0 - dm) + prev_tail[:seg_len] * dm
        prev_tail[:seg_len] = damped
        y[start:end] = x[start:end] + fb * damped
    return y


def _allpass_filter(x, delay_samples, gain=0.5):
    n = len(x)
    d = max(1, int(delay_samples))
    y = np.zeros(n, dtype=np.float32)
    buf = np.zeros(n, dtype=np.float32)
    g = float(gain)
    buf[:min(d, n)] = x[:min(d, n)]
    y[:min(d, n)] = -g * x[:min(d, n)]
    for start in range(d, n, d):
        end = min(n, start + d)
        seg_len = end - start
        delayed = buf[start - d:start - d + seg_len]
        buf[start:end] = x[start:end] + g * delayed
        y[start:end] = delayed - g * buf[start:end]
    return y


def apply_reverb(data, mix=0.32, decay=1.4, damp=0.35, predelay_ms=18.0, hp_hz=220.0, lp_hz=7500.0, tail_sec=None):
    """Lush stereo hall/dungeon reverb using decorrelated L/R Schroeder-Moorer banks."""
    src = _to_stereo(data)
    decay = max(0.2, min(4.5, float(decay)))
    tail = float(tail_sec) if tail_sec is not None else min(3.2, decay * 1.15)
    pad = int(tail * RATE)
    padded = np.pad(src, ((0, pad), (0, 0)))

    predelay = int(max(0.0, float(predelay_ms)) * 0.001 * RATE)
    wet_in = np.zeros_like(padded)
    if predelay < len(padded):
        wet_in[predelay:] = padded[:len(padded) - predelay]

    # Decorrelated prime comb delays (ms) for rich wide stereo image
    delays_l = [29.7, 37.1, 41.1, 43.7, 53.3, 61.7]
    delays_r = [31.3, 38.9, 43.1, 46.3, 55.7, 64.1]

    wet = np.zeros_like(padded)
    mono_in = 0.5 * (wet_in[:, 0] + wet_in[:, 1])
    for ch, d_list in enumerate((delays_l, delays_r)):
        ch_acc = np.zeros(len(padded), dtype=np.float32)
        in_sig = 0.65 * mono_in + 0.35 * wet_in[:, ch]
        for d_ms in d_list:
            d_samp = int(d_ms * 0.001 * RATE)
            # RT60 feedback coefficient
            fb = min(0.92, 10.0 ** (-3.0 * (d_ms * 0.001) / decay))
            ch_acc += _comb_filter(in_sig, d_samp, fb, damp=damp)
        ch_acc /= len(d_list)
        # 2 stereo allpass diffusers
        ch_acc = _allpass_filter(ch_acc, int((5.1 + ch * 0.7) * 0.001 * RATE), 0.5)
        ch_acc = _allpass_filter(ch_acc, int((1.9 + ch * 0.4) * 0.001 * RATE), 0.5)
        wet[:, ch] = ch_acc

    wet = apply_filter(wet, hp_hz=hp_hz, lp_hz=lp_hz, order=2)
    m = max(0.0, min(1.0, float(mix)))
    # Preserve dry punch while adding lush stereo wet tail
    out = padded * (1.0 - m * 0.45) + wet * (m * 1.45)
    # Trim very quiet tail end below -65 dB to keep assets tidy
    peak = float(np.max(np.abs(out))) if len(out) else 0.0
    if peak > 1e-6:
        nz = np.flatnonzero(np.max(np.abs(out), axis=1) >= peak * 0.0008)
        if len(nz):
            keep = min(len(out), max(len(src), int(nz[-1]) + int(0.05 * RATE)))
            out = out[:keep]
    return apply_fade(out, in_ms=0.0, out_ms=25.0)


def apply_delay(data, beats=0.5, ms=None, bpm=120.0, feedback=0.38, mix=0.32,
                ping_pong=True, hp_hz=350.0, lp_hz=5000.0, taps=6):
    """Tempo-synced stereo or ping-pong echo with warm filtered repeats."""
    src = _to_stereo(data)
    delay_sec = (float(ms) * 0.001) if ms is not None else (float(beats) * 60.0 / max(float(bpm), 30.0))
    d_samp = max(1, int(delay_sec * RATE))
    n_taps = max(1, min(12, int(taps)))
    fb = max(0.05, min(0.85, float(feedback)))
    pad = d_samp * n_taps
    out = np.pad(src, ((0, pad), (0, 0)))

    tap_audio = apply_filter(src, hp_hz=hp_hz, lp_hz=lp_hz, order=1)
    if ping_pong:
        mono = 0.5 * (tap_audio[:, 0] + tap_audio[:, 1])
    m = max(0.0, min(1.0, float(mix)))
    gain = m
    for k in range(1, n_taps + 1):
        if gain < 0.015:
            break
        start = k * d_samp
        end = min(len(out), start + len(src))
        seg_len = end - start
        if ping_pong:
            # Alternate Left / Right smoothly
            pan_l = 0.85 if (k % 2 == 1) else 0.25
            pan_r = 0.25 if (k % 2 == 1) else 0.85
            out[start:end, 0] += mono[:seg_len] * (gain * pan_l)
            out[start:end, 1] += mono[:seg_len] * (gain * pan_r)
        else:
            out[start:end] += tap_audio[:seg_len] * gain
        # Darken each repeat slightly
        if not ping_pong:
            tap_audio = apply_filter(tap_audio, lp_hz=lp_hz, order=1)
        gain *= fb

    peak = float(np.max(np.abs(out))) if len(out) else 0.0
    if peak > 1e-6:
        nz = np.flatnonzero(np.max(np.abs(out), axis=1) >= peak * 0.001)
        if len(nz):
            keep = min(len(out), max(len(src), int(nz[-1]) + int(0.05 * RATE)))
            out = out[:keep]
    return apply_fade(out, in_ms=0.0, out_ms=20.0)


def apply_preverb(data, swell_sec=0.85, decay=1.4, mix=0.55, hp_hz=350.0, lp_hz=6500.0):
    """Classic ghostly reverse-reverb swell leading INTO the vocal attack."""
    src = _to_stereo(data)
    rev_src = src[::-1].copy()
    wet_rev = apply_reverb(rev_src, mix=0.95, decay=decay, hp_hz=hp_hz, lp_hz=lp_hz, tail_sec=swell_sec)
    # Reverse back so the tail swells BEFORE the attack!
    pre = wet_rev[len(src):][::-1].copy()
    pre = apply_fade(pre, in_ms=min(250.0, swell_sec * 350.0), out_ms=8.0) * float(mix)
    return np.concatenate([pre, src], axis=0).astype(np.float32)


def apply_riser(data, semitones=12.0, lp_start=550.0, lp_end=14000.0, curve=1.6):
    """Turn a sustained vocal clip into an EDM pitch-rising, filter-opening crescendo swell."""
    src = _to_stereo(data)
    n = len(src)
    if n < 512:
        return src
    # Compute smooth instantaneous playback rate rising by `semitones` from start to end
    t = np.linspace(0.0, 1.0, n, dtype=np.float64)
    ratio_end = 2.0 ** (float(semitones) / 12.0)
    rates = ratio_end ** t
    # Normalize phase trajectory so we traverse the source evenly (looping cleanly via ping-pong if needed)
    phase = np.cumsum(rates)
    phase = (phase - phase[0]) / max(phase[-1] - phase[0], 1e-6) * (n - 1)
    # Use smooth ping-pong index to avoid wrap clicks if phase moves fast
    idx = np.clip(phase, 0.0, n - 1.001)
    i0 = idx.astype(np.int64)
    frac = (idx - i0).astype(np.float32)[:, None]
    out = src[i0] * (1.0 - frac) + src[np.minimum(i0 + 1, n - 1)] * frac
    # Filter sweep opening from dark/distant to bright/piercing
    out = apply_filter_sweep(out, lp_sweep=[float(lp_start), float(lp_end)], order=2)
    # Exponential volume crescendo + crisp cut at the cliff
    env = (0.08 + 0.92 * (t ** float(curve))).astype(np.float32)
    out = out * env[:, None]
    return apply_fade(out, in_ms=120.0, out_ms=25.0)


def apply_fx_chain(data, chain, bpm=120.0):
    """Run an ordered list of FX dicts on a stereo audio array.
    Returns (processed_array, pre_offset_sec) where pre_offset_sec > 0 if preverb prepended audio."""
    out = _to_stereo(data)
    pre_offset = 0.0
    for fx in chain or []:
        kind = str(fx.get('type', '')).lower()
        if kind == 'reverse':
            out = out[::-1].copy()
        elif kind == 'fade':
            out = apply_fade(out, in_ms=fx.get('in_ms', 0.0), out_ms=fx.get('out_ms', 0.0))
        elif kind == 'pan':
            out = apply_pan(out, pan=fx.get('pan', 0.0), width=fx.get('width', 1.0))
        elif kind == 'filter':
            out = apply_filter(out, hp_hz=fx.get('hp_hz'), lp_hz=fx.get('lp_hz'), order=fx.get('order', 2))
        elif kind == 'sweep':
            out = apply_filter_sweep(out, lp_sweep=fx.get('lp_sweep'), hp_sweep=fx.get('hp_sweep'), order=fx.get('order', 2))
        elif kind == 'drive':
            out = apply_drive(out, amount=fx.get('amount', 2.0), mix=fx.get('mix', 1.0), tone_hz=fx.get('tone_hz'))
        elif kind == 'compress':
            out = apply_compress(
                out,
                threshold_db=fx.get('threshold_db', -16.0),
                ratio=fx.get('ratio', 4.0),
                makeup_db=fx.get('makeup_db', 0.0),
                ceiling_db=fx.get('ceiling_db', -1.0),
            )
        elif kind == 'reverb':
            out = apply_reverb(
                out,
                mix=fx.get('mix', 0.32),
                decay=fx.get('decay', 1.4),
                damp=fx.get('damp', 0.35),
                predelay_ms=fx.get('predelay_ms', 18.0),
                hp_hz=fx.get('hp_hz', 220.0),
                lp_hz=fx.get('lp_hz', 7500.0),
                tail_sec=fx.get('tail_sec'),
            )
        elif kind == 'delay':
            out = apply_delay(
                out,
                beats=fx.get('beats', 0.5),
                ms=fx.get('ms'),
                bpm=bpm,
                feedback=fx.get('feedback', 0.38),
                mix=fx.get('mix', 0.32),
                ping_pong=fx.get('ping_pong', True),
                hp_hz=fx.get('hp_hz', 350.0),
                lp_hz=fx.get('lp_hz', 5000.0),
                taps=fx.get('taps', 6),
            )
        elif kind == 'preverb':
            before_len = len(out)
            out = apply_preverb(
                out,
                swell_sec=fx.get('swell_sec', 0.8),
                decay=fx.get('decay', 1.4),
                mix=fx.get('mix', 0.55),
                hp_hz=fx.get('hp_hz', 350.0),
                lp_hz=fx.get('lp_hz', 6500.0),
            )
            pre_offset += (len(out) - before_len) / RATE
        elif kind == 'riser':
            out = apply_riser(
                out,
                semitones=fx.get('semitones', 12.0),
                lp_start=fx.get('lp_start', 550.0),
                lp_end=fx.get('lp_end', 14000.0),
                curve=fx.get('curve', 1.6),
            )
        else:
            raise ValueError(f'Неизвестный тип FX: {kind!r}')
    return out.astype(np.float32), pre_offset
