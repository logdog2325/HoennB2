"""The Fairy type (Gen 6 rules) and the physical/special split, both chosen once by Birch in the intro (fairy_core,
2026-10-08; user decisions in notes/DECISIONS.md; design, data tables and tests in notes/FAIRY.md; research in
notes/FAIRY_SCOPE.md). Code: b2tools/patches/fairy.c, compiled with clang and linked into ITCM after the roamers.
Runs last (after roamers): it appends to ITCM and rewrites the intro script hoenn_intro left.

Toggles (fairy.c has the readers): the options u16 at the start of the trainer-data save block, bit 11 = Fairy on,
bit 12 = classic (Gen 3) split, bit 15 = real seasons (Birch's fifth question, 2026-10-18: Black 2's seasons by the DS
clock's month; 0 = hoenn_season's summer all year, which every older save keeps). Birch asks after the player's name (ov294 intro script ASK_RIVAL_NAME, which
hoenn_intro made the last one; the rival scripts after it are dead and give it room); the new intro command 31
(INTRO_CMD_SET_MSG_LANGUAGE, unused by the US scripts) sets a bit in the new game's Config and in the save's.

Data (apply): a/0/1/6 the 22 Gen 6 retypes, a/0/2/1 Sweet Kiss / Charm / Moonlight -> Fairy and the new moves at
560+, a/0/1/8 level-up and a/1/2/4 egg moves, a/0/2/4 Pixie Plate / Fairy Gem at free item ids. Text: src/text/
overrides_fairy.json (text.py appends past a file's last line). Every number is listed in notes/FAIRY.md.

Code (apply_code), every site checked against Black 2's bytes:
  ov167  16 "no type" sentinels 17 -> 18 (SENTINELS; b2tools/fairy_check.py proves the sweep), GetTypeEffectiveness
         and GetTypeWeaknesses -> ITCM (18x18 Gen 6 chart when on, Black 2's own table when off), the classic split
         in ServerEvent_GetMoveParam and the three category reads of the damage calculation, the new moves' animation
         (donor ids), Metronome's move count, ItemEvent_AddItemCore's item table (moved to ITCM, +2 items)
  arm9   PML_MoveGetParam (type and category of every move read: UI, AI, battle), PML_PersonalFetchBW2 /
         PML_PersonalLoadBW2 (species types; the one-record cache keyed by the toggle), item icons
  ov294  intro command 31 and Birch's questions (the sixth, the Exp. Share, 2026-10-19: command 31 with an event flag
         >= 16 sets/clears FLAG_EXP_SHARE_ON; scenes/truck.inc Script_30 gives the item; notes/RESEARCH_EXPSHARE_HM.md)
  ov167  link battles (link, 2026-10-18; notes/LINK.md): the battle's server machine sends its bits 11-12 in the spare
         nibble of the pre-battle sync (func_ov167_0219ada0) and every machine battles with them (fairy.c gLinkRules)
  arm9   Season_GetRealTime / GameData_GetSeason: hoenn_season's summer lock -> Season_FromMonth / Season_Kept (summer
         unless bit 15 is set; SEASON_SITES)
Not changed, on purpose: arm9 func_0201f14c and ov055 (PWT) use 17 as "any type" in their own entry-rule data (a
Fairy rule never exists); ov055's simulated-match chart treats 17 as neutral; Hidden Power stays 1-16 (Gen 6: never
Fairy); Arceus keeps its Normal form with the Pixie Plate (no Fairy form art; Arceus isn't in Hoenn).

Test switches: HOENN_TEST_FAIRY_SELFTEST=1 adds a self-test to the ITCM code (fairy_check.py --emu runs it in a battle
and compares every chart entry, every move's type/category and every species' types in the four toggle states)."""
import os, re, sys, json, struct, subprocess, tempfile, importlib.util

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
DECOMP = os.path.join(ROOT, 'external', 'pokebw2')
VANILLA_FILES = os.path.join(DECOMP, 'build', 'b2_us', 'files')
VANILLA_CODE = os.path.join(DECOMP, 'build', 'b2_us', 'build')
sys.path.insert(0, os.path.dirname(HERE))
import narcio  # noqa: E402

LLVM = '/opt/homebrew/opt/llvm/bin'
ITCM_BASE, ARENA_ITCM_LIT, ARM9 = 0x01FF8000, 0x0207B400, 0x02004000
OV167, OV294 = 0x021998C0, 0x021A1B20       # overlay bases (decomp overlays.yaml)
ITCM_END = 0x02000000

# ---- types and the chart --------------------------------------------------------------------------------------------
TYPES = ['Normal', 'Fighting', 'Flying', 'Poison', 'Ground', 'Rock', 'Bug', 'Ghost', 'Steel', 'Fire', 'Water', 'Grass',
         'Electric', 'Psychic', 'Ice', 'Dragon', 'Dark', 'Fairy']
T = {n.upper(): i for i, n in enumerate(TYPES)}
FAIRY, NONE = 17, 18
# Gen 6 on top of Black 2's chart (notes/FAIRY_SCOPE.md 3.4): x2 = 4, x0.5 = 2, x0 = 0 (GetTypeEffectiveness codes, 3 = x1)
GEN6_FAIRY_ATTACK = {'FIGHTING': 4, 'DRAGON': 4, 'DARK': 4, 'FIRE': 2, 'POISON': 2, 'STEEL': 2}
GEN6_FAIRY_DEFEND = {'FIGHTING': 2, 'BUG': 2, 'DARK': 2, 'DRAGON': 0, 'POISON': 4, 'STEEL': 4}
GEN6_STEEL_DEFEND = {'GHOST': 3, 'DARK': 3}                 # Gen 6: no longer resisted by Steel
CODE = {0: 0, 2: 2, 4: 3, 8: 4}                              # Black 2's halves -> GetTypeEffectiveness codes

def vanilla_chart():
    d = open(os.path.join(VANILLA_CODE, 'arm9_ov167.bin'), 'rb').read()
    raw = d[0x021d7500 - OV167:0x021d7500 - OV167 + 289]
    return [[CODE[raw[a * 17 + b]] for b in range(17)] for a in range(17)]

def gen6_chart():
    v = vanilla_chart()
    c = [[3] * 18 for _ in range(18)]
    for a in range(17):
        for b in range(17): c[a][b] = v[a][b]
    for n, e in GEN6_FAIRY_ATTACK.items(): c[FAIRY][T[n]] = e
    for n, e in GEN6_FAIRY_DEFEND.items(): c[T[n]][FAIRY] = e
    for n, e in GEN6_STEEL_DEFEND.items(): c[T[n]][T['STEEL']] = e
    return c

# Gen 3 rule (classic split): Fire Water Grass Electric Ice Psychic Dragon Dark special, the rest physical; Fairy
# special (notes/FAIRY.md: its damaging moves but Play Rough are special, as its Pokemon mostly are); "no type" physical
CLASSIC_SPECIAL = {'FIRE', 'WATER', 'GRASS', 'ELECTRIC', 'ICE', 'PSYCHIC', 'DRAGON', 'DARK', 'FAIRY'}
def classic_table():
    return [2 if (i < 18 and TYPES[i].upper() in CLASSIC_SPECIAL) else 1 for i in range(19)]

