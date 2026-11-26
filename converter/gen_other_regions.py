"""Pokémon from other regions (Birch's eighth question, FLAG_OTHER_REGIONS; user decisions 2026-11-22, notes/DECISIONS.md;
notes/OTHER_REGIONS_PLAN.md). With the answer YES a zone's encounter file is swapped for its other-regions twin (Gen 4 and
Gen 5 Pokémon in some of its slots), after the Champion for the twin of both (the post-game twin with the same slots, and
the other version's new exclusives), and the Gym Leaders, the Elite Four and the Champion battle with their other-regions
parties. This writes those files from data/hoenn_other_regions.json (Sapphire; data/ruby/ and data/emerald/ copies
REPLACE its "maps" and "teams"):

    python3 gen_other_regions.py [--check] [--report]   (HOENN_VERSION=ruby|emerald for the others; after gen_encounters,
                                                          gen_caves, gen_postgame_encounters and gen_trainers of the version)
    python3 gen_other_regions.py --allocate              the twins' a/1/2/7 ids of every version's maps ("files", FIXED
                                                          once given; shared by the versions, as the post-game twins')

Wild twins (src/encounters[/ruby|/emerald]/NNNN_or_<Map>.s, NNNN_orpg_<Map>.s; only the files that differ from
Sapphire's in the version folders; stale ones go to ~/.Trash):
- an edit is {section: {slot: "SPECIES_X" or "SPECIES_X:form"}}, sections grass (12 slots), surf (5), fishing (the Super
  Rod's 5), rippling_fishing (the Old Rod's 2, then the Good Rod's 3); a slot keeps its levels (already on the level
  curve), so a new species comes in at the level of the Pokémon it stands in for. rock_smash edits are read by
  b2tools/patches/hm_free.py (the Rock Smash script), not written here;
- the other-regions twin = the version's installed table + the edits; the twin of both = the version's installed post-game
  twin (or the table) + the edits + "after_champion";
- a twin keeps its id's size: a Black 2 file (232 B, or 928 B = the table four times), or 232 B for an appended id (Black
  2's 135 files, Emerald's own 135-139, then ours: b2tools/patches/encounters.py appends them, filling gaps with empty
  tables).
Rules (the build of this file stops on any): every slot holds a Gen 3 species (never a twin's own), the new species is Gen
4 or 5 (387-649) and not a legendary, mythical, fossil or Zorua's line; a starter (Turtwig ... Oshawott) only in "starter"
slots of 1 %; every Gen 3 species keeps a slot in each group it had (land, surf, the three rods together); no slot the
post-game twin edits is touched; the zone's DexNav icons (land + surf species) stay at 12 or fewer in all four states.

Trainers (src/trainers/other_regions[/ruby|/emerald]/NNNN_<name>.s, NNNN = the trainer's own a/0/9/1-2 id): "teams" =
{TRAINER_X: {"type": ..., "party": {index: {"species": ..., "moves": [4], "item": optional}}}}, each a copy of the version's
installed trainer source (gen_trainers.py's) with those Pokémon changed: the same record line (class, party kind, items,
AI, money), the same party size, levels and difficulty. b2tools/patches/postgame_encounters.py appends their parties to
a/0/9/2 and tells the decomp's HoennB2_TrainerPartyRead (src/system/tr_tool.c) which file each trainer reads with the flag.
"""
import glob, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..'))
sys.path.insert(0, os.path.join(ROOT, 'b2tools'))
sys.path.insert(0, HERE)
import version  # noqa: E402
import gen_postgame_encounters as GPE  # noqa: E402

DATA = os.path.join(ROOT, 'data', 'hoenn_other_regions.json')
ENC = os.path.join(ROOT, 'src', 'encounters')
TRAINERS = os.path.join(ROOT, 'src', 'trainers')
TEAMS_OUT = os.path.join(TRAINERS, 'other_regions')
TABLE = 232
FIRST_APPENDED = 140            # after Black 2's 135 files and Emerald's own 135-139 (data/emerald/hoenn_encounters.json)
ODDS = {'grass': [20, 20, 10, 10, 10, 10, 5, 5, 4, 4, 1, 1], 'surf': [60, 30, 5, 4, 1], 'fishing': [40, 40, 15, 4, 1],
        'rippling_fishing': [70, 30, 60, 20, 20], 'rock_smash': [60, 30, 5, 4, 1]}
