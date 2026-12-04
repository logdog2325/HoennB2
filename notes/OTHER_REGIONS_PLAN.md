# Pokémon from other regions: Birch's new question (design 2026-11-22; built offline on branch other-regions, see "As built")

Design only: no game code, nothing built. Asked by the user after a public review ("Pokémon Emerald NDS Full Review - A
Flawed Masterpiece", 2026-11-19, its Gen 4/5 chapter 13:36-15:25 and 20:31-20:47) criticised the lack of Gen 4 and
Gen 5 Pokémon. Data drafts: `data/drafts/other_regions_sapphire.json` (every Sapphire area), `other_regions_ruby.json`
(derived: the version pairs swapped), `other_regions_emerald_teams.json` (example Gym Leader / Elite Four teams). The
draft's builder and checker (not committed, `work/` is git-ignored): `work/agents/other_regions/make_sapphire_draft.py`,
`check_draft.py [sapphire|ruby|emerald] [--table] [--draft PATH]`.

## 0. In short
- **What the player sees.** One more question from Professor Birch at the start: would you like to meet Pokémon from
  faraway regions? YES: Gen 4 (Sinnoh) and Gen 5 (Unova) Pokémon live in every route, cave and sea of Hoenn, mixed in
  with Hoenn's own, about a quarter of the encounters. NO (and every old save): Hoenn exactly as today. A person in
  Birch's lab lets old saves (and anyone who changes their mind) switch it on or off.
- **How.** The same trick as the post-game tables: each place gets a second copy of its wild table with some slots
  changed, and the game picks the copy when the answer is YES. With the post-game copy that makes four tables per place
  (no / yes, before / after the Champion). No new art is needed: Black 2 has every Pokémon up to Gen 5.
- **The draft.** Sapphire: 102 new species in 85 tables (31 Gen 4, 71 Gen 5), every Hoenn Pokémon still where it was
  (only a little rarer), no legendaries, no starters, every family can be finished in Hoenn. Ruby swaps five
  version pairs; Emerald has both of each pair and its own extra places.
- **Pokédex.** The Hoenn Pokédex stays Hoenn's 202. The new Pokémon are recorded and show up in the National Pokédex
  after the Champion. The Pokédex crash PearlB2 found cannot happen here (checked in the code, section 3), and the
  tests cover it anyway.
- **Cost.** About 2-3 days of agent work for the wild Pokémon (most of it data and checks), one combined test ROM per
  version. Updated trainer teams (the review asked for them too) are a separate step, about 1-2 days more.

## 1. The mechanism (HoennB2)

### 1.1 What exists
After the Champion, `EncData_Load` (decomp `src/ov012/field_encount_st.c`) asks `HoennB2_ZoneEncID` (decomp
`src/hoennb2/resident/postgame_enc.c`) for the zone's encounter file instead of `GetZoneEncID`: when the zone's file has
a post-game twin, it gets the twin. The twins are ordinary a/1/2/7 files (`src/encounters[/ruby|/emerald]/NNNN_pg_*.s`)
written by `converter/gen_postgame_encounters.py` from `data/hoenn_postgame_encounters.json` (slot edits, a slot keeps its
levels); `b2tools/patches/postgame_encounters.py` puts the {file -> twin} pairs and the Pokédex area page's changed cells
into the resident pool (`gHoennB2PostgameEnc`). Everything that reads the loaded table follows it at once: grass, cave
floors, surfing, the three rods (`b2tools/patches/rods.py`), Feebas's other half, the DexNav's list and hidden Pokémon
(`dexnav.c` builds its list from the loaded table).

### 1.2 The design: four tables per place
| | Birch's answer NO (and old saves) | YES |
|---|---|---|
| Before the Champion | today's Gen 3 table | **other-regions twin** = today's table + the option's slot edits |
| After the Champion | today's post-game twin | **other-regions + post-game twin** = the post-game twin + the same edits + the other version's new exclusives (`after_champion` in the draft) |

- **Data:** `data/hoenn_other_regions.json` (Sapphire) and `data/ruby/`, `data/emerald/` copies that REPLACE its "maps",
  as the post-game file does; "files" gives each map's two new twin ids (`or`, `orpg`), fixed once given, shared by all
  versions; maps whose twins come out the same share an id. The draft is in that shape already (section 4).
- **Generator:** `converter/gen_other_regions.py`, a sibling of `gen_postgame_encounters.py` (same parse / twin / group
  code): the other-regions twin = the installed table + the edits; the both-twin = the installed post-game twin + the
  edits + `after_champion`. Checks (the draft checker's rules, section 4.1): no edit touches a slot the post-game twin
  edits, every Gen 3 species keeps a slot in each group, the DexNav and Habitat list limits, species allowed.
- **Decomp:** `HoennB2_ZoneEncID` becomes a four-way pick. The config grows from `{file, postgameFile}` to `{file,
  postgameFile, otherFile, bothFile}` (0xFFFF = none, so a place without an edit keeps its file) plus the option's flag
  id; `HoennB2_PostgameHabitat` takes three cell lists (post-game, other regions, both) and applies the one of the
  current state. About 40 lines of C in the same file, no new hook (EncData_Load already calls it).
- **Patch:** `b2tools/patches/postgame_encounters.py` generalised (or renamed `wild_sets.py`): the four-way pairs and
  three cell lists; its build checks stay (no zone header points at a twin, each twin has its size).
- **Files:** `b2tools/patches/encounters.py` appends new a/1/2/7 files only in Emerald builds today (Emerald's own caves,
  ids 135-139); it must allow that in every version (ids from the 18 Unova files no version uses first, then 140 up).

### 1.3 Every kind of encounter
| Kind | Hoenn has it | With the option |
|---|---|---|
| Tall grass, cave floors, desert sand, ash grass | yes | grass slots of the twin (12, 20/20/10/10/10/10/5/5/4/4/1/1) |
| Surfing | yes | surf slots (5, 60/30/5/4/1) |
| Old Rod | yes (rippling-fishing slots 0-1, `rods.c`) | **unchanged** in the draft: Magikarp everywhere, as in Gen 4 and Gen 5 |
| Good Rod | yes (rippling-fishing slots 2-4) | one slot: Finneon at sea, Basculin in fresh water |
| Super Rod | yes (fishing slots) | one or two slots: Finneon / Lumineon at sea, Basculin in fresh water, Alomomola by Luvdisc, Stunfisk in the Safari Zone |
| Rock Smash | yes, a script (`b2tools/patches/hm_free.py` `rock_smash_wild_asm`, its own copy of pokeruby's / pokeemerald's tables, not a/1/2/7) | the generator writes a second block per map, chosen by `FlagCheck` of the option's flag; the draft's `rock_smash` section (Dwebble, Roggenrola, Crustle) |
| Underwater (Dive) | yes, Underwater1/2's surf slots | surf slots of their twins (Alomomola, Tynamo). The DexNav underwater fix in progress (`ui_fixes.patch`) is not affected |
| Dark grass, shaking grass, rippling water (Black 2's) | no (rates 0) | nothing to do |
| DexNav hidden Pokémon | yes: the loaded table's land and surf species | automatic (the list comes from the loaded twin); search levels need room (section 3) |
| Feebas (Route 119) | yes, its own tiles (`feebas.py`) | unchanged: half its bites are Feebas, the other half reads the loaded table |
| Swarms | switched off (DECISIONS 2026-11-09) | stay off |
| Roamers, static Pokémon, Kecleon, gifts, legendaries | not table slots | unchanged |
| Altering Cave, Mirage Island's Wynaut | event places | unchanged in the draft (Mirage Island's sea is edited, its grass not) |

### 1.4 The limits
| Limit | Today | With the option | Verdict |
|---|---|---|---|
| Zones | every Hoenn zone exists | **no new zone**: twins are files, picked per file | none |
| a/1/2/7 files | 135 Black 2 files; Emerald appends 135-139; 18 Unova ids unused by any version | Sapphire 85 other-regions twins + 12 both-twins (97); Emerald 92 + 17 (109). Ids are shared by the versions (each installs its own content), so about 110 ids: the 18 free ones, then about 92 appended (up to about 232) | the file id field holds 13 bits (0x1FFF = none): fine |
| a/1/2/7 size | `build_rom.py` RESERVE[127] = 64 KB over Black 2's size; Emerald uses about 1.2 KB of it | a new file is 232 B (one table, used all year) + 8 B of the archive's file table: about 26 KB | fits. A twin for a map with **Deerling** may be 928 B (four seasons) so its form follows the season |
| The loaded table (EncData, 0xE8 B in RAM) | one table per zone | the same | none |
| Resident pool (16 KB, `tools/hoennb2/link_overlays.py` POOL_SIZE) | about 12.6 KB free (combined Emerald build, 2026-11-13 log: pool next 0x220282c of 0x2205960) | pairs ~0.8 KB + three cell lists ~2.2 KB + the DexNav's second species list ~0.25 KB | fits; re-measure on the next combined build (later features also use the pool) |
| DexNav icons a zone | 16 KB sub OBJ VRAM: (icons + 1) KB + 2.5 KB, so **12 icons at most** (`dexnav_check.py`); 11 today (Emerald's Safari Zone) | the checker keeps every zone at 12 or fewer in all four states. Routes 102, 110, 114, 117-121 and 123 are at exactly 12 in the draft | hard limit, checked |
| Habitat list pages (a/2/9/6) | 30 Pokémon a page at most (`HLIST_MAX`); the archive is kept at Black 2's size, 19,144 B of pages, Hoenn uses 11,556 B (Emerald) | one page set with the new Pokémon marked (section 3.3), about +4 KB | fits; the 30 a page must be checked (Emerald's Safari Zone is the place to watch) |
| Fixed sizes that move the ROM layout | a/0/0/2's fixed text slots (`text.py`: slot 54 = the intro text), a/1/2/7's file table | slot 54 grows once (section 2); a/1/2/7 gains files inside its reserve | layout moves once: base savestates remade (`make_states.py`); saves unaffected |

### 1.5 Alternative considered: slot edits in memory
Instead of twin files, the build could store only the edits (map file, slot, species, form: about 6 B each, ~3 KB a
version) and a new resident function would change the loaded table right after `EncData_Load` when the option is on.
No a/1/2/7 growth and the post-game combination comes for free (edits on top of whichever file loaded). It is what
PearlB2 does (section 6). Not recommended for HoennB2 because the twin route is proven here (generator, checks, area
page cells, DexNav counts), every table can be read back from the ROM by a checker, and the archive has room. Keep it as
the fallback if a/1/2/7 or the pool runs short.

## 2. Where the option lives

### 2.1 Storage: a saved event flag
The options u16 is full: bits 0-10 are Black 2's own, 11 Fairy, 12 the classic split, 13 the music, 14 the sprites, 15
the seasons (`notes/FAIRY.md`). So the answer is a new saved event flag, `FLAG_OTHER_REGIONS` (a free id claimed with
`converter/gen_story_ids.py --claim`, as `FLAG_POKE_FOLLOWER` 2563 was), set through `Intro_SetConfigBit` with an
argument >= 16, exactly as the Exp. Share (`FLAG_EXP_SHARE_ON` 2058) and the follower questions do. Clear = today's
game, so every old save starts with it off.

### 2.2 The question (Birch's eighth)
After the follower question, as the last one. Text file 0054 (`src/text/overrides_fairy.json` / a new
`overrides_other_regions.json`):
> **26** "Before you go, I have *eight* quick questions for you. ..." (was "seven"; same length)
>
> **36** "*Seventh*... your partner! ..." (was "And last...")
>
> **37 (new)** And last... a discovery of mine! / Pokémon from faraway regions, like Sinnoh and Unova, have been
> turning up all over Hoenn! / Would you like to meet them on your adventure? — YES = `FLAG_OTHER_REGIONS` set, NO = clear

As it will sit in the box (36 characters a line at most, like today's longest line):
```
And last... a discovery of mine!{be01}\nPokémon from faraway regions, like\nSinnoh and Unova,{be00}\nhave been turning up all over Hoenn!{be01}\nWould you like to meet them\non your adventure?{be01}
```
Alternative wording, closer to his field research: "And last... my fieldwork! / Lately I've been finding Pokémon
from Sinnoh and Unova living right here in Hoenn! / Would you like to meet them on your adventure?". Cursor on YES like
the others; B = NO.

**Room.**
- Text: slot 54 is Black 2's size + 1/16 + 64 B + 512 B (the sixth question) + 128 B (the seventh) (`b2tools/patches/text.py`
  SLOT_EXTRA). The new line is about 150 characters, roughly 320 B: raise it by 384 B. That moves the system texts after 54
  once (base savestates remade), as the sixth question did.
- Intro script: full. `fairy.py intro_script` packs seven questions into script 9 + the dead FAREWELL (20 of 21 entries),
  script 10 RIVAL_NAMED (14 of 14) and script 11 RENAME_RIVAL (4 of 4); no dead script is left in ov294 (decomp
  `src/ov294/intro_script.c`: RENAME_PLAYER is live).
  - Recommended: PearlB2's way (its `pearl_intro.py` rebuilds the farewell script with all questions in a generated array
    and points `sScripts[12]` at it), but in HoennB2's resident section rather than ITCM (Emerald's ITCM is nearly full).
    Script 10's tail and script 11 become one generated array of about 18 entries (~430 B) in the pool; the patch changes
    the one `sScripts[11]` pointer (data, no code; the resident section is loaded at boot, before the intro).
  - With that, a ninth question later costs only its text.
