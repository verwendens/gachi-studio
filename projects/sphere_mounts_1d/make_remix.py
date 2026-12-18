"""Compose v5 Studio FX & High-Impact Dynamics Master for Sphere's mounts_1d.ogg:
- Preserves original untouched mounts_1d.ogg (325.744s)
- Clean, naturally-released micro-chops (zero word cutoffs!)
- Full studio DSP FX: cavernous dungeon reverb, tempo-synced ping-pong delays,
  pre-verb vocal swells, warm drive/saturation, punchy compression, stereo panning,
  filter-opening EDM slap rolls, and continuous 1-octave vocal scream risers!
- Massive, unmistakable buildups & spot loudness on drops (especially S08->S09 and S15->S16)!
"""
import argparse
import json
from pathlib import Path

parser = argparse.ArgumentParser(description='Generate Sphere mounts_1d Gachi Version JSON spec')
parser.add_argument('--song', help='Path to mounts_1d.ogg (defaults to work/mounts_1d.ogg)')
_args = parser.parse_args()

root = Path(__file__).resolve().parents[2]
song_path = Path(_args.song).resolve() if _args.song else (root / 'work' / 'mounts_1d.ogg').resolve()
BPM = 117.454
BEAT = 60.0 / BPM

S = {
    1: 0.000,    # Solo medieval harpsichord/lead
    2: 19.780,   # Lead + dark synth bass & pads
    3: 40.386,   # Solo mournful oboe
    4: 60.899,   # Bright celesta bells + harp
    5: 81.544,   # Deep dark cello drone
    6: 101.816,  # HUGE epic orchestral strings & brass
    7: 122.172,  # Music box / piano + flute
    8: 142.665,  # Cello + harp + oboe (buildup #1!)
    9: 163.039,  # DRUMS DROP IN! Electronic groove
    10: 183.454, # Drums + epic synth pads
    11: 203.823, # Trance / ethnic percussion groove
    12: 224.311, # Full percussion + strings + lead
    13: 245.083, # FUNKY SYNCOPATED CLUB BREAKDOWN!
    14: 264.278, # Soaring cinematic orchestral climax
    15: 284.748, # Harpsichord lead + epic strings (buildup #2!)
    16: 305.228, # GRAND FINALE — all layers together!
}

MELODY_A = [
    [0.0, 0.9, 'D4'],
    [1.0, 0.45, 'E4'],
    [1.5, 0.45, 'F4'],
    [2.0, 0.9, 'D4'],
    [3.0, 0.9, 'G4'],
    [4.0, 0.9, 'E4'],
    [5.0, 1.8, 'F4'],
    [7.0, 0.85, 'G4'],
]
MELODY_B = [
    [8.0, 0.9, 'D4'],
    [9.0, 0.45, 'E4'],
    [9.5, 0.45, 'F4'],
    [10.0, 0.9, 'D4'],
    [11.0, 0.9, 'A4'],
    [12.0, 0.9, 'E4'],
    [13.0, 0.9, 'G4'],
    [14.0, 0.9, 'F4'],
    [15.0, 0.9, 'A4'],
]
MELODY_FULL_32 = (
    MELODY_A + MELODY_B +
    [[b + 16.0, d, n] for b, d, n in MELODY_A] +
    [[b + 16.0, d, n] for b, d, n in MELODY_B]
)
MELODY_HALF_2 = (
    [[b + 16.0, d, n] for b, d, n in MELODY_A] +
    [[b + 16.0, d, n] for b, d, n in MELODY_B]
)

OPERA_NOTES = [
    [0.0, 3.4, 'D4'],
    [4.0, 1.8, 'C4'],
    [6.0, 1.8, 'F4'],
    [8.0, 3.4, 'D4'],
    [12.0, 1.8, 'E4'],
    [14.0, 1.8, 'F4'],
    [16.0, 3.4, 'D4'],
    [20.0, 1.8, 'C4'],
    [22.0, 1.8, 'F4'],
    [24.0, 3.4, 'A3'],
    [28.0, 1.8, 'C4'],
    [30.0, 1.8, 'D4'],
]

# Clean naturally-released micro-chops
SLAP       = {'asset': 'chop-slap'}
SCREAM     = {'asset': 'chop-ah-note', 'base_note': 62.9}
ROAR       = {'asset': 'chop-ha-note', 'base_note': 60.8}
AGH        = {'asset': 'chop-uh'}
GRUNT1     = {'asset': 'chop-grunt1'}
GRUNT2     = {'asset': 'chop-grunt2'}
W_BOY      = {'asset': 'chop-boy-college'}
W_BOY_BOSS = {'asset': 'chop-boy-boss'}
W_MOVE     = {'asset': 'chop-move'}
W_OUCH     = {'asset': 'chop-ouch'}
W_OH       = {'asset': 'chop-oh'}
W_HUH      = {'asset': 'chop-huh'}
W_YAH      = {'asset': 'chop-yah'}
W_YES      = {'asset': 'chop-yes'}

