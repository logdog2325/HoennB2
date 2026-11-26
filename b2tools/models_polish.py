"""map_polish (2026-11-22; notes/MAP_POLISH.md point 3, user decision 2026-11-22): Black 2's signboards one tile wide.

    python3 models_polish.py OUT_DIR        (rebuild_slice.sh: OUT_DIR = work/buildings/polish)

Black 2's signs sign01-04 (pack 0 res 151, 152, 154; 153 is the low one) are boards 26 units wide (x -13..+13 from
their origin, the tile centre where world.py places them; their shadow x -13..+17): made for Black 2's two-tile signs.
Hoenn's signs are one tile with walkable tiles beside them, so the board stood 5 units over each neighbour and the
player could stand "in" the sign (~120 signs in Sapphire/Ruby, ~145 in Emerald). These are the same models (geometry,
texture coordinates and materials read from the retail models, apicula DAEs cached by b2tools/exterior_check.py in
work/check_models) narrowed to 22 units (board and shadow x -11..+11): they keep out of the neighbour tiles' middle
(3 units in from the tile edge, map_polish's walkthrough check) and their boards read as Black 2's (squeezed by 15%).
Same res ids: data/buildings/polish.json replaces them in pack 0 (and pack 70 takes them from there), no placement
changes."""
import os, sys, shutil, re
import xml.etree.ElementTree as ET
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import exterior_check as ec
from dae import Model
import numpy as np

SIGNS = {151: 'sign01', 152: 'sign02', 154: 'sign04'}
WIDTH = 22.0               # the board's new width (Black 2's: 30)
NS = '{http://www.collada.org/2005/11/COLLADASchema}'

def wraps(dae_path):
    """material image -> (wrap_s, wrap_t) of an apicula DAE."""
    root = ET.parse(dae_path).getroot()
    out = {}
    for e in root.iter(NS + 'effect'):
        img = e.find('.//' + NS + 'init_from')
        ws, wt = e.find('.//' + NS + 'wrap_s'), e.find('.//' + NS + 'wrap_t')
        if img is not None and ws is not None:
            out[img.text] = (ws.text, wt.text)
    return out

def narrow_sign(res):
    """The board and posts (x -13..13: centred on the tile already) are squeezed to WIDTH about x 0; the flat shadow
    under them (h_kage, x -13..17) to the same width under the board."""
    bmd = ec.registry()[res]['bmd'] if ec.registry()[res].get('retail') else ec._pack0_records()[res][1]
    path = ec._retail_dae(res, bmd)
    parts = ec.load_dae(path)
    shadow = lambda img, name: 'kage' in (os.path.basename(img) if img else name)
    span = lambda sel: (lambda P: (P[:, 0].min(), P[:, 0].max()))(np.concatenate([np.asarray(p[2]).reshape(-1, 3) for p in sel]))
    bx0, bx1 = span([p for p in parts if not shadow(p[1], p[0])])
    sx0, sx1 = span([p for p in parts if shadow(p[1], p[0])])
    fit = {False: ((bx0 + bx1) / 2, WIDTH / (bx1 - bx0)), True: ((sx0 + sx1) / 2, WIDTH / (sx1 - sx0))}
    m = Model(SIGNS[res])
    used = {}
    for name, img, Pt, UV, A in parts:
        tex = os.path.splitext(os.path.basename(img))[0] if img else name
        used[tex] = img
        cx, k = fit[shadow(img, name)]
        Pt = np.asarray(Pt, float).reshape(-1, 3, 3); UV = np.asarray(UV, float).reshape(-1, 3, 2)
        for t, uv in zip(Pt, UV):
            m.tri(tex, [((v[0] - cx) * k, v[1], v[2], u[0], u[1]) for v, u in zip(t, uv)])
    return m, used, wraps(path), (bx0, bx1, (bx0 + bx1) / 2, fit[False][1])

def main(out):
    os.makedirs(out, exist_ok=True)
    pals = set()
    for res, name in SIGNS.items():
        m, used, wr, (x0, x1, cx, k) = narrow_sign(res)
        wrap = {t: wr.get(os.path.basename(p), ('WRAP', 'WRAP')) for t, p in used.items()}
        n = m.write(os.path.join(out, f'{name}.dae'), wrap=wrap)
        for t, p in used.items():
            shutil.copy(p, os.path.join(out, t + '.png')); pals.add(t)
        print(f'{name} (res {res}): x {x0:.1f}..{x1:.1f} -> {(x0 - cx) * k:.1f}..{(x1 - cx) * k:.1f}, {n} triangles')
    open(os.path.join(out, 'palettes.txt'), 'w').write(''.join(f'{t} {t}_pl\n' for t in sorted(pals)))

if __name__ == '__main__':
    main(sys.argv[1])
