"""Declarative JSON-to-Project arranger compatible with Gachi Studio v1 .gachi format."""
from pathlib import Path
import hashlib
import json
import math
import re

import numpy as np

from analysis import analyze_sample, mix_diagnostics, note_to_midi, peak_db, rms_db
from audio import Asset, Clip, Project, RATE, atomic_path, frames
from fx import apply_fx_chain
from pack import SOUNDS, stock
from separation import cached_stem

MEDIA_EXTS = {'.wav', '.mp3', '.flac', '.ogg', '.opus', '.m4a', '.aac', '.aiff', '.wma'}
_FX_CACHE_DIR = Path(__file__).resolve().parent / 'cache' / 'fx'
_FX_CACHE_VERSION = 1


def _slug(text):
    return re.sub(r'[^a-z0-9]+', '-', str(text).strip().casefold()).strip('-')


def _clamp(value, low, high):
    return max(low, min(high, float(value)))


def _resolve_path(path_str, base_dir):
    p = Path(path_str)
    if p.is_absolute():
        return p
    cand = (base_dir / p).resolve()
    return cand if cand.exists() else p.resolve()


class _SampleIndex:
    """Resolves sample aliases and caches analysis/base-pitch metadata."""

    def __init__(self, project, base_notes=None):
        self.project = project
        self.base_notes = dict(base_notes or {})
        self.aliases = {}
        self._analysis = {}
        self._asset_digests = {}
        self._fx_pre_offset = {}
        self.rebuild_aliases()

    def asset_digest(self, key):
        if key not in self._asset_digests:
            self._asset_digests[key] = hashlib.sha256(self.project.bank[key].data.tobytes()).hexdigest()[:16]
        return self._asset_digests[key]

    def rebuild_aliases(self):
        self.aliases.clear()
        for key, asset in self.project.bank.items():
            self.aliases[key] = key
            self.aliases[key.casefold()] = key
            self.aliases[asset.name.casefold()] = key
            self.aliases[_slug(asset.name)] = key
            if key in SOUNDS:
                filename_stem = Path(SOUNDS[key][1]).stem
                self.aliases[filename_stem.casefold()] = key
                self.aliases[_slug(filename_stem)] = key

    def resolve(self, ref):
        if ref in self.project.bank:
            return ref
        low = str(ref).strip().casefold()
        if low in self.aliases:
            return self.aliases[low]
        slug = _slug(ref)
        if slug in self.aliases:
            return self.aliases[slug]
        available = ', '.join(sorted(self.project.bank.keys()))
        raise ValueError(f'Сэмпл не найден в банке: {ref!r}. Доступны: {available}')

    def info(self, key):
        if key not in self._analysis:
            self._analysis[key] = analyze_sample(self.project.bank[key], key=key)
        return self._analysis[key]

    def base_midi(self, key, trim_in=None, trim_out=None):
        if key in self.base_notes and self.base_notes[key] is not None:
            return note_to_midi(self.base_notes[key])
        info = self.info(key)
        # If trim matches best_tonal_slice, prefer its exact pitch
        best = info['pitch'].get('best_tonal_slice')
        if best and trim_in is not None and trim_out is not None:
            if abs(trim_in - best['start']) <= 0.05 and abs(trim_out - best['end']) <= 0.05:
                return float(best['midi'])
        if info['pitch'].get('median_midi') is not None:
            return float(info['pitch']['median_midi'])
        return 48.0  # C3 fallback for unpitched voices


def _load_bank(project, bank_cfg, base_dir):
    base_notes = {}
    cfg = bank_cfg if isinstance(bank_cfg, dict) else {}
    if cfg.get('include_stock', True):
        project.bank.update(stock())

    for folder in cfg.get('dirs', []):
        dir_path = _resolve_path(folder, base_dir)
        if not dir_path.is_dir():
            raise ValueError(f'Папка банка сэмплов не найдена: {dir_path}')
        for file_path in sorted(dir_path.iterdir()):
            if file_path.is_file() and file_path.suffix.lower() in MEDIA_EXTS:
                key = _slug(file_path.stem) or file_path.stem
                project.bank[key] = Asset.load(file_path)

    files_spec = cfg.get('files', {})
    if isinstance(files_spec, list):
        for item in files_spec:
            fp = _resolve_path(item, base_dir)
            key = _slug(fp.stem) or fp.stem
            project.bank[key] = Asset.load(fp)
    elif isinstance(files_spec, dict):
        for key, entry in files_spec.items():
            if isinstance(entry, str):
                fp = _resolve_path(entry, base_dir)
                asset = Asset.load(fp)
            else:
                fp = _resolve_path(entry['path'], base_dir)
                asset = Asset.load(fp)
                if entry.get('name'):
                    asset.name = str(entry['name'])
                if entry.get('base_note') is not None:
                    base_notes[key] = entry['base_note']
            project.bank[key] = asset

    return _SampleIndex(project, base_notes=base_notes)