WILD_SECTIONS = ('grass', 'surf', 'fishing', 'rippling_fishing')
STARTERS = set(range(387, 396)) | set(range(495, 504))
DENY = set(range(480, 495)) | set(range(638, 650)) | {408, 409, 410, 411, 564, 565, 566, 567, 570, 571}
TWIN_RE = re.compile(r'_(or|orpg)_')
TRASH = os.path.expanduser('~/.Trash')


# ---- data ---------------------------------------------------------------------------------------------------------------
def load(version_=None):
    """The version's {"files", "pairs", "maps", "teams"}: the base file's "files"; "maps" and "teams" from the version's
    copy when it has them."""
    v = version_ or version.VERSION
    base = json.load(open(DATA, encoding='utf-8'))
    out = {'files': base.get('files', {}), 'maps': base['maps'], 'teams': base.get('teams', {})}
    over = version.OVERLAYS[v]
    if over:
        alt = os.path.join(os.path.dirname(DATA), over, os.path.basename(DATA))
        if os.path.exists(alt):
            d = json.load(open(alt, encoding='utf-8'))
            for k in ('maps', 'teams'):
                if k in d: out[k] = d[k]
    return out


def species_ids():
    import b2decomp
    p = os.path.join(b2decomp.SRC, 'build', 'include', 'generated', 'constants', 'species.h')
    return {k: int(v) for k, v in re.findall(r'#define (SPECIES_\w+)\s+(\d+)', open(p).read())}


def spec(s):
    """("SPECIES_X", form) of "SPECIES_X" or "SPECIES_X:form"."""
    name, _, form = s.partition(':')
    return name, int(form or 0)


def map_groups(maps, reg):
    """{map listed in "maps": [every map of its encounter file]} (a listed map's "shares", checked against the registry)."""
    out = {}
    for m, e in maps.items():
        group = [m] + list(e.get('shares', []))
        for x in group:
            assert reg.get(x) == reg[m], f'{m}: {x} does not share its encounter file ({reg.get(x)} != {reg[m]})'
        out[m] = group
    return out


def group_name(maps):
    if len(maps) == 1: return maps[0]
    head = os.path.commonprefix(maps).rstrip('_')
    return GPE.group_name(maps) if len(head) >= 4 else f'{maps[0]}_and_{len(maps) - 1}_more'



# ---- the installed tables ---------------------------------------------------------------------------------------------
def version_dirs(d, version_):
    over = version.OVERLAYS[version_]
    return ([os.path.join(d, over)] if over else []) + [d]


def installed_base(fid, version_):
    """The source of a/1/2/7 file fid as version_ installs it (its overlay folder first): neither a post-game nor an
    other-regions twin."""
    for d in version_dirs(ENC, version_):
        hits = [p for p in glob.glob(os.path.join(d, f'{fid:04d}_*.s'))
                if '_pg_' not in os.path.basename(p) and not TWIN_RE.search(os.path.basename(p))]
        if hits:
            assert len(hits) == 1, hits
            return hits[0]
    raise SystemExit(f'gen_other_regions: {version_} installs no table as file {fid}')


def installed_pg(fid, version_):
    for d in version_dirs(ENC, version_):
        hits = glob.glob(os.path.join(d, f'{fid:04d}_pg_*.s'))
        if hits:
            assert len(hits) == 1, hits
            return hits[0]
    raise SystemExit(f'gen_other_regions: {version_} has no post-game twin {fid}')


