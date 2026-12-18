"""Audio analysis utilities for agent-driven Gachi Studio remixing."""
from pathlib import Path
import math
import re

import numpy as np

from audio import Asset, RATE

_NOTE_NAMES = ('C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B')
_NOTE_MAP = {
    'C': 0, 'C#': 1, 'DB': 1, 'D': 2, 'D#': 3, 'EB': 3, 'E': 4, 'FB': 4, 'E#': 5,
    'F': 5, 'F#': 6, 'GB': 6, 'G': 7, 'G#': 8, 'AB': 8, 'A': 9, 'A#': 10, 'BB': 10,
    'B': 11, 'CB': 11, 'B#': 0,
}
_NOTE_RE = re.compile(r'^\s*([A-Ga-g])([#bB]?)(-?\d+)\s*$')

# Krumhansl-Schmuckler key profiles
_MAJOR_PROFILE = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
_MINOR_PROFILE = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])


def db(linear):
    return float(20.0 * math.log10(max(float(linear), 1e-12)))


def rms_db(data):
    arr = np.asarray(data, dtype=np.float32)
    if not arr.size:
        return -120.0
    return db(math.sqrt(float(np.mean(arr * arr))))


def peak_db(data):
    arr = np.asarray(data, dtype=np.float32)
    if not arr.size:
        return -120.0
    return db(float(np.max(np.abs(arr))))


def note_to_midi(value):
    if isinstance(value, (int, float, np.integer, np.floating)):
        return float(value)
    match = _NOTE_RE.match(str(value))
    if not match:
        raise ValueError(f'Некорректное обозначение ноты: {value!r}')
    letter, accidental, octave = match.groups()
    key = letter.upper() + accidental.upper()
    semitone = _NOTE_MAP[key]
    oct_num = int(octave)
    if key == 'CB':
        oct_num -= 1
    elif key == 'B#':
        oct_num += 1
    return float((oct_num + 1) * 12 + semitone)


def midi_to_note(midi):
    if midi is None or not math.isfinite(midi):
        return None
    n = int(round(midi))
    return f'{_NOTE_NAMES[n % 12]}{n // 12 - 1}'


def hz_to_midi(hz):
    if hz is None or hz <= 0 or not math.isfinite(hz):
        return None
    return float(69.0 + 12.0 * math.log2(hz / 440.0))


def _to_mono(data):
    arr = np.asarray(data, dtype=np.float32)
    return arr.mean(axis=1) if arr.ndim == 2 else arr


