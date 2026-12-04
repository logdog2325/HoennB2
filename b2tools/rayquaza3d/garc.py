"""GARC reader over RomFS (in place) + LZ11 decompressor."""
import struct, sys
sys.path.insert(0, __import__('os').path.dirname(__file__))
from romfs import RomFS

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

def lz11(d, limit=None):
    if d[0] != 0x11: return d
    size = d[1] | d[2] << 8 | d[3] << 16; p = 4
    if size == 0: size = struct.unpack_from('<I', d, 4)[0]; p = 8
    if limit: size = min(size, limit)
    out = bytearray()
    while len(out) < size:
        flags = d[p]; p += 1
        for b in range(8):
            if len(out) >= size: break
            if flags & (0x80 >> b):
                ind = d[p] >> 4
                if ind == 0:
                    n = ((d[p] & 0xF) << 4 | d[p + 1] >> 4) + 0x11; disp = ((d[p + 1] & 0xF) << 8 | d[p + 2]) + 1; p += 3
                elif ind == 1:
                    n = ((d[p] & 0xF) << 12 | d[p + 1] << 4 | d[p + 2] >> 4) + 0x111; disp = ((d[p + 2] & 0xF) << 8 | d[p + 3]) + 1; p += 4
                else:
                    n = ind + 1; disp = ((d[p] & 0xF) << 8 | d[p + 1]) + 1; p += 2
                for _ in range(n): out.append(out[-disp])
            else:
                out.append(d[p]); p += 1
    return bytes(out)

if __name__ == '__main__':
    r = RomFS()
    g = Garc(r, '/a/0/0/8')
    print('entries', len(g.entries), 'multi-sub', sum(len(e) > 1 for e in g.entries))
    for i in range(0, 30):
        d = g.raw(i)
        dd = lz11(d, 64) if d[:1] == b'\x11' else d[:64]
        print(i, len(d), d[:1].hex(), dd[:4], dd[:16].hex())
