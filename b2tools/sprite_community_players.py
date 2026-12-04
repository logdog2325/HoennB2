"""NEW sprite set: the player characters from two community sheets in Black/White style (user 2026-12-03):
Brendan by crueldude100 (DeviantArt d7ljka6: "use and edits with credit") and May by Luckygirl88 (DeviantArt d3in5a6:
"Credit if used or edited please"); credits in src/sprites/community/incoming/CREDITS.md and release/CREDITS.md.
One tool for every version; only the sheet files and the output folder differ (VERSIONS):
    emerald   the originals (src/sprites/community/incoming/emerald/), Emerald outfit -> src/sprites_gen5/*/emerald/
    sapphire  the user-approved Ruby/Sapphire recolours of the same sheets (incoming/rs/; same layout, pixel for pixel)
              -> the shared NEW folders src/sprites_gen5/*/ (Sapphire and Ruby; for the sr-next release branch)

    python3 sprite_community_players.py analyze [version]   colour counts, fit and the proposed merges
    python3 sprite_community_players.py build [version]     write the installable parts (see APPROVED_MERGES)
    python3 sprite_community_players.py review [version]    screenshots/emerald_player_sprites_2026-12-03/<version>_*.png
    python3 sprite_community_players.py simple [version]    .../merges_simple_<emerald|sr>_*.png (the merges, for the user)
    python3 sprite_community_players.py srpatch             b2tools/release_kit/next/players_community_sr.patch (sr-next)

The sheets are Black/White sprite sheets drawn on Black/White's own layouts, so they are installed as drawn, on those
layouts (sprite_community.py's "fronts drawn as parts" way: the layout sprite's 8 files come with the art, mcss_from):
  - battle back: the BW heroes' back sprites, which Black 2 still has (Hilbert = back 11 (= 13), Hilda = back 12
    (= 14, 15)). crueldude100's grey panel (0,0)-(256,128) IS Hilbert's 256x128 parts texture (every part in its cell;
    the panel colour is clear). Luckygirl88's back parts lie loose on the sheet: each goes into Hilda's cell of the
    same part (MAY_BACK: arms found by shape, intersection over union 0.99-1.0; bodies with their cut edge on the
    texture's last row, as Hilda's, across by shape). Black 2's own throw animation plays them. The cut edge of every
    body is the texture's last row = sprite row -1 (sprite_upgrade_player_backs.CUT_ROW), below the screen in every
    frame (checked: back_check). May's throw body is 77 pixels wide, Hilda's cell 72: the 5 right columns (her glove)
    go into cell 1 (Hilda's upper arm, which the sheet does not have), shown with the throw body by re-pointing the
    throw multi-cell's spare node (Hilda's cell 8, which the sheet does not have either), and the standing pose's
    upper-arm node shows that blank cell 8 instead (node_edits, as the CLASSIC backs use).
  - battle front: crueldude100's green panel (454,8)-(710,136) is a 256x128 front parts texture drawn on Black 2
    front sprite 41 (shape match 0.96 against all 188 fronts; next 0.35): installed as drawn, the still = the standing
    figure (animation 1). Luckygirl88's front is one picture (no layout matches, best 0.59): placed on front 108's
    parts and intro gesture as every player front (sprite_community.write_front's way).
  - overworld: NOT installed (user 2026-12-03: battle only; WALK_INSTALL): the NEW set's overworld stays as it is
    (hyo-oppa's Brendan, DiegoWT's May), so nobody changes look between walking and running. The code stays for a
    later yes: the walking frames only (the sheets have no others). Brendan: 12 (4 directions x stand, step, step).
    May: 7 (down and up: stand + one step, the second step = that step mirrored; left: stand + two steps; right = left
    mirrored). Placed by sprite_community.place_group (feet on row 30, steps by the head). Black 2 frames with no
    picture on these sheets keep what the NEW set shows now (the run half of walk-run, bike, surf, item, action2,
    throw, fishing: read from the installed folder), except the two animations that are walking frames standing in
    for missing art (action5 = left / up standing; balance = walking), which follow the new walking frames.
  - not used: the portraits (no matching slot: the trainer card shows the battle front's still, the intro's
    boy/girl choice is the official art on a 3D model) and crueldude100's two fronts on white (the green panel is the
    same figure as parts).

Colours: Black 2 allows 15 (+ clear) per sheet / picture: one 16-colour palette per sprite (MCSS keeps one 0x20-byte
palette slot per sprite, include/system/mcss.h; a second palette for some cells would mean changing the main module's
MCSS code: not done). Colours the DS shows as one (same 5-bit value) share an entry (no pixel changes on screen).
Beyond that nothing is merged without the user's OK: `analyze` proposes the merges (propose: the 15 colours of the
sheet's own that keep the picture closest, i.e. the fewest pixels times their CIEDE2000 colour difference; every other
colour goes to its nearest kept colour; only the new sheets' colours move, never a kept frame's), APPROVED_MERGES holds
the ones the user approved, and a part that is still over 15 is not installed. `simple` draws the proposals for the
user (sheet colours beside the merged ones).
"""
import os, sys, json
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..'))
sys.path.insert(0, HERE)
import sprites, mcss  # noqa: E402
import sprite_community as C  # noqa: E402

GEN5 = C.GEN5
SHOTS = os.path.join(ROOT, 'screenshots', 'emerald_player_sprites_2026-12-03')
DIRS = C.DIRS
VERSIONS = {
    'emerald': dict(overlay='emerald', outfit='Emerald outfit',
                    brendan='emerald/brendan_emerald_sheet_crueldude100.png',
                    may='emerald/may_emerald_sheet_Luckygirl88.png'),
    'sapphire': dict(overlay=None, outfit='Ruby/Sapphire outfit (user-approved recolour)',
                     brendan='rs/brendan_rs_recolor_crueldude100.png', may='rs/may_rs_recolor_Luckygirl88.png'),
}
AUTHOR = dict(brendan='crueldude100', may='Luckygirl88')
SHEET_SIZE = dict(brendan=(710, 209), may=(442, 227))
# background: white around the figures; crueldude100's panels (grey back texture, green front texture) are clear
# everywhere (their colours occur nowhere else); Luckygirl88 never uses pure white, so all of it is clear (the white
# gaps between arms, legs and hair are background too)
BG = dict(brendan=dict(outside=[(255, 255, 255)], every=[(160, 160, 160), (88, 200, 104)]),
          may=dict(outside=[], every=[(255, 255, 255)]))

# frames (x0, y0, x1, y1[, 'm' mirrored]) on the sheet, stand first, Black 2's direction order
WALK = {
    'brendan': {'up': [(266, 37, 287, 68), (297, 36, 318, 68), (323, 36, 344, 68)],
                'down': [(269, 0, 290, 31), (300, 0, 321, 32), (326, 0, 347, 32)],
                'left': [(291, 108, 310, 139), (267, 108, 286, 140), (323, 108, 342, 140)],
                'right': [(299, 70, 318, 101), (267, 70, 286, 102), (323, 70, 342, 102)]},
    'may': {'up': [(89, 9, 113, 35), (119, 8, 143, 36), (119, 8, 143, 36, 'm')],
            'down': [(61, 8, 85, 35), (61, 39, 85, 68), (61, 39, 85, 68, 'm')],
            'left': [(92, 39, 110, 66), (123, 38, 141, 66), (64, 71, 82, 99)],
            'right': [(92, 39, 110, 66, 'm'), (123, 38, 141, 66, 'm'), (64, 71, 82, 99, 'm')]},
}
WALK_NOTE = dict(brendan='walk: the sheet\'s 12 frames',
                 may='walk: the sheet\'s 7 frames (down / up second step = the step mirrored; right = left mirrored)')
