"""Generate clean, naturally-released micro-chop WAV assets in samples/chops/."""
import sys
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from audio import Asset, RATE, frames, write_wav


def make_chop(src_path, t0, t1, fade_in_ms=6.0, fade_out_ms=45.0):
    a = Asset.load(src_path)
    seg = a.data[frames(t0):min(len(a.data), frames(t1))].copy()
    fi = min(len(seg) // 2, int(fade_in_ms * 0.001 * RATE))
    fo = min(len(seg) // 2, int(fade_out_ms * 0.001 * RATE))
    if fi > 1:
        seg[:fi] *= (0.5 * (1.0 - np.cos(np.linspace(0.0, np.pi, fi, dtype=np.float32))))[:, None]
    if fo > 1:
        seg[-fo:] *= (0.5 * (1.0 + np.cos(np.linspace(0.0, np.pi, fo, dtype=np.float32))))[:, None]
    return seg


def main():
    out_dir = ROOT / 'samples' / 'chops'
    out_dir.mkdir(parents=True, exist_ok=True)
    z_dir = ROOT / 'samples' / 'zvukipro'
    a_dir = ROOT / 'assets'

    chops = [
        ('chop-boy-college', a_dir / 'come-on-college-boy.mp3', 0.750, 1.175, 6, 40),
        ('chop-boy-boss',    z_dir / 'get-your-ass.mp3',        1.970, 2.440, 6, 45),
        ('chop-boy-van',     a_dir / 'boy-next-door.mp3',       0.000, 0.275, 4, 85),
        ('chop-move',        z_dir / 'move-move-move.mp3',      0.780, 1.240, 6, 45),
        ('chop-yes',         z_dir / 'yes-sir.mp3',             0.080, 0.860, 6, 40),
        ('chop-yah',         z_dir / 'yah-bro.mp3',             0.090, 0.365, 6, 95),
        ('chop-ouch',        z_dir / 'ouch-that-hurt.mp3',      0.000, 0.620, 4, 35),
        ('chop-oh',          z_dir / 'ouch-that-hurt.mp3',      0.890, 1.310, 6, 50),
        ('chop-huh',         z_dir / 'uh-you-like-that.mp3',    0.000, 0.460, 6, 55),
        ('chop-uh',          z_dir / 'agh.mp3',                 0.150, 0.480, 4, 40),
        ('chop-grunt1',      z_dir / 'oh-my-shoulder.mp3',      2.300, 2.620, 6, 45),
        ('chop-grunt2',      z_dir / 'oh-my-shoulder.mp3',      2.860, 3.260, 6, 55),
        ('chop-slap',        z_dir / 'ahhhhhhh.mp3',            0.405, 0.595, 2, 45),
        ('chop-ah-note',     z_dir / 'ahhhhhhh.mp3',            0.715, 1.045, 18, 55),
        ('chop-ha-note',     z_dir / 'haaaaa.mp3',              0.430, 0.980, 25, 70),
    ]

    for name, src, t0, t1, fi, fo in chops:
        data = make_chop(src, t0, t1, fi, fo)
        dest = out_dir / f'{name}.wav'
        write_wav(dest, data)
        print(f'OK {dest.name:22s} ({len(data)/RATE:.3f}s)')


if __name__ == '__main__':
    main()
