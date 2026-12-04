"""3D preview of Emerald's Sootopolis scene (pokeemerald src/rayquaza_scene.c), DS-style.

  Blender --background --python scene_soot.py -- <work_dir> mattes            # far-town backdrops, one per camera
  python3 matte_quant.py <work_dir>                                           # -> 256-colour 256x256 textures
  Blender --background --python scene_soot.py -- <work_dir> render [f0,f1,..] # frames -> <work>/frames/soot_####.png
  Blender --background --python scene_soot.py -- <work_dir> short             # Emerald's short first-arrival scene -> short_####.png

Same five shots, order and lengths as Emerald's scene, as recorded from the 2D port (every 2nd frame of the
59.83 fps capture = one frame here): duo fight, Rayquaza takes flight, descends, charges, chases them away.
Writes <work>/frames/soot_log.json: per frame the shot, the screen brightness (DS master brightness, -16..16) and
the polygons drawn per model (effects included), and the letterbox bar height.

Layers that a real build would make 2D (BG layers of the main screen, composited by the DS around the 3D layer):
the far-town backdrop and sky behind, the rain and the cloud wisps in front, the letterbox bars. Here they are
camera-facing quads (and still counted as 2 polygons each), drawn the way the DS would composite them: colour-0
texels transparent, one blend factor in 16ths for the whole layer.
"""
import sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy, dsr, soot, serpent

SHOTS = [('duo_fight', 10, 230), ('takes_flight', 253, 207), ('descends', 470, 248), ('charges', 728, 78),
         ('chases_away', 816, 468)]
TOTAL = 1314
# Emerald's short scene (RAY_ANIM_DUO_FIGHT_PRE, the first arrival in Sootopolis: 328 GBA frames of the two facing each
# other in the storm, then a fade): the first 172 frames of the same fight, cut on the lightning after Groudon's slam.
SHORT_SHOTS = [('duo_fight', 10, 172)]; SHORT_TOTAL = 190
WATER_Y = -11.0
BAR = 16                                                # letterbox: a 256x160 picture between two black bars
SKY = np.array([0.0, 3000.0, 0.0])                      # a stage away from the town for the two sky shots
CX = 392.0                                              # the fight's centre line: west shore | lake
G_POS = np.array([296.0, -3.0, 778.0]); K_POS = np.array([484.0, WATER_Y + 5.0, 792.0])
WALK_SIGN = 1.0                                         # which way Groudon's leg bones swing about their y axis
ARM_TUCK = ((0, 0, 1.0), (0, 0, 0.3))                   # Rayquaza's upper arm / forearm angles when swept back (both sides alike)
K_FLOAT = 7.0                                           # Kyogre's waist is held at most this far above the water
G_YAW = math.pi / 2 - 0.35; K_YAW = -math.pi / 2 + 0.35; G_SCALE = 2.0; K_SCALE = 1.45
CAMS = {'duo_fight': ((CX - 6, 36, 1040), (CX - 6, 30, 780), 58.0),            # wide: both
        'duo_k': ((341, 14, 905), (484, 6, 792), 42.0),                # closer on Kyogre
        'duo_g': ((425, 4, 900), (300, 50, 778), 46.0),                # low angle on Groudon
        'hero': ((330, -7, 985), (408, 60, 815), 46.0),             # low angle on Rayquaza: sky only behind it
        'descends': ((CX, 0, 1060), (CX, 300, 640), 60.0),
        'chases_away': ((CX, 38, 1075), (CX, 70, 780), 48.0),
        'takes_flight': (SKY + (0, -40, 190), SKY + (0, 10, -150), 44.0),
        'charges': (SKY + (0, 0, 150), SKY + (-62, 8, 0), 40.0)}     # turned a little left: a three-quarter view of the charge
MATTES = ('duo_fight', 'duo_k', 'duo_g', 'descends', 'chases_away')
# lake + shore kept as polygons (minus the trees that would stand inside Groudon)
NEAR = lambda c, cell, n: (c[:, 2] > 620) & (c[:, 0] > 120) & (c[:, 0] < 820) & ~(np.char.startswith(n, 'ki') & (c[:, 0] > 120) & (c[:, 0] < 378) & (c[:, 2] > 700) & (c[:, 2] < 880))
RAIN = dict(lights=[((-0.3, -1, -0.5), (0.42, 0.46, 0.60))], ambient=(0.26, 0.28, 0.36))
SUN = dict(lights=[((-0.5, -1, -0.3), (0.95, 0.80, 0.55))], ambient=(0.50, 0.42, 0.34))
DAY = dict(lights=[((-0.3, -1, -0.5), (0.75, 0.75, 0.72))], ambient=(0.42, 0.42, 0.42))

def ease(x): x = min(max(x, 0.0), 1.0); return x * x * (3 - 2 * x)
def lerp(a, b, x): return np.asarray(a, float) * (1 - x) + np.asarray(b, float) * x
def pulse(t, t0, dur): return math.sin(math.pi * min(max((t - t0) / dur, 0), 1)) ** 2
def decay(t, t0, dur): return 0.0 if t < t0 else max(0.0, 1 - (t - t0) / dur) ** 2
def mix_light(a, b, x):
    return dict(lights=[(tuple(lerp(a['lights'][0][0], b['lights'][0][0], x)), tuple(lerp(a['lights'][0][1], b['lights'][0][1], x)))],
                ambient=tuple(lerp(a['ambient'], b['ambient'], x)))
