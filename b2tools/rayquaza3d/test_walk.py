"""Close look at Groudon's backing-away steps (and where Rayquaza's head is, for the hero camera)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, dsr, scene_soot as ss
work = sys.argv[sys.argv.index('--') + 1]
dsr.setup(); S = ss.Scene(work); fr = list(range(276, 336, 4)); out = []
for t in (150, 186, 200, 212):
    S.hide_all(); S.chases_away(t, 468); r = S.act['rayquaza', 'full']
    print('RAY', t, 'head', np.round(r.world[r.sk.index['Head']][:3, 3], 1), 'waist', np.round(r.world[r.sk.index['Waist']][:3, 3], 1),
          'bbox', np.round(r.mesh.pos.min(0), 0), np.round(r.mesh.pos.max(0), 0))
for t in fr:
    S.hide_all(); S.chases_away(t, 468); d = S.groudon_walk(t)[0]
    dsr.camera((ss.G_POS[0] - d + 10, 25, 930), (ss.G_POS[0] - d, 28, 778), 34)
    p = f'{work}/tmp/walk_{t}.png'; dsr.render(p); out.append(p)