# ---- species (Gen 6 types; a/0/1/6 record +6 type 1, +7 type 2) -----------------------------------------------------
RETYPES = {   # species: (Gen 6 type 1, type 2)
    35: ('FAIRY', 'FAIRY'), 36: ('FAIRY', 'FAIRY'), 173: ('FAIRY', 'FAIRY'),                 # Clefairy line
    39: ('NORMAL', 'FAIRY'), 40: ('NORMAL', 'FAIRY'), 174: ('NORMAL', 'FAIRY'),              # Jigglypuff line
    122: ('PSYCHIC', 'FAIRY'), 439: ('PSYCHIC', 'FAIRY'),                                    # Mr. Mime, Mime Jr.
    175: ('FAIRY', 'FAIRY'), 176: ('FAIRY', 'FLYING'), 468: ('FAIRY', 'FLYING'),             # Togepi line
    183: ('WATER', 'FAIRY'), 184: ('WATER', 'FAIRY'), 298: ('NORMAL', 'FAIRY'),              # Marill line
    209: ('FAIRY', 'FAIRY'), 210: ('FAIRY', 'FAIRY'),                                        # Snubbull line
    280: ('PSYCHIC', 'FAIRY'), 281: ('PSYCHIC', 'FAIRY'), 282: ('PSYCHIC', 'FAIRY'),         # Ralts line
    303: ('STEEL', 'FAIRY'),                                                                 # Mawile
    546: ('GRASS', 'FAIRY'), 547: ('GRASS', 'FAIRY'),                                        # Cottonee line
}
assert len(RETYPES) == 22

# ---- moves (a/0/2/1, 36-byte records: include/asm/move_data.inc) ----------------------------------------------------
RETYPED_MOVES = {186: 'Sweet Kiss', 204: 'Charm', 236: 'Moonlight'}       # Normal -> Fairy (status moves)
FIRST_NEW_MOVE = 560
F_CONTACT, F_PROTECT, F_MIRROR, F_SOUND, F_HEAL = 1 << 0, 1 << 3, 1 << 6, 1 << 8, 1 << 12
# id: (name, upper name, template move, changes, off-type, animation donor). Gen 6 values (XY), typed in from memory and
# listed in notes/FAIRY.md for the user to check. Templates: the Black 2 move with the same effect machinery.
NEW_MOVES = [
    (560, 'Fairy Wind', 55, dict(power=40, acc=100, pp=30), 'NORMAL', 318),           # Water Gun's plain hit; Silver Wind's animation
    (561, 'Disarming Voice', 304, dict(power=40, acc=101, pp=15), 'NORMAL', 497),     # Hyper Voice (adjacent foes, sound); Echoed Voice
    (562, 'Draining Kiss', 202, dict(power=50, acc=100, pp=10, drain=75, flags_add=F_CONTACT), 'NORMAL', 186),  # Giga Drain; Sweet Kiss
    (563, 'Dazzling Gleam', 304, dict(power=80, acc=100, pp=10, flags_del=F_SOUND), 'NORMAL', 148),   # Hyper Voice minus sound; Flash
    (564, 'Play Rough', 62, dict(power=90, acc=90, pp=10, cat=1, flags_add=F_CONTACT), 'NORMAL', 458),  # Aurora Beam (Atk -1 10%); Double Hit
    (565, 'Moonblast', 296, dict(power=95, acc=100, pp=15, chance1=30), 'NORMAL', 296),   # Mist Ball (Sp. Atk -1), chance 30; Mist Ball
]
N_NEW_MOVES = len(NEW_MOVES)

def move_record(template, ch):
    r = bytearray(template)
    r[0] = FAIRY
    if 'cat' in ch: r[2] = ch['cat']
    r[3], r[4], r[5] = ch['power'], ch['acc'], ch['pp']
    if 'drain' in ch: r[0x12] = ch['drain']
    if 'chance1' in ch: r[0x15 + 6] = ch['chance1']
    flags, = struct.unpack_from('<I', r, 0x20)
    flags = (flags | ch.get('flags_add', 0)) & ~ch.get('flags_del', 0)
    struct.pack_into('<I', r, 0x20, flags)
    return bytes(r)

# ---- learnsets (Gen 6 levels, typed in from memory: notes/FAIRY.md lists them with how sure each one is) -------------
LEVEL_UP = {    # species: [(level, move)]; Hoenn species only (Sapphire's dex and wild/trainer Pokemon)
    280: [(19, 562)], 281: [(19, 562)], 282: [(19, 562), (1, 565)],     # Ralts line: Draining Kiss; Gardevoir Moonblast
    183: [(47, 564)], 184: [(55, 564)],                                  # Marill, Azumarill: Play Rough
    39: [(11, 561)], 40: [(1, 564)],                                     # Jigglypuff Disarming Voice; Wigglytuff Play Rough
    303: [(1, 564), (5, 560)],                                           # Mawile: Play Rough, Fairy Wind
    333: [(11, 561), (46, 565)], 334: [(11, 561), (52, 565)],            # Swablu, Altaria (ORAS): Disarming Voice, Moonblast
    370: [(9, 562)],                                                     # Luvdisc: Draining Kiss
}
EGG_MOVES = {280: [561], 359: [564]}       # Ralts: Disarming Voice; Absol: Play Rough

# ---- items (free ids 113/114: "???", zero data, "?" icon; notes/FAIRY_SCOPE.md 3.3) ----------------------------------
ITEM_PIXIE_PLATE, ITEM_FAIRY_GEM = 113, 114
ITEM_TEMPLATE = {ITEM_PIXIE_PLATE: 307, ITEM_FAIRY_GEM: 557}     # Mind Plate, Psychic Gem (price, Fling, pocket ...)
HOLD_EFFECT_BY_ID = 147     # Black 2's Gen 5 items (gems, Eviolite ...): the effect comes from the item id table
# icons {char, palette} into a/0/2/5: the plate and gem graphics with the Mind Plate / Psychic Gem pinks
ITEM_ICONS = {ITEM_PIXIE_PLATE: (619, 629), ITEM_FAIRY_GEM: (934, 944)}
ITEM_ICON_TABLE = 0x02090d50
# Where they are sold (with the toggle on only): Lilycove Dept. Store 3F, the right clerk (shop id 15: Sapphire's X items
# + trade_evos' evolution items); its list file 21 + the two items go to the empty list file 79 of a/2/8/2 (count byte
# 79 of a/2/8/3 file 0), and Fairy_ShopShim reads that file instead while Fairy is on
SHOP_ID, SHOP_FILE = 15, 79
OR_SHOP_FILE, OR_FAIRY_FILE = 78, 77    # the same clerk with Birch's "other regions" answer: shop 72 (trade_evos.py,
                                        # data/trade_evos.json "other_regions") and its Fairy twin (notes/OTHER_REGIONS_PLAN.md)
OV036, SHOP_LIST_READ = 0x0217F600, 0x021ac77c
ITEM_EVENTS, ITEM_EVENTS_COUNT = 0x021d8f28, 172

