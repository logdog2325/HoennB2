"""Minimal BCH (H3D, XY/ORAS) reader: relocations, models (bones, meshes, triangles), textures, animations.
Layout after Ohana3DS Rebirth's BCH.cs (gdkchan, GPL)."""
import struct

def container(d):
    """'PC'/'PT'/'PB'/... packs: 2-char magic, u16 count, u32 offsets[count+1]."""
    magic = d[:2].decode('latin1'); n = struct.unpack_from('<H', d, 2)[0]
    offs = struct.unpack_from('<%dI' % (n + 1), d, 4)
    return magic, [d[offs[i]:offs[i + 1]] for i in range(n)]

def pica(d, off, words):
    """{register: [values]} from a PICA200 command list."""
    regs = {}
    p, end = off, off + words * 4
    while p + 8 <= end:
        param, hdr = struct.unpack_from('<II', d, p); p += 8
        reg = hdr & 0xFFFF; extra = (hdr >> 20) & 0x7FF; consec = hdr >> 31
        vals = [param] + [struct.unpack_from('<I', d, p + 4 * k)[0] for k in range(extra)]
        p += 4 * extra
        if extra & 1: p += 4
        for k, v in enumerate(vals):
            regs.setdefault(reg + (k if consec else 0), []).append(v)
    return regs

class BCH:
    def __init__(self, data):
        d = bytearray(data); assert d[:3] == b'BCH', d[:4]
        self.bc = d[4]
        o = 8
        u = lambda: struct.unpack_from('<I', d, o)[0]
        f = list(struct.unpack_from('<4I', d, 8)); o = 24
        if self.bc > 0x20: ext = struct.unpack_from('<I', d, o)[0]; o += 4
        else: ext = 0
        rel = struct.unpack_from('<I', d, o)[0]; o += 4
        main, strt, gpu, data_ = f
        n_len = 6 if self.bc <= 0x20 else 7
        lens = struct.unpack_from('<%dI' % n_len, d, o)
        rel_len = lens[4] if self.bc > 0x20 else lens[3] if False else None
        # lengths: main, string, gpu, data, [ext], reloc, ...
        if self.bc > 0x20: rel_len = lens[5]
        else: rel_len = lens[4]
        self.main, self.strt, self.gpu, self.dataoff = main, strt, gpu, data_
        for q in range(rel, rel + rel_len, 4):
            v = struct.unpack_from('<I', d, q)[0]
            off = v & 0x1FFFFFF; fl = v >> 25
            if fl == 0: a = off * 4 + main; struct.pack_into('<I', d, a, (struct.unpack_from('<I', d, a)[0] + main) & 0xFFFFFFFF)
            elif fl == 1: a = off + main; struct.pack_into('<I', d, a, (struct.unpack_from('<I', d, a)[0] + strt) & 0xFFFFFFFF)
            elif fl == 2: a = off * 4 + main; struct.pack_into('<I', d, a, (struct.unpack_from('<I', d, a)[0] + gpu) & 0xFFFFFFFF)
            elif fl == 0xC: a = off * 4 + main; struct.pack_into('<I', d, a, (struct.unpack_from('<I', d, a)[0] + data_) & 0xFFFFFFFF)
        self.d = bytes(d)
        names = ['models', 'materials', 'shaders', 'textures', 'luts', 'lights', 'cameras', 'fogs', 'skel_anims',
                 'mat_anims', 'vis_anims', 'light_anims', 'cam_anims', 'fog_anims', 'scene']
        self.content = {}
        for i, nm in enumerate(names):
            t, n, nmo = struct.unpack_from('<3I', self.d, main + 12 * i)
            self.content[nm] = [struct.unpack_from('<I', self.d, t + 4 * k)[0] for k in range(n)]
    def u32(self, a): return struct.unpack_from('<I', self.d, a)[0]
    def cstr(self, a):
        if a == 0 or a >= len(self.d): return None
        e = self.d.index(b'\0', a); return self.d[a:e].decode('latin1')
    def models(self):
        out = []
        for a in self.content['models']:
            d = self.d; p = a
            flags, sscale, silmat = struct.unpack_from('<BBH', d, p); p += 4 + 48
            mat_t, mat_n, mat_nm, vtx_t, vtx_n = struct.unpack_from('<5I', d, p); p += 20 + 0x28
            sk_t, sk_n, sk_nm, vis_o, vis_n, name_p = struct.unpack_from('<6I', d, p)
            name = self.cstr(name_p)
            meshes = []
            for i in range(vtx_n):
                q = vtx_t + i * 0x38
                mat, mflags, node, prio, vsh_o, vsh_n, face_o, face_n = struct.unpack_from('<HHHH4I', d, q)
                faces = []
                for fi in range(face_n):
                    b = face_o + fi * 0x34
                    skin, nn = struct.unpack_from('<HH', d, b)
                    nodes = struct.unpack_from('<%dH' % nn, d, b + 4)
                    fo, fw = struct.unpack_from('<II', d, b + 0x2C)
                    regs = pica(d, fo, fw)
                    nidx = regs.get(0x228, [0])[0]
                    prim = (regs.get(0x25E, [0])[0] >> 8) & 3
                    faces.append((skin, len(nodes), nidx, prim))
                meshes.append(dict(mat=mat, sil=bool(mflags & 1) if self.bc != 8 else False, node=node, faces=faces))
            out.append(dict(name=name, bones=sk_n, meshes=meshes, materials=mat_n))
        return out
    def textures(self):
        out = []
        for a in self.content['textures']:
            co, cw = struct.unpack_from('<II', self.d, a)
            name = self.cstr(self.u32(a + 8 + 0x14))
            regs = pica(self.d, co, cw)
            dim = regs.get(0x82, [0])[0]; fmt = regs.get(0x8E, [None])[0]
            out.append((name, dim >> 16, dim & 0xFFFF, fmt))
        return out
    def anims(self):
        out = []
        for kind in ('skel_anims', 'mat_anims', 'vis_anims'):
            for a in self.content[kind]:
                name = self.cstr(self.u32(a)); fl = self.u32(a + 4)
                frames = struct.unpack_from('<f', self.d, a + 8)[0]
                ntracks = self.u32(a + 16)
                out.append((kind, name, frames, ntracks))
        return out