def _make_clip(project, index, spec, bpm, beat_offset):
    key = index.resolve(spec['asset'])
    asset = project.bank[key]
    sec_per_beat = 60.0 / bpm

    # Start time
    origin = float(spec.get('origin', beat_offset))
    if 'start' in spec and spec['start'] is not None:
        start = float(spec['start'])
    elif 'beat' in spec and spec['beat'] is not None:
        start = origin + float(spec['beat']) * sec_per_beat
    else:
        start = origin
    start = max(0.0, start)

    # Trim window
    trim_in = spec.get('trim_in')
    trim_out = spec.get('trim_out')
    if spec.get('use_best_tonal_slice'):
        best = index.info(key)['pitch'].get('best_tonal_slice')
        if best:
            trim_in = best['start'] if trim_in is None else trim_in
            trim_out = best['end'] if trim_out is None else trim_out
    if spec.get('segment') is not None:
        segs = index.info(key)['segments']
        seg_idx = int(spec['segment'])
        if 0 <= seg_idx < len(segs):
            trim_in = segs[seg_idx]['start'] if trim_in is None else trim_in
            trim_out = segs[seg_idx]['end'] if trim_out is None else trim_out
    if spec.get('auto_trim'):
        info = index.info(key)
        trim_in = info['active_start'] if trim_in is None else trim_in
        trim_out = info['active_end'] if trim_out is None else trim_out

    trim_in = _clamp(0.0 if trim_in is None else trim_in, 0.0, max(0.0, asset.seconds - 2.0 / RATE))
    trim_out = _clamp(asset.seconds if trim_out is None else trim_out,
                      min(asset.seconds, trim_in + 2.0 / RATE), asset.seconds)
    if frames(trim_out) <= frames(trim_in):
        trim_out = min(asset.seconds, trim_in + max(0.01, 2.0 / RATE))
    src_dur = max(1.0 / RATE, trim_out - trim_in)

    # Duration
    if spec.get('duration') is not None:
        duration = float(spec['duration'])
    elif spec.get('beats') is not None:
        duration = float(spec['beats']) * sec_per_beat
    elif spec.get('stretch') is not None:
        duration = src_dur * float(spec['stretch'])
    else:
        duration = src_dur
    duration = _clamp(duration, max(0.01, 2.0 / RATE), 3600.0)

    # Pitch
    if spec.get('note') is not None:
        target_midi = note_to_midi(spec['note'])
        base = note_to_midi(spec['base_note']) if spec.get('base_note') is not None else index.base_midi(key, trim_in, trim_out)
        pitch = target_midi - base + float(spec.get('pitch_offset', 0.0)) + 12.0 * float(spec.get('octave_shift', 0.0))
    else:
        pitch = float(spec.get('pitch', 0.0))
    pitch = round(_clamp(pitch, -24.0, 24.0), 3)

    # Optional studio FX chain (bakes pitch + FX + wet tails into a cached bank asset -> 100% .gachi v1 compatible!)
    fx_chain = spec.get('fx')
    if fx_chain:
        pre_clip = Clip(
            asset=key,
            start=0.0,
            trim_in=max(0.0, round(trim_in, 6)),
            trim_out=min(asset.seconds, round(trim_out, 6)),
            duration=round(duration, 6),
            gain=0.0,
            pitch=pitch,
        )
        fx_sig = json.dumps([
            _FX_CACHE_VERSION, key, index.asset_digest(key),
            frames(pre_clip.trim_in), frames(pre_clip.trim_out),
            frames(pre_clip.duration), pre_clip.pitch, round(bpm, 3), fx_chain,
        ], sort_keys=True)
        fx_hash = hashlib.sha256(fx_sig.encode('utf-8')).hexdigest()[:14]
        fx_key = f'{key}__fx_{fx_hash}'
        if fx_key not in project.bank:
            cached_npy = _FX_CACHE_DIR / f'{fx_hash}.npy'
            cached_meta = _FX_CACHE_DIR / f'{fx_hash}.json'
            if cached_npy.is_file() and cached_meta.is_file():
                try:
                    processed = np.load(cached_npy, allow_pickle=False)
                    meta = json.loads(cached_meta.read_text(encoding='utf-8'))
                    pre_offset = float(meta.get('pre_offset', 0.0))
                except Exception:
                    processed = None
            else:
                processed = None
            if processed is None:
                rendered = project.render_clip(pre_clip)
                processed, pre_offset = apply_fx_chain(rendered, fx_chain, bpm=bpm)
                try:
                    _FX_CACHE_DIR.mkdir(parents=True, exist_ok=True)
                    with atomic_path(cached_npy) as tmp:
                        with tmp.open('wb') as f:
                            np.save(f, processed, allow_pickle=False)
                    cached_meta.write_text(json.dumps({'pre_offset': pre_offset}), encoding='utf-8')
                except OSError:
                    pass
            project.bank[fx_key] = Asset(f'{asset.name} [FX]', processed)
            index._fx_pre_offset[fx_key] = pre_offset
        fx_asset = project.bank[fx_key]
        pre_offset = index._fx_pre_offset.get(fx_key, 0.0)
        start = max(0.0, start - pre_offset)
        # Compute gain on the dry-core loudness (or processed RMS) so FX tails don't distort target_rms_db
        if spec.get('target_rms_db') is not None:
            core_start = frames(pre_offset)
            core_end = min(len(fx_asset.data), core_start + max(1, frames(duration)))
            core = fx_asset.data[core_start:core_end]
            gain = float(spec['target_rms_db']) - rms_db(core)
            max_peak = spec.get('max_peak_db', -2.5)
            if max_peak is not None:
                gain = min(gain, float(max_peak) - peak_db(fx_asset.data))
        else:
            gain = float(spec.get('gain', -3.0))
        gain = round(_clamp(gain, -60.0, 12.0), 2)
        return Clip(
            asset=fx_key,
            start=round(start, 6),
            trim_in=0.0,
            trim_out=fx_asset.seconds,
            duration=fx_asset.seconds,
            gain=gain,
            pitch=0.0,
        )

    # Gain (dry clip)
    if spec.get('target_rms_db') is not None:
        seg = asset.data[frames(trim_in):frames(trim_out)]
        cur_rms = rms_db(seg)
        gain = float(spec['target_rms_db']) - cur_rms
        max_peak = spec.get('max_peak_db', -4.0)
        if max_peak is not None:
            gain = min(gain, float(max_peak) - peak_db(seg))
    else:
        gain = float(spec.get('gain', -3.0))
    gain = round(_clamp(gain, -60.0, 12.0), 2)

    return Clip(
        asset=key,
        start=round(start, 6),
        trim_in=max(0.0, round(trim_in, 6)),
        trim_out=min(asset.seconds, round(trim_out, 6)),
        duration=round(duration, 6),
        gain=gain,
        pitch=pitch,
    )


