"""Mega Evolution: the shared module's Python part (b2tools/megas/, the same files in SisterProjectA and HoennB2;
megas_sync_check.py compares the two copies). The SisterProjectA session designed and wrote Megas for its game first
(SisterProjectA notes/MEGAS.md, b2tools/patches/kanto_megas.py); this is that work made project-neutral (HoennB2
notes/MEGA_EVOLUTION_RESEARCH.md section 14.6). Pure functions: a project's adapter (SisterProjectA kanto_megas.py, HoennB2
b2tools/patches/megas.py) reads and writes the archives and code files, places the code, applies the text, and passes
its config (a dict, from its own JSON) to Megas(config).

The config:
  in_game            the Megas in the game (megas.json "mega" names; kept in megas.json's order): personal records
                     first_record + k, form sprite slots first_slot + k
  items              {mega name: item id} for stones on ids <= 638 (each project's free ids); stones past 638 use
                     megas.json's shared ids 639 ... item_last (every one of them is an item, in the game or not)
  low_ids_from_table true: megas.json's own ids <= 638 too (SisterProjectA's)
  free_ids           the ids <= 638 a project may give a stone (checked)
  key_stone, item_last (685), first_record, first_slot, battle_text_first (file 18's line of the first new line)
  sprites            "cut" (default): Boundless's files 8 and 17 cut to their MCSS part (0x40 bytes; the "B2ST"
                     flipbook after it is Boundless's own and Black 2 never reads it: same picture, less battle heap)
                     or "whole"
  turn_order         "gen6" (the order of the turn is kept after a Mega) or "gen7" (worked out again)
  link_battles       false: no Megas in link battles
  touch_button       true: the Mega touch button on the move screen (megas_touch.c / megas_touch.py, SisterProjectB's): the
                     adapter passes the ROM's a/0/1/1 to build() (touch_arc) and touch=True to hooks()
  animation          true: Ultra Moon's Mega Evolution animation (megas_anim.py, SisterProjectB's): the adapter appends its
                     particle files and effect scripts (megas_anim.build) and passes their effect numbers to
                     config_header (effects) and anim=True to hooks()
Trainer rows (cast) and team twins come resolved from the adapter (cast_rows, twin_rows below); so do the stones in the
world (optional, megas_stones.c: `stones` = {'gate': flag, 'first': flag, 'last': flag, 'rows': [(flag, (extra flags))]},
the adapter's item balls with flags first..last show only on a save with the opt-in flag and the gate flag).

Boundless Black 2's art: the user's permission with credit (HoennB2 notes/MEGA_EVOLUTION_RESEARCH.md section 6, SisterProjectA
CREDITS.md); its code is study-only and none of it is here. `bd` below = {'04': [...], '07': [...], '25': [...]}: its
a/0/0/4, a/0/0/7, a/0/2/5 (the files the art comes from; an adapter may pass a pack with only those files filled)."""
import json, os, struct

HERE = os.path.dirname(os.path.abspath(__file__))
TABLE = os.path.join(HERE, 'megas.json')
SOURCES = {n: os.path.join(HERE, n + '.c') for n in ('megas', 'megas_abilities', 'megas_items', 'megas_terrain',
                                                     'megas_teams', 'megas_stones', 'megas_touch')}

# ---- Black 2 (b2_us; every address checked against the dump by the adapters' check) ---------------------------------
ARM9, OV036, OV142, OV167, OV168, OV169 = 0x02004000, 0x0217F600, 0x021998C0, 0x021998C0, 0x021DDA60, 0x06898020
ITEM_LAST_B2 = 638
SPRITE_FORMS, ICON_FORMS, PAL_FORMS = 13700, 685, 687      # pokegra.c 0x3584; poke_icon.c (icon 8 + 2 i; palette i)
ICON_PAL_TABLE, ICON_PAL_LEN = 0x0209054C, 751             # sPokeIconPalettes
ITEM_ICON_TABLE, DEFAULT_ICON = 0x02090D50, (1021, 1022)   # {u16 char, u16 palette} per item; "???" items' icon
NUGGET = 92
TYPES = {n: i for i, n in enumerate('Normal Fighting Flying Poison Ground Rock Bug Ghost Steel Fire Water Grass '
                                    'Electric Psychic Ice Dragon Dark Fairy'.split())}       # Fairy = 17 (fairy.py)
BOUNDLESS_SPRITE0, BOUNDLESS_FIRST_BLOCK = 15065, 751      # Boundless's art block b: sprite files 15065 + 20 (b - 751)
MCSS_PART = 0x40                                           # files 8 / 17: the MCSS quad table, then "B2ST"

# New abilities (SisterProjectA's user, 2026-12-03: implement those the Megas have; megas_abilities.c has the effects), on the
# ability text lines after Black 2's last (164, Teravolt). Our own descriptions.
FIRST_ABILITY = 165
NEW_ABILITIES = [
    ('TOUGH_CLAWS', 'Tough Claws', 'Powers up moves that\\nmake direct contact.'),
    ('MEGA_LAUNCHER', 'Mega Launcher', 'Powers up aura and\\npulse moves.'),
    ('STRONG_JAW', 'Strong Jaw', 'The Pokémon’s strong jaw\\npowers up biting moves.'),
    ('PIXILATE', 'Pixilate', 'Normal-type moves become\\nFairy-type moves.'),
    ('REFRIGERATE', 'Refrigerate', 'Normal-type moves become\\nIce-type moves.'),
    ('AERILATE', 'Aerilate', 'Normal-type moves become\\nFlying-type moves.'),
    ('DRAGONIZE', 'Dragonize', 'Normal-type moves become\\nDragon-type moves.'),
    ('MEGA_SOL', 'Mega Sol', 'Its moves act as if the\\nsunlight were harsh.'),
    ('PARENTAL_BOND', 'Parental Bond', 'Parent and child each\\nattack.'),
    ('ELECTRIC_SURGE', 'Electric Surge', 'Turns the ground into Electric\\nTerrain when the Pokémon enters.'),
    ('INNARDS_OUT', 'Innards Out', 'The foe that lands the last\\nhit loses as much HP as it had.'),
    ('STALWART', 'Stalwart', 'Its moves cannot be drawn\\naway by moves or Abilities.'),
    ('PIERCING_DRILL', 'Piercing Drill', 'Contact moves pierce Protect\\nand do 1/4 of their damage.'),
]
ABILITY_ID = {name: FIRST_ABILITY + i for i, (_, name, _) in enumerate(NEW_ABILITIES)}