# ==============================================================================
# STUDIO FX CHAINS
# ==============================================================================
FX_DUNGEON = [
    {'type': 'filter', 'hp_hz': 140.0},
    {'type': 'compress', 'threshold_db': -18.0, 'ratio': 3.5, 'makeup_db': 1.5, 'ceiling_db': -1.5},
    {'type': 'reverb', 'mix': 0.44, 'decay': 2.0, 'predelay_ms': 26.0, 'lp_hz': 6500.0},
]
FX_ATTENTION = [
    {'type': 'preverb', 'swell_sec': 0.55, 'decay': 1.3, 'mix': 0.55, 'hp_hz': 380.0, 'lp_hz': 6500.0},
    {'type': 'drive', 'amount': 2.2, 'mix': 0.8},
    {'type': 'compress', 'threshold_db': -18.0, 'ratio': 5.0, 'makeup_db': 3.0, 'ceiling_db': -1.0},
    {'type': 'delay', 'beats': 0.5, 'feedback': 0.36, 'mix': 0.28, 'ping_pong': True, 'taps': 4},
    {'type': 'reverb', 'mix': 0.36, 'decay': 1.7, 'predelay_ms': 20.0},
]
FX_DROP_LINE = [
    {'type': 'drive', 'amount': 1.7, 'mix': 0.75},
    {'type': 'compress', 'threshold_db': -17.0, 'ratio': 4.5, 'makeup_db': 2.5, 'ceiling_db': -1.0},
    {'type': 'delay', 'beats': 0.5, 'feedback': 0.35, 'mix': 0.28, 'ping_pong': True, 'taps': 4},
    {'type': 'reverb', 'mix': 0.22, 'decay': 1.1},
]
FX_PUNCH_WORD = [
    {'type': 'drive', 'amount': 1.6, 'mix': 0.65},
    {'type': 'compress', 'threshold_db': -17.0, 'ratio': 4.0, 'makeup_db': 2.0, 'ceiling_db': -1.2},
    {'type': 'reverb', 'mix': 0.18, 'decay': 0.85, 'tail_sec': 0.65},
]
FX_FUNK_WORD = [
    {'type': 'drive', 'amount': 1.9, 'mix': 0.75},
    {'type': 'compress', 'threshold_db': -16.0, 'ratio': 4.5, 'makeup_db': 2.5, 'ceiling_db': -1.0},
    {'type': 'delay', 'beats': 0.25, 'feedback': 0.22, 'mix': 0.20, 'ping_pong': True, 'taps': 2},
]
FX_IMPACT_SLAP = [
    {'type': 'drive', 'amount': 2.8, 'mix': 0.9},
    {'type': 'compress', 'threshold_db': -16.0, 'ratio': 6.0, 'makeup_db': 3.0, 'ceiling_db': -1.0},
    {'type': 'reverb', 'mix': 0.46, 'decay': 1.9, 'predelay_ms': 12.0, 'hp_hz': 110.0, 'lp_hz': 9500.0},
]
FX_BUILD_SLAP = [
    {'type': 'drive', 'amount': 2.5, 'mix': 0.85},
    {'type': 'compress', 'threshold_db': -16.0, 'ratio': 5.0, 'makeup_db': 2.5, 'ceiling_db': -1.2},
]
FX_GROOVE_SLAP = [
    {'type': 'drive', 'amount': 2.2, 'mix': 0.8},
    {'type': 'compress', 'threshold_db': -17.0, 'ratio': 5.0, 'makeup_db': 3.0, 'ceiling_db': -1.0},
    {'type': 'reverb', 'mix': 0.14, 'decay': 0.65, 'hp_hz': 300.0, 'tail_sec': 0.45},
]
FX_BUILD_WORD = [
    {'type': 'drive', 'amount': 2.2, 'mix': 0.85},
    {'type': 'compress', 'threshold_db': -16.0, 'ratio': 5.0, 'makeup_db': 3.0, 'ceiling_db': -1.2},
    {'type': 'reverb', 'mix': 0.24, 'decay': 1.0, 'tail_sec': 0.6},
]
FX_CHOIR = [
    {'type': 'pan', 'pan': 0.0, 'width': 1.45},
    {'type': 'compress', 'threshold_db': -18.0, 'ratio': 3.5, 'makeup_db': 2.0, 'ceiling_db': -1.5},
    {'type': 'reverb', 'mix': 0.42, 'decay': 1.75, 'lp_hz': 6800.0, 'tail_sec': 1.4},
]
FX_LEAD = [
    {'type': 'drive', 'amount': 1.45, 'mix': 0.6},
    {'type': 'compress', 'threshold_db': -17.0, 'ratio': 4.0, 'makeup_db': 2.0, 'ceiling_db': -1.5},
    {'type': 'reverb', 'mix': 0.22, 'decay': 0.9, 'tail_sec': 0.65},
]
FX_OUTRO = [
    {'type': 'compress', 'threshold_db': -17.0, 'ratio': 4.0, 'makeup_db': 2.0, 'ceiling_db': -1.2},
    {'type': 'delay', 'beats': 0.75, 'feedback': 0.30, 'mix': 0.22, 'ping_pong': True, 'taps': 3},
    {'type': 'reverb', 'mix': 0.38, 'decay': 2.2, 'predelay_ms': 22.0},
]
FX_VOCAL_RISER = [
    {'type': 'riser', 'semitones': 12.0, 'lp_start': 480.0, 'lp_end': 14500.0, 'curve': 1.45},
    {'type': 'drive', 'amount': 2.3, 'mix': 0.85},
    {'type': 'compress', 'threshold_db': -15.0, 'ratio': 4.5, 'makeup_db': 3.0, 'ceiling_db': -1.0},
    {'type': 'pan', 'pan': 0.0, 'width': 1.5},
    {'type': 'reverb', 'mix': 0.45, 'decay': 1.8, 'tail_sec': 1.2},
]


