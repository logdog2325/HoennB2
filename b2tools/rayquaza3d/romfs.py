"""Read the ORAS .cci in place: NCSD -> partition 0 NCCH -> RomFS level 3 -> file table. No copies."""
import struct, sys, os
CCI = os.path.expanduser('~/Desktop/Pokemon Omega Ruby (USA) (En,Ja,Fr,De,Es,It,Ko) (Rev 2).cci')
MU = 0x200

class RomFS:
    def __init__(self, path=CCI):
        self.f = open(path, 'rb')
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

if __name__ == '__main__':
    r = RomFS()
    print('nocrypto', r.nocrypto, 'files', len(r.files))
    big = sorted(r.files.items(), key=lambda kv: -kv[1][1])[:25]
    for p, (a, ln) in big: print(f'{ln/1e6:9.1f} MB  {p}')
