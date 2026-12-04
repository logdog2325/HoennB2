"""Install the edited character sprites in src/sprites/ (formats: b2tools/sprites.py).

    src/sprites/overworld/<code>[-name]/          sprite.json, palette.pal, frame_NN.png  -> a/0/4/8, the sheet of
                                                   object code <code> (looked up in a/0/4/7), rewritten in place
    src/sprites/trainer/front/<sprite>[-name]/    sprite.json, palette.pal, parts.png, static.png -> a/0/7/1
    src/sprites/trainer/back/<sprite>[-name]/     same -> a/0/7/2 (files 8s, 8s+1 LZ11-compressed again, 8s+7)
    src/sprites/texture/<name>/                   sprite.json, texture.png -> an 8 bpp texture (and its palette) in a
                                                   model's TEX0, rewritten in place (e.g. the intro's gender choice,
                                                   a/1/6/8 file 22: int_swan_m/f.1/.2); the archive keeps its size
    src/sprites/objframes/<name>/                 sprite.json only: the player icons in a/0/3/0 (Continue panel, GTS,
                                                   Spin Trade) get the frames and palette of the overworld art folder
                                                   of "from_code" (sprites.py "Player icons"); in place
    src/sprites/cardpic/<name>/                   sprite.json only: trainer card pictures (a/0/4/0 avatars) get the
                                                   still picture of a trainer folder (sprites.py "Trainer card
                                                   pictures"); in place
    src/sprites/mcss/<name>/                      any other MCSS sprite: sprite.json names the archive and files
                                                   (e.g. the intro professor, a/1/6/8 files 25 + 28); "keep_size"
                                                   keeps the archive's size (it is not padded by build_rom.py);
                                                   "node_moves" [{"seq", "x", "y"}] moves the multi-cell nodes that
                                                   play those cell animations (files "nmcr"; mcss.move_nodes)

Code (apply_code): the trainer card (ov186) shows the player's own card with Black 2's built-in Nate / Rosa picture
(a/0/3/9 NCGR 36 + NSCR 50 / 51, 110 shared 8 bpp tiles, too few for new art) and only another player's card with
the Union Room avatar picture (a/0/4/0 NCGR 16 + v / NCLR v). In func_ov186_021a7ec0 the test of the card's
"another player's card" bit (card data +4, bit 7) before the picture load, `bne` at 0x021a7ee0, becomes `b`: every
card shows the avatar picture, which src/sprites/cardpic/ makes Brendan (boys) or May (girls). The bit's other uses
(no editing of another player's card) are unchanged.

A folder whose sprite.json is {"copy_of": <code or sprite>} installs the art of that other folder of the same kind
(the layouts must match; checked), so e.g. the rival Brendan NPC codes reuse the player Brendan art.
A trainer folder with "mcss_from": <sprite> holds art drawn on that other sprite's parts: its 8 files (pictures,
cells, animations, MCSS data, palette) are copied into the slot first, then the art is installed. "static_intro": true
makes the battle intro show the still figure instead of the parts' gesture (b2tools/mcss.py static_intro);
"node_edits" [{"mc", "node", "seq", "x", "y"}] re-point / move single multi-cell nodes (mcss.set_nodes) and
"still_multicells" [m ...] stops animation 1 from sliding those multi-cells (mcss.still_translations), both in place
(Wally's back sprite: b2tools/sprite_upgrade_backs.py).
Overworld sheets keep their size; the trainer archives change size and build_rom.py pads them (RESERVE 71/72).
"""
import glob, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import mcss, narcio, sprites, version  # noqa: E402

SRC = os.environ.get('HOENN_SPRITES_SRC') or os.path.join(os.path.dirname(os.path.dirname(HERE)), 'src', 'sprites')  # override: tests
# The Gen 5 (community) set, b2tools/sprite_community.py: same layout as src/sprites. The in-game switch (Birch's 4th
# question, patch sprite_switch) puts it in the ROM next to this install and picks one at run time; HOENN_SPRITES_GEN5=1
# installs its folders over src/sprites' as the only set (test builds; sprite_switch then does nothing).
GEN5 = os.path.join(os.path.dirname(os.path.dirname(HERE)), 'src', 'sprites_gen5')
# Its battle backs (b2tools/sprite_community.py: Gen 4-style waist-up figures on Nate's cells, placed with their bottom
# edge on sprite row -1) could be raised by placement only: every node node_edits places moves up GEN5_BACK_LIFT pixels.
# 45 (2026-10-11 to 2026-12-03) stood the figure on the battle message box (its first row is the top screen's row 147)
# so the whole throw showed above it, but with no message box the cut edge floated 45 rows above the screen's bottom
# (Discord 2026-12-03: "floating torsos"). 0 since then: every back, CLASSIC or NEW, ends below the screen's bottom edge
# as Black 2's own backs do (b2tools/sprite_upgrade_player_backs.py CUT_ROW).
GEN5_BACK_LIFT = 0

