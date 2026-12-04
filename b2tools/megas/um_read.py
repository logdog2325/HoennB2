"""Ultra Moon's battle-effect resources, read in place from the user's dump (never copied into git): the files the Mega
Evolution animation (megas_anim.py) takes its textures from. Vendored from SisterProjectB's b2tools/um/ (the same author's
sister project; romfs.py, garc.py, adbfile.py, lzfast.py, and um_effects.py's SPBD texture reader), put in one file.

fetch(rid, caches, dump, keep): resource rid of a/0/8/7 (LZ11 undone): from the first cache folder that has it
(a{rid}.bin files named a087_<rid>.bin, as SisterProjectB's work/zanim/um_cache/), else from the dump (a decrypted .cci /
.3ds path, or "adb:<path on the handheld>" read over USB in place, 1 MiB at a time), and then kept in `keep` (a
git-ignored work folder) for the next build. spbd(data): the textures of an SPBD particle file."""
import os, shlex, struct, subprocess
from collections import OrderedDict

RES = '/a/0/8/7'
MU = 0x200


# ---- the dump: a file on the Mac or on the handheld (SisterProjectB adbfile.py) -------------------------------------------
BLOCK = 1 << 20

class AdbFile:
    def __init__(self, path, cache_blocks=256, serial=None):
        self.path, self.pos = path, 0
        self.adb = ['adb'] + (['-s', serial] if serial else [])
        self.cache, self.limit = OrderedDict(), cache_blocks
        out = subprocess.run(self.adb + ['shell', 'stat -c %s ' + shlex.quote(path)],
                             capture_output=True, text=True, check=True).stdout.strip()
        self.size = int(out)

    def _fetch(self, first, count):
        cmd = f'dd if={shlex.quote(self.path)} bs={BLOCK} skip={first} count={count} 2>/dev/null'
        data = subprocess.run(self.adb + ['exec-out', cmd], capture_output=True, check=True).stdout
        for k in range(count):
            self._put(first + k, data[k * BLOCK:(k + 1) * BLOCK])

    def _put(self, i, b):
        self.cache[i] = b; self.cache.move_to_end(i)
        while len(self.cache) > self.limit: self.cache.popitem(last=False)

    def seek(self, off, whence=0):
        self.pos = off if whence == 0 else self.pos + off if whence == 1 else self.size + off
        return self.pos

    def tell(self): return self.pos

    def read(self, n=-1):
        if n is None or n < 0: n = self.size - self.pos
        n = max(0, min(n, self.size - self.pos))
        if not n: return b''
        a, z = self.pos // BLOCK, (self.pos + n - 1) // BLOCK
        start = self.pos - a * BLOCK
        if z - a + 1 > self.limit // 2:          # big read: stream it, don't cache
            parts = []
            for i in range(a, z + 1, 64):
                cnt = min(64, z + 1 - i)
                cmd = f'dd if={shlex.quote(self.path)} bs={BLOCK} skip={i} count={cnt} 2>/dev/null'
                parts.append(subprocess.run(self.adb + ['exec-out', cmd], capture_output=True, check=True).stdout)
            self.pos += n
            return b''.join(parts)[start:start + n]
        i = a
        while i <= z:
            if i in self.cache: i += 1; continue
            j = i
            while j + 1 <= z and j + 1 not in self.cache and j + 1 - i < 64: j += 1
            self._fetch(i, j - i + 1); i = j + 1
        buf = b''.join(self.cache[k] for k in range(a, z + 1))
        self.pos += n
        return buf[start:start + n]

    def close(self): pass


def open_dump(path):
    if path.startswith('adb:'): return AdbFile(path[4:])
    return open(path, 'rb')