# Battle code sites (ov167 / ov169 / arm9)
ActionOrder_Build, ChangeForm = 0x021A00A4, 0x021BBED8
SITE_BUILD = 0x0219F6C0                                    # BtlServerFlow_RunTurn: bl ActionOrder_Build
SITES_CHANGE_FORM = (0x021AE2A8, 0x021B8A0A)               # BattleHandler_ChangeForm, BattleClient_ScChangeForm
SITE_KEEP_FORM = 0x021BC3CC                                # BattleMon_WriteToSrc's base-form branch
LIT_MOVE_MAIN, LIT_MOVE_INIT = 0x0689A090, 0x0689A094      # BtlvScd_StartMoveSelect's literals
MoveMain, MoveInit = 0x0689AAC1, 0x0689A9B1
LIT_TARGET_MAIN, TargetMain = 0x0689A150, 0x0689B341      # BtlvScd_StartTargetSelect's Main literal (Init at 0x0689A14C)
LIT_ICON_PAL = 0x020210BC                                  # PokeIcon_GetPalette's only literal of sPokeIconPalettes
# The touch button (megas_touch.c): ov168 BtlvInput_SetScreen's only `bl BtlvInput_ClearScreen` (its other caller is
# BtlvInput_RotationSwitchTask, rotation battles only)
SITE_CLEAR_SCREEN, ClearScreen = 0x021EAA46, 0x021EE240
# The animation (megas_anim.py): BattleClient_ScChangeForm's `bl BtlvCore_StartFormChange`, right after its
# `bl ChangeForm` (SITES_CHANGE_FORM[1])
SITE_VIEW_FORM, StartFormChange = 0x021B8A12, 0x021D0460
SITE_ABILITY = 0x021BDD0A          # AbilityEvent_AddItem: `movs r0, #0; add sp, #0x10` (not found) -> bl NewAbility_AddStub
SITE_BOND = 0x021A43F6             # ServerControl_DamageMove: bl ServerEvent_CheckMultihitHits -> bl ParentalBond_CheckHits
CheckMultihitHits = 0x021AACF8
GetWeather, ServerEvent_GetWeather = 0x021ABDC8, 0x021A6560
SITES_SOL = [(0x021A59F6, ServerEvent_GetWeather, 'MegaSol_WeatherDamage', 'damage: weather factor'),
             (0x021C8794, GetWeather, 'MegaSol_WeatherMon', 'Weather Ball type'),
             (0x021C87FA, GetWeather, 'MegaSol_WeatherAtk', 'Weather Ball power'),
             (0x021CB9B0, GetWeather, 'MegaSol_WeatherMon', 'Morning Sun / Synthesis / Moonlight'),
             (0x021CBC6A, GetWeather, 'MegaSol_WeatherAtk', 'Solar Beam: no charge'),
             (0x021CBCCA, GetWeather, 'MegaSol_WeatherAtk', 'Solar Beam: power'),
             (0x021CDAC2, GetWeather, 'MegaSol_WeatherAtk', 'Growth')]
SITES_STALWART = [(0x021AE352, 0x021AED4C, 'Stalwart_DecideTarget', 'Follow Me / Lightning Rod draw'),
                  (0x021AED2A, 0x021AEDAC, 'Stalwart_BaitTarget', 'Lightning Rod / Storm Drain bait')]
SITE_PROTECT = (0x021A301A, 0x021AA180, 'PiercingDrill_ProtectBreak', 'Protect check')
# Team twins (megas_teams.c): TrainerUtil_LoadParty's bl TrainerData_ReadParty; the bytes around it that the stub
# relies on (ldr r0, [sp, #0x10]; ldr r1, [sp, #0x68] before; ldr r0, [sp, #0x70] after: the record at [sp, #0x70])
SITE_READ_PARTY, ReadParty = 0x0203092E, 0x02030724
CONTEXT_READ_PARTY = [(0x0203092A, bytes.fromhex('0498 1a99'), 'LoadParty: trainer id, party buffer'),
                      (0x02030932, bytes.fromhex('1c98'), 'LoadParty: the record at [sp, #0x70]')]
# Stones in the world (megas_stones.c): CheckNPCSpawnFlag (ov012 0x0216801c) is `ldr r3, [pc, #0]; bx r3` and the
# literal EventWork_FlagGet; SpawnAllZoneNPCs and SpawnZoneNPCByUID (every zone person's creation) call it
OV012 = 0x021503C0
LIT_SPAWN_FLAG, EventWork_FlagGet = 0x02168020, 0x020191AD
CONTEXT_SPAWN_FLAG = [(0x0216801C, bytes.fromhex('004b 1847'), 'CheckNPCSpawnFlag: ldr r3, [pc]; bx r3')]