def phrase(origin, beat, asset, rms=-15.5, fx=None, **kw):
    c = {'origin': origin, 'beat': beat, 'asset': asset, 'auto_trim': True}
    if 'gain' not in kw:
        c['target_rms_db'] = rms
    if fx is not None:
        c['fx'] = fx
    c.update(kw)
    return c


def chop(origin, beat, word_dict, rms=-16.0, fx=None, pan=None, **kw):
    c = {**word_dict, 'origin': origin, 'beat': beat, 'auto_trim': False}
    if 'gain' not in kw:
        c['target_rms_db'] = rms
    chain = list(fx) if fx else []
    if pan is not None:
        chain.append({'type': 'pan', 'pan': float(pan)})
    if chain:
        c['fx'] = chain
    c.update(kw)
    return c


def slap_pat(origin, start_beat, steps, repeat=1, gain=-8.0, accent_gain=-5.0, ghost_gain=-13.5, step_beats=0.5, **kw):
    p = {
        **SLAP,
        'origin': origin,
        'start_beat': start_beat,
        'step_beats': step_beats,
        'steps': steps,
        'repeat': repeat,
        'gain': gain,
        'accent_gain': accent_gain,
        'ghost_gain': ghost_gain,
    }
    p.update(kw)
    return p


def agh_pat(origin, start_beat, steps, repeat=1, gain=-10.0, accent_gain=-7.5, ghost_gain=-15.0, step_beats=0.5, **kw):
    p = {
        **AGH,
        'origin': origin,
        'start_beat': start_beat,
        'step_beats': step_beats,
        'steps': steps,
        'repeat': repeat,
        'gain': gain,
        'accent_gain': accent_gain,
        'ghost_gain': ghost_gain,
    }
    p.update(kw)
    return p


def billy_countdown_into(target_origin, base_rms=-12.5):
    """Huge, stereo-panning, arena-reverbed & compressed '1... 2... 3!' hitting hard into the drop!"""
    fx1 = [
        {'type': 'drive', 'amount': 1.9},
        {'type': 'compress', 'threshold_db': -18.0, 'ratio': 5.0, 'makeup_db': 3.0, 'ceiling_db': -1.0},
        {'type': 'pan', 'pan': -0.32},
        {'type': 'reverb', 'mix': 0.28, 'decay': 1.3, 'tail_sec': 0.9},
    ]
    fx2 = [
        {'type': 'drive', 'amount': 2.2},
        {'type': 'compress', 'threshold_db': -18.0, 'ratio': 5.0, 'makeup_db': 3.5, 'ceiling_db': -1.0},
        {'type': 'pan', 'pan': 0.32},
        {'type': 'reverb', 'mix': 0.32, 'decay': 1.4, 'tail_sec': 1.0},
    ]
    fx3 = [
        {'type': 'drive', 'amount': 2.6},
        {'type': 'compress', 'threshold_db': -18.0, 'ratio': 5.5, 'makeup_db': 4.0, 'ceiling_db': -0.8},
        {'type': 'pan', 'pan': 0.0, 'width': 1.35},
        {'type': 'delay', 'beats': 0.5, 'feedback': 0.30, 'mix': 0.24, 'ping_pong': True, 'taps': 3},
        {'type': 'reverb', 'mix': 0.42, 'decay': 1.8, 'tail_sec': 1.3},
    ]
    return [
        {'asset': 'gachi-55981', 'start': target_origin - 3.0 * BEAT, 'trim_in': 0.28, 'trim_out': 0.98, 'duration': 0.50, 'target_rms_db': base_rms - 1.5, 'max_peak_db': -1.5, 'fx': fx1},
        {'asset': 'gachi-55981', 'start': target_origin - 2.0 * BEAT, 'trim_in': 1.20, 'trim_out': 1.88, 'duration': 0.50, 'target_rms_db': base_rms - 0.5, 'max_peak_db': -1.2, 'fx': fx2},
        {'asset': 'gachi-55981', 'start': target_origin - 1.0 * BEAT, 'trim_in': 2.05, 'trim_out': 2.71, 'duration': 0.52, 'target_rms_db': base_rms + 1.0, 'max_peak_db': -0.8, 'fx': fx3},
    ]


clips = []
patterns = []
buildups = []
melodies = []

# ==============================================================================
# ACT I — WELCOME TO THE DUNGEON (Sections 1–4)
# ==============================================================================