def edited(lines, secs, edits, ids, problems, where, over_new=False):
    """lines with the edits (a copy) and [(section, slot, old species, new species)]. over_new: the slot may hold one of
    our new species already ("after_champion" on an other-regions slot)."""
    lines, out = list(lines), []
    for sec, slots in edits.items():
        if sec not in WILD_SECTIONS: continue
        if sec not in secs or not secs[sec]:
            problems.append(f'{where} {sec}: the table has no such section'); continue
        for k, s in slots.items():
            k = int(k)
            name, form = spec(s)
            if k >= len(secs[sec]): problems.append(f'{where} {sec} {k}: no such slot'); continue
            at, _, lo, hi = secs[sec][k]
            old = re.match(r'\s*Encounter (\w+),', lines[at]).group(1)
            if old not in ids or (ids[old] > 386 and not over_new):
                problems.append(f'{where} {sec} {k}: holds {old}, not a Gen 3 species')
            if name not in ids: problems.append(f'{where} {sec} {k}: unknown {name}'); continue
            lines[at] = f'    Encounter {name}, {lo}, {hi}' + (f', form={form}' if form else '')
            out.append((sec, k, old, name))
    return lines, out


def species_of(lines):
    """{section: [species per slot]} of one table's lines."""
    out, sec = {}, None
    for l in lines:
        m = re.match(r'\s*(\w+Encounters)$', l)
        if m:
            sec = next((k for k, v in GPE.SECTIONS.items() if v == m.group(1)), None); out[sec] = []; continue
        m = re.match(r'\s*Encounter (\w+),', l)
        if m and sec: out[sec].append(m.group(1))
    return out


def icons(sp):
    return len(set(sp.get('grass', []))) + len(set(sp.get('surf', [])))


def check_table(where, base_sp, pg_sp, or_sp, both_sp, edits, after, pg_slots, ids, problems):
    """The rules on one map's four tables."""
    def allowed(name, sec, k, starter_ok):
        n = ids.get(name, 0)
        if not 387 <= n <= 649 or n in DENY:
            problems.append(f'{where} {sec} {k}: {name} is not allowed (Gen 4/5 only, no legendaries / fossils / Zorua)')
        if n in STARTERS and not (starter_ok and ODDS[sec][int(k)] <= 1):
            problems.append(f'{where} {sec} {k}: the starter {name} only in a 1 % "starter" slot')
    starter_slots = {(sec, str(k)) for sec, ks in edits.get('starter', {}).items() for k in ks}
    for src in (edits, after):
        for sec, slots in src.items():
            if sec not in ODDS: continue
            for k, s in slots.items():
                allowed(spec(s)[0], sec, k, (sec, str(k)) in starter_slots)
                if sec in WILD_SECTIONS and (sec, int(k)) in pg_slots:
                    problems.append(f'{where} {sec} {k}: a slot the post-game twin edits')
    for sec in ('grass', 'surf'):
        for name, before, after_ in (('other regions', base_sp, or_sp), ('both', (pg_sp or base_sp), both_sp)):
            lost = set(before.get(sec, [])) - set(after_.get(sec, []))
            if name == 'both':                      # (the other-regions table's own new species must stay too)
                lost |= (set(or_sp.get(sec, [])) - set(base_sp.get(sec, []))) - set(after_.get(sec, []))
            if lost: problems.append(f'{where} {sec} ({name}): {sorted(lost)} lose every slot')
    fish = lambda sp: set(sp.get('fishing', [])) | set(sp.get('rippling_fishing', []))
    if fish(base_sp) - fish(or_sp):
        problems.append(f'{where} fishing: {sorted(fish(base_sp) - fish(or_sp))} lose every rod slot')
    worst = max(icons(t) for t in (base_sp, pg_sp or base_sp, or_sp, both_sp))
    if worst > 12:
        problems.append(f'{where}: {worst} DexNav icons in one state (at most 12: notes/DEXNAV.md "Budgets")')
    return worst