# ---- code sites -----------------------------------------------------------------------------------------------------
# The "no type" value 17 in ov167, as a Thumb `mov/cmp rX, #17` (the immediate is the low byte). fairy_check.py lists
# every #0x11 in ov167 and shows that each one is here or not a type.
SENTINELS = {
    0x021a5a52: 'ServerEvent_CalcDamage: no STAB for a typeless move (cmp r2)',
    0x021aa066: 'ServerEvent_GetMoveParam: a typeless move (var 0x4b) gets type 17 (mov r0)',
    0x021aa966: 'func_ov167_021aa954 (move effectiveness): typeless -> neutral (cmp r0)',
    0x021ba6a8: 'BattleMon_Create: last-hit move type = none (mov r2)',
    0x021bab8e: 'ClearUsedMoveFlag: last-hit move type = none (mov r2)',
    0x021bc522: 'TransformSet: last-hit move type = none (mov r1)',
    0x021bafc4: 'splitTypeCore (Roost): Flying type 1 -> none (mov r1)',
    0x021bafd6: 'splitTypeCore (Roost): Flying type 2 -> none (mov r0)',
    0x021bafe2: 'splitTypeCore: type 1 none? (cmp r1)',
    0x021bafe6: 'splitTypeCore: both none -> Normal (cmp r0)',
    0x021baff4: 'splitTypeCore: type 2 none -> type 1 (cmp r0)',
    0x021bb01a: 'DoesMonHaveType: asking for "none" -> FALSE (cmp r4)',
    0x021bf822: 'HandlerColorChange: typeless move -> no change (cmp r6)',
    0x021c9e30: 'HandlerConversion2: no last-hit move type -> fail (cmp r4)',
}
REPLACED = {   # whole functions now in ITCM (their 17s go with them)
    0x021bd160: ('GetTypeEffectiveness', 'Fairy_TypeEff', 0x50),
    0x021bd2b0: ('GetTypeWeaknesses', 'Fairy_TypeWeaknesses', 0x38),
}
REPLACED_ARM9 = {
    0x02020234: ('PML_PersonalFetchBW2', 'Fairy_PersonalFetch', 0x2c),
    0x0201eee0: ('PML_PersonalLoadBW2', 'Fairy_PersonalLoad', 0x28),
}
CALLS = [   # (module, site, old target, new symbol, what)
    ('arm9', 0x020212fe, 0x0202130c, 'Fairy_MoveParamShim', 'PML_MoveGetParam: type / category hook'),
    ('ov167', 0x021aa06c, 0x021bcd54, 'Split_MoveParamEndShim', 'ServerEvent_GetMoveParam: category from the final type'),
    ('ov167', 0x021a5928, 0x02021740, 'Split_CatShimR4', 'ServerEvent_CalcDamage: category (burn halving, event var)'),
    ('ov167', 0x021aae98, 0x02021740, 'Split_CatShimR5', 'ServerEvent_GetAttackPower: Attack or Sp. Atk'),
    ('ov167', 0x021aaf9a, 0x02021740, 'Split_CatShimR6', 'ServerEvent_GetTargetDefenses: Defense or Sp. Def'),
    ('ov167', 0x021cfc9c, 0x021d3094, 'Fairy_AnimShim', 'func_ov167_021cfc60: new moves play a donor animation'),
    ('ov036', 0x021ac77c, 0x0204a934, 'Fairy_ShopShim', 'ShopUI_LoadPokeMartItems: the Fairy items\' list while Fairy is on'),
    # link battles: one rule set for both machines (fairy.c "Link battles"; link, 2026-10-18, notes/LINK.md)
    ('ov167', 0x0219aeac, 0x021b9bb8, 'Link_SyncSend', 'func_ov167_0219ada0: the server sends the sync (+ its rules)'),
    ('ov167', 0x0219aeba, 0x021b9c0c, 'Link_SyncRecv', 'func_ov167_0219ada0: every machine receives it (the rules)'),
    ('ov167', 0x02199920, 0x021ce10c, 'Link_BattleInit', 'battle proc init: no link rules'),
    ('ov167', 0x02199ea8, 0x021ce138, 'Link_BattleExit', 'battle proc end: no link rules'),
]

def _bl(src, dst):
    off = dst - (src + 4)
    assert -(1 << 22) <= off < (1 << 22) and not off & 1, hex(off)
    return struct.pack('<HH', 0xF000 | (off >> 12) & 0x7FF, 0xF800 | (off >> 1) & 0x7FF)

def _long_jump(addr, target):
    """ldr r2|r3, [pc, #0]; bx; .word target|1 at a 4-aligned function start (r2 for 2-argument functions, r3 for
    3-argument ones: both are free at the entry of a function with fewer arguments)"""
    assert addr % 4 == 0
    return struct.pack('<HHI', 0x4B00, 0x4718, target | 1)       # ldr r3, [pc, #0]; bx r3

def _roamers():
    spec = importlib.util.spec_from_file_location('roamers_link', os.path.join(HERE, 'roamers.py'))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

# ---- data (apply) ---------------------------------------------------------------------------------------------------
def _vanilla(arc):
    return narcio.load(VANILLA_FILES, arc)

def old_types():
    pers = _vanilla(16)
    return {s: (pers[s][6], pers[s][7]) for s in RETYPES}

# Archives this patch grows get a fixed size of their own (vanilla + reserve, as build_rom.py's RESERVE does), so later
# edits of the Fairy data keep the ROM layout and its savestates
FAIRY_RESERVE = {21: 4 << 10, 18: 4 << 10, 124: 2 << 10}     # a/0/2/1 moves, a/0/1/8 level-up, a/1/2/4 egg moves

def _pad(files, arc, reserve):
    from b2files import arc_path
    orig = os.path.getsize(arc_path(VANILLA_FILES, arc))
    target = (orig + reserve + 0x1FF) & ~0x1FF
    path = arc_path(files, arc)
    data = bytearray(open(path, 'rb').read())
    assert len(data) <= target, f'a/{arc:03d}: {len(data)} B is over its fixed size {target}: raise FAIRY_RESERVE[{arc}]'
    hdr = struct.unpack_from('<H', data, 0xC)[0]
    off = hdr
    for _ in range(2): off += struct.unpack_from('<I', data, off + 4)[0]     # BTAF, BTNF
    assert data[off:off + 4] == b'GMIF'
    extra = target - len(data)
    struct.pack_into('<I', data, off + 4, struct.unpack_from('<I', data, off + 4)[0] + extra)
    struct.pack_into('<I', data, 8, target)
    data += bytes(extra)
    if os.path.islink(path): os.unlink(path)
    open(path + '.tmp', 'wb').write(data); os.replace(path + '.tmp', path)
    return target - orig

