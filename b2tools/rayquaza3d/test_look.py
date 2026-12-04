"""Small look test: Blender --background --python test_look.py -- <work_dir>  (writes a few PNGs to <work>/tmp)."""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, dsr
work = sys.argv[sys.argv.index('--') + 1]
dsr.setup(); dsr.clear_colour((0.2, 0.2, 0.3))
L = [((-0.4, -1, -0.5), (0.8, 0.8, 0.8))]
for i, name in enumerate(('rayquaza', 'groudon', 'kyogre')):
    a = dsr.Actor(name, 'hero', work)
    for tag, motion, t in (('bind', None, 0), ('idle', 1, 20)):
        a.pose(dsr.srt_matrix(), motion, t, lights=L)
        lo, hi = a.mesh.pos.min(0), a.mesh.pos.max(0); c = (lo + hi) / 2; r = np.linalg.norm(hi - lo)
        print('LOOK', name, tag, 'bbox', lo.round(1), hi.round(1))
        dsr.camera(c + np.array([r * 0.6, r * 0.15, r * 1.0]), c, 40)
        print('LOOK polys', dsr.count_polys([a.mesh]))
        dsr.render(f'{work}/tmp/look_{name}_{tag}.png')
    a.show(False)
