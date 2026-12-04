#!/usr/bin/env python3
"""Ruby/Sapphire-outfit recolours of the two community Emerald-outfit player sheets (Sapphire and Ruby builds).

    python3 b2tools/recolor_rs_outfits.py build     write src/sprites/community/incoming/rs/*.png (+ rs/masks/)
    python3 b2tools/recolor_rs_outfits.py review    write screenshots/rs_player_recolor_2026-12-03/*.png
    python3 b2tools/recolor_rs_outfits.py check     prove that only the listed outfit colours moved; FAILS while a
                                                    source sheet is JPEG-damaged (more than CLEAN_MAX colours)
    python3 b2tools/recolor_rs_outfits.py table     print each sheet's colour table (clean sheets only)
    ... --src brendan=PATH --src may=PATH           use another source sheet (the artist's clean PNG) for this run;
                                                    the lasting setting is SHEETS[name]['src'] below
    ... --out-dir DIR                               write the sheets (and masks) there instead of incoming/rs

Two modes, picked per sheet from its number of colours:
  * JPEG-damaged (more than CLEAN_MAX = 2000 colours; both sheets as first given, about 15,000 each): the
    brightness-on-ramp mapping described below. Good for judging the look; NOT installable (the result has as many
    colours as the source).
  * clean (the artist's original PNG, same size and layout): an exact 1:1 colour table. In each outfit part a pixel
    whose colour is one of the ramp's Emerald colours ('em', within TABLE_TOL per channel) becomes exactly the
    matching Ruby/Sapphire colour ('rs'); every other pixel is copied. `check` lists the colours inside outfit
    parts that matched nothing, so 'em' can be set to the clean sheet's real values (they were measured through
    JPEG noise and can be a few steps off).
The part rectangles, the clothes rectangles and the hand-listed emblem pixels are sheet coordinates: they apply to
a clean sheet of the same size and layout unchanged. `build` also writes them as pictures (rs/masks/*.png: one
flat colour per rule, legend in MASK_COLOURS) so they can be checked against a new sheet or reused elsewhere.

Sources (never changed): src/sprites/community/incoming/emerald/
    may_emerald_sheet_Luckygirl88.png        Luckygirl88 ("Credit if used or edited please")
    brendan_emerald_sheet_crueldude100.png   crueldude100 (use and edits allowed with credit, per the user)

What changes is taken from the real Gen 3 sprites (external/pokeemerald/graphics: trainers/front_pics, back_pics,
object_events/pics/people; brendan.png / may.png against brendan_rs.png / may_rs.png):
  * the two "outfit" palette slots are green in Emerald (139,222,115 / 98,156,90) and yellow in Ruby/Sapphire
    (255,197,90 / 189,156,90): bag, belt, strap, shoe trim, Brendan's glove/wrist colour;
  * May's bandana is drawn with those green slots in Emerald and with the top's red slots in Ruby/Sapphire;
  * Brendan's headband is green in Emerald and navy (with a red emblem) in Ruby/Sapphire;
  * Brendan's clothes: the artist drew them charcoal; the user asked for the GBA Ruby/Sapphire navy (brendan_rs
    palette slots 5-8: 98,123,156 / 74,90,131 / 49,65,106 / 24,41,82), so shirt and trousers take that ramp;
  * Brendan's emblem (white pixels in the middle of the headband) is red in Ruby/Sapphire (user request);
  * May's glove cuffs carry a green stripe in Emerald and are plain dark in Ruby/Sapphire.
Everything else (skin, hair, eyes, outlines, the top's red, the dark trousers/shorts) has the same colour in both.

Both sheets are PNGs saved from JPEGs (about 15,000 colours of noise around some 15 real ones), so the swap is a
gradient map, not a table of exact colours: a pixel that is one of the green outfit colours gets the colour of the
same brightness on the Ruby/Sapphire ramp. Flat areas stay flat, every shading step keeps its place, no pixel moves,
and a colour never splits in two inside one outfit part, so the 15-colour merges found for the Emerald sheets hold.
Where the Ruby/Sapphire part shares a colour with something else in Gen 3 (the bandana and the top; the headband
and the dark clothes; the cuff and the shorts), the ramp ends on this sheet's own colours for that other part, so
no sprite gains a colour.

Which ramp a green pixel gets depends only on the outfit part it sits in (rectangles below, sheet coordinates).
Brendan's charcoal is also his hair shading and the bag's line colour, and his emblem's white is the hat's white:
those are told apart by place only ('clothes' rectangles; the emblem's pixels are listed one by one).
"""
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INCOMING = os.path.join(ROOT, 'src/sprites/community/incoming')
REVIEW = os.path.join(ROOT, 'screenshots/rs_player_recolor_2026-12-03')
GEN3 = os.path.join(ROOT, 'external/pokeemerald/graphics')

# ------------------------------------------------------------------------------------------------ colour ramps
# A ramp: (brightness of the Emerald colour on this sheet, Ruby/Sapphire colour), light to dark. Brightness is
# 0.299 R + 0.587 G + 0.114 B. Black stays black and white stays white (added automatically).
# "em" names the Emerald colours for the palette strip only.