def _expand_patterns(project, index, patterns, bpm, beat_offset):
    clips = []
    for pat in patterns:
        steps_str = re.sub(r'[\s|]+', '', str(pat.get('steps', '')))
        if not steps_str:
            continue
        start_beat = float(pat.get('start_beat', 0.0))
        origin = float(pat.get('origin', beat_offset))
        step_beats = float(pat.get('step_beats', 0.25))
        repeat = int(pat.get('repeat', 1))
        swing = float(pat.get('swing', 0.0))
        base_gain = float(pat.get('gain', -3.0))
        accent_gain = float(pat.get('accent_gain', min(12.0, base_gain + 3.0)))
        ghost_gain = float(pat.get('ghost_gain', max(-60.0, base_gain - 5.0)))
        gain_ramp = pat.get('gain_ramp')
        pitch_ramp = pat.get('pitch_ramp')
        lp_ramp = pat.get('lp_ramp')
        hp_ramp = pat.get('hp_ramp')
        pan_pattern = pat.get('pan_pattern')
        base_fx = list(pat.get('fx') or [])
        curve = float(pat.get('curve', 1.0))
        pitches = pat.get('pitches')

        # Collect active hits first so ramps interpolate cleanly from first to last hit
        events = []
        for rep in range(repeat):
            bar_beat = start_beat + rep * len(steps_str) * step_beats
            for i, ch in enumerate(steps_str):
                if ch in ('.', '-', '_', '0'):
                    continue
                beat_pos = bar_beat + i * step_beats
                if swing and (i % 2 == 1):
                    beat_pos += swing * step_beats
                events.append((beat_pos, ch))

        total_hits = len(events)
        for hit_idx, (beat_pos, ch) in enumerate(events):
            frac = (hit_idx / max(1, total_hits - 1)) ** curve if total_hits > 1 else 1.0
            if gain_ramp is not None:
                hit_gain = float(gain_ramp[0]) + (float(gain_ramp[1]) - float(gain_ramp[0])) * frac
                if ch == 'X':
                    hit_gain += 1.5
                elif ch == 'g':
                    hit_gain -= 4.0
            else:
                hit_gain = accent_gain if ch == 'X' else (ghost_gain if ch == 'g' else base_gain)

            if pitch_ramp is not None:
                hit_pitch = float(pitch_ramp[0]) + (float(pitch_ramp[1]) - float(pitch_ramp[0])) * frac
            elif pitches:
                hit_pitch = pitches[hit_idx % len(pitches)]
            else:
                hit_pitch = pat.get('pitch', 0.0)

            hit_fx = list(base_fx)
            if lp_ramp is not None or hp_ramp is not None:
                f_spec = {'type': 'filter'}
                if lp_ramp is not None:
                    f_spec['lp_hz'] = round(float(lp_ramp[0]) * ((float(lp_ramp[1]) / max(float(lp_ramp[0]), 50.0)) ** frac), 1)
                if hp_ramp is not None:
                    f_spec['hp_hz'] = round(float(hp_ramp[0]) * ((float(hp_ramp[1]) / max(float(hp_ramp[0]), 20.0)) ** frac), 1)
                hit_fx.insert(0, f_spec)
            if pan_pattern:
                hit_fx.append({'type': 'pan', 'pan': float(pan_pattern[hit_idx % len(pan_pattern)])})

            clip_spec = {
                'asset': pat['asset'],
                'origin': origin,
                'beat': beat_pos,
                'trim_in': pat.get('trim_in'),
                'trim_out': pat.get('trim_out'),
                'auto_trim': pat.get('auto_trim', False),
                'segment': pat.get('segment'),
                'use_best_tonal_slice': pat.get('use_best_tonal_slice', False),
                'duration': pat.get('duration'),
                'beats': pat.get('duration_beats', pat.get('beats')),
                'stretch': pat.get('stretch'),
                'gain': hit_gain,
                'target_rms_db': pat.get('target_rms_db') if gain_ramp is None else None,
                'base_note': pat.get('base_note'),
                'note': pat.get('note'),
                'pitch': hit_pitch,
                'fx': hit_fx or None,
            }
            clips.append(_make_clip(project, index, clip_spec, bpm, beat_offset))
    return clips


