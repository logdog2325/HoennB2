"""Contact sheets of every decoded motion: Blender --background --python test_motions.py -- <work_dir> [name ...]"""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, dsr, bpy
args = sys.argv[sys.argv.index('--') + 1:]; work = args[0]
sc = dsr.setup(); dsr.clear_colour((0.2, 0.2, 0.3)); sc.render.resolution_x, sc.render.resolution_y = 128, 96
L = [((-0.4, -1, -0.5), (0.8, 0.8, 0.8))]
for name in args[1:] or ('rayquaza', 'groudon', 'kyogre'):
    a = dsr.Actor(name, 'wide', work)
    a.pose(dsr.srt_matrix(), None, 0, lights=L); lo, hi = a.mesh.pos.min(0), a.mesh.pos.max(0); c = (lo + hi) / 2; r = np.linalg.norm(hi - lo)
    if name == 'rayquaza': c = np.array([0, 60.0, 0]); r = 190
    dsr.camera(c + np.array([r * 0.75, r * 0.2, r * 1.1]), c, 40)
    for key, m in a.motions.items():
        for i in range(8):
            a.pose(dsr.srt_matrix(), key, m['frames'] * i / 8.0, lights=L, loop=False)
            dsr.render(f'{work}/tmp/mot/{name}_{key}_{i}.png')
        print('MOT', name, key, m['frames'])
    a.show(False)