# Items past Black 2's last (638): the stones 639..item_last (megas_items.c has the list of every site where the decomp
# checks or sizes by ITEM_LAST):
#  changed, the literal 638 -> item_last: GetItemGraphicsDatID, PML_ItemArcHandleReadFile, PML_ItemReadDataFile, the
#    item name and description readers (pml_item.c), PML_PkmGetParamCore / SetParamCore's held item (a Pokémon could
#    not hold a stone), BattleMon_Create (dropped held items past 638), FieldEncount_CreateWildPkm, the Day Care's TM
#    loop; the shop's icon and description (stubs: their registers keep 638 for other uses);
#  moved to longer copies in main RAM: sItemPockets (the stones go in the Items pocket), ITEM_GRAPHICS_CHARS_AND_PALETTES
#    (icons), the bag menu's sItemNameOrder (sort by name);
#  the Free Space (a save bit per item, 21 words, and a 639-byte inBag in the bag's heap work, neither can grow without
#    moving save or heap data): the stones never go there (stubs in megas_items.c), so its own name-order table, sort
#    buffers and 0..638 loops (bag_item.c, BagSave_GetFreeSpaceItemCount) stay as they are;
#  unchanged on purpose: PML_ItemIsUnholdable (past 638 = holdable, right for stones), PML_ItemIsDummy (Funfest
#    missions only), and the outside-world checks (C-Gear beacons, Dream World, Entralink postman, Game Sync, the
#    Unova Link): they keep refusing items past 638 from outside the game.
POCKETS, ICONS_TABLE, NAME_ORDER = 0x0208F4D0, 0x02090D50, 0x021A0AC8     # arm9, arm9, ov142 (itemmenu.c)
LITS_BOUND = [('arm9.bin', ARM9, 0x020266F4, 'GetItemGraphicsDatID'), ('arm9.bin', ARM9, 0x02026738, 'PML_ItemArcHandleReadFile'),
              ('arm9.bin', ARM9, 0x02026784, 'PML_ItemReadDataFile'), ('arm9.bin', ARM9, 0x020267BC, 'item name'),
              ('arm9.bin', ARM9, 0x020267EC, 'item description'), ('arm9.bin', ARM9, 0x0201E39C, 'PkmGetParamCore item'),
              ('arm9.bin', ARM9, 0x0201E950, 'PkmSetParamCore item'), ('arm9_ov167.bin', OV167, 0x021BA6F4, 'BattleMon_Create item'),
              ('arm9_ov036.bin', OV036, 0x021A0EC8, 'FieldEncount_CreateWildPkm item'), ('arm9_ov036.bin', OV036, 0x021BE534, 'Day Care TM loop')]
LITS_TABLE = [('arm9.bin', ARM9, 0x020088F8, POCKETS, 'pockets', 'PML_ItemGetType'),
              ('arm9.bin', ARM9, 0x02026700, ICONS_TABLE, 'icons', 'GetItemGraphicsDatID char'),
              ('arm9.bin', ARM9, 0x02026708, ICONS_TABLE + 2, 'icons+2', 'GetItemGraphicsDatID palette'),
              ('arm9.bin', ARM9, 0x02026788, ICONS_TABLE, 'icons', 'PML_ItemReadDataFile char'),
              ('arm9.bin', ARM9, 0x0202678C, ICONS_TABLE + 2, 'icons+2', 'PML_ItemReadDataFile palette'),
              ('arm9_ov142.bin', OV142, 0x0219B9B8, NAME_ORDER, 'name_order', 'ItemMenu_SortByName')]
SITE_FREE_BIT = 0x02008308                                       # BagSave_IsItemFreeSpaceBit (whole function)
STUBS = [('arm9.bin', ARM9, 0x0200894C, '002900d0', 'MegaItems_OwnedStub', b'', 'BagSave_GetOwnedItemFlags'),
         ('arm9_ov142.bin', OV142, 0x021A06CC, '6a18105c', 'MegaItems_InBagStub', b'', 'BagItemList_CountShown'),
         ('arm9_ov142.bin', OV142, 0x0219BFFE, 'e0700a20', 'MegaItems_ActionStub', b'', 'ItemMenu_GetItemActions'),
         ('arm9_ov036.bin', OV036, 0x021ACCA2, '0e1c051ca64232d8', 'MegaItems_ShopIconStub', struct.pack('<HH', 0xD833, 0x46C0),
          'ShopUI_LoadItemSprite'),
         ('arm9_ov036.bin', OV036, 0x021AD236, '201cde30', 'MegaItems_ShopDescStub', b'', 'ShopUI_PrintDescription')]
# The Mega Stones kept as one block at the bottom of the Items pocket (megas_items.c MegaItems_Settle): calls redirected
# (file, base, call site, Black 2's callee, our wrapper)
_AIC, _CP, _CPR, _FIL = 0x0200824C, 0x02007FE8, 0x02008074, 0x020085E0
SITES_BAG = ([('arm9.bin', ARM9, a, _AIC, 'MegaItems_AddItemCore') for a in (0x0200826A, 0x02008284)]
             + [('arm9_ov142.bin', OV142, a, _CP, 'MegaItems_CopyPocket') for a in (0x02199F4C, 0x02199FA2, 0x0219AA62)]
             + [('arm9_ov142.bin', OV142, a, _CPR, 'MegaItems_CopyPocketRaw') for a in
                (0x0219B7CC, 0x0219B89A, 0x0219B904, 0x0219B990, 0x0219BA0A, 0x0219BA96, 0x0219BB0C, 0x0219BC74)]
             + [('arm9_ov142.bin', OV142, 0x021A054E, _FIL, 'MegaItems_ForceItemAsLast')])
# Electric Terrain (megas_terrain.c): Black 2's field-effect slot 0 (weather's, never used as an effect)
SITE_TERRAIN_TABLE = 0x0689D7DC      # ov169 sFieldEffectEventAddTable[0].eventAdd (EventAddFieldWeather)
SITE_TERRAIN_TURNS = 0x021D5DAC      # ov167 BtlField_TurnCheck: movs r4, #1 (first slot counted) -> #0
SITE_TERRAIN_END = 0x021A870C        # ov167 ServerControl_FieldEffectEndCallback's literal of ServerControl_FieldEffectEnd

