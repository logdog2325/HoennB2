import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, dsr, soot, bpy
work = sys.argv[sys.argv.index('--') + 1]
sc = dsr.setup(); dsr.clear_colour((0.2, 0.2, 0.3))
m = soot.load(work)
print('SOOT bbox', m.pos.min(0).round(0), m.pos.max(0).round(0), len(m.tris))
sc.render.resolution_x, sc.render.resolution_y = 768, 576
c = (m.pos.min(0) + m.pos.max(0)) / 2
dsr.camera(c + np.array([0, 2200, 1]), c, 45); dsr.render(f'{work}/tmp/soot_top.png')
dsr.camera(c + np.array([0, 500, 1100]), c + np.array([0, 0, 0]), 45); dsr.render(f'{work}/tmp/soot_obl.png')