MAY_GREEN = [(128, 168, 106), (73, 95, 86)]                        # the sheet's two greens: light, shade (teal)
MAY_RAMPS = {
    # bag + belt: yellow, lifted about 15-20% like Gen 3's yellow against its green
    'yellow': dict(part="Bag and belt", em=MAY_GREEN, rs=[(236, 196, 92), (158, 116, 58)]),
    # bandana: the top's own two reds, as in Gen 3 (bandana and top share the red slots)
    'red': dict(part="Bandana", em=MAY_GREEN, rs=[(251, 106, 64), (223, 66, 38)]),
    # glove cuff stripe: the shorts' dark grey (Gen 3: plain dark cuffs)
    'cuff': dict(part="Glove cuff stripe", em=MAY_GREEN, rs=[(48, 47, 55), (30, 29, 35)]),
}
BRENDAN_GREEN = [(131, 194, 137), (102, 143, 108), (70, 82, 77)]   # light, mid, dark
# Navy at this sheet's lighting: the artist's two charcoals keep their brightness order and land between Gen 3's
# navy slots (74,90,131 is slot 6; 36,52,94 sits between slots 7 and 8); slot 5 for anything lighter.
NAVY = [(74, 90, 131), (36, 52, 94), (20, 30, 60)]
# 'gate': which pixels a ramp may touch. 'green' (default) = green outfit pixels; 'band' = green from a slightly
# lower hue; 'neutral' = grey pixels (no colour) between near-black and brightness 100-125, inside 'clothes' only;
# 'all' = every pixel of the listed rectangles that is not near-black. 'top' = the colour at full brightness
# (default white, so light blends towards white stay light).
BRENDAN_RAMPS = {
    'yellow': dict(part="Bag, strap, wristbands, shoe trim", em=BRENDAN_GREEN,
                   rs=[(230, 196, 108), (184, 148, 78), (112, 90, 58)]),
    # clothes: the artist's charcoal -> Gen 3's navy
    'navy': dict(part="Shirt and trousers", gate='neutral', em=[(110, 110, 110), (80, 79, 79), (44, 45, 40)],
                 rs=[(98, 123, 156), NAVY[0], NAVY[1]], top=(98, 123, 156)),
    # headband: the same navy as the clothes (Gen 3: one navy for both). It sits between the white hat and the
    # hair, which stays charcoal/black, so it does not merge into the shirt and no darker step is needed.
    'band': dict(part="Headband", gate='band', em=BRENDAN_GREEN, rs=NAVY),
    # portrait only: the white patch the emblem sits on becomes band (red on navy, as in Gen 3)
    'patch': dict(part="Headband: white patch\nunder the emblem (portrait)", gate='all',
                  em=[(250, 252, 250)] + BRENDAN_GREEN, rs=[NAVY[0]] + NAVY, top=NAVY[0]),
    # the emblem: the shirt's own red (Gen 3's emblem uses the shirt's red slots too)
    'emblem': dict(part="Headband emblem", gate='all', em=[(245, 250, 245), (150, 186, 150), (104, 132, 100)],
                   rs=[(209, 96, 71), (207, 97, 69), (150, 60, 45)], top=(209, 96, 71)),
}

# ------------------------------------------------------------------------------------------------ exact tables
# Clean sheets (the artists' original PNGs, in place since 2026-12-03: May 134 colours, Brendan 50): the colours
# measured from them, one exact entry per colour and outfit part: (Emerald colour, Ruby/Sapphire colour). A colour
# is only swapped inside its part (the rule's rectangles; 'navy' = the clothes rectangles), so Brendan's hair keeps
# the charcoal his clothes lose, and his hat keeps the white his emblem loses. Targets reuse colours the same
# sprite already has wherever Gen 3 shares them (bandana = top's reds, cuff = shorts' greys, emblem = shirt's red,
# headband = clothes' navy), so a sprite's colour count barely moves.
M_LIGHT, M_SHADE, M_LINE, M_PALE = (128, 168, 104), (72, 96, 88), (9, 36, 13), (198, 216, 186)
M_OUTLINE = (44, 22, 14)      # the green parts' dark-green outline -> one dark brown for the red and yellow parts
B_LIGHT, B_MID, B_SHADE, B_DARK, B_SPOT = (130, 196, 135), (102, 144, 108), (78, 163, 84), (56, 64, 64), (47, 105, 27)
# Gen 3 brendan_rs navy: slot 6 = 74,90,131; slot 7 = 49,65,106; slot 8 = 24,41,82 (36,52,94 sits between 7 and 8)
N6, N67, N7, N8, N9 = (74, 90, 131), (36, 52, 94), (49, 65, 106), (24, 41, 82), (12, 20, 44)
B_RED = (208, 96, 72)         # the shirt's red
TABLES = {
    'may': {
        'yellow': dict(part="Bag and belt", pairs=[(M_LIGHT, (236, 196, 92)), (M_SHADE, (158, 116, 58)),
                                                   (M_LINE, M_OUTLINE), (M_PALE, (248, 226, 160))]),
        'red': dict(part="Bandana", pairs=[(M_LIGHT, (251, 106, 64)), (M_SHADE, (223, 66, 38)),
                                           (M_LINE, M_OUTLINE), (M_PALE, (253, 176, 150))]),
        'cuff': dict(part="Glove cuff stripe", pairs=[(M_LIGHT, (56, 64, 64)), (M_SHADE, (48, 48, 56))]),
    },
    'brendan': {
        'yellow': dict(part="Bag, strap, wristbands, shoe trim",
                       pairs=[(B_LIGHT, (230, 196, 108)), (B_MID, (184, 148, 78)), (B_SHADE, (184, 148, 78)),
                              (B_DARK, (112, 90, 58))]),
        'navy': dict(part="Shirt and trousers", pairs=[((80, 80, 80), N6), ((56, 56, 56), N7), ((44, 44, 40), N67),
                                                        ((32, 32, 32), N8), ((11, 11, 11), N9)]),
        'band': dict(part="Headband", pairs=[(B_LIGHT, N6), (B_SHADE, N7), (B_DARK, N67), (B_SPOT, N67),
                                             ((93, 93, 93), N8)]),          # 93,93,93: the band's grey top edge (portrait)
        # small sprites (overworld, battle fronts): one navy step darker = the navies their clothes already use
        'band2': dict(part="Headband (overworld,\nbattle front)", pairs=[(B_LIGHT, N7), (B_SHADE, N8)]),
        'patch': dict(part="Headband: white patch\nunder the emblem (portrait)",
                      pairs=[((248, 248, 248), N6), ((216, 224, 232), N6), (B_LIGHT, N6)]),
        'emblem': dict(part="Headband emblem", pairs=[((248, 248, 248), B_RED), ((248, 247, 239), B_RED),
                                                      (B_LIGHT, B_RED)]),
    },
}