def _expand_buildups(project, index, buildups, bpm, beat_offset):
    """Compile accelerating EDM snare/slap buildup rolls with crescendo & pitch-riser ramps."""
    clips = []
    sec_per_beat = 60.0 / bpm
    for roll in buildups:
        origin = float(roll.get('origin', beat_offset))
        cursor_beat = float(roll.get('start_beat', 0.0))
        stages = roll.get('stages', [])
        if not stages:
            continue
        gain_ramp = roll.get('gain_ramp', [-16.0, -4.5])
        pitch_ramp = roll.get('pitch_ramp', [0.0, 0.0])
        lp_ramp = roll.get('lp_ramp')
        hp_ramp = roll.get('hp_ramp')
        pan_pattern = roll.get('pan_pattern')
        base_fx = list(roll.get('fx') or [])
        curve = float(roll.get('curve', 1.35))
        events = []
        for st in stages:
            st_beats = float(st['beats'])
            step = float(st['step_beats'])
            n_hits = max(1, int(round(st_beats / step)))
            for k in range(n_hits):
                events.append((cursor_beat + k * step, step))
            cursor_beat += st_beats
        total = len(events)
        for idx, (beat_pos, step) in enumerate(events):
            frac = (idx / max(1, total - 1)) ** curve if total > 1 else 1.0
            hit_gain = float(gain_ramp[0]) + (float(gain_ramp[1]) - float(gain_ramp[0])) * frac
            hit_pitch = float(pitch_ramp[0]) + (float(pitch_ramp[1]) - float(pitch_ramp[0])) * frac
            # Keep fast drum/slap roll hits crisp unless allow_overlap is set (for natural words)
            if roll.get('allow_overlap'):
                dur = roll.get('duration')
            else:
                max_dur = max(0.045, step * sec_per_beat * 1.15)
                dur = min(float(roll.get('duration', max_dur)), max_dur)
            hit_fx = list(base_fx)
            if lp_ramp is not None or hp_ramp is not None:
                f_spec = {'type': 'filter'}
                if lp_ramp is not None:
                    f_spec['lp_hz'] = round(float(lp_ramp[0]) * ((float(lp_ramp[1]) / max(float(lp_ramp[0]), 50.0)) ** frac), 1)
                if hp_ramp is not None:
                    f_spec['hp_hz'] = round(float(hp_ramp[0]) * ((float(hp_ramp[1]) / max(float(hp_ramp[0]), 20.0)) ** frac), 1)
                hit_fx.insert(0, f_spec)
            if pan_pattern:
                hit_fx.append({'type': 'pan', 'pan': float(pan_pattern[idx % len(pan_pattern)])})
            clip_spec = {
                'asset': roll['asset'],
                'origin': origin,
                'beat': beat_pos,
                'trim_in': roll.get('trim_in'),
                'trim_out': roll.get('trim_out'),
                'auto_trim': roll.get('auto_trim', False),
                'duration': dur,
                'gain': hit_gain,
                'pitch': round(hit_pitch, 2),
                'fx': hit_fx or None,
            }
            clips.append(_make_clip(project, index, clip_spec, bpm, beat_offset))
    return clips