# S01 (00:00.0): Clean solo fantasy theme -> cavernous Dungeon Master + filtered slap pickup into S02!
clips += [
    phrase(S[1], 24.0, 'dungeon-master', rms=-16.5, fx=FX_DUNGEON),
]
patterns += [
    slap_pat(S[2] - 4.0 * BEAT, 0.0, 'x.x.x.x.', repeat=1, step_beats=0.5,
             gain_ramp=[-17.0, -7.0], pitch_ramp=[-2.0, 1.5], lp_ramp=[1200, 12000],
             pan_pattern=[-0.3, 0.3], fx=FX_BUILD_SLAP, curve=1.3),
]

# S02 (00:19.8): Bass & pads enter -> echoed Welcome + shaded slaps & stereo single words
clips += [
    phrase(S[2], 0.0, 'welcome-to-the-club', auto_trim=False, trim_in=0.20, trim_out=1.40,
           rms=-15.5, fx=FX_DROP_LINE),
    chop(S[2], 14.0, W_BOY, rms=-16.0, fx=FX_PUNCH_WORD, pan=-0.35),
    chop(S[2], 22.0, W_YAH, rms=-16.5, fx=FX_PUNCH_WORD, pan=0.35),
    chop(S[2], 30.0, W_YES, rms=-15.5, fx=FX_PUNCH_WORD, pan=0.0),
]
patterns += [
    slap_pat(S[2], 0.0, '..x..gX.', repeat=4, gain=-9.0, accent_gain=-6.5, ghost_gain=-15.0),
    agh_pat(S[2], 16.0, '......g. ....g.x.', repeat=1, gain=-12.0, ghost_gain=-16.5, pan_pattern=[-0.4, 0.4]),
]

# S03 (00:40.4): Solo oboe -> dark dungeon atmosphere!
clips += [
    chop(S[3], 6.0, W_HUH, rms=-17.5, fx=FX_DUNGEON, pan=-0.35),
    phrase(S[3], 16.0, 'deep-dark-fantasies', rms=-16.5, fx=FX_DUNGEON),
    chop(S[3], 26.0, W_OH, rms=-17.5, fx=FX_DUNGEON, pan=0.35),
    chop(S[3], 30.0, W_YES, rms=-16.5, fx=FX_DUNGEON, pan=0.0),
]

# S04 (01:00.9): Celesta bells + harp -> stereo punchy words first half, plate-reverbed singing Billy second half!
clips += [
    chop(S[4], 0.0, W_BOY, rms=-16.0, fx=FX_PUNCH_WORD, pan=-0.4),
    chop(S[4], 4.0, W_YAH, rms=-16.5, fx=FX_PUNCH_WORD, pan=0.4),
    chop(S[4], 8.0, W_BOY_BOSS, rms=-15.5, fx=FX_PUNCH_WORD, pan=-0.25),
    chop(S[4], 12.0, W_YES, rms=-15.5, fx=FX_PUNCH_WORD, pan=0.25),
]
patterns += [
    slap_pat(S[4], 16.0, '..x..gX.', repeat=2, gain=-9.0, accent_gain=-6.5, ghost_gain=-15.0),
]
melodies += [
    {
        **SCREAM,
        'origin': S[4],
        'start_beat': 0.0,
        'target_rms_db': -15.5,
        'legato': 0.92,
        'fx': FX_LEAD,
        'notes': MELODY_HALF_2 + [[32.0, 1.5, 'D4']],
    }
]

# ==============================================================================
# ACT II — DEEP DARK ORCHESTRA & MASSIVE PRO BUILDUP #1 (Sections 5–8)
# ==============================================================================

# S05 (01:21.5): Deep dark cello drone -> booming dungeon slaps + cavernous phrases
patterns += [
    slap_pat(S[5], 0.0, '....X...', repeat=4, gain=-8.0, accent_gain=-6.0, step_beats=1.0,
             pitches=[-2, -1, -2, 0], fx=[{'type': 'reverb', 'mix': 0.35, 'decay': 1.6, 'tail_sec': 1.0}]),
]
clips += [
    chop(S[5], 6.0, GRUNT1, gain=-5.5, fx=FX_DUNGEON, pan=-0.3),
    phrase(S[5], 16.0, 'dont-touch-me-there', rms=-16.5, fx=FX_DUNGEON),
    chop(S[5], 26.0, W_OUCH, rms=-17.0, fx=FX_DUNGEON, pan=0.35),
    chop(S[5], 30.0, W_OH, rms=-16.5, fx=FX_DUNGEON, pan=-0.25),
]

# S06 (01:41.8): Epic orchestral strings -> WIDE CATHEDRAL HAAAAA CHOIR + dynamic slaps + echoed punchline!
patterns += [
    slap_pat(S[6], 0.0, '..x..gX.', repeat=4, gain=-8.0, accent_gain=-5.8, ghost_gain=-14.5),
]
melodies += [
    {
        **ROAR,
        'origin': S[6],
        'start_beat': 0.0,
        'target_rms_db': -15.0,
        'legato': 0.96,
        'fx': FX_CHOIR,
        'notes': OPERA_NOTES + [[32.0, 2.2, 'D4']],
    }
]
clips += [
    phrase(S[6], 29.0, 'thats-amazing', rms=-15.0, fx=FX_DROP_LINE),
]

