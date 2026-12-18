#!/usr/bin/env python3
"""Headless CLI for agent-driven and scriptable Gachi Studio workflows."""
from pathlib import Path
import argparse
import importlib.util
import json
import subprocess
import sys

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')
if hasattr(sys.stderr, 'reconfigure'):
    sys.stderr.reconfigure(encoding='utf-8')

from audio import Asset, Project, RATE, find_ffmpeg, find_rubberband, frames, write_wav


def _parse_slice(value):
    if not value:
        return 0.0, None
    parts = value.split(':')
    if len(parts) != 2:
        raise ValueError(f'Неверный формат среза (ожидается START:END): {value}')
    start = float(parts[0]) if parts[0].strip() else 0.0
    end = float(parts[1]) if parts[1].strip() else None
    return start, end


def _probe_binary(cmd, args):
    try:
        proc = subprocess.run([cmd, *args], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=10)
        first = (proc.stdout or '').strip().splitlines()[0] if proc.stdout else ''
        return {'path': cmd, 'ok': proc.returncode == 0, 'version': first}
    except Exception as exc:
        return {'path': cmd, 'ok': False, 'error': str(exc)}


def cmd_doctor(_args):
    modules = ['numpy', 'scipy', 'soundfile', 'librosa', 'imageio_ffmpeg', 'matplotlib', 'onnxruntime']
    report = {
        'python': sys.version.split()[0],
        'executable': sys.executable,
        'modules': {m: importlib.util.find_spec(m) is not None for m in modules},
        'ffmpeg': _probe_binary(find_ffmpeg(), ['-version']),
        'rubberband': _probe_binary(find_rubberband(), ['-V']),
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    ok = report['modules']['numpy'] and report['ffmpeg']['ok'] and report['rubberband']['ok']
    return 0 if ok else 1


def cmd_bank(args):
    from analysis import analyze_sample
    from arranger import MEDIA_EXTS, _slug
    from pack import stock

    assets = {}
    if not args.no_stock:
        assets.update(stock())
    for folder in args.dir or []:
        p = Path(folder)
        if not p.is_dir():
            raise ValueError(f'Папка не найдена: {p}')
        for fp in sorted(p.iterdir()):
            if fp.is_file() and fp.suffix.lower() in MEDIA_EXTS:
                assets[_slug(fp.stem) or fp.stem] = Asset.load(fp)
    for file_path in args.file or []:
        fp = Path(file_path)
        assets[_slug(fp.stem) or fp.stem] = Asset.load(fp)

    items = [analyze_sample(asset, key=key) for key, asset in assets.items()]
    out_text = json.dumps(items, ensure_ascii=False, indent=2)
    if args.json:
        Path(args.json).write_text(out_text, encoding='utf-8')
    print(out_text)
    return 0


def cmd_analyze(args):
    from analysis import analyze_track

    result = analyze_track(
        args.audio,
        extract_melody=not args.no_melody,
        bpm_hint=args.bpm_hint,
        max_notes=args.max_notes,
    )
    if args.json:
        out_path = Path(args.json)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
        # Print concise overview to stdout so caller sees essentials immediately
        summary = {
            'saved_to': str(out_path.resolve()),
            'name': result['name'],
            'duration': result['duration'],
            'peak_db': result['peak_db'],
            'rms_db': result['rms_db'],
            'stereo': result['stereo'],
            'bpm': result['rhythm']['bpm'],
            'beat_offset': result['rhythm']['beat_offset'],
            'key': result['key'],
            'sections': len(result['sections']),
            'bars': len(result['bars']),
            'section_changes': result['section_changes'],
            'melody_note_count': len(result['melody_notes']),
        }
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    else:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


def cmd_slice_sample(args):
    import librosa
    from analysis import analyze_sample
    from fx import apply_fade

    asset = Asset.load(args.audio)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    prefix = args.prefix or asset.name

    ranges = []
    if args.ranges:
        for token in args.ranges.split(','):
            t0, t1 = _parse_slice(token.strip())
            ranges.append((t0, asset.seconds if t1 is None else t1))
    else:
        mono = asset.data.mean(axis=1)
        intervals = librosa.effects.split(mono, top_db=args.top_db, frame_length=2048, hop_length=512)
        for s0, s1 in intervals:
            t0, t1 = max(0.0, s0 / RATE - 0.01), min(asset.seconds, s1 / RATE + 0.01)
            if t1 - t0 >= args.min_dur:
                ranges.append((t0, t1))

    created = []
    for idx, (t0, t1) in enumerate(ranges, start=1):
        f0, f1 = max(0, frames(t0)), min(len(asset.data), frames(t1))
        if f1 <= f0:
            continue
        seg = apply_fade(asset.data[f0:f1], in_ms=args.fade_in, out_ms=args.fade_out)
        out_path = out_dir / f'{prefix}_{idx:02d}.wav'
        write_wav(out_path, seg)
        info = analyze_sample(Asset(out_path.stem, seg), key=out_path.stem)
        created.append({
            'file': str(out_path.resolve()),
            'start': round(t0, 3),
            'end': round(t1, 3),
            'duration': info['duration'],
            'rms_db': info['rms_db'],
            'note': info['pitch']['note'],
        })
    print(json.dumps({'source': str(Path(args.audio).resolve()), 'slices': created}, ensure_ascii=False, indent=2))
    return 0


def cmd_highlight(args):
    """Export a smoothly faded, peak-normalized shareable highlight from WAV/OGG/GACHI."""
    import numpy as np
    from tempfile import TemporaryDirectory
    from analysis import peak_db, rms_db
    from audio import encode_wav
    from fx import apply_fade

    src_path = Path(args.source)
    t0, t1 = _parse_slice(args.slice)
    if src_path.suffix.lower() == '.gachi':
        data = Project.load(src_path).render_array(t0, t1)
    else:
        asset = Asset.load(src_path)
        f0 = max(0, frames(t0))
        f1 = len(asset.data) if t1 is None else min(len(asset.data), frames(t1))
        data = asset.data[f0:f1].copy()

    if not len(data):
        raise ValueError('Выбранный фрагмент пуст')
    data = apply_fade(data, in_ms=args.fade_in * 1000.0, out_ms=args.fade_out * 1000.0)
    if args.peak_db is not None:
        pk = float(np.max(np.abs(data)))
        if pk > 1e-6:
            target_lin = 10.0 ** (float(args.peak_db) / 20.0)
            data = data * min(4.0, target_lin / pk)

    outputs = []
    with TemporaryDirectory() as work:
        tmp_wav = Path(work) / 'highlight.wav'
        write_wav(tmp_wav, data)
        for target in args.out:
            out_p = Path(target)
            out_p.parent.mkdir(parents=True, exist_ok=True)
            encode_wav(tmp_wav, out_p, bitrate=args.bitrate)
            outputs.append(str(out_p.resolve()))

    print(json.dumps({
        'source': str(src_path.resolve()),
        'slice': [t0, t1],
        'duration': round(len(data) / RATE, 3),
        'peak_db': round(peak_db(data), 2),
        'rms_db': round(rms_db(data), 2),
        'outputs': outputs,
    }, ensure_ascii=False, indent=2))
    return 0


def cmd_stem(args):
    from analysis import peak_db, rms_db
    from audio import encode_wav
    from separation import cached_stem
    from tempfile import TemporaryDirectory

    song = Asset.load(args.audio)
    stem = cached_stem(song, method=args.method, progress=lambda n: None)
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if out_path.suffix.lower() == '.wav':
        write_wav(out_path, stem.data)
    else:
        with TemporaryDirectory() as work:
            tmp_wav = Path(work) / 'stem.wav'
            write_wav(tmp_wav, stem.data)
            encode_wav(tmp_wav, out_path)
    print(json.dumps({
        'method': args.method,
        'out': str(out_path.resolve()),
        'duration': round(stem.seconds, 3),
        'peak_db': round(peak_db(stem.data), 2),
        'rms_db': round(rms_db(stem.data), 2),
    }, ensure_ascii=False, indent=2))
    return 0


def cmd_build(args):
    from analysis import mix_diagnostics
    from arranger import build_project
    from visualize import render_timeline_png

    p = build_project(args.spec, progress=lambda msg: print(f'[build] {msg}', file=sys.stderr))
    t0, t1 = _parse_slice(args.slice)
    outputs = {}

    if args.out_gachi:
        gachi_path = Path(args.out_gachi)
        p.save(gachi_path)
        outputs['gachi'] = str(gachi_path.resolve())
        if args.verify_roundtrip:
            reloaded = Project.load(gachi_path)
            outputs['roundtrip_verified'] = (len(reloaded.clips) == len(p.clips) and reloaded.bpm == p.bpm)

    for label, target in [('wav', args.out_wav), ('ogg', args.out_ogg), ('audio', args.out)]:
        if target:
            out_p = Path(target)
            p.export_audio(out_p, start_sec=t0, end_sec=t1, bitrate=args.bitrate)
            outputs[label] = str(out_p.resolve())

    if args.timeline:
        png = render_timeline_png(p, args.timeline, start_sec=t0, end_sec=t1)
        outputs['timeline'] = str(png.resolve())

    report = {
        'title': p.title,
        'bpm': p.bpm,
        'music_db': p.music_db,
        'stem_kind': p.stem_kind,
        'bank_size': len(p.bank),
        'clip_count': len(p.clips),
        'slice': [t0, t1],
        'diagnostics': mix_diagnostics(p, t0, t1),
        'outputs': outputs,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


def cmd_inspect_project(args):
    from analysis import mix_diagnostics
    from visualize import render_timeline_png

    p = Project.load(args.project)
    t0, t1 = _parse_slice(args.slice)
    outputs = {}
    if args.out_audio:
        out_p = Path(args.out_audio)
        p.export_audio(out_p, start_sec=t0, end_sec=t1)
        outputs['audio'] = str(out_p.resolve())
    if args.timeline:
        png = render_timeline_png(p, args.timeline, start_sec=t0, end_sec=t1)
        outputs['timeline'] = str(png.resolve())
    report = {
        'title': p.title,
        'bpm': p.bpm,
        'music_db': p.music_db,
        'song': {'name': p.song.name, 'duration': round(p.song.seconds, 3)} if p.song else None,
        'stem_kind': p.stem_kind,
        'marks': [[round(k / RATE, 3), v] for k, v in sorted(p.marks.items())],
        'bank': {k: {'name': a.name, 'duration': round(a.seconds, 3)} for k, a in p.bank.items()},
        'clips': [
            {
                'asset': c.asset, 'name': p.bank[c.asset].name,
                'start': round(c.start, 3), 'duration': round(c.duration, 3),
                'trim_in': round(c.trim_in, 3), 'trim_out': round(c.trim_out, 3),
                'gain': c.gain, 'pitch': c.pitch,
            }
            for c in p.clips
        ],
        'diagnostics': mix_diagnostics(p, t0, t1),
        'outputs': outputs,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


def cmd_demo(args):
    from analysis import mix_diagnostics
    from demo import demo
    from visualize import render_timeline_png

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    p = demo()
    gachi_path = out_dir / 'demo.gachi'
    wav_path = out_dir / 'demo.wav'
    ogg_path = out_dir / 'demo.ogg'
    png_path = out_dir / 'demo_timeline.png'

    p.save(gachi_path)
    reloaded = Project.load(gachi_path)
    reloaded.export_audio(wav_path)
    reloaded.export_audio(ogg_path)
    render_timeline_png(reloaded, png_path)

    print(json.dumps({
        'roundtrip_ok': len(reloaded.clips) == len(p.clips) and reloaded.title == p.title,
        'diagnostics': mix_diagnostics(reloaded),
        'outputs': {
            'gachi': str(gachi_path.resolve()),
            'wav': str(wav_path.resolve()),
            'ogg': str(ogg_path.resolve()),
            'timeline': str(png_path.resolve()),
        },
    }, ensure_ascii=False, indent=2))
    return 0


def build_parser():
    parser = argparse.ArgumentParser(prog='gachi-cli', description='Headless CLI для Gachi Studio')
    sub = parser.add_subparsers(dest='command', required=True)

    sub.add_parser('doctor', help='Проверить зависимости и бинарники').set_defaults(func=cmd_doctor)

    p_bank = sub.add_parser('bank', help='Проанализировать банк фраз (длительность, обрезка, нота, сегменты)')
    p_bank.add_argument('--dir', action='append', help='Дополнительная папка с сэмплами')
    p_bank.add_argument('--file', action='append', help='Дополнительный файл сэмпла')
    p_bank.add_argument('--no-stock', action='store_true', help='Не загружать 6 встроенных фраз')
    p_bank.add_argument('--json', help='Сохранить JSON-отчёт в файл')
    p_bank.set_defaults(func=cmd_bank)

    p_an = sub.add_parser('analyze', help='Глубокий анализ аудиотрека (BPM, биты, тональность, мелодия, секции)')
    p_an.add_argument('audio', help='Путь к аудио/видео файлу (.ogg, .wav, .mp3, ...)')
    p_an.add_argument('--no-melody', action='store_true', help='Пропустить извлечение нот мелодии (быстрее)')
    p_an.add_argument('--bpm-hint', type=float, help='Подсказка ожидаемого BPM')
    p_an.add_argument('--max-notes', type=int, default=256, help='Максимум нот мелодии в отчёте')
    p_an.add_argument('--json', help='Сохранить полный JSON-отчёт в файл')
    p_an.set_defaults(func=cmd_analyze)

    p_sl = sub.add_parser('slice-sample', help='Нарезать аудио на отдельные сэмплы по тишине или таймингам')
    p_sl.add_argument('audio', help='Исходный аудиофайл')
    p_sl.add_argument('--out-dir', required=True, help='Папка для сохранения нарезанных WAV')
    p_sl.add_argument('--prefix', help='Префикс имён файлов')
    p_sl.add_argument('--ranges', help='Диапазоны в секундах: 0.0:0.4,0.5:1.1')
    p_sl.add_argument('--top-db', type=float, default=26.0, help='Порог тишины (дБ) для автонарезки')
    p_sl.add_argument('--min-dur', type=float, default=0.08, help='Минимальная длина фрагмента (с)')
    p_sl.add_argument('--fade-in', type=float, default=6.0, help='Косинусный fade-in на каждый фрагмент (мс)')
    p_sl.add_argument('--fade-out', type=float, default=40.0, help='Косинусный fade-out на каждый фрагмент (мс)')
    p_sl.set_defaults(func=cmd_slice_sample)

    p_hl = sub.add_parser('highlight', help='Вырезать и нормализовать хайлайт (.mp3/.ogg/.wav) для шеринга')
    p_hl.add_argument('source', help='Исходный аудиофайл или проект .gachi')
    p_hl.add_argument('--slice', required=True, help='Окно START:END (сек)')
    p_hl.add_argument('--out', action='append', required=True, help='Выходной файл (можно указать несколько раз)')
    p_hl.add_argument('--fade-in', type=float, default=0.08, help='Плавный вход (с)')
    p_hl.add_argument('--fade-out', type=float, default=0.40, help='Плавный выход (с)')
    p_hl.add_argument('--peak-db', type=float, default=-0.8, help='Целевой пик нормализации (дБFS)')
    p_hl.add_argument('--bitrate', default='192k', help='Битрейт для MP3/Opus/M4A')
    p_hl.set_defaults(func=cmd_highlight)

    p_st = sub.add_parser('stem', help='Выделить минус (кэшируется)')
    p_st.add_argument('audio', help='Исходный трек')
    p_st.add_argument('--method', choices=['fast', 'neural'], default='fast')
    p_st.add_argument('--out', required=True, help='Куда сохранить минус (.wav/.ogg)')
    p_st.set_defaults(func=cmd_stem)

    p_b = sub.add_parser('build', help='Собрать ремикс из JSON-аранжировки в .gachi / WAV / OGG / PNG')
    p_b.add_argument('spec', help='Путь к JSON-файлу аранжировки')
    p_b.add_argument('--out-gachi', help='Сохранить проект .gachi')
    p_b.add_argument('--out-wav', help='Экспортировать WAV')
    p_b.add_argument('--out-ogg', help='Экспортировать OGG')
    p_b.add_argument('--out', help='Экспортировать аудио (формат по расширению)')
    p_b.add_argument('--bitrate', default='192k', help='Битрейт для MP3/Opus/M4A')
    p_b.add_argument('--timeline', help='Отрендерить таймлайн в PNG')
    p_b.add_argument('--slice', help='Отрендерить только фрагмент START:END (сек) для быстрого предпросмотра')
    p_b.add_argument('--verify-roundtrip', action='store_true', help='Проверить чтение сохранённого .gachi')
    p_b.set_defaults(func=cmd_build)

    p_in = sub.add_parser('inspect-project', help='Проверить, визуализировать или переэкспортировать .gachi')
    p_in.add_argument('project', help='Путь к файлу .gachi')
    p_in.add_argument('--out-audio', help='Экспортировать аудио (.wav/.ogg/.mp3)')
    p_in.add_argument('--timeline', help='Отрендерить таймлайн в PNG')
    p_in.add_argument('--slice', help='Фрагмент START:END (сек)')
    p_in.set_defaults(func=cmd_inspect_project)

    p_dm = sub.add_parser('demo', help='Самопроверка на встроенном демопроекте')
    p_dm.add_argument('--out-dir', default='out/demo', help='Папка для результатов')
    p_dm.set_defaults(func=cmd_demo)

    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == '__main__':
    raise SystemExit(main())
