import struct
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
