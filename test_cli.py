"""End-to-end verification tests for the Windows-compatible Gachi Studio engine and CLI."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import subprocess
import sys
import unittest

import numpy as np

from analysis import analyze_sample, analyze_track, midi_to_note, mix_diagnostics, note_to_midi
from arranger import build_project
from audio import Asset, Project, RATE, find_ffmpeg, find_rubberband, write_wav
from demo import demo
from fx import apply_fx_chain
from pack import stock
from separation import _file_lock, cached_stem
from visualize import render_timeline_png


class TestGachiStudioToolkit(unittest.TestCase):
    def test_note_conversions(self):
        self.assertEqual(note_to_midi('A4'), 69.0)
        self.assertEqual(note_to_midi('C4'), 60.0)
        self.assertEqual(note_to_midi('F#3'), 54.0)
        self.assertEqual(note_to_midi('Bb2'), 46.0)
        self.assertEqual(midi_to_note(69), 'A4')
        self.assertEqual(midi_to_note(60), 'C4')

    def test_file_lock_windows_safe(self):
        with TemporaryDirectory() as work:
            lock_path = Path(work) / 'test.lock'
            with _file_lock(lock_path):
                self.assertTrue(lock_path.exists())

    def test_fx_chain_dsp(self):
        bank = stock()
        src = bank['gachi-55975'].data
        out, pre = apply_fx_chain(src, [
            {'type': 'filter', 'hp_hz': 180.0, 'lp_hz': 8000.0},
            {'type': 'drive', 'amount': 2.0},
            {'type': 'compress', 'threshold_db': -16.0, 'ratio': 4.0, 'ceiling_db': -1.0},
            {'type': 'pan', 'pan': -0.5, 'width': 1.2},
            {'type': 'preverb', 'swell_sec': 0.4, 'decay': 0.8, 'mix': 0.5},
            {'type': 'delay', 'beats': 0.5, 'bpm': 120.0, 'mix': 0.3, 'taps': 3},
            {'type': 'reverb', 'mix': 0.3, 'decay': 1.0, 'tail_sec': 0.8},
        ], bpm=120.0)
        self.assertGreater(pre, 0.3)
        self.assertGreater(len(out), len(src))
        self.assertTrue(np.isfinite(out).all())
        riser, r_pre = apply_fx_chain(src, [{'type': 'riser', 'semitones': 12.0}], bpm=120.0)
        self.assertEqual(r_pre, 0.0)
        self.assertEqual(riser.shape, src.shape)
        self.assertTrue(np.isfinite(riser).all())

    def test_binaries_available(self):
        self.assertEqual(subprocess.run([find_ffmpeg(), '-version'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT).returncode, 0)
        self.assertEqual(subprocess.run([find_rubberband(), '-V'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT).returncode, 0)

    def test_stock_bank_analysis(self):
        bank = stock()
        self.assertEqual(len(bank), 6)
        for key, asset in bank.items():
            info = analyze_sample(asset, key=key)
            self.assertGreater(info['duration'], 0.2)
            self.assertLessEqual(0.0, info['active_start'])
            self.assertLess(info['active_start'], info['active_end'])
            self.assertGreaterEqual(len(info['segments']), 1)

    def test_demo_roundtrip_and_export(self):
        with TemporaryDirectory() as work:
            work = Path(work)
            p = demo()
            gachi_path = work / 'demo.gachi'
            wav_path = work / 'demo.wav'
            ogg_path = work / 'demo.ogg'
            slice_wav = work / 'slice.wav'
            png_path = work / 'timeline.png'

            p.save(gachi_path)
            reloaded = Project.load(gachi_path)
            self.assertEqual(reloaded.title, p.title)
            self.assertEqual(len(reloaded.clips), len(p.clips))
            self.assertEqual(reloaded.bpm, p.bpm)

            reloaded.export_audio(wav_path)
            reloaded.export_audio(ogg_path)
            reloaded.export_audio(slice_wav, start_sec=2.0, end_sec=6.0)
            render_timeline_png(reloaded, png_path)

            self.assertGreater(wav_path.stat().st_size, 100_000)
            self.assertGreater(ogg_path.stat().st_size, 10_000)
            self.assertGreater(png_path.stat().st_size, 5_000)
            sliced = Asset.load(slice_wav)
            self.assertAlmostEqual(sliced.seconds, 4.0, delta=0.05)

    def test_track_analysis_and_cached_stem(self):
        with TemporaryDirectory() as work:
            work = Path(work)
            p = demo()
            song_ogg = work / 'demo_song.ogg'
            # Encode demo song as OGG to simulate user input
            p.clips.clear()
            p.marks = {0: False}
            p.export_audio(song_ogg)

            info = analyze_track(song_ogg, extract_melody=True, bpm_hint=120)
            self.assertAlmostEqual(info['duration'], 16.0, delta=0.1)
            self.assertTrue(info['stereo']['fast_stem_viable'])
            self.assertTrue(55.0 <= info['rhythm']['bpm'] <= 245.0)
            self.assertGreater(len(info['bars']), 3)
            self.assertGreaterEqual(len(info['sections']), 1)

            asset = Asset.load(song_ogg)
            stem1 = cached_stem(asset, method='fast', cache_root=work / 'stem_cache')
            stem2 = cached_stem(asset, method='fast', cache_root=work / 'stem_cache')
            self.assertEqual(stem1.data.shape, asset.data.shape)
            self.assertTrue(np.array_equal(stem1.data, stem2.data))

    def test_declarative_arranger_full_pipeline(self):
        with TemporaryDirectory() as work:
            work = Path(work)
            # Prepare an OGG song + a custom sample
            p_demo = demo()
            song_wav = work / 'game_bgm.wav'
            write_wav(song_wav, p_demo.song.data)
            song_ogg = work / 'game_bgm.ogg'
            p_demo.clips.clear()
            p_demo.marks = {0: False}
            p_demo.export_audio(song_ogg)

            spec = {
                'title': 'Agent Test Remix',
                'song': str(song_ogg),
                'stem': 'fast',
                'bpm': 120.0,
                'beat_offset': 0.0,
                'music_db': -3.0,
                'auto_headroom_db': -0.8,
                'bank': {'include_stock': True},
                'vocal_marks': [
                    {'beat': 0, 'instrumental': False},
                    {'beat': 8, 'instrumental': True},
                    {'beat': 24, 'instrumental': False},
                ],
                'clips': [
                    {
                        'asset': 'boy-next-door',
                        'beat': 4.0,
                        'auto_trim': True,
                        'beats': 2.0,
                        'target_rms_db': -14.0,
                        'fx': [
                            {'type': 'drive', 'amount': 1.8},
                            {'type': 'compress', 'threshold_db': -16.0, 'ratio': 4.0},
                            {'type': 'delay', 'beats': 0.5, 'feedback': 0.35, 'mix': 0.3, 'ping_pong': True},
                            {'type': 'reverb', 'mix': 0.3, 'decay': 1.2, 'tail_sec': 1.0},
                        ],
                    },
                ],
                'patterns': [
                    {
                        'asset': 'billy-one-two-three',
                        'segment': 0,
                        'start_beat': 8.0,
                        'step_beats': 0.5,
                        'steps': 'x.g.X.x.',
                        'repeat': 1,
                        'duration_beats': 0.45,
                        'gain': -6.0,
                        'ghost_gain': -12.0,
                        'pitches': [0, 2, 4, 7],
                    },
                ],
                'buildups': [
                    {
                        'asset': 'billy-one-two-three',
                        'trim_in': 0.28,
                        'trim_out': 0.50,
                        'start_beat': 12.0,
                        'stages': [
                            {'beats': 2.0, 'step_beats': 1.0},
                            {'beats': 1.0, 'step_beats': 0.5},
                        ],
                        'gain_ramp': [-18.0, -5.0],
                        'pitch_ramp': [-2.0, 4.0],
                        'curve': 1.4,
                    },
                ],
                'melodies': [
                    {
                        'asset': 'thats-amazing',
                        'use_best_tonal_slice': True,
                        'start_beat': 16.0,
                        'gain': -6.0,
                        'notes': [
                            [0.0, 1.0, 'C3'],
                            [1.0, 1.0, 'E3'],
                            [2.0, 1.0, 'G3'],
                            [3.0, 1.0, 'A3'],
                        ],
                    },
                ],
                'chains': [
                    {
                        'start_beat': 24.0,
                        'gap_beats': 0.25,
                        'auto_trim': True,
                        'gain': -5.0,
                        'items': ['attention', 'come-on-college-boy'],
                    },
                ],
            }
            spec_path = work / 'remix.json'
            spec_path.write_text(json.dumps(spec), encoding='utf-8')

            proj = build_project(spec_path)
            self.assertEqual(len(proj.clips), 1 + 4 + 4 + 4 + 2)
            # Verify crescendo & pitch-riser buildup clips increase monotonically
            roll_clips = [c for c in proj.clips if 5.9 <= c.start <= 7.6]
            self.assertEqual(len(roll_clips), 4)
            self.assertLess(roll_clips[0].gain, roll_clips[-1].gain)
            self.assertLess(roll_clips[0].pitch, roll_clips[-1].pitch)
            for c in proj.clips:
                self.assertLessEqual(c.trim_out, proj.bank[c.asset].seconds)

            gachi_out = work / 'remix.gachi'
            ogg_out = work / 'remix.ogg'
            png_out = work / 'remix.png'
            proj.save(gachi_out)
            reloaded = Project.load(gachi_out)
            self.assertEqual(len(reloaded.clips), len(proj.clips))
            diag = mix_diagnostics(reloaded)
            self.assertLessEqual(diag['clipped_samples'], 10)
            self.assertLessEqual(diag['peak_db'], -0.5)
            self.assertIn('percentiles_db', diag)
            self.assertIn('top_peaks', diag)
            self.assertGreaterEqual(len(diag['top_peaks']), 1)

            reloaded.export_audio(ogg_out)
            render_timeline_png(reloaded, png_out)
            self.assertGreater(ogg_out.stat().st_size, 10_000)
            self.assertGreater(png_out.stat().st_size, 5_000)


if __name__ == '__main__':
    unittest.main()