def _gen5_back(folder, side):
    return side == 'back' and os.path.commonpath([os.path.abspath(folder), GEN5]) == GEN5

def placed_nodes(meta, folder, side):
    """node_edits as installed: a Gen 5 back's placed nodes raised GEN5_BACK_LIFT pixels"""
    edits = meta['node_edits']
    if _gen5_back(folder, side):
        edits = [dict(e, y=int(e['y']) - GEN5_BACK_LIFT) if 'y' in e else e for e in edits]
    return edits

def _shared(kind_dir):
    """{number: folder} of the shared (Sapphire) folders: src/sprites, with src/sprites_gen5 over it when
    HOENN_SPRITES_GEN5=1."""
    out = _scan(os.path.join(SRC, kind_dir))
    if os.environ.get('HOENN_SPRITES_GEN5'):
        out.update(_scan(os.path.join(GEN5, kind_dir)))
    return out

def folders(kind_dir):
    """{number: folder} for the folders named <number>[-name] under src/sprites/<kind_dir>; in a Ruby or Emerald build
    the folders of src/sprites/<kind_dir>/<version>/ replace (or add) theirs (notes/RUBY.md "WP0 layout"), and with
    HOENN_SPRITES_GEN5=1 those of src/sprites_gen5/<kind_dir>/<version>/ over all of them (Emerald's NEW-set outfits,
    notes/EMERALD.md)."""
    out = _shared(kind_dir)
    if version.has_overlay():
        out.update(_scan(os.path.join(SRC, kind_dir, version.OVERLAY)))
        if os.environ.get('HOENN_SPRITES_GEN5'):
            out.update(_scan(os.path.join(GEN5, kind_dir, version.OVERLAY)))
    return out

def _scan(path):
    out = {}
    for d in sorted(glob.glob(os.path.join(path, '*'))):
        name = os.path.basename(d)
        if not os.path.isdir(d) or not name.split('-')[0].isdigit():
            continue
        n = int(name.split('-')[0])
        assert n not in out, f'two folders for {path} {n}: {out[n]} and {d}'
        out[n] = d
    return out

def source(found, n, kind_dir):
    """The folder holding the art for number n (follows copy_of). A copy_of in a ruby/ (emerald/) folder names a shared
    (Sapphire) folder, so two numbers can trade art (ruby/293 copy_of 302, ruby/302 copy_of 293)."""
    meta = sprites.read_json(os.path.join(found[n], 'sprite.json'))
    if 'copy_of' in meta:
        src = int(meta['copy_of'])
        if os.path.basename(os.path.dirname(found[n])) == version.OVERLAY:
            found = _shared(kind_dir)
        assert src in found and 'copy_of' not in sprites.read_json(os.path.join(found[src], 'sprite.json')), \
            f'{found[n] if n in found else n}: copy_of {src} is not an art folder in {kind_dir}'
        return found[src]
    return found[n]

CARD_PICTURE_EDIT = ('arm9_ov186.bin', 0x021a7ee0 - 0x021a75a0, '1fd1', '1fe0')   # bne -> b (same target 0x021a7f22)

def apply_code(code):
    name, at, old, new = CARD_PICTURE_EDIT
    if not os.path.isdir(os.path.join(SRC, 'cardpic')):
        return 'no trainer card pictures: ov186 unchanged'
    path = os.path.join(code, name)
    data = bytearray(open(path, 'rb').read())
    o, n = bytes.fromhex(old), bytes.fromhex(new)
    assert data[at:at + 2] in (o, n), f'{name} {at:#x}: unexpected {data[at:at + 2].hex()}'
    data[at:at + 2] = n
    if os.path.islink(path): os.unlink(path)
    open(path, 'wb').write(data)
    return f'{name}: the trainer card shows the avatar picture (Brendan / May)'

