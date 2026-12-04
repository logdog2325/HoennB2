"""The Mega touch button (the shared module, b2tools/megas/; megas_touch.c has the code): SisterProjectB's (its
b2tools/patches/touch_buttons.py and src/code/touch_buttons.c, notes/MEGAS_ZMOVES.md section 8; commits 6ad82a5 the
pearl-white look, d1c91af the button back after a refused move), its Mega part only.

One button in the bottom left corner of the move screen (80 x 48, the mirror of the Back button), shown when this
Pokémon may Mega Evolve (megas.c Megas_May); a tap calls Megas_Toggle, what Y calls, and the button is lit while the
choice's bit is set. Its frame is Black 2's own Back button, read from the game when the ROM is built (battle graphics
archive a/0/1/1: characters 0x166, the move screen's map 0x169) and given our colours; the small Mega symbol and the
label are drawn here. No Black 2 picture is kept in git: data_header() writes the drawing into the build's work folder.
Off and lit differ only in the palette (lower-screen BG palette 14: all zero in Black 2's palette file 0x168, used by
none of the move and target screens' maps; check_arc() asserts both on the ROM being built).

    arc = the list of a/0/1/1's files (narcio.load(files, 11))
    check_arc(arc) -> [problems]; data_header(path, arc) writes megas_touch_data.h (tiles and the two palettes)."""
import struct

ARC_BTLV, F_CHARS, F_PALETTE, F_MAP = 11, 0x166, 0x168, 0x169
MAPS = (0x169, 0x16a, 0x174, 0x175, 0x176, 0x17b)  # the move and target screens' maps (none may use our palette)
BACK_TILE = (54, 18)                        # the Back button in the move screen's 64 x 64 map: 10 x 6 tiles
W, H = 80, 48
TILE_X, TILE_Y, TILES_W, TILES_H = 0, 18, 10, 6     # where ours goes on the lower screen (BG 6, in tiles)
PALETTE_ROW = 14                            # lower-screen BG palette 14
# Our colour numbers. 1-7 are the frame's (from the Back button's own: its numbers on the left)
FRAME = {0: 0, 1: 1, 5: 2, 3: 3, 13: 4, 14: 5, 15: 6, 2: 7, 7: 7}
BAND = 7                                    # the band's inside (the Back button's arrow is taken out)
BAND_ROWS = range(17, 31)
TEXT = 8

SYMBOL_MEGA = """
.........ww......
........wkkw.....
......wwkkkw.....
....wwkkkkkw.....
...wkkkykkkw.....
..wkkkyyykkw.....
.wkkkkkkkkkkw....
.wklllkkkkkkkw...
wkklllgggkkkkkw..
wkkkkkgggggkkkkw.
wkccckkkkggggkkw.
wkccccckkkkggkkkw
.wkkkcccbkkkkkkkw
..wkkkkcbbbkkkkkw
...wkkkkkbbbbbkkw
....wkkkkkkbbbbkw
.....wkkkvvvvkkw.
......wkkkvvkkw..
.......wkkkkkw...
.......wkkkkw....
........wkkw.....
.......wkkw......
......wkkkw......
.....wkwkkkw.....
.....wkkwkkw.....
.....wkkkkkw.....
......wkkkw......
.......www.......
"""
# symbol letter -> colour number (k is the frame's black)
KEY_MEGA = {'.': 0, 'k': 1, 'w': 9, 'y': 10, 'l': 11, 'g': 12, 'c': 13, 'b': 14, 'v': 15}
FONT = {  # 5 x 7
    'M': '10001 11011 10101 10101 10001 10001 10001', 'E': '11111 10000 10000 11110 10000 10000 11111',
    'G': '01110 10001 10000 10111 10001 10001 01110', 'A': '01110 10001 10001 11111 10001 10001 10001',
}
SYMBOL_AT, LABEL, LABEL_AT = (12, 10), 'MEGA', (36, 21)
_SYM_MEGA = [(248, 248, 248), (248, 208, 56), (168, 224, 64), (64, 208, 96), (48, 200, 216), (64, 112, 240),
             (152, 96, 224)]
# 16 colours each: 0 clear, 1 black, 2-3 the grid, 4-6 the frame (dark to bright), 7 the band, 8 the label, 9-15 symbol.
# Ultra Moon's button is pearl white with a pale rainbow sheen (Battle_MegaButton_01): a silver-white frame
PALETTES = [
    [(0, 0, 0), (32, 32, 32), (40, 40, 40), (56, 56, 56), (88, 88, 112), (160, 160, 192), (240, 240, 255),
     (32, 32, 32), (232, 240, 248)] + _SYM_MEGA,
    [(0, 0, 0), (32, 32, 32), (96, 96, 120), (136, 136, 168), (160, 160, 192), (240, 240, 255),
     (255, 255, 255), (224, 232, 248), (48, 48, 80)] + _SYM_MEGA,
]


def _section(d, magic):
    o = 0x10
    while o < len(d):
        n = struct.unpack_from('<I', d, o + 4)[0]
        if d[o:o + 4] == magic: return d[o:o + n]
        o += n
    raise KeyError(magic)


