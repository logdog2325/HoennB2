"""Mega Evolution in HoennB2 (notes/MEGA_EVOLUTION_RESEARCH.md: sections 8, 12, 13, 14 and its "Resume here"). Birch's
ninth question in the intro (fairy.py intro_script, FLAG_MEGA_EVOLUTION): YES turns Megas on; NO (and every older save)
plays exactly as before. The battle code, data layout and patch logic are the shared module b2tools/megas/ (written by
the SisterProjectA session for SisterProjectA, made project-neutral; vendored identically in both repos, megas_sync_check.py); this
file is HoennB2's adapter, data/megas_config.json its config.

On by default with our C (build_rom.py appends this patch last, after every Frontier code area user, fairy, new_tms and
the key-item text: it reads their tables); HOENN_MEGAS=0 leaves it out, and text.py and fairy.py then leave out the
ninth question and the Mega text too (enabled()). All three versions (Sapphire / Ruby install the Frontier code area
for it). Clean builds only, as for every code area user.

apply(files):
  a/0/1/6, 8, 9   a personal / learnset / evolution record per Mega at 710 + k (learnsets and evolutions padded to 710)
  a/0/0/4, 0/7    Boundless Black 2's Mega sprites and icons (the user's permission with credit, section 6) as form
                  slots 69 + k (files 15080 + 20 k, icons 1516 + 2 k); the pack src/sprites/megas/megas_art.narc
                  (`megas.py art` makes it from Boundless's ROM), files 8 and 17 cut to their MCSS part (0x40 B:
                  the same still picture, below Black 2's battle heap use; section "Resume here")
  a/0/2/4, 2/5    item data: the stones on our free ids (Alakazite 115, Pinsirite 129, Gyaradosite 130, Kangaskhanite
                  131, Latiasite 132, Latiosite 133, Gengarite 426) and SisterProjectA's shared ids 639-685; their icons
  a/0/0/6, 6/6    the animation ("animation" in the config; megas_anim.py, SisterProjectB's Ultra Moon Mega Evolution): two
                  particle files and two effect scripts appended (in Black 2's numbering: particle files 739, 740,
                  effects 0x2a4, 0x2a5); their textures come from the user's Ultra Moon dump, read in place
                  (um_read.py; never in git): UM_CACHES first, else the dump (UM_DUMP), then kept in work/megas_anim/
apply_code(code): the item icons of the low ids in arm9; the code and its tables in the Frontier code area
  (frontier_area.add + install), with the touch button ("touch_button" in the config; megas_touch.c, SisterProjectB's; its
  frame from this ROM's a/0/1/1, checked there); every hook of megas_core.py (each checked against Black 2's bytes,
  or ours).
Text: src/text/megas/overrides_megas.json (`megas.py text` writes it; text.py installs it when enabled()).

`python3 b2tools/patches/megas.py check`: offline and read-only: compiles and links the code, checks every hook site's
bytes in Black 2's build and in our decomp's, our other patches' sites near them, the stone ids, the trainer table
against our teams (base, other-regions, Emerald's rematch tiers, the Gallade twin), the art pack, the touch button's
palette and maps (Black 2's a/0/1/1 and every built ROM's files here), the animation's files, and prints sizes.
`python3 b2tools/patches/megas.py um`: reads the animation's Ultra Moon files from the dump into work/megas_anim/."""
import json, os, re, struct, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'megas'))
import megas_core as core  # noqa: E402

CONFIG = os.path.join(ROOT, 'data', 'megas_config.json')
ART = os.path.join(ROOT, 'src', 'sprites', 'megas', 'megas_art.narc')
TEXT_SAPPHIRE = os.path.join(ROOT, 'src', 'text', 'megas', 'overrides_megas.json')


def text_path(ver):
    """the Mega text of a version: Sapphire's, ruby/ and emerald/ (the same lines + each version's stone gifts' lines,
    megas_stones.py, whose line numbers follow the version's room text files)"""
    return TEXT_SAPPHIRE if ver == 'sapphire' else os.path.join(os.path.dirname(TEXT_SAPPHIRE), ver, 'overrides_megas.json')