OW_BASE = dict(brendan=231, may=240)
OW_NAME = dict(brendan=C.BRENDAN_NAMES, may=C.MAY_NAMES)
GREY_PANEL = (0, 0, 256, 128)                     # crueldude100's back parts texture (Hilbert's layout)
GREEN_PANEL = (454, 8, 710, 136)                   # crueldude100's front parts texture (front 41's layout)
BACK_LAYOUT = dict(brendan=11, may=12)             # Black 2's Hilbert / Hilda back sprites
FRONT_LAYOUT = dict(brendan=41, may=108)
# May's one picture on 108's parts: 108's gesture (a hat lifted) garbles her ball hand and a shoe (review), so the intro
# shows the standing figure (static_intro, as sprite_community.PARTS_STILL_INTRO); the art is unchanged
FRONT_STATIC_INTRO = dict(brendan=False, may=True)
# the walking frames go in (True) or the overworld stays as the NEW set has it (False). User 2026-12-03: battle only
# (front, back, trainer card), both characters, every version: the kept run / bike / surf ... frames are another
# artist's drawing (May: DiegoWT's ORAS May, another outfit and hair colour), so the walk would not match them
WALK_INSTALL = dict(brendan=False, may=False)
KEPT_LOOK = {   # what the kept overworld frames look like beside the new walking frames (review)
    ('brendan', 'emerald'): 'the kept run / bike / surf / item / throw frames are hyo-oppa\'s Emerald Brendan: same '
                            'outfit, another artist\'s drawing',
    ('brendan', 'sapphire'): 'the kept run / bike / surf / item / throw / fishing frames are hyo-oppa\'s Sapphire '
                             'Brendan (white knit hat), the recolour walks with the headband: he changes look when he '
                             'runs or rides',
    ('may', 'emerald'): 'the kept run / bike / surf / item / throw / fishing frames are DiegoWT\'s ORAS May (red bow, '
                        'light brown hair): she changes outfit when she runs or rides; WALK_INSTALL = False keeps '
                        'her overworld as it is now',
    ('may', 'sapphire'): 'the kept run / bike / surf / item / throw / fishing frames are DiegoWT\'s ORAS May (red bow, '
                         'light brown hair), the recolour walks in the Sapphire bandana: she changes look when she '
                         'runs or rides; WALK_INSTALL = False keeps her overworld as it is now',
}
MAY_FRONT = (10, 7, 44, 80)
# May's back parts: (rect on the sheet, Hilda's cell, texture (u, v) of the part's top-left; bodies end on row 127)
MAY_BACK = [((6, 87, 53, 190), 0, (7, 25)), ((80, 78, 142, 190), 5, (58, 16)), ((169, 105, 246, 188), 6, (120, 45)),
            ((267, 107, 313, 132), 7, (194, 3)), ((324, 108, 340, 139), 2, (218, 40)),
            ((277, 135, 301, 175), 3, (193, 84)), ((312, 139, 341, 178), 4, (226, 84))]
MAY_BACK_EXCLUDE = [(64, 71, 82, 99)]              # the overworld frame reaching into body 2's rectangle
MAY_SPILL = dict(cell=1, mc=4, node=1, blank=(0, 0, 8))   # see the docstring (throw body wider than Hilda's cell 6)
UNUSED = dict(brendan=['portrait (370,0)-(438,64): no matching slot',
                       'fronts on white (359,132)-(382,209), (387,132)-(421,209): the green panel is the same figure '
                       'as parts (and has the intro gesture)'],
              may=['portrait (158,19)-(254,84): no matching slot'])

CUT_ROW = mcss.ORIGIN[1] - 1      # sprite row -1, every back's cut edge (sprite_upgrade_player_backs.CUT_ROW; defined
                                  # here too so the sr-next patch does not need back_sprites_bottom.patch first)
SR_PATCH = os.path.join(HERE, 'release_kit', 'next', 'players_community_sr.patch')
SR_BRANCH = 'sr-next'

# Merges the user approved: {version: {'<who> <group>': {from rgb: to rgb}}}, group = overworld (all its sheets),
# front or back (`analyze` prints the proposals). User 2026-12-03 (via the lead): all four characters' battle merges
# exactly as proposed (propose: weighted k-medoids, CIEDE2000; merges_simple_*.png), applied after the DS rounding
APPROVED_MERGES = {
    'emerald': {
        'brendan front': {   # 4 merges, 45 pixels
            (80, 48, 40): (96, 64, 72), (232, 240, 240): (248, 248, 248), (176, 64, 56): (186, 72, 48),
            (88, 80, 112): (96, 64, 72),
        },
        'brendan back': {   # 8 merges, 32 pixels
            (32, 56, 80): (56, 64, 64), (29, 29, 26): (44, 44, 40), (127, 111, 91): (128, 104, 96),
            (23, 23, 21): (0, 0, 0), (8, 8, 8): (0, 0, 0), (152, 144, 136): (176, 160, 152),
            (80, 48, 32): (112, 80, 56), (243, 213, 175): (247, 226, 202),
        },
        'may front': {   # 14 merges, 116 pixels
            (198, 216, 186): (128, 168, 104), (80, 64, 56): (56, 40, 40), (191, 136, 100): (176, 128, 88),
            (216, 80, 88): (228, 94, 69), (128, 48, 72): (120, 64, 64), (248, 248, 248): (232, 232, 248),
            (192, 72, 104): (120, 64, 64), (184, 184, 192): (232, 232, 248), (122, 122, 122): (72, 96, 88),
            (40, 56, 64): (48, 48, 56), (217, 64, 26): (228, 94, 69), (251, 106, 64): (228, 94, 69),
            (184, 120, 96): (176, 128, 88), (120, 72, 88): (120, 64, 64),
        },
        'may back': {   # 18 merges, 1429 pixels
            (64, 48, 40): (80, 64, 56), (96, 72, 48): (80, 64, 56), (152, 144, 136): (184, 168, 160),
            (8, 8, 8): (0, 0, 0), (56, 64, 64): (72, 72, 72), (120, 120, 112): (72, 96, 88),
            (103, 99, 114): (72, 72, 72), (240, 240, 240): (232, 232, 248), (56, 40, 40): (80, 64, 56),
            (16, 16, 18): (0, 0, 0), (248, 216, 200): (248, 216, 192), (192, 184, 168): (208, 200, 192),
            (184, 160, 152): (184, 168, 160), (88, 88, 80): (72, 72, 72), (114, 114, 158): (152, 152, 184),
            (228, 94, 69): (223, 66, 38), (68, 65, 75): (48, 48, 56), (209, 57, 31): (223, 66, 38),
        },
    },
    'sapphire': {
        'brendan front': {   # 7 merges, 123 pixels
            (200, 192, 200): (216, 224, 232), (80, 48, 40): (96, 64, 72), (232, 240, 240): (248, 248, 248),
            (176, 64, 56): (186, 72, 48), (88, 80, 112): (49, 65, 106), (216, 168, 136): (216, 160, 128),
            (11, 11, 11): (0, 0, 0),
        },
        'brendan back': {   # 10 merges, 80 pixels
            (32, 56, 80): (36, 52, 94), (29, 29, 26): (44, 44, 40), (127, 111, 91): (128, 104, 96),
            (23, 23, 21): (0, 0, 0), (49, 65, 106): (36, 52, 94), (8, 8, 8): (0, 0, 0),
            (152, 144, 136): (176, 160, 152), (112, 90, 58): (112, 80, 56), (80, 48, 32): (112, 80, 56),
            (243, 213, 175): (247, 226, 202),
        },
        'may front': {   # 15 merges, 145 pixels
            (44, 22, 14): (56, 40, 40), (223, 66, 38): (228, 94, 69), (253, 176, 150): (216, 160, 120),
            (80, 64, 56): (56, 40, 40), (191, 136, 100): (176, 128, 88), (216, 80, 88): (228, 94, 69),
            (128, 48, 72): (120, 64, 64), (248, 248, 248): (232, 232, 248), (192, 72, 104): (120, 64, 64),
            (184, 184, 192): (232, 232, 248), (122, 122, 122): (152, 152, 184), (40, 56, 64): (48, 48, 56),
            (217, 64, 26): (228, 94, 69), (184, 120, 96): (176, 128, 88), (120, 72, 88): (120, 64, 64),
        },
        'may back': {   # 18 merges, 1533 pixels
            (64, 48, 40): (80, 64, 56), (96, 72, 48): (80, 64, 56), (152, 144, 136): (184, 168, 160),
            (8, 8, 8): (0, 0, 0), (208, 200, 192): (184, 168, 160), (56, 64, 64): (72, 72, 72),
            (103, 99, 114): (72, 72, 72), (240, 240, 240): (232, 232, 248), (56, 40, 40): (44, 22, 14),
            (16, 16, 18): (0, 0, 0), (248, 216, 200): (248, 216, 192), (192, 184, 168): (184, 168, 160),
            (184, 160, 152): (184, 168, 160), (88, 88, 80): (72, 72, 72), (114, 114, 158): (152, 152, 184),
            (228, 94, 69): (223, 66, 38), (68, 65, 75): (48, 48, 56), (209, 57, 31): (223, 66, 38),
        },
    },
}


