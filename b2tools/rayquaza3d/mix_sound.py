"""Sound for the Sootopolis preview: Black 2's own effects and cries (recorded in game, work/sfx/index.json) laid
over the scene's music at the preview's frames.

  mix_sound.py <work_dir> [out.wav] [short]   # writes <work>/soot3d.wav and prints the cue sheet (short: the first-arrival cut)

The cue sheet below is what a real build would play: every row is one sound call at one frame (30 fps frames of the
preview). Clips of whole moves are cut to the part used (the move's own sequences up to its hit). The DS has 16
channels; Black 2 gives effects four sample players and one PSG player that share channels 11-15, one sequence
each, so the mixer here refuses more than 5 effect clips at once.
"""
import sys, os, json, wave
import numpy as np
FPS = 29.91305; N = 1314; SR = 44100
MUSIC = ('music_rayquaza_appears.wav', 245, 0.75, 'mus_rayquaza_appears, sequence 2397: GFL_SndBGMPlay(2397, 0xFFFF)')
MUSIC_AGAIN = 1066                         # the song is 26.3 s and does not loop: it is started a second time after the roar
DUCK = (950, 1004, 0.4)                    # the still beat before the roar: the music drops to 40 %
RAIN = ('scene_downpour_fld84.wav', 0.30, 'SEQ_SE_FLD_84 (1763), looping', [(10, 94), (160, 243), (470, 722), (816, 928)])
# (frame, clip, gain, offset s, length s or None, what happens, sound IDs)
CUES = [
    (16,   'cry_kyogre.wav',            0.9, 0, None, 'Kyogre surfaces', 'cry 382: PokeVoice_Play(382, ...)'),
    (18,   'move_dive_1_under.wav',     0.7, 0, None, 'the splash', 'SEQ_SE_FLD_83 (1762), Dive'),
    (24,   'scene_thunder_fld32.wav',   0.8, 0, 2.5,  'lightning', 'SEQ_SE_FLD_32 (1681)'),
    (40,   'move_hydro_pump.wav',       0.9, 1.92, 0.78, "Kyogre's water blast", 'Hydro Pump: SEQ_SE_FLD_129 (1896) + W121_01 (1475)'),
    (64,   'hit_super_effective.wav',   0.9, 0, None, 'the blast hits Groudon', 'SEQ_SE_KOUKA_H (1379)'),
    (94,   'move_sunny_day.wav',        0.8, 0, 1.5,  'the sun comes out', 'Sunny Day: SEQ_SE_W235_01 (1495)'),
    (102,  'cry_groudon.wav',           0.9, 0, None, 'Groudon rears up', 'cry 383'),
    (122,  'move_earthquake.wav',       0.9, 0, 2.48, "Groudon's slam and the ground ring", 'Earthquake: W121_01 (1475) x5, W157_01 (1416), W157_03 (1418)'),
    (130,  'hit_normal.wav',            0.8, 0, None, 'the shock reaches Kyogre', 'SEQ_SE_KOUKA_M (1380)'),
    (150,  'scene_thunder_fld32.wav',   0.6, 0, 2.0,  'lightning', 'SEQ_SE_FLD_32 (1681)'),
    (160,  'move_rain_dance.wav',       0.8, 0, None, 'the rain comes back', 'Rain Dance: SEQ_SE_FLD_31 (1680)'),
    (170,  'move_giga_impact.wav',      0.9, 2.257, None, 'both charge; the hit lands on the clash (frame 206)', 'Giga Impact: W295_02 (1505), W121_01 x4, hit'),
    (206,  'scene_blast_w307exp.wav',   0.8, 0, None, 'the clash', 'SEQ_SE_W307_EXP (1884)'),
    (258,  'move_fly_1_up.wav',         0.8, 0, None, 'Rayquaza takes flight', 'Fly: W216_01 (1489), W239_01 (1497), W019_01 (1538)'),
    (348,  'cry_rayquaza.wav',          0.9, 0, None, 'Rayquaza calls in the clouds', 'cry 384'),
    (348,  'scene_shake_fld126.wav',    0.6, 0, None, '(paired with the cry, as the scripts do)', 'SEQ_SE_FLD_126 (1893)'),
    (558,  'move_dragon_rush.wav',      0.8, 0, 1.78, 'Rayquaza dives into the light', 'Dragon Rush: W017_01 (1438), W121_01'),
    (728,  'scene_rings_w556kaze.wav',  0.7, 0, None, 'the charge: wind', 'SEQ_SE_W556_KAZE (1944)'),
    (776,  'move_dragon_rush.wav',      0.9, 0, 1.0, 'Rayquaza whips past the camera', 'Dragon Rush: W017_01 (1438)'),
    (818,  'scene_mugshot_toujou_large.wav', 0.9, 0, None, 'Rayquaza arrives between them', 'SEQ_SE_TOUJOU_LARGE (1398)'),
    (1010, 'cry_rayquaza.wav',          1.0, 0, None, 'the roar', 'cry 384'),
    (1010, 'scene_shake_fld126.wav',    0.8, 0, None, '(paired with the cry)', 'SEQ_SE_FLD_126 (1893)'),
    (1020, 'scene_rings_w556kaze.wav',  0.8, 0, None, 'first roar ring', 'SEQ_SE_W556_KAZE (1944)'),
    (1036, 'hit_normal.wav',            0.5, 0, None, 'Groudon and Kyogre flinch', 'SEQ_SE_KOUKA_M (1380)'),
    (1052, 'scene_rings_w556kaze.wav',  0.6, 0, 1.2, 'second roar ring', 'SEQ_SE_W556_KAZE (1944)'),
    (1090, 'scene_whirlpool_w250.wav',  0.5, 0, None, 'Kyogre turns away', 'SEQ_SE_W250_UZUSHIO (1819)'),
    (1118, 'move_dive_1_under.wav',     0.9, 0, None, 'Kyogre dives', 'SEQ_SE_FLD_83 (1762), Dive'),
]
CUES += [(738 + 12 * i, 'scene_blast_w307exp.wav', 0.4, 0, 0.5, 'the charge: bursts (the 2D scene plays 13 of these)', 'SEQ_SE_W307_EXP (1884)') for i in range(3)]
CUES += [(1109 + 28 * i, 'move_stomp.wav', 0.85 - 0.1 * i, 0, 0.9, f"Groudon's step {i + 1}", 'Stomp: W023_01 (1703) + W121_01 (1475)') for i in range(7)]
CUES.sort(key=lambda c: c[0])