# S07 (02:02.2): Music box / piano + flute -> bouncing stereo micro-chop groove!
patterns += [
    agh_pat(S[7], 0.0, '....g... ..x.g...', repeat=2, gain=-11.0, ghost_gain=-16.0,
            pitches=[0, 2, 0, -2], pan_pattern=[-0.5, 0.5]),
    slap_pat(S[7], 16.0, '..x..gX. ..x.gxX.', repeat=1, gain=-8.5, accent_gain=-6.0, ghost_gain=-14.5),
]
clips += [
    chop(S[7], 3.0, W_HUH, rms=-16.5, fx=FX_PUNCH_WORD, pan=-0.45),
    chop(S[7], 7.0, W_YAH, rms=-16.5, fx=FX_PUNCH_WORD, pan=0.45),
    chop(S[7], 11.0, W_BOY, rms=-16.0, fx=FX_PUNCH_WORD, pan=-0.35),
    chop(S[7], 15.0, W_YES, rms=-16.0, fx=FX_PUNCH_WORD, pan=0.35),
    chop(S[7], 19.0, W_OUCH, rms=-16.5, fx=FX_PUNCH_WORD, pan=-0.4),
    chop(S[7], 23.0, W_OH, rms=-16.5, fx=FX_PUNCH_WORD, pan=0.4),
    chop(S[7], 27.0, W_MOVE, rms=-15.0, fx=FX_PUNCH_WORD, pan=-0.3),
    chop(S[7], 30.0, W_MOVE, rms=-14.5, fx=FX_PUNCH_WORD, pan=0.3, pitch=2.0),
]

# S08 (02:22.7): MASSIVE EDM BUILDUP #1 -> Pre-verb ATTENTION! + 1-octave vocal riser + filter-opening ping-pong slap roll + 1-2-3!
clips += [
    phrase(S[8], 12.0, 'attention', rms=-13.5, max_peak_db=-1.2, fx=FX_ATTENTION),
    # Continuous 1-octave pitch-rising Gachi vocal swell across beats 25.5..35.8!
    {
        **ROAR,
        'origin': S[8],
        'beat': 25.5,
        'beats': 10.3,
        'pitch': 1.0,
        'target_rms_db': -13.0,
        'max_peak_db': -1.2,
        'fx': FX_VOCAL_RISER,
    },
] + billy_countdown_into(S[9], base_rms=-12.5)

buildups += [
    # Filter-opening, ping-pong, pitch-rising, compressed slap roll!
    {
        **SLAP,
        'origin': S[8],
        'start_beat': 24.5,
        'stages': [
            {'beats': 4.0, 'step_beats': 1.0},
            {'beats': 4.0, 'step_beats': 0.5},
            {'beats': 2.0, 'step_beats': 0.25},
            {'beats': 1.5, 'step_beats': 0.125},
        ],
        'gain_ramp': [-14.0, -0.5],
        'pitch_ramp': [-3.0, 6.0],
        'lp_ramp': [900.0, 17000.0],
        'pan_pattern': [-0.45, 0.45],
        'fx': FX_BUILD_SLAP,
        'curve': 1.35,
    },
    # Driven rising 'UH!' chop layer swirling L/R under the roll!
    {
        **AGH,
        'origin': S[8],
        'start_beat': 28.5,
        'stages': [
            {'beats': 4.0, 'step_beats': 1.0},
            {'beats': 2.0, 'step_beats': 0.5},
            {'beats': 1.5, 'step_beats': 0.25},
        ],
        'gain_ramp': [-14.0, -3.5],
        'pitch_ramp': [-2.0, 5.0],
        'pan_pattern': [0.5, -0.5],
        'fx': FX_BUILD_SLAP,
        'curve': 1.3,
    },
]

# ==============================================================================
# ACT III — THE GYM DROP & PERCUSSION GROOVE (Sections 9–13)
# ==============================================================================

# S09 (02:43.0): DRUMS DROP IN! Huge impact slap boom + ping-pong delayed Boy next door + crisp stereo groove!
patterns += [
    slap_pat(S[9], 0.0, '..X..gX.', repeat=4, gain=-7.5, accent_gain=-5.0, ghost_gain=-14.0),
    agh_pat(S[9], 0.0, '......g. ..x..gx.', repeat=2, gain=-10.0, ghost_gain=-15.5,
            pitches=[0, 0, -2, 2], pan_pattern=[-0.45, 0.45]),
]
clips += [
    {**SLAP, 'origin': S[9], 'beat': 0.0, 'target_rms_db': -12.0, 'max_peak_db': -1.0, 'fx': FX_IMPACT_SLAP},
    phrase(S[9], 0.0, 'boy-next-door', rms=-13.5, max_peak_db=-1.2, fx=FX_DROP_LINE),
    chop(S[9], 7.0, W_YAH, rms=-15.5, fx=FX_PUNCH_WORD, pan=-0.4),
    chop(S[9], 11.0, W_HUH, rms=-15.5, fx=FX_PUNCH_WORD, pan=0.4),
    chop(S[9], 15.0, W_YES, rms=-15.0, fx=FX_PUNCH_WORD, pan=0.0),
    chop(S[9], 19.0, W_BOY_BOSS, rms=-15.0, fx=FX_PUNCH_WORD, pan=-0.35),
    chop(S[9], 23.0, W_MOVE, rms=-15.0, fx=FX_PUNCH_WORD, pan=0.35),
    chop(S[9], 27.0, W_OH, rms=-15.5, fx=FX_PUNCH_WORD, pan=-0.3),
    chop(S[9], 31.0, W_YES, rms=-14.5, fx=FX_DROP_LINE, pitch=2.0),
]