def name_of(who, ver):
    return f'{who}_{ver}_cd' if who == 'brendan' else f'{who}_{ver}_lg'


def load(who, ver):
    """RGBA sheet (background clear), registered with sprite_community so its crop / place_group work on it."""
    from PIL import Image
    n = name_of(who, ver)
    if n in C._sheets:
        return C._sheets[n]
    f = VERSIONS[ver][who]
    im = Image.open(os.path.join(C.INCOMING, f))
    assert im.size == SHEET_SIZE[who], (f, im.size)
    a = np.array(im.convert('RGBA')).copy()
    m = np.zeros(a.shape[:2], bool)
    for c in BG[who]['outside']:
        m |= np.all(a[..., :3] == c, -1)
    clear = C._outside(m)
    for c in BG[who]['every']:
        clear |= np.all(a[..., :3] == c, -1)
    a[..., 3] = np.where(clear, 0, 255)
    a[clear] = 0
    C.SHEETS[n] = dict(file=f, author=AUTHOR[who], bg='sprite_community_players.load')
    C._sheets[n] = a
    return a


def out_dir(kind, ver):
    ov = VERSIONS[ver]['overlay']
    return os.path.join(GEN5, *kind.split('/'), *([ov] if ov else []))


def folder_of(kind, code, ver):
    d = out_dir(kind, ver)
    hits = [os.path.join(d, x) for x in sorted(os.listdir(d)) if x.split('-')[0] == f'{code:03d}'] \
        if os.path.isdir(d) else []
    return hits[0] if hits else None


def _pal_png(path):
    from PIL import Image
    im = Image.open(path)
    p = im.getpalette()[:48]
    return np.array(im), [tuple(p[3 * i:3 * i + 3]) for i in range(16)]


def installed_frames(code, ver):
    """RGBA frames of the overworld folder the NEW set shows now for `code` (and its source line)."""
    f = folder_of('overworld', code, ver)
    meta = sprites.read_json(os.path.join(f, 'sprite.json'))
    out = []
    for fn in sorted(x for x in os.listdir(f) if x.startswith('frame_')):
        a, pal = _pal_png(os.path.join(f, fn))
        im = np.zeros(a.shape + (4,), np.uint8)
        for i in range(1, 16):
            im[a == i] = (*pal[i], 255)
        out.append(im)
    return out, meta.get('source', ''), f


# ------------------------------------------------------------------------------------------------ overworld

def walk_groups(who, ver):
    """{direction: place_group result}; feet on Black 2's row 30, or 31 where the sheet's steps reach one row higher
    than the standing frame (crueldude100's up row: every pixel kept, the row's own bob kept)."""
    load(who, ver)
    out = {}
    for d in DIRS:
        for feet in (30, 31):
            g = C.place_group(name_of(who, ver), WALK[who][d], feet=feet)
            if all(l == 0 for _, l, _ in g):
                break
        out[d] = g
    return out


def ow_plan(who, ver):
    """{code: (name, [(RGBA frame, lost pixels, note, new art?)], kept source)} for the codes the walking frames touch."""
    base = OW_BASE[who]
    walk = walk_groups(who, ver)
    def w(d, i, note):
        return (walk[d][i][0], walk[d][i][1], note, True)
    plan = {}
    kept, src, _ = installed_frames(base, ver)
    assert len(kept) == 24, (base, len(kept))
    plan[base] = ('walk-run', [w(d, i, f'walk {d}') for d in DIRS for i in range(3)] +
                  [(f, 0, 'run (kept: ' + src + ')', False) for f in kept[12:]], src)
    plan[base + 5] = ('action5', [w('left', 0, 'left standing (no turning frames)')] * 2 +
                      [w('up', 0, 'up standing (no turning frames)')] * 3, '')
    plan[base + 7] = ('balance', [w(d, i, f'balance {d}: walking frame (no balance frames)') for d in DIRS
                                  for i in (0, 1, 0, 2)], '')
    return plan


# ------------------------------------------------------------------------------------------------ colours

def ds_map(frames):
    """{colour: colour} joining the colours the DS shows as one (same 5-bit value) into the most used of them (no change
    on screen)."""
    c = C.colours_of(frames)
    best = {}
    for k, v in c.items():
        d = tuple(x >> 3 for x in k)
        if d not in best or v > c[best[d]]:
            best[d] = k
    return {k: best[tuple(x >> 3 for x in k)] for k in c if best[tuple(x >> 3 for x in k)] != k}


def recolour(frames, mapping):
    out = []
    for f in frames:
        f = f.copy()
        for a, b in mapping.items():
            sel = np.all(f[..., :3] == a, -1) & (f[..., 3] > 0)
            f[sel, :3] = b
        out.append(f)
    return out


def de00(lab1, lab2):
    """CIEDE2000 colour difference of CIE Lab arrays (broadcasting)."""
    l1, a1, b1 = (np.asarray(lab1, float)[..., i] for i in range(3))
    l2, a2, b2 = (np.asarray(lab2, float)[..., i] for i in range(3))
    cm = (np.hypot(a1, b1) + np.hypot(a2, b2)) / 2
    g = 0.5 * (1 - np.sqrt(cm ** 7 / (cm ** 7 + 25.0 ** 7)))
    a1p, a2p = (1 + g) * a1, (1 + g) * a2
    c1p, c2p = np.hypot(a1p, b1), np.hypot(a2p, b2)
    h1p, h2p = np.degrees(np.arctan2(b1, a1p)) % 360, np.degrees(np.arctan2(b2, a2p)) % 360
    zero = c1p * c2p == 0
    dh = h2p - h1p
    dh = np.where(zero, 0, np.where(dh > 180, dh - 360, np.where(dh < -180, dh + 360, dh)))
    dH = 2 * np.sqrt(c1p * c2p) * np.sin(np.radians(dh / 2))
    lm, cpm, hs = (l1 + l2) / 2, (c1p + c2p) / 2, h1p + h2p
    hm = np.where(zero, hs, np.where(np.abs(h1p - h2p) <= 180, hs / 2, np.where(hs < 360, (hs + 360) / 2,
                                                                                   (hs - 360) / 2)))
    T = (1 - 0.17 * np.cos(np.radians(hm - 30)) + 0.24 * np.cos(np.radians(2 * hm))
         + 0.32 * np.cos(np.radians(3 * hm + 6)) - 0.20 * np.cos(np.radians(4 * hm - 63)))
    rt = -np.sin(np.radians(60 * np.exp(-((hm - 275) / 25) ** 2))) * 2 * np.sqrt(cpm ** 7 / (cpm ** 7 + 25.0 ** 7))
    sl = 1 + 0.015 * (lm - 50) ** 2 / np.sqrt(20 + (lm - 50) ** 2)
    sc, sh = 1 + 0.045 * cpm, 1 + 0.015 * cpm * T
    dl, dc = (l2 - l1) / sl, (c2p - c1p) / sc
    return np.sqrt(dl ** 2 + dc ** 2 + (dH / sh) ** 2 + rt * dc * (dH / sh))