import version  # noqa: E402  (HOENN_VERSION: text.py installs this build's file)
TEXT = text_path(version.VERSION)
HOENN_H = os.path.join(ROOT, 'src', 'include', 'hoenn.h')
BOUNDLESS = os.environ.get('HOENN_BOUNDLESS') or os.path.expanduser('~/Documents/GitHub/SisterProjectA/work/boundless/boundless.nds')
MSG_MEGA_Q = 38                     # text 0054 line 38 (Black 2's unused placeholder): Birch's ninth question
STATE = {}
# The animation's Ultra Moon files (megas_anim.RESOURCES, a/0/8/7): read from the first of these folders that has them
# (git-ignored work folders; SisterProjectB's is read in place, never written), else from the user's dump: HOENN_ULTRAMOON, or
# roms/ultramoon.where ("adb:<path>" on the handheld, read over USB in place) or roms/ultramoon.cci here or in SisterProjectB
UM_KEEP = os.path.join(ROOT, 'work', 'megas_anim', 'um_cache')
ALOLA = os.path.expanduser('~/Documents/GitHub/SisterProjectB')
UM_CACHES = [UM_KEEP, os.path.expanduser('~/Documents/GitHub/HoennB2/work/megas_anim/um_cache'),
             os.path.join(ALOLA, 'work', 'zanim', 'um_cache')]


def enabled():
    """Megas in this build: our C on (the ninth question extends the eighth's list in the resident pool) and not
    HOENN_MEGAS=0. build_rom.py, text.py and fairy.py all ask this."""
    import b2decomp
    return b2decomp.c_on() and os.environ.get('HOENN_MEGAS', '1') != '0'


def hoenn_id(name):
    m = re.search(r'#define\s+%s\s+(\w+)' % name, open(HOENN_H).read())
    assert m, f'{name} missing from src/include/hoenn.h'
    return int(m.group(1), 0)


def config():
    return json.load(open(CONFIG, encoding='utf-8'))


def touch_on():
    return bool(config().get('touch_button'))


def anim_on():
    return bool(config().get('animation'))


def um_dump():
    """Where the user's Ultra Moon dump is (None: not known here)"""
    if os.environ.get('HOENN_ULTRAMOON'): return os.environ['HOENN_ULTRAMOON']
    for roms in (os.path.join(ROOT, 'roms'), os.path.join(ALOLA, 'roms')):
        w, c = os.path.join(roms, 'ultramoon.where'), os.path.join(roms, 'ultramoon.cci')
        if os.path.exists(w): return open(w).read().strip()
        if os.path.exists(c): return c
    return None


def um_fetch(rid):
    import um_read
    return um_read.fetch(rid, UM_CACHES, um_dump(), UM_KEEP)


def anim_files(n_particles, n_effects):
    import megas_anim
    return megas_anim.build(um_fetch, n_particles, n_effects)


def model():
    return core.Megas(config())


def flag():
    """FLAG_MEGA_EVOLUTION (src/include/hoenn.h): Birch's ninth answer YES sets it (fairy.py intro_script)"""
    f = hoenn_id(config()['flag'])
    assert f >= 16, 'the ninth question sets an event flag through Intro_SetConfigBit (arguments >= 16)'
    return f


def fairy_retypes(base_types):
    """fairy.py data_header's rows for the Mega records with Fairy in their types: [(record, t1, t2)] read on a
    Fairy-NO save (pre-Gen 6 types, section 12: Pixilate then does nothing)"""
    return model().fairy_off_types(base_types)


def _version():
    import version
    return version.VERSION


def cast(m, ver=None):
    """The trainer table for this version, the elite_four switch applied -> megas_core cast rows"""
    cfg = config()
    rows = []
    for e in cfg['trainers'][ver or _version()]:
        e = dict(e)
        if e.get('group') == 'elite_four':
            if cfg['elite_four'] == 'never': continue
            if cfg['elite_four'] == 'second_hof': e['flag'] = 'FLAG_SYS_GAME_CLEAR'
            else: assert cfg['elite_four'] == 'always', cfg['elite_four']
        if isinstance(e.get('flag'), str): e['flag'] = hoenn_id(e['flag'])
        rows.append(e)
    return m.cast_rows(rows)


def twins(ver=None):
    """[(trainer id, slot, from species, to species, (4 moves))]"""
    return [(i, t['slot'], t['from'], t['to'], tuple(t['moves'])) for t in config()['twins'][ver or _version()]
            for i in t['ids']]


# ---- the art pack (src/sprites/megas/megas_art.narc) ------------------------------------------------------------------
def _narc():
    import b2decomp
    sys.path.insert(0, os.path.join(b2decomp.SRC, 'tools', 'scripts'))
    import narc
    return narc


def _stone_art_rows(m):
    low, high = m.stone_rows()
    return [r for r in low + high if r['boundless_stone_item'] is not None]


