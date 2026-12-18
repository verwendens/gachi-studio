"""Export 4 shareable highlight clips (MP3 + OGG) from the rendered master WAV."""
import sys
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from audio import Asset, RATE, encode_wav, frames, write_wav

HIGHLIGHTS = [
    ('01_bells_gachi_melody',    60.75,  79.80, 0.08, 0.45),
    ('02_drum_drop_1_2_3',      147.80, 182.20, 0.12, 0.50),
    ('03_funky_club_breakdown', 244.80, 263.00, 0.08, 0.45),
    ('04_grand_finale_drop',    303.58, 327.08, 0.03, 0.15),
]


def main():
    master_wav = ROOT / 'out' / 'mounts_1d_gachi' / 'mounts_1d_gachi.wav'
    out_dir = ROOT / 'out' / 'mounts_1d_gachi' / 'highlights'
    out_dir.mkdir(parents=True, exist_ok=True)
    master = Asset.load(master_wav)

    for name, t0, t1, fi_sec, fo_sec in HIGHLIGHTS:
        seg = master.data[frames(t0):min(len(master.data), frames(t1))].copy()
        fi = min(len(seg) // 4, frames(fi_sec))
        fo = min(len(seg) // 4, frames(fo_sec))
        if fi > 1:
            seg[:fi] *= (0.5 * (1.0 - np.cos(np.linspace(0.0, np.pi, fi, dtype=np.float32))))[:, None]
        if fo > 1:
            seg[-fo:] *= (0.5 * (1.0 + np.cos(np.linspace(0.0, np.pi, fo, dtype=np.float32))))[:, None]
        pk = float(np.max(np.abs(seg)))
        if pk > 1e-6:
            seg *= min(1.8, 0.912 / pk)
        tmp_wav = out_dir / f'.{name}.tmp.wav'
        mp3_out = out_dir / f'{name}.mp3'
        ogg_out = out_dir / f'{name}.ogg'
        write_wav(tmp_wav, seg)
        encode_wav(tmp_wav, mp3_out, bitrate='192k')
        encode_wav(tmp_wav, ogg_out)
        tmp_wav.unlink(missing_ok=True)
        print(f'OK {name:25s} ({len(seg)/RATE:5.2f}s) -> .mp3 ({mp3_out.stat().st_size//1024} KB), .ogg ({ogg_out.stat().st_size//1024} KB)')


if __name__ == '__main__':
    main()