# Text (battle text file 18: three lines each, ours / the wild one's / the foe's)
BATTLE_TEXT, TERRAIN_TEXT = 18, 17
LINES_REACT = ["{0102:0}'s {0109:1}\\nis reacting to the Key Stone!",
               "The wild {0102:0}'s {0109:1}\\nis reacting!",
               "The foe's {0102:0}'s\\n{0109:1} is reacting!"]
LINES_EVOLVED = ['{0102:0} has\\nMega Evolved!',
                 'The wild {0102:0} has\\nMega Evolved!',
                 "The foe's {0102:0} has\\nMega Evolved!"]
LINES_TERRAIN = ['An electric current ran across\\nthe battlefield!', 'The electricity disappeared\\nfrom the battlefield.']
LINES_TERRAIN_GUARD = ['{0102:0} surrounds itself\\nwith electrified terrain!',
                       'The wild {0102:0} surrounds\\nitself with electrified terrain!',
                       "The foe's {0102:0} surrounds\\nitself with electrified terrain!"]
KEY_STONE_DESC = 'A stone that answers the Mega Stone\\nheld by a Pokémon, so it can Mega\\nEvolve in battle.'

CAST_ANY, CAST_ANY_SLOT = 0xFFFF, 0xFF


def bl(src, dst):
    off = dst - (src + 4)
    assert -(1 << 22) <= off < (1 << 22), f'bl {src:#x} -> {dst:#x} out of range'
    return struct.pack('<HH', 0xF000 | (off >> 12) & 0x7FF, 0xF800 | (off >> 1) & 0x7FF)


def long_jump(addr, target):
    """At a function start: ldr r3, [pc, #0]; bx r3; .word target|1 (r3 is free at a function's entry when it has
    at most 3 arguments). A start that is not 4-aligned gets a nop first (10 bytes then)."""
    if addr % 4 == 0:
        return struct.pack('<HHI', 0x4B00, 0x4718, target | 1)
    return struct.pack('<HHHI', 0x46C0, 0x4B00, 0x4718, target | 1)


