"""3D title-screen previews, shaped for Black 2's Kyurem title engine (ov162 title.c): one creature model with a
looping animation, a backdrop model with scrolling textures, a particle model whose joints loop, and a camera curve.
Sapphire = Kyogre under water, Ruby = Groudon in the magma glow, Emerald = Rayquaza circling over the clouds
(each Gen 3 title's own subject and colours).

  Blender --background --python scene_title.py -- <work_dir> <sapphire|ruby|emerald> [f0,f1,..]

What the engine fixes, and this follows: a 60 degree vertical field of view (title.c's frustum), one 3D layer on
the main engine, no fog, no edge marking. Everything else here is data in that engine: models, joint animation
(the bubbles / embers are one model whose joints are the particles), texture scroll, the camera curve.
300 frames at 30 fps, and every motion returns to its start, so the clip loops.
Writes <work>/frames/title_<version>_####.png and title_<version>_log.json (polygons per frame).
"""
import sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy, dsr, serpent
from scene_soot import quad, cam_quad, cam_basis, Billboards, lerp

N = 300; FOV = 60.0
# Groudon's turn away from the camera (degrees; + = towards screen right) and sideways shift. -32, 0 = the approved
# title (v2, 2026-12-03: three-quarter view, head towards screen left, the same kind of angle as Kyogre's); 0, 0 was
# the first one (straight at the camera). Only the model turns: camera, lights, backdrop and embers stay.
RUBY_YAW = float(os.environ.get('TITLE_RUBY_YAW', -32)); RUBY_X = float(os.environ.get('TITLE_RUBY_X', 0))
def cyc(t, k=1, ph=0.0): return math.sin(2 * math.pi * (k * t / N + ph))

class Title:
    def __init__(self, work, version):
        self.work = work; self.v = version; ds = work + '/ds'
        name, lod = {'sapphire': ('kyogre', 'full'), 'ruby': ('groudon', 'full'), 'emerald': ('rayquaza', 'hero')}[version]
        self.a = dsr.Actor(name, lod, work)
        self.back = quad('backdrop', np.zeros((4, 3)), dsr.material('back', f'{ds}/title_{version}.png'), uv=((0, 0), (2, 0), (2, 1.0 if version == 'sapphire' else 1.5), (0, 1.0 if version == 'sapphire' else 1.5)))
        self.parts = Billboards('particles', dsr.material('part', f'{ds}/title_{version}_p.png', 'CLIP', clamp=True), 16)
        if version == 'emerald':
            self.wisps = quad('wisps', np.zeros((4, 3)), dsr.material('wisps', ds + '/fx_cloudfg.png', 'BLEND'), uv=((0, 0), (2, 0), (2, 3), (0, 3)))
        rng = np.random.default_rng({'sapphire': 3, 'ruby': 5, 'emerald': 7}[version])
        self.seed = rng.random((16, 5))

    def particles(self, t, cam, box, rise, size, tint):
        """Each particle climbs through the box a whole number of times a loop, so the loop closes."""
        items = []
        for x, z, ph, k, s in self.seed:
            u = (t / N * (1 + int(k * 2)) + ph) % 1.0
            p = np.array([box[0] * (2 * x - 1) + 4 * cyc(t, 3, ph), -rise / 2 + rise * u, box[1] * (2 * z - 1)])
            items.append((p, size * (0.6 + 0.8 * s)))
        self.parts.set(cam, items, tint)

    def frame(self, t):
        v = self.v; a = self.a
        if v == 'sapphire':
            cam = ((26 + 12 * cyc(t), -20 + 4 * cyc(t, 2), 74), (-12, 7, 0), FOV)
            L = dict(lights=[((0.2, -1, -0.3), (0.60, 0.80, 1.0)), ((0, 0.3, -1), (0.12, 0.18, 0.30))], ambient=(0.15, 0.22, 0.42))
            m = a.rt.motions[1]; M = dsr.srt_matrix((0, 5 * cyc(t, 2, 0.1) - 14, 0), -0.15 + 0.10 * cyc(t), 0.12 + 0.05 * cyc(t, 2), 0.04 * cyc(t, 1, 0.3), 1.0)
            a.pose(M, 'b1', t * m['frames'] * max(1, round(N / m['frames'])) / N, **L)
            self.particles(t, cam, (60, 30), 110, 2.2, (0.75, 0.9, 1.0)); scroll = (t / N, 0)
        elif v == 'ruby':
            cam = ((16 * cyc(t), 4 + 3 * cyc(t, 2), 104), (0, 30, 0), FOV)
            glow = 0.85 + 0.15 * cyc(t, 3)
            L = dict(lights=[((0, 1, -0.5), (1.0 * glow, 0.42 * glow, 0.12)), ((0.4, -1, -0.3), (0.45, 0.14, 0.10)),
                             ((-0.3, -0.2, -1), (0.85, 0.55, 0.40))], ambient=(0.26, 0.10, 0.07))   # magma glow from below, a warm key from the front
            m = a.rt.motions[1]; M = dsr.srt_matrix((RUBY_X, -6, 0), math.radians(RUBY_YAW) + 0.12 * cyc(t), 0, 0, 1.55)
            a.pose(M, 'b1', t * m['frames'] * max(1, round(N / m['frames'])) / N, lock_root=True, **L)
            self.particles(t, cam, (60, 30), 130, 1.6, (1.0, 0.8, 0.5)); scroll = (0, -2 * t / N)
        else:
            cam = ((8 * cyc(t), 84 + 5 * cyc(t, 2), 100), (0, -8, 0), FOV)
            L = dict(lights=[((-0.3, -1, -0.4), (0.85, 1.0, 0.85))], ambient=(0.22, 0.34, 0.28))
            u = np.linspace(0, 3, 721)[:, None] * 2 * np.pi                      # three laps of the same closed loop
            pts = np.concatenate([60 * np.cos(u), 8 * np.sin(2 * u) - 6, 38 * np.sin(u)], 1)
            path = serpent.Path(pts); lap = path.length / 3
            srt = a.sk.pose(a.motions[118], 62, {'Jaw': (0, -0.25 - 0.2 * max(0, cyc(t, 1, 0.6)), 0)}, loop=False)
            a.pose(np.eye(4), lambda sk: serpent.world(sk, path, lap * (1.9 + t / N), (0, -1, 0), 1.32, srt), **L)
            self.parts.mesh.show(False); scroll = (t / N, 0.5 * t / N)
            self.wisps.move(cam_quad(cam, 10, grow=1.06)); self.wisps.scroll(2 * t / N, t / N); self.wisps.colour(np.array([0.6, 1.0, 0.8, 6 / 16.0]))
        dsr.camera(*cam); self.back.move(cam_quad(cam, 1900, grow=1.06)); self.back.scroll(*scroll)
        dsr.clear_colour((0, 0, 0))

def main():
    args = sys.argv[sys.argv.index('--') + 1:]; work, version = args[0], args[1]
    dsr.setup(); T = Title(work, version)
    frames = [int(x) for x in args[2].split(',')] if len(args) > 2 else range(N)
    os.makedirs(work + '/frames', exist_ok=True); log = {}
    for f in frames:
        T.frame(f); polys = dsr.count_polys(); log[f] = dict(polys=polys, total=sum(polys.values()))
        dsr.render(f'{work}/frames/title_{version}_{f:04d}.png')
        if len(args) > 2 or f % 60 == 0: print('FRAME', version, f, log[f]['total'], polys)
    if len(args) <= 2: json.dump(log, open(f'{work}/frames/title_{version}_log.json', 'w'))

if __name__ == '__main__':
    main()