# S10 (03:03.5): Drums + epic pads -> FULL 32-BEAT MELODIC GACHI LEAD + SHADED SLAP GROOVE!
patterns += [
    slap_pat(S[10], 0.0, '..X..gX.', repeat=4, gain=-8.0, accent_gain=-5.5, ghost_gain=-14.5),
]
melodies += [
    {
        **SCREAM,
        'origin': S[10],
        'start_beat': 0.0,
        'target_rms_db': -15.0,
        'legato': 0.90,
        'fx': FX_LEAD,
        'notes': MELODY_FULL_32 + [[32.0, 1.5, 'D4']],
    }
]

# S11 (03:23.8): TRANCE / ETHNIC PERCUSSION -> Wide stereo ping-pong chops + driven shouting!
patterns += [
    slap_pat(S[11], 0.0, '..X.gxX. ..X.gxX.', repeat=2, gain=-8.0, accent_gain=-5.5, ghost_gain=-14.5),
    agh_pat(S[11], 0.0, 'x..g..x. x.g..x..', repeat=2, gain=-10.0, ghost_gain=-15.5,
            pitches=[0, 2, 0, -2, 3, 0], pan_pattern=[-0.5, 0.5]),
    {
        **GRUNT1,
        'origin': S[11],
        'start_beat': 16.0,
        'step_beats': 0.5,
        'steps': '...x...g ...x.X..',
        'repeat': 1,
        'gain': -5.0,
        'accent_gain': -3.0,
        'ghost_gain': -10.0,
        'pan_pattern': [0.4, -0.4],
    },
    {
        **W_MOVE,
        'origin': S[11],
        'start_beat': 16.0,
        'step_beats': 0.5,
        'steps': 'x..x..X. ........',
        'repeat': 1,
        'gain': -4.5,
        'accent_gain': -2.5,
        'pitches': [0, 2, 4],
        'pan_pattern': [-0.45, 0.45, 0.0],
        'fx': FX_FUNK_WORD,
    },
]
clips += [
    phrase(S[11], 0.0, 'get-your-ass', auto_trim=False, trim_in=0.20, trim_out=2.45,
           rms=-14.0, max_peak_db=-1.2, fx=FX_DROP_LINE),
    chop(S[11], 12.0, W_BOY_BOSS, rms=-15.0, fx=FX_PUNCH_WORD, pan=-0.4),
    chop(S[11], 14.0, W_BOY, rms=-14.5, fx=FX_PUNCH_WORD, pan=0.4, pitch=2.0),
    chop(S[11], 24.0, W_HUH, rms=-15.5, fx=FX_PUNCH_WORD, pan=-0.35),
    chop(S[11], 28.0, W_YAH, rms=-15.0, fx=FX_PUNCH_WORD, pan=0.35),
    chop(S[11], 30.0, W_YES, rms=-14.5, fx=FX_DROP_LINE),
]

# S12 (03:44.3): Percussion + strings + lead -> Melodic Scream + Wide Cathedral Choir!
patterns += [
    slap_pat(S[12], 0.0, '..X..gX.', repeat=4, gain=-8.0, accent_gain=-5.5, ghost_gain=-14.5),
]
melodies += [
    {
        **SCREAM,
        'origin': S[12],
        'start_beat': 0.0,
        'target_rms_db': -15.5,
        'legato': 0.90,
        'fx': FX_LEAD,
        'notes': MELODY_A + MELODY_B,
    },
    {
        **ROAR,
        'origin': S[12],
        'start_beat': 16.0,
        'target_rms_db': -15.0,
        'legato': 0.95,
        'fx': FX_CHOIR,
        'notes': [
            [0.0, 3.4, 'D4'],
            [4.0, 1.8, 'C4'],
            [6.0, 1.8, 'F4'],
            [8.0, 3.4, 'A3'],
            [12.0, 1.8, 'C4'],
            [14.0, 1.8, 'D4'],
            [16.0, 1.8, 'D4'],
        ],
    },
]