def manifest(m):
    return {'blocks': [r['art_block'] for _, r, _ in m.megas], 'sprites': m.cfg.get('sprites', 'cut'),
            'stones': [r['boundless_stone_item'] for r in _stone_art_rows(m)]}


def make_art():
    """The pack from Boundless's ROM (read-only; HOENN_BOUNDLESS, default SisterProjectA's work/boundless/boundless.nds):
    file 0 the manifest (JSON), then per Mega its 20 sprite files (8 and 17 cut) and 2 icons, then 2 icon files per
    stone."""
    m = model()
    assert os.path.exists(BOUNDLESS), f'{BOUNDLESS} is missing (SisterProjectA work/boundless/vcdiff.py makes it)'
    narc = _narc()
    sys.path.insert(0, os.path.dirname(BOUNDLESS))
    from nds import NDS
    b = NDS(BOUNDLESS)
    bd = {n: narc.read_narc(b.byname(f'a/0/{n[0]}/{n[1]}')) for n in ('04', '07', '25')}
    out = [json.dumps(manifest(m)).encode()]
    for k in range(len(m.megas)):
        s, i = m.art_files(bd, k)
        out += s + i
    for r in _stone_art_rows(m):
        c = 1025 + 2 * (r['boundless_stone_item'] - 639)
        out += [bd['25'][c], bd['25'][c + 1]]
    os.makedirs(os.path.dirname(ART), exist_ok=True)
    open(ART, 'wb').write(narc.write_narc(out))
    return f'{ART}: {len(out)} files, {os.path.getsize(ART)} B'


def art(m):
    """The pack as megas_core's `bd` (Boundless's archive indexes; only the files the art comes from)"""
    entries = _narc().read_narc(open(ART, 'rb').read())
    assert json.loads(entries[0]) == manifest(m), 'src/sprites/megas/megas_art.narc is not this config\'s: rerun megas.py art'
    bd = {'04': {}, '07': {}, '25': {}}
    n = 1
    for k, r, _ in m.megas:
        f = core.BOUNDLESS_SPRITE0 + 20 * (r['art_block'] - core.BOUNDLESS_FIRST_BLOCK)
        for i in range(20): bd['04'][f + i] = entries[n + i]
        for i in range(2): bd['07'][8 + 2 * r['art_block'] + i] = entries[n + 20 + i]
        n += 22
    for r in _stone_art_rows(m):
        c = 1025 + 2 * (r['boundless_stone_item'] - 639)
        bd['25'][c], bd['25'][c + 1] = entries[n], entries[n + 1]
        n += 2
    assert n == len(entries)

    class Files(dict):
        def __getitem__(self, i):
            if isinstance(i, slice): return [dict.__getitem__(self, j) for j in range(i.start, i.stop)]
            return dict.__getitem__(self, i)
    return {k: Files(v) for k, v in bd.items()}


# ---- text (src/text/megas/overrides_megas.json) -------------------------------------------------------------------------
TXT = {'names': 'system/0064_item_names.txt', 'article': 'system/0481_item_names_with_article.txt',
       'plural': 'system/0482_item_names_plural.txt', 'desc': 'system/0063_scrcmd_resort_shop_scrcmd_bsubway.txt'}
ABIL = {'names': 'system/0374_ability_names.txt', 'upper': 'system/0487_ability_names_upper.txt',
        'desc': 'system/0375_encounter_effect_cells.txt'}
INTRO = 'system/0054_game_start.txt'
MEGA_Q = ('And last... Mega Evolution!{be01}\\nResearchers say some Pokémon can\\ntransform in the heat of battle,{be00}\\n'
          'thanks to a stone they hold and a\\nKey Stone their Trainer carries!{be01}\\nWould you like to see Mega Evolution\\n'
          'on your adventure?{be01}')