def frame(arc):
    """The Back button's 80 x 48 drawing in our colour numbers, from the game's own files (arc: the list of
    archive 11's files)."""
    chars = _section(arc[F_CHARS], b'RAHC')[0x20:]
    s = _section(arc[F_MAP], b'NRCS')
    w, h, _, _, n = struct.unpack_from('<HHHHI', s, 8)
    assert (w, h, n) == (512, 512, 8192), (w, h, n)
    cells = struct.unpack_from('<4096H', s, 20)             # four 32 x 32 blocks: top left, top right, bottom ...
    out = [[0] * W for _ in range(H)]
    for ty in range(TILES_H):
        for tx in range(TILES_W):
            mx, my = BACK_TILE[0] + tx, BACK_TILE[1] + ty
            e = cells[(my // 32 * 2 + mx // 32) * 1024 + my % 32 * 32 + mx % 32]
            t = chars[(e & 0x3ff) * 32:(e & 0x3ff) * 32 + 32]
            for i in range(64):
                x, y = i % 8, i // 8
                v = t[i // 2] >> 4 if i & 1 else t[i // 2] & 15
                if e & 0x400: x = 7 - x
                if e & 0x800: y = 7 - y
                assert v in FRAME, f'the Back button has a colour {v} this patch does not know'
                out[ty * 8 + y][tx * 8 + x] = FRAME[v]
    for y in BAND_ROWS:                                     # the band's inside: between the bright frame lines
        xs = [x for x in range(W) if out[y][x] in (4, 5, 6)]
        mid = [x for x in range(min(xs), max(xs)) if out[y][x] not in (4, 5, 6)]
        for x in mid: out[y][x] = BAND
    assert sum(r.count(BAND) for r in out) > 600 and out[2][13] == 1 and out[16][10] == 6, 'not the Back button'
    return out


def drawing(arc):
    """The button's 80 x 48 drawing (colour numbers)."""
    (sx, sy), (lx, ly) = SYMBOL_AT, LABEL_AT
    px = [r[:] for r in frame(arc)]
    rows = SYMBOL_MEGA.strip('\n').split('\n')
    assert len({len(r) for r in rows}) == 1
    for y, r in enumerate(rows):
        for x, ch in enumerate(r):
            if ch != '.': px[sy + y][sx + x] = KEY_MEGA[ch]
    for i, ch in enumerate(LABEL):
        for y, bits in enumerate(FONT[ch].split()):
            for x, b in enumerate(bits):
                if b == '1': px[ly + y][lx + 6 * i + x] = TEXT
    return px


def tiles(px):
    """BG characters, 4 bits a pixel, a row of tiles after another (a GFL bitmap's own order)."""
    out = bytearray()
    for ty in range(TILES_H):
        for tx in range(TILES_W):
            for y in range(8):
                r = px[ty * 8 + y][tx * 8:tx * 8 + 8]
                out += bytes(r[i] | r[i + 1] << 4 for i in range(0, 8, 2))
    return bytes(out)


def bgr555(c):
    return (c[0] >> 3) | (c[1] >> 3) << 5 | (c[2] >> 3) << 10


def data_header(path, arc):
    t = tiles(drawing(arc))
    with open(path, 'w') as f:
        f.write('/* generated by megas_touch.py (b2tools/megas/) from the ROM being built: do not edit */\n'
                f'#define TB_TILES_W {TILES_W}\n#define TB_TILES_H {TILES_H}\n#define TB_TILE_X {TILE_X}\n'
                f'#define TB_TILE_Y {TILE_Y}\n#define TB_PALETTE {PALETTE_ROW}\n')
        f.write(f'static const u8 kTiles[{len(t)}] = {{' + ','.join(map(str, t)) + '};\n')
        f.write('static const u16 kPalettes[2][16] = {'
                + ', '.join('{' + ','.join(str(bgr555(c)) for c in p) + '}' for p in PALETTES) + '};\n')
    return len(t)


def check_arc(arc):
    """What the button relies on in this ROM's a/0/1/1 -> [problems]: the Back button's frame as expected, lower-screen
    BG palette 14 empty in the palette file, none of the move and target maps using it."""
    bad = []
    try:
        px = drawing(arc)
        used = sorted({v for r in px for v in r})
        if max(used) >= 16 or len(tiles(px)) != TILES_W * TILES_H * 32: bad.append(f'drawing: colours {used}')
    except (AssertionError, KeyError, struct.error) as e:
        bad.append(f'the Back button: {e or "not as expected"}')
    pal = _section(arc[F_PALETTE], b'TTLP')[0x18:]
    row = pal[PALETTE_ROW * 32:PALETTE_ROW * 32 + 32]
    if row != bytes(32): bad.append(f'palette {PALETTE_ROW} is not empty in file {F_PALETTE:#x}: {row.hex()}')
    for f in MAPS:
        cells = struct.unpack_from('<4096H', _section(arc[f], b'NRCS'), 20)
        if PALETTE_ROW in {e >> 12 for e in cells}: bad.append(f'map {f:#x} uses palette {PALETTE_ROW}')
    return bad