def stereo_stats(data):
    arr = np.asarray(data, dtype=np.float32)
    if arr.ndim != 2 or arr.shape[1] != 2 or not len(arr):
        return {'is_stereo': False, 'fast_stem_viable': False, 'side_mid_db': -120.0}
    mid = 0.5 * (arr[:, 0] + arr[:, 1])
    side = 0.5 * (arr[:, 0] - arr[:, 1])
    mid_e = float(np.mean(mid * mid))
    side_e = float(np.mean(side * side))
    probe = arr[::max(1, len(arr) // 20000)]
    diff_e = float(np.mean((probe[:, 0] - probe[:, 1]) ** 2))
    total_e = float(np.mean(probe ** 2))
    viable = diff_e >= max(1e-12, 0.0001 * total_e)
    ratio_db = db(math.sqrt(side_e / max(mid_e, 1e-12)))
    return {
        'is_stereo': viable,
        'fast_stem_viable': bool(viable),
        'side_mid_db': round(ratio_db, 2),
    }


def _resample_for_analysis(mono, target_sr=22050):
    import librosa
    if RATE == target_sr:
        return mono.astype(np.float32, copy=False), target_sr
    y = librosa.resample(mono.astype(np.float32, copy=False), orig_sr=RATE, target_sr=target_sr)
    return y, target_sr


def _detect_pitch_stats(mono, sr, fmin=65.0, fmax=650.0, hop_length=256):
    import librosa
    if len(mono) < 1024:
        return {'voiced_ratio': 0.0, 'median_hz': None, 'median_midi': None, 'note': None, 'best_tonal_slice': None}
    try:
        f0, voiced_flag, voiced_prob = librosa.pyin(
            mono, fmin=fmin, fmax=fmax, sr=sr, frame_length=2048, hop_length=hop_length
        )
    except Exception:
        return {'voiced_ratio': 0.0, 'median_hz': None, 'median_midi': None, 'note': None, 'best_tonal_slice': None}
    valid = np.isfinite(f0) & (voiced_flag if voiced_flag is not None else True)
    voiced_ratio = float(np.mean(valid)) if len(valid) else 0.0
    if not np.any(valid):
        return {
            'voiced_ratio': round(voiced_ratio, 3),
            'median_hz': None,
            'median_midi': None,
            'note': None,
            'best_tonal_slice': None,
        }
    hz_vals = f0[valid]
    median_hz = float(np.median(hz_vals))
    median_midi = hz_to_midi(median_hz)

    # Locate the longest pitch-stable voiced vowel/segment (within +/- 1.5 semitones of local pitch)
    best_slice = None
    best_score = 0.0
    midi_track = np.full(len(f0), np.nan, dtype=np.float64)
    midi_track[valid] = 69.0 + 12.0 * np.log2(f0[valid] / 440.0)
    run_start = None
    for i in range(len(midi_track) + 1):
        in_run = False
        if i < len(midi_track) and math.isfinite(midi_track[i]):
            if run_start is None:
                run_start = i
                in_run = True
            else:
                ref = float(np.median(midi_track[run_start:i]))
                if abs(midi_track[i] - ref) <= 1.5:
                    in_run = True
        if not in_run and run_start is not None:
            run_len = i - run_start
            dur = run_len * hop_length / sr
            if dur >= 0.08:
                seg_prob = float(np.mean(voiced_prob[run_start:i])) if voiced_prob is not None else 1.0
                seg_std = float(np.std(midi_track[run_start:i]))
                score = dur * seg_prob / (0.25 + seg_std)
                if score > best_score:
                    best_score = score
                    seg_midi = float(np.median(midi_track[run_start:i]))
                    best_slice = {
                        'start': round(run_start * hop_length / sr, 3),
                        'end': round(i * hop_length / sr, 3),
                        'duration': round(dur, 3),
                        'midi': round(seg_midi, 2),
                        'note': midi_to_note(seg_midi),
                    }
            run_start = i if (i < len(midi_track) and math.isfinite(midi_track[i])) else None

    return {
        'voiced_ratio': round(voiced_ratio, 3),
        'median_hz': round(median_hz, 2),
        'median_midi': round(median_midi, 2),
        'note': midi_to_note(median_midi),
        'best_tonal_slice': best_slice,
    }


def analyze_sample(asset, key=None, threshold_db=-32.0):
    """Analyze a voice/FX sample for trimming, slicing, loudness, and tonal pitch."""
    import librosa

    mono = _to_mono(asset.data)
    peak = float(np.max(np.abs(mono))) if len(mono) else 0.0
    win = max(1, int(RATE * 0.01))
    # Envelope via RMS in 10ms hops
    hop = max(1, win // 2)
    n_frames = max(1, (len(mono) - win) // hop + 1)
    env = np.empty(n_frames, dtype=np.float32)
    for i in range(n_frames):
        seg = mono[i * hop:i * hop + win]
        env[i] = math.sqrt(float(np.mean(seg * seg))) if len(seg) else 0.0
    env_peak = float(np.max(env)) if len(env) else 0.0
    thresh = env_peak * (10.0 ** (threshold_db / 20.0))
    above = np.flatnonzero(env >= max(thresh, 1e-6))
    if len(above):
        pad_sec = 0.01
        active_start = max(0.0, above[0] * hop / RATE - pad_sec)
        active_end = min(asset.seconds, (above[-1] * hop + win) / RATE + pad_sec)
    else:
        active_start, active_end = 0.0, asset.seconds

    y, sr = _resample_for_analysis(mono, target_sr=22050)
    a_start_s = int(round(active_start * sr))
    a_end_s = max(a_start_s + 1, int(round(active_end * sr)))
    pitch = _detect_pitch_stats(y[a_start_s:a_end_s], sr)
    if pitch['best_tonal_slice'] is not None:
        s0 = max(0.0, pitch['best_tonal_slice']['start'] + active_start)
        s1 = min(asset.seconds, pitch['best_tonal_slice']['end'] + active_start)
        pitch['best_tonal_slice']['start'] = round(s0, 3)
        pitch['best_tonal_slice']['end'] = round(s1, 3)
        pitch['best_tonal_slice']['duration'] = round(max(0.0, s1 - s0), 3)

    # Split into syllable/phrase sub-segments
    intervals = librosa.effects.split(y, top_db=26, frame_length=1024, hop_length=256)
    segments = []
    for s0, s1 in intervals:
        t0 = max(0.0, s0 / sr)
        t1 = min(asset.seconds, s1 / sr)
        if t1 - t0 < 0.04:
            continue
        f0_idx, f1_idx = int(t0 * RATE), int(t1 * RATE)
        seg_data = asset.data[f0_idx:f1_idx]
        seg_pitch = _detect_pitch_stats(y[s0:s1], sr) if (t1 - t0) >= 0.09 else {}
        segments.append({
            'start': round(t0, 3),
            'end': round(t1, 3),
            'duration': round(t1 - t0, 3),
            'rms_db': round(rms_db(seg_data), 2),
            'midi': seg_pitch.get('median_midi'),
            'note': seg_pitch.get('note'),
        })

    return {
        'key': key or asset.name,
        'name': asset.name,
        'duration': round(asset.seconds, 3),
        'peak_db': round(db(peak), 2),
        'rms_db': round(rms_db(asset.data), 2),
        'active_start': round(active_start, 3),
        'active_end': round(active_end, 3),
        'active_duration': round(max(0.001, active_end - active_start), 3),
        'pitch': pitch,
        'segments': segments,
    }


def _estimate_key(y, sr):
    import librosa
    chroma = librosa.feature.chroma_cqt(y=y, sr=sr)
    vec = np.mean(chroma, axis=1)
    if not np.any(vec):
        return {'key': None, 'confidence': 0.0, 'top_keys': []}
    scores = []
    for root in range(12):
        maj = np.roll(_MAJOR_PROFILE, root)
        mn = np.roll(_MINOR_PROFILE, root)
        c_maj = float(np.corrcoef(vec, maj)[0, 1])
        c_min = float(np.corrcoef(vec, mn)[0, 1])
        scores.append((c_maj, f'{_NOTE_NAMES[root]} major'))
        scores.append((c_min, f'{_NOTE_NAMES[root]} minor'))
    scores.sort(reverse=True)
    return {
        'key': scores[0][1],
        'confidence': round(scores[0][0], 3),
        'top_keys': [{'key': k, 'score': round(s, 3)} for s, k in scores[:3]],
    }


def _extract_melody_notes(y, sr, bpm, beat_offset, max_notes=256):
    import librosa
    from scipy.signal import medfilt

    y_harm = librosa.effects.harmonic(y, margin=2.0)
    hop = 512
    f0, voiced_flag, voiced_prob = librosa.pyin(
        y_harm, fmin=80.0, fmax=1200.0, sr=sr, frame_length=2048, hop_length=hop
    )
    if f0 is None or not len(f0):
        return []
    valid = np.isfinite(f0) & (voiced_flag if voiced_flag is not None else True)
    midi = np.full(len(f0), -1, dtype=np.int32)
    midi[valid] = np.rint(69.0 + 12.0 * np.log2(f0[valid] / 440.0)).astype(np.int32)
    # 3-frame median filter on voiced runs to eliminate single-frame octave glitches
    if len(midi) >= 3:
        smoothed = medfilt(midi, kernel_size=3).astype(np.int32)
        midi = np.where(valid, smoothed, -1)

    notes = []
    sec_per_beat = 60.0 / max(bpm, 30.0)
    i = 0
    while i < len(midi):
        if midi[i] < 0:
            i += 1
            continue
        pitch = int(midi[i])
        j = i + 1
        while j < len(midi) and midi[j] == pitch:
            j += 1
        t0 = i * hop / sr
        t1 = j * hop / sr
        dur = t1 - t0
        if dur >= 0.07:
            conf = float(np.mean(voiced_prob[i:j])) if voiced_prob is not None else 1.0
            beat_pos = (t0 - beat_offset) / sec_per_beat
            notes.append({
                'start': round(t0, 3),
                'end': round(t1, 3),
                'duration': round(dur, 3),
                'beat': round(beat_pos, 2),
                'beats': round(dur / sec_per_beat, 2),
                'midi': pitch,
                'note': midi_to_note(pitch),
                'confidence': round(conf, 2),
            })
        i = j
    return notes[:max_notes]


def _vocal_band_ratio(stereo_chunk):
    if len(stereo_chunk) < 256:
        return 0.0
    mid = 0.5 * (stereo_chunk[:, 0] + stereo_chunk[:, 1])
    spec = np.abs(np.fft.rfft(mid * np.hanning(len(mid)))) ** 2
    total = float(np.sum(spec))
    if total <= 1e-12:
        return 0.0
    freqs = np.fft.rfftfreq(len(mid), 1.0 / RATE)
    mask = (freqs >= 250.0) & (freqs <= 3500.0)
    return float(np.sum(spec[mask]) / total)


def detect_sections(asset, top_db=42.0, min_gap_sec=0.7):
    """Detect modular sections/variations separated by pauses (common in game OSTs)."""
    import librosa
    mono = _to_mono(asset.data)
    intervals = librosa.effects.split(mono, top_db=top_db, frame_length=4096, hop_length=1024)
    merged = []
    for s0, s1 in intervals:
        if merged and (s0 - merged[-1][1]) / RATE < min_gap_sec:
            merged[-1][1] = int(s1)
        else:
            merged.append([int(s0), int(s1)])
    sections = []
    w = max(1, int(0.005 * RATE))
    for i, (s0, s1) in enumerate(merged):
        seg = mono[s0:min(len(mono), s0 + int(2.0 * RATE))]
        rms = np.array([math.sqrt(float(np.mean(seg[j:j + w] ** 2))) for j in range(0, max(1, len(seg) - w), w)])
        thr = max(0.015, 0.12 * float(np.max(rms))) if len(rms) else 0.015
        hits = np.flatnonzero(rms >= thr)
        origin = (s0 + (int(hits[0]) * w if len(hits) else 0)) / RATE
        end_sec = s1 / RATE
        gap_before = round(origin - (merged[i - 1][1] / RATE), 3) if i > 0 else 0.0
        sections.append({
            'index': i + 1,
            'origin': round(origin, 3),
            'end': round(end_sec, 3),
            'duration': round(max(0.0, end_sec - origin), 3),
            'gap_before': gap_before,
        })
    return sections


def analyze_track(asset_or_path, extract_melody=True, bpm_hint=None, max_notes=256):
    """Deep rhythmic, structural, harmonic, and melodic analysis of a song/sample."""
    import librosa

    asset = asset_or_path if isinstance(asset_or_path, Asset) else Asset.load(asset_or_path)
    mono = _to_mono(asset.data)
    y, sr = _resample_for_analysis(mono, target_sr=22050)

    # Rhythm / BPM / Beats / Onsets
    onset_env = librosa.onset.onset_strength(y=y, sr=sr, hop_length=512)
    tempo_raw, beat_frames = librosa.beat.beat_track(
        onset_envelope=onset_env, sr=sr, hop_length=512,
        start_bpm=float(bpm_hint) if bpm_hint else 120.0, trim=False
    )
    bpm = float(np.atleast_1d(tempo_raw)[0])
    if not math.isfinite(bpm) or bpm < 30.0:
        bpm = float(bpm_hint or 120.0)
    beat_times = librosa.frames_to_time(beat_frames, sr=sr, hop_length=512).tolist()
    beat_offset = round(beat_times[0], 3) if beat_times else 0.0

    onset_frames = librosa.onset.onset_detect(onset_envelope=onset_env, sr=sr, hop_length=512, backtrack=False)
    onset_times = [round(float(t), 3) for t in librosa.frames_to_time(onset_frames, sr=sr, hop_length=512)]

    # Key estimation
    key_info = _estimate_key(y, sr)

    # Per-bar (4 beats) or per-2s energy / spectral map
    bar_sec = 4.0 * 60.0 / max(bpm, 30.0) if asset.seconds >= 4.0 else max(0.5, asset.seconds / 4.0)
    bars = []
    t = beat_offset if beat_offset < bar_sec * 0.5 else 0.0
    bar_idx = 0
    bar_rms_list = []
    while t < asset.seconds - 0.05:
        t_end = min(asset.seconds, t + bar_sec)
        f0, f1 = int(t * RATE), int(t_end * RATE)
        chunk = asset.data[f0:f1]
        y0, y1 = int(t * sr), max(int(t * sr) + 1, int(t_end * sr))
        cent = float(np.mean(librosa.feature.spectral_centroid(y=y[y0:y1], sr=sr))) if (y1 - y0) >= 512 else 0.0
        r_db = rms_db(chunk)
        bar_rms_list.append(r_db)
        bars.append({
            'bar': bar_idx,
            'beat': round((t - beat_offset) / (60.0 / bpm), 2),
            'start': round(t, 3),
            'end': round(t_end, 3),
            'rms_db': round(r_db, 2),
            'peak_db': round(peak_db(chunk), 2),
            'centroid_hz': round(cent, 1),
            'vocal_band_ratio': round(_vocal_band_ratio(chunk), 3),
        })
        t = t_end
        bar_idx += 1

    if bar_rms_list:
        med_rms = float(np.median(bar_rms_list))
        for b in bars:
            if b['rms_db'] <= med_rms - 5.0:
                b['energy'] = 'quiet'
            elif b['rms_db'] >= med_rms + 2.5:
                b['energy'] = 'loud'
            else:
                b['energy'] = 'mid'

    # Detect structural changes via bar-to-bar energy / centroid jumps
    section_changes = []
    for i in range(1, len(bars)):
        d_rms = abs(bars[i]['rms_db'] - bars[i - 1]['rms_db'])
        d_cent = abs(bars[i]['centroid_hz'] - bars[i - 1]['centroid_hz']) / max(bars[i - 1]['centroid_hz'], 200.0)
        if d_rms >= 3.5 or d_cent >= 0.35:
            section_changes.append({
                'bar': bars[i]['bar'],
                'beat': bars[i]['beat'],
                'time': bars[i]['start'],
                'delta_rms_db': round(bars[i]['rms_db'] - bars[i - 1]['rms_db'], 2),
            })

    melody = _extract_melody_notes(y, sr, bpm, beat_offset, max_notes=max_notes) if extract_melody else []
    sections = detect_sections(asset)

    return {
        'name': asset.name,
        'duration': round(asset.seconds, 3),
        'sample_rate': RATE,
        'peak_db': round(peak_db(asset.data), 2),
        'rms_db': round(rms_db(asset.data), 2),
        'stereo': stereo_stats(asset.data),
        'rhythm': {
            'bpm': round(bpm, 2),
            'half_bpm': round(bpm / 2.0, 2),
            'double_bpm': round(bpm * 2.0, 2),
            'beat_offset': beat_offset,
            'beat_count': len(beat_times),
            'beats': [round(bt, 3) for bt in beat_times],
            'onset_count': len(onset_times),
            'onsets': onset_times[:256],
        },
        'key': key_info,
        'sections': sections,
        'bars': bars,
        'section_changes': section_changes,
        'melody_notes': melody,
    }


def mix_diagnostics(project, start_sec=0.0, end_sec=None):
    """Render project slice and compute loudness, percentile, and hotspot peak diagnostics."""
    data = project.render_array(start_sec, end_sec)
    if not len(data):
        return {'duration': 0.0, 'peak_db': -120.0, 'rms_db': -120.0, 'clipped_samples': 0, 'clip_count': len(project.clips)}
    abs_data = np.abs(data)
    peak = float(np.max(abs_data))
    peak_idx = int(np.argmax(np.max(abs_data, axis=1)))
    clipped = int(np.sum(abs_data >= 0.999))
    p_db = db(peak)
    pcts = {
        'p99': round(db(float(np.percentile(abs_data, 99.0))), 2),
        'p99_9': round(db(float(np.percentile(abs_data, 99.9))), 2),
        'p99_99': round(db(float(np.percentile(abs_data, 99.99))), 2),
        'p100': round(p_db, 2),
    }
    # Top 5 hottest 1-second windows so mastering bottlenecks are immediately obvious
    n_secs = max(1, int(math.ceil(len(data) / RATE)))
    sec_peaks = []
    for s in range(n_secs):
        w = abs_data[s * RATE:min(len(abs_data), (s + 1) * RATE)]
        if len(w):
            sec_peaks.append((float(np.max(w)), start_sec + s))
    sec_peaks.sort(reverse=True)
    top_peaks = []
    for pk_val, sec_t in sec_peaks[:5]:
        active = [
            f'{c.asset}({c.gain:+.1f}dB)'
            for c in project.clips
            if c.start <= sec_t + 1.0 and (c.start + c.duration) >= sec_t
        ]
        top_peaks.append({
            'time': round(sec_t, 2),
            'peak_db': round(db(pk_val), 2),
            'clips': active[:5],
        })
    return {
        'duration': round(len(data) / RATE, 3),
        'clip_count': len(project.clips),
        'peak_linear': round(peak, 4),
        'peak_db': round(p_db, 2),
        'rms_db': round(rms_db(data), 2),
        'percentiles_db': pcts,
        'clipped_samples': clipped,
        'clipped_ratio': round(clipped / data.size, 6),
        'loudest_time': round(start_sec + peak_idx / RATE, 3),
        'headroom_db': round(-p_db, 2),
        'top_peaks': top_peaks,
        'warning': 'КЛИППИНГ! Снизьте громкость музыки или клипов.' if clipped > 10 else None,
    }
