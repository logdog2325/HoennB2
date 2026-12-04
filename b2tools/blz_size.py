"""The compressed size dsd gives an overlay, worked out without building a ROM (rayquaza3d, 2026-12-03).

dsd compresses overlays as the original tool did (backward LZ, "BLZ"): from the end of the file, greedy longest match
(3-18 bytes, at a distance of 3-0x1002, never overlapping its source), one flag byte for eight tokens; then the start
of the file stays uncompressed from the first token at which (compressed bytes so far + bytes not yet compressed) is
below the size of the whole file compressed. The file is that, padded to 4 bytes, plus an 8-byte footer.

Checked against the ROMs themselves: `python3 blz_size.py ROM.nds` decompresses every compressed overlay of a ROM and
compares this size (and the uncompressed start's length) with the ROM's. 2026-12-03: all 332 + 332 compressed overlays
of Emerald v4.1 and Sapphire v21.1 agree, and Ruby v21.1's.

  python3 blz_size.py ROM.nds             # the self-check
  python3 blz_size.py arm9_ovNNN.bin      # an uncompressed overlay's compressed size
"""
import sys, struct

def decompress(d):
    enc, inc = struct.unpack_from('<2I', d, len(d) - 8)
    if inc == 0: return bytes(d)
    out = bytearray(d) + bytearray(inc); src = len(d) - (enc >> 24); dst = len(d) + inc; stop = len(d) - (enc & 0xFFFFFF)
    while src > stop:
        src -= 1; flags = out[src]
        for _ in range(8):
            if src <= stop: break
            if flags & 0x80:
                src -= 2; v = out[src + 1] << 8 | out[src]
                for _ in range((v >> 12) + 3): dst -= 1; out[dst] = out[dst + (v & 0xFFF) + 3]
            else:
                src -= 1; dst -= 1; out[dst] = out[src]
            flags <<= 1
    return bytes(out)

def trace(raw_fwd):
    """[(compressed bytes written, bytes not yet compressed)] after each token."""
    raw = raw_fwd[::-1]; n = len(raw); i = 0; pak = 0; mask = 0; hist = [(0, n)]; index = {}; added = 0
    while i < n:
        if mask == 0: pak += 1; mask = 8
        mask -= 1; best = 2
        while added + 3 <= i:
            index.setdefault(raw[added:added + 3], []).append(added); added += 1
        c = index.get(raw[i:i + 3])
        if c:
            lim = min(18, n - i)
            for p in reversed(c):
                dist = i - p
                if dist > 0x1002: break
                l = 3; m = min(lim, dist)
                while l < m and raw[i + l] == raw[p + l]: l += 1
                if l > best:
                    best = l
                    if l == 18: break
        if best > 2: i += best; pak += 2
        else: i += 1; pak += 1
        hist.append((pak, n - i))
    return hist

def layout(raw):
    """-> (compressed file size, bytes left uncompressed at the start)"""
    hist = trace(raw); full = hist[-1][0]
    t = next((t for t in range(1, len(hist)) if sum(hist[t]) < full), len(hist) - 1)
    return ((sum(hist[t]) + 3) & ~3) + 8, hist[t][1]

def size(raw):
    return layout(raw)[0]

def rom_overlays(path):
    """[(overlay id, compressed?, the file's bytes)]"""
    rom = open(path, 'rb'); h = rom.read(0x60); oo, on = struct.unpack_from('<II', h, 0x50); fo, fs = struct.unpack_from('<II', h, 0x48)
    rom.seek(oo); ovt = rom.read(on); rom.seek(fo); fat = rom.read(fs); out = []
    for k in range(on // 32):
        e = struct.unpack_from('<8I', ovt, 32 * k); a, b = struct.unpack_from('<2I', fat, e[6] * 8); rom.seek(a)
        out.append((e[0], bool((e[7] >> 24) & 1), rom.read(b - a)))
    return out

if __name__ == '__main__':
    p = sys.argv[1]
    if open(p, 'rb').read(0x10)[0xC:0x10].isalnum() and p.endswith('.nds'):
        ok = bad = 0
        for ov, comp, d in rom_overlays(p):
            if not comp: continue
            raw = decompress(d); s, head = layout(raw)
            want_head = len(d) - (struct.unpack_from('<I', d, len(d) - 8)[0] & 0xFFFFFF)
            if (s, head) == (len(d), want_head): ok += 1
            else: bad += 1; print(f'overlay {ov}: the ROM has {len(d)} B (start {want_head}), this gives {s} B (start {head})')
        print(f'{ok} compressed overlays agree, {bad} differ'); sys.exit(1 if bad else 0)
    print(size(open(p, 'rb').read()))