def propose(frames, editable, limit=15, restarts=30):
    """Merges down to `limit` colours: the `limit` colours of the frames' own that keep the picture closest (least
    pixels x CIEDE2000 difference in total; weighted k-medoids: greedy start, then swaps, from 30 seeded random starts
    too), each other colour into its nearest kept colour. Colours not in `editable` (kept frames') always stay.
    [(from, to, pixels, dE00)] most pixels first, and the mapping {from: to}."""
    counts = {tuple(int(v) for v in k): int(n) for k, n in C.colours_of(frames).items()}
    cols = list(counts)
    if len(cols) <= limit:
        return [], {}
    lab = C._lab(np.array(cols, float))
    D = de00(lab[:, None, :], lab[None, :, :])
    w = np.array([counts[c] for c in cols], float)
    n = len(cols)
    fixed = [i for i, c in enumerate(cols) if c not in editable]
    assert len(fixed) <= limit, (len(fixed), limit)
    cost = lambda S: float((w * D[:, S].min(1)).sum()) if S else float('inf')
    S = list(fixed)
    while len(S) < limit:
        S.append(min((j for j in range(n) if j not in S),
                     key=lambda j: cost(S + [j]) if S else float((w * D[:, j]).sum())))
    starts = [S]
    rng = np.random.default_rng(0)
    free = [j for j in range(n) if j not in fixed]
    starts += [fixed + [int(j) for j in rng.choice(free, limit - len(fixed), replace=False)] for _ in range(restarts)]
    best = None
    for S in starts:
        c, better = cost(S), True
        while better:
            better = False
            for si in range(len(S)):
                if S[si] in fixed:
                    continue
                for j in range(n):
                    if j not in S:
                        T = S[:si] + [j] + S[si + 1:]
                        ct = cost(T)
                        if ct < c - 1e-9:
                            S, c, better = T, ct, True
        if best is None or c < best[0]:
            best = (c, sorted(S))
    keep = best[1]
    final, steps = {}, []
    for i in range(n):
        if i not in keep:
            j = min(keep, key=lambda k: D[i, k])
            final[cols[i]] = cols[j]
            steps.append((cols[i], cols[j], counts[cols[i]], float(D[i, j])))
    steps.sort(key=lambda st: (-st[2], st[3]))
    return steps, final


def prepare(frames, editable, ver, group, unique=None):
    """(frames as installed, report) for one group of frames that must look alike (one character's overworld sheets,
    its front, its back): DS rounding, then the approved merges; the report has the counts and the proposals."""
    exact = len(C.colours_of(frames))
    fr = recolour(frames, ds_map(frames))
    key = lambda k: tuple(int(v) for v in k)
    ed = {key(k) for k in C.colours_of([f for f, e in zip(fr, editable) if e])} - \
        {key(k) for k in C.colours_of([f for f, e in zip(fr, editable) if not e])}
    ds = len(C.colours_of(fr))
    approved = APPROVED_MERGES[ver].get(group, {})
    fr = recolour(fr, approved)
    n = len(C.colours_of(fr))
    steps, final = propose(fr[:unique], ed)          # unique: the frames counted once (the other sheets repeat them)
    return fr, dict(exact=exact, ds=ds, after_approved=n, ok=n <= 15, proposed=steps, proposed_map=final,
                    approved=approved)


# ------------------------------------------------------------------------------------------------ battle back

def part_crop(who, ver, r):
    """crop of one of May's back parts without the pixels of other figures reaching into its rectangle"""
    c = C.crop(name_of(who, ver), r)
    for X0, Y0, X1, Y1 in MAY_BACK_EXCLUDE:
        c[max(0, Y0 - r[1]):max(0, Y1 - r[1]), max(0, X0 - r[0]):max(0, X1 - r[0])] = 0
    return c


