"""Headless dark-theme timeline renderer (PNG) for visual verification without GTK."""
from pathlib import Path
import math
import os

import numpy as np

from analysis import mix_diagnostics
from audio import RATE

if 'MPLCONFIGDIR' not in os.environ:
    _mpl_cache = Path(__file__).resolve().parent / 'cache' / 'matplotlib'
    _mpl_cache.mkdir(parents=True, exist_ok=True)
    os.environ['MPLCONFIGDIR'] = str(_mpl_cache)


def _pack_lanes(clips, min_gap_sec=0.02):
    lanes = []
    placed = []
    for clip in sorted(clips, key=lambda c: c.start):
        lane = next((i for i, end in enumerate(lanes) if end <= clip.start + min_gap_sec), len(lanes))
        if lane == len(lanes):
            lanes.append(0.0)
        lanes[lane] = clip.start + clip.duration
        placed.append((clip, lane))
    return placed, max(1, len(lanes))


def render_timeline_png(project, out_path, start_sec=0.0, end_sec=None, width_px=1600):
    """Render a visual timeline overview (song, vocal marks, clip lanes, mix peaks) to PNG."""
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle

    total_sec = project.length / RATE if project.length else 8.0
    t0 = max(0.0, float(start_sec))
    t1 = total_sec if end_sec is None else min(total_sec, max(t0 + 0.5, float(end_sec)))
    span = max(0.5, t1 - t0)

    placed, n_lanes = _pack_lanes(
        [c for c in project.clips if (c.start + c.duration) >= t0 and c.start <= t1]
    )
    mix_arr = project.render_array(t0, t1) if project.length else np.zeros((1, 2), np.float32)
    diag = mix_diagnostics(project, t0, t1) if project.length else {'peak_db': -120.0, 'rms_db': -120.0, 'clipped_samples': 0}

    fig_h = max(6.0, 4.2 + 0.48 * n_lanes)
    fig, (ax_song, ax_clips, ax_mix) = plt.subplots(
        3, 1, figsize=(width_px / 120.0, fig_h), dpi=120, sharex=True,
        gridspec_kw={'height_ratios': [1.8, max(1.8, 0.55 * n_lanes), 1.3]}
    )
    bg = '#1b1f1c'
    panel = '#222823'
    grid_c = '#343b35'
    fg = '#c8d6cb'
    fig.patch.set_facecolor(bg)
    for ax in (ax_song, ax_clips, ax_mix):
        ax.set_facecolor(panel)
        ax.tick_params(colors=fg, labelsize=8)
        for spine in ax.spines.values():
            spine.set_color(grid_c)
        ax.set_xlim(t0, t1)

    # Beat grid
    beat_sec = 60.0 / max(project.bpm, 30.0)
    step = beat_sec
    while span / step > 96:
        step *= 2
    first_b = math.floor(t0 / step) * step
    b_t = first_b
    idx = 0
    while b_t <= t1:
        lw = 0.8 if (idx % 4 == 0) else 0.35
        alpha = 0.55 if (idx % 4 == 0) else 0.25
        for ax in (ax_song, ax_clips, ax_mix):
            ax.axvline(b_t, color='#4c594f', lw=lw, alpha=alpha, zorder=0)
        b_t += step
        idx += 1

    # 1. Song waveform & Vocal/Instrumental strip
    ax_song.set_ylim(-1.15, 1.45)
    ax_song.set_yticks([])
    ax_song.set_ylabel('Музыка\n+ Вокал', color=fg, fontsize=9)
    if project.song:
        i0 = int(t0 * RATE)
        i1 = min(len(project.song.data), int(t1 * RATE))
        if i1 > i0:
            bins = min(1400, max(100, i1 - i0))
            chunk = np.max(np.abs(project.song.data[i0:i1]), axis=1)
            splits = np.array_split(chunk, bins)
            peaks = np.array([float(s.max()) if len(s) else 0.0 for s in splits])
            xs = np.linspace(t0, min(t1, project.song.seconds), len(peaks))
            ax_song.fill_between(xs, -peaks, peaks, color='#6cc464', alpha=0.75, linewidth=0)
        # Vocal/Instrumental marks ribbon at top
        marks = sorted(project.marks.items())
        for i, (m_frame, is_inst) in enumerate(marks):
            m_start = m_frame / RATE
            m_end = (marks[i + 1][0] / RATE) if (i + 1 < len(marks)) else project.song.seconds
            if m_end < t0 or m_start > t1:
                continue
            a, b = max(t0, m_start), min(t1, m_end)
            fill = '#5a4478' if is_inst else '#2f4d32'
            edge = '#bd9ce9' if is_inst else '#87cc7d'
            ax_song.add_patch(Rectangle((a, 1.06), b - a, 0.32, facecolor=fill, edgecolor=edge, lw=0.8))
            if (b - a) / span > 0.04:
                ax_song.text(a + span * 0.004, 1.22, 'Минус' if is_inst else 'С голосом',
                             color='#eef5ef', fontsize=7.5, va='center', clip_on=True)

    # 2. Clips lanes
    ax_clips.set_ylim(-0.2, n_lanes + 0.1)
    ax_clips.invert_yaxis()
    ax_clips.set_yticks([])
    ax_clips.set_ylabel(f'Фразы\n({len(placed)})', color=fg, fontsize=9)
    for clip, lane in placed:
        rect = Rectangle((clip.start, lane + 0.08), max(span * 0.002, clip.duration), 0.82,
                         facecolor='#4b3d63', edgecolor='#c5a3f5', lw=0.9, zorder=2)
        ax_clips.add_patch(rect)
        if clip.duration / span > 0.025:
            name = project.bank[clip.asset].name
            tags = []
            if abs(clip.pitch) > 0.05:
                tags.append(f'{clip.pitch:+.1f}st')
            if abs(clip.gain + 3.0) > 0.5:
                tags.append(f'{clip.gain:+.0f}dB')
            label = f"{name} ({', '.join(tags)})" if tags else name
            txt = ax_clips.text(clip.start + span * 0.003, lane + 0.49, label,
                                color='#f3eaff', fontsize=7.2, va='center', clip_on=True, zorder=3)
            txt.set_clip_path(rect)

    # 3. Rendered mix output & clipping indicator
    ax_mix.set_ylim(-1.12, 1.12)
    ax_mix.axhline(1.0, color='#d9534f', ls='--', lw=0.7, alpha=0.6)
    ax_mix.axhline(-1.0, color='#d9534f', ls='--', lw=0.7, alpha=0.6)
    ax_mix.set_yticks([-1, 0, 1])
    ax_mix.set_ylabel('Микс', color=fg, fontsize=9)
    ax_mix.set_xlabel('Время, с', color=fg, fontsize=9)
    if len(mix_arr) > 10:
        bins = min(1400, len(mix_arr))
        amp = np.max(np.abs(mix_arr), axis=1)
        splits = np.array_split(amp, bins)
        peaks = np.array([float(s.max()) if len(s) else 0.0 for s in splits])
        xs = np.linspace(t0, t0 + len(mix_arr) / RATE, len(peaks))
        ax_mix.fill_between(xs, -peaks, peaks, color='#e1a34b', alpha=0.8, linewidth=0)
        clipped_mask = peaks >= 0.999
        if np.any(clipped_mask):
            ax_mix.scatter(xs[clipped_mask], np.ones(int(np.sum(clipped_mask))) * 1.03,
                           color='#ff4d4d', s=14, zorder=4, label='Клиппинг')

    warn = f"  |  CLIP: {diag['clipped_samples']}" if diag.get('clipped_samples', 0) > 0 else '  |  OK'
    title = (f"{project.title}  —  BPM: {project.bpm:.1f}  |  Окно: {t0:.1f}–{t1:.1f} с  |  "
             f"Peak: {diag['peak_db']:.1f} dBFS  |  RMS: {diag['rms_db']:.1f} dBFS{warn}")
    fig.suptitle(title, color='#eef5ef', fontsize=10.5, fontweight='bold', y=0.985)
    plt.tight_layout(rect=(0, 0, 1, 0.965))
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, facecolor=bg)
    plt.close(fig)
    return out_path