- Tests: mashing A, and B on each question (the YES_NO entries read only the entries after them in their own script, the
  reason the sixth/seventh layout needed care).

### 2.3 Old saves and changing one's mind
Recommended: **a second lab worker in Professor Birch's Lab** (all versions), next to the follower aide (Gen 3 tile
(3,10); `notes/FOLLOWERS.md`), the same pattern, its lines as new rows of text 0625 (after the follower aide's 38-43 and
the post-game starter lines). Flag clear:
> "Have you heard? Pokémon from faraway regions, like Sinnoh and Unova, have been spotted all over Hoenn! Professor
> Birch is studying them. Would you like to meet them on your journey?" YES: "Great! Keep your eyes open in tall grass,
> in caves and out on the water!" NO: "Oh, OK. Come back if you change your mind!"

Flag set:
> "Pokémon from faraway regions live all over Hoenn now. Should only Hoenn's own Pokémon appear again?" YES: "All right!
> Only Hoenn's own Pokémon from now on. The ones you caught stay with you, of course." NO: "Happy hunting!"

The change shows from the next area the player walks into (the table is loaded on each zone change; the lab has no wild
Pokémon). Other ways (open question 5): a one-time question when an old save is continued (needs a new hook on Continue
and a second "asked" flag), or new games only.

## 3. The DexNav and the Pokédex

### 3.1 DexNav
| Part | What changes | Cost |
|---|---|---|
| The list of the place | nothing: `HoennB2_DexNav_BuildList` reads the loaded table, so it shows the new species when the option is on, and only then | none |
| Snapshot and icon places (`dexnav_snapshots.py`, `data/dexnav_snapshots.json`) | the snapshot is per base file (`dexnav_screen.c` asks `GetZoneEncID`), so twins share it; `counts_built` must take the largest count over all four tables (it already does it for the post-game twin) | ~20 lines; some small maps may need more icon places on their own tiles (the build names them) |
| Budgets (`dexnav_check.py`) | the 12-icon limit over all four tables; characters / palettes unchanged (the snapshot is the same) | checked by the draft checker already |
| Search levels (saved) | a byte per species in the Dream Radar block's spare bytes: 230 at most, 220 used (`patches/dexnav.py` SAVE_MAX, EXTRAS append-only). The draft needs ~107 new species in Sapphire, ~115 in Emerald | a **second array** of 128 B: recommended the free tail of block 0x47 after the Pokéblocks (+844..+995, 152 B; `notes/CONTESTS.md`), with its own layout byte as the first array has (old saves read 0); to confirm with the berry study's save scan that nothing else claimed it. Fallback: the Join Avenue block, or no saved level for the new species (their Search Level stays 0, the search still works). `save_order()`'s "append them to EXTRAS" assert must learn the second list. ~50 lines C + Python |
| Tutorial | Route 101's Poochyena: the draft keeps Poochyena on Route 101 (6 %) | none |
| Found / Hidden views | Black 2's types, abilities (hidden ones too) and egg moves exist for every species | none |

### 3.2 Pokédex AREA page
The page reads each species' habitat file (a/1/7/6, built by `hoenn_pokedex.habitat()` from Hoenn's tables: every
Gen 4/5 species is "area unknown" today) and then `HoennB2_PostgameHabitat` overwrites the changed cells after the
Champion. With three cell lists (post-game / other regions / both) the page shows the new species' places only when the
option is on. Rule kept by the draft: every Gen 3 species keeps a slot in every group it had, so no Gen 3 species' cells
change; only the new species get cells (~250 a state in Sapphire, 4 B each). Cost: ~30 lines C, ~50 lines Python.

### 3.3 Habitat list (the HABITAT button, after the National Dex)
Pages a/2/9/6 are one per place (57), at most 30 Pokémon, counted for the seen / caught stamps. Recommended: one page set
holding both, the new Pokémon marked in one of each entry's 14 spare bytes, and the page reads in ov302
`zukan_common.c` (its `GFL_ArcToolRead(arc, areaFile, &file)` calls, decompiled, source-built) going through a small
resident filter that drops marked entries (and lowers the count) when the option is off. Same-size call changes, ~40
lines. Two separate page sets would not fit a/2/9/6's fixed size (2 x ~15 KB against 19 KB) without growing it.
Simplest fallback: the Habitat list shows only Hoenn's own Pokémon (a small inaccuracy with the option on).

### 3.4 The Hoenn Pokédex and catching a Gen 4/5 Pokémon before the National Dex
Checked in the decomp and in `b2tools/patches/hoenn_dex.py`:
- **The regional list** keeps only species whose regional number (a/0/1/6 file 709) is not 999, and every Gen 4/5
  species is 999. Its count is "the last seen or caught regional entry + 1", so a caught Gen 4/5 Pokémon never changes it.
