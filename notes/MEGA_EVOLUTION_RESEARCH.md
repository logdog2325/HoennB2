# Mega Evolution: how Boundless Black 2 does it, and what HoennB2 would need (research, 2026-12-03)

Research only: nothing was built, installed or changed in our repos, and nothing of Boundless's (code, data, sprites)
is in this repo. Boundless Black 2 v1.0.8 is magickappy's Black 2 hack; its patch has no licence.

**Credit.** The SisterProjectA session studied Boundless first (`~/Documents/GitHub/SisterProjectA/notes/BOUNDLESS.md`, commit
540eb68: the patch, its framework, the item and text numbers, the 20+ shared patch sites, options A-D). This note builds on
it and reads the same decoded ROM, `~/Documents/GitHub/SisterProjectA/work/boundless/boundless.nds`, read-only.

## Short answers

| Question | Answer |
|---|---|
| How Boundless does Megas | Its own C code (GCC). The battle part is a code file (a/0/6/5 file 845) that loads into the battle heap when a battle starts. The table has 131 entries (species, stone, Mega ability, weight, form, a required move). At the start of a turn, before any move, a Pokémon holding its stone Mega Evolves, once per battle per side, using Black 2's own form change. The turn order is then worked out again. The trigger is a new button on the move screen (tap it, or press Y). Primal Kyogre and Groudon change when they come in. |
| Sprites | Megas are extra form entries in the sprite archive. Front and back are **animated flipbooks**: 96-136 px frames, 3-95 frames, 16 colours plus shiny. They are **not** Black 2's part-based MCSS animation. Icons and stone icons use Black 2's own formats. |
| What HoennB2 needs | Data: about 30 Mega forms + 2 Primals, the stones and a Key Stone, 6 battle lines. Sprites and icons. Our own battle code: a turn-start hook, the form, ability and weight change, reverting at the end. **8 new abilities** and Dragon Ascent. A trigger (Y first, a button later). Birch's ninth question, the item spots, trainer stones and a lab worker. |
| Reusable | Their code and data: **no** (no licence; study only). Their Mega **sprites: yes**, with the artists' credit (user, 2026-12-03; credits block in section 6). hzla's W2U-Project (GPL-3.0) is the only licensed open-source Black 2/White 2 Mega code; it is not Boundless's base. |
| Effort | About 3-4 weeks of agent work with still sprites and a Y-key trigger; 5-6 weeks with animated sprites and a button. The new abilities are about a third of it. |
| Biggest risk | **Space.** Boundless takes 212 KB of fixed RAM from 0x021FD080, where our resident section starts (about 51 KB today). It also takes 27 KB of ITCM from 0x01FF93A0, where ours starts (Emerald has about 3 KB of ITCM left: the v4.1 build log). None of it fits. Our Mega code goes in the Frontier code area (main RAM, loaded at boot), with nothing new in ITCM (section 14). Next: hardware-only problems with texture uploads, bad reads, and link battles going out of sync. |

## 1. How this was done

- **Fingerprint.** The patch is xdelta3 VCDIFF. A small decoder (scratchpad only, now deleted) checked all 64 windows'
  Adler-32 against our US dump (notes/SETUP.md; SHA-1 e51e6dfb...). **All 64 match**, so the patch targets our exact
  dump. A full patched copy would have needed about 406 MB of new disk blocks, so the rest of the work read the SisterProjectA decode.
- **Code.** ARM9 and the overlays were decompressed (BLZ) and the two new autoload blocks disassembled with
  llvm-objdump (Thumb). Every changed call or jump was mapped to the decomp's symbol (config/b2_us/**/symbols.txt).
  About 600 hooks in all.
- **Sprites.** The NARCs were read and one Mega Charizard X frame was decoded to check the format (section 5).
- **ORAS facts** (section 8) come from web guides (sources at the end). Bulbapedia refused automated reads, so check them
  once more before building.

## 2. What Boundless changed (short list)

- **ARM9:**
  - compressed 0x736A4 -> 0x900A4 bytes, moved in the ROM, about 1.4 KB of edits in place;
  - **two new autoloads**: a main-RAM block at **0x021FD080, 0x22194 B (139 KB)** and an ITCM block at **0x01FF93A0, 0x6A00 B (27 KB)**;
  - main arena start 0x021FD080 -> **0x02232080 (212 KB reserved)**;
  - ITCM arena -> 0x01FFFDA0 (608 B left).
- **ARM7, overlay table:** unchanged. 47 overlays are edited in place at the same sizes. Game code IREO -> IMWE.
- **Hooks:** about 600: arm9 132, ov167 (battle server) 185, ov036 77, ov165 30, ov012 30, others fewer. Kinds:
  - `bl` retargets;
  - long-jump veneers;
  - whole-function entry replacements;
  - table-pointer swaps.
- **94 NARCs changed, no files added or removed.** The biggest:
  - a/0/0/4 (Pokémon sprites) 8.2 -> 47.6 MB;
  - a/0/0/8 31.5 -> 68.7 MB;
  - a/0/1/4 19.9 -> 45.2 MB;
  - a/0/4/8 4.9 -> 21.8 MB;
  - a/0/6/5 +3 MB (their code files 844-854);
  - a/0/1/6 (personal) 61 -> 132 KB;
  - swan_sound_data.sdat 89 -> 119 MB.
- **Files counts:**

  | Archive | Black 2 | Boundless |
  |---|---|---|
  | a/0/0/4 | 15,065 | 28,725 |
  | a/0/0/7 (icons) | 1,510 | 2,876 |
  | a/0/2/5 (item icons) | 1,025 | 1,536 |
  | a/0/1/6 | 710 | 1,547 |

**Framework.**
- Custom C compiled with GCC: `ldr rX,=func; blx rX` long calls, and the `bx pc` / `ldr pc` veneers.
- Their own code-module loader. Files 844-854 of a/0/6/5 ("SCN1" modules) are linked at 0x02400000, loaded into the battle or field heap when needed and relocated. Their exports fill slot tables that the resident hooks jump through.
- No CTRMap / PMC / NitroKernel signatures.
- Their published credits name pokebw2, swan, White2Upgrade, PW2Code and hg-engine as research.

## 3. Their Megas

**Data (module 845).**
- 131 entries of 18 B: species, stone, Mega weight, Mega ability, base form -> Mega form, required move.
- Rayquaza needs Dragon Ascent and no stone.
- Their 30 "G" stones (Gigantamax looks, items 850-879) use the same mechanism. There is no Dynamax.

