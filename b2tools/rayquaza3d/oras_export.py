"""ORAS overworld model (MM pack: BCH + GF motion pack) -> JSON mesh/skeleton + PNG textures.

Reads a pack pulled from the user's own Omega Ruby dump by oras_pull.py. Decodes the BCH vertex buffers
(PICA attribute formats), index buffers, skeleton and ETC1 textures. Layout after Ohana3DS Rebirth / SPICA.
Usage: oras_export.py <pack.bin> <out_prefix>     (writes <out_prefix>.json, <out_prefix>_<tex>.png)
"""
import sys, struct, json, os
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bch import BCH, container

def cmds(d, off, words):
    p, end = off, off + words * 4; out = []
    while p + 8 <= end:
        pos = p
        param, hdr = struct.unpack_from('<II', d, p); p += 8
        reg = hdr & 0xFFFF; extra = (hdr >> 20) & 0x7FF; consec = hdr >> 31
        vals = [param] + [struct.unpack_from('<I', d, p + 4 * k)[0] for k in range(extra)]
        p += 4 * extra
        if extra & 1: p += 4
        for k, v in enumerate(vals): out.append((reg + (k if consec else 0), v, pos))
    return out

def reloc_flags(raw):
    """{file offset of a GPU-command word: relocation flag} for the data-section pointers (0x25..0x28)."""
    main, strt, gpu, data_ = struct.unpack_from('<4I', raw, 8)
    rel = struct.unpack_from('<I', raw, 28)[0]; rel_len = struct.unpack_from('<7I', raw, 32)[5]
    out = {}
    for q in range(rel, rel + rel_len, 4):
        v = struct.unpack_from('<I', raw, q)[0]
        if (v >> 25) >= 0x25: out[(v & 0x1FFFFFF) * 4 + gpu] = v >> 25
    return out

MOD = [(2, 8), (5, 17), (9, 29), (13, 42), (18, 60), (24, 80), (33, 106), (47, 183)]
def etc1(data, w, h):
    img = np.zeros((h, w, 3), np.uint8); p = 0
    def block(v, bx, by):
        hi, lo = v >> 32, v & 0xFFFFFFFF
        flip, diff = hi & 1, hi >> 1 & 1
        if diff:
            c1 = [hi >> 27 & 31, hi >> 19 & 31, hi >> 11 & 31]
            dl = [hi >> 24 & 7, hi >> 16 & 7, hi >> 8 & 7]
            c2 = [c + (x - 8 if x > 3 else x) for c, x in zip(c1, dl)]
            c1 = [(c << 3) | (c >> 2) for c in c1]; c2 = [((c & 31) << 3) | ((c & 31) >> 2) for c in c2]
        else:
            c1 = [(hi >> 28 & 15) * 17, (hi >> 20 & 15) * 17, (hi >> 12 & 15) * 17]
            c2 = [(hi >> 24 & 15) * 17, (hi >> 16 & 15) * 17, (hi >> 8 & 15) * 17]
        t = (hi >> 5 & 7, hi >> 2 & 7)
        for x in range(4):
            for y in range(4):
                i = x * 4 + y
                sub = (y >= 2) if flip else (x >= 2)
                k = (lo >> (i + 16) & 1) << 1 | (lo >> i & 1)
                m = MOD[t[sub]][k & 1] * (-1 if k & 2 else 1)
                c = c2 if sub else c1
                img[by + y, bx + x] = [min(255, max(0, cc + m)) for cc in c]
    for ty in range(0, h, 8):
        for tx in range(0, w, 8):
            for by, bx in ((0, 0), (0, 4), (4, 0), (4, 4)):
                block(struct.unpack_from('<Q', data, p)[0], tx + bx, ty + by); p += 8
    return img