def recoil(t, t0, back=10, settle=26):
    """Hit reaction offset 0..1: snap back fast, overshoot a little on the way home, settle."""
    if t < t0: return 0.0
    x = t - t0
    if x < back: return math.sin(math.pi / 2 * x / back)
    y = (x - back) / settle
    return max(0.0, 1 - y) * math.cos(y * math.pi * 1.5) if y < 1 else 0.0
def lunge(t, t0, wind=10, strike=6, hold=6, back=16):
    """Attack travel -0.25..1: wind up backwards (anticipation), strike, hold, return (follow-through)."""
    x = t - t0
    if x < 0: return 0.0
    if x < wind: return -0.25 * math.sin(math.pi / 2 * x / wind)
    x -= wind
    if x < strike: return -0.25 + 1.25 * ease(x / strike)
    x -= strike
    if x < hold: return 1.0
    x -= hold
    return 1.0 - ease(x / back) if x < back else 0.0

def cam_basis(cam):
    eye, tgt = np.array(cam[0], float), np.array(cam[1], float)
    f = tgt - eye; f /= np.linalg.norm(f); r = np.cross(f, (0, 1, 0)); r /= np.linalg.norm(r); return eye, f, r, np.cross(r, f)

def cam_quad(cam, depth, rect=(-1, -1, 1, 1), grow=1.0):
    """Corners (bl, br, tr, tl) of a camera-facing rectangle at a depth; rect in screen units (-1..1)."""
    eye, f, r, u = cam_basis(cam)
    hh = math.tan(math.radians(cam[2]) / 2) * depth * grow; hw = hh * dsr.W / dsr.H
    c = eye + f * depth; x0, y0, x1, y1 = rect
    return np.array([c + r * hw * x0 + u * hh * y0, c + r * hw * x1 + u * hh * y0, c + r * hw * x1 + u * hh * y1, c + r * hw * x0 + u * hh * y1])

def quad(name, corners, mat, uv=((0, 0), (1, 0), (1, 1), (0, 1)), cull=False):
    uv = np.array(uv, float)
    return dsr.Mesh(name, corners, [[0, 1, 2], [0, 2, 3]], [uv[[0, 1, 2]], uv[[0, 2, 3]]], [0, 0], [mat], cull=cull)

class Billboards:
    """n camera-facing quads in one model (spray, dust): 2 polygons each while shown, none while unused."""
    def __init__(self, name, mat, n):
        uv = np.array([(0, 0), (1, 0), (1, 1), (0, 1)], float); tris = []; tuv = []
        for i in range(n):
            tris += [[4 * i, 4 * i + 1, 4 * i + 2], [4 * i, 4 * i + 2, 4 * i + 3]]; tuv += [uv[[0, 1, 2]], uv[[0, 2, 3]]]
        self.n = n; self.mesh = dsr.Mesh(name, np.zeros((4 * n, 3)), tris, tuv, [0] * (2 * n), [mat], cull=True)
    def set(self, cam, items, tint=(1, 1, 1)):
        eye, f, r, u = cam_basis(cam); p = np.zeros((4 * self.n, 3)); items = items[:self.n]
        for i, (c, s) in enumerate(items):
            c = np.asarray(c, float); p[4 * i:4 * i + 4] = [c - r * s - u * s, c + r * s - u * s, c + r * s + u * s, c - r * s + u * s]
        self.mesh.show(bool(items)); self.mesh.move(p); self.mesh.colour(np.array([*tint, 1.0]))

def burst(seed, t, t0, origin, n, speed, up, life, grav=0.35, size=(5, 11)):
    """Particles of one burst alive at frame t: [(position, half size)]."""
    age = t - t0
    if age < 0 or age >= life: return []
    rng = np.random.default_rng(seed); out = []
    for _ in range(n):
        v = rng.normal(0, 1, 3) * speed; v[1] = abs(v[1]) * 0.6 + up * rng.uniform(0.6, 1.2); l = life * rng.uniform(0.6, 1.0); s0 = rng.uniform(*size)
        if age < l:
            out.append((np.asarray(origin, float) + v * age + np.array([0, -0.5 * grav * age * age, 0]), s0 * (0.6 + 0.8 * age / l)))
    return out