**Items** (SisterProjectA's numbers, confirmed in the code):
- Mega Stones 639-730 (91), G stones 850-879, Terapagosite 880, **Key Stone 1001**, Red / Blue Orb 534 / 535 (Black 2's own items).
- A 174-entry (item, species) table makes held stones unremovable.
- Items above 638 work through their own engine: a sorted index table; icons from a/0/2/5 file 0x401 + 2 x index; a pocket table.
- Hooks: GetItemGraphicsDatID, PML_ItemReadDataFile.

**Apply.**
- **When:** at the start of a turn, inside their replacement of ActionOrder_Proc, before any action runs. After a Mega, speed and priority are recomputed and the order re-sorted (Gen 7's rule; Gen 6 kept the old order).
- **Once per battle** per client: a byte per client in the module's data.
- **Form:** Black 2's ChangeForm (as Darmanitan / Meloetta). Then SetWeight.
- **Ability:** from the table: PokeParty_SetParam(0xA) + ChangeAbility, then ServerEvent_ChangeAbilityAfter. The personal records keep the base abilities, as SisterProjectA saw.
- **Messages:** btl_set 1183 "[Pokémon]'s [stone] is reacting to the Key Stone!" and 1186 "[Pokémon] has Mega Evolved!", each with wild / foe variants.
- **Animation:**
  - the client's form-change handler is overridden;
  - module 844 holds the effects;
  - the SDAT gained MEGA_CHARGE / MEGA_REVEAL.
- **Revert:** at battle end and on fainting, through hooks on the party write-back (StorePartiesToSetup, WriteToSrc, Clear_ForFainted).
- **Wild and AI Pokémon** may Mega Evolve (flags). In ORAS wild Pokémon never do.

**Trigger UI** (SisterProjectA could not find it).
- BtlvScd_MoveInit / BtlvScd_MoveMain (ov169) are replaced through ov169's table pointers.
- When the active Pokémon is eligible, a BmpWin button appears on the bottom screen. Its 512 B of tiles are inside module 845, which is why no new graphics file was found.
- Tap it or press **Y** to toggle; sound effects 0x54C / 0x551.
- It is gated by a RAM byte in their main block (0x0220B77A). What sets it was not found; there is no Key Stone item constant in the code, so it is probably set at battle setup.

**Primal Reversion.**
- A second table: Kyogre + Blue Orb, Groudon + Red Orb -> form 1 with Primordial Sea / Desolate Land.
- Applied on switch-in, before ServerEvent_MemberIn, with no message.
- Zacian / Zamazenta get their Crowned forms when created.
- There is no Primal or heavy-rain / harsh-sun text. Their weather getters are hooked, but whether the strong weathers really behave as in Gen 6 was **not verified**.

## 4. How Boundless finds forms

- **Form table** in their main block (0x02204E7C): 307 entries of 14 B:
  - species, form;
  - first file in a/0/0/4;
  - icon file in a/0/0/7;
  - icon palette (0-2);
  - two more fields (one looks like a pair of signed offsets).
- It replaces Black 2's lookups:

  | Black 2 function | Replacement |
  |---|---|
  | GetPokemonDataIDBase | 0x021FD165 |
  | PokeParty_GetIconIndex | 0x021FD0C1 |
  | PokeIcon_GetPalette | 0x021FD111 |
  | PokeIcon_PackSpecies | 0x021FD219 |

- The table also holds the G forms (for example Charizard: form 1 Mega X, 2 Mega Y, 3 G).
- Their new species (ids 710-1085 in their numbering) use file 15,065 + 20 x (id - 710), after Black 2's last file.
- Sprite file reads (LoadMCSSGraphicsDataArc and others) go through a wrapper (0x02214590) that understands the new files.

## 5. Sprites, icons and stone icons

**Battle sprites.** Each Mega keeps Black 2's 20 files per entry (pokegra.c: front 0-8, back 9-17, palettes 18-19), but:
- **Files 0 / 9:** a still 96 x 96 single-cell picture (LZ11 NCGR, 4bpp), for menus and the summary.
- **Files 4-7 / 13-16:** a dummy one-cell MCSS (one cell, one animation), not Black 2's part layout.
- **File 8 (front) / 17 (back):** the animation.
  - A 0x40-byte header: one part, u16 width, u16 height.
  - Then a **"B2ST" flipbook**: u16 version 5 or 6, u16 frame count, u32 frame size (= w x h / 2), u32 data size, a sequence length, a loop value (-1).
  - Then offsets: the sequence (u16 frame, u16 ticks, 6 ticks each so far) and each frame.
  - **Each frame is LZ11-compressed, 4bpp, row-major** (texture order, not 8x8 tiles), colour 0 transparent.
  - Checked by decoding Mega Charizard X's first frame (112 x 112, 18 frames, 36.6 KB file).
  - Version 6 (Primal Kyogre / Groudon) has longer sequences than its frame count (45 frames, 85 steps).
- **Files 18 / 19:** RLCN palettes, 16 colours, normal and shiny.
- **All 307 form entries** use flipbooks, front and back:

  | Size (px) | Forms |
  |---|---|
  | 96 x 96 | 211 |
  | 104 x 104 | 28 |
  | 120 x 120 | 24 |
  | 112 x 112 | 16 |
  | 128 x 128 | 14 |
  | 136 x 128 | 6 |

  - 3-95 frames, 24 on average; about 63 KB per entry (all 20 files).
  - Examples: Mega Venusaur 96 px, 9 / 5 frames; Mega Rayquaza 128 px, 8 / 11 frames; Primal Kyogre 128 px, 45 frames, 66.6 KB front.
- **How it plays:**
  - Their code checks the header: width 8-256 and a multiple of 8, height 8-128, data at most 71,616 B.
  - From a TCB, it unpacks the next frame and uploads it into the sprite's texture with GX_BeginLoadTex / GX_LoadTex / GX_EndLoadTex and NNS_G2dSetImageLocation.
  - **The upload happens only while VCOUNT is in VBlank** (lines 192 to about 213). Real hardware needs that; emulators forgive it.

**Icons** (a/0/0/7): Black 2's own format: NCGR 1,024 B (32 x 32, 2 frames, 4bpp), using one of the 3 shared icon
palettes (index 0-2 in the form table).

**Mega Stone icons** (a/0/2/5): Black 2's item icon format: NCGR 32 x 32 4bpp (512 B) + its own NCLR, from file
0x401 + 2 x index. The archive's last file is an unknown "TML1" (29,884 B).

**Pulling them into our build** (research only; nothing extracted into the repo yet):
- **Source.** Preferably the artists' original pack (made for Pokémon Essentials). Check its frame layout when we have it.
  Decoding Boundless's files also works: LZ11 + row-major 4bpp + RLCN palette; b2tools/sprites.py already has lz11_decompress, nclr_colors and the 4bpp unpack, so about 40 lines.
- **Option A, still Megas (no new code).**
  - Take one frame. Reduce it to 16 colours plus a shiny palette. Fit it into 96 x 96: crop, or scale the 104-136 px ones.
  - Build Black 2's normal MCSS files: either on the base species' part layout with b2tools/mcss.py distribute / coverage (the base species' breathing animation comes along), or a simple one-cell layout.
  - Add the 96 x 96 single-cell picture.
  - **Where in a/0/0/4:** Black 2 finds a form's files at 0x3584 + (sprite offset + form - 1) x 20 (pokegra.c). Its form palettes sit at 0x3AB9-0x3AD8. So new Megas go after the last file (15,065), padded to the next slot boundary: slot 69, file 15,080 on.
    - No code change is needed for battle sprites. Set PERSONAL_FORM_SPRITE_OFFSET.
    - Confirm the highest sprite offset Black 2 uses first.
  - **Icons:** Black 2's form-icon lookup still has to be read (Boundless replaced it).
- **Option B, animated Megas.**
  - Our own flipbook format and player in our battle code: the same idea, not their code. About 2-4 days plus a real-DS test.
  - Upload only in VBlank.
  - Heap: one frame buffer (up to 8 KB at 128 px) + the compressed stream (up to about 70 KB) per Mega on screen.
  - ROM: about 60 KB per Mega, about 2 MB for 30.
- **Icons:** 32 x 32 x 2 frames, quantised to one of the 3 shared icon palettes.
- **Stone icons:** 32 x 32, 16 colours.

## 6. Draft credits block (for README.md / public/README.md, when Megas ship)

Updated 2026-12-03 for the port (draft: goes into both READMEs, gen_docs and Hackdex in the release that ships Megas,
memory "docs on publish"; public/README.md has no Claude attribution, its AI disclosure stays).

```markdown
Mega Evolution:
- **Battle code:** written for SisterProjectA and shared between the two projects (`b2tools/megas/`).
- **Mega sprites and icons** (the set Boundless Black 2 uses), used with credit:
  - **Animated Pokémon Sprites pack:** Lucidious89, Caruban, Regis, Rod and kayzering, built on Golisopod User's
    Generation 8 Pack and Luka S.J.'s Elite Battle: DX, with about 70 "Sprites Animados" contributors.
  - **Gen 6-9 sprites:** the contributors to Smogon's X/Y, Sun/Moon, Sword/Shield and Scarlet/Violet Sprite Projects.
  - **Pokémon icons:** Alaguesia, harveydentmd, Marin, MapleBranchWing, Larry Turbo, leParagon and others.
  - **Item icons:** BluRosie and the hg-engine contributors; msikma (PokeSprite).

Thanks to magickappy's Boundless Black 2 for showing that Mega Evolution works on Black 2 (none of its code is used).
```

- Dropped from the first draft: the Legends Z-A line (our 34 Megas are all X/Y or ORAS ones) and the Deluxe Battle Kit
  animation (we show SisterProjectA's line, flash and sprite change, not that animation).
- Keep a line only for the sprites we actually take: check which pack each of the 34 art blocks comes from before release.
- Name each sheet's source in `src/sprites/community/incoming/CREDITS.md`, as for the trainer sprites.

## 7. What HoennB2 would need

**Which Megas.**
- **Hoenn's own, as in ORAS:**
  - Sceptile, Blaziken, Swampert, Gardevoir, Sableye, Mawile, Aggron, Medicham, Manectric, Sharpedo, Camerupt;
  - Altaria, Banette, Absol, Glalie, Salamence, Metagross, Latias, Latios, Rayquaza;
  - Primal Kyogre and Groudon.
- **National species in Gen 3 Hoenn:**
  - all three versions: Alakazam, Gyarados, Pinsir, Heracross (Safari Zone);
  - Emerald: Ampharos and Houndoom (Safari Zone extension);
  - Gallade, if a Dawn Stone can be had (data/trade_evos.json lists one).
- **With the other-regions answer as well:** Lopunny, Garchomp, Lucario, Abomasnow, Audino. Buneary, Gible, Riolu,
  Snover and Audino are in data/hoenn_other_regions.json.
- None of the Kanto / Johto-only Megas: no species to use them.

**Data.**
- **Personal (a/0/1/6):** about 30 Mega + 2 Primal records appended.
  - Set the base species' form count, form-stats offset and form-sprite offset.
  - Copy the base species' learnset (a/0/1/8, indexed by personal record).
  - Types change for Sceptile, Ampharos, Altaria, Pinsir, Lopunny, Audino and Charizard X.
- **Items:** about 30 stones + the Key Stone.
  - **Reuse Black 2's unused item numbers (<= 638)** instead of Boundless's item engine: one icon-table entry each, as fairy.py does for item icons.
  - Red / Blue Orb exist (534 / 535).
  - Add names, descriptions and Bag pockets.
- **Text:** the 6 battle lines (ours, in our words). The stones' Bag text.

**Battle code** (our own C, decomp names):
- **Turn start:** at ActionOrder_Build / before ActionOrder_Proc. Check per battler:
  - it holds its stone (or knows Dragon Ascent, for Rayquaza);
  - its side has a Key Stone;
  - its side has not used a Mega this battle;
  - the player chose it (or a trainer table says so).
- **The change:** form via BattleHandler_ChangeForm / ChangeForm; ability via ChangeAbility + ServerEvent_ChangeAbilityAfter; SetWeight; the two messages. Turn order: Gen 6 (keep) or Gen 7 (recompute), the user's call.
- **Primal:** on switch-in, before ServerEvent_MemberIn.
- **Stones can't be removed:** Knock Off, Trick / Switcheroo, Thief / Covet, Fling, Bestow, Recycle checks. Black 2 already does this for the Griseous Orb, Plates and Drives.
- **Revert:** before the party is written back after battle. Megas are never saved.
- **Animation:** reuse Black 2's own form-change effect first (Darmanitan / Meloetta).
- **Link battles and Battle Videos:** the player's choice must travel inside the action data both sides send or record, or the battle goes out of sync.
- **New abilities (the biggest piece):**
  - Hoenn set (8): Pixilate (Gardevoir, Altaria), Aerilate (Salamence), Refrigerate (Glalie), Tough Claws (Metagross), Strong Jaw (Sharpedo), Delta Stream (Rayquaza), Primordial Sea (Kyogre), Desolate Land (Groudon);
  - the strong weathers' rules (Fire / Water moves fail, other weather can't replace them);
  - national ones: Aerilate (Pinsir), Skill Link and Mold Breaker exist, Healer exists;
  - the rest already exist in Black 2 (Lightning Rod, Speed Boost, Swift Swim, Magic Bounce, Huge Power, Filter, Pure Power, Intimidate, Sheer Force, Prankster, Levitate, Trace, Solar Power, Scrappy, Sand Force, Adaptability, Snow Warning, Inner Focus).
- **New move:** Dragon Ascent (data, animation, text) for Mega Rayquaza.

**Where the code lives.**
- A position-independent battle file loaded into a battle heap when a battle starts, as Emerald's Pyramid engine and the
  Factory/Dome code already are (notes/FRONTIER.md). Boundless does the same with its modules.
- Only small hook stubs go in the resident section (ov344, `src/hoennb2/resident/`).
- **Nothing in ITCM.** No fixed addresses (the DSi arena differs).

**UI.**
- First: press **Y** on the move screen when eligible, with a one-line prompt. No new graphics.
- Later: a bottom-screen button. Hook BtlvScd_MoveInit / MoveMain (ov169), add a touch area, about 512 B of our own tiles, a sound effect.

## 8. The Megas option: Birch's ninth question (design, research only)

**The question.**
- The ninth and last, after "other regions" (fairy.py `intro_script`).
- **Script:** script 11's list in the resident pool grows by 4 entries: TALK, YES_NO, SET_CONFIG_BIT 1, SET_CONFIG_BIT 0. Cursor on YES, B = NO, mashing A = YES. PearlB2's generated question list (pearl_intro.py) makes later questions text-only.
- **Text 0054:**
  - line 38, Black 2's unused placeholder, still free;
  - line 26 "nine quick questions";
  - line 37 "And last... a discovery of mine!" -> "Eighth... a discovery of mine!";
  - slot 54 + 384 B (text.py SLOT_EXTRA), which moves later system texts once: remake base savestates;
  - make_states.py needs more presses.
- **Draft line** (for the user to approve; 36 characters a line at most):
  ```
  And last... Mega Evolution!{be01}\nResearchers say some Pokémon can\ntransform in the heat of battle,{be00}\nthanks to a stone they hold and a\nKey Stone their Trainer carries!{be01}\nWould you like to see Mega Evolution\non your adventure?{be01}
  ```
- **Answer:** a saved event flag, `FLAG_MEGA_EVOLUTION`, a free id claimed with `converter/gen_story_ids.py --claim` (as 2563 / 2564 were).
  Set through Intro_SetConfigBit's flag path (argument >= 16). Clear = off.

**"On" gives** (ORAS's placements where the place exists in our Gen 3 Hoenn; "after the crisis" = after Sootopolis's
weather crisis, ORAS's "after the Primal story"):

| Item | ORAS | HoennB2 |
|---|---|---|
| Key Stone (Mega Bracelet / Bangle) | Steven, Southern Island, after the Lati joins (Route 118, after the 5th badge) | **Steven's Route 120 scene** (Devon Scope; same point in the story). Our Southern Island is post-game (Eon Ticket) and there is no Route 118 Steven scene |
| Your starter's stone | Steven, Route 120 | the same scene, with the Key Stone |
| The other two starter stones | Route 114 stone seller, post-story | Route 114's Fossil Maniac, after the Champion |
| Mawilite / Aggronite | Verdanturf / Rusturf Tunnel | the same |
| Gardevoirite | Wanda, Verdanturf, after the crisis | the same |
| Manectite | Route 110 Cycling Road | the same |
| Medichamite, Banettite | Mt. Pyre | the same |
| Sablenite | Sootopolis | the same |
| Absolite | Safari Zone | the same |
| Glalitite | Shoal Cave, lower ice room | the same (tide) |
| Altarianite | Lilycove, show the Collector an Altaria | Lilycove: no Collector in Gen 3, so a line for an existing NPC or a new one (user's call) |
| Sharpedonite / Cameruptite | the version's hideout in the Delta Episode, the other at the Battle Resort | the version's hideout after the Champion (Sapphire Aqua, Ruby Magma, both in Lilycove; Emerald both); no Battle Resort: Emerald's other one in its own hideout |
| Salamencite | Meteor Falls, Zinnia's grandmother | Meteor Falls' inner room after the Champion (no grandmother) |
| Metagrossite | Steven, after his rematch | with Steven's Beldum (Mossdeep, after the Champion) |
| Latiasite / Latiosite | held by the Lati that joins; the other from Mom | the Southern Island Lati holds its stone; Mom gives the other (she already gives the Eon Ticket) |
| Red / Blue Orb | Mt. Pyre summit couple | the same couple after the crisis (your version's); the other after the Champion |
| Rayquaza (Dragon Ascent) | Delta Episode | Sky Pillar Rayquaza knows it, or a tutor at Sky Pillar after the Champion |
| Alakazite / Gyaradosite / Pinsirite / Heracronite | Slateport Market / Route 123 / Route 124 / Route 127 | the same |
| Ampharosite / Houndoominite (Emerald) | New Mauville / Lavaridge, after the crisis | the same |
| Lopunnite, Garchompite, Lucarionite, Abomasite, Galladite, Audinite (only with the other-regions answer too) | Mauville Hills, Aarune, Lisia, Route 123 Berry Garden, Prof. Cozmo, Looker | Mauville, a secret-base or Meteor Falls spot, Lilycove Contest Hall (all Master Rank won), the Berry Master's garden, Prof. Cozmo after the Champion, a Pokémon Center NPC |

Stones go on **new** tiles or with new NPC lines. No Gen 3 item is replaced, so "off" keeps every item where it is.

**Trainers who Mega Evolve** (ORAS -> HoennB2; checked against our teams and refined in section 13, which replaces this list):
- **Steven:** Mega Metagross (Champion in Ruby / Sapphire; Emerald's Meteor Falls battle).
- **Wally:** Mega Gallade in ORAS. **His Gardevoir** here, since his Gen 3 team has no Gallade.
- **Maxie:** Mega Camerupt; **Archie:** Mega Sharpedo. Only in their battles after the player has the Key Stone (the hideout / Seafloor Cavern battles), as in ORAS.
- **Elite Four:** only in ORAS rematches: Sidney Absol, Glacia Glalie, Drake Salamence, Phoebe Sableye (one source; to check). Ours have no rematch teams, so from the second Hall of Fame on, or never (user's call).
- **Gym Leaders:** none.
- **No Gen 3 battle:** the rival's post-game Mega and Zinnia. Wild Pokémon never Mega Evolve.
- **Mechanism:** a small table (trainer, party slot, stone) applied when the party is read (the same read hook other-regions uses, `HoennB2_TrainerPartyRead`), only with the flag. It works with the other-regions teams. A checker proves the slot holds the stone's species in all four states (both flags).

**"Off" guarantees.**
- No Key Stone and no stone objects (flag-gated objects and script branches).
- No trainer holds a stone; the battle hook returns at once.
- The game plays exactly as now. The form records and sprites sit unused in the ROM.

**Old saves and switching later.**
- Old saves have the flag clear, so they start off.
- **A third worker in Birch's lab** switches it on or off: the pattern of the follower aide and the other-regions worker (OTHER_REGIONS_PLAN.md 2.3), and of PearlB2's Unova aide (PearlB2 notes/UNOVA.md).
- Switching on after Route 120's scene (FLAG_RECEIVED_DEVON_SCOPE 606 set): the worker gives the Key Stone and the starter's stone.
- Switching off: Megas stop; stones in the Bag stay but do nothing.
- **Built 2026-12-04** (the user: "yes", for this update): 0792 `Script_Megas` (entry 16, Emerald 20), text 0625 rows
  59-66 (Emerald 70-77), object `data/story/megas/megas_aide.json` (tile (2,3), uid 22, the Aide's sprite 73). Past
  Route 120 the gift goes only to a Bag with no Key Stone, so switching off and on again gives nothing twice. Stones
  follow the flag by themselves: unfound balls show again (megas_stones.c), the gift people test the flag when talked to.
  The options page row (gen_docs `megas_option()`) tells players. Lines (approved 2026-12-04; row 62 "Your Key Stone will
  work again!" is the one extra, for a save that already has a Key Stone):
  > "Have you heard of Mega Evolution? Some Pokémon can transform in the heat of battle, thanks to a stone they hold and
  > a Key Stone their Trainer carries! Would you like to see it on your adventure?" YES before Route 120: "Great! I hear
  > Steven knows all about Key Stones. Maybe you'll run into him on your travels!" YES after it: "Great! Then you'll need
  > these! Steven left them here for you." (Key Stone + starter's stone) NO: "Oh, OK. Come back and see me if you change
  > your mind!" On: "Mega Evolution is part of your adventure now. Should it stop?" YES: "All right! No more Mega
  > Evolution from now on. Your stones stay in your Bag, of course!" NO: "Enjoy your battles, then!"

**Next to "other regions".**
- Two independent questions and flags; all four combinations work.
- The Gen 4/5 Megas need both.
- The trainer-stone table and its checker cover all four team states.
- Docs (memory "docs on publish") describe each answer.

## 9. What is reusable

- **Boundless's code, tables, text, module and sound data:** no. No licence; study only, as SisterProjectA concluded. Nothing of it is in our repos.
- **Their Mega sprites and icons:** yes, with the artists' credit (user, 2026-12-03; section 6). Prefer the artists' own files.
- **hzla's W2U-Project (GitHub, GPL-3.0):** open-source Black 2/White 2 Mega code built on CTRMap / PMC / NitroKernel. Usable only if what we take stays under the GPL (our decomp changes, like pokebw2), never in the MIT public tools. Otherwise study only.
- **pokebw2 (GPL-3.0):** the decomp names we already use.

## 10. Effort (rough, agent time)

| Piece | Still sprites, Y key | Animated, button |
|---|---|---|
| Data: forms, learnsets, items, text | 2-3 days | same |
| Sprites, icons, stone icons + checks | 3-5 days | + 2-4 days (our flipbook player, hardware test) |
| Battle code: trigger, apply, revert, unremovable, AI table, link / video data | 4-6 days | same |
| New abilities (8) + strong weathers + Dragon Ascent | 5-7 days | same |
| UI | 1 day (Y + prompt) | + 2-4 days (button) |
| Birch's question, worker, item spots, trainer table, docs | 2-3 days | same |
| Tests (3 versions, both flags, a real DS) | 2-3 days | + 1 day |
| **Total** | **about 3-4 weeks** | **about 5-6 weeks** |

## 11. Risks

- **Space (biggest).**
  - Boundless's 212 KB main block and 27 KB ITCM block start at the same addresses as our resident section (0x021FD080, about 51 KB to 0x02209C80) and our ITCM patches (0x01FF93A0; Emerald has about 3 KB left, Sapphire/Ruby about 12 KB: the v4.1 and v21.1 build logs).
  - Their code cannot come along. Ours must load with the battle and keep its resident part to hook stubs; each permanent byte raises the arena start.
- **Battle heap.** Animated sprites need up to about 70 KB compressed + a frame buffer each, four at once in doubles. Measure the battle heaps' free space in a double battle before choosing option B.
- **Hardware-only (memory "DS hardware vs emulator"):**
  - texture uploads outside VBlank show garbage on a DS, not in emulators;
  - NULL reads when a species has no Mega record;
  - reading the flag or Bag before the save is loaded (link, Battle Subway-style or recorded battles);
  - the 2048-polygon / texture VRAM limits (a flipbook is one quad, within the 16 KB texture slot at 128 x 128).
  - Test on a real DS (melonDS is not proof).
- **Link battles and Battle Videos.** The Mega choice must be in the shared action data, and both games must have the same answer. A vanilla Black 2 partner can't know Megas; refuse or switch off in link battles.
- **Items.** Stones on reused item numbers show as unknown items in PKHeX and in vanilla games (trades). Note it in notes/SAVE_PKHEX.md.
- **The Fairy answer.** With Fairy off, Pixilate and the Fairy-type Megas (Altaria, Audino; Gardevoir's typing) need a rule: Pixilate does nothing, or Megas need Fairy on. **User's call.**
- **Savestates.** The text slot growth and new code move things once: remake base states, cold-boot old ones (TESTING.md).
- **Test switches** (memory): any rule a test build turns off needs one real run before release.

## 12. Open questions for the user

**Decided by the user (2026-12-03):**
- **Megas are opt-in** through Birch's question. The wording in section 8 is approved as written: "And last... Mega Evolution! Researchers say some Pokémon can transform in the heat of battle, thanks to a stone they hold and a Key Stone their Trainer carries! Would you like to see Mega Evolution on your adventure?"
- **Notable trainers Mega Evolve on YES saves** (section 13).
- **Wally:** Mega **Gallade**, as in ORAS (section 13, option A). His Gardevoir becomes Gallade on YES saves only; NO saves keep his team unchanged.
- **Key Stone:** at Steven's Route 120 Devon Scope scene, with the starter's stone (section 13). Confirmed by the user.
- **The optional extras are in, for rematches:** Norman's Kangaskhan and Roxanne's Steelix in their Emerald Gym rematches, and the Frontier Brains in their Gold battles (section 13). This is on top of Wattson, Winona, Brawly and Flannery.
- **The Mega sprites:** may come from Boundless Black 2, with the artists credited. Their code stays study-only.
- **Build:** port SisterProjectA's Mega code once the Kanto session's first build has a Mega working in battle (section 14).

- **Elite Four Megas: always (2026-12-03).** On YES saves each member's ace Mega Evolves from the very first League
  challenge, not only in rematches. NO saves are unchanged. data/megas_config.json `elite_four` keeps the switch
  (never / second_hof / always). Aces (faithful per version, the same in all three): Sidney Absol (slot 4), Phoebe
  Sableye (slot 2; ORAS's rematch, checked on Serebii), Glacia Glalie (slot 3, her Lv 57), Drake Salamence (slot 4). Every
  member has a Mega-capable Pokémon in all three versions, so no team changes.

**Defaults taken in the port (2026-12-03; each is a config value, easy to change):** 1. animated Megas, Boundless's
files 8 / 17 cut to 0x40 (`sprites: cut`, "Resume here"); 2. the Y key; 3. Gen 6 turn order, no recompute
(`turn_order: gen6`); 4. the Hoenn set + the national ones, the Gen 4/5 ones only where those Pokémon appear; 8. Fairy
NO: Pixilate does nothing and the four Fairy Megas get their pre-Gen 6 types; 9. no Megas in link battles
(`link_battles: false`).

Item 6 is decided (always). Still open for the user: none of 1-9; the lab worker's lines (5): approved and built 2026-12-04 (section 8).

**Stone places decided by the user (2026-12-03, for the stone placement):**
- **Altarianite:** a Contest Hall fan in Lilycove who loves Altaria's singing gives it when you show an Altaria.
- **The other team's stone in Sapphire / Ruby** (as proposed): Sapphire's Cameruptite at Mt. Chimney's summit, Ruby's
  Sharpedonite at Slateport's Oceanic Museum, both after the Champion.
- The gate: the two-flag gate ("Resume here"), in C at zone change if that hook runs before the actors are made, else in
  the zone inits. NO saves and older saves never see a stone ball (a check proves it per zone).
  Done: the hook fits (CheckNPCSpawnFlag runs before every zone person is made), so the C decides from the gate flags and
  the ball's own flag; the second "picked" flag the script version needed is not needed ("The Mega Stones in the world").

1. Still or animated Mega sprites?
2. Y key first, button later?
3. Turn order after a Mega: Gen 6 (keep) or Gen 7 (recompute)?
4. Which Megas: the Hoenn set + national ones as listed, and the Gen 4/5 ones only with "other regions"?
5. Birch's wording (section 8) and the lab worker's lines.
6. Elite Four Megas: from the second Hall of Fame, or never?
7. Wally's Mega: Gardevoir (his Gen 3 ace) or another?
8. Mega Altaria and Pixilate when the Fairy answer is NO.
9. Link battles: Megas off, or only between two HoennB2 games with the same answer?

## 13. Notable trainers' Megas and where the Key Stone comes from (follow-up, 2026-12-03; research only)

### 13.1 Who already has a Mega-capable Pokémon (our real teams)

Read from data/hoenn_trainer_data.json (Sapphire), `~/HoennB2_srnext/data/ruby/hoenn_trainer_data.json` (Ruby's
differences), data/emerald/hoenn_trainer_data.json, data/emerald/hoenn_rematch.json (Emerald's Gym and Wally rematch
tiers), data/emerald/frontier.json, data/emerald/frontier_pike.json and pokeemerald's sFrontierBrainsMons. Levels are
ours, after level scaling.

**Ruby / Sapphire**

| Trainer (Black 2 class) | Battle | Team: Mega-capable members | Ace |
|---|---|---|---|
| Archie (Sapphire, 189) | Mt. Chimney | Sharpedo 26 | Sharpedo |
| | Seafloor Cavern | Sharpedo 47 | Sharpedo |
| Maxie (Ruby, 189) | Mt. Chimney | Camerupt 26 | Camerupt |
| | Seafloor Cavern | Camerupt 47 | Camerupt |
| Admins Matt / Shelly (S), Tabitha / Courtney (R) | hideout, Seafloor | Sharpedo 34-41 / Camerupt 34-41 | (not ORAS Mega users) |
| Winona (116) | Fortree Gym | Altaria 35 | Altaria |
| Roxanne, Brawly, Wattson, Flannery, Norman, Tate & Liza | Gyms | none | |
| Wallace (119, the 8th Leader) | Sootopolis Gym | none (Milotic 47 ace) | |
| Wally (145) | Victory Road; rematch records 4-6 | Altaria 53, Gardevoir 53 (up to 59 / 63) | Gardevoir |
| Sidney (80) | Elite Four | Sharpedo 53, Absol 54 | Absol |
| Phoebe (78) | Elite Four | Banette 54 x2, Sableye 55 | Dusclops 56 (cannot) |
| Glacia (81) | Elite Four | Glalie 55, Glalie 57 | Walrein 59 (cannot) |
| Drake (79) | Elite Four | Altaria 60, Salamence 61 | Salamence |
| Steven (193, Champion) | Pokémon League | Aggron 62, Metagross 64 | Metagross |
| May / Brendan | all battles | none (their last team tops out at Grovyle / Combusken / Marshtomp 37) | |

Ruby / Sapphire have no Gym rematches and no Battle Frontier.

**Emerald**

| Trainer (class) | Battle | Team: Mega-capable members | Ace |
|---|---|---|---|
| Maxie (186) | Mt. Chimney | Camerupt 26 | Camerupt |
| | Magma Hideout | Camerupt 42 | Camerupt |
| | Mossdeep Space Center (double, with Tabitha) | Camerupt 48 | Camerupt |
| Archie (189) | Seafloor Cavern | Sharpedo 47 | Sharpedo |
| Tabitha / Shelly | various | Camerupt 35-39 / Sharpedo 40 | (not ORAS Mega users) |
| Wattson (115) | Gym | Manectric 24 | Manectric |
| | rematch tiers 2-5 | Manectric 44-61 (Ampharos from tier 4) | Manectric |
| Flannery (114) | Gym | Camerupt 27 | Torkoal (cannot) |
| | tiers 2-5 | Camerupt 41-59 (Houndoom in tier 5) | Torkoal (cannot) |
| Winona (116) | Gym | Altaria 35 | Altaria |
| | tiers 2-5 | Altaria 49-67 | Altaria |
| Brawly (113) | tiers 3-5 | Medicham 41-53 | Hariyama (cannot) |
| Norman | tiers 3-5 | Kangaskhan 49-61 | Slaking (cannot) |
| Roxanne | tier 5 | Aerodactyl 52, Steelix 55 | Nosepass (cannot) |
| Tate & Liza, Juan | Gym and rematches | none | |
| Wally (145) | Victory Road; tiers 2-4 | Altaria 48, Gardevoir 49 (up to 62 / 63) | Gardevoir |
| Elite Four | as Ruby / Sapphire | as Ruby / Sapphire (Sidney has Crawdaunt for Sharpedo) | |
| Wallace (193, Champion) | Pokémon League | Gyarados 62 | Milotic 64 (cannot) |
| Steven (230) | Meteor Falls, post-game | Aggron 85, Metagross 87 | Metagross |
| | Mossdeep Space Center, as your partner | Aggron 48 (Metang, Skarmory) | |
| May / Brendan | all battles | none | |
| Frontier Brains, Silver / Gold | Anabel (Tower) | Alakazam / Latios | |
| | Tucker (Dome) | Swampert, Salamence, Charizard / Swampert, Metagross, Latias | |
| | Greta (Arena) | Heracross / Gengar | |
| | Lucy (Pike) | none / Steelix, Gyarados | |
| | Spenser, Brandon, Noland (rentals) | none | |

### 13.2 The proposed set

**Rules:**
1. One Mega per trainer per battle, on the ace. If the ace can't Mega Evolve, the strongest member that can.
2. Nobody Mega Evolves before the player can have a Key Stone. With the Key Stone on Route 120 (13.3), the Mt. Chimney battles never have one. This is a rule in the code (as SisterProjectA's: "only once the player has the Key Stone"), not a team edit.
3. ORAS's Mega users first: Steven Metagross, Wally, Maxie Camerupt, Archie Sharpedo, the Elite Four as in ORAS rematches.
4. Then natural fits. Gym Leaders only in rematches, so the main Gyms stay Gen 3's difficulty; no reason found to break this.
5. The Mega needs no stone in the team data (SisterProjectA's way): NO saves see every team unchanged, and the aces keep their Sitrus Berries.

**Ruby / Sapphire:**

| Trainer | Battle | Mega | Source |
|---|---|---|---|
| Archie (S) / Maxie (R) | Seafloor Cavern | Sharpedo / Camerupt | ORAS |
| Wally | Victory Road (and his rematch records) | Gallade or Gardevoir (below) | ORAS / ours |
| Sidney | Elite Four, post-game | Absol | ORAS rematch |
| Phoebe | Elite Four, post-game | Banette (one source says Sableye: check) | ORAS rematch |
| Glacia | Elite Four, post-game | Glalie (57) | ORAS rematch |
| Drake | Elite Four, post-game | Salamence | ORAS rematch |
| Steven | Champion (every battle) | Metagross | ORAS |

- No Gym Leader Megas: no rematches exist.
- "Post-game" = once the game is cleared (Black 2's game-clear flag), standing in for ORAS's rematches. The first League run is Gen 3's.
- **Changed 2026-12-03 (section 12):** the Elite Four Mega Evolve from the first challenge ("always"); Phoebe's is
  Sableye. Wally: option A (Gallade). The built table: data/megas_config.json `trainers`.

**Emerald:**

| Trainer | Battle | Mega | Source |
|---|---|---|---|
| Maxie | Magma Hideout; Space Center (double) | Camerupt | ORAS |
| Archie | Seafloor Cavern | Sharpedo | ORAS |
| Wally | Victory Road and tiers 2-4 | Gallade or Gardevoir | ORAS / ours |
| Sidney, Phoebe, Glacia, Drake | Elite Four, post-game | Absol, Banette (or Sableye), Glalie, Salamence | ORAS rematch |
| Wallace | Champion | Gyarados | ours (ORAS's Wallace has no Mega) |
| Steven | Meteor Falls, post-game | Metagross | ORAS (his rematch) |
| Wattson | rematch tiers 2-5 | Manectric | ours |
| Winona | rematch tiers 2-5 | Altaria | ours |
| Brawly | rematch tiers 3-5 | Medicham | ours |
| Flannery | rematch tiers 2-5 | Camerupt | ours |
| *Optional:* Norman | tiers 3-5 | Kangaskhan (SisterProjectA has Parental Bond) | ours |
| *Optional:* Roxanne | tier 5 | Steelix | ours |
| *Optional, Gold only:* Anabel / Tucker / Lucy / Greta | Brains' Gold battles | Latios / Latias / Gyarados / Gengar | ours |

- **Not chosen:**
  - the admins (not ORAS Mega users);
  - Steven as your Space Center partner: his team has no Metagross, and the rule picks nothing;
  - the rival: no fully evolved Mega-capable Pokémon, and no Gen 3 post-game rival battle;
  - Tate & Liza and Juan: no candidate.
- **Wally's two options (the user's call):**
  - **A. Gallade, as ORAS.** His Gardevoir becomes Gallade on YES saves: a team twin per battle, the same level, a Gen 4 moveset. Mega Gallade is Psychic/Fighting with Inner Focus, so the Fairy answer doesn't matter. It needs the Gallade Mega data and art; the player can get Galladite only with the other-regions answer.
  - **B. His own Gardevoir.** No team change; Mega Gardevoir with Pixilate. With Fairy off it is Psychic and Pixilate does nothing (SisterProjectA's rule), so a weaker Mega.
- **Trainer classes need conditions** beyond SisterProjectA's per-class rows:
  - "post-game" for the Elite Four;
  - "rematch tier >= N" for Emerald's Gyms. A rematch keeps its first battle's class and id, so the code has to ask emerald_rematch which tier is armed;
  - "Gold" for the Brains.
  - Class 193 is Steven in Ruby / Sapphire and Wallace in Emerald, so the table is per version, like our other data overlays.

### 13.3 Where the Key Stone comes from

The Devon Scope scene on Route 120 comes **after the 5th badge and before the 6th**: Fortree's Gym is blocked by
the invisible Kecleon until Steven gives the Scope (notes/STORY_CHAPTERS.md Ch7). It is not after the 6th.

| Candidate (all three versions) | Badges | Mega fights after it | Story / ORAS fit | New script |
|---|---|---|---|---|
| Rustboro, Mr. Stone at Devon (Letter errand) | 1 | all, including Mt. Chimney's leader (Lv 26) | Devon fits a device, but ORAS gives it 4 badges later. Megas against Brawly-Norman would break Gen 3's early curve | lines in an existing scene |
| Granite Cave, Steven (the Letter) | 1, before 2 | the same | Steven is ORAS's giver, but far too early; Emerald already gives TM47 there | lines + gift in an existing scene |
| **Route 120, Steven (Devon Scope)** | **5, before 6** | Magma Hideout and Space Center (Emerald), Seafloor, Wally, Champion, post-game Elite Four, Steven | **ORAS's own timing:** Mega Bracelet from Steven after the 5th badge. **ORAS's own place for the starter's stone** (Steven, Route 120, after the Kecleon). Mt. Chimney stays Gen 3's fight | a YES branch in Route120.inc's existing scene: 4-5 lines, two gifts |
| Mossdeep, Steven's house (Dive gift / his stone collection) | 7 | Seafloor, Wally, League only | Steven and stones fit, but it's late: two story Mega fights left | lines + gift in an existing scene |
| Southern Island (ORAS's real place) | post-game here (Eon Ticket) | post-game only | late | — |

**Recommended: Route 120.**
- It matches ORAS in both time and giver, and the scene already exists in all three versions.
- The Mega fights then start at a sensible point: Emerald's Magma Hideout, or Seafloor Cavern in Ruby / Sapphire.
- Draft (YES saves only, after "Take this Devon Scope"): "One more thing, {PLAYER}. This is a Key Stone. Hold it in battle, and a Pokémon holding its Mega Stone can Mega Evolve! And this stone is for your partner." Then the Key Stone and the starter's stone go into the Bag.

**How the stones then flow:**
1. **With the Key Stone:** the starter's stone (Sceptilite / Blazikenite / Swampertite, ORAS's Route 120 gift). The starter evolves fully at 36, so it can use it soon.
2. **Next on the path:**
   - Lilycove's Altarianite (show an Altaria);
   - Mt. Pyre's Medichamite and Banettite;
   - the Safari Zone's Absolite (Route 121);
   - Route 123's Gyaradosite;
   - after Surf on the eastern sea: Routes 124 / 127 (Pinsirite, Heracronite) and Shoal Cave's Glalitite.
3. **Back west with Fly** (the Feather Badge comes right after): Verdanturf's Mawilite / Gardevoirite, Rusturf's Aggronite, Route 110's Manectite, Slateport's Alakazite.
4. **After the crisis:** Sootopolis's Sablenite. Then the post-game ones as in section 8.
5. Every stone object is gated by the Key Stone flag, so nothing shows before Route 120, even in areas visited earlier.

## 14. Port plan from SisterProjectA (research only, 2026-12-03)

**Credit.** The SisterProjectA session designed and wrote Megas for its game first. This plan reads its work read-only:
- `notes/MEGAS.md`;
- `src/code/megas.c`, `megas_abilities.c`, `megas_items.c`, `megas_terrain.c`;
- `b2tools/patches/kanto_megas.py`, `b2tools/main_area.py`;
- `data/megas.json`, `data/megas_trainers.json`, `CREDITS.md`;
- commits 49ab3e6 ... 372d4d5.

Their state: `kanto_megas.py check` compiles, links and checks every site offline. **Never built or seen in battle.**
The user allows code to move between the projects.

**What it does** (theirs, in short):
- **Turn start:** a turn-start hook (ov167 0x0219F6C0) Mega Evolves fastest first, then rebuilds the order.
- **Forms:** two ChangeForm calls. The Mega is kept on switch-out (0x021BC3CC); Black 2's own end-of-battle revert puts the base form back.
- **Trigger:** Y on the move screen (ov169 literals), the choice in bit 28 of BattleAction (link-safe).
- **Icons:** the icon palette table moved (arm9 0x020210BC).
- **Abilities 165-174:** Tough Claws, Mega Launcher, Strong Jaw, Pixilate, Refrigerate, Aerilate, Dragonize, Mega Sol, Parental Bond, Electric Surge. Hooked at 0x021BDD0A plus the multi-hit, weather and field-effect sites.
- **Items past 638:** 10 literals 638 -> 685, 6 tables moved to main RAM, 6 stubs.
- **Data:** a personal / learnset / evolution record per Mega; Boundless's art as form sprites from slot 69.
- **Trainer Megas:** by class (kCast), with no stone in the team data.
- **Opt-in flag:** checked by the battle code itself.

### 14.1 Hook sites against our patches

Every one of their sites was mapped to its function (decomp symbols) and searched in b2tools/patches (`.py`, `.c`),
decomp_changes/*.patch and b2tools/release_kit/next/*.patch, by address, by function name and by any address inside
the function.

| Their site | Function | Ours there | Verdict |
|---|---|---|---|
| ov167 0x0219F6C0 (bl ActionOrder_Build) | BtlServerFlow_RunTurn +0x54 | Emerald: frontier_palace_arena retargets the bl at +0x44 (0x0219F6B0, PA_TurnStart) | different instruction; both apply. The Arena / Palace turn text runs first, then Megas |
| ov167 0x021A59F6 (Mega Sol) | ServerEvent_CalcDamage +0xDE | fairy: 0x021A5928 (category shim), 0x021A5A52 (STAB cmp) | different instructions; both apply |
| ov167 0x021BA6F4 (held item <= 638) | BattleMon_Create +0x170 | fairy: 0x021BA6A8 (last-hit type) | different; both apply |
| ov036 0x021BE534 (Day Care loop end 638) | inheritTmMoves +0x80 | new_tms: loop start 0x021BE4E2 / E6 (item 120) | different bytes. The loop becomes 120-685; harmless, because non-TM items have no move. Check once |
| arm9 0x0200515C, 0x0207B358 (main-area loader) | GameInit call, arena end | **the same sites**: our frontier_area (theirs is a copy of it) | don't install theirs: register the Mega code as a frontier_area user |
| arm9 0x020210BC (icon palettes) | PokeIcon_GetPalette | only callers (DexNav, decomp) | no collision; our callers get Mega palettes too |
| arm9 / ov142 item tables (pockets 0x0208F4D0, icons 0x02090D50, name order 0x021A0AC8) | — | **data**: fairy writes icons for items 113 / 114 into 0x02090D50; new_tms gives 120-128 icons, data and sort indexes; our decomp changes sItemPockets; our key items are renamed (so their name order changes) | **must change:** build the longer copies from our patched arm9 / ov142, not from vanilla as kanto_megas.py does (`_vanilla(...)`), and run after fairy, new_tms and the key-item text |
| all other sites (form changes 0x021AE2A8 / 0x021B8A0A, keep form 0x021BC3CC, move screen 0x0689A090 / 94, ability 0x021BDD0A, multi-hit 0x021A43F6, weather handlers, field effect 0x021D5DAC / 0x021A870C / 0x0689D7DC, item literals and stubs, ov036 shop, ov142 bag) | — | nothing of ours | free |

Matches that turned out to be other overlays at the same address (fairy_ui's ov265 0x0219B8CC, sprite_switch's ov216
0x021BC3A4 / C4) are not collisions. Chaining is only needed if we later hook the same instruction. Our convention
already handles it: each patch checks Black 2's bytes or the previous patch's bytes.

### 14.2 Memory: where the code goes

- **ITCM** (v4.1 / v21.1 build logs): Emerald has 3,072 B left (arena from 0x01FFF400); Sapphire / Ruby about 12,224 B (from 0x01FFD040). SisterProjectA's ITCM part is about 3.2 KB (megas.c with the icon palette table 2,244 B, abilities about 754 B, plus Parental Bond / Mega Sol). It doesn't fit Emerald, and one layout for all versions is safer, so **ITCM is out**.
- **Recommended: the Frontier code area** (main RAM 0x023D0000-0x023E0000, loaded at boot; b2tools/patches/frontier_area.py).
  - In the v4.1 Emerald log it holds frontier_pike 7,618 B, 2,266 B at 0x023D4640, trainer_hill 6,628 B at 0x023D4F20 and the rest, about 27 KB up to 0x023D68C4. **About 37 KB is free.**
  - The Mega code plus its tables (about 3.2 KB code, about 0.8 KB icon palettes, about 4.8 KB item tables, terrain and stubs: roughly 10 KB) fits.
  - Sapphire / Ruby don't install the area today. Installing it costs the 128 B loader in ITCM (they have room). The RAM above 0x023A8F82 was measured unused for both engines (notes/POKEBW2_UPGRADE.md section 9, notes/FRONTIER.md section 7).
  - The area sits above the heaps, so unlike the resident section it doesn't raise the arena start.
  - Every hook reaches it: ov167 -> 0x023D0000 is about 2 MB for a Thumb bl; arm9 stubs about 3.9 MB, inside bl's 4 MB; ov169 uses literals.
- **Not recommended:**
  - the resident section: permanent, raises the arena start, its pool is about 12 KB free and shared;
  - a battle-loaded file: the item tables and icon palettes are needed outside battle, so it would split the code.
- **The relink:** the code already calls Black 2 by address only and is linked at a given base (their itcm.build / main_area.add are the same idea as our frontier_area.add + link).
  - Replace the ITCM install with `frontier_area.add(files, 'megas', build)` in apply and the pointer / bl writes in apply_code.
  - Drop their main_area (use ours).
  - Feed the constants from a generated header (14.3).
  - In the build list: after fairy, new_tms, the text patches and every frontier_area user (Emerald). Clean builds only, as for every area user.

### 14.3 IDs: theirs vs ours

| What | SisterProjectA | HoennB2 (proposed) |
|---|---|---|
| Opt-in flag | FLAG_OAK_MEGAS 2428 | **2428 is taken here** (FLAG_ROAMING_BEASTS_BIRDS_STARTED). Claim one with `converter/gen_story_ids.py --claim Emerald`, as 2563 / 2564 were; let the tool pick, since the Emerald reserve's ids may already be Emerald's own |
| Key Stone | item 622 | **622** ("???" in Black 2, not used here) |
| Low stone ids | 115, 120-133, 426, 427 (Alakazite 125, Kangaskhanite 128, Pinsirite 129, Gyaradosite 130, Aerodactylite 131 ...) | **120-128 are our TM96-TM104** (new_tms), 113 / 114 Fairy. Free here: 115, 129-133, 426, 427. Pinsirite 129 and Gyaradosite 130 keep SisterProjectA's ids; Alakazite needs another (115) |
| Stones 639-685 | Raichunite X 639 ... Golurkite 685 (Sceptilite 652 ... Metagrossite 669, Lopunnite 671 ... Audinite 681) | **the same ids** (a shared table): every Hoenn-set stone except Alakazite / Pinsirite / Gyaradosite is in this range |
| Latiasite, Latiosite, the orbs | not in game (no ids) | new ids 686 / 687 (Black 2's 638 checks to 687), or 132 / 133. Red / Blue Orb are already ours, 534 / 535, as **key items** (renamed for the story): Primal needs them holdable; check their story uses first |
| Abilities | 165-174 | **the same** (we add none today): 175-177 for Delta Stream, Primordial Sea, Desolate Land if Rayquaza / the Primals come in |
| Records | FIRST_RECORD 1100 (their learnsets reach 1096) | our three archives keep Black 2's counts (we edit in place). A per-project value (710 or the shared 1100), plus RESERVE entries in build_rom.py for a/0/1/6, 8, 9 so the layout stays fixed |
| Sprite / icon slots | from slot 69 (file 15080, icon 1516) | the same: our patches only read a/0/0/4 and a/0/0/7. Add RESERVE entries for a/0/0/4, a/0/0/7, a/0/2/4, a/0/2/5 |
| Battle text | file 18, lines 1159-1164 | the same (we don't change file 18) |
| Trainer classes | Blue 228, rival 145 (+ game clear), Lance 176/198, Steven 177 ... | ours differ: Wally is **145** (their hard-coded CLASS_RIVAL), Champion 193 (Steven in R/S, Wallace in Emerald), Emerald Steven 230, Maxie 186 / 189, Archie 189, Elite Four 78-81, Leaders 113-116. Per-version rows, and the conditions of 13.2 (post-game, rematch tier, Gold) instead of the CLASS_RIVAL special case |

### 14.4 Fairy off

- Both projects share fairy.py's design.
- SisterProjectA: Pixilate does nothing with Fairy off. The Fairy Megas get pre-Gen 6 types through fairy.py's retype list: Gardevoir Psychic, Altaria Dragon/Flying, Mawile Steel, Audino Normal. Not added there yet.
- Here: add the Mega records to our fairy.py retype list the same way.
- Mega Altaria and Gardevoir then keep only their stats with Fairy off.
- Wally's Gallade option (13.2) avoids the issue for his battle.

### 14.5 Sprites

- **Our Pokémon battle sprites are Black 2's own animated MCSS sprites.** Our patches only read a/0/0/4. The Sapphire-based rule (memory "sprite style") is for character sprites. So a still Mega will stand still next to animated Pokémon.
- **Checked on Mega Charizard X:** Boundless's entry is already a valid Black 2 still.
  - File 2's 256 x 128 texture holds the full 112 x 112 picture at its top left, in texture order.
  - File 8 starts with a normal MCSS quad table: one quad, 112 x 112 at u, v = 0, 0. The B2ST flipbook only follows it.
  - Files 4-7 are a one-cell, one-animation layout.
  - So plain Black 2 should draw it as a still. This answers SisterProjectA's "unverified" risk, on paper; the first build confirms.
- **To take the still:**
  - copy files 0-7, 9-16, 18 and 19 as they are;
  - cut files 8 and 17 to their quad table (the first 0x40 bytes; SisterProjectA copies them whole), so the flipbook doesn't cost about 30-60 KB of ROM and of battle heap per load;
  - with HoennB2's mcss.py we could later move the picture onto a light breathing animation; not needed to start.
- **Icons** as SisterProjectA does: Boundless's Black 2-format icons, a palette per icon picked from the three.
- **Credits:** section 6 / SisterProjectA's CREDITS.md.

### 14.6 One shared module?

**Yes, recommended once SisterProjectA's first build works.** A `megas/` folder vendored identically in both repos:
- C: megas.c, megas_abilities.c, megas_items.c, megas_terrain.c;
- data/megas.json: stats, types, abilities, art blocks, shared stone ids;
- the patch logic.

Each project keeps a small config (JSON -> generated `megas_config.h`):
- flag id, Key Stone and low stone ids;
- FIRST_RECORD, text lines;
- where the code goes (ITCM for SisterProjectA, the Frontier area for us);
- the trainer table per version, with conditions;
- the Fairy hook names.

What it takes:
1. Move every project constant out of megas.c (CLASS_RIVAL, FLAG_MEGAS, KEY_STONE, the class special cases) into the config.
2. Make the patch read the build's own tables (not vanilla).
3. A `megas_sync_check.py` in each repo that compares file hashes with the other.
4. Credit lines in both READMEs.

About 2-3 days. Without it the two copies will drift; with it, fixes found in one game's battles reach the other.

### 14.7 Effort: port vs from scratch

| Piece | From scratch (section 10) | Port |
|---|---|---|
| Battle code, trigger, link bit, revert | 4-6 days | ~1 day (config + relink to the Frontier area; R/S area install) |
| Abilities (8 of Hoenn's set) | 5-7 days | 0 for 5 of them (Tough Claws, Strong Jaw, Pixilate, Refrigerate, Aerilate exist); +3-5 days if Rayquaza / the Primals come (Delta Stream, Primordial Sea, Desolate Land, Dragon Ascent: SisterProjectA has none) |
| Items past 638 | (avoided by low ids) | ~1 day (rebuild the tables from our build; our ids) |
| Data, sprites, icons | 5-8 days | ~1-2 days (megas.json has every Hoenn-set row; the still sprites) |
| Our own parts: Birch's question, worker, stone spots, Route 120 branch, per-version trainer table with conditions, docs | 2-3 days | the same, 2-3 days |
| Shared module | — | 2-3 days (optional but recommended) |
| Tests (3 versions, both flags, a real DS) | 2-3 days | 2-3 days |
| **Total** | **3-4 weeks** | **about 1.5-2 weeks** (+3-5 days for Rayquaza / Primals; +2-3 days for the shared module) |

**Order:** let SisterProjectA build and play its Megas first. It finds the first-build risks we would share: sprites, the
stone icons' pairing, the bag with stones past 638. Then port.

## Sources

- SisterProjectA `notes/BOUNDLESS.md` (commit 540eb68), the first study of Boundless Black 2; its decoded ROM, read-only.
- Boundless Black 2 v1.0.8 patch, verified against our dump (all 64 Adler-32 windows).
- pokebw2 decomp (`external/pokebw2_new`): pokegra.c, btl_server_flow.c, btl_pokeparam.c, btlv_input.c, symbols.
- ORAS facts (web; check again before building):
  - [Serebii: ORAS Mega Evolutions](https://serebii.net/omegarubyalphasapphire/megaevolutions.shtml), for the stone locations;
  - [PokéBase: NPCs that Mega Evolve](https://pokemondb.net/pokebase/362587/what-npcs-every-game-that-pokemon-mega-evolve-during-battle);
  - [GamerGuides: Southern Island (ORAS)](https://gamerguides.com/pokemon-oras/guide/walkthrough/feather-badge/southern-island), for the Mega Bracelet from Steven;
  - [GuideStrats: Blazikenite, Sceptilite and Swampertite](https://guidestrats.com/pokemon-oras-blaziken-sceptile-swampert-mega-stones/), for Route 120 and the Route 114 seller.
- Sprite credits: the list the user gave (2026-12-03), from Boundless's site.
- SisterProjectA's Mega design and code (read-only): `notes/MEGAS.md`, `src/code/megas*.c`, `b2tools/patches/kanto_megas.py`,
  `b2tools/main_area.py`, `data/megas.json`, `data/megas_trainers.json`, `CREDITS.md` (commits 49ab3e6, d0d1fce, 115fe76,
  3eaa1d5, 5943af2, e447b5c, a48112e, 665cf41, 372d4d5).
- Our teams: data/hoenn_trainer_data.json, sr-next's data/ruby/hoenn_trainer_data.json, data/emerald/hoenn_trainer_data.json,
  data/emerald/hoenn_rematch.json, data/emerald/frontier*.json, pokeemerald src/frontier_util.c; build logs
  work/release_logs/v4.1_emerald.log and v21.1_ruby.log (ITCM and Frontier-area use).

## Resume here (the port + the stones, 2026-12-03; offline only, nothing built yet)

### State

- **rc1 in-game tests (2026-12-03, done; harness work/agents/megas_test/, gitignored: tools/mb.py, mt.py, intro9.py,
  oldsave.py; results out/<name>/log.txt + pictures).** PASS: the ninth question in all three (YES sets 2565, NO
  leaves it, Fairy NO + Megas YES, mashing A = YES); older saves continue with 2565 unset (S/R/E); the player's Mega
  (S, R reset, E: Y lights the panels, the two lines, form / types / ability in battle, one Mega a side, switch-out
  and back still Mega, base forms after the battle); NO save: Y does nothing and no trainer Megas (S Wally, Phoebe);
  Fairy NO: Mega Altaria Dragon/Flying and Mega Gardevoir pure Psychic, Pixilate's Hyper Voice does not touch a Ghost;
  every story trainer Mega (Maxie, Archie, Wally, the four, Wallace, Steven; E Wattson rematch tier 2 as a double);
  link stand-in (comm mode 1: Y does nothing) and Battle Video stand-in (bag NULL: trainer Megas only); 0 ARM9 bad
  reads in every run (the two soft-reset runs: 4 ARM7 accesses to address 0, pc 0x037ff4f0, during the reset; not
  compared with an unmodded reset).
- **One real bug, fixed offline (bcbc98be, needs the round 2 build in all three versions):** in doubles and multi
  battles the target screen's BattleAction_SetFightParam cleared the player's Mega choice (bit 28): no Mega.
  Megas_TargetMain puts it back. S/R: `b2tools/release_kit/next/megas_doubles.patch` (applies to sr-next, not applied).
  Checked with a same-frame stand-in of the fix (a write hook on the action word): S two-trainer double and E Space
  Center multi both Mega (player + Maxie's Camerupt), base forms after. Battle heap 0x12 at its lowest 14,228 B free
  in the multi (45 KB in the S double), reached at the first turn before any Mega and the same without the player's
  Mega; heap 0x13 >= 320 KB free.
- **Checked from the ROM instead of played (the lead, 2026-12-03):** Wattson's rematch tiers 2-5 (a/0/8/9 file 1
  slots 264-267, parties a/0/9/2 814 + slot) are class 115 doubles with Manectric, and kCast has (115, any, Manectric,
  Manectite 660, FLAG_SYS_GAME_CLEAR); Anabel's Gold team (kTowerBrainMons) has Latios, her class is 9, kCast has
  (9, any, Latios, Latiosite 133); Silver has none. Every row sits behind MegasHere (flag 2565) and the Key Stone.
- **Left for round 2:** the stones (Route 120 gift, world balls), the bag past item 638, a real link battle (melonDS,
  the user) and a real Battle Video. Harness note: in doubles a self-target move (Swords Dance) opens the target
  screen too; mb.py only touches a foe there, so use a damaging move.
- **Ready for the lead's combined test build** (all three versions). Commits on main: 981963f9 (FLAG_MEGA_EVOLUTION
  2565), 0f816eec (shared module, adapter, config, text, art pack), 1d8464a1 (build wiring), 1a5f96de (Route 120),
  00714fb0 (build_rom), 6349a45f (the sr-next patch), then these notes.
- **How it builds:** build_rom.py appends `megas` last whenever our C is on (after followers ... safari_battle, so after
  fairy, new_tms, the key-item text and every Frontier code area user). `HOENN_MEGAS=0` leaves it out, and then text.py
  and fairy.py leave out the Mega text and the ninth question too (`megas.enabled()` is the one switch).
- **Sapphire / Ruby:** `b2tools/release_kit/next/megas.patch`; `git apply --check` against ~/HoennB2_srnext is clean. It
  brings the Frontier code area to S/R (frontier_area.py and frontier_area_boot.c are new there; the image is arc 211
  file 1000, after Black 2's 1000 files).
- **Layout changes (remake the base savestates):** fixed sizes in build_rom.py RESERVE for a/0/0/4 (512 KB), 0/7
  (64 KB), 1/6 (8 KB), 1/8 (8 KB), 1/9 (4 KB), 2/4 (4 KB), 2/5 (96 KB), and a/2/1/1 in S/R (80 KB); text slots
  (text.py MEGAS_SLOT_EXTRA for 0054, 0063, 0064, 0374, 0375, 0481, 0482, 0487). make_states.py needs one more intro press
  (the ninth question).

### Where things are

| What | Where |
|---|---|
| Shared module (the same files go into SisterProjectA) | `b2tools/megas/`: megas.c, megas_abilities.c, megas_items.c, megas_terrain.c, megas_teams.c (new: team twins), megas.json, megas_core.py (all the patch logic), megas_sync_check.py |
| HoennB2 adapter | `b2tools/patches/megas.py` (`check`, `text`, `art`) |
| Config | `data/megas_config.json`: in_game (34 Megas), our low stone ids, sprites, turn order, link, `elite_four`, per-version trainer rows, Wally's twin |
| Generated | `src/text/megas/overrides_megas.json` (`megas.py text`), `src/sprites/megas/megas_art.narc` (`megas.py art`, from Boundless's ROM) |
| Ninth question | fairy.py `mega_flag` / `intro_script` (4 entries more in the resident pool's list: TALK 38, YES_NO, SET 1, SET 0) |
| Fairy-off types | fairy.py `retype_rows`: Mega Gardevoir Psychic, Mawile Steel, Altaria Dragon/Flying, Audino Normal (records 722, 724, 730, 743), from megas_core `fairy_off_types` |
| Key Stone + starter's stone | `src/field_scripts/scenes/Route120.inc` after the Devon Scope (FLAG_MEGA_EVOLUTION unset: as before); text line 30 of scenes/Route120.txt |
| IDs | flag 2565; Key Stone 622; stones 639-685 (SisterProjectA's) and Alakazite 115, Pinsirite 129, Gyaradosite 130, Kangaskhanite 131, Latiasite 132, Latiosite 133, Gengarite 426; records 710-743; sprite files 15080-15759; icons 1516-1583; abilities 165-177; battle text 0018 lines 1159-1164 |
| Code | the Frontier code area: 9,916 B (S/R), 10,168 B (Emerald) of its 64 KB |

### Offline checks (all pass)

- `python3 b2tools/patches/megas.py check`: stone ids; compile + link for all three versions; 47 of 47 hook sites and
  contexts as expected in Black 2's build and in our decomp's; our other patches near a site (4, all checked: other
  overlays or call-by-address mentions); the trainer table against our teams (base, other-regions, Emerald's rematch
  tiers, Wally's twin); the story (Route 120's defines and line, the question's line); the art pack.
- `script_check --sources`: Sapphire 0 open; Emerald 0 open (6 accepted, Black 2's own tutors).
- text.py with Megas, all three versions: every system file in its fixed slot (a/0/0/2 has 137 KB to spare).
- fairy.c compiles with the 26 retype rows (+16 B of ITCM); the intro list checked on hoenn_intro's ov294.
- `python3 b2tools/megas/megas_sync_check.py`: exit 2 (SisterProjectA has no b2tools/megas/ yet).

### Sprites and the battle heap (decided: cut, the default)

- Black 2's MCSS loader reads all of sprite file 8 / 17 into the battle heap but uses only its first 0x40 bytes (the quad
  table). Boundless's files go on with a "B2ST" flipbook that Black 2 never reads. The movement SisterProjectA saw is the NANR cell
  animation (files 4-7), so the cut keeps the same animated look.
- Measured: whole files cost up to 37 KB per front load (Kangaskhan) and 42.5 KB per back load (Abomasnow); Black 2's
  largest is 15.3 / 16.0 KB (Reshiram). Cut, the largest Mega load is 2.8 KB front (Swampert) / 2.4 KB back (Steelix).
- So `sprites: cut` is the default; `whole` stays as a switch. ROM cost of the 34 Megas' sprite files: 224 KB.

### Section 14: what turned out different

- 14.3: abilities: SisterProjectA now has 13 new ones (165-177: Innards Out, Stalwart, Piercing Drill too). The Primals' three
  would be 178-180, not 175-177. Latiasite / Latiosite took 132 / 133. FIRST_RECORD is 710 here (a/0/1/6 already has 710
  files), not SisterProjectA's 1100.
- 14.4: SisterProjectA added the Fairy-off types (2a6614f) for six Megas; the module now computes them (each Fairy slot takes the
  base form's Black 2 type), which gives exactly SisterProjectA's six values.
- 14.2: the S/R loader is about 70 B of ITCM (not 128 B); S/R has about 12 KB of ITCM left.
- Not in section 14: Battle Video playback zeroes the battle setup, so the bag is NULL there (handled: a NULL bag counts as
  having the Key Stone for the recorded trainer; the player's Y needs a real bag). Link battles needed an explicit check
  (SisterProjectA lets Megas through links; ours: `link_battles: false`). LLVM turns `x % 6` and subtraction loops into a libgcc
  call, which area code can't link: the slot is computed with compares.
- 13.2's "post-game" Elite Four became "always" (section 12).

### For SisterProjectA (handing back): what would change in its files when it takes the shared module

Ported from SisterProjectA's code as of 2a6614f (the bag redraw after a hand move, the trainer-Mega path, the panel glow, the
Fairy-off types, Innards Out / Stalwart / Piercing Drill are all in). Changes against its files:
1. src/code/megas*.c -> b2tools/megas/*.c; the project constants (FLAG_MEGAS, KEY_STONE, the text lines, kMegas, kCast,
   switches) come from a generated `megas_config.h` instead of megas_data.h / -D flags.
2. kCast rows are general: class, trainer id, party slot, an event flag (each may be "any"). SisterProjectA's CLASS_RIVAL +
   FLAG_GAME_CLEAR special case becomes two data rows (data/megas_trainers.json -> its config).
3. `MEGAS_IN_LINK` (SisterProjectA: set `link_battles: true` to keep today's behaviour), `MEGA_RECALC_ORDER` (SisterProjectA:
   `turn_order: gen7`, its current rule).
4. NULL checks: the save's EventWork, the bag (Battle Video), MegaGlow's palette fade.
5. The trainer Pokémon's party slot without division (no libgcc helper).
6. megas_items.c: the last item id (685) is a parameter in the asm (ITEM_LAST_NEW_HI / LO), not a literal.
7. Ability call sites are hooked only when an in-game Mega has that ability; the terrain code only with Electric Surge.
8. New megas_teams.c (team twins: a trainer's Pokémon swapped on Megas-YES saves; SisterProjectA: none, so not hooked).
9. Item names with an article: "an" before a vowel (SisterProjectA wrote "a" for all).
10. kanto_megas.py's logic -> megas_core.py (class Megas); kanto_megas.py becomes an adapter like our megas.py. Its config
    needs: `low_ids_from_table: true`, `free_ids`, `in_game`, `first_record: 1100`, `first_slot: 69`,
    `battle_text_first: 1159`, `turn_order: gen7`, `link_battles: true`, and `sprites` (cut is recommended: the heap).
11. fairy.py's MEGA_OLD_TYPES table -> megas_core `fairy_off_types` (the same six values, computed).
12. megas_sync_check.py in both repos.
13. Placement stays each project's choice: SisterProjectA's ITCM build or our Frontier code area (the module's `build()` takes a
    base address and a compile/link function).
14. New megas_stones.c (the stones in the world: Megas_SpawnFlag at ov012 CheckNPCSpawnFlag's literal 0x02168020; shows a
    range of object flags only on Megas-YES saves with the gate flag and each row's flags). Optional: megas_core.py
    `config_header(..., stones=...)`, `build(..., stones=True)`, `hooks(..., stones=True)`, `contexts(..., stones=True)`
    (all default off, so SisterProjectA's build is unchanged until it places stones; its item-ball slots and gate flag are its
    own choice).

### In-game tests for the combined build

1. **New game, YES:** nine questions; the ninth's text; mashing A = YES. **NO** save and an **older save** (v21.1 / v4.1):
   no ninth answer stored, Route 120 as before, no Megas anywhere, every team as before (Wally keeps Gardevoir).
2. **Route 120 on a YES save:** after the Devon Scope, Steven's Key Stone line; Key Stone in Key Items; the right starter
   stone (Treecko / Torchic / Mudkip start).
3. **Bag:** Items pocket past 638: names, descriptions, icons; the stones as one block at the bottom in dex order after a
   hand move and after both sorts; the Key Stone's icon and text.
4. **Player Mega:** Y on the move screen toggles it (panels glow), Mega at turn start in Gen 6 order, the line, sprite,
   icon, types, ability; the form kept on switch-out and back after the battle. A double battle with two Megas (heap).
5. **Trainer Megas (YES):** Emerald Maxie at Magma Hideout (after Route 120); Archie / Maxie at Seafloor Cavern; Wally at
   Victory Road (Gallade, Mega Gallade); each Elite Four ace on the first challenge; Steven (S/R Champion) / Wallace
   (Emerald); one Emerald Gym rematch (game clear); one Brain's Gold battle. Mt. Chimney: never a Mega.
6. **Fairy NO + Megas YES:** Mega Gardevoir pure Psychic, Mega Altaria Dragon/Flying; Pixilate does nothing.
7. **Link battle:** no Megas (Y does nothing). **Battle Video** of a Mega battle plays back.
8. **S/R only (new there):** boot, soft reset and a battle after the reset (the Frontier code area loader in S/R).
9. **Save / Continue:** the answer and the Key Stone survive; Megas still work after Continue.
10. **Bad-read watcher** (work/agents/v19_melon/w.py, WATCH=1) on 4 and 5; a real DS run for 4 (heap).
11. `HOENN_MEGAS=0` builds and plays as before (one quick boot), if the lead has time.

### The Mega Stones in the world (done offline 2026-12-03; for the next combined build)

Commits on main: 3534d77b (the balls and their gate), 9b709365 (the gifts, the Audinite ball), 1b6797ba (checks run on
sr-next too), 38562f7a (`b2tools/release_kit/next/megas_stones.patch`: on sr-next f8f1e5ce, `git apply --check` clean;
its generated files are made from sr-next's own data, and `megas_stones.py check` passes on a copy of sr-next with it).

**The gate (in C, no zone scripts).** `b2tools/megas/megas_stones.c` (shared module) replaces the literal of ov012
CheckNPCSpawnFlag (0x0216801c: `ldr r3, [pc]; bx r3; .word EventWork_FlagGet`, the literal at 0x02168020) with
Megas_SpawnFlag. Both spawn paths ask it before an actor exists: SpawnAllZoneNPCs (every zone load: warps, and the zone
swap on foot after the zone-init scripts) and SpawnZoneNPCByUID (ActorAdd). Every flag outside 1460-1499 gets
EventWork_FlagGet's own answer. A flag in that range shows its object only with FLAG_MEGA_EVOLUTION (2565), the Key
Stone (FLAG_RECEIVED_DEVON_SCOPE), the row's extra flags, and while the flag itself is clear (the item-ball script sets
it on pickup); a range flag without a row, or a NULL EventWork, is never shown. So one flag per stone, nothing set or
cleared at zone change, and a NO save or an older save (no 2565) never makes a stone object.
- Balls: Black 2's item-ball slots 361-400 (script 6999 + n in file 1240, flag 1099 + n); 370 skipped (Black 2's 0496.s
  sets 1469); Hoenn's own balls use up to 184. `fix_1240` (gen_items.py calls it) makes each slot's script give its stone.
- Gifts: `src/field_scripts/scenes/megas_gifts.inc` (generated): `mg_gift_<slot> skip` right after the person's greeting
  tests FLAG_MEGA_EVOLUTION, the Key Stone and the gift's flags in the script, else jumps back to the person's own
  script. Received flags 1489-1492, 1494 (no object has one). Lines after each room text file's own, per version:
  `src/text/megas/[ruby/|emerald/]overrides_megas.json` (megas.py text; text.py takes the build's version file).
- The Altaria fan is a new person (Lilycove Contest Lobby, ScriptEntry 12, WOMAN_2) whose spawn flag is a stone flag
  (1495, slot 396): the same gate shows her.
- Data: `data/megas_config.json` "stones"; generated `data/story/megas/stones.json` (story.py loads it only under
  megas.enabled()); uid 500 + slot - 360.

**Where** (S/R/E = versions; "crisis" = FLAG_DEFEATED_SOOTOPOLIS_GYM, "Champion" = FLAG_SYS_GAME_CLEAR, "other regions" =
FLAG_OTHER_REGIONS; every row also needs FLAG_MEGA_EVOLUTION and the Key Stone):

| Slot | Stone | Where (map tile) | How | Needs | In |
|---|---|---|---|---|---|
| 361 | Mawilite | VerdanturfTown (18,18) | ball | | SRE |
| 362 | Aggronite | RusturfTunnel (8,1) | ball | | SRE |
| 363 | Manectite | Route110 (10,41) | ball | | SRE |
| 364 | Medichamite | MtPyre_2F (1,6) | ball | | SRE |
| 365 | Banettite | MtPyre_Summit (24,2) | ball | | SRE |
| 366 | Sablenite | SootopolisCity (14,22) | ball | crisis | SRE |
| 367 | Absolite | SafariZone_Southwest (33,16) | ball | | SRE |
| 368 | Glalitite | ShoalCave_LowTideIceRoom (2,24) | ball | | SRE |
| 369 | Sharpedonite | AquaHideout_B2F (24,21) | ball | Champion | SE |
| 371 | Sharpedonite | SlateportCity_OceanicMuseum_2F (17,4) | ball | Champion | R |
| 372 | Cameruptite | MagmaHideout_B2F (29,21); Emerald MagmaHideout_4F (43,10) | ball | Champion | RE |
| 373 | Cameruptite | MtChimney (10,6) | ball | Champion | S |
| 374 | Salamencite | MeteorFalls_B1F_2R (7,3) (surf) | ball | Champion | SRE |
| 375 | Metagrossite | MossdeepCity_StevensHouse (7,2) | ball | Champion | SRE |
| 376 / 377 | Latiasite / Latiosite | SouthernIsland_Interior (10,6) / (16,6) | balls | Champion | SRE |
| 378 | Alakazite | SlateportCity (12,33) | ball | | SRE |
| 379 | Gyaradosite | Route123 (28,7) | ball | | SRE |
| 380 | Pinsirite | Route124 (78,26) (surf) | ball | | SRE |
| 381 | Heracronite | Route127 (70,78) (surf) | ball | | SRE |
| 382 | Ampharosite | NewMauville_Inside (24,36) | ball | crisis | E |
| 383 | Houndoominite | LavaridgeTown (18,16) | ball | crisis | E |
| 384 | Lopunnite | MauvilleCity (35,15) | ball | other regions | SRE |
| 385 | Garchompite | MeteorFalls_1F_2R (7,8) | ball | other regions | SRE |
| 386 | Lucarionite | LilycoveCity_ContestLobby (11,2); Emerald (19,2) | ball | other regions | SRE |
| 387 | Abomasite | Route123 (11,6), the Berry Master's garden | ball | other regions | SRE |
| 388 | Audinite | LilycoveCity (27,20), below the Pokémon Center | ball | other regions | SRE |
| 390 / 395 | the two starter stones Steven did not give | Route 114, the Fossil Maniac's little brother | gift (VAR_STARTER_MON) | Champion | SRE |
| 391 | Gardevoirite | Verdanturf, Wanda | gift | crisis | SRE |
| 392 | Altarianite | Lilycove Contest Lobby, the Altaria fan (9,5); Emerald (17,5) | gift (an Altaria in the party) | | SRE |
| 393 | Galladite | Fallarbor, Prof. Cozmo (after the Aurora Ticket) | gift | Champion, other regions | SRE |

Not placed: Kangaskhanite, Steelixite, Gengarite (trainer-only); Ampharosite, Houndoominite in S/R (no Mareep/Houndour).
**Simpler than the plan:** both Lati stones are balls on Southern Island (no Mom gift); Metagrossite is a ball in
Emerald too (not tied to the Beldum gift); Audinite is a Lilycove ball (the Pokémon Center rooms are generated); the
crisis is the 8th badge flag.

**Offline checks (all pass, main and the sr-next copy):** `python3 b2tools/patches/megas.py check` (49 of 49 hook sites
and contexts with the stones; the three versions' Mega text current; then `megas_stones.py check`): every in-game stone
placed once per version; all slots free (Hoenn balls, Black 2 scripts, data files, hoenn.h); generated files current;
FLAG_MEGA_EVOLUTION set by no script of ours, Black 2's or any of the 44 release tags (only fairy.py's ninth answer);
each tile in its version's Gen 3 map (walkable land or surf water, nothing else on it, reached from a warp or the edge,
not the only way through, not next to a warp, not tall grass) and no two of ours on one tile; each object's zone; the
gate itself compiled for this computer with each version's table and run on 228 / 228 / 244 flag states (NO save, older
save, YES before / after the Key Stone and each condition, picked up, NULL EventWork, range edges, other flags); per zone
"NO / older saves hidden, YES shown" for every ball and the fan; the gifts: include + one macro call per giver (the fan
from her ScriptEntry 12), line numbers against each version's room text file, no other text set touching those files,
widths <= 208 px (font 0, a 7-W name). `script_check --sources`: Sapphire 0 open, Ruby 0 open, Emerald 0 open (6
accepted, Black 2's tutors). Code: 10,540 B (Emerald) / 10,272 B (S/R) in the Frontier code area.

**Material cache (notes/NPC_LIMIT.md):** the balls use object code 110 (most of these zones already have item balls); the
fan adds code 53 to the Contest Lobby (23/32 before). The build's npc_check step counts every spawn flag as clear, so
it sees all of them: check its report for zones 161 (the lobby) and Emerald's Route 123.

### In-game tests: the stones (next combined build)

1. **NO save and an older save** (v21.1 / v4.1): no stone ball and no Altaria fan anywhere (Verdanturf, Slateport,
   Lilycove + its Contest Lobby, Route 123, Mt. Pyre); Wanda, Cozmo and the Fossil Maniac's brother say only their old
   lines, also after the game.
2. **YES save before Route 120:** no balls, no fan; the givers as before.
3. **After the Key Stone:** leave and re-enter (warp) Verdanturf: the Mawilite ball is there; walk into Route 110 from
   Slateport on foot (zone swap, no warp): the Manectite ball under the Cycling Road. Pick one up: the stone, the ball
   gone, still gone after a save + Continue and after re-entering.
4. **Each version's own:** Sapphire Mt. Chimney summit Cameruptite and Aqua Hideout Sharpedonite; Ruby Oceanic Museum 2F
   Sharpedonite and Magma Hideout Cameruptite; Emerald Magma Hideout 4F Cameruptite, New Mauville / Lavaridge
   (Ampharosite / Houndoominite, after the 8th badge). All after the Champion except the last two.
5. **Conditions:** the Sootopolis ball only after the 8th badge; Champion-only balls hidden before the Hall of Fame;
   the other-regions balls (Mauville, Meteor Falls 1F, Contest Lobby, Route 123 garden, Lilycove) only on a save with
   Pokémon from other regions.
6. **Gifts:** the Fossil brother (after the Champion) gives the two starter stones the player did not get from Steven
   (try one start: e.g. Torchic -> Sceptilite + Swampertite); Wanda after the 8th badge; Cozmo after the Champion with
   other regions on (the Aurora Ticket first if not yet given, the stone on the next talk); the fan: without an Altaria
   her wish line, with one the Altarianite. Each with a full Items pocket: "The Bag is full", nothing set, works later.
7. **Real DS (or melonDS + the bad-read watcher):** a few zone loads with balls present (warp and on-foot swap), the
   Contest Lobby with the fan and the ball (sprites all drawn).

#### Round 2 results (Emerald rc2 20caab04 from main f5178474, 2026-12-03; only what could freeze or never ran)

All pass, with 0 ARM9 bad reads at every step (melonDS + the watcher). Tools: work/agents/megas_test/tools/stones.py
(in-game) and stones_data.py (data).
- **Doubles Mega (bcbc98be):** one double battle, Mega + a damaging move: the Mega line, form (257, 1), base forms
  after. 5/5.
- **Gate NO:** Megas off, Devon Scope on: no ball in Verdanturf. **YES:** the Mawilite ball after a warp in; the pickup
  gives (657, 1), sets flag 1460, removes the ball; the Bag shows "Mawilite x1" with its text; save + Continue: the ball
  still gone, the stone still there. Walking north from Slateport (266, 330): Route 110 begins at z 322, and the
  Manectite ball (uid 567) is at (258, 261).
- **Givers, once each (conditions set in RAM):** the brother (Champion, starter 0): Blazikenite + Swampertite, flags
  1489 + 1494. Wanda (841): Gardevoirite, 1490. Cozmo (Champion + 2362): Galladite, 1492. The fan (an Altaria in the
  party): Altarianite, 1491. Each ends free in the field.
- **Data, all three rc2 ROMs:** the gate table appears once (E 26 rows, S/R 24); each ball and the fan has the right
  uid, flag, script and model; no stray stone flags or uids; each ball's script gives its stone; each giver's room
  script holds its flags and stones. Black 2's unreachable zones 246-248 also use slots 361-369 (flags 1460-1469). This
  is harmless because no warp leads there.
- **Test lesson:** a test warp has to use Black 2's pattern (h_warp_arrive: FadeOutBlack, RTReserveScript 10017,
  FadeWait, MapChangeCore). With a bare MapChangeCore, talking to anyone in the arrival zone hangs in
  TCBExMgr / GFL_BGSys on NULL. Real scripts are not affected (they use h_warp_arrive).

### Round 3: SisterProjectB's touch button and Mega animation (ported offline 2026-12-04; nothing built yet)

The user asked for both (SisterProjectB is read only; the Mega part only, no Z-Moves). Both are in the shared module and
switched on in data/megas_config.json ("touch_button", "animation"); SisterProjectA gets neither unless its config says so.
- **Touch button** (b2tools/megas/megas_touch.c + megas_touch.py; Alola's touch_buttons.c / .py, 6ad82a5 + d1c91af):
  a pearl-white MEGA button, 80 x 48 at the move screen's bottom left (touch x 0-79, y 144-191). It shows only when
  Megas_May is true. A tap calls Megas_Toggle (the same as Y: the sound, the glow, bit 28), and the button is lit while
  the bit is set. It goes on the target screen, after a move or Back, and at every lower-screen change (ov168
  0x021EAA46 `bl BtlvInput_ClearScreen` -> TB_ClearScreen). Never in triple or rotation battles. The move screen's two
  literals now go to TB_MoveMain / TB_MoveInit, which call Megas_MoveMain / Megas_MoveInit. The frame is Black 2's Back
  button, read from the ROM's a/0/1/1 at build time (no Black 2 picture in git); lower BG palette 14. The build asserts
  that palette 14 is empty and that no move or target map uses it (checked in Black 2's data and in our Sapphire and
  Emerald test ROMs; all three rc2 ROMs have Black 2's a/0/1/1 except the Fairy palette 0x23c). The art is
  byte-identical to Alola's generator.
- **Animation** (b2tools/megas/megas_anim.py, spa.py, um_read.py; Alola's moveanim.py mega_spa / mega_end_spa and
  mega_evolution.s / mega_end.s, as after 17f6fb2 and 2ccc3ac): a/0/0/6 files 739, 740 (29,672 + 13,088 B) and a/0/6/6
  effects 0x2a4, 0x2a5 (596 + 392 B), all byte-identical to Alola's builders and assembler. MegaEvolve plays MEGA after
  the "reacting" line and MEGA_END after the form change. Megas_StartFormChange (ov167 0x021B8A12) changes a Mega at
  once, with no mosaic. Its sounds (SEQ_SE_SDEMO_03, SHINKA_W060C, W229_KIIN) are not touched by hoenn_music's slots.
  The textures come from the user's Ultra Moon dump, read in place (roms/ultramoon.where: the handheld over adb). They
  are kept in work/megas_anim/um_cache (git-ignored); SisterProjectB's cache is read in place as a fallback. Never in git.
  Alola never ran the post-17f6fb2 version in a ROM.
- **Fixed sizes:** build_rom.py RESERVE[6] = 128 KB and RESERVE[66] = 8 KB (new: the layout changes once, so make the
  base savestates again). Frontier code area: megas grows by 2,712 B (Emerald) / 2,708 B (Sapphire, Ruby).
- **Round-3 test (the minimum, with the bad-read watcher):** (1) A single battle with a stone holder (e.g. the
  Sapphire_Mega_battle save: Blaziken @ Blazikenite). The button shows. A tap lights it and Y turns it off again. A
  move: the button goes, the animation plays once (the ball closes, white sprite, the form at once, the ball breaks),
  "has Mega Evolved!", and the next turn's move screen has no button. (2) A double battle: the button shows, a tap,
  a move: the target screen has no button; a target: the Mega and its animation. Each with 0 ARM9 bad reads and
  nothing missing on screen while the particles play (the polygon and sprite limits). The look and sound are the
  user's call in melonDS.

### Later (not in this build)

- **Rayquaza and the Primals:** Mega Rayquaza (Dragon Ascent, no stone), Primal Kyogre / Groudon (Red / Blue Orb: our
  534 / 535 are key items today), and their abilities Delta Stream, Primordial Sea, Desolate Land (new code: SisterProjectA has
  none; ability ids 178-180). Text slots and RESERVE already leave room.
- ~~**The lab worker** who switches Megas on / off later~~: built 2026-12-04, in this update (section 8).
