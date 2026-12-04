"""The exporter's Sootopolis output -> the files the DS player loads (b2tools/patches/emerald_rayquaza3d.py/.c).

  python3 pack_soot.py <work_dir> <out_dir>      # out_dir: roms/3d/soot (never in git: made from the user's ORAS dump)

Needs export_ds.py's `soot` and `timeline full|short` output in <work>/g3d/soot and the compiled ToG3D (work/java).
Writes into <out_dir>:
  <creature>.nsbtx                 one texture set a creature, shared by its levels of detail
  <model>.nsbmd, <model>__<shot>.nsbca (--trim: frames from the model's first shown frame to its last)
  terrain.nsbmd                    the lake and shore (its textures inside)
  fx.rqtx, matte_<shot>.rqtx       texture packs for the player's own VRAM area (layout below)
  tl_<shot>.rqtl, tl_short.rqtl    the timeline of each shot (layout below), `short` = Emerald's first-arrival cut
  scene.json                       everything the patch needs to know: files, shots, models, material offsets, cues

Texture pack (.rqtx), little-endian: 'RQTX', u32 count, u32 texBytes, u32 palBytes, then count x
{u32 texImageParam (address included), u16 plttBase, u16 width16, u16 height16, u16 pad, u32 texOff, u32 texSize,
u32 vramOff, u32 palOff, u32 palSize, u32 palVramOff} (36 B), then the data. vramOff is the byte offset in texture VRAM
(the player owns slots 2-3 = banks C+D: 0x40000-0x7FFFF), palVramOff in texture-palette VRAM (bank E's upper half,
0x8000-0xFFFF: a 4-colour palette's base is 13 bits of 8 bytes, so it must lie in the first 64 KB; NNS has 0-0x7FFF).

Timeline (.rqtl): header 'RQTL', u16 frames, u16 shapes, u32 shapesOff, u32 indexOff, u32 size, then per-frame records,
the shape table and the frame index (u32 offset per frame). Units: positions are s16 in 1/8 scene unit relative to the
shot's origin (the player's matrix scales by 512/4096); camera-space shapes close to the lens are in 1/512 unit.
Texture coordinates are s16 in 1/16 texel, t down. Colours are 15-bit. Frame record and items: FRAME / the pack_*
functions below; the C structs in emerald_rayquaza3d.c mirror them.
"""
import sys, os, json, gzip, math, struct, subprocess, shutil
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
CP = f'{ROOT}/work/java:{ROOT}/tools/CTRMap.jar:{ROOT}/tools/ctrmap-plugins/CTRMapV-1.4.1.jar'
K_WORLD, K_FINE = 512, 8                     # matrix scale for s16 vertices: 1/8 unit, 1/512 unit
NEAR, FAR = 4.0, 6000.0                      # the preview camera's clip planes (dsr.setup)
TEX_BASE, PAL_BASE = 0x40000, 0x8000         # the player's own VRAM: texture slots 2-3 (C+D), palette bank E's upper half
TEX_ROOM, PAL_ROOM = 0x40000, 0x8000
FX = {  # texture -> (format, colour 0 clear, repeat)     (formats: the smallest exact one, ToG3D's report 2026-12-03)
    'fx_cloud': ('pal16', False, True), 'fx_cloudfg': ('pal16', True, True), 'fx_dust': ('pal4', True, False),
    'fx_foam': ('pal4', True, False), 'fx_glow': ('a3i5', False, True), 'fx_mote': ('pal4', True, False),
    'fx_rain': ('pal4', True, True), 'fx_ring': ('pal4', True, False), 'fx_rock': ('pal4', True, False),
    'fx_shaft': ('a5i3', False, False), 'fx_spray': ('pal4', True, False), 'fx_streak': ('pal4', False, True),
    'fx_water': ('pal16', True, True)}
FMT = {'a3i5': 1, 'pal4': 2, 'pal16': 3, 'pal256': 4, 'a5i3': 6}

def rgb15(c): r, g, b = (min(31, int(x * 31 + 0.5)) for x in c[:3]); return r | g << 5 | b << 10