# S13 (04:05.1): SUPER FUNKY CLUB BREAKDOWN!! Wide stereo ping-pong 'BOY!' & 'YAH!' funk riffs + slapback delay!
patterns += [
    slap_pat(S[13], 0.0, '..X..gX. ..X.gxX.', repeat=2, gain=-7.5, accent_gain=-5.2, ghost_gain=-14.0),
    agh_pat(S[13], 0.0, 'x..g.x.. x..g.xx.', repeat=2, gain=-9.5, ghost_gain=-15.0,
            pitches=[0, 3, 5, 0, -2, 0], pan_pattern=[-0.5, 0.5]),
    {
        **GRUNT2,
        'origin': S[13],
        'start_beat': 0.0,
        'step_beats': 1.0,
        'steps': '...g...x',
        'repeat': 4,
        'gain': -5.0,
        'ghost_gain': -10.0,
    },
    {
        **W_BOY,
        'origin': S[13],
        'start_beat': 8.0,
        'step_beats': 0.5,
        'steps': 'x..x..X. ....x...',
        'repeat': 1,
        'gain': -2.5,
        'accent_gain': -0.5,
        'pitches': [0, 3, 5, 3],
        'pan_pattern': [-0.55, 0.55, -0.35, 0.45],
        'fx': FX_FUNK_WORD,
    },
    {
        **W_YAH,
        'origin': S[13],
        'start_beat': 24.0,
        'step_beats': 0.5,
        'steps': 'x..x..X. ..x..X..',
        'repeat': 1,
        'gain': -3.5,
        'accent_gain': -1.5,
        'pitches': [0, 2, 5, 3, 7],
        'pan_pattern': [0.55, -0.55, 0.4, -0.4, 0.0],
        'fx': FX_FUNK_WORD,
    },
]
clips += [
    phrase(S[13], 0.0, 'how-you-like-that', rms=-14.0, max_peak_db=-1.2, fx=FX_DROP_LINE),
    chop(S[13], 6.0, W_HUH, rms=-15.5, fx=FX_PUNCH_WORD, pan=-0.4),
    chop(S[13], 16.0, W_YES, rms=-14.5, fx=FX_DROP_LINE),
    chop(S[13], 18.0, W_OH, rms=-15.5, fx=FX_PUNCH_WORD, pan=0.4),
    chop(S[13], 20.0, W_MOVE, rms=-15.0, fx=FX_PUNCH_WORD, pan=-0.35),
    chop(S[13], 22.0, W_OUCH, rms=-15.5, fx=FX_PUNCH_WORD, pan=0.35),
]

# ==============================================================================
# ACT IV — GRAND FINALE: BOSS OF THE MOUNTAIN (Sections 14–16)
# ==============================================================================

# S14 (04:24.3): Soaring cinematic climax -> Cavernous Dungeon Master + HUGE Cathedral HAAAAA Choir + reverb slaps!
patterns += [
    slap_pat(S[14], 0.0, '....X...', repeat=4, gain=-7.0, accent_gain=-5.0, step_beats=1.0,
             fx=[{'type': 'drive', 'amount': 2.0}, {'type': 'reverb', 'mix': 0.42, 'decay': 1.8, 'tail_sec': 1.2}]),
]
melodies += [
    {
        **ROAR,
        'origin': S[14],
        'start_beat': 0.0,
        'target_rms_db': -14.8,
        'legato': 0.96,
        'fx': FX_CHOIR,
        'notes': OPERA_NOTES + [[32.0, 2.2, 'D4']],
    }
]
clips += [
    phrase(S[14], 0.0, 'dungeon-master', rms=-14.5, fx=FX_DUNGEON),
]

# S15 (04:44.7): MASSIVE, UNMISTAKABLE EDM BUILDUP #2 INTO GRAND FINALE!!
# Pre-verb ATTENTION! + 1-octave screaming vocal riser + loud filter-opening ping-pong slap roll
# + driven rising BOY! chops + ascending opera tension -> sudden silence -> HUGE arena 1-2-3! -> S16 BOOM!
patterns += [
    slap_pat(S[15], 0.0, '..X..gX.', repeat=2, gain=-8.0, accent_gain=-5.5, ghost_gain=-14.5),
]
melodies += [
    {
        **SCREAM,
        'origin': S[15],
        'start_beat': 0.0,
        'target_rms_db': -15.5,
        'legato': 0.90,
        'fx': FX_LEAD,
        'notes': MELODY_A + MELODY_B,
    },
]
clips += [
    phrase(S[15], 16.0, 'attention', rms=-13.0, max_peak_db=-1.0, fx=FX_ATTENTION),
    # Continuous 1-octave screaming Gachi vocal riser soaring RIGHT ABOVE the orchestra (beats 24.5..35.8)!
    {
        **ROAR,
        'origin': S[15],
        'beat': 24.5,
        'beats': 11.3,
        'pitch': 1.0,
        'target_rms_db': -13.0,
        'max_peak_db': -1.5,
        'fx': FX_VOCAL_RISER,
    },
    # Second high harmonic octave riser layer in the final 6 beats for maximum goosebumps!
    {
        **SCREAM,
        'origin': S[15],
        'beat': 30.0,
        'beats': 5.8,
        'pitch': 3.0,
        'target_rms_db': -14.0,
        'max_peak_db': -1.8,
        'fx': FX_VOCAL_RISER,
    },
] + billy_countdown_into(S[16], base_rms=-12.0)