def wild(version_, problems):
    """{base file: {"maps", "or", "both" (lines or None), "report"}} of the version."""
    d = load(version_)
    reg = GPE.registry()
    pg_files, pg_maps = GPE.load(version_)
    ids = species_ids()
    out = {}
    for m, group in map_groups(d['maps'], reg).items():
        e = d['maps'][m]
        fid = reg[m]
        lines, rates, secs = GPE.parse(installed_base(fid, version_))
        pg_lines = pg_secs = None
        pg_slots = set()
        pgm = next((x for x in group if x in pg_maps), None)
        if pgm is not None:
            pg_lines, _, pg_secs = GPE.parse(installed_pg(pg_files[pgm], version_))
            pg_slots = {(sec, int(k)) for sec, sl in pg_maps[pgm].items() if sec in GPE.SECTIONS for k in sl}
        or_lines, changes = edited(lines, secs, e, ids, problems, f'{version_} {m}')
        after = e.get('after_champion', {})
        both_src_lines = pg_lines if pg_lines is not None else lines
        both_src_secs = pg_secs if pg_secs is not None else secs
        both_lines, _ = edited(both_src_lines, both_src_secs, e, ids, problems, f'{version_} {m}')
        if after:
            both_lines, _ = edited(both_lines, both_src_secs, after, ids, problems, f'{version_} {m} after_champion',
                                   over_new=True)
        worst = check_table(f'{version_} {m}', species_of(lines), species_of(pg_lines) if pg_lines else None,
                            species_of(or_lines), species_of(both_lines), e, after, pg_slots, ids, problems)
        out[fid] = {'maps': group, 'listed': m, 'or': or_lines,
                    'both': both_lines if (pg_lines is not None or after) else None,
                    'changes': changes, 'icons': worst, 'note': e.get('note', '')}
    return out