class Megas:
    """The Megas of one project: megas.json + its config."""

    def __init__(self, config):
        self.cfg = config
        d = json.load(open(TABLE, encoding='utf-8'))
        self.table = d['megas']
        self.key_stone = config.get('key_stone', d['key_stone_item'])
        self.item_last = config.get('item_last', 685)
        self.first_record, self.first_slot = config['first_record'], config['first_slot']
        names = set(config['in_game'])
        known = {r['mega'] for r in self.table}
        assert names <= known, f'megas config: not in megas.json: {sorted(names - known)}'
        forms, self.megas = {}, []
        for r in self.table:
            if r['mega'] not in names: continue
            assert r['art_block'] is not None, f"{r['mega']}: no Boundless art"
            forms[r['species']] = forms.get(r['species'], 0) + 1
            self.megas.append((len(self.megas), r, forms[r['species']]))
        self.by_name = {r['mega']: (k, r, f) for k, r, f in self.megas}

    # ---- ids ----
    def item(self, r):
        """The stone's item id in this project, or None"""
        own = self.cfg.get('items', {})
        if r['mega'] in own: return own[r['mega']]
        i = r['item']
        if i is None: return None
        return i if i > ITEM_LAST_B2 or self.cfg.get('low_ids_from_table') else None

    def stone_rows(self):
        """(low, high): the in-game Megas' stones on ids <= 638; every megas.json stone past 638 (in order)"""
        low = [r for _, r, _ in self.megas if self.item(r) is not None and self.item(r) <= ITEM_LAST_B2]
        high = sorted((r for r in self.table if self.item(r) is not None and self.item(r) > ITEM_LAST_B2),
                      key=self.item)
        return low, high

    def form_of(self, mega):
        """mega name -> (species, form, stone item or 0)"""
        assert mega in self.by_name, f'{mega} is not a Mega in this game'
        k, r, f = self.by_name[mega]
        return r['species'], f, self.item(r) or 0

    def abilities_used(self):
        """The new abilities (names) some in-game Mega has"""
        return {r['ability'] for _, r, _ in self.megas if r['ability_b2'] is None and r['ability'] in ABILITY_ID}

    def check_items(self):
        """Faults: every in-game stone has its own id (a free id <= 638 or 639..item_last), none twice; the ids past
        638 are 639..item_last with none missing."""
        bad = []
        low, high = self.stone_rows()
        ids = [self.item(r) for r in low + high]
        bad += [f'{i} twice' for i in sorted(set(ids)) if ids.count(i) > 1]
        free = set(self.cfg.get('free_ids', []))
        bad += [f"{r['stone']} {self.item(r)} is not a free id" for r in low if self.item(r) not in free]
        if [self.item(r) for r in high] != list(range(ITEM_LAST_B2 + 1, self.item_last + 1)):
            bad.append(f'past 638: {[self.item(r) for r in high][:3]}... not 639..{self.item_last}')
        bad += [f"{r['mega']}: no stone item" for _, r, _ in self.megas if self.item(r) is None]
        return bad

    # ---- data ----
    def apply_records(self, pers, lu, evo):
        """The Mega records (personal a/0/1/6, learnsets a/0/1/8, evolutions a/0/1/9, lists of files, changed in
        place): record first_record + k = the base record with the Mega's stats, types and ability (all three slots;
        the base's own three when Black 2 has no such ability); its learnset the base's; no evolution. Each archive is
        padded to first_record with copies of its record 0. The base record gets the form fields (+0x1C first form
        record, +0x1E sprite slot of form 1, +0x20 form count)."""
        for a in (pers, lu, evo):
            assert len(a) <= self.first_record, f'archive has {len(a)} files, past first_record {self.first_record}'
            a += [a[0]] * (self.first_record - len(a))
        first = {}
        for k, r, form in self.megas:
            first.setdefault(r['species'], k)
        for k, r, form in self.megas:
            sp = r['species']
            base = bytearray(pers[sp])
            assert base[0x20] in (0, 1) or struct.unpack_from('<H', base, 0x1C)[0] == self.first_record + first[sp], \
                f"{r['mega']}: species {sp} already has forms"
            count = 1 + sum(1 for _, x, _ in self.megas if x['species'] == sp)
            struct.pack_into('<HHB', base, 0x1C, self.first_record + first[sp], self.first_slot + first[sp], count)
            pers[sp] = bytes(base)
            m = bytearray(base)
            s = r['stats']
            m[0:6] = bytes([s['hp'], s['atk'], s['def'], s['spe'], s['spa'], s['spd']])
            t = [TYPES[x] for x in r['types']]
            m[6], m[7] = t[0], t[-1]
            ab = r['ability_b2'] if r['ability_b2'] is not None else ABILITY_ID.get(r['ability'])
            if ab is not None:
                m[0x18] = m[0x19] = m[0x1A] = ab
            pers.append(bytes(m))
            lu.append(lu[sp])
            evo.append(evo[0])
            assert len(pers) == self.first_record + k + 1
        return f'{len(self.megas)} Mega records at {self.first_record}..{self.first_record + len(self.megas) - 1}'

    def fairy_off_types(self, base_types):
        """For a game with a Fairy-type toggle (HoennB2's fairy.py: the Fairy answer NO reads Black 2's types):
        [(record, type 1, type 2)] for each in-game Mega with Fairy in its types; each Fairy slot takes the base
        species' Black 2 type in that slot (Mega Gardevoir Psychic/Psychic, Mega Mawile Steel/Steel, Mega Altaria
        Dragon/Flying, Mega Audino Normal/Normal). base_types: species -> Black 2's (type 1, type 2)."""
        out = []
        for k, r, _ in self.megas:
            t = [TYPES[x] for x in r['types']]
            t = (t[0], t[-1])
            if TYPES['Fairy'] not in t: continue
            b = base_types[r['species']]
            out.append((self.first_record + k,) + tuple(b[i] if t[i] == TYPES['Fairy'] else t[i] for i in range(2)))
        return out

    def art_files(self, bd, k=None):
        """One Mega's 20 sprite files and 2 icon files from Boundless (files 8 and 17 cut, unless sprites "whole")"""
        _, r, _ = self.megas[k]
        f = BOUNDLESS_SPRITE0 + 20 * (r['art_block'] - BOUNDLESS_FIRST_BLOCK)
        spr = list(bd['04'][f:f + 20])
        if self.cfg.get('sprites', 'cut') == 'cut':
            for i in (8, 17):
                if len(spr[i]) > MCSS_PART and spr[i][MCSS_PART:MCSS_PART + 4] == b'B2ST':
                    spr[i] = spr[i][:MCSS_PART]
        b = r['art_block']
        return spr, list(bd['07'][8 + 2 * b:10 + 2 * b])

    def apply_art(self, spr, ico, bd):
        """Battle sprites (a/0/0/4) and party icons (a/0/0/7): form slot s = first_slot + k is sprite files
        SPRITE_FORMS + 20 s and icons 8 + 2 (ICON_FORMS + s); the files in between stay empty."""
        s0, i0 = SPRITE_FORMS + 20 * self.first_slot, 8 + 2 * (ICON_FORMS + self.first_slot)
        assert len(spr) <= s0 and len(ico) <= i0, (len(spr), len(ico))
        spr += [b''] * (s0 - len(spr)); ico += [b''] * (i0 - len(ico))
        for k, r, _ in self.megas:
            s, i = self.art_files(bd, k)
            spr += s; ico += i
        return f'sprites {s0}..{len(spr) - 1}, icons {i0}..{len(ico) - 1}'

    def apply_items(self, data, icons, bd):
        """Item data (a/0/2/4: the Nugget's, price 0: the Items pocket, holdable, no use) for every stone: on its own
        id <= 638, and appended as 639..item_last; the Key Stone keeps its data. Their icons (Boundless's stone icons,
        char 1025 + 2 (its stone id - 639), palette + 1) appended to a/0/2/5. -> {item: (char, palette)}"""
        low, high = self.stone_rows()
        assert len(data) == ITEM_LAST_B2 + 1, f'item data has {len(data)} files, not Black 2\'s 639'
        stone = bytearray(data[NUGGET]); struct.pack_into('<H', stone, 0, 0)
        for r in low: data[self.item(r)] = bytes(stone)
        data += [bytes(stone)] * len(high)
        out = {}
        for r in low + high:
            if r['boundless_stone_item'] is None: continue
            c = 1025 + 2 * (r['boundless_stone_item'] - 639)
            out[self.item(r)] = (len(icons), len(icons) + 1)
            icons += [bd['25'][c], bd['25'][c + 1]]
        return out

    def stone_names(self):
        """{item: name} for every stone and the Key Stone"""
        low, high = self.stone_rows()
        names = {self.item(r): r['stone'] for r in low + high}
        names[self.key_stone] = 'Key Stone'
        return names

    def item_text(self):
        """The item texts: {'names': {item: line}, 'article': ..., 'plural': ..., 'desc': ...}, lines 639.. in order"""
        low, high = self.stone_rows()
        names = self.stone_names()
        sp = {self.item(r): r['mega'].split(' ')[0] for r in low + high}
        desc = {i: f'A Mega Stone. When {sp[i]}\\nholds it, it can Mega Evolve\\nin battle.' for i in sp}
        desc[self.key_stone] = KEY_STONE_DESC
        article = {i: '{bd01}%s {ff00:255}%s' % ('an' if n[0] in 'AEIOU' else 'a', n) for i, n in names.items()}
        return {'names': names, 'article': article, 'plural': {i: n + 's' for i, n in names.items()}, 'desc': desc}

    def ability_text(self):
        """{'names': [...], 'upper': [...], 'desc': [...]}: lines FIRST_ABILITY.."""
        return {'names': [a[1] for a in NEW_ABILITIES], 'upper': [a[1].upper() for a in NEW_ABILITIES],
                'desc': [a[2] for a in NEW_ABILITIES]}

    def battle_lines(self):
        """File 18's new lines, in order: react (3), evolved (3), and with Electric Surge in the game the terrain's
        guard (3); file 17's: the terrain's start and end (2)"""
        terrain = 'Electric Surge' in self.abilities_used()
        return LINES_REACT + LINES_EVOLVED + (LINES_TERRAIN_GUARD if terrain else []), (LINES_TERRAIN if terrain else [])

    # ---- code ----
    def cast_rows(self, rows):
        """rows: [{'class', 'id', 'mega', 'slot', 'flag', 'fallback'}] (class / id None = any) ->
        [(cls, id, species, stone, flag, form, slot, fallback)]"""
        out = []
        for e in rows:
            sp, form, stone = self.form_of(e['mega'])
            cl = CAST_ANY if e.get('class') is None else e['class']
            ti = CAST_ANY if e.get('id') is None else e['id']
            sl = CAST_ANY_SLOT if e.get('slot') is None else e['slot']
            out.append((cl, ti, sp, stone, e.get('flag') or 0, form, sl, int(bool(e.get('fallback')))))
        return out

    def config_header(self, flag, msg_first, cast=(), twins=(), stones=None, effects=(0, 0)):
        """megas_config.h: flag = the opt-in event flag, msg_first = battle text file 18's first new line; cast from
        cast_rows; twins = [(trainer id, slot, from species, to species, (4 moves))]; stones = the world's stone balls
        (see the module doc; None: none); effects = the animation's (EFFECT_MEGA, EFFECT_MEGA_END), (0, 0) without it."""
        st = stones or {'gate': 0, 'first': 1, 'last': 0, 'rows': []}
        for f, need in st['rows']:
            assert st['first'] <= f <= st['last'] and len(need) <= 3 and all(need), (f, need)
        low, high = self.stone_rows()
        order = [self.item(r) for _, r, form in sorted(self.megas, key=lambda m: (m[1]['species'], m[2])) if self.item(r)]
        L = ['/* generated by megas_core.py (b2tools/megas/) from megas.json and the project\'s config: do not edit */',
             '#pragma once',
             f'#define FLAG_MEGAS {flag}', f'#define KEY_STONE {self.key_stone}',
             f'#define MSG_REACT {msg_first}', f'#define MSG_EVOLVED {msg_first + 3}',
             f'#define MEGA_RECALC_ORDER {int(self.cfg.get("turn_order", "gen6") == "gen7")}',
             f'#define MEGAS_IN_LINK {int(bool(self.cfg.get("link_battles", False)))}',
             f'#define MEGA_EFFECT {effects[0]:#x}', f'#define MEGA_END_EFFECT {effects[1]:#x}',
             f'#define ITEM_LAST_NEW {self.item_last}',
             f'#define ITEM_LAST_NEW_HI {self.item_last >> 2}', f'#define ITEM_LAST_NEW_LO {self.item_last & 3}',
             f'#define N_STONES {len(order)}', '#define STONE_ORDER {' + ','.join(map(str, order)) + '}',
             f'#define CAST_ANY {CAST_ANY:#x}', f'#define CAST_ANY_SLOT {CAST_ANY_SLOT:#x}',
             *[f'#define AB_{k} {FIRST_ABILITY + i}' for i, (k, _, _) in enumerate(NEW_ABILITIES)],
             '#ifdef MEGAS_WANT_TABLES',
             f'#define N_MEGAS {len(self.megas)}',
             'static const struct { u16 species; u16 stone; u8 form; u8 pad; } kMegas[N_MEGAS] = {'
             + ', '.join('{%d, %d, %d, 0}' % (r['species'], self.item(r) or 0, form) for _, r, form in self.megas) + '};',
             f'#define N_CAST {len(cast)}',
             'static const struct { u16 cls, id, species, stone, flag; u8 form, slot, fallback, pad; } '
             'kCast[N_CAST + 1] = {'
             + ''.join('{%d, %d, %d, %d, %d, %d, %d, %d, 0}, ' % c for c in cast) + '{0, 0, 0, 0, 0, 0, 0, 0, 0}};',
             '#endif',
             '#ifdef MEGAS_WANT_TWINS',
             f'#define N_TWINS {len(twins)}',
             'static const struct { u16 trainer; u8 slot, pad; u16 from, to; u16 moves[4]; } kTwins[N_TWINS + 1] = {'
             + ''.join('{%d, %d, 0, %d, %d, {%d, %d, %d, %d}}, ' % (t, s, f, to, *mv) for t, s, f, to, mv in twins)
             + '{0, 0, 0, 0, 0, {0, 0, 0, 0}}};',
             '#endif',
             '#ifdef MEGAS_WANT_STONES',
             f'#define STONE_GATE {st["gate"]}', f'#define STONE_FLAG_FIRST {st["first"]}',
             f'#define STONE_FLAG_LAST {st["last"]}', f'#define N_STONE_ROWS {len(st["rows"])}',
             'static const struct { u16 flag; u16 need[3]; } kStones[N_STONE_ROWS + 1] = {'
             + ''.join('{%d, {%d, %d, %d}}, ' % (f, *(list(need) + [0, 0, 0])[:3]) for f, need in st['rows'])
             + '{0, {0, 0, 0}}};',
             '#endif', '']
        return '\n'.join(L)

    def icon_palettes(self, arm9):
        """PokeIcon_GetPalette's table, Black 2's 751 entries (arm9 as given) + ours"""
        a = ICON_PAL_TABLE - ARM9
        t = bytearray(arm9[a:a + ICON_PAL_LEN])
        t += bytes(PAL_FORMS + self.first_slot + len(self.megas) - len(t))
        for k, r, _ in self.megas:
            t[PAL_FORMS + self.first_slot + k] = 0x11 * (r['icon_row'] or 0)
        return bytes(t)

    def item_tables(self, arm9, ov142, icons, ranks=None):
        """The longer copies (pockets, icons, name order) of Black 2's own (arm9 / ov142 as the build has them, so the
        icons and orders other patches gave are in) with the items 639..item_last: Items pocket, their icons (icons =
        apply_items' result; DEFAULT_ICON without one), their sort-by-name ranks (ranks: {item: rank}; default: after
        every other item, which MegaItems_Settle does anyway)."""
        n, k = self.item_last + 1, ITEM_LAST_B2 + 1
        pockets = bytes(arm9[POCKETS - ARM9:POCKETS - ARM9 + k]) + bytes(n - k)          # 0 = BAG_POCKET_ITEMS
        ic = bytearray(arm9[ICONS_TABLE - ARM9:ICONS_TABLE - ARM9 + 4 * k])
        for i in range(k, n): ic += struct.pack('<HH', *icons.get(i, DEFAULT_ICON))
        order = list(struct.unpack_from(f'<{k}H', ov142, NAME_ORDER - OV142)) + [0] * (n - k)
        if ranks is None:
            last = max(order[:k]) + 1
            ranks = {i: last for i in self.stone_names() if i != self.key_stone}
        for i, r in ranks.items(): order[i] = r
        return pockets, bytes(ic), struct.pack(f'<{n}H', *order)

    def build(self, base, workdir, compile_link, header, arm9, ov142, icons, fairy_is_on=0, terrain_msgs=None,
              twins=False, ranks=None, stones=False, touch_arc=None):
        """Every part linked one after another from base (main RAM): megas.c, megas_touch.c (with touch_arc: the ROM's
        a/0/1/1, the button's frame comes from it), the icon palette table, megas_items.c and its three tables,
        megas_terrain.c (only with Electric Surge in the game), megas_abilities.c, megas_teams.c (with twins),
        megas_stones.c (with stones: the header's table). compile_link(src, base, defines) -> (bytes, {symbol: address})
        compiles with workdir on the include path. -> (bytes, symbols)"""
        open(os.path.join(workdir, 'megas_config.h'), 'w').write(header)
        blob, sym = bytearray(), {}

        def put(data=None, name=None, src=None, defines=()):
            blob.extend(bytes(-len(blob) % 4))
            if src:
                b, s = compile_link(src, base + len(blob), list(defines))
                sym.update(s)
                blob.extend(b)
            else:
                sym[name] = base + len(blob)
                blob.extend(data)

        put(src=SOURCES['megas'])
        if touch_arc is not None:
            import megas_touch
            bad = megas_touch.check_arc(touch_arc)
            assert not bad, f'megas touch button: {bad}'
            megas_touch.data_header(os.path.join(workdir, 'megas_touch_data.h'), touch_arc)
            put(src=SOURCES['megas_touch'], defines=[f'-D{d}={sym[n] | 1:#x}' for d, n in (
                ('NEXT_MOVE_INIT', 'Megas_MoveInit'), ('NEXT_MOVE_MAIN', 'Megas_MoveMain'), ('MEGAS_MAY', 'Megas_May'),
                ('MEGAS_TOGGLE', 'Megas_Toggle'))])
        put(self.icon_palettes(arm9), 'icon_palettes')
        put(src=SOURCES['megas_items'])
        for name, t in zip(('pockets', 'icons', 'name_order'), self.item_tables(arm9, ov142, icons, ranks)):
            put(t, name)
        sym['icons+2'] = sym['icons'] + 2
        es = 0
        if 'Electric Surge' in self.abilities_used():
            start, guard = terrain_msgs
            put(src=SOURCES['megas_terrain'], defines=[f'-DMSG_ET_START={start}', f'-DMSG_ET_END={start + 1}',
                                                        f'-DMSG_ET_GUARD={guard}'])
            es = sym['ElectricSurge_Table']
        put(src=SOURCES['megas_abilities'], defines=[f'-DFAIRY_IS_ON={fairy_is_on & ~1:#x}', f'-DES_TABLE={es:#x}'])
        if twins:
            put(src=SOURCES['megas_teams'])
        if stones:
            put(src=SOURCES['megas_stones'])
        return bytes(blob), sym

    def hooks(self, sym, twins=False, stones=False, touch=False, anim=False):
        """[(file, base, addr, old, new, what)]: every site, in order. Ability sites only for the abilities an in-game
        Mega has (Parental Bond, Mega Sol, Stalwart / Piercing Drill); Electric Terrain only with Electric Surge; the
        touch button's (the move screen's two pointers go to it first, then to megas.c's) with touch; the view's form
        change with anim."""
        t = lambda n: sym[n] & ~1
        used = self.abilities_used()
        h = [('arm9_ov167.bin', OV167, SITE_BUILD, bl(SITE_BUILD, ActionOrder_Build), bl(SITE_BUILD, t('Megas_BuildOrder')),
              'RunTurn: ActionOrder_Build')]
        h += [('arm9_ov167.bin', OV167, s, bl(s, ChangeForm), bl(s, t('Megas_ChangeForm')), 'bl ChangeForm')
              for s in SITES_CHANGE_FORM]
        h.append(('arm9_ov167.bin', OV167, SITE_KEEP_FORM, bytes.fromhex('e8 7e c0 06 c2 0e 01 e0'),
                  bl(SITE_KEEP_FORM, t('Megas_KeepFormStub')) + bytes.fromhex('02 e0 c0 46'), 'WriteToSrc base form'))
        first = 'TB' if touch else 'Megas'
        h.append(('arm9_ov169.bin', OV169, LIT_MOVE_MAIN, struct.pack('<II', MoveMain, MoveInit),
                  struct.pack('<II', sym[first + '_MoveMain'] | 1, sym[first + '_MoveInit'] | 1), 'StartMoveSelect literals'))
        if touch:
            h.append(('arm9_ov168.bin', OV168, SITE_CLEAR_SCREEN, bl(SITE_CLEAR_SCREEN, ClearScreen),
                      bl(SITE_CLEAR_SCREEN, t('TB_ClearScreen')), 'SetScreen: bl ClearScreen (the touch button goes)'))
        if anim:
            h.append(('arm9_ov167.bin', OV167, SITE_VIEW_FORM, bl(SITE_VIEW_FORM, StartFormChange),
                      bl(SITE_VIEW_FORM, t('Megas_StartFormChange')), 'ScChangeForm: bl BtlvCore_StartFormChange'))
        h.append(('arm9_ov169.bin', OV169, LIT_TARGET_MAIN, struct.pack('<I', TargetMain),
                  struct.pack('<I', sym['Megas_TargetMain'] | 1), 'StartTargetSelect: Main literal (doubles keep the Mega)'))
        h.append(('arm9.bin', ARM9, LIT_ICON_PAL, struct.pack('<I', ICON_PAL_TABLE), struct.pack('<I', sym['icon_palettes']),
                  'PokeIcon_GetPalette table'))
        h.append(('arm9_ov167.bin', OV167, SITE_ABILITY, bytes.fromhex('0020 04b0'), bl(SITE_ABILITY, t('NewAbility_AddStub')),
                  'AbilityEvent_AddItem: not found'))
        if 'Mega Sol' in used:
            h += [('arm9_ov167.bin', OV167, a, bl(a, old), bl(a, t(new)), 'Mega Sol: ' + what) for a, old, new, what in SITES_SOL]
        if 'Stalwart' in used:
            h += [('arm9_ov167.bin', OV167, a, bl(a, old), bl(a, t(new)), 'Stalwart: ' + what) for a, old, new, what in SITES_STALWART]
        if 'Piercing Drill' in used:
            a, old, new, what = SITE_PROTECT
            h.append(('arm9_ov167.bin', OV167, a, bl(a, old), bl(a, t(new)), 'Piercing Drill: ' + what))
        if 'Parental Bond' in used:
            h.append(('arm9_ov167.bin', OV167, SITE_BOND, bl(SITE_BOND, CheckMultihitHits),
                      bl(SITE_BOND, t('ParentalBond_CheckHits')), 'DamageMove: Parental Bond hits'))
        # items past 638
        h += [(f, b, a, struct.pack('<I', ITEM_LAST_B2), struct.pack('<I', self.item_last), f'{what}: 638 -> {self.item_last}')
              for f, b, a, what in LITS_BOUND]
        h += [(f, b, a, struct.pack('<I', old), struct.pack('<I', sym[name]), what + ': table') for f, b, a, old, name, what in LITS_TABLE]
        h.append(('arm9.bin', ARM9, SITE_FREE_BIT, bytes.fromhex('30b4cd0fcc064911'),
                  long_jump(SITE_FREE_BIT, t('MegaItems_FreeSpaceBit')), 'BagSave_IsItemFreeSpaceBit'))
        h += [(f, b, a, bytes.fromhex(old), bl(a, t(stub)) + tail, what) for f, b, a, old, stub, tail, what in STUBS]
        h += [(f, b, a, bl(a, orig), bl(a, t(name)), f'stones at the bottom: {name}') for f, b, a, orig, name in SITES_BAG]
        if 'Electric Surge' in used:
            h += [('arm9_ov169.bin', OV169, SITE_TERRAIN_TABLE, struct.pack('<I', 0x06898089),
                   struct.pack('<I', sym['ETerrain_EventAdd'] | 1), 'Electric Terrain: field slot 0 handlers'),
                  ('arm9_ov167.bin', OV167, SITE_TERRAIN_TURNS, bytes.fromhex('0124'), bytes.fromhex('0024'),
                   'Electric Terrain: turn count from slot 0'),
                  ('arm9_ov167.bin', OV167, SITE_TERRAIN_END, struct.pack('<I', 0x021A8711),
                   struct.pack('<I', sym['ETerrain_End'] | 1), 'Electric Terrain: end message')]
        if twins:
            h.append(('arm9.bin', ARM9, SITE_READ_PARTY, bl(SITE_READ_PARTY, ReadParty),
                      bl(SITE_READ_PARTY, t('Megas_ReadPartyStub')), 'LoadParty: team twins'))
        if stones:
            h.append(('arm9_ov012.bin', OV012, LIT_SPAWN_FLAG, struct.pack('<I', EventWork_FlagGet),
                      struct.pack('<I', sym['Megas_SpawnFlag'] | 1), 'CheckNPCSpawnFlag: the stone balls\' gate'))
        return h

    def contexts(self, twins=False, stones=False):
        """[(file, base, addr, bytes, what)]: bytes next to a site that the code relies on (checked, never written)"""
        return (([('arm9.bin', ARM9, a, b, w) for a, b, w in CONTEXT_READ_PARTY] if twins else []) +
                ([('arm9_ov012.bin', OV012, a, b, w) for a, b, w in CONTEXT_SPAWN_FLAG] if stones else []))


def patch(read, write, hooks_list):
    """Write each hook: read(name) -> bytearray, write(name, data). The bytes must be Black 2's (or already ours)."""
    files = {}
    for name, fbase, addr, old, new, what in hooks_list:
        d = files.setdefault(name, read(name))
        assert len(old) == len(new), what
        cur = bytes(d[addr - fbase:addr - fbase + len(new)])
        assert cur in (old, new), f'{what} at {addr:#x}: unexpected bytes {cur.hex()}'
        d[addr - fbase:addr - fbase + len(new)] = new
    for name, d in files.items(): write(name, d)