buildups += [
    # LOUD, DRIVEN, FILTER-OPENING, PING-PONG SLAP ROLL (1/4 -> 1/8 -> 1/16 -> 1/32)!
    {
        **SLAP,
        'origin': S[15],
        'start_beat': 24.5,
        'stages': [
            {'beats': 4.0, 'step_beats': 1.0},
            {'beats': 4.0, 'step_beats': 0.5},
            {'beats': 2.0, 'step_beats': 0.25},
            {'beats': 1.5, 'step_beats': 0.125},
        ],
        'gain_ramp': [-12.5, -0.5],
        'pitch_ramp': [-2.0, 8.0],
        'lp_ramp': [1000.0, 18000.0],
        'pan_pattern': [-0.5, 0.5],
        'fx': FX_BUILD_SLAP,
        'curve': 1.35,
    },
    # Full-duration driven & stereo-bouncing 'BOY!' riser hits punching through the orchestra!
    {
        **W_BOY,
        'origin': S[15],
        'start_beat': 28.5,
        'stages': [
            {'beats': 4.0, 'step_beats': 1.0},
            {'beats': 3.5, 'step_beats': 0.5},
        ],
        'allow_overlap': True,
        'gain_ramp': [-8.5, 0.0],
        'pitch_ramp': [0.0, 6.5],
        'pan_pattern': [-0.55, 0.55],
        'fx': FX_BUILD_WORD,
        'curve': 1.3,
    },
]

# S16 (05:05.2): GRAND FINALE — EARTH-SHATTERING DROP + PUNCHY AUDIBLE SLAPS + NATURAL ROAR + ECHOED OUTRO!!
patterns += [
    # Compressed + driven groove slaps so EVERY backbeat slap cuts crisply through the finale!
    slap_pat(S[16], 0.0, '..X.gxX.', repeat=4, gain=-4.5, accent_gain=-1.5, ghost_gain=-10.5,
             pan_pattern=[-0.18, 0.18, 0.0], fx=FX_GROOVE_SLAP),
    agh_pat(S[16], 0.0, 'x...g.x. x..g.x..', repeat=2, gain=-10.5, ghost_gain=-15.5,
            pitches=[0, 2, 0, 3], pan_pattern=[-0.5, 0.5]),
]
melodies += [
    {
        **SCREAM,
        'origin': S[16],
        'start_beat': 0.0,
        'target_rms_db': -15.5,
        'legato': 0.90,
        'fx': FX_LEAD,
        'notes': MELODY_FULL_32 + [[32.0, 1.6, 'D4']],
    },
    # Deep, natural heroic roar staying close to Billy's real voice (D4 / A3 — NO shrill pitch-up!)
    {
        **ROAR,
        'origin': S[16],
        'start_beat': 16.0,
        'target_rms_db': -16.5,
        'legato': 0.95,
        'fx': FX_CHOIR,
        'notes': [
            [0.0, 3.5, 'D4'],
            [8.0, 3.5, 'A3'],
            [16.0, 2.2, 'D4'],
        ],
    },
]
clips += [
    # HUGE booming whip-crack impact right on Grand Finale Beat 0!
    {**SLAP, 'origin': S[16], 'beat': 0.0, 'target_rms_db': -11.5, 'max_peak_db': -1.0, 'fx': FX_IMPACT_SLAP},
    chop(S[16], 7.0, W_BOY_BOSS, rms=-14.5, fx=FX_PUNCH_WORD, pan=-0.4),
    chop(S[16], 15.0, W_YAH, rms=-14.5, fx=FX_PUNCH_WORD, pan=0.4),
    chop(S[16], 23.0, W_MOVE, rms=-14.5, fx=FX_PUNCH_WORD, pan=-0.35),
    chop(S[16], 31.0, W_YES, rms=-14.0, fx=FX_DROP_LINE),
    # Iconic cathedral-echoed finale sign-off ("Welcome to the club, buddy!" + closing slap!)
    phrase(S[16], 32.6, 'welcome-to-the-club', auto_trim=False, trim_in=0.0, trim_out=2.82,
           rms=-15.0, max_peak_db=-1.2, fx=FX_OUTRO),
]

spec = {
    'title': 'Sphere — Mounts of the Dungeon Master (Gachi Version)',
    'song': str(song_path),
    'stem': 'none',
    'bpm': BPM,
    'beat_offset': 0.0,
    'music_db': -4.5,
    'auto_headroom_db': -0.5,
    'bank': {
        'include_stock': True,
        'dirs': [
            str((root / 'samples' / 'zvukipro').resolve()),
            str((root / 'samples' / 'chops').resolve()),
        ],
    },
    'clips': clips,
    'patterns': patterns,
    'buildups': buildups,
    'melodies': melodies,
}

out_json = root / 'work' / 'mounts_1d_gachi.json'
out_json.parent.mkdir(parents=True, exist_ok=True)
out_json.write_text(json.dumps(spec, ensure_ascii=False, indent=2), encoding='utf-8')
print(f'Wrote v5 FX master {out_json}: {len(clips)} clips, {len(patterns)} patterns, {len(buildups)} buildups, {len(melodies)} melodies')
