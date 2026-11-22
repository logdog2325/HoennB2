#!/usr/bin/env python3
"""The Safari battle's art (notes/SAFARI_BATTLE.md, look B): writes the decomp's include/hoennb2/safari_battle_art.h.

    python3 b2tools/safari_battle_art.py [OUT.h]     (default: external/pokebw2_new/include/hoennb2/safari_battle_art.h)

- The top screen's Safari box: pokeemerald graphics/battle_interface/healthbox_safari.png (Gen 3's own box, 104x38 of its
  128x64), on 13x5 tiles, with "SAFARI BALLS" and "Left:" in Black 2's small font (font 2) as Gen 3 prints them
  (battle_interface.c UpdateSafariBallsTextOnHealthbox / UpdateLeftNoOfBallsTextOnHealthbox); the number is printed by
  the scene from the digits strip (font 2, one 8x16 cell each, index 0 clear), right-aligned at SAFARI_BOX_NUMBER_RIGHT.
- The bottom screen's three new labels on Black 2's command screen (BALL on FIGHT's tag, POKéBLOCK on BAG's bar, GO NEAR on
  POKéMON's bar; RUN stays): windows on BG 6 (in front of the buttons' BG 4) in the labels' own colours. Each window covers
  the old letters with the tag's fill and draws the new label in Black 2's font 0, doubled one pixel to the right (the
  baked labels are bold); every other pixel is clear, so the button art shows through. The old letters' pixels come from
  a real frame of the command screen, screenshots/safari_battle/source/command_screen.png (Emerald NDS v3.1).
Palettes are 15-bit DS colours; tiles are 4bpp in the DS's order (two pixels a byte, low nibble first), as GFL_BitmapWrap
takes them."""
import os, sys
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import b2font  # noqa: E402

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'external', 'pokebw2_new', 'include', 'hoennb2',
                                                         'safari_battle_art.h')
EM = os.path.join(ROOT, 'external', 'pokeemerald', 'graphics')
SCREEN = os.path.join(ROOT, 'screenshots', 'safari_battle', 'source', 'command_screen.png')
F0, F2 = b2font.load(0), b2font.load(2)


def glyph(font, ch):
    d = font.d; fw, fh = d[font.pglp], d[font.pglp + 1]
    g = font.cmap.get(ord(ch), font.alter)
    cell = d[font.pglp + 8 + g * font.cellsize:font.pglp + 8 + (g + 1) * font.cellsize]
    bits = ''.join(format(b, '08b') for b in cell[3:])
    return [[int(bits[(y * fw + x) * 2:(y * fw + x) * 2 + 2], 2) for x in range(fw)] for y in range(fh)], cell[2]


def width(font, s):
    return sum(glyph(font, c)[1] for c in s)


def draw(idx, x, y, s, letter, shadow, font, bold=False):
    """Font pixels into an index array: 1 = letter, 2 = shadow (only over clear or letter-free pixels)."""
    for dx in ((0, 1) if bold else (0,)):
        cx = x + dx
        for ch in s:
            px, adv = glyph(font, ch)
            for gy, row in enumerate(px):
                for gx, v in enumerate(row):
                    X, Y = cx + gx, y + gy
                    if v and 0 <= X < idx.shape[1] and 0 <= Y < idx.shape[0]:
                        if v == 1 or idx[Y, X] not in (letter,):
                            idx[Y, X] = letter if v == 1 else shadow
            cx += adv


def c15(rgb):
    r, g, b = (int(v) >> 3 for v in rgb[:3])
    return r | (g << 5) | (b << 10)