def ds_texture(path, fmt, clear0):
    """PNG -> (texel bytes, palette bytes, w, h). Exact: fails on too many colours."""
    im = np.array(Image.open(path).convert('RGBA')); h, w = im.shape[:2]
    col = (im[..., 0] >> 3).astype(int) | (im[..., 1] >> 3).astype(int) << 5 | (im[..., 2] >> 3).astype(int) << 10
    a = im[..., 3].astype(int)
    if fmt in ('a3i5', 'a5i3'):
        levels, ncol = (7, 32) if fmt == 'a3i5' else (31, 8)
        al = (a * levels + 127) // 255; col = np.where(al == 0, 0, col)
        pal = sorted(set(col[al > 0].tolist())) or [0]; assert len(pal) <= ncol, (path, len(pal))
        idx = np.vectorize({c: i for i, c in enumerate(pal)}.get)(np.where(al > 0, col, pal[0]))
        data = (idx | al << (5 if fmt == 'a3i5' else 3)).astype(np.uint8).tobytes(); pal += [0] * (ncol - len(pal))
    else:
        n = {'pal4': 4, 'pal16': 16, 'pal256': 256}[fmt]; clear = a < 128
        assert clear0 or not clear.any(), f'{path}: clear texels in an opaque texture'
        cols = sorted(set(col[~clear].tolist())); pal = ([0] if clear0 else []) + cols; assert len(pal) <= n, (path, len(pal), n)
        look = {c: i + (1 if clear0 else 0) for i, c in enumerate(cols)}
        idx = np.where(clear, 0, np.vectorize(lambda c: look.get(c, 0))(col)).astype(np.uint8); pal += [0] * (n - len(pal))
        if fmt == 'pal256': data = idx.tobytes()
        elif fmt == 'pal16': f = idx.reshape(h, w // 2, 2); data = (f[..., 0] | f[..., 1] << 4).astype(np.uint8).tobytes()
        else: f = idx.reshape(h, w // 4, 4); data = (f[..., 0] | f[..., 1] << 2 | f[..., 2] << 4 | f[..., 3] << 6).astype(np.uint8).tobytes()
    return data, struct.pack(f'<{len(pal)}H', *pal), w, h

def tex_pack(items, tex_at, pal_at):
    """items: [(name, png, fmt, clear0, repeat)] -> (file bytes, [table rows], tex end, pal end)."""
    rows = []; blob = b''; t, p = tex_at, pal_at
    for name, png, fmt, clear0, repeat in items:
        data, pal, w, h = ds_texture(png, fmt, clear0)
        t = (t + 7) & ~7; unit = 8 if fmt == 'pal4' else 16; p = (p + unit - 1) & ~(unit - 1)
        sw, sh = int(math.log2(w)) - 3, int(math.log2(h)) - 3; assert 8 << sw == w and 8 << sh == h, (name, w, h)
        param = (t >> 3) | (3 << 16 if repeat else 0) | sw << 20 | sh << 23 | FMT[fmt] << 26 | (1 << 29 if clear0 else 0)
        assert p // unit < 0x2000, (name, hex(p))
        rows.append(dict(name=name, param=param, pltt=p // unit, w=w, h=h, tex_off=len(blob), tex_size=len(data), vram=t,
                         translucent=fmt in ('a3i5', 'a5i3')))
        blob += data + bytes(-len(data) % 4); rows[-1].update(pal_off=len(blob), pal_size=len(pal), pal_vram=p); blob += pal + bytes(-len(pal) % 4)
        t += len(data); p += len(pal)
    assert t <= TEX_BASE + TEX_ROOM and p <= PAL_BASE + PAL_ROOM, (hex(t), hex(p))
    head = struct.pack('<4s3I', b'RQTX', len(rows), t - tex_at, p - pal_at); base = len(head) + 36 * len(rows)
    for r in rows:
        head += struct.pack('<I4H6I', r['param'], r['pltt'], r['w'] * 16, r['h'] * 16, 0, base + r['tex_off'], r['tex_size'], r['vram'],
                            base + r['pal_off'], r['pal_size'], r['pal_vram'])
    return head + blob, rows, t, p

def view_matrix(eye, target):
    """World -> camera (x right, y up, looking down -z), as NNS's look-at: rows of R and the translation."""
    eye, target = np.array(eye, float), np.array(target, float)
    f = target - eye; f /= np.linalg.norm(f); r = np.cross(f, (0, 1, 0)); r /= np.linalg.norm(r); u = np.cross(r, f)
    R = np.array([r, u, -f]); return R, -R @ eye

def s16(a, what):
    a = np.round(np.asarray(a, float)).astype(np.int64); assert np.abs(a).max(initial=0) < 32768, (what, np.abs(a).max()); return a

class Shapes:
    def __init__(self): self.list = []
    def find(self, space, p, uv):
        for i, (sp, q, v) in enumerate(self.list):
            if sp == space and np.abs(q - p).max() <= 1 and np.abs(v - uv).max() <= 1: return i
        return None
    def add(self, space, p, uv): self.list.append((space, p, uv)); assert len(self.list) <= 255; return len(self.list) - 1

def pack_timeline(shot, tex_index, tex_rows, nframes=None, models=()):
    frames = shot['frames'][:nframes] if nframes else shot['frames']
    # pass 1: which meshes keep their camera-space or world-space corners for the whole shot (-> shapes)
    seen = {}
    for fr in frames:
        R, T = view_matrix(fr['eye'], fr['target'])
        for q in fr['quads']:
            if q['sprite']: continue
            P = np.array(q['p']); cam = P @ R.T + T
            e = seen.setdefault(q['mesh'], dict(world=P, cam=cam, w=True, c=True, n=0)); e['n'] += 1
            e['w'] &= bool(np.abs(P - e['world']).max() < 0.06); e['c'] &= bool(np.abs(cam - e['cam']).max() < 0.06 * max(1.0, -cam[:, 2].min() / 600.0))
    shapes = Shapes(); recs = []; stats = dict(shape=0, sprite=0, quad=0)
    for fr in frames:
        R, T = view_matrix(fr['eye'], fr['target']); half = math.radians(fr['fov']) / 2
        opaque, blend = [], []
        for q in fr['quads']:
            tex = tex_index.get(q['tex'], 0xFF) if q['tex'] else 0xFF; row = tex_rows[tex] if tex != 0xFF else None
            alpha = int(round(q['rgba'][3] * 31)) if q['mode'] == 'BLEND' else 31
            if alpha <= 0: continue
            P = np.array(q['p']); cam = P @ R.T + T; depth = -cam[:, 2].mean(); colour = rgb15(q['rgba'])
            trans = alpha < 31 or (row is not None and row['translucent'])
            uv = np.array(q['uv'])
            if row is not None:
                uv = uv - np.floor(uv.min(0) + 1e-6) if q['clamp'] is False else uv
                st = np.stack([uv[:, 0] * row['w'], (1 - uv[:, 1]) * row['h']], 1) * 16
            else: st = np.zeros((4, 2))
            if q['sprite']:
                assert not trans, ('a translucent billboard: the sprite item has no alpha', q['mesh'])
                c = P.mean(0); hs = np.linalg.norm(P[1] - P[0]) / 2
                item = ('sprite', tex, int(round(hs * 4096 / K_WORLD)), s16(c * 4096 / K_WORLD, 'sprite'), colour)
            else:
                e = seen[q['mesh']]
                if e['c'] or e['w']:
                    if e['c']: space = 2 if np.abs(cam).max() < 60 else 1; pts = s16(cam * 4096 / (K_FINE if space == 2 else K_WORLD), q['mesh'])
                    else: space = 0; pts = s16(P * 4096 / K_WORLD, q['mesh'])
                    base = st - st[0]; off = st[0]
                    # texture scroll = one offset for the four corners; a t offset is wrapped by the texture's height
                    if row is not None and not q['clamp']:
                        off = np.array([off[0] % (row['w'] * 16), off[1] % (row['h'] * 16)])
                    b16 = s16(base, 'uv'); i = shapes.find(space, pts, b16)
                    if i is None: i = shapes.add(space, pts, b16)
                    item = ('shape', i, tex, alpha, colour, s16(off, 'uv offset'))
                else:
                    near = np.abs(cam).max() < 60                                  # close to the lens: camera space, fine units
                    item = ('quad', tex, alpha, colour, s16((cam * 4096 / K_FINE) if near else (P * 4096 / K_WORLD), q['mesh']), s16(st, 'uv'), 2 if near else 0)
            (blend if trans else opaque).append((depth, item, trans))
        blend.sort(key=lambda x: -x[0]); body = b''; pid = 0
        for depth, item, trans in opaque + blend:
            pid = pid + 1 if trans else pid; p = pid if trans else 0; assert p < 63
            stats[item[0]] += 1
            if item[0] == 'shape': _, i, tex, alpha, colour, off = item; body += struct.pack('<4BH2B2h', 1, i, tex, alpha, colour, p, 0, *off)
            elif item[0] == 'sprite': _, tex, hs, c, colour = item; body += struct.pack('<2BH3hH', 2, tex, hs, *c, colour)
            else: _, tex, alpha, colour, pts, st, space = item; body += struct.pack('<4B2H', 3, tex, alpha, p, colour, space) + struct.pack('<12h', *pts.reshape(-1)) + struct.pack('<8h', *st.reshape(-1))
        n = len(opaque) + len(blend)
        L = fr['light'] or [[0, -1, 0], [0, 0, 0], [0, 0, 0]]
        d = np.array(L[0], float); d = d / np.linalg.norm(d)
        tl = [0.7 * x for x in fr['tint']]; te = [0.45 * x for x in fr['tint']]           # export_ds.TERRAIN_LIGHT / AMBIENT
        mask = sum(1 << models.index(m) for m in fr['models'])
        M = np.concatenate([(R.T * K_WORLD).reshape(-1), T])                               # DS 4x3: v' = v M, rows then translation
        head = struct.pack('<bBH2h2H3hH H2B 6h 2H', int(round(max(-16, min(16, fr['bright'])))), fr['bars'], rgb15(fr['clear']),
                           int(round(math.sin(half) * 4096)), int(round(math.cos(half) * 4096)), rgb15(L[1]), rgb15(L[2]),
                           *[max(-4095, min(4095, int(round(x * 4095)))) for x in d], rgb15(tl), rgb15(te), mask, 1 if fr['terrain'] else 0,
                           *[int(round(x * 4096)) for x in R[0]], *[int(round(x * 4096)) for x in R[1]], n, 0)
        head += struct.pack('<6i', *[int(round(x * 4096)) for x in list(fr['eye']) + list(fr['target'])])
        head += struct.pack('<12i', *[int(round(x * 4096)) for x in M])
        assert len(head) == 112
        recs.append(head + body)
    out = bytearray(struct.pack('<4s2H3I', b'RQTL', len(recs), len(shapes.list), 0, 0, 0)); offs = []
    for r in recs: offs.append(len(out)); out += r
    so = len(out)
    for space, p, uv in shapes.list: out += struct.pack('<B3x12h8h', space, *p.reshape(-1), *uv.reshape(-1))
    io = len(out); out += struct.pack(f'<{len(offs)}I', *offs)
    struct.pack_into('<3I', out, 8, so, io, len(out))
    return bytes(out), stats, len(shapes.list)

def volume(gain):
    """The preview's linear gain -> a sequence player's volume (0-127). The SDK turns a player's volume into decibels by
    its square curve (amplitude = (v / 127)^2), so the volume is 127 x sqrt(gain). [by the SDK's curve; to check by ear]"""
    return max(0, min(127, int(round(127 * math.sqrt(gain)))))

def cues(work, short=False):
    """mix_sound.py's cue sheet -> the DS calls: [frame, kind, id, arg, what, volume]. Whole-move clips become the
    move's own sequences that start inside the part of the clip the preview uses (work/sfx/index.json has their times).
    A clip the preview cuts short gets an `se_stop` at its end; the gains become player volumes; the music gets its
    level, its dip for the still beat and its fade with the picture (`music_vol`). Cries play at Black 2's own volume."""
    sys.path.insert(0, HERE); import mix_sound as ms
    idx = {c['file']: c for c in json.load(open(f'{work}/sfx/index.json'))['clips']}; out = []; stops = []
    limit = 172 if short else ms.N; total = 190 if short else ms.N
    for f, clip, gain, off, length, what, ids in ms.CUES:
        if f >= limit: continue
        c = idx[clip]; vol = volume(gain); end = f + int(round(length * ms.FPS)) if length else None
        if 'species' in c: out.append((f, 'cry', c['species'], 0, what, 127))
        elif 'sounds' in c:
            last = off + length if length else 1e9
            for s in c['sounds']:
                if off - 0.06 <= s['at'] < last:
                    pl = s.get('gfl_player_arg', 1)                                   # (-1: no player known for it -> Black 2's own choice)
                    at = f + max(0, int(round((s['at'] - 0.05 - off) * ms.FPS)))
                    out.append((at, 'se_player' if pl >= 0 else 'se', s['id'], max(pl, 0), what + ': ' + s['name'], vol))
                    if end: stops.append((at, end, s['id'], what))
        else:
            out.append((f, 'se_player', 1681, 4, what, vol) if c['id'] == 1681 else (f, 'se', c['id'], 0, what, vol))   # thunder on PLAYER_SE_3, over the rain (as the 2D scene)
            if end: stops.append((f, end, c['id'], what))
    for at, end, sid, what in stops:                     # not when the same sequence has been started again by then
        if not any(o[2] == sid and o[1] in ('se', 'se_player') and at < o[0] <= end for o in out):
            out.append((end, 'se_stop', sid, 0, what + ': the preview cuts the clip here', 0))
    spans = ms.RAIN[3] if not short else [(10, 94), (160, 182)]
    for a, b in spans: out += [(a, 'rain_on', 1763, 0, 'rain', volume(ms.RAIN[1])), (b, 'rain_off', 1763, 0, 'rain stops', 0)]
    if not short:
        g = ms.MUSIC[2]; d0, d1, dg = ms.DUCK; ramp = 10                                # mix_sound: a third of a second each way
        out += [(ms.MUSIC[1], 'music', 0, 0, 'mus_rayquaza_appears (Hoenn music answer only)', volume(g)),
                (ms.MUSIC_AGAIN, 'music', 0, 0, 'the song again (26.3 s, no loop)', volume(g))]
        for k in range(1, 6):
            out.append((d0 - ramp + 2 * k, 'music_vol', 0, 0, 'the still beat: the music dips', volume(g * (1 + (dg - 1) * k / 5))))
            out.append((d1 + 2 * k, 'music_vol', 0, 0, 'the music comes back', volume(g * (dg + (1 - dg) * k / 5))))
        for k in range(1, 11): out.append((total - 21 + 2 * k, 'music_vol', 0, 0, 'the music fades with the picture', volume(g * (1 - k / 10) ** 2)))
    return sorted((c for c in out if c[0] < total), key=lambda c: c[0])

def main(work, out):
    g = f'{work}/g3d/soot'; os.makedirs(out, exist_ok=True); ds = f'{work}/ds'
    full = json.load(gzip.open(f'{g}/timeline_full.json.gz')); short = json.load(gzip.open(f'{g}/timeline_short.json.gz'))
    java = ['java', '-Djava.awt.headless=true', '-cp', CP, 'ToG3D']
    run = lambda *a: subprocess.run([*java, *a], check=True, capture_output=True, text=True).stdout
    # terrain textures as the preview draws them: texels under half alpha clear, the rest opaque
    ter = json.load(open(f'{g}/terrain.json'))
    for t in ter['textures']:
        if t.get('src'):
            im = np.array(Image.open(t['src']).convert('RGBA')); im[..., 3] = np.where(im[..., 3] < 128, 0, 255); Image.fromarray(im).save(t['png'])
        else: Image.fromarray(np.full((8, 8, 4), 255, np.uint8)).save(t['png'])
    scene = dict(files=[], shots=[], models={}, textures=[])
    def add(name): scene['files'].append(name); return len(scene['files']) - 1
    creatures = ['groudon', 'kyogre', 'rayquaza']
    for c in creatures:
        run('--textures', f'{g}/{c}_tex.json', out); add(f'{c}.nsbtx')
    run(f'{g}/terrain.json', out); ti = add('terrain.nsbmd')
    scene['terrain'] = dict(file=ti, emi=[m['specEmi']['offset'] for m in json.load(open(f'{out}/terrain.mat.json'))['materials']],
                            light=[max(-4095, min(4095, int(round(x / np.linalg.norm(ter['light']['direction']) * 4095)))) for x in ter['light']['direction']])
    names = sorted(os.path.basename(p)[:-5] for p in __import__('glob').glob(f'{g}/*.json') if not p.endswith(('_tex.json', 'terrain.json')))
    for n in names:
        man = json.load(open(f'{g}/{n}.json')); run('--trim', f'{g}/{n}.json', out)
        emi = [m['specEmi']['offset'] for m in json.load(open(f'{out}/{n}.mat.json'))['materials']]
        scene['models'][n] = dict(file=add(f'{n}.nsbmd'), tex=creatures.index(n.split('_')[0]), emi=emi, anims={})
        for a in man['anims']:
            vis = a['visible']; first = vis.index(1); last = len(vis) - 1 - vis[::-1].index(1)
            scene['models'][n]['anims'][a['name']] = dict(file=add(f"{n}__{a['name']}.nsbca"), lead=first, frames=last - first + 1)
    data, fx_rows, t_end, p_end = tex_pack([(k, f'{ds}/{k}.png', *v) for k, v in FX.items()], TEX_BASE, PAL_BASE)
    open(f'{out}/fx.rqtx', 'wb').write(data); scene['fx'] = add('fx.rqtx')
    tex_rows = list(fx_rows); tex_index = {r['name']: i for i, r in enumerate(tex_rows)}; sizes = {}
    for sh in full['shots']:
        used = sorted({q['tex'] for fr in sh['frames'] for q in fr['quads'] if q['tex'] and q['tex'].startswith('matte_')})
        mfile = -1
        if used:
            data, rows, _, _ = tex_pack([(k, f'{ds}/{k}.png', 'pal256', True, False) for k in used], t_end, p_end)
            open(f"{out}/matte_{sh['name']}.rqtx", 'wb').write(data); mfile = add(f"matte_{sh['name']}.rqtx")
            for r in rows: tex_index[r['name']] = len(tex_rows); tex_rows.append(r)
        models = sorted({m for fr in sh['frames'] for m in fr['models']})
        tl, stats, ns = pack_timeline(sh, tex_index, tex_rows, models=models)
        open(f"{out}/tl_{sh['name']}.rqtl", 'wb').write(tl); sizes[sh['name']] = len(tl)
        scene['shots'].append(dict(name=sh['name'], f0=sh['f0'], n=sh['n'], timeline=add(f"tl_{sh['name']}.rqtl"), mattes=mfile, models=models,
                                   terrain=any(fr['terrain'] for fr in sh['frames'])))
        print(f"{sh['name']}: timeline {len(tl)} B, {ns} shapes, items {stats}, models {models}")
    sh = short['shots'][0]; models = scene['shots'][0]['models']
    assert sh['name'] == 'duo_fight' and {m for fr in sh['frames'] for m in fr['models']} <= set(models)
    tl, stats, ns = pack_timeline(sh, tex_index, tex_rows, models=models)
    open(f'{out}/tl_short.rqtl', 'wb').write(tl)
    scene['short'] = dict(name='duo_fight', f0=sh['f0'], n=sh['n'], total=short['total'], timeline=add('tl_short.rqtl'))
    scene['total'] = full['total']; scene['near'], scene['far'] = NEAR, FAR; scene['k_world'], scene['k_fine'] = K_WORLD, K_FINE
    scene['textures'] = [dict(name=r['name'], param=r['param'], pltt=r['pltt'], w=r['w'], h=r['h']) for r in tex_rows]
    scene['cues'] = dict(full=cues(work), short=cues(work, True))
    json.dump(scene, open(f'{out}/scene.json', 'w'), indent=1)
    for f in os.listdir(out):
        if f.endswith('.mat.json'): os.replace(f'{out}/{f}', f'{work}/tmp/{f}')          # (kept out of the data folder)
    tot = sum(os.path.getsize(f'{out}/{f}') for f in scene['files'])
    print(f"{len(scene['files'])} files, {tot} B; short timeline {len(tl)} B ({stats}); cues {len(scene['cues']['full'])} / {len(scene['cues']['short'])}")
    for s in scene['shots']:
        b = sum(os.path.getsize(f"{out}/{scene['files'][scene['models'][m]['file']]}") + os.path.getsize(f"{out}/{scene['files'][scene['models'][m]['anims'][s['name']]['file']]}") for m in s['models'])
        print(f"  {s['name']}: models + animations {b} B, timeline {sizes[s['name']]} B")

if __name__ == '__main__':
    main(os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]))