def _expand_melodies(project, index, melodies, bpm, beat_offset):
    clips = []
    for mel in melodies:
        start_beat = float(mel.get('start_beat', 0.0))
        origin = float(mel.get('origin', beat_offset))
        base_gain = float(mel.get('gain', -4.0))
        legato = float(mel.get('legato', 1.0))
        transpose = float(mel.get('transpose', 0.0))
        for item in mel.get('notes', []):
            if isinstance(item, (list, tuple)):
                n_beat = float(item[0])
                n_beats = float(item[1])
                n_note = item[2]
                n_gain = base_gain + (float(item[3]) if len(item) > 3 else 0.0)
                n_pitch_off = transpose
            else:
                n_beat = float(item.get('beat', 0.0))
                n_beats = float(item.get('beats', 0.5))
                n_note = item['note']
                n_gain = float(item.get('gain', base_gain))
                n_pitch_off = transpose + float(item.get('pitch_offset', 0.0))
            clip_spec = {
                'asset': item.get('asset', mel['asset']) if isinstance(item, dict) else mel['asset'],
                'origin': origin,
                'beat': start_beat + n_beat,
                'beats': max(0.05, n_beats * legato),
                'trim_in': mel.get('trim_in'),
                'trim_out': mel.get('trim_out'),
                'auto_trim': mel.get('auto_trim', False),
                'segment': mel.get('segment'),
                'use_best_tonal_slice': mel.get('use_best_tonal_slice', True if (mel.get('trim_in') is None and mel.get('trim_out') is None) else False),
                'base_note': mel.get('base_note'),
                'note': n_note,
                'pitch_offset': n_pitch_off,
                'gain': n_gain,
                'target_rms_db': mel.get('target_rms_db'),
                'fx': mel.get('fx'),
            }
            clips.append(_make_clip(project, index, clip_spec, bpm, beat_offset))
    return clips


def _expand_chains(project, index, chains, bpm, beat_offset):
    clips = []
    sec_per_beat = 60.0 / bpm
    for chain in chains:
        origin = float(chain.get('origin', beat_offset))
        if chain.get('start') is not None:
            cursor = float(chain['start'])
        else:
            cursor = origin + float(chain.get('start_beat', 0.0)) * sec_per_beat
        gap = float(chain['gap_sec']) if chain.get('gap_sec') is not None else float(chain.get('gap_beats', 0.0)) * sec_per_beat
        q_beats = float(chain.get('quantize_beats', 0.0))
        defaults = {k: v for k, v in chain.items() if k not in ('start', 'start_beat', 'gap_sec', 'gap_beats', 'quantize_beats', 'items')}
        for item in chain.get('items', []):
            if isinstance(item, str):
                spec = dict(defaults, asset=item)
            else:
                spec = dict(defaults, **item)
            if 'start' not in spec and 'beat' not in spec:
                t = cursor
                if q_beats > 0:
                    step = q_beats * sec_per_beat
                    t = beat_offset + round((t - beat_offset) / step) * step
                spec['start'] = max(0.0, t)
            clip = _make_clip(project, index, spec, bpm, beat_offset)
            clips.append(clip)
            cursor = clip.start + clip.duration + gap
    return clips