def load(path):
    w = wave.open(path); assert w.getframerate() == SR and w.getsampwidth() == 2, path
    a = np.frombuffer(w.readframes(w.getnframes()), '<i2').astype(np.float32) / 32768.0
    a = a.reshape(-1, w.getnchannels())
    return np.repeat(a, 2, 1) if a.shape[1] == 1 else a
def fade(a, n=400):
    a = a.copy(); n = min(n, len(a) // 2); r = np.linspace(0, 1, n)[:, None]; a[:n] *= r; a[-n:] *= r[::-1]; return a
def put(mix, a, at, gain):
    at = int(at); a = a[:max(0, len(mix) - at)]; mix[at:at + len(a)] += a * gain

if __name__ == '__main__':
    work = sys.argv[1]; out = sys.argv[2] if len(sys.argv) > 2 else work + '/soot3d.wav'; sfx = work + '/sfx/'
    if len(sys.argv) > 3 and sys.argv[3] == 'short':          # the short first-arrival scene: the fight's cues up to its cut, no music
        N = 190; MUSIC = ('', 0, 0, ''); CUES = [c for c in CUES if c[0] < 172]; RAIN = RAIN[:3] + ([(10, 94), (160, 182)],)
    total = int(N / FPS * SR); mix = np.zeros((total, 2), np.float32); spans = []
    mp = sfx + MUSIC[0]
    if MUSIC[0] and os.path.exists(mp):
        m = load(mp); start = int(MUSIC[1] / FPS * SR); need = total - start
        m = m[:need]; again = int(MUSIC_AGAIN / FPS * SR) - start; m[again:] = fade(m[:need - again], 30000)
        env = np.ones(need, np.float32)
        a, b = (int(DUCK[k] / FPS * SR) - start for k in (0, 1)); r = SR // 3
        env[a:b] = DUCK[2]; env[a - r:a] = np.linspace(1, DUCK[2], r); env[b:b + r] = np.linspace(DUCK[2], 1, r)
        put(mix, m * env[:, None], start, MUSIC[2])
    else:
        print('no music in this cut' if not MUSIC[0] else 'NO MUSIC FILE: effects only')
    rain = load(sfx + RAIN[0]); rain = rain[2000:-2000]
    for f0, f1 in RAIN[3]:
        n = int((f1 - f0) / FPS * SR); a = np.tile(rain, (n // len(rain) + 1, 1))[:n]
        put(mix, fade(a, 6000), f0 / FPS * SR, RAIN[1])
    for f, clip, gain, off, length, what, ids in CUES:
        a = load(sfx + clip)[int(off * SR):]
        if length: a = a[:int(length * SR)]
        put(mix, fade(a, 300), f / FPS * SR, gain); spans.append((f / FPS, f / FPS + len(a) / SR))
    worst = max(sum(1 for s, e in spans if s <= t < e) for t, _ in spans) + 1      # + the rain loop
    assert worst <= 5, f'{worst} effect clips at once'
    peak = np.abs(mix).max(); mix = np.tanh(mix * 0.9)                         # soft limit instead of clipping
    w = wave.open(out, 'wb'); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((mix * 32767).astype('<i2').tobytes()); w.close()
    print(f'wrote {out}: {total / SR:.1f} s, peak before limiting {peak:.2f}, most effect clips at once {worst}')
    print('| Frame | Time | What happens | Sound |'); print('|---|---|---|---|')
    if MUSIC[0]:
        print(f'| {MUSIC[1]} | {MUSIC[1] / FPS:.1f} s | music starts (the 2D scene starts it at the same shot) | {MUSIC[3]} |')
        print(f'| {MUSIC_AGAIN} | {MUSIC_AGAIN / FPS:.1f} s | music started again (it is 26.3 s long and does not loop), faded out with the picture | the same call |')
        print(f'| {DUCK[0]}-{DUCK[1]} | {DUCK[0] / FPS:.1f}-{DUCK[1] / FPS:.1f} s | music volume down to 40 % for the still beat | BGM volume |')
    for f0, f1 in RAIN[3]: print(f'| {f0}-{f1} | {f0 / FPS:.1f}-{f1 / FPS:.1f} s | rain | {RAIN[2]} |')
    for f, clip, gain, off, length, what, ids in CUES: print(f'| {f} | {f / FPS:.1f} s | {what} | {ids} |')