# Fly's take-off and landing (Discord 2026-11-13: "after flying the player shows Black 2's own hero"): ov036 fld3d_ci plays
# field effects 11/12 (boy) and 31/32 (girl) as 3D scenes (a/1/1/8 files of those numbers), whose first model (a/1/1/6
# 58 / 66, 138 / 142) draws the hero on 32x32 4bpp textures fly_hero.N / fly_heroine.N with one palette fly_hero /
# fly_heroine: Black 2's own Nate and Rosa, the frames of their walk sheet (object code 231 / 240) and throw sheet
# (237 / 246), checked pixel for pixel against Black 2's sheets below. Those textures now take the same frames of the
# installed sheets (our Brendan / May, the version's art), in one palette made of both sheets' colours. Two textures
# are poses only these scenes have (.3 a crouch facing down, .4 one facing up); they take the nearest frame of the walk
# sheet (17 and 0, the fewest pixels apart in Black 2). The NEW sprite style gets its own frames: patches/sprite_switch.py
# installs both sets, appends the NEW models to a/0/4/8 and points the scene at them (Sprite_FlyScene).
FLY_MODELS = {'boy': (58, 66), 'girl': (138, 142)}           # a/1/1/6: take-off (scene 11 / 31), landing (12 / 32)
FLY_CODES = {'boy': (231, 237), 'girl': (240, 246)}          # walk sheet, throw sheet
FLY_FRAMES = {1: (0, 3), 2: (0, 0), 3: (0, 17), 4: (0, 0), 5: (0, 15), 6: (0, 12), 7: (1, 1), 8: (1, 2), 9: (1, 3)}
FLY_NEAREST = {3, 4}                                         # (sheet 0 walk / 1 throw, frame); 3, 4: nearest frames
ARC_FLD3D_MODELS = 116

def _tex_layout(bmd):
    """({texture: (absolute pixel offset, w, h)}, {palette: absolute offset}) of a BMD0's TEX0 (4bpp textures only)"""
    import struct
    nb = struct.unpack_from('<H', bmd, 0xE)[0]
    t0 = next(o for o in (struct.unpack_from('<I', bmd, 0x10 + 4 * k)[0] for k in range(nb)) if bmd[o:o + 4] == b'TEX0')
    t = bmd[t0:]
    texdict = struct.unpack_from('<H', t, 0xE)[0]; texdata = struct.unpack_from('<I', t, 0x14)[0]
    pltdict, pltdata = struct.unpack_from('<II', t, 0x34)
    tex = {}
    for name, ent in sprites._dict(t, texdict):
        p = struct.unpack_from('<I', ent, 0)[0]
        tex[name] = (t0 + texdata + ((p & 0xffff) << 3), 8 << (p >> 20 & 7), 8 << (p >> 23 & 7), p >> 26 & 7)
    pals = {name: t0 + pltdata + (struct.unpack_from('<H', ent, 0)[0] << 3) for name, ent in sprites._dict(t, pltdict)}
    return tex, pals

def _fly_check_vanilla():
    """FLY_FRAMES against Black 2's own files: every texture but FLY_NEAREST is its frame, colour for colour"""
    import struct
    F = sprites.SRC_FILES
    models = narcio.load(F, ARC_FLD3D_MODELS); sheets = narcio.load(F, sprites.ARC_OW_SHEETS); table = sprites.ow_table(F)
    for sex, ms in FLY_MODELS.items():
        src = []
        for c in FLY_CODES[sex]:
            fr, _, pal = sprites.btx_decode(sheets[sprites.ow_sheet_of(F, c, table)[0]])
            src.append((fr, pal))
        for m in ms:
            tex, pals = _tex_layout(models[m])
            pname = 'fly_hero' if sex == 'boy' else 'fly_heroine'
            mpal = list(struct.unpack_from('<16H', models[m], pals[pname]))
            for name, (off, w, h, fmt) in tex.items():
                if not name.startswith(pname + '.'): continue
                k = int(name.split('.')[1])
                assert (w, h, fmt) == (32, 32, 3) and k in FLY_FRAMES, (m, name, w, h, fmt)
                if k in FLY_NEAREST: continue
                si, fi = FLY_FRAMES[k]
                fr, spal = src[si]
                mine = sprites.unpack4(models[m][off:off + 512], 1024)
                want = fr[fi][3]
                assert [None if v == 0 else mpal[v] & 0x7fff for v in mine] == \
                       [None if v == 0 else spal[v] & 0x7fff for v in want], (m, name, 'is not', FLY_CODES[sex][si], fi)