def tiles(idx):
    """An index array (multiple of 8 each way) as DS 4bpp tiles, row by row, as u32 words."""
    h, w = idx.shape
    out = bytearray()
    for ty in range(h // 8):
        for tx in range(w // 8):
            t = idx[ty * 8:ty * 8 + 8, tx * 8:tx * 8 + 8]
            for row in t:
                for k in range(0, 8, 2):
                    out.append(int(row[k]) | (int(row[k + 1]) << 4))
    return [int.from_bytes(out[i:i + 4], 'little') for i in range(0, len(out), 4)]


def c_words(name, words):
    lines = [f'static const u32 {name}[{len(words)}] = {{']
    for i in range(0, len(words), 8):
        lines.append('    ' + ', '.join(f'0x{w:08x}' for w in words[i:i + 8]) + ',')
    return lines + ['};']


def c_pal(name, cols):
    cols = list(cols) + [0] * (16 - len(cols))
    return [f'static const u16 {name}[16] = {{', '    ' + ', '.join(f'0x{c:04x}' for c in cols) + ',', '};']


# ---- the Safari box ---------------------------------------------------------------------------------------------------------
hb = Image.open(os.path.join(EM, 'battle_interface', 'healthbox_safari.png'))
hb_idx = np.asarray(hb)[0:40, 0:104].astype(np.int32)
hb_pal = hb.getpalette()[:48]
box_cols = [tuple(hb_pal[i * 3:i * 3 + 3]) for i in range(16)]
used = sorted(set(hb_idx.flatten()) - {0})
# the box's own colours keep their indices (Gen 3's 16-colour palette); two free ones take the text
free = [i for i in range(1, 16) if i not in used]
TEXT, TEXT_SHADOW = free[0], free[1]
box_cols[TEXT] = (64, 64, 64)            # Gen 3's healthbox text: dark grey with a light shadow
box_cols[TEXT_SHADOW] = (216, 208, 176)
fill_idx = int(np.bincount(hb_idx[10:30, 20:80].flatten()).argmax())   # the cream inside
box = hb_idx.copy()
draw(box, 12, 4, 'SAFARI BALLS', TEXT, TEXT_SHADOW, F2)
draw(box, 52, 18, 'Left:', TEXT, TEXT_SHADOW, F2)
NUMBER_RIGHT, NUMBER_TOP = 94, 18
digits = np.zeros((16, 80), np.int32)
digit_width = []
for d in range(10):
    draw(digits, d * 8, 0, str(d), TEXT, TEXT_SHADOW, F2)
    digit_width.append(glyph(F2, str(d))[1])

# ---- the command screen's labels ------------------------------------------------------------------------------------------
scr = np.asarray(Image.open(SCREEN).convert('RGB')).astype(np.int32)
# (window x, y, w, h in tiles; the old letters' box in pixels; the new label; its centre x and top y)
LABELS = [
    ('Ball', (12, 11, 8, 2), (99, 89, 159, 103), 'BALL', 129, 88),
    ('Pokeblock', (0, 20, 9, 2), (20, 161, 60, 175), 'POKéBLOCK', 40, 160),
    ('GoNear', (23, 20, 9, 2), (188, 161, 250, 175), 'GO NEAR', 219, 160),
]
lab_cols = [(0, 0, 0)]
def lab_index(rgb):
    rgb = tuple(int(v) for v in rgb)
    if rgb not in lab_cols:
        lab_cols.append(rgb)
    assert len(lab_cols) <= 16, 'the labels need more than 15 colours'
    return lab_cols.index(rgb)
labels = []
for name, (tx, ty, tw, th), (x0, y0, x1, y1), text, cx, cy in LABELS:
    win = np.zeros((th * 8, tw * 8), np.int32)
    region = scr[y0:y1, x0:x1].reshape(-1, 3)
    cols, counts = np.unique(region, axis=0, return_counts=True)
    order = np.argsort(-counts)
    fill = tuple(int(v) for v in cols[order[0]])
    sat = [tuple(int(v) for v in cols[i]) for i in order if int(cols[i].max()) - int(cols[i].min()) > 60]
    letter, shadow = sat[0], (sat[1] if len(sat) > 1 else tuple(v // 2 for v in sat[0]))
    fi, li, si = lab_index(fill), lab_index(letter), lab_index(shadow)
    for y in range(y0, y1):
        for x in range(x0, x1):
            if tuple(int(v) for v in scr[y, x]) != fill:
                win[y - ty * 8, x - tx * 8] = fi           # an old letter's pixel: the tag's fill over it
    draw(win, cx - width(F0, text) // 2 - tx * 8, cy - ty * 8, text, li, si, F0, bold=True)
    labels.append((name, tx, ty, tw, th, win))

# ---- the header ---------------------------------------------------------------------------------------------------------------
L = ['#ifndef POKEBW2_HOENNB2_SAFARI_BATTLE_ART_H', '#define POKEBW2_HOENNB2_SAFARI_BATTLE_ART_H', '',
     '// Generated by HoennB2 b2tools/safari_battle_art.py (notes/SAFARI_BATTLE.md): edit that instead. Gen 3\'s Safari box',
     '// (pokeemerald graphics/battle_interface/healthbox_safari.png) with Black 2\'s small font, its digits, and the command',
     '// screen\'s three new labels. 4bpp DS tiles as u32 words, 15-bit palettes', '',
     '#include "types.h"', '',
     f'#define SAFARI_BOX_TILE_W {13}', f'#define SAFARI_BOX_TILE_H {5}',
     f'#define SAFARI_BOX_NUMBER_RIGHT {NUMBER_RIGHT}', f'#define SAFARI_BOX_NUMBER_TOP {NUMBER_TOP}',
     f'#define SAFARI_DIGITS_TILE_W {10}', f'#define SAFARI_DIGITS_TILE_H {2}', '']
L += c_pal('sSafariBoxPalette', [c15(c) for c in box_cols])
L += c_words('sSafariBoxChars', tiles(box))
L += c_words('sSafariDigitChars', tiles(digits))
L += ['static const u8 sSafariDigitWidth[10] = { ' + ', '.join(str(w) for w in digit_width) + ' };', '']
L += c_pal('sSafariLabelPalette', [c15(c) for c in lab_cols])
L += ['', '// The labels\' windows on BG 6: tile x, y, width, height', 'typedef struct {', '    u8 x, y, w, h;',
      '    const u32 *chars;', '} SafariLabelArt;', '']
for name, tx, ty, tw, th, win in labels:
    L += c_words(f'sSafariLabel{name}Chars', tiles(win))
L += ['', f'static const SafariLabelArt sSafariLabels[{len(labels)}] = {{']
for name, tx, ty, tw, th, win in labels:
    L.append(f'    {{ {tx}, {ty}, {tw}, {th}, sSafariLabel{name}Chars }},')
L += ['};', '', '#endif // POKEBW2_HOENNB2_SAFARI_BATTLE_ART_H', '']
open(OUT, 'w').write('\n'.join(L))
# a preview of both pictures, for review (not used by the build)
prev = os.environ.get('SAFARI_ART_PREVIEW')
if prev:
    pal = np.array(box_cols + [(0, 0, 0)] * (16 - len(box_cols)), np.uint8)
    Image.fromarray(pal[box]).resize((416, 160), Image.NEAREST).save(prev + '_box.png')
    lp = np.array(lab_cols + [(255, 0, 255)] * (16 - len(lab_cols)), np.uint8)
    out = scr.copy().astype(np.uint8)
    for name, tx, ty, tw, th, win in labels:
        sub = out[ty * 8:ty * 8 + th * 8, tx * 8:tx * 8 + tw * 8]
        m = win > 0
        sub[m] = lp[win][m]
    Image.fromarray(out).resize((512, 384), Image.NEAREST).save(prev + '_labels.png')
print('safari_battle_art:', OUT, f'box {len(tiles(box)) * 4} B, digits {len(tiles(digits)) * 4} B,',
      'labels', ', '.join(f'{n} {tw}x{th}' for n, tx, ty, tw, th, w in labels), f'{len(lab_cols)} label colours')
