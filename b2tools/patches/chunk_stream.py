"""Map chunks stream in faster (map_polish 2026-11-22; notes/MAP_POLISH.md point 4, the chunk-streaming check).

Black 2 loads a 2x2 window of 32x32-tile chunks round the player; crossing a chunk's middle line swaps a row or column of
it, and each new chunk streams in streamerBufSize bytes per loader update (ov036 field_g3d_mapper.c
FieldG3DMapper_CreateMap: chunkConfig.streamerBufSize = 0x800; ov012 FieldChunk_UpdateStreamLoad, run on the field's
main and alternate frame: one update per 60 Hz frame) and is drawn - terrain and the buildings it places - only once
whole. Hoenn's chunks are bigger than Black 2's (median 45 KB vs 30 KB, largest 110 KB vs 61 KB), and on the Bike
(4 frames a tile) they came on screen before they had loaded: in DeSmuME, riding east from Route 117 into Mauville
(v3.2), the screen's top showed black and then Mauville's Gym and Game Corner appeared at once
(screenshots/map_polish, map_polish's bike test). STREAM bytes per update instead (a 110 KB chunk: 54 updates -> 14 at
0x2000), the same reads in bigger pieces; nothing else changes (the chunk buffer is allocated whole, read straight into).
Hardware: GFL_ArcToolReadRaw is a synchronous card read, so a frame that streams two chunks reads 16 KB instead of 4 KB
(~3 ms more at the DS card's speed): to be watched on a DS / melonDS for slowdown while biking."""
import os, struct

OV036 = 0x0217F600
AT = 0x0218463E                          # movs r0, #2 ; lsls r0, r0, #10  (0x800) -> movs r0, #8 (0x2000)
VANILLA, STREAM_SHIFTED = bytes.fromhex('0220'), 8      # Thumb movs r0, #imm8 = 0x20 | imm8 << 0 (little-endian: imm8, 0x20)
STREAM = STREAM_SHIFTED << 10


def apply_code(code):
    p = os.path.join(code, 'arm9_ov036.bin')
    d = bytearray(open(p, 'rb').read())
    o = AT - OV036
    cur = bytes(d[o:o + 2]); new = bytes([STREAM_SHIFTED, 0x20])
    assert cur in (VANILLA, new), f'ov036 {AT:#x}: {cur.hex()} (expected {VANILLA.hex()}: movs r0, #2)'
    assert d[o + 2:o + 4] == bytes.fromhex('8002'), f'ov036 {AT + 2:#x}: not lsls r0, r0, #10'
    d[o:o + 2] = new
    if os.path.islink(p): os.unlink(p)
    open(p + '.tmp', 'wb').write(d); os.replace(p + '.tmp', p)
    return f'chunk_stream: map chunks stream in {STREAM} B per update (Black 2: 2048)'