def fly_scenes(files, table, sheets):
    """The Fly scenes' hero textures from the installed walk / throw sheets (FLY_FRAMES), same sizes."""
    import struct
    _fly_check_vanilla()
    models = narcio.load(files, ARC_FLD3D_MODELS)
    path = sprites.arc_path(files, ARC_FLD3D_MODELS); before = os.path.getsize(path)
    out = []
    for sex, ms in FLY_MODELS.items():
        src = [sprites.btx_decode(sheets[sprites.ow_sheet_of(files, c, table)[0]]) for c in FLY_CODES[sex]]
        pname = 'fly_hero' if sex == 'boy' else 'fly_heroine'
        for m in ms:
            bmd = bytearray(models[m])
            tex, pals = _tex_layout(bmd)
            colours, frames = [0], {}                          # one 16-colour palette: index 0 clear, then both sheets'
            for name in tex:
                if not name.startswith(pname + '.'): continue
                si, fi = FLY_FRAMES[int(name.split('.')[1])]
                fr, _, spal = src[si]
                pix = fr[fi][3]
                idx = []
                for v in pix:
                    if v == 0: idx.append(0); continue
                    c = spal[v] & 0x7fff
                    if c not in colours[1:]: colours.append(c)
                    idx.append(colours.index(c, 1))
                frames[name] = idx
            assert len(colours) <= 16, f'Fly scene {m}: the walk and throw art use {len(colours) - 1} colours (15 fit)'
            for name, idx in frames.items():
                off = tex[name][0]
                bmd[off:off + 512] = sprites.pack4(bytes(idx))
            struct.pack_into('<16H', bmd, pals[pname], *(colours + [0] * (16 - len(colours))))
            models[m] = bytes(bmd)
            out.append(f'{m} ({len(frames)} frames, {len(colours) - 1} colours)')
    narcio.save(files, ARC_FLD3D_MODELS, models)
    assert os.path.getsize(path) == before, 'a/1/1/6 changed size'
    return 'fly scenes a/1/1/6 ' + ', '.join(out)