def back_texture(who, ver):
    """(RGBA 128x256 parts texture on Hilbert's / Hilda's cells, node edits)."""
    a = load(who, ver)
    if who == 'brendan':
        x0, y0, x1, y1 = GREY_PANEL
        return a[y0:y1, x0:x1].copy(), []
    import sprite_upgrade_player_backs as PB
    e, dtex, dpal, sp = PB.donor(BACK_LAYOUT[who])
    T = np.zeros((128, 256 + 64, 4), np.uint8)              # room on the right for the spill (see the docstring)
    n = name_of(who, ver)
    mine = {}
    for r, ci, (u, v) in MAY_BACK:
        c = part_crop(who, ver, r)
        ys, xs = np.nonzero(c[..., 3])
        c = c[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
        assert v + c.shape[0] <= 128
        assert C.paste(T, c, v, u) == 0
        mine[ci] = np.zeros(T.shape[:2], bool)
        mine[ci][v:v + c.shape[0], u:u + c.shape[1]] = c[..., 3] > 0
    own = {ci: np.zeros((128, 256 + 64), bool) for ci in range(len(sp.cells))}
    for ci, cl in enumerate(sp.cells):
        for (x, y, w, h, u, v, hf, vf) in cl or []:
            own[ci][v:v + h, u:u + w] = True
    tex = T[:, :256].copy()
    spill = T[:, 256:]
    # the throw body's pixels outside cell 6 (right of column 191): into cell 1, shown by multi-cell 4's spare node
    sel = mine[6] & ~own[6]
    edits = []
    if sel.any():
        ys, xs = np.nonzero(sel)
        cell, mc, node = MAY_SPILL['cell'], MAY_SPILL['mc'], MAY_SPILL['node']
        # sprite position of texture (u, v) of cell 6 in multi-cell 4 (node 0) = node + its OAM offset
        def tex_to_sprite(ci, nx, ny):
            X, Y, U, V = mcss.cell_pixels(sp.cells[ci], (0, 1, 1, nx, ny))
            return {(int(u), int(v)): (int(x), int(y)) for x, y, u, v in zip(X, Y, U, V)}
        n6 = sp.nmcr[mc][0]
        m6 = tex_to_sprite(6, n6['x'], n6['y'])
        (u6, v6), (sx6, sy6) = next(iter(m6.items()))
        to_sprite = lambda u, v: (sx6 + u - u6, sy6 + v - v6)      # cell 6 is unrotated, one-to-one
        m1 = tex_to_sprite(cell, 0, 0)
        cu0 = min(u for u, v in m1); cv0 = min(v for u, v in m1)
        cw = max(u for u, v in m1) - cu0 + 1; ch = max(v for u, v in m1) - cv0 + 1
        vy0 = int(ys.min())
        assert xs.max() - xs.min() < cw and ys.max() - vy0 < ch, 'the spill does not fit cell 1'
        assert not (tex[own[cell][:, :256]][..., 3] > 0).any(), 'cell 1 is not free'
        tex[sel[:, :256]] = 0
        for y, x in zip(ys, xs):
            tex[cv0 + y - vy0, cu0 + x - 192] = T[y, x]
        sx, sy = to_sprite(192, vy0)                     # sprite position of the spill's corner
        ox, oy = m1[(cu0, cv0)]                          # cell 1's corner with the node at (0, 0)
        import sprite_upgrade_player_backs as PB2
        edits = [dict(mc=mc, node=node, seq=PB2.seq_of(sp, cell), x=int(sx - ox), y=int(sy - oy)),
                 dict(mc=MAY_SPILL['blank'][0], node=MAY_SPILL['blank'][1], seq=MAY_SPILL['blank'][2])]
    return tex, edits


def back_sprite(who, ver, tex_idx, edits):
    import sprite_upgrade_player_backs as PB
    s = BACK_LAYOUT[who]
    e, dtex, dpal, sp = PB.donor(s)
    e2 = list(e)
    if edits:
        e2[8 * s + 4] = mcss.set_nodes(e[8 * s + 4], edits)
    return mcss.Sprite(e2, 8 * s), (e, dtex, dpal, sp)


def back_check(sp, tex):
    """Every frame of both animations: the lowest drawn row (canvas); anim 0 must end on the cut row, every frame below
    the screen's last row (sprite row -9 = canvas 119, origin at screen (46, 200))."""
    import sprite_upgrade_player_backs as PB
    lows = {}
    for an in (0, 1):
        for t in range(sp.length(an)):
            r = mcss.render(sp, tex, an, t)
            ys = np.nonzero(r.any(1))[0]
            lows[(an, t)] = int(ys.max()) if len(ys) else -1
    ok = lows[(0, 0)] == CUT_ROW and all(v >= mcss.ORIGIN[1] - 8 for v in lows.values())
    return ok, lows


def still_of(sp, tex, dtex, dstill):
    still, lost, off = C.parts_still(sp, tex, dtex, dstill)
    return still, lost


# ------------------------------------------------------------------------------------------------ battle front

def front_rgba(who, ver):
    a = load(who, ver)
    if who == 'brendan':
        x0, y0, x1, y1 = GREEN_PANEL
        return a[y0:y1, x0:x1].copy()
    return C.front_still(name_of(who, ver), MAY_FRONT)


def index(frames):
    idx, pal, merges, n = C.index_frames(frames, near=0)
    assert not merges
    return idx, pal, n


def _index_preview(frames):
    """index() for previews: any number of colours (up to 255)."""
    idx, pal = _index_any(frames)
    assert len(pal) < 256, len(pal)
    return [a.astype(np.uint8) for a in idx], pal, len(pal) - 1


def front_build(who, ver, rgba, preview=False):
    """(parts 128x256, still 80x80, palette, sprite, report) of the front on its layout (the sprite as the game plays
    it: with FRONT_STATIC_INTRO the intro shows the standing figure). preview: any number of colours (pictures only)."""
    index_ = _index_preview if preview else index
    import sprite_upgrade as U
    layout = FRONT_LAYOUT[who]
    dparts, dstill, dpal, sp = U.tr_donor(layout)
    if FRONT_STATIC_INTRO[who]:
        e = list(U.tr_entries())
        e[8 * layout + 5] = mcss.static_intro(e[8 * layout + 5])
        sp = mcss.Sprite(e, 8 * layout)
    if who == 'brendan':                                 # drawn on 41's parts: as drawn
        (tex,), pal, n = index_([rgba])
        used = np.zeros(tex.shape, bool)
        for cell in sp.cells:
            for (x, y, w, h, u, v, hf, vf) in cell or []:
                used[v:v + h, u:u + w] = True
        still, lost = still_of(sp, tex, dparts, dstill)
        return tex, still, pal, sp, dict(unshown=int(((tex != 0) & ~used).sum()), still_lost=lost, colours=n)
    (still,), pal, n = index_([rgba])                    # one picture: onto 108's parts (sprite_community.front_sprite)
    off = mcss.still_offset(sp, dparts, dstill)
    W, H = mcss.CANVAS
    ys, xs = np.nonzero(still)
    whole, partsm = mcss.coverage(sp, dparts)
    def lost(dx, dy):
        X_, Y_ = xs + off[0] + dx, ys + off[1] + dy
        ok = (X_ >= 0) & (X_ < W) & (Y_ >= 0) & (Y_ < H)
        return (int((~ok).sum() + (~whole[Y_[ok], X_[ok]]).sum()), int((~ok).sum() + (~partsm[Y_[ok], X_[ok]]).sum()))
    shifts = sorted(((dx, dy) for dx in range(-12, 13) for dy in range(-4, 3)), key=lambda d: abs(d[0]) + abs(d[1]))
    dx, dy = min(shifts, key=lambda d: lost(*d))
    fig = np.zeros((H, W), np.uint8)
    fig[ys + off[1] + dy, xs + off[0] + dx] = still[ys, xs]
    outline = int(np.argmin([sum(c) if i else 999 for i, c in enumerate(pal)]))
    parts, rep = mcss.distribute(sp, dparts, fig, outline)
    return parts, still, pal, sp, dict(rep, shift=(dx, dy), colours=n,
                                       unshown=rep['lost_in_whole'] + rep['lost_in_parts'], still_lost=0)


# ------------------------------------------------------------------------------------------------ analysis

def parts_of(who, ver):
    """{part: (frames RGBA, editable flags, what)} for every Black 2 sheet / picture this tool writes."""
    out = {}
    for code, (name, fr, src) in (ow_plan(who, ver) if WALK_INSTALL[who] else {}).items():
        out[code] = ([f for f, _, _, _ in fr], [e for _, _, _, e in fr], f'overworld {code} {name}',
                     sum(l for _, l, _, _ in fr))
    out['front'] = ([front_rgba(who, ver)], [True], 'battle front', 0)
    tex, edits = back_texture(who, ver)
    out['back'] = ([tex], [True], 'battle back', 0)
    return out


def analyze(ver='emerald', who_list=('brendan', 'may')):
    """{(who, group): (frames as installed, report)}; group = 'overworld' (all codes: report['codes'] maps each code to
    its slice of the frames and colour count), 'front', 'back'."""
    rep = {}
    for who in who_list:
        P = parts_of(who, ver)
        ow = [k for k in P if isinstance(k, int)]
        groups = ([('overworld', ow)] if WALK_INSTALL[who] else []) + [('front', ['front']), ('back', ['back'])]
        for g, keys in groups:
            frames = sum((P[k][0] for k in keys), [])
            ed = sum((P[k][1] for k in keys), [])
            fr, r = prepare(frames, ed, ver, f'{who} {g}', unique=len(P[keys[0]][0]))
            codes, at = {}, 0
            for k in keys:
                m = len(P[k][0])
                codes[k] = dict(slice=(at, at + m), what=P[k][2], lost=P[k][3],
                                colours=len(C.colours_of(fr[at:at + m])),
                                exact=len(C.colours_of(frames[at:at + m])))
                at += m
            r.update(codes=codes, what=', '.join(P[k][2] for k in keys), lost=sum(P[k][3] for k in keys),
                     ok=r['ok'] and all(c['colours'] <= 15 for c in codes.values()))
            rep[(who, g)] = (fr, r)
    return rep


def report_lines(rep):
    lines = []
    for (who, g), (fr, r) in rep.items():
        lines.append(f"{'OK  ' if r['ok'] and not r['lost'] else 'OVER'} {who} {g}: {r['exact']} colours, {r['ds']} on "
                     f"the DS" + (f", {r['after_approved']} after the approved merges" if r['approved'] else '')
                     + (f", {r['lost']} pixels outside the frame" if r['lost'] else ''))
        if len(r['codes']) > 1:
            for k, c in r['codes'].items():
                lines.append(f"       {c['what']}: {c['exact']} colours, {c['colours']} after DS rounding"
                             + (f", {c['lost']} pixels lost" if c['lost'] else ''))
        if r['after_approved'] > 15:
            px = sum(n for _, _, n, _ in r['proposed'])
            lines.append(f"       proposed: {len(r['proposed'])} merges, {px} pixels change (only the new sheet's "
                         "colours move):")
            for a, b, n, d in r['proposed']:
                lines.append(f'         {a} -> {b}: {n} px (dE00 {d:.1f})')
    return lines


# ------------------------------------------------------------------------------------------------ writing

def _write_overworld(code, name, frames, note, source, ver, merged):
    don, meta = C._donor_frames(code)
    assert len(frames) == len(don) and frames[0].shape[:2] == don[0].shape[:2], (code, len(frames), len(don))
    idx, pal, n = index(frames)
    kind_dir = out_dir('overworld', ver)
    folder = os.path.join(kind_dir, f'{code:03d}-{name}')
    C._replace_folder(kind_dir, code, folder)
    os.makedirs(folder, exist_ok=True)
    sprites.write_pal(os.path.join(folder, 'palette.pal'), pal)
    w, h = meta['size']
    for i, a in enumerate(idx):
        sprites.write_png(os.path.join(folder, f'frame_{i:02d}.png'), a.tobytes(), w, h, pal)
    sprites.write_json(os.path.join(folder, 'sprite.json'), dict(
        kind='overworld', code=code, sheet=meta['sheet'], frames=len(idx), size=meta['size'],
        controller=meta['controller'], textures=meta['textures'], palette=meta['palette'], name=name, note=note,
        source=source, colours=n, merged_colours=[[list(a), list(b)] for a, b in merged.items()],
        made_by='b2tools/sprite_community_players.py'))
    return folder


def _src(who, ver):
    return f"community: src/sprites/community/incoming/{VERSIONS[ver][who]} by {AUTHOR[who]}"


def _write_trainer(side, slot, who, ver, parts, still, pal, n, extra, merged):
    kind_dir = out_dir(f'trainer/{side}', ver)
    folder = os.path.join(kind_dir, f'{slot:03d}-{who}')
    C._replace_folder(kind_dir, slot, folder)
    os.makedirs(folder, exist_ok=True)
    sprites.write_pal(os.path.join(folder, 'palette.pal'), pal)
    sprites.write_png(os.path.join(folder, 'parts.png'), parts.tobytes(), 256, 128, pal)
    sprites.write_png(os.path.join(folder, 'static.png'), still.tobytes(), 80, 80, pal)
    meta = dict(kind='trainer', side=side, sprite=slot, archive=sprites.ARC_TR[side], files=sprites.tr_files(slot),
                name=who, colours=n, merged_colours=[[list(a), list(b)] for a, b in merged.items()],
                made_by='b2tools/sprite_community_players.py', **extra)
    sprites.write_json(os.path.join(folder, 'sprite.json'), meta)
    return folder


def build(ver='emerald', who_list=('brendan', 'may')):
    rep = analyze(ver, who_list)
    done, waiting = [], []
    outfit = VERSIONS[ver]['outfit']
    for who in who_list:
        slot = 0 if who == 'brendan' else 1
        title = 'Brendan' if who == 'brendan' else 'May'
        plan = ow_plan(who, ver) if WALK_INSTALL[who] else {}
        allf, r = rep.get((who, 'overworld'), (None, None))
        if not WALK_INSTALL[who]:
            waiting.append(f'{who} overworld: left as it is (WALK_INSTALL: battle only, user 2026-12-03)')
        elif r['ok'] and not r['lost']:  # one player, one set: all three sheets or none (the walk shows in all three)
            for code, (name, fr, src) in plan.items():
                a0, a1 = r['codes'][code]['slice']
                frames = allf[a0:a1]
                note = f'{title} (player, {outfit}), {name}: ' + '; '.join(dict.fromkeys(t for _, _, t, _ in fr))
                source = _src(who, ver) + f' ({WALK_NOTE[who]})' + (f'; run kept from: {src}' if src else '')
                done.append(_write_overworld(code, f'{who}-{name}', frames, note, source, ver, r['approved']))
        else:
            waiting.append(f'{who} overworld {sorted(plan)}: over 15 colours, waiting for merges (analyze)')
        frames, r = rep[(who, 'front')]
        if r['ok']:
            parts, still, pal, sp, fr = front_build(who, ver, frames[0])
            assert fr['unshown'] == 0 and fr['still_lost'] == 0, fr
            extra = dict(note=f'{title} (rival battles, Hall of Fame), {outfit}', source=_src(who, ver),
                         layout=(f'drawn on the parts of Black 2 front sprite {FRONT_LAYOUT[who]} (its cells and '
                                 'animations)') if who == 'brendan' else
                         f'parts and animations of Black 2 front sprite {FRONT_LAYOUT[who]}',
                         mcss_from=FRONT_LAYOUT[who])
            if FRONT_STATIC_INTRO[who]:
                extra['static_intro'] = True
            done.append(_write_trainer('front', slot, who, ver, parts, still, pal, fr['colours'], extra, r['approved']))
        else:
            waiting.append(f'{who} front: over 15 colours, waiting for merges')
        frames, r = rep[(who, 'back')]
        if r['ok']:
            tex_rgba = frames[0]
            (tex,), pal, n = index([tex_rgba])
            _, edits = back_texture(who, ver)
            sp, (e, dtex, dpal, dsp) = back_sprite(who, ver, tex, edits)
            ok, lows = back_check(sp, tex)
            assert ok, lows
            still = np.frombuffer(bytes(sprites.tr_decode_image(e[8 * BACK_LAYOUT[who]], 'static')[2]),
                                  np.uint8).reshape(80, 80)     # Black 2's backs' stills are blank: kept so
            assert not still.any()
            extra = dict(note=f'{title} (player back), {outfit}', source=_src(who, ver),
                         layout=f'drawn on the parts of Black 2 back sprite {BACK_LAYOUT[who]} '
                                f'({"Hilbert" if who == "brendan" else "Hilda"}; its cells and throw)',
                         mcss_from=BACK_LAYOUT[who])
            if edits:
                extra['node_edits'] = edits
            done.append(_write_trainer('back', slot, who, ver, tex, still, pal, n, extra, r['approved']))
        else:
            waiting.append(f'{who} back: over 15 colours, waiting for merges')
    return report_lines(rep), [os.path.relpath(d, ROOT) for d in done], waiting


# ------------------------------------------------------------------------------------------------ review

def _rgba_any(a, pal):
    from PIL import Image
    o = np.zeros(a.shape + (4,), np.uint8)
    for i, c in enumerate(pal):
        if i:
            o[a == i] = (*c, 255)
    return Image.fromarray(o)


def _index_any(frames):
    """Index pictures for previews (any number of colours)."""
    cols = list(C.colours_of(frames))
    lut = {c: i + 1 for i, c in enumerate(cols)}
    out = []
    for f in frames:
        a = np.zeros(f.shape[:2], np.uint16)
        ys, xs = np.nonzero(f[..., 3])
        for y, x in zip(ys, xs):
            a[y, x] = lut[tuple(int(v) for v in f[y, x, :3])]
        out.append(a)
    return out, [(0, 0, 0)] + cols


def _strip(ims, sc, gap=4, bg=None):
    from PIL import Image
    ims = [i.resize((i.width * sc, i.height * sc), Image.NEAREST) for i in ims]
    W = sum(i.width + gap for i in ims); H = max(i.height for i in ims)
    o = Image.new('RGBA', (W, H), bg or (0, 0, 0, 0)); x = 0
    for i in ims:
        if bg:
            box = Image.new('RGBA', i.size, (120, 200, 120, 255)); box.alpha_composite(i); i = box
        o.alpha_composite(i, (x, H - i.height)); x += i.width + gap
    return o


def _swatches(steps, sc=3):
    """One row per proposed merge: from swatch -> to swatch, pixels, dE."""
    from PIL import Image, ImageDraw
    H = 14 * sc
    o = Image.new('RGBA', (int(150 * sc), max(1, len(steps)) * H + 4), (88, 112, 128, 255))
    d = ImageDraw.Draw(o)
    for i, (a, b, n, dE) in enumerate(steps):
        y = i * H + 2
        d.rectangle((2, y, 2 + 10 * sc, y + 10 * sc), fill=tuple(a))
        d.rectangle((14 * sc, y, 14 * sc + 10 * sc, y + 10 * sc), fill=tuple(b))
        d.text((27 * sc, y + 2), f'{tuple(a)} -> {tuple(b)}  {n} px  dE00 {dE:.1f}', fill=(255, 255, 255, 255))
    return o


def review(ver='emerald', who_list=('brendan', 'may')):
    """One PNG per character: the sheet's cells, the result as Black 2 shows it (1x and 3x), Black 2's own layout,
    covered / not covered, colours and the proposed merges (the result is shown with them; not installed before the
    user's OK)."""
    import sprite_upgrade as U
    import sprite_upgrade_player_backs as PB
    from PIL import Image
    sys.path.insert(0, HERE)
    os.makedirs(SHOTS, exist_ok=True)
    rep = analyze(ver, who_list)
    paths = []
    for who in who_list:
        title = 'Brendan' if who == 'brendan' else 'May'
        n = name_of(who, ver)
        sections = []
        # --- colours and the proposed merges
        for g in ('overworld', 'front', 'back'):
            if (who, g) not in rep:
                continue
            fr, r = rep[(who, g)]
            per = '' if len(r['codes']) == 1 else ' (' + ', '.join(f"{k}: {c['colours']}" for k, c in
                                                                   r['codes'].items()) + ')'
            head = (f"Colours, {g}: {r['exact']} colours, {r['ds']} on the DS{per} -> "
                    + ('fits Black 2\'s 15' if r['ok'] else f"over 15: {len(r['proposed'])} merges proposed "
                       '(only the new sheet\'s colours move; NOT applied, the results below show them)'))
            sections.append((head, [('', _swatches(r['proposed']))] if r['proposed'] else []))
        def merged(g, code=None):
            fr, r = rep[(who, g)]
            fr = recolour(fr, r['proposed_map'])
            if code is not None:
                a0, a1 = r['codes'][code]['slice']
                fr = fr[a0:a1]
            return fr
        # --- overworld
        plan = ow_plan(who, ver)
        base = OW_BASE[who]
        src_cells = [Image.fromarray(C.crop(n, r)) for d in DIRS for r in WALK[who][d]]
        cells = [('sheet: walking frames as cut (up, down, left, right x stand, step, step)', _strip(src_cells, 3))]
        for code, (name, fr, src) in (plan.items() if WALK_INSTALL[who] else ()):
            mf = merged('overworld', code)
            ims = [Image.fromarray(f) for f in mf]
            don, meta = C._donor_frames(code)
            cells += [(f'{code} {name}: result (1x)', _strip(ims, 1, bg=True)),
                      (f'{code} {name}: result (3x)', _strip(ims, 3, bg=True)),
                      (f'{code} {name}: Black 2 ({"Nate" if who == "brendan" else "Rosa"})',
                       _strip([Image.fromarray(f) for f in don], 3, bg=True))]
        sections.append((f'Overworld (NEW, {ver}): new walking frames in {base} walk-run (run kept), '
                         f'{base + 5} action5 and {base + 7} balance (walking frames stand in)', cells)
                        if WALK_INSTALL[who] else
                        (f'Overworld: not installed (battle only, user 2026-12-03); the sheet\'s walking frames, '
                         'unused:', cells))
        # --- front
        fmr = merged('front')[0]
        prev_idx, prev_pal = _index_any([fmr])
        import sprite_upgrade as U2
        layout = FRONT_LAYOUT[who]
        dparts, dstill, dpal, dsp = U2.tr_donor(layout)
        T = dsp.length(0)
        ticks = [0, T // 4, T // 2, 3 * T // 4, T - 1]
        parts, still, pal, sp2, fr = front_build(who, ver, fmr)
        frames = [_rgba_any(mcss.render(sp2, parts, 0, t), pal) for t in ticks] + \
            [_rgba_any(mcss.render(sp2, parts, 1, 0), pal)]
        sheet_im = Image.fromarray(fmr if who == 'brendan' else C.crop(n, MAY_FRONT))
        def crop_union(ims):
            a = np.any([np.array(i)[..., 3] > 0 for i in ims], axis=0)
            ys, xs = np.nonzero(a)
            box = (int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1)
            return [i.crop(box) for i in ims]
        frames = crop_union(frames)
        don = crop_union([U.rgba(mcss.render(dsp, dparts, 0, t), dpal) for t in ticks] +
                         [U.rgba(mcss.render(dsp, dparts, 1, 0), dpal)])
        sections.append((f'Battle front (rival battles, Hall of Fame; the trainer card shows its still) on Black 2 '
                         f'front {layout}: intro ticks {ticks}, then the standing loop'
                         + (' (intro = the standing figure: 108\'s hat-lift gesture garbled her ball hand and a shoe)'
                            if FRONT_STATIC_INTRO[who] else ' (the sheet\'s own parts and gesture)'),
                         [('sheet', _strip([sheet_im], 2)), ('result (1x)', _strip(frames, 1, bg=True)),
                          ('result (3x)', _strip(frames, 3, bg=True)),
                          (f'Black 2 front {layout} (its own art)', _strip(don, 2, bg=True))]))
        # --- back
        bmr = merged('back')[0]
        prev_idx, prev_pal = _index_any([bmr])
        tex = prev_idx[0]
        _, edits = back_texture(who, ver)
        sp, (e, dtex, dpal, dsp) = back_sprite(who, ver, tex, edits)
        ok, lows = back_check(sp, tex)
        bt = [(0, 0)] + [(1, t) for t in (0, 10, 20, 30, 38, 42, 46, 60, 80)]
        def bframes(spr, tx, pal, rgba):
            out = []
            from PIL import ImageDraw
            for an, t in bt:
                im = rgba(mcss.render(spr, tx, an, t), pal)
                im = im.crop((24, 0, im.width - 24, mcss.ORIGIN[1] + 4))
                box = Image.new('RGBA', im.size, (120, 200, 120, 255))
                box.alpha_composite(im)
                shade = Image.new('RGBA', box.size, (0, 0, 0, 0))   # below the screen (sprite rows -8 and lower)
                ImageDraw.Draw(shade).rectangle((0, mcss.ORIGIN[1] - 8, box.width, box.height), fill=(0, 0, 0, 90))
                box.alpha_composite(shade)
                ImageDraw.Draw(box).line((0, mcss.ORIGIN[1] - 9, box.width, mcss.ORIGIN[1] - 9), fill=(255, 0, 0, 255))
                out.append(box)
            return out
        res = bframes(sp, tex, prev_pal, _rgba_any)
        donf = bframes(dsp, dtex, dpal, U.rgba)
        if who == 'brendan':
            x0, y0, x1, y1 = GREY_PANEL
            src_im = [Image.fromarray(load(who, ver)[y0:y1, x0:x1])]
        else:
            src_im = [Image.fromarray(part_crop(who, ver, r)) for r, _, _ in MAY_BACK]
        low = min(v for k, v in lows.items())
        sections.append((f'Battle back on Black 2 back {BACK_LAYOUT[who]} ({"Hilbert" if who == "brendan" else "Hilda"}),'
                         f' animation 0 then the throw at ticks {[t for _, t in bt[1:]]}; red line = the screen\'s last row '
                         f'(sprite row -9; shaded: below the screen, rows -8 to -1); cut edge on row -1 in the slide-in pose: '
                         f'{"yes" if lows[(0, 0)] == CUT_ROW else "NO"}; every frame below the screen: '
                         f'{"yes" if ok else "NO"} (highest cut: row {low - mcss.ORIGIN[1]})',
                         [('sheet parts', _strip(src_im, 2)),
                          ('result (1x)', _strip(res, 1, bg=True)), ('result (3x)', _strip(res, 3, bg=True)),
                          (f'Black 2 back {BACK_LAYOUT[who]} (its own art)', _strip(donf, 2, bg=True))]
                         + ([('node edits', _text_im(json.dumps(edits)))] if edits else [])))
        # --- covered / not covered
        names = OW_NAME[who]
        covered = ([f'overworld {base} walk (12 frames: {WALK_NOTE[who].split(": ")[1]})',
                    f'overworld {base + 5} action5 and {base + 7} balance (walking frames stand in, as before)']
                   if WALK_INSTALL[who] else []) + [
                   f'battle front 00{0 if who == "brendan" else 1} (+ the trainer card picture, which copies its still)',
                   f'battle back 00{0 if who == "brendan" else 1} (stand, wind-up, throw: Black 2\'s own animation)']
        keep_src = plan[base][2]
        if WALK_INSTALL[who]:
            notcov = [f'overworld {base} run half: kept ({keep_src})'] + \
                [f'overworld {c} {names[c]}: kept ({os.path.basename(folder_of("overworld", c, ver) or "?")})'
                 for c in sorted(names) if c not in plan]
        else:
            notcov = [f'overworld {base}-{max(names)}: all kept ({keep_src.split(" (")[0]}; battle only, user '
                      '2026-12-03)', 'not used: the walking frames (above)']
        notcov += [f'not used: {u}' for u in UNUSED[who]]
        sections.append(('Covered: ' + ' | '.join(covered), []))
        if WALK_INSTALL[who]:
            sections.append(('NOTE: ' + KEPT_LOOK[(who, ver)], []))
        sections.append(('Not covered (stays as the NEW set has it now): ' + ' | '.join(notcov[:4]), []))
        if len(notcov) > 4:
            sections.append(('   ' + ' | '.join(notcov[4:]), []))
        path = os.path.join(SHOTS, f'{ver}_{who}_review.png')
        _sheet(sections, f'{title}, NEW set ({VERSIONS[ver]["outfit"]}): {AUTHOR[who]}\'s sheet '
                         f'({VERSIONS[ver][who]}) on Black 2 layouts - b2tools/sprite_community_players.py', path)
        paths.append(path)
    return paths


SIMPLE_NAME = dict(emerald='emerald', sapphire='sr')
SIMPLE_TITLE = dict(emerald='Emerald', sapphire='Sapphire / Ruby')


def simple(ver='emerald', who_list=('brendan', 'may')):
    """For the user: screenshots/.../merges_simple_<emerald|sr>_<who>.png, one per character: the battle front
    (standing) and the back (first frame of the throw) at 3x as Black 2 draws them, the sheet's own colours on the
    left, the proposed merges on the right; big labels and the counts, nothing else."""
    from PIL import Image, ImageDraw, ImageFont
    def font(size, bold=False):
        for f in ('/System/Library/Fonts/Supplemental/Arial Bold.ttf' if bold else
                  '/System/Library/Fonts/Supplemental/Arial.ttf', '/Library/Fonts/Arial.ttf'):
            if os.path.exists(f):
                return ImageFont.truetype(f, size)
        return ImageFont.load_default(size=size)
    BGC, INK, SC, PAD = (246, 244, 238, 255), (30, 30, 30, 255), 3, 40
    rep = analyze(ver, who_list)
    paths = []
    for who in who_list:
        title = 'Brendan' if who == 'brendan' else 'May'
        P = parts_of(who, ver)
        rows = []
        for g, label in (('front', 'Battle front'), ('back', 'Back (first frame of the throw)')):
            fr, r = rep[(who, g)]
            orig = P[g][0][0]
            mer = recolour(fr, r['proposed_map'])[0]     # approved merges are already in fr: count them too
            base = recolour([orig], ds_map([orig]))[0]
            cnt = {tuple(int(v) for v in k): int(c) for k, c in C.colours_of([base]).items()}
            r = dict(r, proposed=[(a, b, cnt[a], 0.0) for a, b in r['approved'].items()] + r['proposed'])
            ims = []
            for a in (orig, mer):
                if g == 'front':
                    parts, still, pal, sp, _ = front_build(who, ver, a, preview=True)
                    ims.append(_rgba_any(mcss.render(sp, parts, 1, 0), pal))
                else:
                    (tex,), pal, _ = _index_preview([a])
                    _, edits = back_texture(who, ver)
                    sp, _ = back_sprite(who, ver, tex, edits)
                    ims.append(_rgba_any(mcss.render(sp, tex, 1, 0), pal))
            al = np.any([np.array(i)[..., 3] > 0 for i in ims], axis=0)
            ys, xs = np.nonzero(al)
            box = (int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1)
            ims = [i.crop(box).resize(((box[2] - box[0]) * SC, (box[3] - box[1]) * SC), Image.NEAREST) for i in ims]
            px = sum(n for _, _, n, _ in r['proposed'])
            tot = int((orig[..., 3] > 0).sum())
            rows.append((f'{label}: {len(r["proposed"])} colours merged, {px:,} of {tot:,} pixels changed', ims,
                         len(r['proposed']), px))
        nm, npx = sum(x[2] for x in rows), sum(x[3] for x in rows)
        cap = f'{title} ({SIMPLE_TITLE[ver]}): {nm} colours merged, {npx:,} pixels changed in total'
        fc, fl, fh = font(34, True), font(26), font(28, True)
        cw = max(max(max(i.width for i in ims) for _, ims, _, _ in rows),
                 int(max(fh.getlength("Artist's sheet"), fh.getlength('With the merges'))) + 20)
        W = max(2 * cw + 3 * PAD, int(fc.getlength(cap)) + 2 * PAD,
                max(int(fl.getlength(t)) for t, _, _, _ in rows) + 2 * PAD)
        H = PAD + 46 + 20 + 40 + sum(44 + max(i.height for i in ims) + PAD for _, ims, _, _ in rows)
        o = Image.new('RGBA', (W, H), BGC)
        d = ImageDraw.Draw(o)
        d.text((PAD, PAD), cap, font=fc, fill=INK)
        y = PAD + 46 + 20
        x0, x1 = (W - 2 * cw - PAD) // 2, (W - 2 * cw - PAD) // 2 + cw + PAD
        for x, t in ((x0, "Artist's sheet"), (x1, 'With the merges')):
            d.text((x + (cw - fh.getlength(t)) / 2, y), t, font=fh, fill=INK)
        y += 40
        for t, ims, _, _ in rows:
            d.text((PAD, y), t, font=fl, fill=(70, 70, 70, 255))
            y += 44
            hh = max(i.height for i in ims)
            for x, im in zip((x0, x1), ims):
                o.alpha_composite(im, (x + (cw - im.width) // 2, y + hh - im.height))
            y += hh + PAD
        path = os.path.join(SHOTS, f'merges_simple_{SIMPLE_NAME[ver]}_{who}.png')
        o.convert('RGB').save(path)
        paths.append(path)
    return paths


def _text_im(s, width=180):
    from PIL import Image, ImageDraw
    lines = [s[i:i + width] for i in range(0, len(s), width)]
    o = Image.new('RGBA', (6 * width + 8, 12 * len(lines) + 4), (88, 112, 128, 255))
    d = ImageDraw.Draw(o)
    for i, l in enumerate(lines):
        d.text((4, 2 + 12 * i), l, fill=(255, 255, 255, 255))
    return o


def _sheet(sections, title, path):
    from PIL import Image, ImageDraw
    rows = []
    for t, cells in sections:
        rows.append(('T', t))
        rows += [(lab, im) for lab, im in cells]
    W = max([im.width + 260 for k, im in rows if k != 'T'] + [7 * len(t) + 20 for k, t in rows if k == 'T'])
    H = sum((16 if k == 'T' else im.height + 8) for k, im in rows) + 30
    out = Image.new('RGBA', (W, H), (88, 112, 128, 255)); d = ImageDraw.Draw(out)
    d.text((6, 6), title, fill=(255, 255, 255, 255))
    y = 26
    for k, im in rows:
        if k == 'T':
            d.text((6, y), im, fill=(255, 240, 160, 255)); y += 16
        else:
            d.text((10, y + 2), k, fill=(255, 255, 255, 255))
            out.alpha_composite(im, (250, y)); y += im.height + 8
    out.save(path)
    return path


def sr_patch():
    """SR_PATCH for the Sapphire/Ruby branch: this tool, the two recolour sheets and their incoming/CREDITS.md rows, and
    the S/R art `build sapphire` writes there (none before the user approves the merges). Made on a scratch copy of
    the branch (git archive; the Black 2 files through a link to external/), so main's folders are not touched; the
    copy goes to ~/.Trash afterwards. Check: git apply --check in the sr-next worktree."""
    import subprocess, tempfile, shutil, time
    tmp = tempfile.mkdtemp(prefix='hoennb2_srpatch_')
    run = lambda *a, **k: subprocess.run(a, check=True, **k)
    try:
        arc = subprocess.run(['git', '-C', ROOT, 'archive', SR_BRANCH, 'b2tools', 'src/sprites', 'src/sprites_gen5'],
                             check=True, capture_output=True).stdout
        run('tar', '-x', '-C', tmp, input=arc)
        os.symlink(os.path.join(ROOT, 'external'), os.path.join(tmp, 'external'))
        g = lambda *a: run('git', '-C', tmp, *a, capture_output=True)
        g('init', '-q'); g('add', '-A')
        g('-c', 'user.name=x', '-c', 'user.email=x@x', 'commit', '-q', '-m', 'base')
        shutil.copy(os.path.abspath(__file__), os.path.join(tmp, 'b2tools', os.path.basename(__file__)))
        inc = os.path.join('src', 'sprites', 'community', 'incoming')
        os.makedirs(os.path.join(tmp, inc, 'rs'), exist_ok=True)
        for who in ('brendan', 'may'):
            f = VERSIONS['sapphire'][who]
            shutil.copy(os.path.join(ROOT, inc, f), os.path.join(tmp, inc, f))
        main_credits = open(os.path.join(ROOT, inc, 'CREDITS.md')).read()
        sec = main_credits[main_credits.index('## Ruby/Sapphire recolours'):]
        sec = sec[:sec.index('\n## ', 3) + 1]
        path = os.path.join(tmp, inc, 'CREDITS.md')
        text = open(path).read()
        if '## Ruby/Sapphire recolours' not in text:
            open(path, 'w').write(text.rstrip('\n') + '\n\n' + sec.rstrip('\n') + '\n')
        out = subprocess.run([sys.executable, os.path.join(tmp, 'b2tools', os.path.basename(__file__)), 'build',
                              'sapphire'], cwd=tmp, check=True, capture_output=True, text=True).stdout
        g('add', '-A', '--', '.', ':!external')
        diff = subprocess.run(['git', '-C', tmp, 'diff', '--cached', '--binary'], check=True,
                              capture_output=True).stdout
        with open(SR_PATCH, 'wb') as fh:
            fh.write(diff)
        return out
    finally:
        shutil.move(tmp, os.path.join(os.path.expanduser('~/.Trash'),
                                      os.path.basename(tmp) + time.strftime('-%Y%m%d-%H%M%S')))


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    ver = sys.argv[2] if len(sys.argv) > 2 else 'emerald'
    assert ver in VERSIONS, ver
    if cmd == 'analyze':
        print('\n'.join(report_lines(analyze(ver))))
    elif cmd == 'build':
        lines, done, waiting = build(ver)
        print('\n'.join(lines + done + waiting))
    elif cmd == 'review':
        print('\n'.join(review(ver)))
    elif cmd == 'simple':
        print('\n'.join(simple(ver)))
    elif cmd == 'srpatch':
        print(sr_patch()); print(SR_PATCH)
    else:
        print(__doc__)