def text_sets():
    """{each version's Mega text file: its lines}. The Mega lines (the user approved the question's wording, section 12):
    Birch's intro (line 26 "nine quick questions", 37 "Eighth...", 38 the question), the stones' and the Key Stone's
    names / descriptions, the new abilities, the battle lines; + the version's stone gifts' lines (megas_stones.py)."""
    m = model()
    cfg = config()
    out = {'_doc': 'GENERATED by b2tools/patches/megas.py text from data/megas_config.json and b2tools/megas/: Mega '
                   'Evolution\'s text (notes/MEGA_EVOLUTION_RESEARCH.md). text.py installs it after every other '
                   'override, only when megas.enabled() (our C on, not HOENN_MEGAS=0).'}
    other = json.load(open(os.path.join(ROOT, 'src', 'text', 'overrides_other_regions.json'), encoding='utf-8'))[INTRO]
    assert 'I have eight quick' in other['26'] and other['37'].startswith('And last... a discovery of mine!'), \
        'overrides_other_regions.json lines 26 / 37 changed: update megas.py make_text'
    out[INTRO] = {'26': other['26'].replace('I have eight quick', 'I have nine quick'),
                  '37': other['37'].replace('And last... a discovery of mine!', 'Eighth... a discovery of mine!'),
                  str(MSG_MEGA_Q): MEGA_Q}
    t = m.item_text()
    for k, f in TXT.items():
        out[f] = {str(i): t[k][i] for i in sorted(t[k])}
    a = m.ability_text()
    for k, f in ABIL.items():
        out[f] = {str(core.FIRST_ABILITY + i): line for i, line in enumerate(a[k])}
    lines18, lines17 = m.battle_lines()
    out['system/0018.txt'] = {str(cfg['battle_text_first'] + i): line for i, line in enumerate(lines18)}
    assert not lines17, 'Electric Terrain\'s file 17 lines: not in HoennB2\'s set (add them here with their line)'
    import megas_stones
    sets = {}
    for ver in ('sapphire', 'ruby', 'emerald'):         # + the stone gifts' lines (megas_stones.py), per version
        o = dict(out)
        for k, lines in megas_stones.gift_text(ver).items():
            assert k not in o, k
            o[k] = lines
        sets[text_path(ver)] = o
    return sets