def apply(files):
    done = []
    ow = folders('overworld')
    if ow:
        table = sprites.ow_table(files)
        sheets = narcio.load(files, sprites.ARC_OW_SHEETS)
        for code in sorted(ow):
            folder = source(ow, code, 'overworld')
            meta = sprites.read_json(os.path.join(folder, 'sprite.json'))
            if folder == ow[code]:
                assert meta['code'] == code, f'{folder}: sprite.json says code {meta["code"]}'
            sheet, _ = sprites.ow_sheet_of(files, code, table)
            new = sprites.ow_import(folder, sheets[sheet])
            assert len(new) == len(sheets[sheet])
            sheets[sheet] = new
            done.append(f'ow {code}' + ('' if folder == ow[code] else f'<-{meta["code"]}'))
        narcio.save(files, sprites.ARC_OW_SHEETS, sheets)
        if all(c in ow for codes in FLY_CODES.values() for c in codes):   # the player's walk / throw art: the Fly scenes
            done.append(fly_scenes(files, table, sheets))
    for side, arc in sprites.ARC_TR.items():
        tr = folders(os.path.join('trainer', side))
        if not tr:
            continue
        ents = narcio.load(files, arc)
        orig = list(ents)
        for s in sorted(tr):
            folder = source(tr, s, f'trainer/{side}')
            meta = sprites.read_json(os.path.join(folder, 'sprite.json'))
            assert meta['side'] == side, f'{folder}: a {meta["side"]} sprite in trainer/{side}'
            if 'mcss_from' in meta:                  # art drawn on another sprite's parts: take its whole set
                src = int(meta['mcss_from'])
                ents[8 * s:8 * s + 8] = orig[8 * src:8 * src + 8]
            new = sprites.tr_import(folder, ents, sprite=s)
            for k, data in new.items():
                ents[k] = data
            if meta.get('static_intro'):             # the intro gesture shows the still figure (mcss.static_intro)
                ents[8 * s + 5] = mcss.static_intro(ents[8 * s + 5])
            if meta.get('node_edits'):               # multi-cell nodes re-pointed / moved (mcss.set_nodes, same size)
                ents[8 * s + 4] = mcss.set_nodes(ents[8 * s + 4], placed_nodes(meta, folder, side))
            if meta.get('still_multicells'):         # animation 1 no longer slides these multi-cells (same size)
                ents[8 * s + 5] = mcss.still_translations(ents[8 * s + 5], 1, meta['still_multicells'])
            done.append(f'{side} {s}')
        narcio.save(files, arc, ents)
    for folder in sorted(glob.glob(os.path.join(SRC, 'mcss', '*'))):
        if not os.path.isfile(os.path.join(folder, 'sprite.json')):
            continue
        meta = sprites.read_json(os.path.join(folder, 'sprite.json'))
        path = sprites.arc_path(files, meta['archive'])
        before = os.path.getsize(path)
        ents = narcio.load(files, meta['archive'])
        for k, data in sprites.mcss_import(folder, ents).items():
            ents[k] = data
        if meta.get('node_moves'):                   # cell animations placed elsewhere (mcss.move_nodes, same size)
            f = meta['files']['nmcr']
            ents[f] = mcss.move_nodes(ents[f], meta['node_moves'])
        narcio.save(files, meta['archive'], ents)
        if meta.get('keep_size'):
            assert os.path.getsize(path) == before, f'{folder}: archive {meta["archive"]} changed size'
        done.append(f'mcss {os.path.basename(folder)} (a/{meta["archive"]:03d})')
    for folder in sorted(glob.glob(os.path.join(SRC, 'objframes', '*'))):
        if not os.path.isfile(os.path.join(folder, 'sprite.json')):
            continue
        meta = sprites.read_json(os.path.join(folder, 'sprite.json'))
        art = source(ow, int(meta['from_code']), 'overworld')
        path = sprites.arc_path(files, meta['archive'])
        before = os.path.getsize(path)
        ents = narcio.load(files, meta['archive'])
        for k, data in sprites.objframes_import(folder, ents, art).items():
            assert len(data) == len(ents[k])
            ents[k] = data
        narcio.save(files, meta['archive'], ents)
        assert os.path.getsize(path) == before, f'{folder}: archive {meta["archive"]} changed size'
        done.append(f'objframes {os.path.basename(folder)} (a/{meta["archive"]:03d})')
    fronts = folders(os.path.join('trainer', 'front'))
    for folder in sorted(glob.glob(os.path.join(SRC, 'cardpic', '*'))):
        if not os.path.isfile(os.path.join(folder, 'sprite.json')):
            continue
        meta = sprites.read_json(os.path.join(folder, 'sprite.json'))
        art = source(fronts, int(meta['from_front']), 'trainer/front')
        path = sprites.arc_path(files, meta['archive'])
        before = os.path.getsize(path)
        ents = narcio.load(files, meta['archive'])
        for k, data in sprites.cardpic_import(folder, ents, art).items():
            assert len(data) == len(ents[k])
            ents[k] = data
        narcio.save(files, meta['archive'], ents)
        assert os.path.getsize(path) == before, f'{folder}: archive {meta["archive"]} changed size'
        done.append(f'cardpic {os.path.basename(folder)} (a/{meta["archive"]:03d})')
    by_file = {}
    for folder in sorted(glob.glob(os.path.join(SRC, 'texture', '*'))):
        if os.path.isfile(os.path.join(folder, 'sprite.json')):
            meta = sprites.read_json(os.path.join(folder, 'sprite.json'))
            by_file.setdefault((meta['archive'], meta['file']), []).append(folder)
    for (arc, fi), fols in sorted(by_file.items()):
        path = sprites.arc_path(files, arc)
        before = os.path.getsize(path)
        ents = narcio.load(files, arc)
        data = ents[fi]
        for folder in fols:
            data = sprites.tex_import(folder, data)
        assert len(data) == len(ents[fi])
        ents[fi] = data
        narcio.save(files, arc, ents)
        assert os.path.getsize(path) == before, f'texture: archive {arc} changed size'
        done.append(f'texture a/{arc:03d}/{fi}: ' + ', '.join(os.path.basename(f) for f in fols))
    return 'sprites: ' + (', '.join(done) if done else 'none in src/sprites')