# ------------------------------------------------------------------------------------------------ outfit parts
# (ramp, x0, y0, x1, y1): later entries win. 'default' is the ramp for green pixels outside every rectangle;
# 'none' rectangles are left alone; 'panel' = (rect, background colour): inside it only the listed rectangles are
# touched and pixels within 40 of the background colour never are.
SHEETS = {
    'may': dict(
        src='emerald/may_emerald_sheet_Luckygirl88.png', out='rs/may_rs_recolor_Luckygirl88.png',
        ramps=MAY_RAMPS, hue=(62, 76, 172, 190), chroma=(8, 18), default='yellow', panel=None,
        ignore=[(262, 8, 442, 50), (0, 196, 442, 227)],      # the artist's lettering (soft coloured edges): check() skips it
        parts=[
            ('red', 22, 4, 44, 19),            # battle front
            ('red', 58, 5, 150, 23),           # overworld row 1 (down / up / up)
            ('red', 58, 37, 150, 53),          # overworld row 2
            ('red', 58, 70, 90, 84),           # overworld row 3
            ('red', 158, 14, 216, 46),         # portrait
            ('red', 4, 84, 50, 113),           # back throw 1
            ('red', 88, 86, 126, 112),         # back throw 2
            ('red', 195, 102, 232, 126),       # back throw 3
            ('cuff', 212, 60, 232, 84),        # portrait glove
            ('cuff', 126, 86, 142, 104),       # back throw 2, raised hand
            ('cuff', 262, 104, 345, 180),      # back throw arm pieces
        ]),
    'brendan': dict(
        src='emerald/brendan_emerald_sheet_crueldude100.png', out='rs/brendan_rs_recolor_crueldude100.png',
        ramps=BRENDAN_RAMPS, hue=(62, 76, 172, 190), chroma=(12, 22), default='yellow',
        panel=((454, 8, 710, 137), (88, 200, 104)),
        parts=[
            ('band', 12, 32, 46, 48),          # back throw 1
            ('band', 72, 33, 104, 46),         # back throw 2
            ('band', 150, 45, 182, 64),        # back throw 3
            ('band2', 264, 9, 346, 19),         # overworld row 1
            ('band2', 264, 45, 346, 56),        # overworld row 2
            ('band2', 264, 79, 346, 90),        # overworld row 3
            ('band2', 264, 117, 346, 128),      # overworld row 4
            ('band', 372, 1, 420, 26),         # portrait
            # portrait: the band's inside, row by row (the white patch and the band's pale edge pixels)
            ('patch', 394, 6, 404, 7), ('patch', 390, 7, 407, 8), ('patch', 387, 8, 410, 9),
            ('patch', 385, 9, 410, 10), ('patch', 384, 10, 410, 11), ('patch', 384, 11, 409, 13),
            ('patch', 384, 13, 408, 14), ('patch', 403, 14, 406, 15),
            # portrait: the emblem's U (the artist's grey-green strokes inside the patch)
            ('emblem', 395, 6, 397, 8), ('emblem', 406, 7, 407, 8), ('emblem', 395, 8, 398, 9),
            ('emblem', 405, 8, 407, 9), ('emblem', 396, 9, 400, 10), ('emblem', 404, 9, 406, 10),
            ('emblem', 397, 10, 405, 11), ('emblem', 398, 11, 404, 12),
            ('band2', 357, 137, 413, 148),      # battle fronts (white background)
            ('band2', 458, 17, 478, 23),        # green panel: head 1
            ('band2', 485, 17, 505, 23),        # green panel: head 2
            ('band2', 669, 19, 689, 25),        # green panel: standing front
            ('yellow', 668, 39, 675, 44),      # green panel: wristbands
            ('yellow', 686, 42, 692, 45),
            ('yellow', 506, 24, 514, 28),
            ('yellow', 506, 53, 510, 60),
            ('yellow', 514, 53, 520, 56),
            # the emblem's white pixels on the small sprites (hat white is the same colour: listed by hand)
            ('emblem', 277, 13, 279, 14), ('emblem', 276, 14, 277, 15), ('emblem', 279, 14, 280, 15),   # overworld down 1
            ('emblem', 308, 13, 310, 14), ('emblem', 307, 14, 308, 15), ('emblem', 310, 14, 311, 15),   # overworld down 2
            ('emblem', 334, 13, 336, 14), ('emblem', 333, 14, 334, 15), ('emblem', 336, 14, 337, 15),   # overworld down 3
            ('emblem', 284, 83, 285, 84), ('emblem', 283, 84, 284, 85),                                 # overworld right 1-3
            ('emblem', 316, 83, 317, 84), ('emblem', 315, 84, 316, 85),
            ('emblem', 340, 83, 341, 84), ('emblem', 339, 84, 340, 85),
            ('emblem', 268, 121, 269, 122), ('emblem', 269, 122, 270, 123),                             # overworld left 1-3
            ('emblem', 292, 121, 293, 122), ('emblem', 293, 122, 294, 123),
            ('emblem', 324, 121, 325, 122), ('emblem', 325, 122, 326, 123),
            ('emblem', 368, 143, 369, 145), ('emblem', 370, 143, 372, 144),                             # battle front 1
            ('emblem', 396, 143, 397, 145), ('emblem', 398, 143, 400, 144),                             # battle front 2
            ('emblem', 467, 19, 470, 21),                                                               # green panel: head 1
            ('emblem', 490, 19, 491, 21), ('emblem', 492, 19, 494, 20),                                 # green panel: head 2
            ('emblem', 678, 21, 679, 23), ('emblem', 680, 21, 682, 22),                                 # green panel: front
            # the emblem's right-hand piece on the battle fronts: a white column, 3 pixels tall (user, 2026-12-03)
            ('emblem', 373, 142, 374, 145), ('emblem', 401, 142, 402, 145),                             # battle front 1, 2
            ('emblem', 495, 18, 496, 21), ('emblem', 683, 20, 684, 23),                                 # green panel: head 2, front
        ],
        # clothes: where a grey pixel is shirt or trousers (not hair, not the grey background, not shoes)
        clothes=[
            (0, 55, 60, 128),                  # back throw 1: below the hair
            (60, 57, 118, 128), (94, 48, 118, 57),   # back throw 2: below the hair, and the shoulder beside it
            (118, 65, 196, 128),               # back throw 3
            (228, 0, 240, 12), (200, 40, 214, 62), (212, 108, 226, 124), (244, 106, 256, 127),   # sleeves on arm pieces
            (264, 20, 346, 33), (264, 57, 346, 68), (264, 91, 346, 104), (264, 129, 346, 141),   # overworld bodies
            (350, 33, 440, 66),                # portrait
            (356, 151, 425, 203),              # battle fronts (white background), down to the shoes
            (455, 26, 482, 85), (664, 26, 704, 82),   # green panel: body, standing front
            (505, 19, 514, 30), (505, 50, 513, 60),   # green panel: sleeves on arm pieces
        ],
        not_clothes=[(172, 98, 188, 110)],     # back throw 3: the hand and wristband beside the hip
        ),
}
HUE_DARK_MIN = 56        # the headband rule starts a little lower: the olive shadow under the brim
NEUTRAL = dict(chroma=(12, 22), lo=(8, 18), hi=(100, 125))    # the 'neutral' gate: grey, not black, not light
CLEAN_MAX = 2000         # a sheet with more colours than this is JPEG-damaged (a clean one has about 1,300)
TABLE_TOL = 12           # clean mode: a colour within this of an 'em' colour (every channel) is that colour
MASK_COLOURS = {'none': (255, 255, 255), 'yellow': (240, 200, 60), 'red': (230, 60, 50), 'cuff': (90, 90, 110),
                'band': (40, 60, 140), 'band2': (20, 30, 90), 'patch': (120, 150, 230), 'emblem': (255, 0, 160), 'clothes': (150, 150, 150)}