class Scene:
    def __init__(self, work):
        self.work = work; ds = work + '/ds'
        self.near = soot.load(work, keep=NEAR, name='soot_near')
        self.mats = {}; self.act = {}
        for n, l in (('groudon', 'hero'), ('groudon', 'mid'), ('kyogre', 'mid'), ('groudon', 'wide'), ('kyogre', 'wide'),
                     ('rayquaza', 'full'), ('rayquaza', 'mid')):
            a = dsr.Actor(n, l, work, self.mats.get(n)); self.mats[n] = list(a.mesh.me.materials); self.act[n, l] = a
        self.cloud = dsr.material('cloud', ds + '/fx_cloud.png'); self.plain = dsr.material('plain'); self.fx = {}; self.base = {}
        rain = dsr.material('rain', ds + '/fx_rain.png', 'CLIP')
        for cam_name, cam in CAMS.items():
            self.fx[cam_name, 'sky'] = quad(f'sky_{cam_name}', cam_quad(cam, 2600, grow=1.06), self.cloud, uv=((0, 0), (2, 0), (2, 1.5), (0, 1.5)))
            mp = f'{ds}/matte_{cam_name}.png'
            if cam_name in MATTES and os.path.exists(mp):
                self.fx[cam_name, 'matte'] = quad(f'matte_{cam_name}', cam_quad(cam, 2500), dsr.material(f'matte_{cam_name}', mp, 'CLIP', clamp=True),
                                                  uv=((0, 0.25), (1, 0.25), (1, 1), (0, 1)))
            if cam_name in MATTES:
                self.fx[cam_name, 'rain'] = quad(f'rain_{cam_name}', cam_quad(cam, 12, grow=1.06), rain, uv=((0, 0), (2, 0), (2, 1.5), (0, 1.5)))
        for k, m in self.fx.items(): self.base[k] = m.pos.copy()
        self.streak = quad('streaks', cam_quad(CAMS['charges'], 2000, grow=1.7), dsr.material('streak', ds + '/fx_streak.png'), uv=((0, 0), (3, 0), (3, 3), (0, 3)))
        glow = dsr.material('glow', ds + '/fx_glow.png', 'BLEND'); flat = dsr.material('shaft', ds + '/fx_shaft.png', 'BLEND', cull=False, clamp=True)
        self.shaft_flat = quad('shaft_flat', np.zeros((4, 3)), dsr.material('shaft_flat', None, 'BLEND', cull=False))
        self.hole = quad('hole', np.zeros((4, 3)), glow); self.shaft = quad('shaft', np.zeros((4, 3)), flat)
        ring = dsr.material('ring', ds + '/fx_ring.png', 'BLEND', clamp=True)
        self.rings = [quad(f'ring{i}', np.zeros((4, 3)), ring) for i in range(2)]
        self.spray = Billboards('spray', dsr.material('spray', ds + '/fx_spray.png', 'CLIP', clamp=True), 14)
        self.dust = Billboards('dust', dsr.material('dust', ds + '/fx_dust.png', 'CLIP', clamp=True), 12)
        self.motes = Billboards('motes', dsr.material('mote', ds + '/fx_mote.png', 'CLIP', clamp=True), 10)
        self.rock = Billboards('rock', dsr.material('rock', ds + '/fx_rock.png', 'CLIP', clamp=True), 8)
        self.foam = quad('foam', np.zeros((4, 3)), dsr.material('foam', ds + '/fx_foam.png', 'CLIP', clamp=True))
        cfg = dsr.material('cloudfg', ds + '/fx_cloudfg.png', 'BLEND')
        self.cloud_band = quad('cloud_band', np.zeros((4, 3)), cfg, uv=((0, 0), (2, 0), (2, 1.05), (0, 1.05)))
        self.cloud_full = quad('cloud_full', np.zeros((4, 3)), cfg, uv=((0, 0), (2, 0), (2, 3), (0, 3)))
        self.beam = quad('water_blast', np.zeros((4, 3)), dsr.material('water', ds + '/fx_water.png', 'CLIP'), uv=((0, 0), (3, 0), (3, 1), (0, 1)))

    def float_kyogre(self, k, pos, yaw, pitch, roll, motion, t, cap, L, tint=(1, 1, 1)):
        """Pose Kyogre so that it sits in the water: ORAS's Kyogre hovers above its origin, so the placement is
        lowered until its waist is at most `cap` above the surface. Returns the placement and the waist position."""
        M = dsr.srt_matrix(pos, yaw, pitch, roll, K_SCALE); loop = motion == 'b1'
        k.pose(M, motion, t, loop=loop, **L); w = k.world[k.sk.index['Waist']][:3, 3]
        dy = min(0.0, WATER_Y + cap - w[1])
        if dy < 0:
            M[1, 3] += dy; k.pose(M, motion, t, loop=loop, tint=tint, **L); w = w + (0, dy, 0)
        return M, w

    def foam_at(self, c, w, tint, t):
        """The foam ring on the water around a body at c (half width w)."""
        w = w * (1 + 0.06 * math.sin(t * 0.5)); d = w * 0.55; c = np.array([c[0], WATER_Y + 1.0, c[2]])
        self.foam.show(True); self.foam.move(np.array([c + (-w, 0, d), c + (w, 0, d), c + (w, 0, -d), c + (-w, 0, -d)])); self.foam.colour(np.array([*tint, 1.0]))

    def hide_all(self):
        for m in dsr.Mesh.all: m.show(False)

    def view(self, cam_name, tint, sky_tint, scroll=(0, 0), shake=(0, 0), rain=None, sky_mat=None, cam=None, cloud=None):
        """Camera + its backdrop: sky quad, far-town matte, near terrain, rain layer. shake: camera offset (x, y).
        cam: a moved camera in place of CAMS[cam_name] (only for cameras without a town backdrop).
        cloud: ('band' | 'full', blend 0..1, du, dv, colour): the cloud layer in front of the 3D picture."""
        moved = cam is not None; cam = cam or CAMS[cam_name]; eye, f, r, u = cam_basis(cam); off = r * shake[0] + u * shake[1]
        if cloud and cloud[1] > 0.03:
            q = self.cloud_band if cloud[0] == 'band' else self.cloud_full; q.show(True)
            q.move(cam_quad(cam, 10, (-1, 0.3, 1, 1) if cloud[0] == 'band' else (-1, -1, 1, 1), grow=1.06) + off); q.scroll(cloud[2], cloud[3])
            q.colour(np.array([*cloud[4], round(cloud[1] * 16) / 16.0]))
        dsr.camera(np.array(cam[0]) + off, np.array(cam[1]) + off, cam[2])
        self.near.show(cam_name in MATTES); self.near.colour(self.near.base * np.array(tint))
        for part in ('sky', 'matte', 'rain'):
            if (cam_name, part) not in self.fx: continue
            m = self.fx[cam_name, part]
            if part == 'rain':
                m.show(rain is not None)
                if rain is not None: m.scroll(rain * 0.045, rain * 0.16)
            else:
                m.show(True); m.colour(np.array([*(sky_tint if part == 'sky' else tint), 1.0]))
                if part == 'sky': m.scroll(*scroll); m.me.materials[0] = sky_mat or self.cloud
            m.move((cam_quad(cam, 2600, grow=1.06) if moved and part == 'sky' else self.base[cam_name, part]) + off)
        return cam

    # ---- shot 1: the fight. Three exchanges; the weather follows whoever has the upper hand ----
    def duo_fight(self, t, n):
        k = self.act['kyogre', 'mid']; k.show(True)
        # beats (frames): Kyogre surfaces 0-28 | Kyogre's water blast: wind-up 30, fires 50-66, hits 54 | sun 84 |
        # Groudon rears 92, slams 112, shockwave reaches Kyogre 120 | rain 150 | both charge 160, clash 196
        cut = 'duo_k' if 30 <= t < 50 else 'duo_g' if 90 <= t < 112 else 'duo_fight'
        sun = ease((t - 84) / 6) - ease((t - 150) / 6)
        if 186 <= t < 200: sun = 0.5 + 0.5 * math.sin((t - 186) * 1.6)            # the weathers fight just before the clash
        hits = (54, 112, 120, 196)
        sh = sum(decay(t, h, 10 if h != 196 else 16) for h in hits)
        shake = (3.0 * sh * math.sin(t * 2.9), 2.2 * sh * math.cos(t * 3.7))
        tint = lerp((0.62, 0.66, 0.82), (1.0, 0.93, 0.78), sun); sky = lerp((0.5, 0.52, 0.62), (1.0, 0.86, 0.62), sun)
        cam = self.view(cut, tint, sky, (t * 0.004, 0), shake, rain=t if sun < 0.5 else None,
                        cloud=('band', 0.75 * (1 - sun), t * 0.006, 0, lerp((0.42, 0.44, 0.55), (1, 0.9, 0.7), sun)))
        L = mix_light(RAIN, SUN, sun)
        g = self.act['groudon', 'hero' if cut == 'duo_g' else 'mid']; g.show(True)      # the 1,500 model only in its close-up
        # Groudon
        gh = recoil(t, 54, 6, 24); gl = lunge(t, 166, 14, 8, 8, 18)
        gp = G_POS + np.array([-16 * gh + 46 * gl, 0, 0])
        if t < 54: gm, gt = 'b1', t
        elif t < 74: gm, gt = 'b17', t - 54
        elif t < 92: gm, gt = 'b1', t
        elif t < 160: gm, gt = 'b13', min((t - 92) * 1.15, 79.9)           # rears up, slams down, roars
        elif t < 196: gm, gt = 118, 22 + (t - 160) * 1.05                      # field roar: rears, arms spread, for the charge
        elif t < 216: gm, gt = 'b17', t - 196
        else: gm, gt = 'b1', t
        g.pose(dsr.srt_matrix(gp, G_YAW, -0.10 * gl + 0.10 * gh, 0, G_SCALE), gm, gt, loop=(gm == 'b1'), lock_root=True, **L)
        # Kyogre
        rise = ease(t / 22) + 0.18 * math.sin(math.pi * min(max((t - 14) / 20, 0), 1))
        kh = recoil(t, 120, 7, 26); kl = lunge(t, 164, 16, 8, 8, 18); kh2 = recoil(t, 196, 6, 24)
        kp = K_POS + np.array([20 * kh + 14 * kh2 - 52 * kl, -62 * (1 - rise), 0])
        cap = K_FLOAT + 26 * pulse(t, 172, 26)                                  # it only leaves the water in its leap at Groudon
        if t < 28: km, kt = 'b7', t * 30 / 28.0
        elif t < 30: km, kt = 'b1', t
        elif t < 84: km, kt = 'b13', min((t - 30) * 1.5, 79.9)             # mouth wide, fins spread: the blast
        elif t < 120: km, kt = 'b1', t
        elif t < 150: km, kt = 'b17', t - 120
        elif t < 160: km, kt = 'b1', t
        elif t < 196: km, kt = 'b10', (t - 160) * 1.6                         # rears up out of the water and comes down
        elif t < 226: km, kt = 'b17', t - 196
        else: km, kt = 'b1', t
        _, kw = self.float_kyogre(k, kp, K_YAW, -0.12 * kh - 0.15 * max(kl, 0), 0.10 * kh, km, kt, cap, L)
        if rise > 0.45 and kw[1] < WATER_Y + K_FLOAT + 8: self.foam_at(kw, 52 + 14 * (kh + kh2), tint, t)
        # effects: water spray where water is hit, dust puffs and rock chunks where Groudon hits the ground
        wl = np.array([kw[0], WATER_Y + 2, kw[2] + 14])                         # Kyogre's waterline, camera side
        mid = np.array([(gp[0] + kw[0]) / 2 + 10, 14, 800])
        spray = burst(1, t, 8, K_POS + (0, -4, 14), 9, 2.2, 5.0, 22) + burst(2, t, 54, gp + (38, 50, 10), 8, 2.6, 2.5, 16) \
            + burst(3, t, 120, wl, 12, 2.8, 6.0, 24) + burst(8, t, 186, wl + (-20, 0, 0), 6, 2.0, 5.0, 16) + burst(4, t, 196, mid, 12, 3.2, 5.0, 26)
        slam = G_POS + (58, 4, 26)
        dust = burst(5, t, 112, slam, 7, 1.5, 1.2, 26, grav=0.05, size=(9, 15)) + burst(7, t, 196, mid + (-14, -10, 0), 4, 1.6, 1.4, 22, grav=0.05, size=(8, 13))
        rock = burst(6, t, 112, slam, 8, 2.6, 5.5, 24, grav=0.6, size=(2.2, 4.5))
        self.spray.set(cam, spray, tint); self.dust.set(cam, dust, tint); self.rock.set(cam, rock, tint)
        if 50 <= t < 68:                                                        # the water blast: mouth -> Groudon's chest
            a = k.world[k.sk.index['loc_mouth']][:3, 3]; b = gp + np.array([30, 52, 6]); x = ease((t - 50) / 4)
            b = lerp(a, b, x); eye, f, r, u = cam_basis(cam); side = np.cross(b - a, f); side = side / max(np.linalg.norm(side), 1e-6) * (9 + 2 * math.sin(t * 2))
            self.beam.show(True); self.beam.move(np.array([a - side, b - side * 1.6, b + side * 1.6, a + side])); self.beam.scroll(-t * 0.35, 0); self.beam.colour(np.array([*tint, 1.0]))
        if 112 <= t < 126:                                                      # the shockwave along the ground and water
            c = G_POS + (45, 1.5, 12); w = 20 + 16 * (t - 112); q = self.rings[0]; q.show(True)
            q.move(np.array([c + (-w, 0, w * 0.6), c + (w, 0, w * 0.6), c + (w, 0, -w * 0.6), c + (-w, 0, -w * 0.6)])); q.colour(np.array([1.0, 0.72, 0.4, 1.0]))
        flash = max(pulse(t, 14, 6) * 0.8, decay(t, 54, 5) * 0.6, decay(t, 112, 5) * 0.5, decay(t, 120, 5) * 0.6, decay(t, 195, 12) * 1.25, pulse(t, 140, 6) * 0.7)
        return 14 * min(flash, 1.14)

    # ---- Rayquaza's flight: a head-led path, the body following (serpent.py) ----
    def fly(self, actor, path, s_head, belly, scale, t, lights, tint=(1, 1, 1), jaw=0.0, tuck=0.0):
        sk = actor.sk; ex = {'Jaw': (0, -jaw, 0)}                                     # arms and jaw from ORAS's own flight pose
        if tuck:                                                                      # arms swept back along the body for the dive
            for side in 'LR':
                ex[side + 'Arm'] = tuple(np.array(ARM_TUCK[0]) * tuck); ex[side + 'ForeArm'] = tuple(np.array(ARM_TUCK[1]) * tuck)
        srt = sk.pose(actor.motions[118], 62, ex, loop=False)
        actor.show(True)
        actor.pose(np.eye(4), lambda s: serpent.world(s, path, s_head, belly, scale, srt), tint=tint, **lights)

    def takes_flight(self, t, n):
        lit = ease((t - 60) / 70)
        sky = lerp((0.25, 0.25, 0.3), (0.85, 0.86, 0.92), lit)                 # wisps in front rush past faster than the sky behind
        cam = self.view('takes_flight', (1, 1, 1), sky, (0, t * 0.03 + 0.00012 * t * t),
                        cloud=('full', 0.5, 0.1 * math.sin(t / 40.0), t * 0.07 + 0.0003 * t * t, lerp(sky, (1, 1, 1), 0.35)))
        dsr.clear_colour((0.05, 0.05, 0.07))
        u = np.linspace(0, 1, 240)[:, None]                      # an S-curve climb, well inside the frame
        pts = SKY + np.concatenate([85 * np.sin(u * 2 * np.pi * 1.5 + 0.4) * (1 - 0.3 * u), -260 + 640 * u,
                                    -100 + 45 * np.cos(u * 2 * np.pi * 1.5 + 0.4)], 1)
        path = serpent.Path(pts)
        s = path.length * (0.06 + 0.84 * (t / n) ** 1.2)                  # eases into the climb, tail still passing at the cut
        self.fly(self.act['rayquaza', 'full'], path, s, (0, 0, 1), 1.0, t, DAY, tint=lerp((0.15, 0.2, 0.17), (1, 1, 1), lit), jaw=0.5 * pulse(t, 95, 60))
        return 0

    def shaft_at(self, cam, top, foot, w0, w1, alpha, t, motes=True):
        """The light shaft: one quad with a soft-edged texture, plus motes drifting up in it (sprites on a DS)."""
        self.shaft.show(True); self.shaft.move(np.array([foot + (-w1, 0, 0), foot + (w1, 0, 0), top + (w0, 0, 0), top + (-w0, 0, 0)]))
        self.shaft.colour(np.array([1.0, 1.0, 1.0, round(alpha * 31) / 31.0]))
        if motes:
            rng = np.random.default_rng(77); items = []
            for _ in range(10):
                x, ph, sp, sz = rng.uniform(-0.6, 0.6), rng.random(), rng.uniform(0.004, 0.009), rng.uniform(2.5, 5)
                u = (ph + t * sp) % 1.0; p = lerp(foot, top, 0.05 + 0.5 * u) + (x * lerp(w1, w0, u) + 6 * math.sin(t * 0.07 + ph * 9), 0, 4)
                items.append((p, sz * math.sin(math.pi * u)))
            self.motes.set(cam, items, (1, 1, 1))

    def descends(self, t, n):
        # (kept as the user approved it: a plain translucent shaft and a gentle S-curve glide into the light)
        cam = self.view('descends', (0.62, 0.66, 0.82), (0.5, 0.52, 0.62), (t * 0.006, t * 0.004), rain=t,
                        cloud=('band', 0.75 * (1 - ease((t - 12) / 60)), t * 0.006, 0, (0.42, 0.44, 0.55)))       # the clouds thin as the light breaks through
        dsr.clear_colour((0.1, 0.1, 0.14))
        top = np.array([CX, 900.0, 520.0]); foot = np.array([CX, WATER_Y, 790.0])
        o = ease((t - 12) / 50)
        if o > 0:
            w = 210 * o; self.hole.show(True)
            self.hole.move(np.array([top + (-w, 0, -w), top + (w, 0, -w), top + (w, 0, w), top + (-w, 0, w)])); self.hole.colour(np.array([1, 1, 1, 1.0]))
        d = ease((t - 45) / 45)
        if d > 0:
            end = lerp(top, foot, d); w0, w1 = 120, 120 + 150 * d; self.shaft_flat.show(True)
            self.shaft_flat.move(np.array([end + (-w1, 0, 0), end + (w1, 0, 0), top + (w0, 0, 0), top + (-w0, 0, 0)])); self.shaft_flat.colour(np.array([0.82, 1.0, 0.9, 12 / 31]))
        if t >= 88:
            u = np.linspace(0, 1, 260)[:, None]
            a = top + (0, 60, 0); b = np.array([CX, 135.0, 850.0])
            pts = a * (1 - u) + b * u + np.concatenate([105 * np.sin(u * 2 * np.pi * 1.4) * (0.25 + 0.75 * u), 0 * u, 40 * np.sin(u * 2 * np.pi * 1.4 + 1.2) * u], 1)
            pull = np.array([45.0, 25.0, 50.0]) * np.clip((u - 0.8) / 0.2, 0, 1) ** 2      # ease out of the dive: level off toward the camera
            path = serpent.Path(pts + pull); x = (t - 88) / (n - 88.0)
            s = path.length * (0.02 + 0.93 * ease(x))
            self.fly(self.act['rayquaza', 'mid'], path, s, (0, 0, -1), 2.0, t, mix_light(RAIN, DAY, 0.85), jaw=0.3)
        return 0

    def charges(self, t, n):
        # Emerald's beat: Rayquaza charging over diagonal speed stripes. Seen from three quarters: it comes out of
        # the distance on an S-curve, head low and thrust forward, arms tucked, a short snarl at the end, and whips
        # past close to the camera into the cut.
        x = t / (n - 1.0); sh = ease((t - 58) / 10.0)
        cam = self.view('charges', (1, 1, 1), (1, 1, 1), shake=(2.5 * sh * math.sin(t * 2.9), 2.0 * sh * math.cos(t * 3.7)))
        self.fx['charges', 'sky'].show(False); dsr.clear_colour((0.3, 0.55, 1.0))
        corners = cam_quad(cam, 2000, grow=1.7); c = corners.mean(0); a = 0.62
        rot = np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1]])
        self.streak.show(True); self.streak.move((corners - c) @ rot.T + c); self.streak.scroll(-t * 0.03, t * 0.34)
        u = np.linspace(-0.5, 1.25, 300)[:, None]                                   # the path runs on before and after the part flown
        p0 = SKY + (-230, 70, -210); p1 = SKY + (84, -26, 175)                      # far up left -> past the camera's right shoulder
        d = (p1 - p0) / np.linalg.norm(p1 - p0); side = np.cross(d, (0, 1, 0)); side /= np.linalg.norm(side); up = np.cross(side, d)
        damp = np.clip(1.05 - u, 0, 1.2)                                            # the S flattens as it straightens up for the pass
        pts = p0 * (1 - u) + p1 * u + side * 48 * np.sin(u * 2 * np.pi * 1.25 - t * 0.10) * damp + up * 22 * np.sin(u * 2 * np.pi * 1.25 + 1.3 - t * 0.10) * damp
        path = serpent.Path(pts); L0 = path.length / 1.75                           # length of the u = 0..1 part
        s = L0 * (0.5 + 0.20 + 1.02 * x ** 1.5)                                     # a surge: slow far away, fastest at the pass
        snarl = pulse(t, 50, 16)                                                    # the mouth only opens a little, and only here
        self.fly(self.act['rayquaza', 'full'], path, s, (0, -1, 0), 1.0, t, DAY, jaw=0.04 + 0.22 * snarl, tuck=1.0)
        return 0

    # Groudon's exit, as in Emerald (SpriteCB_ChasesAway_GroudonLeave): it backs away off screen a step at a time.
    # The overworld rig has no walk motion (only its pose and its roar), so the steps are hand keys on the leg, hip,
    # spine and tail bones over ORAS's standing pose: lift, swing back, plant with the body dropping onto the foot.
    STEP0, STEP_LEN, STEPS, STRIDE = 276, 28, 7, 30.0
    def groudon_walk(self, t):
        """-> (distance backed away, height offset, extra bone angles, [(frame of footfall, distance at it, side)])."""
        ex = {}; dist = 0.0; bob = 0.0; falls = []
        for i in range(self.STEPS):
            x = (t - self.STEP0 - i * self.STEP_LEN) / self.STEP_LEN; side = 'L' if i % 2 == 0 else 'R'
            plant = self.STEP0 + i * self.STEP_LEN + 0.6 * self.STEP_LEN
            falls.append((plant, (i + 1) * self.STRIDE, side))
            if x <= 0: continue
            dist += self.STRIDE * ease((min(x, 0.75) - 0.15) / 0.6)             # the weight goes over while the foot is in the air
            if x < 1:
                lift = math.sin(math.pi * min(x / 0.6, 1.0))                     # 0 at lift-off and at the plant
                ex[side + 'Thigh'] = (0, WALK_SIGN * 0.55 * lift, 0); ex[side + 'Leg'] = (0, -WALK_SIGN * 0.7 * lift, 0)
                ex[side + 'Foot'] = (0, WALK_SIGN * 0.25 * lift, 0)
                roll = (1 if side == 'L' else -1) * 0.09 * math.sin(math.pi * min(x / 0.75, 1.0))
                ex['Hips'] = (roll, 0, 0); ex['Spine1'] = (-0.6 * roll, 0.05 * lift, 0); ex['Tail1'] = (1.5 * roll, 0, 0); ex['Tail2'] = (1.2 * roll, 0, 0)
                bob += 2.5 * lift
            bob -= 4.0 * decay(t, plant, 9)                                      # drops onto the planted foot, then recovers
        return dist, bob, ex, falls

    def chases_away(self, t, n):
        clear = ease((t - 204) / 110)                                            # the roar clears the sky
        hero = 140 <= t < 214                                                    # the low-angle shot: a still beat, then the roar
        falls = self.groudon_walk(t)[3]
        sh = decay(t, 204, 30) + 0.45 * sum(decay(t, f, 7) for f, _, _ in falls)
        shake = (2.4 * sh * math.sin(t * 2.9), 1.8 * sh * math.cos(t * 3.7))
        storm = t < 214; tint = lerp((0.7, 0.74, 0.86), (1, 1, 1), clear)       # storm clouds up to the cut back from the roar
        sky = (0.60, 0.62, 0.74) if storm else lerp((0.45, 0.50, 0.80), (0.36, 0.45, 0.92), clear)
        if hero:
            c = CAMS['hero']; x = ease((t - 140) / 74.0) * 0.24                  # a slow push in; tilts up with the roar
            cam = self.view('hero', tint, sky, (t * 0.004, t * 0.002), shake=shake,
                            cam=(lerp(c[0], c[1], x), np.array(c[1]) + (0, 16 * ease((t - 194) / 14.0), 0), c[2]),
                            cloud=('full', 0.3, t * 0.012, t * 0.003, (0.62, 0.64, 0.74)))      # wisps drifting past on the 2D layer
        else:
            cam = self.view('chases_away', tint, sky, (t * 0.004, t * 0.002), shake=shake, sky_mat=None if storm else self.plain, rain=t if t < 112 else None)
        dsr.clear_colour((0.8, 0.85, 1.0))
        L = mix_light(RAIN, DAY, 0.45 + 0.55 * clear)
        top = np.array([CX, 900.0, 600.0]); foot = np.array([CX, WATER_Y, 745.0])
        self.shaft_at(cam, top, foot, 110, 230, (22 - 9 * ease((t - 300) / 150)) / 31, t)
        r = self.act['rayquaza', 'full' if hero else 'mid']; r.show(True)
        arrive = ease(t / 70); ry = lerp(300, 70, arrive) + 5 * math.sin(t / 22) * (1 - 0.8 * pulse(t, 163, 46))
        if t < 70: rm, rt = 'b7', min(t * 20 / 70.0, 19.9)                      # ORAS's own arrival: flies in level, coils up
        elif t < 140: rm, rt = 'b1', t
        elif t < 186: rm, rt = 'b1', 140 + (t - 140) * 0.35                      # the still beat: it hangs there, barely moving
        elif t < 266: rm, rt = 'b13', t - 186                                      # stretches out and roars
        else: rm, rt = 'b1', t
        r.pose(dsr.srt_matrix((CX, ry, 815), 0.2 * math.sin(t / 55) * (0 if hero else 1), 0, 0, 1.3), rm, rt, loop=(rm == 'b1'), **L)
        for i, q in enumerate(self.rings):
            x = (t - 204 - 16 * i) / 34.0
            if 0 < x < 1:
                q.show(True); c = np.array([CX, ry + 80, 830.0]); w = 20 + 260 * x
                q.move(np.array([c + (-w, -w, 0), c + (w, -w, 0), c + (w, w, 0), c + (-w, w, 0)])); q.colour(np.array([1, 1, 1, 1.0]))
        if hero: return 6 * decay(t, 204, 8)
        # Groudon: flinches at the roar, then backs away west along the shore, one heavy step at a time
        g, k = self.act['groudon', 'wide'], self.act['kyogre', 'wide']; g.show(True); k.show(True)
        gh = recoil(t, 216, 8, 34); dist, bob, ex, falls = self.groudon_walk(t)
        breath = 0.02 * math.sin(t / 9.0); cower = ease((t - 216) / 40)          # head drawn back and down once Rayquaza has roared
        ex.setdefault('Spine1', (0, 0, 0)); ex['Spine1'] = tuple(np.add(ex['Spine1'], (0, WALK_SIGN * (-0.25 * gh + breath + 0.10 * cower), 0)))
        ex['Neck'] = (0, WALK_SIGN * (-0.20 * gh - 0.18 * cower), 0); ex['LArm'] = (0, 0, 0.5 * gh); ex['RArm'] = (0, 0, -0.5 * gh)
        gp = G_POS + (14 - 14 * gh - dist, bob, 6)                             # a little further in than in the fight: whole in this frame
        srt = g.sk.pose(g.motions[1], 0, ex)
        w = g.sk.index['Waist']; srt[w][2][0] = g.sk.bind_srt[w][2][0]; srt[w][2][2] = g.sk.bind_srt[w][2][2]
        g.pose(dsr.srt_matrix(gp, G_YAW + 0.25 * ease((t - 300) / 120), 0.08 * gh, 0, G_SCALE * 0.95), lambda sk: sk.world(srt), **L)
        dust = []
        for i, (f, d, side) in enumerate(falls):                                # a puff under each planted foot
            dust += burst(40 + i, t, f, G_POS + (-d + 20, 3, 6 + (14 if side == 'L' else -8)), 3, 1.1, 0.7, 20, grav=0.03, size=(7, 11))
        self.dust.set(cam, dust, tint)
        # Kyogre: knocked back by the roar, then turns and dives
        kh = recoil(t, 218, 8, 34); go = ease((t - 268) / 170)
        if 218 <= t < 248: km, kt = 'b17', t - 218
        elif 268 <= t: km, kt = 'b18', min((t - 268) * 0.5, 49.9)                 # goes under
        else: km, kt = 'b1', t
        _, kw = self.float_kyogre(k, K_POS + (20 * kh + 60 * go, -80 * go, 10 + 20 * go), K_YAW + 0.8 * go, 0.75 * go - 0.1 * kh, 0, km, kt, K_FLOAT, L)
        if go < 0.5: self.foam_at(kw, 50 + 14 * kh + 30 * go, tint, t)
        self.spray.set(cam, burst(10, t, 218, (kw[0], WATER_Y + 2, kw[2] + 14), 6, 2.2, 4.5, 20) + burst(11, t, 300, K_POS + (40, -4, 20), 9, 2.4, 5.5, 26)
                       + burst(12, t, 322, K_POS + (70, -4, 26), 5, 2.0, 4.5, 22), tint)
        return 6 * decay(t, 204, 8)

    def frame(self, f):
        """Set the scene for global frame f; returns (shot name or None, brightness, letterbox bar height in pixels)."""
        bars = int(round(BAR * min(max((f - SHOTS[0][1]) / 14.0, 0), 1) * (min(max((SHOTS[-1][1] + SHOTS[-1][2] - 20 - f) / 60.0, 0), 1) if TOTAL > 400 else 1)))
        self.hide_all()
        for name, f0, n in SHOTS:
            if f0 <= f < f0 + n:
                t = f - f0; b = getattr(self, name)(t, n)
                fade = min(t / 8.0, (n - 1 - t) / 8.0, 1.0)             # fade from / to black, as between Emerald's shots
                if name == 'takes_flight': fade = min((n - 1 - t) / 8.0, 1.0)
                return name, (b if fade >= 1 else -16 * (1 - fade)), bars
        dsr.clear_colour((0, 0, 0))
        return None, -16, bars

