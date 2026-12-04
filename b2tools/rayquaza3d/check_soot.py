"""Check of pack_soot.py's timelines: every .rqtl is read back the way the DS player reads it (emerald_rayquaza3d.c's
structs and arithmetic, integers only) and compared with the exporter's timeline dump: every effect quad's corners in
camera space, texture coordinates, colour and alpha, the camera matrix, the model mask, brightness and bars.

  python3 check_soot.py <work_dir> <data_dir>          # work/agents/rayquaza3d  roms/3d/soot
"""
import sys, os, json, gzip, struct, math
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from pack_soot import view_matrix, rgb15

def read(tl, sc, local):
    """Frame `local` as the player draws it -> (record dict, [(tex, alpha, polyid, colour, camera-space corners 4x3, st 4x2 in texels)])"""
    frames, nshapes, so, io, size = struct.unpack_from('<2H3I', tl, 4); assert tl[:4] == b'RQTL' and size == len(tl)
    o = struct.unpack_from('<I', tl, io + 4 * local)[0]
    bright, bars, clear, fs, fc, lc, le, dx, dy, dz, tlc, tle, mask, ton = struct.unpack_from('<bBH2h2H3hHH2B', tl, o)
    right = struct.unpack_from('<3h', tl, o + 24); up = struct.unpack_from('<3h', tl, o + 30); n = struct.unpack_from('<H', tl, o + 36)[0]
    eye = struct.unpack_from('<3i', tl, o + 40); view = struct.unpack_from('<12i', tl, o + 64); p = o + 112; out = []
    M = np.array(view[:9], np.int64).reshape(3, 3); T = np.array(view[9:], np.int64)
    kw, kf = sc['k_world'] << 12, sc['k_fine'] << 12
    def to_cam(v, space):                              # the geometry engine: v (4.12) x matrix (20.12), then + translation
        v = np.array(v, np.int64)
        if space == 0: return ((v @ M) >> 12) + T
        return (v * (kw if space == 1 else kf)) >> 12
    for _ in range(n):
        k = tl[p]
        if k == 1:
            _, shp, tex, alpha, colour, pid, _, du, dv = struct.unpack_from('<4BH2B2h', tl, p); p += 12
            sp = tl[so + 44 * shp]; v = np.array(struct.unpack_from('<12h', tl, so + 44 * shp + 4)).reshape(4, 3)
            uv = np.array(struct.unpack_from('<8h', tl, so + 44 * shp + 28)).reshape(4, 2) + (du, dv)
            out.append((tex, alpha, pid, colour, np.array([to_cam(c, sp) for c in v]) / 4096, uv / 16))
        elif k == 2:
            _, tex, half, cx, cy, cz, colour = struct.unpack_from('<2BH3hH', tl, p); p += 12
            r = [(a * half) >> 12 for a in right]; u = [(a * half) >> 12 for a in up]; c = (cx, cy, cz); t = sc['textures'][tex]
            cs = [[c[i] + sr * r[i] + su * u[i] for i in range(3)] for sr, su in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            out.append((tex, 31, 0, colour, np.array([to_cam(x, 0) for x in cs]) / 4096, np.array([(0, t['h']), (t['w'], t['h']), (t['w'], 0), (0, 0)], float)))
        else:
            assert k == 3, k
            _, tex, alpha, pid, colour, sp = struct.unpack_from('<4B2H', tl, p); v = np.array(struct.unpack_from('<12h', tl, p + 8)).reshape(4, 3)
            uv = np.array(struct.unpack_from('<8h', tl, p + 32)).reshape(4, 2); p += 48
            out.append((tex, alpha, pid, colour, np.array([to_cam(c, sp) for c in v]) / 4096, uv / 16))
    return dict(bright=bright, bars=bars, clear=clear, sin=fs, cos=fc, mask=mask, terrain=ton, eye=eye), out

def check(work, data):
    sc = json.load(open(f'{data}/scene.json')); tex_i = {t['name']: i for i, t in enumerate(sc['textures'])}; bad = 0
    full = json.load(gzip.open(f'{work}/g3d/soot/timeline_full.json.gz')); short = json.load(gzip.open(f'{work}/g3d/soot/timeline_short.json.gz'))
    jobs = [(sh, s, sc['files'][s['timeline']], s['n']) for sh, s in zip(full['shots'], sc['shots'])]
    jobs.append((short['shots'][0], sc['shots'][0], sc['files'][sc['short']['timeline']], sc['short']['n']))
    for sh, s, fname, n in jobs:
        tl = open(f'{data}/{fname}', 'rb').read(); assert struct.unpack_from('<H', tl, 4)[0] == n == len(sh['frames'][:n]), fname
        worst = dict(pos=0.0, uv=0.0, items=0, trans=0)
        for local in range(n):
            fr = sh['frames'][local]; rec, items = read(tl, sc, local); R, T = view_matrix(fr['eye'], fr['target'])
            want_mask = sum(1 << s['models'].index(m) for m in fr['models'])
            ok = (rec['bright'] == int(round(max(-16, min(16, fr['bright'])))) and rec['bars'] == fr['bars'] and rec['mask'] == want_mask
                  and rec['terrain'] == int(fr['terrain']) and rec['clear'] == rgb15(fr['clear'])
                  and abs(math.degrees(math.atan2(rec['sin'], rec['cos'])) * 2 - fr['fov']) < 0.05)
            want = [q for q in fr['quads'] if (int(round(q['rgba'][3] * 31)) if q['mode'] == 'BLEND' else 31) > 0]
            ok &= len(want) == len(items); used = set(); last_depth = None; ids = set()
            for q in want:
                cam = np.array(q['p']) @ R.T + T; t = sc['textures'][tex_i[q['tex']]] if q['tex'] else None
                best = None
                for i, it in enumerate(items):
                    if i in used or (it[0] != (tex_i[q['tex']] if q['tex'] else 0xFF)): continue
                    d = np.abs(it[4] - cam).max()
                    if best is None or d < best[0]: best = (d, i)
                if best is None: ok = False; continue
                d, i = best; used.add(i); it = items[i]
                tol = 0.35 * max(1.0, np.abs(cam).max() / 60.0) if np.abs(cam).max() >= 60 else 0.02     # 1/8-unit corners (billboards: + their half size's rounding)
                worst['pos'] = max(worst['pos'], d / tol)
                if t:
                    st = np.stack([np.array(q['uv'])[:, 0] * t['w'], (1 - np.array(q['uv'])[:, 1]) * t['h']], 1); du = it[5] - st
                    if not q['clamp']: du -= np.round(du[0] / (t['w'], t['h'])) * (t['w'], t['h'])          # a whole number of repeats, the same for the four
                    worst['uv'] = max(worst['uv'], float(np.abs(du).max()))
                alpha = int(round(q['rgba'][3] * 31)) if q['mode'] == 'BLEND' else 31
                ok &= it[1] == alpha and it[3] == rgb15(q['rgba'])
            for it in items:                                                   # translucent ones: after the opaque, far to near, an id each
                t = sc['textures'][it[0]] if it[0] != 0xFF else None
                trans = it[1] < 31 or (t and (t['param'] >> 26) & 7 in (1, 6))
                if trans:
                    worst['trans'] += 1; depth = -it[4][:, 2].mean(); ok &= it[2] not in ids and 1 <= it[2] <= 62; ids.add(it[2])
                    ok &= last_depth is None or depth <= last_depth + 0.5; last_depth = depth
                else: ok &= it[2] == 0 and last_depth is None
            worst['items'] = max(worst['items'], len(items))
            if not ok or worst['pos'] > 1 or worst['uv'] > 0.51:
                bad += 1
                if bad < 6: print('  FAIL', fname, 'frame', local, rec, 'items', len(items), 'wanted', len(want), worst)
        print(f"{fname}: {n} frames, most items in a frame {worst['items']}, corners within {worst['pos']:.2f} of the tolerance, "
              f"texture coordinates within {worst['uv']:.2f} texel, {worst['trans']} translucent")
    print('OK' if not bad else f'{bad} frames FAILED'); return bad

if __name__ == '__main__':
    sys.exit(1 if check(os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])) else 0)