def make_text():
    done = []
    for path, o in text_sets().items():
        os.makedirs(os.path.dirname(path), exist_ok=True)
        json.dump(o, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        open(path, 'a').write('\n')
        done.append(f'{os.path.relpath(path, ROOT)}: ' + ', '.join(f'{k} {len(v)}' for k, v in o.items() if k != '_doc'))
    return '\n'.join(done)


# ---- the build ------------------------------------------------------------------------------------------------------------
def apply(files):
    import narcio
    m = model()
    pers, lu, evo = narcio.load(files, 16), narcio.load(files, 18), narcio.load(files, 19)
    out = [m.apply_records(pers, lu, evo)]
    for n, a in ((16, pers), (18, lu), (19, evo)): narcio.save(files, n, a)
    bd = art(m)
    spr, ico = narcio.load(files, 4), narcio.load(files, 7)
    out.append(m.apply_art(spr, ico, bd))
    narcio.save(files, 4, spr); narcio.save(files, 7, ico)
    data, icons = narcio.load(files, 24), narcio.load(files, 25)
    STATE['icons'] = m.apply_items(data, icons, bd)
    narcio.save(files, 24, data); narcio.save(files, 25, icons)
    low, high = m.stone_rows()
    out.append(f'{len(low)} stones on free ids, {len(high)} at 639..{m.item_last}, Key Stone {m.key_stone}')
    STATE['effects'] = (0, 0)
    if anim_on():
        import megas_anim
        ptc, eff = narcio.load(files, megas_anim.ARC_PARTICLES), narcio.load(files, megas_anim.ARC_EFFECT_SCRIPTS)
        a = anim_files(len(ptc), len(eff))
        narcio.save(files, megas_anim.ARC_PARTICLES, ptc + a['particles'])
        narcio.save(files, megas_anim.ARC_EFFECT_SCRIPTS, eff + a['scripts'])
        STATE['effects'] = a['effects']
        out.append(f'animation: particle files {a["ptc"][0]}, {a["ptc"][1]} ({sum(map(len, a["particles"]))} B), '
                   f'effects {a["effects"][0]:#x}, {a["effects"][1]:#x} ({sum(map(len, a["scripts"]))} B)')
    return 'megas: ' + '; '.join(out)


def _fairy_is_on(code):
    p = os.path.join(code, 'fairy_symbols.json')
    if not os.path.exists(p): return 0
    v = json.load(open(p))['Fairy_IsOn']
    return int(v, 0) if isinstance(v, str) else v


def _compile_link(workdir):
    import frontier_area

    def cl(src, base, defines):
        return frontier_area.link(frontier_area.compile(src, workdir, defines), base)
    return cl


def _read(code):
    return lambda name: bytearray(open(os.path.join(code, name), 'rb').read())


def _write(code):
    def w(name, d):
        p = os.path.join(code, name)
        if os.path.islink(p): os.unlink(p)
        open(p + '.tmp', 'wb').write(d); os.replace(p + '.tmp', p)
    return w


def apply_code(code):
    import frontier_area
    assert 'icons' in STATE, 'megas: apply() runs first'
    m = model()
    icons = STATE['icons']
    arm9 = _read(code)('arm9.bin')
    low = sorted((i, v) for i, v in icons.items() if i <= core.ITEM_LAST_B2)
    for item, (ch, pal) in low:
        at = core.ITEM_ICON_TABLE - core.ARM9 + 4 * item
        assert struct.unpack_from('<HH', arm9, at) in (core.DEFAULT_ICON, (ch, pal)), f'icon of item {item}: not free'
        struct.pack_into('<HH', arm9, at, ch, pal)
    _write(code)('arm9.bin', arm9)
    ov142 = bytes(_read(code)('arm9_ov142.bin'))
    import megas_stones
    tw = twins()
    st = megas_stones.stones_header(_version())
    effects = STATE.get('effects', (0, 0))
    assert not anim_on() or all(effects), 'megas: the animation\'s files were not added (apply)'
    header = m.config_header(hoenn_id(config()['flag']), config()['battle_text_first'], cast(m), tw, stones=st,
                             effects=effects)
    files = os.path.join(os.path.dirname(code), 'files')
    import narcio, megas_touch
    arc11 = narcio.load(files, megas_touch.ARC_BTLV) if touch_on() else None
    sym, base, size = frontier_area.add(files, 'megas', lambda b, tmp: m.build(
        b, tmp, _compile_link(tmp), header, bytes(arm9), ov142, icons, _fairy_is_on(code), twins=bool(tw), stones=True,
        touch_arc=arc11))
    loader = frontier_area.install(code)
    for name, fbase, addr, want, what in m.contexts(twins=bool(tw), stones=True):
        cur = bytes(_read(code)(name)[addr - fbase:addr - fbase + len(want)])
        assert cur == want, f'{what} at {addr:#x}: {cur.hex()} (expected {want.hex()})'
    h = m.hooks(sym, twins=bool(tw), stones=True, touch=touch_on(), anim=all(effects))
    core.patch(_read(code), _write(code), h)
    return (f'megas: {size} B in the Frontier code area at {base:#x} (code, icon palettes, item tables); {len(h)} sites; '
            f'{len(low)} item icons in arm9; {len(cast(m))} trainer rows, {len(tw)} twins, {len(st["rows"])} stone '
            f'balls ({_version()}); touch button {"on" if touch_on() else "off"}, animation effects '
            f'{effects[0]:#x}, {effects[1]:#x}; {loader}')


# ---- offline check ------------------------------------------------------------------------------------------------------
def _builds():
    import b2decomp
    return {'Black 2': os.path.join(b2decomp.BASE, 'build', 'b2_us', 'build'),
            'our decomp': os.path.join(b2decomp.SRC, 'build', 'b2_us', 'build')}


def _near_sites(hooks):
    """Our other patches' addresses (hex literals in b2tools/patches/*.py, *.c) within 8 bytes of a site"""
    found = []
    lits = []
    for f in sorted(os.listdir(HERE)):
        if not f.endswith(('.py', '.c')) or f.startswith('megas'): continue
        for a in re.findall(r'0x0?2[0-9a-fA-F]{6}\b|0x06[0-9a-fA-F]{6}\b', open(os.path.join(HERE, f), errors='ignore').read()):
            lits.append((int(a, 16), f))
    for name, fbase, addr, old, new, what in hooks:
        found += [f'{what} {addr:#x}: {f} has {a:#x}' for a, f in lits if addr - 8 <= a < addr + len(old) + 8]
    return sorted(set(found))


def _teams(ver):
    """{(class, id): [party species lists]} for this version: base, other-regions, rematch tiers (Emerald), twins"""
    def load(p):
        return json.load(open(p))['trainers'] if os.path.exists(p) else {}
    base = load(os.path.join(ROOT, 'data', 'hoenn_trainer_data.json'))
    if ver == 'emerald':
        base = load(os.path.join(ROOT, 'data', 'emerald', 'hoenn_trainer_data.json'))
    elif ver == 'ruby':
        rp = os.path.expanduser('~/HoennB2_srnext/data/ruby/hoenn_trainer_data.json')
        for p in (os.path.join(ROOT, 'data', 'ruby', 'hoenn_trainer_data.json'), rp):
            if os.path.exists(p): base = dict(base, **load(p)); break
    orp = {'sapphire': os.path.join(ROOT, 'data', 'hoenn_other_regions.json'),
           'emerald': os.path.join(ROOT, 'data', 'emerald', 'hoenn_other_regions.json'),
           'ruby': os.path.expanduser('~/HoennB2_srnext/data/ruby/hoenn_other_regions.json')}[ver]
    other = json.load(open(orp))['teams'] if os.path.exists(orp) else {}
    sp = lambda s: s.split()[0]
    out = {}
    for name, t in base.items():
        party = [p['species'] for p in t['party']]
        teams = [('base', party)]
        if name in other:
            o = list(party)
            for i, x in other[name]['party'].items(): o[int(i)] = x['species']
            teams.append(('other regions', o))
        out.setdefault((t['b2_class'], t['b2_id']), []).extend((name + ' ' + w, p) for w, p in teams)
    if ver == 'emerald':
        rm = json.load(open(os.path.join(ROOT, 'data', 'emerald', 'hoenn_rematch.json')))
        first = {r['row']: r['b2_id'] for r in rm['rows']}
        for s in rm['slots']:
            out.setdefault((s['b2_class'], first[s['row']]), []).append((s['trainer'], [sp(p) for p in s['party']]))
    return out


SPECIES = {}


def _species_ids():
    if not SPECIES:
        import b2decomp
        f = os.path.join(b2decomp.SRC, 'include', 'constants', 'species.h')
        for n, v in re.findall(r'#define\s+(SPECIES_\w+)\s+(\d+)', open(f).read()): SPECIES[n] = int(v)
    return SPECIES


def check_cast(m):
    """Each trainer row's species is in a team of a matching trainer (at its slot), in some team state; each twin row's
    trainer has the 'from' species at its slot in every state. -> (lines, faults)"""
    sid = _species_ids()
    name_of = {v: k for k, v in sid.items()}
    lines, bad = [], []
    for ver in ('sapphire', 'ruby', 'emerald'):
        try: teams = _teams(ver)
        except FileNotFoundError as e:                  # a tree without that version's trainer data (sr-next: Emerald)
            lines.append(f'  {ver:8} skipped: no trainer data in this tree ({os.path.basename(e.filename or "")})'); continue
        tw = twins(ver)
        swap = {(i, s): (f, to) for i, s, f, to, _ in tw}
        for (cls, tid, sp, stone, flag, form, slot, fb), e in zip(cast(m, ver), config()['trainers'][ver]):
            want = name_of.get(sp, sp)
            hits, miss = [], []
            for (c, i), ts in teams.items():
                if cls != core.CAST_ANY and c != cls or tid != core.CAST_ANY and i != tid: continue
                for label, party in ts:
                    party = list(party)
                    if (i, 4) in swap and len(party) > 4 and party[4] == name_of.get(swap[(i, 4)][0]):
                        party[4] = name_of.get(swap[(i, 4)][1])
                    ok = (want in party) if slot == core.CAST_ANY_SLOT else (len(party) > slot and party[slot] == want)
                    (hits if ok else miss).append(label)
            if cls in (7, 9, 31, 34):
                lines.append(f'  {ver:8} {e["who"]}: {want} (Frontier Brain: its Gold team, not in our trainer data)')
                continue
            if not hits: bad.append(f'{ver} {e["who"]}: no team of class {cls} id {tid} has {want}' +
                                     (f' at slot {slot}' if slot != core.CAST_ANY_SLOT else ''))
            lines.append(f'  {ver:8} {e["who"]}: {want} in {len(hits)} team(s); not in {len(miss)}'
                         + (f' ({", ".join(miss[:4])}{"..." if len(miss) > 4 else ""})' if miss else ''))
        for i, s, f, to, mv in tw:
            for (c, ti), ts in teams.items():
                if ti != i: continue
                for label, party in ts:
                    if not (len(party) > s and party[s] == name_of.get(f)):
                        if len(party) > 1: bad.append(f'{ver} twin {label}: slot {s} is {party[s] if len(party) > s else None}')
    return lines, bad


ROUTE120 = os.path.join(ROOT, 'src', 'field_scripts', 'scenes', 'Route120.inc')
ROUTE120_TEXT = os.path.join(ROOT, 'src', 'text', 'scenes', 'Route120.txt')


def check_story(m):
    """Steven's Route 120 gift (scenes/Route120.inc) against the config: the Key Stone's id, the starter stones (first +
    VAR_STARTER_MON 0 / 1 / 2 = Sceptile, Blaziken, Swampert), the flag, the line; the ninth question's text line"""
    bad = []
    src = open(ROUTE120, encoding='utf-8').read()
    d = {k: int(v, 0) for k, v in re.findall(r'#define\s+(R120_KEY_STONE|R120_STARTER_STONE|T_StevenKeyStone)\s+(\w+)', src)}
    st = config()['starter_stones']
    if d.get('R120_KEY_STONE') != m.key_stone: bad.append(f"R120_KEY_STONE {d.get('R120_KEY_STONE')} != {m.key_stone}")
    if d.get('R120_STARTER_STONE') != st['first']: bad.append(f"R120_STARTER_STONE {d.get('R120_STARTER_STONE')} != {st['first']}")
    for i, name in enumerate(st['megas']):
        if m.form_of(name)[2] != st['first'] + i: bad.append(f'{name}: stone {m.form_of(name)[2]} != {st["first"] + i}')
    if 'h_goto_if_unset ' + config()['flag'] not in src: bad.append(f"Route120.inc does not test {config()['flag']}")
    lines = open(ROUTE120_TEXT, encoding='utf-8').read().split('\n')
    if not lines[d.get('T_StevenKeyStone', 0)].startswith('Steven: One more thing'): bad.append('T_StevenKeyStone line')
    t = json.load(open(TEXT, encoding='utf-8'))[INTRO]
    if t.get(str(MSG_MEGA_Q)) != MEGA_Q: bad.append(f'intro line {MSG_MEGA_Q} (run `megas.py text`)')
    import importlib.util
    spec = importlib.util.spec_from_file_location('fairy_megas_check', os.path.join(HERE, 'fairy.py'))
    fairy = importlib.util.module_from_spec(spec); spec.loader.exec_module(fairy)
    if fairy.MSG_MEGA_Q != MSG_MEGA_Q: bad.append(f'fairy.py MSG_MEGA_Q {fairy.MSG_MEGA_Q} != {MSG_MEGA_Q}')
    return bad


def _built_files():
    """Our built ROMs' files folders here (work/rom*/files), to check the touch button's data in our ROMs too"""
    w = os.path.join(ROOT, 'work')
    return sorted(os.path.join(w, d, 'files') for d in os.listdir(w)
                  if d.startswith('rom') and os.path.isdir(os.path.join(w, d, 'files', 'a')))


def check():
    """Offline and read-only (writes only to a temporary folder; the animation's Ultra Moon files are read from the
    caches or the dump, and a dump read is kept in work/megas_anim/)."""
    import frontier_area, narcio, megas_touch, megas_anim
    import b2decomp
    m = model()
    ok = True
    bad = m.check_items()
    print('stone ids', 'ok' if not bad else f'BAD: {bad}')
    ok &= not bad
    import megas_stones
    vanilla = {n: open(os.path.join(_builds()['Black 2'], n), 'rb').read() for n in
               ('arm9.bin', 'arm9_ov036.bin', 'arm9_ov142.bin', 'arm9_ov167.bin', 'arm9_ov169.bin')}
    b2files = os.path.join(b2decomp.BASE, 'build', 'b2_us', 'files')
    arc11 = None
    if touch_on():
        for label, f in [('Black 2', b2files)] + [(os.path.relpath(f, ROOT), f) for f in _built_files()]:
            a = narcio.load(f, megas_touch.ARC_BTLV)
            bad = megas_touch.check_arc(a)
            print(f'touch button, {label}\'s a/0/1/1: ' + (f'BAD: {bad}' if bad else
                  f'palette {megas_touch.PALETTE_ROW} empty, used by none of the maps {[hex(x) for x in megas_touch.MAPS]}, '
                  f'the Back button\'s frame as expected'))
            ok &= not bad
            arc11 = arc11 or a
    effects = (0, 0)
    if anim_on():
        try:
            ptc = narcio.load(b2files, megas_anim.ARC_PARTICLES)
            built = anim_files(len(ptc), len(narcio.load(b2files, megas_anim.ARC_EFFECT_SCRIPTS)))
            lines, bad = megas_anim.check(built, ptc)
            print('animation (Black 2\'s counts): ' + '; '.join(lines) + (f' BAD: {bad}' if bad else ''))
            ok &= not bad
            effects = built['effects']
        except SystemExit as e:
            print(f'animation: BAD, {e}'); ok = False
            effects = (0x2a4, 0x2a5)
    tw = twins('emerald')
    header = m.config_header(hoenn_id(config()['flag']), config()['battle_text_first'], cast(m, 'emerald'), tw,
                             stones=megas_stones.stones_header('emerald'), effects=effects)
    icons = {i: (2000 + 2 * n, 2001 + 2 * n) for n, i in enumerate(sorted(m.stone_names())) if i != m.key_stone}
    with tempfile.TemporaryDirectory() as tmp:
        blob, sym = m.build(frontier_area.FRAM_BASE + 0x9000, tmp, _compile_link(tmp), header, vanilla['arm9.bin'],
                            vanilla['arm9_ov142.bin'], icons, 0x01FF8001, twins=True, stones=True, touch_arc=arc11)
        print(f'emerald: {len(blob)} B')
        for ver in ('sapphire', 'ruby'):
            h = m.config_header(hoenn_id(config()['flag']), config()['battle_text_first'], cast(m, ver), twins(ver),
                                stones=megas_stones.stones_header(ver), effects=effects)
            b2, _ = m.build(frontier_area.FRAM_BASE + 0x9000, tmp, _compile_link(tmp), h, vanilla['arm9.bin'],
                            vanilla['arm9_ov142.bin'], icons, 0, twins=True, stones=True, touch_arc=arc11)
            print(f'{ver}: {len(b2)} B')
    hooks = m.hooks(sym, twins=True, stones=True, touch=touch_on(), anim=all(effects))
    for label, d in _builds().items():
        good = 0
        for name, fbase, addr, old, new, what in hooks:
            cur = open(os.path.join(d, name), 'rb').read()[addr - fbase:addr - fbase + len(old)]
            if what.startswith(('SetScreen', 'ScChangeForm', 'StartMoveSelect')): print(f'  {label}: {what} {addr:#010x} '
                                                                                         f'{cur.hex()} -> {new.hex()}')
            if cur == old: good += 1
            else: print(f'  {label}: {what} {addr:#010x} MISMATCH {cur.hex()} (expected {old.hex()})'); ok = False
        for name, fbase, addr, want, what in m.contexts(twins=True, stones=True):
            cur = open(os.path.join(d, name), 'rb').read()[addr - fbase:addr - fbase + len(want)]
            if cur == want: good += 1
            else: print(f'  {label}: {what} {addr:#010x} MISMATCH {cur.hex()}'); ok = False
        print(f'hook sites in {label}\'s build: {good} of {len(hooks) + len(m.contexts(twins=True, stones=True))} as expected')
    near = _near_sites(hooks)
    print(f'our other patches near a site: {len(near)}' + ''.join(f'\n  {x}' for x in near))
    lines, bad = check_cast(m)
    print('trainer table:'); print('\n'.join(lines))
    print('trainer table', 'ok' if not bad else f'BAD: {bad}')
    ok &= not bad
    bad = check_story(m)
    print('story', 'ok' if not bad else f'BAD: {bad}')
    ok &= not bad
    stale = [os.path.relpath(p, ROOT) for p, o in text_sets().items()
             if not os.path.exists(p) or json.load(open(p, encoding='utf-8')) != o]
    print('text: ' + (f'BAD, not current (run `megas.py text`): {stale}' if stale else
                      'the three versions\' files current (' + ', '.join(os.path.relpath(p, ROOT) for p in text_sets()) + ')'))
    ok &= not stale
    try:
        art(m); print(f'art pack: ok ({os.path.getsize(ART)} B)')
    except (AssertionError, FileNotFoundError) as e:
        print(f'art pack: {e}'); ok = False
    print(f'{len(m.megas)} Megas, {len(blob)} B in the Frontier code area (code + tables), abilities used: '
          f'{sorted(m.abilities_used())}; Key Stone {m.key_stone}, flag {hoenn_id(config()["flag"])}; '
          f'symbols: ' + ', '.join(f'{k} {v:#x}' for k, v in sorted(sym.items()) if k.startswith(('Megas_', 'NewAbility')))[:400])
    print('\n---- the stones in the world (megas_stones.py check)')
    ok &= megas_stones.check()
    return ok


if __name__ == '__main__':
    cmd = sys.argv[1:]
    if cmd == ['check']: sys.exit(0 if check() else 1)
    elif cmd == ['text']: print(make_text())
    elif cmd == ['art']: print(make_art())
    elif cmd == ['um']:
        import megas_anim
        import um_read
        for rid in megas_anim.RESOURCES: print(rid, len(um_read.fetch(rid, [UM_KEEP], um_dump(), UM_KEEP)), 'B')
        print(f'kept in {UM_KEEP} (git-ignored)')
    else: print(__doc__)