def main():
    args = sys.argv[sys.argv.index('--') + 1:]; work, mode = args[0], args[1]
    dsr.setup()
    if mode == 'mattes':
        full = soot.load(work, name='soot_full'); sc = bpy.context.scene
        sc.render.film_transparent = True; sc.render.image_settings.color_mode = 'RGBA'
        for shot in MATTES:
            dsr.camera(*CAMS[shot]); print('MATTE', shot, 'full terrain would draw', dsr.count_polys([full]))
            dsr.render(f'{work}/tmp/matte_{shot}_raw.png')
        return
    global SHOTS, TOTAL
    tag = 'soot'
    if mode == 'short': SHOTS, TOTAL, tag = SHORT_SHOTS, SHORT_TOTAL, 'short'
    S = Scene(work)
    frames = [int(x) for x in args[2].split(',')] if len(args) > 2 else range(TOTAL)
    os.makedirs(work + '/frames', exist_ok=True); log = {}
    for f in frames:
        shot, bright, bars = S.frame(f)
        polys = dsr.count_polys() if shot else {}
        log[f] = dict(shot=shot, bright=round(float(bright), 2), polys=polys, total=sum(polys.values()), bars=bars)
        if shot: dsr.render(f'{work}/frames/{tag}_{f:04d}.png')
        if shot and (len(args) > 2 or f % 50 == 0): print('FRAME', f, shot, log[f]['total'], polys)
    json.dump(log, open(work + (f'/frames/{tag}_log.json' if len(args) <= 2 else '/tmp/soot_log_test.json'), 'w'))

if __name__ == '__main__':
    main()