def apply(files):
    out = []
    # species
    pers = narcio.load(files, 16)
    for s, (t1, t2) in RETYPES.items():
        r = bytearray(pers[s])
        r[6], r[7] = T[t1], T[t2]
        pers[s] = bytes(r)
    narcio.save(files, 16, pers)
    out.append(f'{len(RETYPES)} species retyped')
    # moves
    moves = narcio.load(files, 21)
    assert len(moves) == FIRST_NEW_MOVE, f'a/0/2/1 has {len(moves)} moves (expected 560: rerun on a clean tree)'
    for m in RETYPED_MOVES:
        r = bytearray(moves[m]); assert r[0] == T['NORMAL'], m
        r[0] = FAIRY; moves[m] = bytes(r)
    for mid, name, tmpl, ch, _, _ in NEW_MOVES:
        assert len(moves) == mid
        moves.append(move_record(moves[tmpl], ch))
    narcio.save(files, 21, moves)
    out.append(f'moves: 3 retyped, {N_NEW_MOVES} new at {FIRST_NEW_MOVE}-{FIRST_NEW_MOVE + N_NEW_MOVES - 1}')
    # level-up moves: (u16 move, u16 level) pairs, 0xFFFF 0xFFFF at the end (include/asm/levelup_moves.inc)
    lu = narcio.load(files, 18)
    n = 0
    for s, adds in LEVEL_UP.items():
        pairs = [struct.unpack_from('<HH', lu[s], 4 * i) for i in range(len(lu[s]) // 4)]
        end = pairs.index((0xFFFF, 0xFFFF))
        body = pairs[:end]
        for lvl, mv in adds:
            if any(m == mv for m, _ in body): continue
            k = next((i for i, (m, l) in enumerate(body) if l > lvl), len(body))
            body.insert(k, (mv, lvl)); n += 1
        data = b''.join(struct.pack('<HH', m, l) for m, l in body) + struct.pack('<HH', 0xFFFF, 0xFFFF)
        lu[s] = data + bytes((-len(data)) % 4)
    narcio.save(files, 18, lu)
    out.append(f'{n} level-up moves')
    # egg moves: u16 count, u16 moves[] (a/1/2/4, one file per species)
    eggs = narcio.load(files, 124)
    n = 0
    for s, adds in EGG_MOVES.items():
        e = eggs[s]
        cnt = struct.unpack_from('<H', e, 0)[0] if len(e) >= 2 else 0
        mv = list(struct.unpack_from(f'<{cnt}H', e, 2)) if cnt else []
        for m in adds:
            if m not in mv: mv.append(m); n += 1
        eggs[s] = struct.pack(f'<H{len(mv)}H', len(mv), *mv)
    narcio.save(files, 124, eggs)
    out.append(f'{n} egg moves')
    # items
    items = narcio.load(files, 24)
    for it, tmpl in ITEM_TEMPLATE.items():
        assert not any(items[it]), f'item {it} is not free'
        r = bytearray(items[tmpl])
        r[2] = HOLD_EFFECT_BY_ID
        items[it] = bytes(r)
    narcio.save(files, 24, items)
    out.append(f'items Pixie Plate {ITEM_PIXIE_PLATE}, Fairy Gem {ITEM_FAIRY_GEM}')
    # the shop list sold with the toggle on (run after shops and trade_evos: it copies their list)
    lists, counts = narcio.load(files, 282), narcio.load(files, 283)
    base = lists[SHOP_ID + 6]
    n = counts[0][SHOP_ID + 6]
    assert len(base) == 2 * n and not lists[SHOP_FILE] and counts[0][SHOP_FILE] == 0, 'shop list files changed'
    lists[SHOP_FILE] = base + struct.pack('<HH', ITEM_PIXIE_PLATE, ITEM_FAIRY_GEM)
    c = bytearray(counts[0]); c[SHOP_FILE] = n + 2; counts[0] = bytes(c)
    narcio.save(files, 282, lists); narcio.save(files, 283, counts)
    out.append(f'shop {SHOP_ID} with Fairy on: list file {SHOP_FILE} ({n} + 2 items)')
    if lists[OR_SHOP_FILE]:            # (trade_evos.py's other-regions list: its Fairy twin, read by Fairy_ShopFile)
        m = counts[0][OR_SHOP_FILE]
        assert len(lists[OR_SHOP_FILE]) == 2 * m and not lists[OR_FAIRY_FILE] and counts[0][OR_FAIRY_FILE] == 0, \
            'shop list files changed'
        lists[OR_FAIRY_FILE] = lists[OR_SHOP_FILE] + struct.pack('<HH', ITEM_PIXIE_PLATE, ITEM_FAIRY_GEM)
        c = bytearray(counts[0]); c[OR_FAIRY_FILE] = m + 2; counts[0] = bytes(c)
        narcio.save(files, 282, lists); narcio.save(files, 283, counts)
        out.append(f'its other-regions list {OR_SHOP_FILE} with Fairy on: list file {OR_FAIRY_FILE} ({m} + 2 items)')
    grown = {arc: _pad(files, arc, r) for arc, r in FAIRY_RESERVE.items()}
    out.append('fixed sizes ' + ', '.join(f'a/{a // 100}/{a // 10 % 10}/{a % 10} +{g} B' for a, g in grown.items()))
    return 'fairy: ' + ', '.join(out)

# ---- code (apply_code) ----------------------------------------------------------------------------------------------
def _megas():
    spec = importlib.util.spec_from_file_location('megas_fairy', os.path.join(HERE, 'megas.py'))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

def retype_rows():
    """[(personal record id, Black 2's type 1, type 2)] read with Fairy off: the 22 species, then (with Megas,
    megas.enabled()) the Mega records with Fairy in their types (Mega Gardevoir, Mawile, Altaria, Audino: their pre-Gen 6
    types, notes/MEGA_EVOLUTION_RESEARCH.md section 12; Fairy_PersonalFetch keys by record id, so forms work too)"""
    ot = old_types()
    rows = [(s,) + ot[s] for s in RETYPES]
    m = _megas()
    if m.enabled():
        pers = _vanilla(16)
        rows += m.fairy_retypes({sp: (pers[sp][6], pers[sp][7]) for sp in range(len(pers))})
    return rows

def data_header():
    c6 = gen6_chart()
    rows = retype_rows()
    L = ['/* generated by b2tools/patches/fairy.py */',
         f'#define FIRST_NEW_MOVE {FIRST_NEW_MOVE}', f'#define N_NEW_MOVES {N_NEW_MOVES}',
         f'#define N_RETYPES {len(rows)}',
         'static const u8 kChart6[18 * 18] = {' + ', '.join(str(c6[a][b]) for a in range(18) for b in range(18)) + '};',
         'static const u8 kClassic[19] = {' + ', '.join(map(str, classic_table())) + '};',
         'static const u16 kRetypeId[N_RETYPES] = {' + ', '.join(str(r[0]) for r in rows) + '};',
         'static const u8 kRetypeOld[N_RETYPES][2] = {' + ', '.join('{%d, %d}' % r[1:] for r in rows) + '};',
         'static const u8 kNewMoveFallback[N_NEW_MOVES] = {' + ', '.join(str(T[m[4]]) for m in NEW_MOVES) + '};',
         '__attribute__((used)) const u16 kAnimDonor[N_NEW_MOVES] = {' + ', '.join(str(m[5]) for m in NEW_MOVES) + '};',
         f'#define SHOP_ID {SHOP_ID}', f'#define SHOP_FILE {SHOP_FILE}',
         f'#define OR_SHOP_FILE {OR_SHOP_FILE}', f'#define OR_FAIRY_FILE {OR_FAIRY_FILE}'] + snow_tables()
    return '\n'.join(L) + '\n'

SNOW_WEATHER = 5            # Black 2's snowfall on Route 6/7, Driftveil, Mistralton (white flakes; Hail in battles)
SNOW_DAYS = {4: (1, 2, 3, 4, 9, 10, 13, 19, 20), 8: (1, 2, 8, 9, 10, 18, 19), 12: (1, 2, 3, 8, 9, 18)}
                            # Black 2's calendar (a/0/9/6): weather 5 on Route 6 (zone 331), Route 7 (337), Driftveil
                            # (96) and Mistralton (107) in the three winter months, the same days on all four

def snow_zones():
    """Hoenn's outdoor zones that get Black 2's winter snowfall (Season_Snow): every zone of the built world
    (world.json 'zones', the warp-only maps too) whose maps terrain/seasons.py does not exclude (the ash, the volcano,
    the hot springs, the tropical islands and the sea routes); the desert's and the ash's own zones are not listed."""
    sys.path.insert(0, os.path.join(HERE, '..'))
    import version
    from terrain import seasons
    w = json.load(open(os.path.join(version.world_dir(), 'world.json')))
    return sorted(int(z) for z, v in w['zones'].items() if v.get('maps') and not set(v['maps']) & seasons.EXCLUDE)

def snow_tables():
    sys.path.insert(0, os.path.join(HERE, '..'))
    import version
    zs = snow_zones()
    bits = bytearray(616 // 8)
    for z in zs:
        assert z < 8 * len(bits), z
        bits[z >> 3] |= 1 << (z & 7)
    days = [sum(1 << (d - 1) for d in SNOW_DAYS[m]) for m in (4, 8, 12)]
    return [f'/* snowy zones: {zs} */', 'static const u8 kSnowZones[' + str(len(bits)) + '] = {' + ', '.join(map(str, bits)) + '};',
            'static const u32 kSnowDays[3] = {' + ', '.join(f'{d:#x}u' for d in days) + '};',
            f'#define SNOW_WEATHER {SNOW_WEATHER}',
            # (Emerald: emerald_postgame puts its abnormal weather where GetBirthdayZoneWeather was and answers no
            # birthday weather; Sapphire/Ruby: Black 2's, after the snow)
            f'#define SNOW_CHAIN {0 if version.is_emerald() else BIRTHDAY_WEATHER | 1:#x}']

def items_header(ov167):
    rows = []
    for i in range(ITEM_EVENTS_COUNT):
        it, fn = struct.unpack_from('<II', ov167, ITEM_EVENTS - OV167 + 8 * i)
        if i == ITEM_EVENTS_COUNT - 1:
            assert (it, fn) == (0, 0), 'the last item-event slot is no longer free'
            continue
        rows.append(f'{{{it}, (void *){fn:#x}}}')
    rows += [f'{{{ITEM_PIXIE_PLATE}, (void *)EventAddPixiePlate}}', f'{{{ITEM_FAIRY_GEM}, (void *)EventAddFairyGem}}']
    return ('/* generated by b2tools/patches/fairy.py: ov167 data_ov167_021d8f28 + the new items */\n'
            f'#define N_ITEM_EVENTS {len(rows)}\n'
            'typedef struct { u32 item; void *eventAdd; } ItemEvent;\n'
            '__attribute__((used)) const ItemEvent kItemEvents[N_ITEM_EVENTS] = {\n    ' + ',\n    '.join(rows) + '\n};\n')

SELFTEST_STATES = 4

def selftest_header(st_addr):
    return f'''/* test builds only (HOENN_TEST_FAIRY_SELFTEST=1): fairy_check.py --emu writes 'FAIR' at ST_ADDR in a battle;
 * the next type lookup fills the buffer from the real entry points and writes 'DONE' */
#define ST_ADDR {st_addr:#x}
#define GetTypeEffectiveness_   FN(u32 (*)(u32, u32), 0x021bd160)
#define GetTypeWeaknesses_      FN(u32 (*)(u32, u8 *), 0x021bd2b0)
#define PML_MoveGetParam_       FN(u32 (*)(u32, u32), 0x02021280)
#define PML_PersonalGetParamSingle_ FN(u32 (*)(u32, u32, u32), 0x0201ef1c)
static void SelfTest_Hook(void) {{
    volatile u32 *hdr = (volatile u32 *)ST_ADDR;
    u8 *out = (u8 *)(ST_ADDR + 16), w[24];
    u16 *save;
    u16 keep;
    u32 s, a, d, i, n;
    if (hdr[0] != 0x52494146 || !g_SaveControlWork) return;      /* 'FAIR' */
    hdr[0] = 0;
    save = (u16 *)SaveControl_GetBlockPtr(g_SaveControlWork, 27);
    keep = *save;
    for (s = 0; s < {SELFTEST_STATES}; s++) {{
        *save = (keep & ~(CFG_FAIRY | CFG_CLASSIC)) | ((s & 1) ? CFG_FAIRY : 0) | ((s & 2) ? CFG_CLASSIC : 0);
        for (a = 0; a < 19; a++) for (d = 0; d < 19; d++) *out++ = (u8)GetTypeEffectiveness_(a, d);
        for (a = 0; a < 19; a++) {{
            for (i = 0; i < 24; i++) w[i] = 0xff;
            n = GetTypeWeaknesses_(a, w);
            *out++ = (u8)n;
            for (i = 0; i < 18; i++) *out++ = w[i];
        }}
        for (i = 0; i < {FIRST_NEW_MOVE + N_NEW_MOVES}; i++) {{
            *out++ = (u8)PML_MoveGetParam_(i, 0);
            *out++ = (u8)PML_MoveGetParam_(i, 2);
        }}
        for (i = 0; i < 650; i++) {{
            *out++ = (u8)PML_PersonalGetParamSingle_(i, 0, 6);
            *out++ = (u8)PML_PersonalGetParamSingle_(i, 0, 7);
        }}
    }}
    *save = keep;
    hdr[1] = (u32)(out - (u8 *)(ST_ADDR + 16));
    hdr[0] = 0x454e4f44;                                         /* 'DONE' */
}}
'''

def selftest_size():
    return 16 + SELFTEST_STATES * (19 * 19 + 19 * 19 + 2 * (FIRST_NEW_MOVE + N_NEW_MOVES) + 2 * 650)

def build(base, workdir, ov167, selftest_at=None):
    with open(os.path.join(workdir, 'fairy_data.h'), 'w') as f: f.write(data_header())
    with open(os.path.join(workdir, 'fairy_items.h'), 'w') as f: f.write(items_header(ov167))
    defs = []
    if selftest_at is not None:
        with open(os.path.join(workdir, 'fairy_selftest.h'), 'w') as f: f.write(selftest_header(selftest_at))
        defs.append('-DFAIRY_SELFTEST')
    obj = os.path.join(workdir, 'fairy.o')
    subprocess.run([f'{LLVM}/clang', '--target=thumbv5te-none-eabi', '-mthumb', '-march=armv5te', '-Os', '-ffreestanding',
                    '-fno-builtin', '-fno-jump-tables', '-fno-pic', '-fno-unwind-tables', '-fno-asynchronous-unwind-tables',
                    '-fno-exceptions', '-fno-common', '-mno-unaligned-access', '-Wall', '-Werror', *defs,
                    '-I', workdir, '-c', os.path.join(HERE, 'fairy.c'), '-o', obj], check=True)
    und = subprocess.run([f'{LLVM}/llvm-nm', '--undefined-only', obj], capture_output=True, text=True, check=True).stdout.split()
    assert not und, f'fairy.c needs {und}: call Black 2 functions by address only'
    return _roamers().link(obj, base)

INTRO_CMD = dict(GOTO=1, YES_NO=3, SET_RESULT=6, WAIT=7, FADE=8, TALK=30, SET_CONFIG_BIT=31, SAVE_PAUSE=41, END=52)
INTRO_SCRIPTS, INTRO_COMMANDS = 0x021a4c9c, 0x021a4bbc          # sScripts[14], sCommands[53]
ASK_RIVAL_NAME, FAREWELL = 0x021a426c, 0x021a435c                # script 9 (the last one hoenn_intro runs), 12 (dead)
RIVAL_NAMED, RIVAL_NAMED_SCRIPT = 0x021a47c4, 10                 # script 10 (dead: hoenn_intro has no rival naming), 14 entries
RENAME_RIVAL_SCRIPT = 11                                         # script 11 (dead too), 4 entries: the end of the seventh question's layout
MSG_YES, MSG_NO, MSG_FAIRY_Q, MSG_SPLIT_Q = 19, 20, 26, 27       # text 0054 (src/text/overrides_fairy.json)
MSG_MUSIC_Q, MSG_HOENN, MSG_UNOVA = 28, 29, 30                   # the music question and its two answers (music_check)
MSG_SPRITES_Q, MSG_CLASSIC, MSG_NEW = 31, 32, 33                 # the sprite style question and its answers (sprite_switch)
MSG_SEASONS_Q = 34                                               # the seasons question (Black 2's unused line 34)
MSG_EXPSHARE_Q = 35                                              # the Exp. Share question (Black 2's unused line 35)
MSG_FOLLOWER_Q = 36                                              # the following Pokémon's question (src/text/overrides_followers.json)
MSG_OTHER_Q = 37                                                 # Pokémon from other regions (src/text/overrides_other_regions.json)
MSG_MEGA_Q = 38                                                  # Mega Evolution (src/text/megas/overrides_megas.json; megas.py)
CFG_FAIRY_BIT, CFG_CLASSIC_BIT, CFG_MUSIC_BIT, CFG_SPRITES_BIT, CFG_SEASONS_BIT = 11, 12, 13, 14, 15

def exp_share_flag():
    """FLAG_EXP_SHARE_ON (src/include/hoenn.h): the sixth question's YES sets it through Intro_SetConfigBit (any
    argument >= 16 is an event flag) and the truck's new-game script gives the Exp. Share when it is set."""
    m = re.search(r'#define\s+FLAG_EXP_SHARE_ON\s+(\d+)', open(os.path.join(ROOT, 'src', 'include', 'hoenn.h')).read())
    assert m and int(m.group(1)) >= 16, 'FLAG_EXP_SHARE_ON missing from src/include/hoenn.h'
    return int(m.group(1))

def _hoenn_season():
    spec = importlib.util.spec_from_file_location('hoenn_season_sites', os.path.join(HERE, 'hoenn_season.py'))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

def season_sites():
    """[(arm9 address, Black 2's bytes, hoenn_season's summer lock, fairy symbol, how)]: the two season readers.
    Season_GetRealTime keeps its "ldr r0, [sp, #4]" (the month) and calls Season_FromMonth where it computed
    (month - 1) & 3 (bl + nop: 8 bytes); GameData_GetSeason (8 bytes, 4-aligned) becomes a long jump to Season_Kept."""
    hs = _hoenn_season()
    return [(ARM9 + hs.AT, hs.OLD, hs.NEW, 'Season_FromMonth', 'call'),
            (ARM9 + hs.AT_GET, hs.OLD_GET, hs.NEW_GET, 'Season_Kept', 'jump')]

SNOW_CALL = 0x02032EEA                 # GetWeatherAll's bl GetBirthdayZoneWeather (gsys, gamedata, zone) -> Season_Snow
BIRTHDAY_WEATHER = 0x02033084          # GetBirthdayZoneWeather (Sapphire/Ruby: Season_Snow chains to it)

def follower_flag(code):
    """FLAG_POKE_FOLLOWER when this build has the followers' C (b2tools/patches/followers.py, notes/FOLLOWERS.md): Birch
    then asks a seventh question; else None, the six questions as before."""
    sys.path.insert(0, os.path.dirname(HERE))
    import b2decomp, decomp_build
    if not b2decomp.c_on() or decomp_build.symbol('gFollowerConfig', code) is None:
        return None
    m = re.search(r'#define\s+FLAG_POKE_FOLLOWER\s+(\d+)', open(os.path.join(ROOT, 'src', 'include', 'hoenn.h')).read())
    assert m and int(m.group(1)) >= 16, 'FLAG_POKE_FOLLOWER missing from src/include/hoenn.h'
    return int(m.group(1))

def other_regions_flag(code):
    """FLAG_OTHER_REGIONS when this build has the other-regions C (the decomp's gHoennB2WildSets, decomp_changes/
    other_regions_decomp.patch; notes/OTHER_REGIONS_PLAN.md) and the follower's seventh question: Birch then asks an
    eighth; else None."""
    sys.path.insert(0, os.path.dirname(HERE))
    import b2decomp, decomp_build
    if not b2decomp.c_on() or follower_flag(code) is None or decomp_build.symbol('gHoennB2WildSets', code) is None:
        return None
    m = re.search(r'#define\s+FLAG_OTHER_REGIONS\s+(\d+)', open(os.path.join(ROOT, 'src', 'include', 'hoenn.h')).read())
    assert m and int(m.group(1)) >= 16, 'FLAG_OTHER_REGIONS missing from src/include/hoenn.h'
    return int(m.group(1))

def mega_flag(code):
    """FLAG_MEGA_EVOLUTION when this build has Megas (megas.enabled(): our C on, not HOENN_MEGAS=0) and the eighth
    question: Birch then asks a ninth (notes/MEGA_EVOLUTION_RESEARCH.md section 12); else None."""
    if other_regions_flag(code) is None: return None
    m = _megas()
    return m.flag() if m.enabled() else None

def intro_script(ov294, follower=None, other=None, mega=None):
    """Script 9 (after the name is confirmed): Birch's six questions (Fairy, split, music, sprite style, seasons, the
    Exp. Share) between his "You're X who's moving to my hometown" and "All right, are you ready?". Script 9 asks the
    first four and runs on into the dead FAREWELL script's room (they are contiguous: 19 of its 21 entries); then it
    jumps (INTRO_CMD_GOTO) to script 10, the dead RIVAL_NAMED (its own 14 entries, all used now), which asks the fifth
    and sixth and ends as hoenn_intro's script did. Returns [(file offset, bytes)] for the two places.
    With `follower` (the flag), a seventh question: the following Pokémon's, YES/NO, the cursor on YES, B = NO, YES sets
    the flag. That needs one place more: script 9 also shows the fifth question's text before its jump (the interpreter
    jumps at once, and YES_NO only reads the entries after it), script 10 goes on to the seventh and "You're ready" text,
    and script 11, the dead RENAME_RIVAL (its own 4 entries), ends it. Returns three places.
    With `other` too (FLAG_OTHER_REGIONS; notes/OTHER_REGIONS_PLAN.md), an eighth question: Pokémon from other regions,
    YES/NO, the cursor on YES, B = NO. Script 10 ends with its text and jumps to script 11, which is no longer
    RENAME_RIVAL's 4 entries but a list in the resident pool (sScripts[11] points there; apply_code installs it): the
    eighth's YES/NO and "You're ready". Returns the two ov294 places and (None, that list).
    With `mega` too (FLAG_MEGA_EVOLUTION; megas.py), a ninth question in that list: Mega Evolution, YES/NO, the cursor
    on YES, B = NO (NO, and every older save: no Megas), before "You're ready"."""
    def entry(off):
        return bytes(ov294[off:off + 24])
    def e(cmd, *args, run=0):
        a = list(args) + [0] * (4 - len(args))
        return struct.pack('<I4iI', INTRO_CMD[cmd], *a, run)
    o = ASK_RIVAL_NAME - OV294
    old = [entry(o + 24 * i) for i in range(10)]
    cmds = [struct.unpack_from('<I', x)[0] for x in old]
    # hoenn_intro's script: SET_RESULT, TALK 21, TALK 22, NOP, NOP, TALK 23, TALK 24, SAVE_PAUSE, FADE, END
    assert cmds == [6, 30, 30, 51, 51, 30, 30, 41, 8, 52], f'ASK_RIVAL_NAME is not hoenn_intro\'s: {cmds} (run after hoenn_intro)'
    assert struct.unpack_from('<i', old[1], 4)[0] == 21 and struct.unpack_from('<i', old[2], 4)[0] == 22
    first = [old[0], old[1],
             e('TALK', MSG_FAIRY_Q, 0, 1), e('YES_NO', MSG_YES, MSG_NO, 1),
             e('SET_CONFIG_BIT', CFG_FAIRY_BIT, 1), e('SET_CONFIG_BIT', CFG_FAIRY_BIT, 0),
             e('TALK', MSG_SPLIT_Q, 0, 1), e('YES_NO', MSG_YES, MSG_NO, 1),
             e('SET_CONFIG_BIT', CFG_CLASSIC_BIT, 0), e('SET_CONFIG_BIT', CFG_CLASSIC_BIT, 1),
             # the third question is music_check's (notes/MUSIC.md, patch hoenn_music): bit 13 = Hoenn music
             e('TALK', MSG_MUSIC_Q, 0, 1), e('YES_NO', MSG_HOENN, MSG_UNOVA, 1),
             e('SET_CONFIG_BIT', CFG_MUSIC_BIT, 1), e('SET_CONFIG_BIT', CFG_MUSIC_BIT, 0),
             # the fourth is sprite_switch's (patch sprite_switch): bit 14 = the NEW (Gen 5) sprites; CLASSIC is the
             # cursor's first answer (mashing A, and every older save, keep the classic set)
             e('TALK', MSG_SPRITES_Q, 0, 1), e('YES_NO', MSG_CLASSIC, MSG_NEW, 1),
             e('SET_CONFIG_BIT', CFG_SPRITES_BIT, 0), e('SET_CONFIG_BIT', CFG_SPRITES_BIT, 1)]
    seasons_talk = e('TALK', MSG_SEASONS_Q, 0, 1)
    first += [seasons_talk] if follower is not None else []
    first += [e('GOTO', RIVAL_NAMED_SCRIPT)]
    flag = exp_share_flag()
    # the fifth (2026-10-18): bit 15 = Black 2's real seasons (YES), summer all year (NO, as every older save)
    second = ([] if follower is not None else [seasons_talk]) + [
              e('YES_NO', MSG_YES, MSG_NO, 1),
              e('SET_CONFIG_BIT', CFG_SEASONS_BIT, 1), e('SET_CONFIG_BIT', CFG_SEASONS_BIT, 0),
              # the sixth (2026-10-19): YES sets FLAG_EXP_SHARE_ON (an event flag, not an options bit: bits 11-15 are
              # all taken); the truck's new-game script (scenes/truck.inc Script_30) then gives the Exp. Share, so it
              # starts in Key Items switched on. NO = today's game (Mr. Stone gives it), as every older save.
              e('TALK', MSG_EXPSHARE_Q, 0, 1), e('YES_NO', MSG_YES, MSG_NO, 1),
              e('SET_CONFIG_BIT', flag, 1), e('SET_CONFIG_BIT', flag, 0)]
    end = [old[2], old[5], old[6], old[7], old[8], old[9]]
    third = None
    if follower is None:
        second += end
    elif other is None:
        # the seventh (2026-11-01): YES sets FLAG_POKE_FOLLOWER: the first Pokémon walks behind the player (followers.py)
        second += [e('TALK', MSG_FOLLOWER_Q, 0, 1), e('YES_NO', MSG_YES, MSG_NO, 1),
                   e('SET_CONFIG_BIT', follower, 1), e('SET_CONFIG_BIT', follower, 0),
                   end[0], end[1], e('GOTO', RENAME_RIVAL_SCRIPT)]
        third = end[2:]
    else:
        # the eighth (2026-11-22): YES sets FLAG_OTHER_REGIONS: Gen 4 / Gen 5 Pokémon in Hoenn's wild tables and the
        # leaders' other-regions parties (postgame_encounters.py, the decomp's postgame_enc.c). Its text closes script
        # 10; script 11 (in the resident pool) has its YES/NO, then "You're ready" as before
        second += [e('TALK', MSG_FOLLOWER_Q, 0, 1), e('YES_NO', MSG_YES, MSG_NO, 1),
                   e('SET_CONFIG_BIT', follower, 1), e('SET_CONFIG_BIT', follower, 0),
                   e('TALK', MSG_OTHER_Q, 0, 1), e('GOTO', RENAME_RIVAL_SCRIPT)]
        pool = [e('YES_NO', MSG_YES, MSG_NO, 1), e('SET_CONFIG_BIT', other, 1), e('SET_CONFIG_BIT', other, 0)]
        if mega is not None:
            # the ninth (2026-12-03): YES sets FLAG_MEGA_EVOLUTION (megas.py: the Key Stone on Route 120, trainers'
            # Megas, the stones); NO = the game as before
            pool += [e('TALK', MSG_MEGA_Q, 0, 1), e('YES_NO', MSG_YES, MSG_NO, 1),
                     e('SET_CONFIG_BIT', mega, 1), e('SET_CONFIG_BIT', mega, 0)]
        pool += end
    room = (FAREWELL - ASK_RIVAL_NAME) // 24 + 11                    # script 9's 10 entries + FAREWELL's 11
    assert FAREWELL - ASK_RIVAL_NAME == 240 and len(first) <= room, (len(first), room)
    r = RIVAL_NAMED - OV294
    scripts = INTRO_SCRIPTS - OV294
    assert struct.unpack_from('<I', ov294, scripts + 4 * RIVAL_NAMED_SCRIPT)[0] == RIVAL_NAMED, 'sScripts[10] moved'
    assert struct.unpack_from('<I', ov294, r)[0] == 5, 'RIVAL_NAMED does not start with Black 2\'s LOAD_GRAPHICS (5)'
    assert len(second) <= 14, len(second)
    out = [(o, b''.join(first)), (r, b''.join(second))]
    if other is not None:
        assert struct.unpack_from('<I', ov294, scripts + 4 * RENAME_RIVAL_SCRIPT)[0] - OV294 > 0, 'sScripts[11] moved'
        out.append((None, b''.join(pool)))
    elif third is not None:
        t = struct.unpack_from('<I', ov294, scripts + 4 * RENAME_RIVAL_SCRIPT)[0] - OV294
        have = [struct.unpack_from('<I', ov294, t + 24 * i)[0] for i in range(4)]
        assert have == [6, 41, 8, 52], f'sScripts[11] is not RENAME_RIVAL: {have}'
        assert len(third) <= 4, len(third)
        out.append((t, b''.join(third)))
    return out

def _load(code, name):
    p = os.path.join(code, name); return p, bytearray(open(p, 'rb').read())

def _save(p, d):
    if os.path.islink(p): os.unlink(p)
    open(p + '.tmp', 'wb').write(d); os.replace(p + '.tmp', p)

def _put(d, base, addr, old, new, what):
    o = addr - base
    cur = bytes(d[o:o + len(old)])
    assert cur == old, f'{what} at {addr:#x}: {cur.hex()} (expected {old.hex()})'
    d[o:o + len(new)] = new

def apply_code(code):
    yml = os.path.join(code, 'itcm.yaml')
    text = open(yml).read()
    size = int(re.search(r'^code_size: (\d+)$', text, re.M).group(1))
    assert re.search(r'^base_address: (\d+)$', text, re.M).group(1) == str(ITCM_BASE)
    assert re.search(r'^bss_size: 0$', text, re.M), 'ITCM autoload has a bss'
    base = ITCM_BASE + size
    p9, arm9 = _load(code, 'arm9.bin')
    lit = ARENA_ITCM_LIT - ARM9
    assert struct.unpack_from('<I', arm9, lit)[0] == base, 'run fairy after roamers (the ITCM arena literal)'
    p167, ov167 = _load(code, 'arm9_ov167.bin')
    p294, ov294 = _load(code, 'arm9_ov294.bin')
    p036, ov036 = _load(code, 'arm9_ov036.bin')
    selftest = os.environ.get('HOENN_TEST_FAIRY_SELFTEST') == '1'
    with tempfile.TemporaryDirectory(dir=code) as tmp:
        blob, sym = build(base, tmp, ov167)
        st_addr = None
        if selftest:   # the buffer goes after the code: link once to learn the size, then again with its address
            st_addr = (base + len(blob) + 0x400 + 31) & ~31
            blob, sym = build(base, tmp, ov167, st_addr)
            assert base + len(blob) < st_addr and st_addr + selftest_size() <= ITCM_END
    end = (base + len(blob) + 31) & ~31
    assert end <= ITCM_END
    struct.pack_into('<I', arm9, lit, end)
    pi, itcm = _load(code, 'itcm.bin')
    assert len(itcm) == size
    _save(pi, bytes(itcm) + blob + bytes(end - base - len(blob)))
    open(yml, 'w').write(re.sub(r'^code_size: \d+$', f'code_size: {end - ITCM_BASE}', text, flags=re.M))

    vanilla167 = open(os.path.join(VANILLA_CODE, 'arm9_ov167.bin'), 'rb').read()
    vanilla9 = open(os.path.join(VANILLA_CODE, 'arm9.bin'), 'rb').read()
    # ov167: sentinels
    for at, what in SENTINELS.items():
        o = at - OV167
        assert ov167[o] == 0x11 and (ov167[o + 1] & 0xF0) == 0x20, f'sentinel {at:#x} ({what}): {ov167[o:o+2].hex()}'
        ov167[o] = 0x12
    # ov167 / arm9: whole functions -> ITCM
    for at, (name, new, fsize) in REPLACED.items():
        o = at - OV167
        assert ov167[o:o + fsize] == vanilla167[o:o + fsize], f'{name} was changed by another patch'
        ov167[o:o + 8] = _long_jump(at, sym[new] & ~1)
    for at, (name, new, fsize) in REPLACED_ARM9.items():
        o = at - ARM9
        assert arm9[o:o + fsize] == vanilla9[o:o + fsize], f'{name} was changed by another patch'
        arm9[o:o + 8] = _long_jump(at, sym[new] & ~1)
    # calls
    for mod, at, old, new, what in CALLS:
        d, b = {'arm9': (arm9, ARM9), 'ov167': (ov167, OV167), 'ov036': (ov036, OV036)}[mod]
        _put(d, b, at, _bl(at, old), _bl(at, sym[new] & ~1), what)
    # Metronome: the move buffer (0x230 u16 -> 0x238) and the loop's bound (0x230 -> Fairy_MoveCount())
    _put(ov167, OV167, 0x021bd060, bytes.fromhex('4621'), bytes.fromhex('4721'), 'Metronome buffer: mov r1, #0x46')
    _put(ov167, OV167, 0x021bd686, bytes.fromhex('23200001'), _bl(0x021bd686, sym['Fairy_MoveCount'] & ~1),
         'Metronome loop bound: mov r0, #0x23; lsl r0, r0, #4')
    # held items: ItemEvent_AddItemCore's table and count
    n_items = ITEM_EVENTS_COUNT - 1 + 2
    _put(ov167, OV167, 0x021c273a, bytes([ITEM_EVENTS_COUNT, 0x2a]), bytes([n_items, 0x2a]), 'item events: cmp r2, #0xac')
    _put(ov167, OV167, 0x021c2744, struct.pack('<II', ITEM_EVENTS, ITEM_EVENTS + 4),
         struct.pack('<II', sym['kItemEvents'], sym['kItemEvents'] + 4), 'item events: table literals')
    # item icons
    for it, (ch, pal) in ITEM_ICONS.items():
        _put(arm9, ARM9, ITEM_ICON_TABLE + 4 * it, struct.pack('<HH', 1021, 1022), struct.pack('<HH', ch, pal), f'icon of item {it}')
    # arm9: the season readers (hoenn_season's summer lock, or Black 2's own code in a build without hoenn_season)
    for at, old, lock, name, how in season_sites():
        o = at - ARM9
        cur = bytes(arm9[o:o + 8])
        assert cur in (old, lock), f'{name} site {at:#x}: {cur.hex()} (expected Black 2\'s or hoenn_season\'s bytes)'
        if how == 'call':                                          # ldr r0, [sp, #4]; bl Season_FromMonth; nop
            arm9[o:o + 8] = old[:2] + _bl(at + 2, sym[name] & ~1) + bytes.fromhex('c046')
        else:
            arm9[o:o + 8] = _long_jump(at, sym[name] & ~1)
    # the snowfall (Season_Snow): GetWeatherAll's birthday call (Black 2's; emerald_postgame, listed later, keeps it)
    o = SNOW_CALL - ARM9
    assert bytes(arm9[o:o + 4]) == _bl(SNOW_CALL, BIRTHDAY_WEATHER), f'GetWeatherAll birthday call: {bytes(arm9[o:o + 4]).hex()}'
    arm9[o:o + 4] = _bl(SNOW_CALL, sym['Season_Snow'] & ~1)
    # ov294: intro command 31 and the script
    o = INTRO_COMMANDS - OV294 + 4 * INTRO_CMD['SET_CONFIG_BIT']
    assert struct.unpack_from('<I', ov294, o)[0] == 0x021a2845, 'sCommands[31] is not IntroCmd_SetMsgLanguage'
    struct.pack_into('<I', ov294, o, sym['Intro_SetConfigBit'] | 1)
    parts = intro_script(ov294, follower_flag(code), other_regions_flag(code), mega_flag(code))
    for so, script in parts:
        if so is None:                  # the eighth question's list: into the resident pool, sScripts[11] at it
            import resident
            base, _, _ = resident.install(code, lambda b, data=script: (data, {}))
            struct.pack_into('<I', ov294, INTRO_SCRIPTS - OV294 + 4 * RENAME_RIVAL_SCRIPT, base)
            continue
        ov294[so:so + len(script)] = script
    for p, d in ((p9, arm9), (p167, ov167), (p294, ov294), (p036, ov036)): _save(p, d)
    exports = {k: sym[k] | 1 for k in ('Fairy_IsOn', 'Split_IsClassic', 'Season_Snow')}
    exports.update({'itcm_start': base, 'itcm_end': end, 'selftest': st_addr})
    open(os.path.join(code, 'fairy_symbols.json'), 'w').write(json.dumps(exports, indent=1))
    return (f'fairy: {len(blob)} B of ITCM at {base:#x} (arena from {end:#x}); Fairy_IsOn {sym["Fairy_IsOn"] | 1:#x}, '
            f'Split_IsClassic {sym["Split_IsClassic"] | 1:#x}; {len(SENTINELS)} sentinels, {len(CALLS)} calls, '
            f'intro {"+".join(str(len(x) // 24) for _, x in parts)} entries (Exp. Share question: flag {exp_share_flag()}); seasons: options bit {CFG_SEASONS_BIT} '
            f'(Season_FromMonth {sym["Season_FromMonth"] | 1:#x}, Season_Kept {sym["Season_Kept"] | 1:#x}, '
            f'Season_Snow {sym["Season_Snow"] | 1:#x}: {len(snow_zones())} snowy zones)' + (f'; SELFTEST buffer {st_addr:#x}' if selftest else ''))

if __name__ == '__main__':      # python3 fairy.py: compile and link at a dummy base, show the symbols
    with tempfile.TemporaryDirectory() as tmp:
        ov = open(os.path.join(VANILLA_CODE, 'arm9_ov167.bin'), 'rb').read()
        blob, sym = build(0x01FFA000, tmp, ov, 0x01FFC000 if '--selftest' in sys.argv else None)
        print(len(blob), {k: hex(v) for k, v in sym.items() if not k.startswith(('$', '.'))})