# ---- ids ----------------------------------------------------------------------------------------------------------------
def allocate():
    """Give every listed map of every version its twin ids ("files": {map: {"or": id, "both": id}}; "both" only for a map
    with a post-game twin in some version or "after_champion" edits), keeping the ones given; a Black 2 id only if no
    zone header of Black 2 names it (a Unova zone Hoenn leaves in the table keeps its file, and postgame_encounters.py
    refuses a twin any zone header names: e.g. zones 228/231/234/593-595 keep 31/33/36/77-79), so in practice from
    FIRST_APPENDED on."""
    import narcio, zoneheaders, b2decomp
    base = json.load(open(DATA, encoding='utf-8'))
    files = base.setdefault('files', {})
    vanilla = os.path.join(b2decomp.BASE, 'build', 'b2_us', 'files')
    n_files = len(narcio.load(vanilla, 127))
    headers, _ = zoneheaders.load(vanilla)
    keep = {headers[z]['encounters'] for z in (427, 428)}
    used = set(GPE.registry().values()) | set(json.load(open(GPE.DATA))['files'].values()) | keep | {0}
    for d in [ENC] + [os.path.join(ENC, o) for o in version.OVERLAYS.values() if o]:
        used |= {int(os.path.basename(p)[:4]) for p in glob.glob(os.path.join(d, '*.s')) if not TWIN_RE.search(p)}
    used |= {v for f in files.values() for v in f.values()}
    named = {h['encounters'] for h in headers}
    free = [i for i in range(n_files) if i not in used and i not in named]
    nxt = max([FIRST_APPENDED - 1] + [v for f in files.values() for v in f.values()]) + 1
    def take():
        nonlocal nxt
        if free: return free.pop(0)
        nxt += 1
        return nxt - 1
    need_both = set()
    names = []
    for v in version.VERSIONS:
        d = load(v)
        pg_maps = GPE.load(v)[1]
        for m, e in d['maps'].items():
            if m not in names: names.append(m)
            if e.get('after_champion') or any(x in pg_maps for x in [m] + list(e.get('shares', []))):
                need_both.add(m)
    given = []
    for m in names:
        f = files.setdefault(m, {})
        if 'or' not in f: f['or'] = take(); given.append(f'{m} or {f["or"]}')
        if m in need_both and 'both' not in f: f['both'] = take(); given.append(f'{m} both {f["both"]}')
    base['files'] = dict(sorted(files.items()))
    json.dump(base, open(DATA, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
    print(f'allocate: {len(given)} new ids', ' '.join(given))


# ---- writing ------------------------------------------------------------------------------------------------------------
def sizes():
    import narcio, b2decomp
    return [len(x) for x in narcio.load(os.path.join(b2decomp.BASE, 'build', 'b2_us', 'files'), 127)]


def twin_text(kind, fid, tid, maps, reg, lines, note):
    what = {'or': 'other-regions twin', 'orpg': 'other-regions + post-game twin'}[kind]
    when = {'or': 'with Birch\'s "other regions" answer (FLAG_OTHER_REGIONS)',
            'orpg': 'with Birch\'s "other regions" answer after the Champion'}[kind]
    n = sizes()
    reps = n[tid] // TABLE if tid < len(n) else 1
    assert tid >= len(n) or n[tid] % TABLE == 0 and reps in (1, 4), (tid, n[tid] if tid < len(n) else None)
    return (f'#include "asm/encounters.inc"\n\n// {group_name(maps)}: the {what} (encounter file {tid}) of '
            + ', '.join(f'{m} (file {reg[m]})' for m in maps) + f' in {version.NAME} NDS, read {when}\n'
            f'// (src/hoennb2/resident/postgame_enc.c). Generated by converter/gen_other_regions.py from '
            f'data/hoenn_other_regions.json: {note}.\n\n' + '\n'.join(lines * reps) + '\n')


def write_wild(tables, check):
    d = load()
    reg = GPE.registry()
    out_dir = version.overlay_dir(ENC)
    wanted, written, kept, differs = set(), [], [], []
    for fid, t in sorted(tables.items()):
        ids = d['files'].get(t['listed'])
        if not ids or 'or' not in ids:
            raise SystemExit(f'gen_other_regions: {t["listed"]} has no twin ids: run --allocate')
        for kind, lines in (('or', t['or']), ('orpg', t['both'])):
            if lines is None: continue
            tid = ids['or' if kind == 'or' else 'both']
            text = twin_text(kind, fid, tid, t['maps'], reg, lines, t['note'])
            path = os.path.join(out_dir, f'{tid:04d}_{kind}_{group_name(t["maps"])}.s')
            if version.has_overlay():
                shared = glob.glob(os.path.join(ENC, f'{tid:04d}_{kind}_*.s'))
                if shared and open(shared[0]).read().split('\n\n', 2)[-1] == text.split('\n\n', 2)[-1]:
                    kept.append(tid); continue
            wanted.add(os.path.basename(path))
            if not os.path.exists(path) or open(path).read() != text:
                differs.append(os.path.relpath(path, ROOT))
                if not check: open(path, 'w').write(text)
            written.append(f'{t["listed"]}:{kind}{tid}')
    stale = [p for p in glob.glob(os.path.join(out_dir, '*.s')) if TWIN_RE.search(os.path.basename(p))
             and os.path.basename(p) not in wanted]
    for p in stale:
        differs.append(f'stale {os.path.relpath(p, ROOT)}')
        if not check: os.rename(p, os.path.join(TRASH, f'{os.path.basename(p)}.{os.getpid()}'))
    return written, kept, differs


def trainer_ids(version_):
    """{TRAINER_X: Black 2 id} of the version (gen_trainers.py's registries)."""
    s = json.load(open(os.path.join(ROOT, 'data', 'hoenn_trainers.json')))['trainers']
    if version_ != 'emerald':
        return dict(s)
    e = json.load(open(os.path.join(ROOT, 'data', 'emerald', 'hoenn_trainers.json')))['trainers']
    return {k: v for k, v in e.items() if isinstance(v, int)}


def installed_trainer(tid, version_):
    for d in version_dirs(TRAINERS, version_):
        hits = glob.glob(os.path.join(d, f'{tid:04d}_*.s'))
        if hits:
            assert len(hits) == 1, hits
            return hits[0]
    raise SystemExit(f'gen_other_regions: {version_} installs no trainer {tid}')


def personal_types():
    import b2decomp
    out = {}
    for p in glob.glob(os.path.join(b2decomp.SRC, 'data', 'personal', '*.s')):
        t = open(p).read()
        m, ty = re.search(r'// (SPECIES_\w+)', t), re.search(r'Types (\w+), (\w+)', t)
        if m and ty: out[m.group(1)] = {ty.group(1), ty.group(2)}
    return out


def teams(version_, problems):
    """{trainer id: (source text, [(index, old, new)])} of the version's other-regions parties."""
    import b2decomp
    d = load(version_)
    reg = trainer_ids(version_)
    moves = set(re.findall(r'#define (MOVE_\w+)\s', open(os.path.join(b2decomp.SRC, 'build', 'include', 'generated',
                                                                     'constants', 'moves.h')).read()))
    items = set(re.findall(r'#define (ITEM_\w+)\s', open(os.path.join(b2decomp.SRC, 'include', 'constants', 'items.h')).read()))
    ids, types = species_ids(), personal_types()
    out = {}
    for name, t in d['teams'].items():
        if name.startswith('_'): continue
        if name not in reg: problems.append(f'{version_} {name}: no such trainer'); continue
        tid = reg[name]
        src = open(installed_trainer(tid, version_)).read()
        lines = src.split('\n')
        mons = [i for i, l in enumerate(lines) if l.strip().startswith('PartyMon ')]
        want = {f'TYPE_{x.upper()}' for x in t['type'].replace(',', ' ').split()}
        changes = []
        for k, p in t['party'].items():
            k = int(k)
            if k >= len(mons): problems.append(f'{version_} {name} {k}: the party has {len(mons)}'); continue
            l = lines[mons[k]]
            old = re.search(r'species=(SPECIES_\w+)', l).group(1)
            new = p['species']
            if new not in ids: problems.append(f'{version_} {name} {k}: unknown {new}'); continue
            if ids[new] < 387 or ids[new] in DENY or ids[new] in STARTERS:
                problems.append(f'{version_} {name} {k}: {new} is not a Gen 4/5 species allowed here')
            if not types.get(new, set()) & want:
                problems.append(f'{version_} {name} {k}: {new} is not of {t["type"]}')
            l = l.replace(f'species={old}', f'species={new}')
            if 'move1=' in l:
                ms = p['moves']
                assert len(ms) == 4, (name, k, ms)
                for m in ms:
                    if m not in moves: problems.append(f'{version_} {name} {k}: unknown move {m}')
                for j, m in enumerate(ms, 1):
                    l = re.sub(rf'move{j}=MOVE_\w+', f'move{j}={m}', l)
            elif p.get('moves'):
                problems.append(f'{version_} {name} {k}: the party has no moves of its own (default moves): drop "moves"')
            if p.get('item'):
                if p['item'] not in items: problems.append(f'{version_} {name} {k}: unknown item {p["item"]}')
                if 'item=' in l: l = re.sub(r'item=ITEM_\w+', f'item={p["item"]}', l)
                else: problems.append(f'{version_} {name} {k}: the party carries no items')
            lines[mons[k]] = l
            changes.append((k, old, new))
        head = re.sub(r'^// (TRAINER_\w+)(.*): generated by converter/gen_trainers.py, do not edit',
                      lambda m: f'// {m.group(1)}{m.group(2)}, with Birch\'s "other regions" answer (FLAG_OTHER_REGIONS): '
                                f'generated by converter/gen_other_regions.py from data/hoenn_other_regions.json and '
                                f'{os.path.relpath(installed_trainer(tid, version_), ROOT)}, do not edit', '\n'.join(lines),
                      count=1, flags=re.M)
        out[tid] = (head, changes, name)
    return out


def write_teams(parties, check):
    out_dir = version.overlay_dir(TEAMS_OUT)
    os.makedirs(out_dir, exist_ok=True)
    wanted, differs, written, kept = set(), [], [], []
    for tid, (text, changes, name) in sorted(parties.items()):
        path = os.path.join(out_dir, f'{tid:04d}_{name[8:].lower()}.s')
        if version.has_overlay():
            shared = glob.glob(os.path.join(TEAMS_OUT, f'{tid:04d}_*.s'))
            if shared and _body(open(shared[0]).read()) == _body(text):
                kept.append(tid); continue
        wanted.add(os.path.basename(path))
        if not os.path.exists(path) or open(path).read() != text:
            differs.append(os.path.relpath(path, ROOT))
            if not check: open(path, 'w').write(text)
        written.append(f'{name}:{tid}')
    for p in glob.glob(os.path.join(out_dir, '*.s')):
        if os.path.basename(p) not in wanted:
            differs.append(f'stale {os.path.relpath(p, ROOT)}')
            if not check: os.rename(p, os.path.join(TRASH, f'{os.path.basename(p)}.{os.getpid()}'))
    return written, kept, differs


def _body(text):
    return '\n'.join(l for l in text.split('\n') if not l.startswith('//'))


# ---- the build's view (b2tools/patches/postgame_encounters.py, dexnav_snapshots.py, hm_free.py) -------------------------
def twin_ids(version_=None):
    """{installed file: (other-regions twin, both twin)} of the version (both = the other-regions twin when the version
    has no table of both for that file)."""
    v = version_ or version.VERSION
    d = load(v)
    reg = GPE.registry()
    pg_maps = GPE.load(v)[1]
    out = {}
    for m, e in d['maps'].items():
        f = d['files'].get(m)
        if not f: raise SystemExit(f'gen_other_regions: {m} has no twin ids: run --allocate')
        group = [m] + list(e.get('shares', []))
        has_both = bool(e.get('after_champion')) or any(x in pg_maps for x in group)
        out[reg[m]] = (f['or'], f['both'] if has_both else f['or'])
    return out


def twin_file_ids():
    """Every a/1/2/7 id a twin holds (post-game and other regions, all versions): the converters that give maps new
    files (gen_encounters.py, gen_caves.py, gen_caves_emerald.py) must never take one."""
    out = set(json.load(open(GPE.DATA))['files'].values())
    if os.path.exists(DATA):
        out |= {v for f in json.load(open(DATA, encoding='utf-8')).get('files', {}).values() for v in f.values()}
    return out


def rock_smash(version_=None):
    """{map: {slot: (species, form)}} of the version's Rock Smash edits (b2tools/patches/hm_free.py)."""
    d = load(version_)
    out = {}
    for m, e in d['maps'].items():
        if 'rock_smash' in e:
            for x in [m] + list(e.get('shares', [])):
                out[x] = {int(k): spec(s) for k, s in e['rock_smash'].items()}
    return out


def main(argv):
    if '--allocate' in argv:
        return allocate()
    check = '--check' in argv
    problems = []
    tables = wild(version.VERSION, problems)
    parties = teams(version.VERSION, problems)
    if problems:
        raise SystemExit(f'gen_other_regions ({version.NAME}): ' + '\n  '.join([''] + problems))
    w, k, diff = write_wild(tables, check)
    tw, tk, tdiff = write_teams(parties, check)
    print(f'{version.NAME}: {len(w)} other-regions tables' + (f' (shared with Sapphire: {len(k)})' if k else '')
          + f', {len(tw)} trainers' + (f' (shared with Sapphire: {len(tk)})' if tk else ''))
    if '--report' in argv:
        for fid, t in sorted(tables.items()):
            print(f'  {t["listed"]:32s} {fid:4d} icons {t["icons"]:2d}  '
                  + ', '.join(f'{s} {k} {o[8:].title()}->{n[8:].title()}' for s, k, o, n in t['changes']))
        for tid, (_, ch, name) in sorted(parties.items()):
            print(f'  {name:28s} {tid:4d}  ' + ', '.join(f'{k}: {o[8:].title()} -> {n[8:].title()}' for k, o, n in ch))
    if check:
        if diff or tdiff:
            raise SystemExit('gen_other_regions --check: generated files differ: ' + ', '.join(diff + tdiff))
        print('check: the generated files are current')
    return tables, parties


if __name__ == '__main__':
    main(sys.argv[1:])