SRC_OVERRIDE, OUT_DIR = {}, [None]
# 'chroma' per sheet = (lo, hi) of max-min channel: below lo a pixel is grey/white/black and stays, full effect from
# hi. Brendan's is higher: his sheet has large charcoal and grey areas whose JPEG noise reaches 10.
VALUE = (0.10, 0.18)     # near-black outline pixels stay


def luma(a):
    return 0.299 * a[..., 0] + 0.587 * a[..., 1] + 0.114 * a[..., 2]


def smooth(x, lo, hi):
    t = np.clip((x - lo) / float(hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


def hue_of(a):
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    mx, mn = a.max(-1), a.min(-1)
    d = np.where(mx > mn, mx - mn, 1.0)
    h = np.where(mx == r, ((g - b) / d) % 6, np.where(mx == g, (b - r) / d + 2, (r - g) / d + 4))
    return np.where(mx > mn, h * 60, 0.0)


def gradient(ramp, lum):
    """Colour of brightness `lum` on the ramp (Emerald brightness -> Ruby/Sapphire colour, linear in between)."""
    pts = [(255.0, ramp.get('top', (255, 255, 255)))] + [(float(luma(np.array(e, float))), r) for e, r in zip(ramp['em'], ramp['rs'])] \
        + [(0.0, (0, 0, 0))]
    xs = [p[0] for p in pts][::-1]
    return np.stack([np.interp(lum, xs, [p[1][c] for p in pts][::-1]) for c in range(3)], -1)


def src_path(name):
    return SRC_OVERRIDE.get(name) or os.path.join(INCOMING, SHEETS[name]['src'])


def out_path(name, sub=''):
    base = os.path.basename(SHEETS[name]['out'])
    if sub:
        base = '%s_rs_masks.png' % name
    return os.path.join(OUT_DIR[0] or os.path.join(INCOMING, 'rs'), sub, base)


def n_colours(rgb):
    return len(np.unique(rgb.reshape(-1, 3).astype(np.uint8), axis=0))


def is_clean(name):
    return n_colours(np.array(Image.open(src_path(name)).convert('RGB'))) <= CLEAN_MAX


def masks(name, shape, panel=True):
    """(rule per pixel for the part rectangles, clothes mask): the stored masks, sheet coordinates. panel=False
    (clean sheets): the default rule also holds inside the background panel, whose colour is in no table."""
    cfg = SHEETS[name]
    h_img, w_img = shape
    rule = np.full((h_img, w_img), cfg['default'], dtype=object)
    if cfg['panel'] and panel:
        (x0, y0, x1, y1), _bg = cfg['panel']
        rule[y0:y1, x0:x1] = 'none'
    for r, x0, y0, x1, y1 in cfg['parts']:
        rule[y0:y1, x0:x1] = r
    clothes = np.zeros((h_img, w_img), bool)
    for x0, y0, x1, y1 in cfg.get('clothes', []):
        clothes[y0:y1, x0:x1] = True
    for x0, y0, x1, y1 in cfg.get('not_clothes', []):
        clothes[y0:y1, x0:x1] = False
    return rule, clothes


def mask_picture(name, shape):
    """The masks as a picture: the rule's colour where a part rectangle was drawn, the clothes grey elsewhere in
    clothes, white for the rest (the sheet's default rule, e.g. yellow, covers every green pixel left)."""
    rule, clothes = masks(name, shape)
    explicit = np.full(shape, 'none', dtype=object)
    for r, x0, y0, x1, y1 in SHEETS[name]['parts']:
        explicit[y0:y1, x0:x1] = r
    pic = np.full(shape + (3,), 255, np.uint8)
    pic[clothes] = MASK_COLOURS['clothes']
    for r, c in MASK_COLOURS.items():
        if r not in ('none', 'clothes'):
            pic[explicit == r] = c
    return Image.fromarray(pic)


def recolor_table(name, src):
    """Clean sheet: the exact colour table. Returns (out, rule, table {(rule, emerald colour): rs colour}); only
    table entries that hit at least one pixel are returned."""
    rule, clothes = masks(name, src.shape[:2], panel=False)
    src8 = src.astype(np.uint8)
    out, table = src8.copy(), {}
    rule = rule.copy()
    for r, t in TABLES[name].items():
        region = clothes if r == 'navy' else (rule == r)
        for e, c in t['pairs']:
            m = region & (src8 == np.array(e, np.uint8)).all(-1)
            if m.any():
                table[(r, e)] = c
                out[m] = c
                if r == 'navy':
                    rule[m] = 'clothes'
    return out, rule, table


def recolor(name):
    cfg = SHEETS[name]
    src = np.array(Image.open(src_path(name)).convert('RGB')).astype(float)
    h_img, w_img, _ = src.shape
    if n_colours(src) <= CLEAN_MAX:
        out, rule, _table = recolor_table(name, src)
        return src.astype(np.uint8), out, rule
    rule, clothes = masks(name, (h_img, w_img))
    hue, chroma, value, lum = hue_of(src), src.max(-1) - src.min(-1), src.max(-1) / 255.0, luma(src)
    h0, h1, h2, h3 = cfg['hue']
    base = smooth(chroma, *cfg['chroma']) * smooth(value, *VALUE) * (1 - smooth(hue, h2, h3))
    w_green = base * smooth(hue, h0, h1)
    w_dark = base * smooth(hue, HUE_DARK_MIN, HUE_DARK_MIN + 12)
    if cfg['panel']:
        (x0, y0, x1, y1), bg = cfg['panel']
        near = np.abs(src[y0:y1, x0:x1] - np.array(bg, float)).max(-1) < 40
        w_green[y0:y1, x0:x1][near] = 0
        w_dark[y0:y1, x0:x1][near] = 0
    w_neutral = (1 - smooth(chroma, *NEUTRAL['chroma'])) * smooth(lum, *NEUTRAL['lo']) * (1 - smooth(lum, *NEUTRAL['hi']))
    weights = dict(green=w_green, band=w_dark, all=smooth(value, *VALUE))
    out = src.copy()
    rule_j = np.where(rule == 'band2', 'band', rule)
    for r, ramp in cfg['ramps'].items():
        gate = ramp.get('gate', 'green')
        if gate == 'neutral':                    # its own layer: a clothes pixel can also sit in a green part
            m, w = clothes, w_neutral[clothes][:, None]
        else:
            m = rule_j == r
            w = weights[gate][m][:, None]
        out[m] = out[m] * (1 - w) + gradient(ramp, lum[m]) * w
    out = np.clip(np.round(out), 0, 255).astype(np.uint8)
    rule = rule.copy()
    rule[clothes & (w_neutral > 0)] = 'clothes'    # for check(): these may change without being green
    return src.astype(np.uint8), out, rule


def build():
    for name, cfg in SHEETS.items():
        src, out, _ = recolor(name)
        path, mpath = out_path(name), out_path(name, 'masks')
        os.makedirs(os.path.dirname(mpath), exist_ok=True)
        Image.fromarray(out).save(path)
        mask_picture(name, src.shape[:2]).save(mpath)
        print('%s (%s, %d colours in, %d out): %d of %d pixels recoloured -> %s' % (
            name, 'clean: exact colour table' if n_colours(src) <= CLEAN_MAX else 'JPEG-damaged: look only, not installable',
            n_colours(src), n_colours(out), (src != out).any(-1).sum(), src.shape[0] * src.shape[1], path))


def table():
    for name in SHEETS:
        src = np.array(Image.open(src_path(name)).convert('RGB')).astype(float)
        if n_colours(src) > CLEAN_MAX:
            print('%s: %d colours, JPEG-damaged: no exact table (brightness-on-ramp mapping is used)' % (name, n_colours(src)))
            continue
        for (r, e), t in sorted(recolor_table(name, src)[2].items()):
            print('%s  %-8s %3d,%3d,%3d -> %3d,%3d,%3d' % ((name, r) + tuple(e) + tuple(t)))


def check():
    """Only green outfit pixels moved; nothing else did; the sheet's size is the source's."""
    ok = True
    for name, cfg in SHEETS.items():
        src, out, rule = recolor(name)
        saved = np.array(Image.open(out_path(name)).convert('RGB'))
        n_src = n_colours(src)
        if n_src > CLEAN_MAX:
            print('%s: FAIL: the source has %d colours (more than %d): JPEG-damaged, the recolour is for judging the '
                  'look only and cannot be installed. Put the artist\'s original PNG at SHEETS[%r][\'src\'] (or --src).'
                  % (name, n_src, CLEAN_MAX, name))
            ok = False
        else:                                    # clean: an exact table; nothing green may be left over
            _o, _r, tab = recolor_table(name, src.astype(float))
            o = out.astype(float)
            green = (o.max(-1) - o.min(-1) >= 16) & (hue_of(o) >= 70) & (hue_of(o) <= 175)
            if cfg['panel']:
                green &= ~(out == np.array(cfg['panel'][1], np.uint8)).all(-1)
            for x0, y0, x1, y1 in cfg.get('ignore', []):
                green[y0:y1, x0:x1] = False
            cols, cnt = np.unique(out[green], axis=0, return_counts=True)
            if unused_show := [k for t in TABLES[name] for k in [(t, e) for e, _ in TABLES[name][t]['pairs']] if k not in tab]:
                print('%s: table entries that hit no pixel: %s' % (name, unused_show))
            unused = [k for t in TABLES[name] for k in [(t, e) for e, _ in TABLES[name][t]['pairs']] if k not in tab]
            same = saved.shape == src.shape and (saved == out).all()
            print('%s: clean source %dx%d, %d colours in, %d out (%+d); %d pixels recoloured by %d table entries '
                  '(%d entries unused); green left: %s; saved file %s' % (
                      name, src.shape[1], src.shape[0], n_src, n_colours(out), n_colours(out) - n_src,
                      (src != out).any(-1).sum(), len(tab), len(unused),
                      ', '.join('%d,%d,%d (%d px)' % (tuple(c) + (k,)) for c, k in zip(cols, cnt)) or 'none',
                      'matches' if same else 'DIFFERS: run build'))
            ok &= same and not len(cols) and not unused
            continue
        changed = (src != out).any(-1)
        s = src.astype(float)
        hue, chroma = hue_of(s), s.max(-1) - s.min(-1)
        free = np.isin(rule.astype(str), ['clothes'] + [r for r, v in cfg['ramps'].items() if v.get('gate') == 'all'])
        stray = changed & ~free & ((chroma < cfg['chroma'][0]) | (hue < HUE_DARK_MIN) | (hue > cfg['hue'][3]))
        left = (~changed) & (chroma >= cfg['chroma'][1]) & (hue >= cfg['hue'][1]) & (hue <= cfg['hue'][2]) \
            & (s.max(-1) / 255.0 >= VALUE[1]) & (rule != 'none') & ~free
        if cfg['panel']:                         # the panel's own background inside a part's rectangle stays
            (x0, y0, x1, y1), bg = cfg['panel']
            left[y0:y1, x0:x1] &= np.abs(s[y0:y1, x0:x1] - np.array(bg, float)).max(-1) >= 40
        if n_src <= CLEAN_MAX and left.any():    # clean sheet: name the green colours no table entry took
            cols, cnt = np.unique(src[left], axis=0, return_counts=True)
            print('%s: green colours in outfit parts that match no \'em\' colour (add them to the ramps): %s' % (
                name, ', '.join('%d,%d,%d (%d px)' % (tuple(c) + (k,)) for c, k in zip(cols, cnt))))
        same = saved.shape == src.shape and (saved == out).all()
        print('%s: size %dx%d, %d pixels recoloured, %d changed outside the green range, %d clearly green pixels '
              'left in outfit parts, saved file %s' % (name, src.shape[1], src.shape[0], changed.sum(), stray.sum(),
                                                         left.sum(), 'matches' if same else 'DIFFERS: run build'))
        ok &= same and stray.sum() == 0 and left.sum() == 0
    return ok


# ------------------------------------------------------------------------------------------------ review sheets
def font(size, bold=False):
    for p in ('/System/Library/Fonts/Supplemental/Arial Bold.ttf' if bold else '/System/Library/Fonts/Supplemental/Arial.ttf',
              '/System/Library/Fonts/Helvetica.ttc'):
        try:
            return ImageFont.truetype(p, size)
        except OSError:
            pass
    return ImageFont.load_default()


def gen3(kind, who):
    """A real Gen 3 Ruby/Sapphire sprite (pokeemerald keeps them as *_rs / ruby_sapphire_*), background cleared."""
    def pal(p):
        return [int(v) for line in open(p).read().split('\n')[3:] if line.strip() for v in line.split()]
    if kind == 'front':
        im = Image.open(os.path.join(GEN3, 'trainers/front_pics/%s_rs.png' % who))
        im.putpalette(pal(os.path.join(GEN3, 'trainers/palettes/%s_rs.pal' % who)))
    elif kind == 'back':
        im = Image.open(os.path.join(GEN3, 'trainers/back_pics/%s_rs.png' % who)).crop((0, 0, 64, 64))
    else:
        im = Image.open(os.path.join(GEN3, 'object_events/pics/people/ruby_sapphire_%s/walking.png' % who))
        im.putpalette(pal(os.path.join(GEN3, 'object_events/palettes/ruby_sapphire_%s.pal' % who)))
        im = im.crop((0, 0, 16, 32))
    idx = np.array(im)
    rgb = np.array(im.convert('RGB'))
    rgb[idx == 0] = (255, 255, 255)
    ys, xs = np.nonzero(idx)
    return Image.fromarray(rgb).crop((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))


CROPS = {   # sheet rectangles of the sprites shown side by side
    'may': dict(front=(13, 3, 53, 84), back=(4, 84, 56, 194), overworld=(59, 5, 88, 36), bg=(255, 255, 255)),
    'brendan': dict(front=(356, 133, 384, 209), back=(4, 18, 54, 128), overworld=(264, 0, 292, 33), bg=None),
}
ROWS = [('front', 'Battle front'), ('back', 'Battle back (first throw frame)'), ('overworld', 'Overworld')]
COLS = ['Game Boy Advance\nRuby / Sapphire sprite\n(the look to match)', 'New sprite as drawn\n(Emerald outfit)',
        'New sprite recoloured\n(Ruby / Sapphire outfit)']
INK, PAPER, LINE = (30, 30, 30), (255, 255, 255), (200, 200, 200)


def x3(im):
    return im.resize((im.size[0] * 3, im.size[1] * 3), Image.NEAREST)


def review():
    os.makedirs(REVIEW, exist_ok=True)
    f_title, f_head, f_text = font(26, True), font(17, True), font(15)
    for name, cfg in SHEETS.items():
        who = name.capitalize()
        src, out, _ = recolor(name)
        src_im, out_im = Image.fromarray(src), Image.fromarray(out)
        # --- side by side
        cells = [[x3(gen3(k, name)), x3(src_im.crop(CROPS[name][k])), x3(out_im.crop(CROPS[name][k]))] for k, _ in ROWS]
        labels = [label for _, label in ROWS]
        if name == 'brendan':                    # the emblem close up: portrait 5x, battle front and overworld 8x
            def close(im):
                bits = [im.crop((374, 0, 420, 24)).resize((230, 120), Image.NEAREST),
                        im.crop((359, 135, 379, 149)).resize((160, 112), Image.NEAREST),
                        im.crop((266, 1, 290, 18)).resize((192, 136), Image.NEAREST)]
                strip = Image.new('RGB', (sum(b.size[0] for b in bits) + 16, 136), PAPER)
                x = 0
                for b in bits:
                    strip.paste(b, (x, 136 - b.size[1]))
                    x += b.size[0] + 8
                return strip
            g = gen3('front', name)
            cells.append([g.crop((4, 0, 26, 12)).resize((176, 96), Image.NEAREST), close(src_im), close(out_im)])
            labels.append('Headband emblem,\nclose up (portrait,\nbattle front,\noverworld)')
        col_w = [max(max(r[c].size[0] for r in cells) + 40, 250) for c in range(3)]
        row_h = [max(i.size[1] for i in r) + 30 for r in cells]
        left, top = 190, 150
        sheet = Image.new('RGB', (left + sum(col_w) + 20, top + sum(row_h) + 20), PAPER)
        d = ImageDraw.Draw(sheet)
        d.text((20, 16), '%s: Ruby / Sapphire outfit recolour' % who, fill=INK, font=f_title)
        d.text((20, 52), 'All sprites shown at 3x. Only colours change: every pixel is where the artist put it.',
               fill=INK, font=f_text)
        x = left
        for c, t in enumerate(COLS):
            d.multiline_text((x + 10, 82), t, fill=INK, font=f_head, spacing=3)
            x += col_w[c]
        y = top
        for r, label in enumerate(labels):
            d.line([(10, y - 6), (sheet.size[0] - 10, y - 6)], fill=LINE)
            d.multiline_text((20, y + 10), label.replace(' (', '\n('), fill=INK, font=f_head, spacing=3)
            x = left
            for c in range(3):
                sheet.paste(cells[r][c], (x + 10, y + (row_h[r] - 30 - cells[r][c].size[1]) // 2 + 8))
                x += col_w[c]
            y += row_h[r]
        sheet.save(os.path.join(REVIEW, '%s_side_by_side.png' % name))
        # --- full sheets, 2x: before above after
        w, h = src_im.size
        full = Image.new('RGB', (w * 2 + 40, h * 4 + 150), PAPER)
        d = ImageDraw.Draw(full)
        d.text((20, 14), '%s: the whole sheet at 2x' % who, fill=INK, font=f_title)
        d.text((20, 54), 'As drawn (Emerald outfit)', fill=INK, font=f_head)
        full.paste(src_im.resize((w * 2, h * 2), Image.NEAREST), (20, 80))
        d.text((20, 90 + h * 2), 'Recoloured (Ruby / Sapphire outfit)', fill=INK, font=f_head)
        full.paste(out_im.resize((w * 2, h * 2), Image.NEAREST), (20, 116 + h * 2))
        full.save(os.path.join(REVIEW, '%s_full_sheet.png' % name))
        x3(out_im).save(os.path.join(REVIEW, '%s_rs_sheet_3x.png' % name))
    # --- palette strip
    rows = []
    for n, cfg in SHEETS.items():
        if is_clean(n):
            rows += [(n.capitalize(), dict(part=t['part'], em=[e for e, _ in t['pairs']], rs=[c for _, c in t['pairs']]))
                     for t in TABLES[n].values()]
        else:
            rows += [(n.capitalize(), r) for r in cfg['ramps'].values()]
    sw, strip = 54, Image.new('RGB', (1020, 110 + 96 * len(rows)), PAPER)
    d = ImageDraw.Draw(strip)
    d.text((20, 14), 'Colour swaps: Emerald outfit (top row)  ->  Ruby / Sapphire outfit (bottom row)', fill=INK,
           font=font(21, True))
    d.text((20, 48), 'Each pair is one colour of the sheet. Skin, hair, eyes, outlines, the red of the tops, '
                     "May's dark shorts and Brendan's white hat are not touched.", fill=INK, font=font(14))
    y = 90
    for who, r in rows:
        d.line([(10, y - 8), (1010, y - 8)], fill=LINE)
        d.text((20, y + 6), who, fill=INK, font=f_head)
        d.multiline_text((20, y + 30), r['part'].replace(' (portrait', '\n(portrait').replace(', wristbands', ',\nwristbands'), fill=INK,
                         font=f_text, spacing=2)
        for i, (e, s) in enumerate(zip(r['em'], r['rs'])):
            x = 250 + i * (sw + 98)
            d.rectangle([x, y, x + sw, y + 36], fill=e, outline=INK)
            d.rectangle([x, y + 42, x + sw, y + 78], fill=s, outline=INK)
            d.text((x + sw + 8, y + 10), '%d, %d, %d' % e, fill=INK, font=font(12))
            d.text((x + sw + 8, y + 52), '%d, %d, %d' % s, fill=INK, font=font(12))
        y += 96
    strip.save(os.path.join(REVIEW, 'palette_swaps.png'))
    print('review sheets ->', os.path.relpath(REVIEW, ROOT))


if __name__ == '__main__':
    args = sys.argv[1:]
    while '--src' in args:
        i = args.index('--src')
        who, path = args[i + 1].split('=', 1)
        assert who in SHEETS, who
        SRC_OVERRIDE[who] = os.path.abspath(path)
        del args[i:i + 2]
    if '--out-dir' in args:
        i = args.index('--out-dir')
        OUT_DIR[0] = os.path.abspath(args[i + 1])
        del args[i:i + 2]
    cmd = args[0] if args else 'build'
    if cmd == 'build':
        build()
    elif cmd == 'review':
        review()
    elif cmd == 'table':
        table()
    elif cmd == 'check':
        sys.exit(0 if check() else 1)
    else:
        sys.exit(__doc__)