def build_project(spec, base_dir=None, progress=lambda msg: None):
    """Compile a declarative arrangement dict (or JSON file path) into a native audio.Project."""
    if isinstance(spec, (str, Path)):
        spec_path = Path(spec).resolve()
        base_dir = spec_path.parent
        spec = json.loads(spec_path.read_text(encoding='utf-8'))
    else:
        base_dir = Path(base_dir or '.').resolve()

    p = Project()
    p.title = str(spec.get('title') or 'Новый ремикс')
    p.bpm = _clamp(float(spec.get('bpm', 120.0)), 30.0, 300.0)
    p.music_db = _clamp(float(spec.get('music_db', -3.0)), -60.0, 12.0)
    beat_offset = float(spec.get('beat_offset', 0.0))
    sec_per_beat = 60.0 / p.bpm

    # Load sample bank
    progress('Загрузка банка фраз…')
    index = _load_bank(p, spec.get('bank', {}), base_dir)

    # Load main song
    if song_ref := spec.get('song'):
        song_path = _resolve_path(song_ref, base_dir)
        progress(f'Загрузка трека: {song_path.name}…')
        p.song = Asset.load(song_path)
        if not spec.get('title'):
            p.title = p.song.name

    # Load or compute instrumental stem
    stem_spec = spec.get('stem')
    if p.song and stem_spec and str(stem_spec).lower() != 'none':
        if stem_spec in ('fast', 'neural'):
            progress(f'Подготовка минуса ({stem_spec})…')
            p.stem = cached_stem(p.song, method=stem_spec)
            p.stem_kind = 'Стереофильтр' if stem_spec == 'fast' else 'MDX-Net'
        else:
            stem_path = _resolve_path(stem_spec, base_dir)
            progress(f'Загрузка готового минуса: {stem_path.name}…')
            p.stem = Asset.load(stem_path)
            p.stem_kind = 'Готовый минус'

    # Apply vocal/instrumental timeline marks
    marks_spec = spec.get('vocal_marks', [])
    if marks_spec:
        if not p.song:
            raise ValueError('vocal_marks заданы, но основной трек (song) не указан')
        if any(bool(m.get('instrumental')) for m in marks_spec) and not p.stem:
            raise ValueError('vocal_marks включают минус (instrumental=true), но stem не задан')
        for m in marks_spec:
            if 'time' in m and m['time'] is not None:
                t = float(m['time'])
            else:
                t = beat_offset + float(m.get('beat', 0.0)) * sec_per_beat
            p.set_mark(max(0, frames(t)), bool(m.get('instrumental', False)))

    # Compile clips, patterns, buildups, melodies, chains
    progress('Сборка клипов, паттернов и мелодий…')
    for c_spec in spec.get('clips', []):
        p.clips.append(_make_clip(p, index, c_spec, p.bpm, beat_offset))
    p.clips.extend(_expand_patterns(p, index, spec.get('patterns', []), p.bpm, beat_offset))
    p.clips.extend(_expand_buildups(p, index, spec.get('buildups', []), p.bpm, beat_offset))
    p.clips.extend(_expand_melodies(p, index, spec.get('melodies', []), p.bpm, beat_offset))
    p.clips.extend(_expand_chains(p, index, spec.get('chains', []), p.bpm, beat_offset))
    p.clips.sort(key=lambda c: (c.start, c.asset))

    # Optional uniform headroom protection (preserves relative balance and .gachi compatibility!)
    target_peak_db = spec.get('auto_headroom_db')
    if target_peak_db is not None and p.length:
        diag = mix_diagnostics(p)
        if diag['peak_db'] > float(target_peak_db):
            trim_db = float(target_peak_db) - diag['peak_db']
            p.music_db = round(_clamp(p.music_db + trim_db, -60.0, 12.0), 2)
            for c in p.clips:
                c.gain = round(_clamp(c.gain + trim_db, -60.0, 12.0), 2)

    return p