- **PearlB2's crash** (and HoennB2's v15.2 one) was that count being 0 (nothing regional seen), which wraps to 0xFFFF in
  ov299. It needs a player with no Hoenn Pokémon seen when the Pokédex opens. Here the starter (always Hoenn's) and
  Birch's Poochyena are seen before the Pokédex is given, in every version, so the count is at least 1 with the option
  on too.
- **Every regional count** (`PokeDex_GetSeenNoUnova`, `PokeDex_GetCaughtNoUnova`, the "permissive" ones, Birch's rating
  `PokeDex_GetEvaluationParams`, the start menu, the diploma checks) filters by the same table: Gen 4/5 catches don't count.
- **The capture screen** (ov297 `zukan_toroku.c` -> ov296 `zukan_info.c`): in regional mode a 999 species prints Black 2's
  no-number label instead of a number (Black 2's own path). HoennB2's page-2 flip only acts on species 1-386, so a
  Gen 4/5 Pokémon shows Black 2's own entry text on one page.
- **The list cursor:** catching doesn't set the "last species"; `ZukanCommon_SelectSeen` falls back to the first seen
  regional species when the last one isn't in the list.
- **Already happening today:** Roserade, Gallade, Froslass, Dusknoir, Probopass, Magnezone and Rhyperior can be evolved
  before the National Dex (`evo_items_check.py`), so caught non-regional species before the National Dex are not new.
  What is new: a wild catch of one (the capture-screen path above).
- So: no count or screen should break. The test list (section 5.4) still plays it through, because PearlB2 found its
  crash only on screen.

## 4. Species choice

### 4.1 Rules (checked by `work/agents/other_regions/check_draft.py`)
- Gen 4 and Gen 5 only (387-649). Never: legendaries and mythicals (480-494, 638-649), the six starters (387-395,
  495-503: open question 3), fossils (Cranidos, Shieldon, Tirtouga, Archen), Zorua and Zoroark (event Pokémon in Gen 5).
- 1-3 new species an area (4 in the desert and Route 119, Hoenn's biggest places), about 20-30 % of that kind of
  encounter (grass 20-28 %, surfing 30 %, Good Rod 20 %, Super Rod 15-19 %, quieter in special places: Underwater 6 %,
  Sootopolis rods only, Lilycove's and the Horsea routes' Super Rod 4 %).
- A new Pokémon takes over a Gen 3 slot **and keeps its levels**, so it comes in at the level of the Pokémon it stands in
  for (levels already on the Exp. Share curve). Every Gen 3 species keeps at least one slot in each group it had (land,
  surf, the rods together, Rock Smash): nothing disappears, a few get rarer (e.g. Golbat in Victory Road 1F 25 -> 5 %,
  Poochyena on Route 101 10 -> 6 %).
- No slot the post-game twin edits is touched, so the both-table is simply post-game + other regions.
- The DexNav limit: at most 12 icons a zone in all four states.
- Habitat and type: Unova's forest bugs in Petalburg Woods, the desert Pokémon in the desert, ice Pokémon in Shoal Cave,
  ghosts on Mt. Pyre, the power plant's Klink / Joltik / Rotom in New Mauville, the Great Marsh's Skorupi / Croagunk /
  Carnivine and Unova's savanna Bouffalant / Blitzle in the Safari Zone, West Sea Shellos on the western sea and East Sea
  Shellos on the eastern.
- Families spread like Hoenn's own (Zigzagoon early, Linoone later): base forms early, middle forms wild further on, so
  every line can be finished. Rare picks (1-5 %): Gible, Axew (beside Bagon), Deino, Larvesta, Riolu, Spiritomb, Rotom,
  Druddigon, Audino, Cryogonal.

### 4.2 Evolutions in Hoenn (Black 2's methods, our `data/trade_evos.json`)
| Method | Species in the draft | In Hoenn |
|---|---|---|
| Level | most | yes |
| Level, trade in Gen 5 | Boldore -> Gigalith, Gurdurr -> Conkeldurr | yes: level 35 (`trade_evos.json`) |
| Friendship | Buneary, Woobat, Swadloon, Budew (day), Chingling (night), Riolu (day) | yes (Black 2's day/night by the DS clock) |
| Female only | Combee -> Vespiquen, Burmy -> Wormadam (male: Mothim) | yes |
| Species in party | Karrablast + Shelmet (both on Route 120, so either can evolve) | yes (`trade_evos.json`) |
| Leaf / Fire / Water / Thunder Stone | Pansage (Leaf: Route 119), Pansear (Fire: Fiery Path), Panpour (Water: Abandoned Ship), Eelektrik (Thunder: New Mauville) | yes: one ball each + the PWT's BP clerk (3 BP) |
| Moon Stone | Munna | yes: Meteor Falls ball, Lunatone holds one 5 % |
| Sun Stone | Petilil (Sapphire), Cottonee (Ruby) | **only one in Sapphire / Ruby** (Mossdeep Space Center); Gloom -> Bellossom wants it too. Recommended: add the Sun Stone (and the Moon Stone) to the Lilycove Dept. Store 3F evolution counter (`trade_evos.json` "shop") |
| Shiny / Dusk / Dawn / Oval Stone | Minccino -> Cinccino, Lampent -> Chandelure | yes: Lilycove 3F |
| Razor Claw / Razor Fang | none in the draft (Sneasel, Gligar are Gen 2) | BP only |
| Magnetic field | (Magnezone, Probopass: Gen 3 species) | yes: New Mauville (`notes/SPECIAL_ZONES.md`) |
| Knows a move | (Bonsly, Mime Jr.: not in the draft) | - |
| Mantyke + Remoraid | not in Sapphire / Ruby (no Remoraid) | Emerald only (Remoraid is in its Safari Zone extension) |

`check_draft.py` follows Black 2's evolution table from the draft's species and Hoenn's own: **189 of the 208 allowed Gen
4/5 species** can be had in Sapphire with the option. Not reached: Gen 4 evolutions of Gen 1/2 species Hoenn lacks
(Mismagius, Honchkrow, Weavile, Lickilicky, Tangrowth, Electivire, Magmortar, Togekiss, Yanmega, Leafeon, Glaceon,
Gliscor, Mamoswine, Porygon-Z: a "Kanto / Johto" extension could add their Gen 1/2 forms), the babies whose adults are not
Hoenn's (Bonsly, Mime Jr., Happiny, Munchlax: optional, rare) and Mantyke.

### 4.3 Version pairs
Sapphire takes White's and Pearl's side, Ruby Black's and Diamond's (Blue-Striped Basculin is White's, Red-Striped
Black's: a colour match). Emerald has both, as it has Seedot and Lotad.

| Sapphire | Ruby | Where (draft) |
|---|---|---|
| Glameow | Stunky | Route 114 (the Seviper / Zangoose route); after the Champion the other one on Route 113 |
| Throh | Sawk | Route 112, Victory Road B1F |
| Solosis | Gothita | Route 115 |
| Vullaby | Rufflet | Mt. Pyre's slopes |
| Petilil | Cottonee | Route 104 |
| Basculin (Blue) | Basculin (Red) | rivers, ponds, rods (Route 114's river gets the other form after the Champion) |

After the Champion each version gets the other's in some of these slots (`after_champion`), the same rule as the Gen 3
post-game twins (DECISIONS 2026-11-09). `other_regions_ruby.json` is Sapphire's with the pairs swapped and passes the
checker against Ruby's own tables and post-game slots.

### 4.4 The Sapphire draft
`data/drafts/other_regions_sapphire.json`: 85 maps (each table file once; shared files noted), 102 species before the
Champion (31 Gen 4, 71 Gen 5) and 5 more after it. Appendix A has every area. Highlights:
- Route 101 Lillipup and Bidoof; Route 102 Kricketot, Panpour, Tympole in the pond; Route 103 Patrat, Purrloin; Route
  104 Starly, Petilil, Ducklett; Petalburg Woods Sewaddle, Venipede, Burmy; Route 116 Pidove, Buneary, Minccino;
  Rusturf Tunnel Drilbur and Timburr; Granite Cave Woobat, Roggenrola, Ferroseed.
- Route 110 Shinx and Pachirisu beside Plusle and Minun; Route 117 Budew beside Roselia, Combee, Trubbish; New Mauville
  Klink, Joltik, Rotom; the desert Sandile, Maractus, Hippopotas and a rare Gible; Fiery Path Heatmor, Durant, a rare
  Larvesta; Route 113's ash Snover, Pawniard; Jagged Pass Pansear, Mienfoo, Riolu; Meteor Falls Woobat, Elgyem, Axew.
- Route 118 Luxio, Herdier; Route 119 Pansage, Chatot, Emolga, Buizel; Route 120 Karrablast, Shelmet, Foongus; Mt. Pyre
  Litwick, Yamask, Spiritomb, Drifloon, Vullaby, Chingling, Bronzor; the Safari Zone Bouffalant, Skorupi, Blitzle,
  Deerling, Croagunk, Carnivine, Palpitoad, Stunfisk.
- The sea: Shellos, Ducklett, Frillish, Alomomola surfing; Finneon and Lumineon on the Good / Super Rods; Shoal Cave
  Vanillite, Cubchoo, Cryogonal; Seafloor Cavern and Cave of Origin Boldore, Swoobat, Golett; Victory Road Boldore,
  Gurdurr, Excadrill, Fraxure, Mienfoo, Throh, Druddigon, Deino; Sky Pillar Bronzong, Golurk, Sigilyph.
- Left as they are: Altering Cave, Mirage Island's grass, the Old Rod, a few zones' water where the DexNav is at its 12
  icons ("unchanged" in the file).

### 4.5 Ruby and Emerald
- **Ruby:** the same slots and species, the pairs swapped (`other_regions_ruby.json`, checker OK).
- **Emerald:** drafted from its own tables (pokeemerald's slots differ in places). Running Sapphire's plan against
  Emerald's tables, only three maps need other slots: Route 116 (Emerald's Abra sits in a slot the draft takes), Route 117
  and Mt. Pyre's slopes (Emerald's post-game slots 1 and 3). Both members of each pair go in (Glameow and Stunky on Route
  114, Throh and Sawk on Route 112, ...). Emerald's own places: Mirage Tower (Sigilyph, Golett), Desert Underpass,
  post-game (Gabite, Hippowdon), Magma Hideout (Heatmor, Darumaka), Meteor Falls' Steven's room (Deino, Axew), Emerald's
  Safari Zone extension (Mantyke on the sea instead, since Remoraid is there), Artisan Cave left as Smeargle's.
- Each version's DexNav and Habitat list limits are checked separately (Emerald's post-game twins differ).

### 4.6 Levels and experience
Levels are the slots' own, so the Exp. Share curve's level plan holds. Experience per battle shifts a little: Black 2's
Gen 4/5 base experience values differ from the Gen 3 species they replace (`data/level_scaling.json` assumed Gen 3
species), usually by a few points; Audino (1 % on Route 113) gives far more, as in Gen 5. Worth one re-run of
`converter/level_scaling.py`'s player model with the option's tables to see the gap before release (no change planned).

## 5. Effort, risks and the work plan

### 5.1 Effort (agent time; no new art)
| Piece | Size |
|---|---|
| Data: finish Sapphire (the user's answers), derive Ruby, draft Emerald with the checker | ~0.5 day |
| `converter/gen_other_regions.py` + data files + `encounters.py` appends in every version | ~0.5 day |
| Decomp: four-way `HoennB2_ZoneEncID`, three cell lists; the Habitat list filter; the DexNav's second search-level array | ~0.5 day |
| Patches: wild sets (pairs, cells), DexNav counts and save order, Rock Smash blocks, the intro (question array in the resident pool, text slot), the lab worker (script, text, object) | ~0.5-1 day |
| Evolution items (Sun / Moon Stone at Lilycove 3F), `gen_docs.py` wild-Pokémon pages per answer, README / Hackdex (memory: docs on publish) | ~0.25 day |
| Tests on one combined ROM per version | ~0.5-1 day |
| Optional: updated trainer teams (section 7) | +1-2 days |

### 5.2 Risks
- **The intro script.** No room left; moving its tail into a resident array is the one new piece of risk (a wrong entry
  hangs the intro). Mitigation: the array is generated from the same list as today's, byte-compared with today's layout
  when the new question is left out, and played with A and with B.
- **Archive layout.** a/1/2/7 grows by its appended files and slot 54 grows once: old savestates break (tests only;
  `make_states.py`), real saves don't. `rom_layout_diff` must show only those changes.
- **Resident pool.** ~3 KB more of the ~12.6 KB measured free; measure again on the combined ROM.
- **DexNav VRAM.** 12 icons is a hard limit; over it the sub-screen's sprites would corrupt (an emulator may hide it). The
  checker and `dexnav_check.py` stop the build.
- **Hardware-only problems** (memory: DS hardware vs emulator): no new overlay, no new ITCM code. A wrong pointer in the
  config (pairs, cells) would be a bad read: run the bad-read watcher (`work/agents/v19_melon/w.py`) over zone changes
  (DexNav screen on), the AREA page and the Habitat list with the option on, and the usual melonDS cold boot.
- **Old saves.** The flag is clear, so their tables are byte-identical: check by reading the loaded table in RAM.
- **Followers.** 103 Gen 5 species have no walking sprite in Black 2; with the option more players will lead with one, and
  the next Pokémon with a sprite follows instead (today's rule, `notes/FOLLOWERS.md`). Worth a line in the release notes.
- **Balance.** Wild levels unchanged; see 4.6.

### 5.3 Work plan (memory: one combined test ROM)
1. The user answers the open questions (section 8) and approves Birch's and the lab worker's lines.
2. Data: Sapphire final, Ruby derived, Emerald drafted; `check_draft.py` OK in all three.
3. Code, offline, in one agent's worktree: generator, decomp, patches, intro, lab worker, docs; static checks (the
   generator's, `dexnav_check.py`, `evo_items_check.py`, a read-back checker of the built a/1/2/7 against the JSON like
   PearlB2's `encounters_check.py`).
4. The lead builds one Emerald test ROM, then S/R; the tests below on those ROMs, one emulator at a time.
5. Release builds, retest only the changes (memory: test only changes), docs, the user's go.

### 5.4 Test plan
Offline (no emulator): the draft checker (all versions, all four states), the generator's checks, `dexnav_check.py`,
`evo_items_check.py` (every new family reachable), the a/1/2/7 read-back checker (every zone's table in each state equals
the JSON), `rom_layout_diff` (only the expected archives), script_check / rooms_check as usual.

In game (DeSmuME, muted; RAM reads instead of long walks where possible):
1. New game: the eighth question's text and box, cursor on YES, B = NO, mashing A; the flag set / clear (RAM).
2. Zone tour, all four states: warp through every zone with wild Pokémon and read the loaded table (EventData + 0x38,
   PearlB2's `fish_shot.py` way) against the expected table: option off / on x before / after the Champion. This is the
   main proof and needs no battles.
3. Battles, option on: Route 101 grass (a Lillipup or Bidoof), surfing (Shellos), Old / Good / Super Rod on a sea route,
   Rock Smash on Route 111 (HOENN_TEST_RS, plus one real-rate rock: memory, test switches hide bugs), Underwater, a
   Safari Zone battle (Gen 3's Safari battle with a Gen 5 Pokémon), Route 119's Feebas tiles still Feebas.
4. DexNav, option on: Route 101's screen shows the new icons ("?" until seen), the tutorial's Poochyena still works, a
   search for a Gen 4/5 Pokémon -> its battle, its search level saved (save, Continue); a zone at 12 icons (Route 110).
   Option off: no new icons.
5. Pokédex before the National Dex (PearlB2's lesson): catch a Gen 4/5 Pokémon (registration screen, nickname, Box when
   the party is full), open the Pokédex (list, search, a Hoenn species' AREA page), the start menu's count, Birch's PC
   rating, the Trainer Card; save, Continue, open again.
6. After the Hall of Fame: the National Dex lists it; its AREA page shows Hoenn places with the option on and "area
   unknown" with it off; the Habitat list with and without.
7. Old save (v20.2 / v3.2): Continue = today's tables; the lab worker turns it on (next area: new tables), off again.
8. Bad-read watcher (DexNav across zone changes, AREA page, Habitat list) and a melonDS cold boot of all three.

## 6. PearlB2 (lighter; its code read, nothing changed)
- **What Sinnoh has already.** Pearl's own tables (its 183 encounter files, `work/pearl/encounters/`) hold 130 species
  in the regular slots: 46 Gen 1, 23 Gen 2, 31 Gen 3, 30 Gen 4; swarms and the (closed) Poké Radar slots 115 more
  (38 / 32 / 30 / 15), the GBA slots 81 (32 / 15 / 16 / 18). Sinnoh already mixes Generations 1-4, so Rowan's option means
  **Gen 5 (Unova) species** only.
- **Rowan's question.** `b2tools/patches/pearl_intro.py` already builds the farewell script from a list (`QUESTIONS`, the
  generated `kRowanFarewell` in ITCM, `sScripts[12]` pointing at it): one more tuple and a new flag in `pearl_ids.py`
  (as `PFLAG_POKE_FOLLOWER`). Text file 54 is 4,316 of Black 2's 4,684 B today (measured with `measure_text()`), so a
  short line fits: "Pokémon from faraway Unova now live in Sinnoh too. Will you meet them?" and "five questions" ->
  "six". Its ITCM was full for the follower (moved to the resident section), so the generated script may have to move too.
- **The tables.** PearlB2's files are Black 2 tables 135 + N, four tables each (morning, day, night, rods), 256 KB
  reserve; twins as in HoennB2 would double ~170 KB. So the other way fits better: its one encounter hook
  (`PearlB2_Roamers_GenWilds` -> `PearlB2_Wild_ReplaceSlots`, which already does the swarms and the Great Marsh) gets a
  third list like `PearlB2_Wild_PostGameSlots` (zone, group, slot, own species -> new species and form), applied
  always when the flag is set (no half-time roll), matched by the own species so all three time-of-day tables follow;
  the rods through `src/code/rods.c` (as Feebas's `PearlB2_Wild_FeebasSlot`). Honey trees (Unova's bugs) and the
  Hideaways' Hidden Grottos (Audino, Deino) are optional extras.
- **Pokédex.** Pearl's 151 / Platinum's 210 regional numbers leave Gen 5 at 999, as Hoenn's do; the starter is Sinnoh's,
  so the 0xFFFF case can't arise. `sinnoh_pokedex.py`'s AREA page and Habitat list need the same option-aware cells.
- **Version pairs.** Pearl like Sapphire (White's side), Diamond like Ruby (Black's), Platinum both.
- **Examples.**

| Place | Pearl's Pokémon today (its regular slots, from `work/pearl/encounters`) | + Gen 5 |
|---|---|---|
| Route 201 | Starly, Bidoof | Patrat, Lillipup |
| Oreburgh Gate / Mine | Geodude, Zubat, Onix | Roggenrola, Woobat, Drilbur, Timburr |
| Eterna Forest | Wurmple, Cascoon, Dustox, Budew, Buneary, Misdreavus | Sewaddle, Karrablast, Shelmet, Foongus |
| Route 205 (south) | Buizel, Shellos, Bidoof, Pachirisu; the sea's Tentacool, Wingull ... | Petilil (Pearl) / Cottonee (Diamond), Basculin |
| Valley Windworks | Buizel, Pachirisu, Shellos, Bidoof | Emolga, Tynamo |
| Great Marsh | Wooper, Quagsire, Bibarel, Budew, Starly, Marill, Azurill, Hoothoot ... | Stunfisk, Tympole, Palpitoad |
| Route 213 | Buizel, Floatzel, Shellos, Wingull, Tentacool, Remoraid ... | Frillish, Alomomola |
| Routes 216-217 | Snover, Sneasel, Meditite, Machoke, Zubat, Noctowl | Cubchoo, Vanillite, Cryogonal |
| Iron Island | Geodude, Graveler, Onix, Golbat | Klink, Pawniard, Durant |
| Victory Road | Machoke, Graveler, Medicham, Golbat, Onix, Steelix | Druddigon, Deino |
| Stark Mountain | Numel, Camerupt, Rhyhorn, Rhydon, Graveler, Skarmory, Banette ... | Heatmor, Larvesta |
| Route 228 (desert) | Cacnea, Cacturne, Hippowdon, Rhydon, Diglett, Dugtrio ... | Sandile, Maractus, Sigilyph |

## 7. Updated trainer teams (the review's second ask; open question 4)
The review (13:36-15:25) asks for Gym and Elite Four teams with newer Pokémon too (its examples: Glacia's two Sealeo
and Phoebe's two Dusclops -> Mamoswine, Spiritomb, Chandelure or Dusknoir), as a start option or a separate patch, and
(20:31-20:47) newer Pokémon "even as optional or postgame content".

**How it would work.** Black 2 reads a trainer's party in one place: decomp `src/system/tr_tool.c`
`TrainerData_ReadTrainerData` / `TrainerData_ReadParty` (a/0/9/1 and a/0/9/2 by trainer id). A HoennB2 branch there
reads an alternate party file when the flag is set and the trainer has one. Keeping each trainer's team size and party
format (custom moves, items) means only a/0/9/2 gets alternate files (its RESERVE is 32 KB; ~13-45 parties of ~110 B fit),
a/0/9/1 stays. Moves and held items need choosing per Pokémon (Black 2's learnsets at that level; Emerald's leaders
have custom sets). Data: `converter/gen_trainers.py` would read a second party list.

**Example (Emerald, first battles)** — `data/drafts/other_regions_emerald_teams.json`. Each keeps their type, team size,
order, levels and their best-known Pokémon; bold = new. Levels are HoennB2's (on the curve).

| Trainer | Team | Notes |
|---|---|---|
| Roxanne (Rock) | Geodude 12, **Roggenrola** 12, Nosepass 15 | option: Dwebble |
| Brawly (Fighting) | **Timburr** 16, Meditite 16, Makuhita 19 | options: Riolu, Scraggy, Croagunk |
| Wattson (Electric) | **Rotom** 20, Electrike 20, Magneton 22, Manectric 24 | Rotom for Voltorb (New Mauville's old appliances); options: Emolga, Joltik, Luxio |
| Flannery (Fire) | Numel 24, **Darumaka** 24, Camerupt 27, Torkoal 31 | options: Heatmor, Litwick |
| Norman (Normal) | **Herdier** 28, Vigoroth 28, **Cinccino** 31, Slaking 33 | options: Staravia, Bibarel, Watchog |
| Winona (Flying) | Swablu 31, Tropius 31, **Swanna** 32, Skarmory 33, Altaria 35 | options: Tranquill, Chatot, Drifblim |
| Tate & Liza (Psychic) | **Bronzong** 45, **Sigilyph** 45, Lunatone 46, Solrock 46 | options: Reuniclus, Gothitelle, Musharna |
| Juan (Water) | **Alomomola** 45, Whiscash 45, **Floatzel** 47, Crawdaunt 47, Kingdra 51 | options: Gastrodon, Lumineon, Seismitoad |
| Sidney (Dark) | Mightyena 51, Shiftry 53, **Krookodile** 51, **Scrafty** 53, Absol 54 | options: Honchkrow, Weavile, Drapion, Zoroark |
| Phoebe (Ghost) | **Chandelure** 53, Banette 54, Sableye 55, **Spiritomb** 54, **Dusknoir** 56 | the review's picks |
| Glacia (Ice) | **Mamoswine** 55, **Froslass** 55, **Abomasnow** 57, Glalie 57, Walrein 59 | options: Weavile, Beartic, Vanilluxe |
| Drake (Dragon) | **Haxorus** 57, Altaria 60, Kingdra 59, **Garchomp** 59, Salamence 61 | or keep Flygon; options: Druddigon, Zweilous |
| Wallace (Champion) | Wailord 63, **Jellicent** 61, Ludicolo 62, **Gastrodon** 62, Gyarados 62, Milotic 64 | options: Seismitoad, Carracosta |

Sapphire / Ruby would follow the same rule for their own leaders (Wallace as the 8th Gym, Steven as Champion), and
Emerald's rematch teams too.

**The level curve.** The reviewer found the curve uneven with the party-wide Exp. Share (over-levelled by Norman, harder
by the 7th Gym). Updated teams keep every level, so they do not change that curve. They do change strength: by base
stats the early Gyms stay within a few % (Roxanne -2 %, Brawly 0, Flannery +4, Norman +3, Winona +2), Wattson +12 %
(Rotom), and the late fights get harder: Juan +10 %, Phoebe +8, Glacia +9, Drake +8 (Gen 4/5 final forms replacing Gen 3
middle forms: Sealeo, Dusclops, Shelgon). So they would make the second half's jump a bit steeper, not smoother. No
difficulty change is designed here.

## 8. Open questions for the user
1. **How many new Pokémon in each area?**
   (a) 1-3 kinds, about a quarter of the encounters (the draft) — **recommended**: Hoenn still feels like Hoenn.
   (b) Fewer: 1-2 kinds, about 10-15 %.
   (c) More: 3-5 kinds, about 40-50 % (a real mix; more zones hit the DexNav's 12-icon limit).
2. **Grass only, or everywhere?**
   (a) Everywhere: grass, caves, surfing, the Good and Super Rods, Rock Smash, underwater; the Old Rod stays Magikarp —
   **recommended**.
   (b) Land only (grass and caves).
   (c) Land and surfing, no fishing.
3. **The Gen 4 and Gen 5 starters?**
   (a) Not in the wild; after the Champion Birch offers them, one of each region's three (as he offers the Hoenn ones and
   Emerald's Johto ones) — **recommended**.
   (b) Left out completely.
   (c) Very rare in the wild (1 %) in fitting places.
   (d) An early gift with the option on.
4. **Trainers too, or wild only?**
   (a) Wild only, as this plan — **recommended for this update**.
   (b) Wild plus updated teams for the Gym Leaders, Elite Four and Champion (section 7 shows what that looks like), maybe
   all trainers; behind the same Birch question, or a second one — recommended as the next update, behind the same
   question (one answer, "Pokémon from other regions", wild and leaders together).
   (c) A post-game-only variant: the new Pokémon (and/or new rematch teams) only after the Champion, for everyone or with
   the option.
5. **How do old saves turn it on?**
   (a) A worker in Birch's lab, who can also turn it off — **recommended** (the follower aide's pattern).
   (b) A one-time question when an old save is continued.
   (c) Not at all: new games only.
6. **Does the Hoenn Pokédex count them?**
   (a) No: the Hoenn Pokédex stays Gen 3's 202; the new ones are recorded and appear in the National Pokédex after the
   Champion — **recommended** (faithful, no count or screen risk).
   (b) Yes: numbers 203 and up in the Hoenn Pokédex (every count, Birch's rating and the diploma change; more work, more risk).
   (c) No, but with the option on Birch gives the National Pokédex earlier.
7. **Version pairs as drafted** (Sapphire = White's and Pearl's side: Glameow, Throh, Solosis, Vullaby, Petilil, Blue
   Basculin; Ruby the others; Emerald both)?
   (a) Yes — **recommended**. (b) Swapped. (c) No exclusives: both in every version.
8. **The rare ones** (Gible, Axew, Deino, Larvesta, Riolu, Spiritomb, Rotom, Druddigon):
   (a) Rare (1-5 %) where drafted — **recommended**. (b) Only after the Champion. (c) Left out.
9. **Birch's line**: the main wording (2.2) or the fieldwork alternative; and the lab worker's lines (2.3).

## As built (branch `other-regions`, 2026-11-22; offline, not yet built or played)
The user's answers (notes/DECISIONS.md, 2026-11-22): 1-3 kinds an area, about a quarter of the battles, everywhere but the
Old Rod; wild **and** the Gym Leaders', Elite Four's and Champion's teams, behind the same question; the Gen 4 / Gen 5
starters very rare in the wild, one fitting area each; Birch's "And last... a discovery of mine!" line; the rest as
recommended (the lab worker, on and off; the Hoenn Pokédex stays 202; version pairs and rare ones as drafted).
Worktree `~/HoennB2_other` (branch `other-regions` off main 9f677eaa); the decomp side on the decomp tree's branch
`other-regions` (commit 4a09f0c64 on hoennb2 529c40bfc), saved as `decomp_changes/other_regions_decomp.patch`.

### What it does
| Piece | Where |
|---|---|
| Birch's eighth question (text 0054 line 37, "eight quick questions", "Seventh... your partner!") | `src/text/overrides_other_regions.json` (our C only); `b2tools/patches/fairy.py` `intro_script(.., other=)`: script 10 ends with its text, script 11 is a 9-entry list in the resident pool (sScripts[11] points there): its YES/NO and "You're ready". Without the decomp patch or the follower question: the seven-question layout, byte for byte |
| The answer | saved flag `FLAG_OTHER_REGIONS` 2564 (`gen_story_ids.py --claim Emerald`; old saves: clear = today's game) |
| The text slot | `b2tools/patches/text.py`: slot 54 + 384 B more (with our C). Measured offline: 5,968 of 6,064 B (today 5,620 of 5,680) |
| The lab worker (old saves; on and off) | `data/story/other_regions/other_regions_aide.json` (+ `emerald/`: script 19), tile (10,11) (was (10,10) until 2026-12-04: the Aide stands there in the National Dex scene), the Aide's sprite; `src/field_scripts/0792_birch_lab.s` Script_OtherRegions (`#ifdef HOENN_OTHER_REGIONS`, set by `scripts.py` with our C); text 0625 rows 53-58 (Emerald 64-69), appended to `0625_birch_lab.txt` (lines to approve: below) |
| Wild data | `data/hoenn_other_regions.json` (Sapphire: "files", "maps", "teams"), `data/ruby/`, `data/emerald/` (replace "maps" and "teams") |
| Wild twins | `converter/gen_other_regions.py` -> `src/encounters[/ruby|/emerald]/NNNN_or_*.s` (with the answer) and `NNNN_orpg_*.s` (after the Champion): Sapphire 107 files, Ruby 59 of its own (48 shared), Emerald 48 (53 shared). Ids (`--allocate`, fixed): all appended, 140-253 (no Black 2 id: every free-looking one is still named by a Unova zone header Hoenn leaves in the table, e.g. zones 228/231/234/593-595 -> 31/33/36/77-79, and postgame_encounters.py refuses a twin a header names) |
| Appended files | `b2tools/patches/encounters.py` appends in every version now (gaps, e.g. Emerald's own 135-139 in Sapphire / Ruby, are empty tables); ~28 KB of a/1/2/7's 64 KB reserve |
| The pick | decomp `postgame_enc.c`: `gHoennB2WildSets` (replaces `gHoennB2PostgameEnc`), `HoennB2_ZoneEncID` four-way, `HoennB2_PostgameHabitat` per state; filled by `b2tools/patches/postgame_encounters.py` (`wild_sets()`, three cell lists) |
| Rock Smash | `b2tools/patches/hm_free.py`: a second block per map with edits (Granite Cave B2F, Victory Road B1F, Routes 111 / 114, the Safari Zone's north-east), picked by the flag; assembled offline |
| Leaders' teams | `data/hoenn_other_regions.json` "teams" -> `src/trainers/other_regions[/emerald]/NNNN_*.s` (copies of gen_trainers.py's sources, the same record line, size, levels, difficulty and held items, four moves each); `postgame_encounters.py` appends their parties to a/0/9/2 and checks each record equals the trainer's; decomp `tr_tool.c` TrainerData_ReadParty -> `HoennB2_TrainerPartyRead` (a same-size call change in arm9: the first arm9 call into the resident section; the layout check of the combined build proves it). Emerald: `emerald_rematch` jumps from that function's start to `EM_RmReadParty`, which reads through the same hook when no rematch is armed (fixed 2026-11-22: the v4.0 candidate's Leaders kept their own parties) |
| Teams | Sapphire / Ruby: Roxanne, Brawly, Wattson, Flannery, Norman, Winona, Wallace (8th Gym), Sidney, Phoebe, Glacia, Drake, Steven (Champion) = 12; Tate & Liza keep Solrock / Lunatone (one Pokémon each). Emerald: the 8 Leaders (Tate and Liza each), Juan, the Elite Four, Wallace = 14 (section 7's teams). Rematch tiers unchanged |
| Starters (1 % each) | Turtwig Petalburg Woods, Chimchar Route 112, Piplup Route 103, Snivy Route 116, Tepig Route 113, Oshawott Petalburg City's pond (surf); "starter" slots in the data, the generator refuses a starter anywhere else |
| Emerald's own places | Mirage Tower (Sigilyph, Golett), Desert Underpass (Gabite, Hippowdon; post-game), the Magma Hideout (Heatmor, Durant, Boldore), Steven's room in Meteor Falls (Fraxure, Beheeyem, Swoobat); both of each pair; Mantyke on Routes 124-127 / Mossdeep (1 %; Mantine with a Remoraid from the Safari Zone extension); the Safari Zone extension and Artisan Cave unchanged |
| DexNav | lists and hidden Pokémon follow the loaded table (no change); counts over all four tables (`dexnav_snapshots.py`); the new species have **no saved search level** (the save's 230 bytes hold 220): they search at level 0 (follow-up: a second array, section 3.1); Route 115's window moved two rows up (`data/dexnav_snapshots.json`, 9 land species on their own tiles) |
| Pokédex | the area page per state (above); the Habitat list (after the National Dex) still lists Hoenn's own Pokémon only (follow-up: section 3.3's filter); the Hoenn Pokédex unchanged |
| Items | Sun Stone and Moon Stone (Petilil / Cottonee, Munna; Sapphire had one Sun Stone) at the Lilycove Dept. Store 3F evolution counter **only with the option on** (user 2026-11-22): `data/trade_evos.json` "other_regions" = shop 72 (list file 78: the clerk's list + the two stones, `patches/trade_evos.py`), the clerk's script picks it by the flag (`b2tools/shops_rooms.py` -> 0398 Script_5, `#ifdef HOENN_OTHER_REGIONS`, the way Sapphire's bigger marts switch lists); its Fairy twin list file 77 (`patches/fairy.py`, `fairy.c` Fairy_ShopFile 78 -> 77: +12 B of ITCM). A NO keeps Gen 3's stock exactly |
| Other converters | `gen_encounters.py`, `gen_caves.py`, `gen_caves_emerald.py` never give a map a twin's id (`gen_other_regions.twin_file_ids`) |
| Test tools | `b2tools/make_states.py` presses A 126 times (8 questions; mashing A = YES, so remade base states have the other regions on); `b2tools/release_kit/mk_boot.py` takes an 11th argument, other yes\|no (default no) |

### Static checks run (all pass)
- `gen_other_regions.py --check` x 3 versions: the rules (Gen 4/5 only, no legendaries / fossils / Zorua, starters only in
  their 1 % slots, every Gen 3 species keeps a slot per group in both states, no post-game slot touched, DexNav icons <= 12
  in all four states), the trainers (type, size, moves and items exist), the files current.
- Every twin (214 files) and every party (26) assembled with clang as the patches do; twin sizes (Black 2's id = its size,
  appended = 232 B); each party's record equals its trainer's.
- `dexnav_check.py` x 3: 12 icons at most (15,872 of 16,384 B sub OBJ VRAM), snapshots fit (131 characters, Route 115 fixed).
- `evo_items_check.py --other-regions` x 3: no needed item without a source (Sapphire 423 species reachable, was 220).
- The Rock Smash script (file 1243) assembled with the new blocks (Sapphire 13,744 B, Emerald 14,800 B); Birch's lab script
  (0792) assembled for Sapphire and Emerald with HOENN_OTHER_REGIONS.
- The intro layout unit-tested on a stand-in ov294: 8 questions = 20 + 13 entries + 9 in the pool; 7 = today's.
- The decomp: both C files syntax-checked with clang (tr_tool.c's only errors are its own Nitro asm blocks, as the original's);
  `git apply --check` of the patch on today's hoennb2.

### Test plan (the combined test ROM of each version, Emerald first; DeSmuME, muted; one emulator at a time)
1. New game: the eight questions (texts, "eight", "Seventh", the box), cursor on YES, B = NO, mashing A; FLAG_OTHER_REGIONS
   (2564) set / clear in RAM; the intro ends as before ("You're ready", the truck).
2. Zone tour, the main proof: warp through every zone with wild Pokémon in four states (flag off / on x before / after the
   Champion: set 2400 and 2564 in RAM) and read the loaded table (EventData + 0x38, PearlB2's fish_shot.py way) against
   `gen_other_regions.py`'s files; off = today's table byte for byte.
3. Battles, flag on: Route 101 grass; surfing (Shellos); Old / Good / Super Rod on a sea route; Rock Smash on Route 111
   (HOENN_TEST_RS) and one real-rate rock; Underwater; a Safari Zone battle with a Gen 4/5 Pokémon (Gen 3's Safari battle);
   Route 119's Feebas tiles; a starter slot (force the slot by the RNG or RAM).
4. Leaders, flag on: Roxanne and one Elite Four member in each version (the party on screen = the alternate file; moves and
   items); Tate & Liza in Emerald (both alternate); flag off: today's parties; a rematch tier in Emerald unchanged.
5. DexNav, flag on: Route 101 (new icons, the tutorial's Poochyena), a search for a Gen 4/5 Pokémon -> battle (Search Level
   0), Route 110 / 115 (12 and 9 icons, Route 115's new window), Underwater; flag off: no new icons.
6. Pokédex before the National Dex (PearlB2's lesson): catch a Gen 4/5 Pokémon (the registration screen without a number,
   nickname, Box when full), open the Pokédex (list, search, a Hoenn species' AREA page), the start menu's count, Birch's
   rating, the Trainer Card; save, Continue. After the Hall of Fame: the National Dex lists it, its AREA page shows its
   Hoenn places with the flag, "area unknown" without.
7. The lab worker: an old save (v20.2 / v3.2) Continue = today's tables; talk: YES -> the next area has the new tables; talk
   again: off. Its tile and sprite in all three labs (Emerald's table layout).
8. Bad-read watcher over the DexNav across zone changes, the AREA page and a leader battle with the flag; melonDS cold boot.
9. Lilycove 3F, the evolution-item clerk: with the flag, Sun and Moon Stones on sale (Fairy on and off); without it, the list exactly as today; `evo_items_check.py --shop DIR` on the built files (lists 21, 79, 78, 77); a Petilil / Cottonee evolves.

### The lab worker's lines (text 0625; approved by the user 2026-11-22)
> "Have you heard? Pokémon from faraway regions, like Sinnoh and Unova, have been spotted all over Hoenn! The Prof is
> studying them. Would you like to meet them on your journey?" YES: "Great! Keep your eyes open in tall grass, in caves
> and on the water!" NO: "Oh, OK. Come back and see me if you change your mind!"
> On: "Pokémon from faraway regions live all over Hoenn now. Should only Hoenn's own Pokémon appear again?" YES: "All
> right! Only Hoenn's own Pokémon from now on. The ones you caught stay with you, of course!" NO: "Happy hunting, then!"

### Open, for the merge and the release
- `FLAG_OTHER_REGIONS` 2564 was claimed on this branch: if main claims ids from the Emerald reserve before the merge, rerun
  the claim there (ids must not collide).
- The decomp patch goes on hoennb2 at merge time (`git apply` or cherry-pick 4a09f0c64), then `decomp_build.py patch`.
- At release: gen_docs' wild-Pokémon pages per answer, the README / Hackdex lines, the release notes (memory: docs on
  publish); a note that 103 Gen 5 Pokémon have no walking sprite (the next party Pokémon follows).
- Follow-ups not in this branch (the user accepted these limits, 2026-11-22, notes/DECISIONS.md): the DexNav's search
  levels for the new species (a second save area), the Habitat list filter. Tate & Liza (Sapphire / Ruby) and Emerald's
  rematch teams stay as they are.

## Appendix A: every Sapphire area in the draft
Shares are of that kind of encounter (grass 100 %, surfing 100 %, each rod 100 %). "After the Champion also" = the
other version's exclusive added in the both-table.
| Area | New Pokémon and their share of that kind of encounter | Why there |
|---|---|---|
| Route 101 | grass/cave: Lillipup 14 %, Bidoof 10 % | Lillipup and Bidoof next to Zigzagoon; Poochyena (the DexNav tutorial) keeps 6 %. |
| Route 102 | grass/cave: Kricketot 15 %, Panpour 10 % / surfing: Tympole 30 % / Good Rod Basculin (Blue) 20 %; Super Rod Basculin (Blue) 15 % | Kricketot and Panpour in the grass, Tympole in the pond; Ralts, Lotad, Surskit kept. |
| Route 103 | grass/cave: Patrat 14 %, Purrloin 10 % / surfing: Shellos (West Sea) 30 % / Good Rod Finneon 20 %; Super Rod Finneon 15 %, Lumineon 4 % | Patrat and Purrloin; West Sea Shellos on the water. |
| Route 104 | grass/cave: Petilil 10 %, Starly 14 % / surfing: Ducklett 30 % / Good Rod Finneon 20 %; Super Rod Finneon 15 %, Lumineon 4 % | Starly beside Taillow, Petilil by the flower shop; Ducklett on the water. After the Champion also: Cottonee. |
| Petalburg Woods | grass/cave: Sewaddle 10 %, Venipede 5 %, Burmy 5 % | Unova's forest bugs (Sewaddle, Venipede) and Plant Cloak Burmy. |
| Petalburg City | surfing: Tympole 30 % / Good Rod Basculin (Blue) 20 %; Super Rod Basculin (Blue) 15 % | Tympole in the pond, Basculin on the rods. |
| Route 116 | grass/cave: Buneary 10 %, Pidove 10 %, Minccino 4 % | Pidove beside Taillow, Buneary, a rare Minccino beside Skitty. |
| Rusturf Tunnel | grass/cave: Drilbur 14 %, Timburr 10 % | the tunnel being dug: Drilbur and Timburr. |
| Granite Cave 1F | grass/cave: Woobat 10 %, Roggenrola 14 % | Woobat beside Zubat, Roggenrola beside Geodude. |
| Granite Cave B1F | grass/cave: Roggenrola 10 %, Woobat 10 %, Ferroseed 5 % | Woobat, Roggenrola, Ferroseed on the ceiling (post-game Mawile slots 9 and 11 untouched). |
| Granite Cave B2F | grass/cave: Roggenrola 10 %, Ferroseed 11 % / Rock Smash: Roggenrola 9 % | Roggenrola and Ferroseed; Rock Smash: Roggenrola 9 % (post-game Mawile slots untouched). |
| Granite Cave Stevens Room | grass/cave: Woobat 10 %, Roggenrola 14 % | as 1F: Woobat and Roggenrola. |
| Dewford Town | surfing: Shellos (West Sea) 30 % / Good Rod Finneon 20 %; Super Rod Finneon 15 %, Lumineon 4 % | West Sea Shellos surfing; Finneon (Good / Super Rod), Lumineon (Super Rod). |
| Slateport City | surfing: Shellos (West Sea) 30 % / Good Rod Finneon 20 %; Super Rod Finneon 15 %, Lumineon 4 % | West Sea Shellos surfing; Finneon (Good / Super Rod), Lumineon (Super Rod). |
| Route 105 | surfing: Shellos (West Sea) 30 % / Good Rod Finneon 20 %; Super Rod Finneon 15 %, Lumineon 4 % | West Sea Shellos surfing; Finneon (Good / Super Rod), Lumineon (Super Rod). |
| Route 106 | surfing: Shellos (West Sea) 30 % / Good Rod Finneon 20 %; Super Rod Finneon 15 %, Lumineon 4 % | West Sea Shellos surfing; Finneon (Good / Super Rod), Lumineon (Super Rod). |
| Route 107 | surfing: Shellos (West Sea) 30 % / Good Rod Finneon 20 %; Super Rod Finneon 15 %, Lumineon 4 % | West Sea Shellos surfing; Finneon (Good / Super Rod), Lumineon (Super Rod). |
| Route 108 | surfing: Shellos (West Sea) 30 % / Good Rod Finneon 20 %; Super Rod Finneon 15 %, Lumineon 4 % | West Sea Shellos surfing; Finneon (Good / Super Rod), Lumineon (Super Rod). |
| Route 109 | surfing: Shellos (West Sea) 30 % / Good Rod Finneon 20 %; Super Rod Finneon 15 %, Lumineon 4 % | West Sea Shellos surfing; Finneon (Good / Super Rod), Lumineon (Super Rod). |
| Route 110 | grass/cave: Shinx 15 %, Pachirisu 9 % / Good Rod Finneon 20 %; Super Rod Finneon 15 %, Lumineon 4 % | Shinx beside Electrike, Pachirisu beside Plusle and Minun (12 DexNav icons: water unchanged). |
| Route 117 | grass/cave: Trubbish 10 %, Budew 10 %, Combee 5 % / Good Rod Basculin (Blue) 20 %; Super Rod Basculin (Blue) 15 % | Budew beside Roselia, Combee among Volbeat and Illumise, Trubbish near Mauville (12 icons: pond unchanged). |
| New Mauville Entrance | grass/cave: Klink 14 %, Joltik 10 % | the power plant: Klink and Joltik. |
| New Mauville Inside | grass/cave: Klink 14 %, Joltik 10 %, Rotom 4 % | Klink, Joltik and Rotom (4 %); Electrode and Magneton kept at 1 %. |
| Route 111 | grass/cave: Sandile 10 %, Maractus 10 %, Hippopotas 5 %, Gible 1 % / Rock Smash: Dwebble 30 % / Good Rod Basculin (Blue) 20 %; Super Rod Basculin (Blue) 15 % | the desert: Sandile, Maractus, Hippopotas, a rare Gible (1 %); Rock Smash Dwebble; Basculin on the rods. |
| Route 112 | grass/cave: Darumaka 10 %, Throh 10 %, Scraggy 4 % | the mountain path: Darumaka, Throh (Sapphire; Sawk in Ruby), Scraggy. After the Champion also: Sawk. |
| Fiery Path | grass/cave: Heatmor 10 %, Durant 10 %, Larvesta 1 % | Heatmor hunting Durant, a rare Larvesta (1 %). |
| Route 113 | grass/cave: Snover 14 %, Pawniard 10 %, Audino 1 % | Snover in the ash that looks like snow, Pawniard beside Skarmory, a rare Audino (1 %). After the Champion also: Stunky. |
| Route 114 | grass/cave: Glameow 20 % / surfing: Basculin (Blue) 30 % / Rock Smash: Roggenrola 30 % / Good Rod Basculin (Blue) 20 %; Super Rod Basculin (Blue) 15 % | Glameow (Sapphire; Stunky in Ruby) on the Seviper/Zangoose route; Basculin in the river; Rock Smash Roggenrola (post-game slots 4, 7-10 untouched). After the Champion also: Basculin (Red). |
| Meteor Falls 1F 1R | grass/cave: Woobat 14 %, Elgyem 10 % / Good Rod Basculin (Blue) 20 %; Super Rod Basculin (Blue) 15 % | Woobat beside Zubat, Elgyem from the meteorites (post-game Solrock slots 6, 7 untouched). |
| Meteor Falls 1F 2R | grass/cave: Swoobat 14 %, Elgyem 9 % / Good Rod Basculin (Blue) 20 %; Super Rod Basculin (Blue) 15 % | Swoobat and Elgyem (post-game Solrock slots 4, 7 untouched). |
| Meteor Falls B1F 1R | grass/cave: Swoobat 14 %, Elgyem 9 % / Good Rod Basculin (Blue) 20 %; Super Rod Basculin (Blue) 15 % | as 1F_2R. |
| Meteor Falls B1F 2R | grass/cave: Axew 20 %, Elgyem 4 % / Good Rod Basculin (Blue) 20 %; Super Rod Basculin (Blue) 15 % | Axew in the dragon room beside Bagon (Bagon's slots kept), Elgyem. |
| Jagged Pass | grass/cave: Pansear 10 %, Mienfoo 10 %, Riolu 4 % | Pansear on the volcano, Mienfoo, a Riolu (4 %). |
| Route 115 | grass/cave: Munna 10 %, Staravia 10 %, Solosis 4 % / Good Rod Finneon 20 %; Super Rod Finneon 15 %, Lumineon 4 % | Munna (Jigglypuff's dreamy hill), Staravia beside Taillow and Swellow, Solosis (Sapphire; Gothita in Ruby). After the Champion also: Gothita. |
| Route 118 | grass/cave: Herdier 15 %, Luxio 10 % / surfing: Shellos (East Sea) 30 % / Good Rod Finneon 20 %; Super Rod Finneon 15 %, Lumineon 4 % | Luxio beside Manectric, Herdier beside Linoone; East Sea Shellos. |
| Route 119 | grass/cave: Pansage 10 %, Chatot 10 %, Emolga 5 % / surfing: Buizel 30 % / Good Rod Basculin (Blue) 20 %; Super Rod Basculin (Blue) 15 % | the jungle: Pansage (the Leaf Stone is on this route), Chatot beside Tropius, Emolga; Buizel in the river; Basculin on the rods (Feebas tiles untouched). |
| Route 120 | grass/cave: Karrablast 10 %, Shelmet 10 %, Foongus 5 % / Good Rod Basculin (Blue) 20 %; Super Rod Basculin (Blue) 15 % | the rainy marsh: Karrablast and Shelmet (both, so either evolves), Foongus (12 icons: pond unchanged). |
| Route 121 | grass/cave: Liepard 14 %, Watchog 10 % / Good Rod Finneon 20 %; Super Rod Finneon 15 %, Lumineon 4 % | Liepard and Watchog (12 icons: water unchanged). |
| Route 123 | grass/cave: Cherubi 14 %, Tranquill 10 % / Good Rod Finneon 20 %; Super Rod Finneon 15 %, Lumineon 4 % | Cherubi by the Berry Master, Tranquill (12 icons: water unchanged). |
| Route 122 | surfing: Frillish 30 % / Good Rod Finneon 20 %; Super Rod Finneon 15 %, Lumineon 4 % | Frillish around Mt. Pyre. |
| Mt. Pyre Exterior | grass/cave: Drifloon 10 %, Vullaby 14 % | Drifloon and Vullaby (Sapphire; Rufflet in Ruby) over the graves. After the Champion also: Rufflet. |
| Mt. Pyre 1F (+ Mt. Pyre 2F, Mt. Pyre 3F) | grass/cave: Litwick 14 %, Yamask 10 % | Litwick (candles) and Yamask (masks of the past); also 2F, 3F. |
| Mt. Pyre 4F (+ Mt. Pyre 5F, Mt. Pyre 6F) | grass/cave: Litwick 15 %, Yamask 10 %, Spiritomb 1 % | Litwick, Yamask, a rare Spiritomb (1 %); also 5F, 6F. |
| Mt. Pyre Summit | grass/cave: Chingling 14 %, Bronzor 10 % | Chingling beside Chimecho, Bronzor by the orbs. |
| Lilycove City | surfing: Shellos (East Sea) 30 % / Good Rod Finneon 20 %; Super Rod Lumineon 4 % | East Sea Shellos; Lumineon (Super Rod; Staryu kept). |
| Safari Zone Northwest | grass/cave: Bouffalant 15 %, Skorupi 10 % / surfing: Palpitoad 30 % / Super Rod Stunfisk 15 % | the savanna: Bouffalant, Skorupi (the Great Marsh's); Palpitoad in the pond; Stunfisk on the Super Rod. |
| Safari Zone Northeast | grass/cave: Blitzle 15 %, Deerling 10 % / Rock Smash: Dwebble 30 % | Blitzle and Deerling; Rock Smash Dwebble. |
| Safari Zone Southwest | grass/cave: Croagunk 20 %, Carnivine 4 % / surfing: Stunfisk 30 % / Super Rod Stunfisk 15 % | the marsh: Croagunk, Carnivine; Stunfisk in the pond; Stunfisk on the Super Rod. |
| Safari Zone Southeast | grass/cave: Deerling 20 %, Croagunk 4 % | Deerling, Croagunk. |
| Abandoned Ship Rooms B1F (+ Abandoned Ship Hidden Floor Corridors) | surfing: Frillish 30 % / Good Rod Frillish 20 %; Super Rod Frillish 4 % | the ghost ship: Frillish on the water and on the rods; also the hidden floor. |
| Route 124 | surfing: Shellos (East Sea) 30 % / Good Rod Finneon 20 %; Super Rod Finneon 15 %, Lumineon 4 % | East Sea Shellos surfing; Finneon, Lumineon. |
| Route 125 | surfing: Shellos (East Sea) 30 % / Good Rod Finneon 20 %; Super Rod Finneon 15 %, Lumineon 4 % | East Sea Shellos surfing; Finneon, Lumineon. |
| Route 126 | surfing: Shellos (East Sea) 30 % / Good Rod Finneon 20 %; Super Rod Finneon 15 %, Lumineon 4 % | East Sea Shellos surfing; Finneon, Lumineon. |
| Route 127 | surfing: Shellos (East Sea) 30 % / Good Rod Finneon 20 %; Super Rod Finneon 15 %, Lumineon 4 % | East Sea Shellos surfing; Finneon, Lumineon. |
| Mossdeep City | surfing: Shellos (East Sea) 30 % / Good Rod Finneon 20 %; Super Rod Finneon 15 %, Lumineon 4 % | East Sea Shellos surfing; Finneon, Lumineon. |
| Route 129 | surfing: Frillish 30 % / Good Rod Finneon 20 %; Super Rod Finneon 15 %, Lumineon 4 % | Frillish surfing; Finneon, Lumineon. |
| Route 130 | surfing: Frillish 30 % / Good Rod Finneon 20 %; Super Rod Finneon 15 %, Lumineon 4 % | Frillish surfing; Finneon, Lumineon (Mirage Island's Wynaut untouched). |
| Route 131 | surfing: Frillish 30 % / Good Rod Finneon 20 %; Super Rod Finneon 15 %, Lumineon 4 % | Frillish surfing; Finneon, Lumineon. |
| Pacifidlog Town | surfing: Frillish 30 % / Good Rod Finneon 20 %; Super Rod Finneon 15 %, Lumineon 4 % | Frillish surfing; Finneon, Lumineon. |
| Route 132 | surfing: Frillish 30 % / Good Rod Finneon 20 %; Super Rod Lumineon 4 % | Frillish surfing; Lumineon (Super Rod; Horsea kept), Finneon (Good Rod). |
| Route 133 | surfing: Frillish 30 % / Good Rod Finneon 20 %; Super Rod Lumineon 4 % | Frillish surfing; Lumineon (Super Rod; Horsea kept), Finneon (Good Rod). |
| Route 134 | surfing: Frillish 30 % / Good Rod Finneon 20 %; Super Rod Lumineon 4 % | Frillish surfing; Lumineon (Super Rod; Horsea kept), Finneon (Good Rod). |
| Route 128 | surfing: Frillish 30 %, Alomomola 1 % / Good Rod Finneon 20 %; Super Rod Alomomola 4 %, Lumineon 1 % | Frillish, a rare Alomomola (1 %) surfing; Alomomola and Lumineon on the Super Rod beside Luvdisc and Corsola; Finneon on the Good Rod. |
| Ever Grande City | surfing: Frillish 30 %, Alomomola 1 % / Good Rod Finneon 20 %; Super Rod Alomomola 4 %, Lumineon 1 % | Frillish, a rare Alomomola (1 %) surfing; Alomomola and Lumineon on the Super Rod beside Luvdisc and Corsola; Finneon on the Good Rod. |
| Sootopolis City | Good Rod Finneon 20 %; Super Rod Lumineon 4 % | the crater lake stays Magikarp's: only Finneon on the Good Rod and Lumineon on the Super Rod. |
| Shoal Cave Low Tide Entrance Room | grass/cave: Vanillite 14 %, Cubchoo 10 % / Good Rod Finneon 20 %; Super Rod Finneon 15 %, Lumineon 4 % | Vanillite and Cubchoo (water unchanged: Zubat's only surf slot). |
| Shoal Cave Low Tide Inner Room | grass/cave: Vanillite 14 %, Cubchoo 10 % / Good Rod Finneon 20 %; Super Rod Finneon 15 %, Lumineon 4 % | as the entrance room. |
| Shoal Cave Low Tide Lower Room | grass/cave: Vanillite 14 %, Cubchoo 10 % | Vanillite and Cubchoo. |
| Shoal Cave Low Tide Stairs Room | grass/cave: Vanillite 14 %, Cubchoo 10 % | Vanillite and Cubchoo. |
| Shoal Cave Low Tide Ice Room | grass/cave: Vanillite 10 %, Cubchoo 10 %, Cryogonal 5 % | Vanillite, Cubchoo and Cryogonal (5 %) beside Snorunt. |
| Underwater 1 | surfing: Alomomola 5 %, Tynamo 1 % | Alomomola (5 %), a rare Tynamo (1 %); Chinchou and Relicanth kept (also Underwater2). |
| Underwater 2 | surfing: Alomomola 5 %, Tynamo 1 % | as Underwater1. |
| Seafloor Cavern Entrance | surfing: Frillish 5 % / Good Rod Finneon 20 %; Super Rod Finneon 15 %, Lumineon 4 % | Frillish (5 %) surfing beside Zubat; Finneon, Lumineon. |
| Cave Of Origin Entrance (+ Seafloor Cavern Room 1, Seafloor Cavern Room 2, Seafloor Cavern Room 3, Seafloor Cavern Room 4, Seafloor Cavern Room 5, Seafloor Cavern Room 8) | grass/cave: Boldore 14 %, Swoobat 10 % | Boldore and Swoobat; the same file as Seafloor Cavern rooms 1-5 and 8. |
| Seafloor Cavern Room 6 (+ Seafloor Cavern Room 7) | grass/cave: Boldore 14 %, Swoobat 10 % / surfing: Frillish 5 % / Good Rod Finneon 20 %; Super Rod Finneon 15 %, Lumineon 4 % | Boldore and Swoobat; Frillish (5 %) surfing; also room 7. |
| Cave Of Origin 1F | grass/cave: Golett 15 %, Swoobat 9 % | Golett (ancient guardians) and Swoobat (post-game Mawile slot 4 untouched). |
| Cave Of Origin B1F | grass/cave: Golett 15 %, Swoobat 9 % | Golett (ancient guardians) and Swoobat (post-game Mawile slot 4 untouched). |
| Cave Of Origin B2F | grass/cave: Golett 15 %, Swoobat 9 % | Golett (ancient guardians) and Swoobat (post-game Mawile slot 4 untouched). |
| Cave Of Origin B3F | grass/cave: Golett 15 %, Swoobat 9 % | Golett (ancient guardians) and Swoobat (post-game Mawile slot 4 untouched). |
| Victory Road 1F | grass/cave: Boldore 20 %, Gurdurr 5 %, Druddigon 1 % | Boldore, Gurdurr, a rare Druddigon (1 %); every Gen 3 species kept. |
| Victory Road B1F | grass/cave: Excadrill 14 %, Throh 10 %, Deino 1 % / Rock Smash: Crustle 9 % | Excadrill, Throh (Sapphire; Sawk in Ruby), a rare Deino (1 %); Rock Smash Crustle 9 %. After the Champion also: Sawk. |
| Victory Road B2F | grass/cave: Fraxure 14 %, Mienfoo 9 % / Good Rod Basculin (Blue) 20 %; Super Rod Basculin (Blue) 15 % | Fraxure and Mienfoo (post-game Mawile slots 5, 7 untouched); Basculin on the rods. |
| Sky Pillar 1F | grass/cave: Bronzong 14 %, Golurk 10 % | the ancient tower: Bronzong and Golurk (post-game Mawile slot 3 untouched). |
| Sky Pillar 3F | grass/cave: Bronzong 14 %, Golurk 10 % | the ancient tower: Bronzong and Golurk (post-game Mawile slot 3 untouched). |
| Sky Pillar 5F | grass/cave: Bronzong 10 %, Golurk 9 %, Sigilyph 5 % | Bronzong, Golurk, Sigilyph near the top; Altaria kept. |