# ---- NCSD -> partition 0 NCCH -> RomFS level 3 -> file table (SisterProjectB romfs.py) -------------------------------------
class RomFS:
    def __init__(self, path):
        self.f = open_dump(path)
        f = self.f
        f.seek(0x100); assert f.read(4) == b'NCSD'
        f.seek(0x120); p0off, p0len = struct.unpack('<II', f.read(8))
        self.ncch = p0off * MU
        f.seek(self.ncch + 0x100); assert f.read(4) == b'NCCH'
        f.seek(self.ncch + 0x188); flags = f.read(8)
        self.nocrypto = bool(flags[7] & 4)
        f.seek(self.ncch + 0x1B0); roff, rlen = struct.unpack('<II', f.read(8))
        self.romfs = self.ncch + roff * MU
        f.seek(self.romfs); hdr = f.read(0x60)
        assert hdr[:4] == b'IVFC', hdr[:4]
        master = struct.unpack_from('<I', hdr, 8)[0]
        lvl3_bs = struct.unpack_from('<I', hdr, 0x4C)[0]
        bs = 1 << lvl3_bs
        self.l3 = self.romfs + ((0x60 + master + bs - 1) // bs) * bs
        f.seek(self.l3); h = struct.unpack('<10I', f.read(0x28))
        self.h = h
        self.dirmeta = (h[3], h[4]); self.filemeta = (h[7], h[8]); self.data = h[9]
        f.seek(self.l3 + h[3]); self.dm = f.read(h[4])
        f.seek(self.l3 + h[7]); self.fm = f.read(h[8])
        self.files = {}
        self._walk(0, '')
    def _walk(self, doff, path):
        dm = self.dm
        parent, sib, child, firstfile, nexthash, nlen = struct.unpack_from('<6I', dm, doff)
        name = dm[doff + 0x18: doff + 0x18 + nlen].decode('utf-16le')
        here = path + '/' + name if doff else ''
        fo = firstfile
        while fo != 0xFFFFFFFF:
            par, fsib, dataoff, datalen, nh, fnl = struct.unpack_from('<IIQQII', self.fm, fo)
            fname = self.fm[fo + 0x20: fo + 0x20 + fnl].decode('utf-16le')
            self.files[here + '/' + fname] = (self.l3 + self.data + dataoff, datalen)
            fo = fsib
        c = child
        while c != 0xFFFFFFFF:
            self._walk(c, here)
            c = struct.unpack_from('<I', dm, c + 4)[0]
    def read(self, path, off=0, n=None):
        a, ln = self.files[path]
        self.f.seek(a + off)
        return self.f.read(ln - off if n is None else n)


# ---- GARC (SisterProjectB garc.py) and LZ11 (lzfast.py) --------------------------------------------------------------------
class Garc:
    def __init__(self, rfs, path):
        self.r, self.path = rfs, path
        h = rfs.read(path, 0, 0x40)
        assert h[:4] == b'CRAG', h[:4]
        hsz, bom, ver, nsec, dataoff, fsize = struct.unpack_from('<IHHIII', h, 4)
        self.dataoff = dataoff
        p = hsz
        fato = rfs.read(path, p, 12); assert fato[:4] == b'OTAF'
        fsz, cnt = struct.unpack_from('<IH', fato, 4)
        offs = struct.unpack('<%dI' % cnt, rfs.read(path, p + 12, 4 * cnt))
        p += fsz
        fatb = rfs.read(path, p, 12); assert fatb[:4] == b'BTAF'
        bsz = struct.unpack_from('<I', fatb, 4)[0]
        blob = rfs.read(path, p + 12, bsz - 12)
        self.entries = []
        for o in offs:
            bits = struct.unpack_from('<I', blob, o)[0]
            subs = []; q = o + 4
            for b in range(32):
                if bits >> b & 1:
                    s, e, ln = struct.unpack_from('<III', blob, q); q += 12
                    subs.append((s, e, ln))
            self.entries.append(subs)
    def raw(self, i, sub=0):
        s, e, ln = self.entries[i][sub]
        return self.r.read(self.path, self.dataoff + s, ln)

    def size(self, i, sub=0): return self.entries[i][sub][2]
    def get(self, i, sub=0):
        d = self.raw(i, sub)
        return lz11(d) if d[:1] == b'\x11' else d

def lz11(d):
    if not d or d[0] != 0x11: return d
    size = d[1] | d[2] << 8 | d[3] << 16; p = 4
    if size == 0: size = struct.unpack_from('<I', d, 4)[0]; p = 8
    out = bytearray(); n_d = len(d)
    while len(out) < size and p < n_d:
        flags = d[p]; p += 1
        for b in range(8):
            if len(out) >= size or p >= n_d: break
            if flags & (0x80 >> b):
                ind = d[p] >> 4
                if ind == 0:
                    n = ((d[p] & 0xF) << 4 | d[p + 1] >> 4) + 0x11; disp = ((d[p + 1] & 0xF) << 8 | d[p + 2]) + 1; p += 3
                elif ind == 1:
                    n = ((d[p] & 0xF) << 12 | d[p + 1] << 4 | d[p + 2] >> 4) + 0x111; disp = ((d[p + 2] & 0xF) << 8 | d[p + 3]) + 1; p += 4
                else:
                    n = ind + 1; disp = ((d[p] & 0xF) << 8 | d[p + 1]) + 1; p += 2
                if disp >= n:
                    s = len(out) - disp; out += out[s:s + n]
                else:
                    for _ in range(n): out.append(out[-disp])
            else:
                out.append(d[p]); p += 1
    return bytes(out)


# ---- SPBD particle files' textures (SisterProjectB um_effects.py) --------------------------------------------------------
def _tiles(raw, w, h, bits):
    """One value per pixel (8 or 4 bits), stored as the 3DS does: 8x8 tiles, each in Z order."""
    from PIL import Image
    im = Image.new('L', (w, h)); px = im.load(); p = 0
    for ty in range(0, h, 8):
        for tx in range(0, w, 8):
            for i in range(64):
                x = (i & 1) | (i >> 1 & 2) | (i >> 2 & 4); y = (i >> 1 & 1) | (i >> 2 & 2) | (i >> 3 & 4)
                px[tx + x, ty + y] = raw[p + i] if bits == 8 else (raw[p + i // 2] >> 4 * (i & 1) & 15) * 17
            p += 64 if bits == 8 else 32
    return im


_ETC_MOD = ((2, 8), (5, 17), (9, 29), (13, 42), (18, 60), (24, 80), (33, 106), (47, 183))


def _etc1_block(v):
    """The 16 (r, g, b) of one 4x4 ETC1 block (a little-endian 64-bit word), indexed x * 4 + y."""
    flip, diff, t1, t2 = v >> 32 & 1, v >> 33 & 1, v >> 37 & 7, v >> 34 & 7
    if diff:
        a = [v >> s & 31 for s in (59, 51, 43)]
        b = [(c + ((v >> s & 7) ^ 4) - 4) & 31 for c, s in zip(a, (56, 48, 40))]
        base = [[c << 3 | c >> 2 for c in a], [c << 3 | c >> 2 for c in b]]
    else:
        base = [[(v >> s & 15) * 17 for s in (60, 52, 44)], [(v >> s & 15) * 17 for s in (56, 48, 40)]]
    out = []
    for i in range(16):
        x, y = i >> 2, i & 3
        second = (y >= 2) if flip else (x >= 2)
        m = _ETC_MOD[t2 if second else t1]
        d = (m[0], m[1], -m[0], -m[1])[(v >> (16 + i) & 1) << 1 | (v >> i & 1)]
        out.append(tuple(max(0, min(255, c + d)) for c in base[second]))
    return out


def _texels(raw, w, h, fmt):
    """An RGBA picture of one SPBD texture, or None for a format not known. Formats are named by their bits a pixel
    and checked by eye on Ultra Moon's own textures (hearts, padlocks, snowflakes, rays): 0x17 L8 and 0x15 L4 (a grey
    shape, opaque); 0x19 LA44 (high nibble the brightness, low the alpha); 0x1a LA88 (high byte brightness, low
    byte alpha); 0x1c RGBA5551; 0x1f RGB565; 0x1d RGBA8 (bytes A, B, G, R); 0x1e RGB8 (bytes B, G, R); 0x13 ETC1 and
    0x12 ETC1A4 (8 bytes of 4-bit alpha, column by column, before each block). All but ETC are 8x8 tiles in Z order;
    ETC tiles hold four 4x4 blocks (top left, top right, bottom left, bottom right)."""
    from PIL import Image
    c5 = lambda x: (x & 31) * 255 // 31
    unit = {0x17: (1, lambda b: (b[0],) * 3 + (255,)), 0x19: (1, lambda b: ((b[0] >> 4) * 17,) * 3 + ((b[0] & 15) * 17,)),
            0x1a: (2, lambda b: (b[1],) * 3 + (b[0],)), 0x1d: (4, lambda b: (b[3], b[2], b[1], b[0])),
            0x1e: (3, lambda b: (b[2], b[1], b[0], 255)),
            0x1c: (2, lambda b: (lambda q: (c5(q >> 11), c5(q >> 6), c5(q >> 1), 255 * (q & 1)))(b[0] | b[1] << 8)),
            0x1f: (2, lambda b: (lambda q: (c5(q >> 11), (q >> 5 & 63) * 255 // 63, c5(q), 255))(b[0] | b[1] << 8))}
    im = Image.new('RGBA', (w, h)); px = im.load(); p = 0
    if fmt in (0x12, 0x13):
        alpha = fmt == 0x12
        if len(raw) < w * h // (1 if alpha else 2): return None
        for ty in range(0, h, 8):
            for tx in range(0, w, 8):
                for bx, by in ((0, 0), (4, 0), (0, 4), (4, 4)):
                    a = struct.unpack_from('<Q', raw, p)[0] if alpha else None
                    for i, c in enumerate(_etc1_block(struct.unpack_from('<Q', raw, p + 8 * alpha)[0])):
                        px[tx + bx + (i >> 2), ty + by + (i & 3)] = c + ((a >> 4 * i & 15) * 17 if alpha else 255,)
                    p += 16 if alpha else 8
        return im
    if fmt == 0x15:
        if len(raw) < w * h // 2: return None
        g = _tiles(raw, w, h, 4); return Image.merge('RGBA', (g, g, g, Image.new('L', (w, h), 255)))
    if fmt not in unit or len(raw) < w * h * unit[fmt][0]: return None
    n, f = unit[fmt]
    for ty in range(0, h, 8):
        for tx in range(0, w, 8):
            for i in range(64):
                px[tx + ((i & 1) | (i >> 1 & 2) | (i >> 2 & 4)), ty + ((i >> 1 & 1) | (i >> 2 & 2) | (i >> 3 & 4))] = f(raw[p:p + n])
                p += n
    return im


def spbd(d, rgba=False):
    """A particle file: (emitter set name, [(emitter number, width, height, format code, picture)]). Each emitter's
    texture record sits at +0x40 (width, height) and +0xa8 (size once decoded, format code, stored size, offset into
    the file's texture block); emitters share textures, each is returned once. Every format seen in Ultra Moon's
    particle files is decoded (see _texels). The pictures are mode L, the shape (brightness times alpha; the emitter
    gives the colour), or RGBA with rgba=True; None for a texture whose size does not fit its format."""
    from PIL import ImageChops
    assert d[:4] == b'SPBD'
    names_at, tex_at, tex_size = struct.unpack_from('<III', d, 0x10)
    n = struct.unpack_from('<I', d, 0x58)[0]
    name = d[names_at:d.index(b'\0', names_at)].decode('latin1')
    out, seen = [], set()
    for i in range(n):
        o = struct.unpack_from('<I', d, 0x64 + 8 * i)[0]
        w, h = struct.unpack_from('<HH', d, o + 0x40)
        full, fmt, size, off = struct.unpack_from('<IIII', d, o + 0xa8)
        if not size or (off, size) in seen or off + size > tex_size: continue
        seen.add((off, size))
        raw = d[tex_at + off:tex_at + off + size]
        if fmt in (0x15, 0x17) and not rgba:                           # grey already: kept exactly as before
            im = _tiles(raw, w, h, 4 if fmt == 0x15 else 8) if size == w * h // (2 if fmt == 0x15 else 1) else None
        else:
            im = _texels(raw, w, h, fmt)
            if im is not None and not rgba: im = ImageChops.multiply(im.convert('L'), im.getchannel('A'))
        out.append((i, w, h, fmt, im))
    return name, out


def fetch(rid, caches, dump=None, keep=None):
    """Resource rid of a/0/8/7, LZ11 undone: from a cache folder, else from the dump (then kept in `keep`)."""
    name = f'a087_{rid}.bin'
    for c in caches:
        p = os.path.join(c, name)
        if c and os.path.exists(p): return open(p, 'rb').read()
    if not dump:
        raise SystemExit(f'Ultra Moon resource {rid} ({name}): in none of {caches} and no dump given (the user\'s '
                         f'Ultra Moon .cci, or "adb:<path>" on the handheld plugged in)')
    if (dump, RES) not in _G:
        _G[(dump, RES)] = Garc(RomFS(dump), RES)
    d = _G[(dump, RES)].get(rid)
    if keep:
        os.makedirs(keep, exist_ok=True)
        open(os.path.join(keep, name), 'wb').write(d)
    return d


_G = {}
