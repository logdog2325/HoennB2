"""The wild-table sets: post-game (postgame_dex, 2026-11-09; notes/POSTGAME.md "Post-game dex completion") and other
regions (Birch's eighth question, 2026-11-22; notes/OTHER_REGIONS_PLAN.md). A zone's encounter file can have three twins,
picked by the decomp's src/hoennb2/resident/postgame_enc.c (HoennB2_ZoneEncID, called by EncData_Load in ov012
field_encount_st.c in place of GetZoneEncID):
- post-game, after the Champion (FLAG_SYS_GAME_CLEAR = Black 2's game-clear flag 2400): src/encounters[/version]/
  NNNN_pg_*.s, converter/gen_postgame_encounters.py from data/hoenn_postgame_encounters.json;
- other regions, with FLAG_OTHER_REGIONS (Birch's YES, or the lab worker's): NNNN_or_*.s, and both: NNNN_orpg_*.s,
  converter/gen_other_regions.py from data/hoenn_other_regions.json.
The twins are ordinary a/1/2/7 files (the encounters patch installs them). With the same flag the Gym Leaders, the Elite
Four and the Champion read their other-regions parties (src/trainers/other_regions[/version]/NNNN_*.s, gen_other_regions.py):
this patch appends them to a/0/9/2 (apply) and the decomp's HoennB2_TrainerPartyRead (src/system/tr_tool.c
TrainerData_ReadParty) reads that file for the trainer.
This patch fills gHoennB2WildSets in the resident pool:
  u16 flagOther, u16 pairCount, u16 cellCount[3], u16 trainerCount;
  {u16 file, u16 postgame, u16 other, u16 both} x pairCount (0xffff: the file itself);
  {u16 species, u8 cell, u8 bits} x (cellCount[0] + [1] + [2]); {u16 trainer, u16 partyFile} x trainerCount
- pairs: every installed file with a twin (keyed by file, so every zone of a map, e.g. Route 111's desert zones, follows;
  one file may serve several zones);
- cells: the Pokédex area page per state (HoennB2_PostgameHabitat, called by hoenn_pokedex's ITCM HabitatRead): for every
  (species, habitat index) whose value in that state differs from the habitat file's, the state's value (Black 2's
  encounter-group bits of every zone of that cell, with the state's twins), the way hoenn_pokedex.habitat() computes them.
build_rom.py adds this patch itself (after hoenn_pokedex) when our C is on; with it off there are no twins.
Checks (the build stops): every twin id is used by no zone header of this build (a Hoenn zone pointing at it would get
the twin in every state) and has its file's original size (232 B for an appended one); each map's file is the one
data/hoenn_encounters.json names; an other-regions party has its trainer's record (same party kind and size).
    python3 postgame_encounters.py      the version's sets (HOENN_VERSION=...), without a build
"""
import glob, json, os, re, struct, sys
import importlib.util

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'converter'))
import b2decomp, resident, version  # noqa: E402
import gen_postgame_encounters as GPE  # noqa: E402
import gen_other_regions as GOR  # noqa: E402

DATA = {}                                   # apply() -> apply_code(): sets, cells, trainers
SAME = 0xFFFF
TABLE = 232


def pairs():
    """[(installed file, post-game twin)] of this version, one per file."""
    files, maps = GPE.load()
    reg = GPE.registry()
    out = {}
    for m in maps:
        f, t = reg[m], files[m]
        assert out.get(f, t) == t, f'{m}: file {f} has two twins ({out[f]}, {t})'
        out[f] = t
    return sorted(out.items())


def wild_sets():
    """[(installed file, post-game, other regions, both)] of this version (SAME: the file itself)."""
    pg = dict(pairs())
    other = GOR.twin_ids()
    out = []
    for f in sorted(set(pg) | set(other)):
        o, b = other.get(f, (SAME, SAME))
        out.append((f, pg.get(f, SAME), o, b if f in other else pg.get(f, SAME)))
    return out


def twins_of(sets):
    """{state: {file: twin}} for the states 1 post-game, 2 other regions, 3 both."""
    return {k: {f: (t[k - 1] if t[k - 1] != SAME else f) for f, *t in sets} for k in (1, 2, 3)}


def flag_other():
    m = re.search(r'#define\s+FLAG_OTHER_REGIONS\s+(\d+)', open(os.path.join(ROOT, 'src', 'include', 'hoenn.h')).read())
    assert m and int(m.group(1)) >= 16, 'FLAG_OTHER_REGIONS missing from src/include/hoenn.h'
    return int(m.group(1))


def _pokedex():
    spec = importlib.util.spec_from_file_location('hoenn_pokedex_pg', os.path.join(HERE, 'hoenn_pokedex.py'))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


def file_bits(data, dex):
    """{species: habitat bits} of an a/1/2/7 file's first table (hoenn_pokedex.zone_bits' rule)."""
    n = len(data) // dex.ENC_TABLE
    assert n in (1, 4) and len(data) == n * dex.ENC_TABLE, len(data)
    bits = {}
    for k in range(56):
        sp = struct.unpack_from('<H', data, 8 + 4 * k)[0] & 0x7FF
        g = dex.GROUPS[k]
        if g == 6: g = 5                 # (rods_fix) the Old / Good Rod's slots count as fishing, by the fishing rate
        if sp and data[g]: bits[sp] = bits.get(sp, 0) | 1 << g
    return bits