def export(pack_path, prefix):
    mg, subs = container(open(pack_path, 'rb').read())
    raw = subs[0]; b = BCH(raw); d = b.d; rf = reloc_flags(raw)
    dataoff = b.dataoff
    # textures
    texnames = []
    for a in b.content['textures']:
        co, cw = struct.unpack_from('<II', d, a); name = b.cstr(b.u32(a + 8 + 0x14))
        regs = {r: v for r, v, _ in cmds(d, co, cw)}
        w, h, fmt = regs[0x82] >> 16, regs[0x82] & 0xFFFF, regs[0x8E]
        if fmt != 12: continue
        img = etc1(d[dataoff + regs[0x85]:], w, h)
        Image.fromarray(img).save(f'{prefix}_{name}.png'); texnames.append(name)
    a = b.content['models'][0]; p = a + 4 + 48
    mat_t, mat_n, mat_nm, vtx_t, vtx_n = struct.unpack_from('<5I', d, p); p += 20 + 0x28
    sk_t, sk_n, sk_nm, vis_o, vis_n, name_p = struct.unpack_from('<6I', d, p)
    bones = []
    for i in range(sk_n):
        q = sk_t + i * 100
        fl, par, _ = struct.unpack_from('<IhH', d, q); srt = struct.unpack_from('<9f', d, q + 8)
        bones.append(dict(name=b.cstr(b.u32(q + 92)), parent=par, scale=srt[0:3], rot=srt[3:6], trans=srt[6:9]))
    meshes = []
    for i in range(vtx_n):
        q = vtx_t + i * 0x38
        mat, mflags, node, prio, vo, vn, fo, fn = struct.unpack_from('<HHHH4I', d, q)
        cl = cmds(d, vo, vn); regs = {}
        uni = {}; cur = None
        for r, v, _ in cl:
            if r == 0x2C0: cur = v & 0xFF; uni.setdefault(cur, [])
            elif 0x2C1 <= r <= 0x2C8 and cur is not None: uni[cur].append(struct.unpack('<f', struct.pack('<I', v))[0])
            else: regs.setdefault(r, v)
        u7 = uni.get(7, [1, 0, 1, 1, 1, 0, 0, 1])
        pos_scale, wscale, uvscale = u7[3], u7[4], u7[7]
        posoff = uni.get(6, [0, 0, 0, 0])
        posoff = (posoff[3], posoff[2], posoff[1])
        fmtbits = regs[0x201] | regs[0x202] << 32
        mainperm = regs[0x2BB] | regs.get(0x2BC, 0) << 32
        perm = regs[0x204] | (regs[0x205] & 0xFFFF) << 32
        nattr = regs[0x205] >> 28; stride = regs[0x205] >> 16 & 0xFF
        vbase = dataoff + regs[0x203]
        layout = []; off = 0
        for k in range(nattr):
            slot = perm >> (4 * k) & 15
            f = fmtbits >> (4 * slot) & 15; typ, cnt = f & 3, (f >> 2) + 1
            size = (1, 1, 2, 4)[typ]
            if typ >= 2: off = (off + size - 1) // size * size
            layout.append((mainperm >> (4 * slot) & 15, typ, cnt, off)); off += size * cnt
        faces = []; maxidx = 0
        for fi in range(fn):
            bb = fo + fi * 0x34
            skin, nn = struct.unpack_from('<HH', d, bb); nodes = struct.unpack_from('<%dH' % nn, d, bb + 4)
            io, iw = struct.unpack_from('<II', d, bb + 0x2C)
            ic = cmds(d, io, iw)
            addr = next((v, pos) for r, v, pos in ic if r == 0x227); cnt = next(v for r, v, _ in ic if r == 0x228)
            is16 = rf.get(addr[1], 0x27) == 0x27
            idx = np.frombuffer(d, '<u2' if is16 else 'u1', cnt, dataoff + (addr[0] & 0x7FFFFFFF)).astype(int)
            faces.append((skin, nodes, idx)); maxidx = max(maxidx, int(idx.max()))
        nv = maxidx + 1
        vb = np.frombuffer(d, 'u1', nv * stride, vbase).reshape(nv, stride)
        attr = {}
        for sem, typ, cnt, off in layout:
            dt = ('i1', 'u1', '<i2', '<f4')[typ]; size = (1, 1, 2, 4)[typ]
            attr[sem] = np.ascontiguousarray(vb[:, off:off + size * cnt]).view(dt).reshape(nv, cnt).astype(float)
        pos = attr[0] * pos_scale + np.array(posoff); nrm = attr.get(1); uv = attr.get(4)
        # per-vertex bone ids: local indices -> node ids of the face group that uses the vertex
        bid = np.zeros((nv, 4), int); bw = np.zeros((nv, 4)); tris = []
        for skin, nodes, idx in faces:
            nodes = np.array(nodes)
            used = np.unique(idx)
            if 7 in attr:
                li = attr[7][used].astype(int); c = li.shape[1]
                bid[used, :c] = nodes[np.clip(li, 0, len(nodes) - 1)]
                bw[used, :c] = attr[8][used] * wscale if 8 in attr else np.eye(4)[0, :c]
            else:
                bid[used, 0] = nodes[0]; bw[used, 0] = 1
            tris += idx.reshape(-1, 3).tolist()
        meshes.append(dict(material=mat, pos=pos.round(4).tolist(), nrm=nrm.round(4).tolist(), uv=uv.round(5).tolist(),
                           bone=bid.tolist(), weight=bw.round(4).tolist(), tris=tris))
        print(f'  mesh {i}: mat {mat}, {nv} verts, {len(tris)} tris, layout {layout}, stride {stride}')
    json.dump(dict(name=b.cstr(name_p), bones=bones, meshes=meshes, textures=texnames), open(prefix + '.json', 'w'))
    if len(subs) > 1: open(prefix + '_motion.bin', 'wb').write(subs[1])

def export_skeleton(pack_path, out_json):
    """Only the skeleton of a model pack (used for the battle models: their bind pose is needed to retarget
    battle motions onto the field rigs)."""
    mg, subs = container(open(pack_path, 'rb').read()); b = BCH(subs[0]); d = b.d
    p = b.content['models'][0] + 4 + 48 + 20 + 0x28
    sk_t, sk_n = struct.unpack_from('<II', d, p); bones = []
    for i in range(sk_n):
        q = sk_t + i * 100
        fl, par, _ = struct.unpack_from('<IhH', d, q); srt = struct.unpack_from('<9f', d, q + 8)
        bones.append(dict(name=b.cstr(b.u32(q + 92)), parent=par, scale=srt[0:3], rot=srt[3:6], trans=srt[6:9]))
    json.dump(dict(bones=bones), open(out_json, 'w'))
    print(out_json, sk_n, 'bones')

if __name__ == '__main__':
    if sys.argv[1] == '--skeleton': export_skeleton(sys.argv[2], sys.argv[3])
    else: export(sys.argv[1], sys.argv[2])
