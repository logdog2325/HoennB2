"""The Sootopolis background for the preview, from soot.npz (soot_import.py). Import inside Blender."""
import os, numpy as np, dsr

def load(work, keep=None, name='soot', lights=(((-0.3, -1, -0.4), (0.7, 0.7, 0.7)),), ambient=(0.45, 0.45, 0.45)):
    """keep: None or f(centroids (m,3), cell (m,), material names (m,)) -> bool mask of triangles to put in the model
    (a real build would cut one background model per shot the same way)."""
    z = np.load(f'{work}/soot/soot.npz'); names = [str(n) for n in z['names']]
    pos, tris, tuv, tmat = z['pos'], z['tris'], z['tuv'], z['tmat']
    if keep is not None:
        k = keep(pos[tris].mean(1), z['cell'], np.array(names)[tmat]); tris, tuv, tmat = tris[k], tuv[k], tmat[k]
    used, inv = np.unique(tris, return_inverse=True); pos = pos[used]; tris = inv.reshape(-1, 3)
    mats = []
    for n in names:
        p = f'{work}/soot/tex/{n}.png'
        if not os.path.exists(p): p = f'{work}/soot/tex/{n.rsplit("_", 1)[0]}.png'
        clip = False
        if os.path.exists(p):                               # colour-0 texels (shore edge, cave mouth, trees) are transparent on the DS
            im = dsr.image(p); px = np.array(im.pixels[:]).reshape(-1, 4); clip = bool((px[:, 3] < 0.5).any())
        mats.append(dsr.material('soot_' + n, p if os.path.exists(p) else None, 'CLIP' if clip else 'OPAQUE'))
    m = dsr.Mesh(name, pos, tris, tuv, tmat, mats)
    m.nrm = dsr.vertex_normals(pos, tris); m.base = dsr.light(m.nrm, lights, ambient); m.colour(m.base)
    m.names = names
    return m