def cells(files, twin_of):
    """[(species, habitat index, bits)] where the area page's value with these twins differs from the base's."""
    import narcio, zoneheaders
    dex = _pokedex()
    tm = dex._tm()
    if b'TMAP' not in narcio.load(files, tm.ARC_GFX)[tm.NEW_FILE]:
        return []                        # (no town_map patch in this build: no Hoenn area page to fill)
    f21 = tm.read_file21(files)
    recs, ztab = f21['records'], f21['zone_table']
    rzones = [r[0] for r in recs]
    slot_of = [rzones.index(z) for z in rzones]
    hidden = {dex._species()[s] for s in dex.HIDDEN}
    hoenn_files = set(json.load(open(os.path.join(ROOT, 'data', 'hoenn_encounters.json'))).values())
    if version.is_emerald():
        hoenn_files |= {v for k, v in json.load(open(os.path.join(ROOT, 'data', 'emerald', 'hoenn_encounters.json'))).items()
                        if not k.startswith('_')}
    headers, _ = zoneheaders.load(files)
    enc = narcio.load(files, dex.ARC_ENC)
    before, after = {}, {}
    for z, h in enumerate(headers):
        f = h['encounters']
        if f not in hoenn_files or z >= len(ztab) or ztab[z] == 0xFF: continue
        k = slot_of[ztab[z]]
        for out, fid in ((before, f), (after, twin_of.get(f, f))):
            for sp, b in file_bits(enc[fid], dex).items():
                if sp not in hidden: out[(sp, k)] = out.get((sp, k), 0) | b
    return sorted((sp, k, after.get((sp, k), 0)) for sp, k in set(before) | set(after)
                  if before.get((sp, k), 0) != after.get((sp, k), 0))


def trainer_parties(files):
    """Append the other-regions parties to a/0/9/2: [(trainer id, party file)]."""
    import narcio
    spec = importlib.util.spec_from_file_location('trainers_or', os.path.join(HERE, 'trainers.py'))
    tr_mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(tr_mod)
    srcs = version.overlay(GOR.TEAMS_OUT, '*.s')
    if not srcs: return []
    tr, party = narcio.load(files, 91), narcio.load(files, 92)
    out = []
    for s in srcs:
        tid = int(os.path.basename(s)[:4])
        rec, data = tr_mod.assemble_trainer(s)
        assert rec == tr[tid], f'postgame_encounters: {s}: its record is not trainer {tid}\'s (run gen_trainers, then ' \
                               f'gen_other_regions): {rec.hex()} != {tr[tid].hex()}'
        out.append((tid, len(party)))
        party.append(data)
    narcio.save(files, 92, party)
    return out


def apply(files):
    import narcio, zoneheaders
    DATA.clear()
    if not b2decomp.c_on():
        return 'postgame_encounters: our C is off (no post-game or other-regions tables)'
    sets = wild_sets()
    headers, _ = zoneheaders.load(files)
    used = {h['encounters'] for h in headers}
    sizes = [len(x) for x in narcio.load(os.path.join(b2decomp.BASE, 'build', 'b2_us', 'files'), 127)]
    enc = narcio.load(files, 127)
    for f, *ts in sets:
        assert f in used, f'postgame_encounters: no zone uses file {f}'
        for t in ts:
            if t == SAME: continue
            assert t not in used, f'postgame_encounters: a zone header uses twin file {t} (it would play in every state)'
            want = sizes[t] if t < len(sizes) else TABLE
            assert t < len(enc) and len(enc[t]) == want, \
                f'postgame_encounters: twin {t} is {len(enc[t]) if t < len(enc) else "missing"}, not {want} B'
    states = twins_of(sets)
    cs = [cells(files, states[k]) for k in (1, 2, 3)]
    trs = trainer_parties(files)
    DATA.update(sets=sets, cells=cs, trainers=trs)
    return (f'postgame_encounters: {len(sets)} files with twins ({sum(1 for s in sets if s[1] != SAME)} post-game, '
            f'{sum(1 for s in sets if s[2] != SAME)} other regions); area-page cells {[len(c) for c in cs]}; '
            f'{len(trs)} other-regions parties {trs}')


def apply_code(code):
    if not DATA:
        return 'postgame_encounters: nothing to install'
    import decomp_build
    slot = decomp_build.symbol('gHoennB2WildSets', code)
    if slot is None:
        raise SystemExit('postgame_encounters: the decomp has no gHoennB2WildSets (src/hoennb2/resident/postgame_enc.c): '
                         'apply decomp_changes/other_regions_decomp.patch')
    sets, cs, trs = DATA['sets'], DATA['cells'], DATA['trainers']

    def build(base):
        blob = struct.pack('<6H', flag_other(), len(sets), *[len(c) for c in cs], len(trs))
        blob += b''.join(struct.pack('<4H', *s) for s in sets)
        blob += b''.join(struct.pack('<HBB', sp, k, b) for c in cs for sp, k, b in c)
        blob += b''.join(struct.pack('<HH', t, f) for t, f in trs)
        return blob, {}
    base, end, _ = resident.install(code, build)
    assert resident.read(code, slot, 4) == bytes(4), f'gHoennB2WildSets at {slot:#x}: not NULL'
    resident.write(code, slot, struct.pack('<I', base))
    return (f'postgame_encounters: {len(sets)} sets + {sum(len(c) for c in cs)} cells + {len(trs)} parties, '
            f'{end - base} B at {base:#x}')


if __name__ == '__main__':
    s = wild_sets()
    print(version.NAME, len(s), 'files with twins;', len(pairs()), 'post-game;', s[:4])
