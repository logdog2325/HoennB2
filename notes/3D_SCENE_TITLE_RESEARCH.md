# A 3D Rayquaza scene and a custom title screen: tools and pipeline (research 2026-12-03)

User question: what tools or plugins would be needed for (1) a 3D version of Emerald's scene where Rayquaza stops
Groudon and Kyogre ("at the end of Emerald") and (2) a custom title screen. Research only: nothing was built, patched,
downloaded or installed, and no ROM changed. The only file changed is this note.

Sources: `bw2/` = `external/pokebw2` (decomp); `pem/` = `external/pokeemerald`; "bytes" = read from
`bw2/extract/b2_us/files` or the decomp's built binaries `bw2/build/b2_us/build/`. Tags: **[code]** read in C, asm or
scripts, **[bytes]** checked in the data this session, **[web]** from the linked page (2026-12-03), **[inferred]**
consistent with the evidence but not traced or tested.

## 0. Short answer

- **Which scene:** almost certainly **Emerald's Sootopolis scene** (pokeemerald `src/rayquaza_scene.c`, played by
  `special Script_DoRayquazaScene` only in `SootopolisCity/scripts.inc`), the climax of the team plot. The second
  candidate is the last part of **Emerald's opening movie** (`pem/src/intro.c` scene 3: "A fight between
  Groudon/Kyogre ends with Rayquaza", then the title). The credits are ruled out: `credits.c` has no legendaries. §1.
- **No tool writes DS animation straight out of Blender.** The working open pipeline (also the community's) is
  **Blender (COLLADA) → CTRMap-CE + CTRMapV writers → NSBMD/NSBCA/NSBTA/NSBVA**. We already have CTRMap.jar and
  CTRMapV 1.4.1 (the latest) in `tools/`, and we already drive CTRMapV's NSBMD writer headless (`b2tools/java/ToNsbmd.java`).
  CTRMapV 1.4.1 also contains NSBCA, NSBTA and NSBVA writers; nothing writes NSBTP or NSBMA. §4, §5.
- **Black 2 already has the player:** its 3D demo engine (overlay 293, `Call3DDemo`) plays models, skeletal and
  material animations, a camera path and timed sounds/fades from data (a/1/5/8 + a table in ov293). HoennB2 already
  uses it for the boat trips. A Rayquaza demo can probably be mostly data in an unused demo slot. §3.
- **What we would build:** a skinned-model + animation driver over CTRMapV, small Python writers (camera path,
  NSBTP/NSBMA if needed, the demo table), Blender export scripts and a budget checker. About 1.5–2.5 weeks of tool
  and code work. §6, §8.
- **The long pole is the art:** no DS-sized 3D models of Rayquaza, Groudon or Kyogre exist anywhere. §7.
- **The user's own Omega Ruby dump has usable sources** (§7.1):
  - ORAS's *overworld* models of all three: 2,446–2,930 triangles, 33–38 bones, one 512×256 texture each. They need
    cutting by roughly 25–65% for the DS.
  - The battle models: 7,000–11,400 triangles and 57–178 bones, so they need far more work.
  - The cutscene animations, incl. the opening movie's Groudon-vs-Kyogre fight.
  - A small Python reader (written this session, outside the repo) already reads them in place.
  - Anything derived from them would have to ship in the release patch. That is the user's call.
- **Biggest risk: the 2048-polygon limit on real DS/3DS.** Black 2's own legendaries are 1,340–1,910 polygons each, so
  three legendaries at that detail plus a background do not fit one frame. It needs a per-shot budget, cheaper models
  for the wide shots, and a per-frame polygon count in the emulator. §9, §10.
- **Claude side:** no Claude Code plugin or registry connector for Blender exists in the user's catalog. The community
  MCP server **MCP for Blender** (formerly blender-mcp) works on macOS. It is optional: Claude can already run Blender
  headless from the shell, as `b2tools/blender/` does. §11.
- **Title:** a 2D custom title needs only art plus the existing `title_art.py` packers. A 3D title can reuse Black 2's
  own Kyurem title engine (ov162, decompiled C) with the same Rayquaza assets as the cutscene. §12.

## 1. Which scene the user means

| Candidate | Where in Emerald | In HoennB2 today | Fit with "Rayquaza stops Groudon and Kyogre at the end" |
|---|---|---|---|
| **Sootopolis scene** (`pem/src/rayquaza_scene.c`) | Ch10, after Sky Pillar: the end of the team plot, just before the 8th Gym | **Ported as 2D**, as-is: pokeemerald's own C and graphics run on the DS (`b2tools/patches/emerald_rayquaza_scene.py` + `.c`, script command 494, `src/include/em_rayquaza_scene.inc`; called twice in `scenes/emerald/SootopolisCity.inc`) | **Best.** The file's own header says it is "the cutscene showing Rayquaza arriving to settle the Groudon/Kyogre fight" [code]. Five shots: the duo fight in a thunderstorm, Rayquaza takes flight, descends through the clouds, charges, chases them away; plus a short fight-only version |
| **Opening movie, scene 3** (`pem/src/intro.c`) | before the title | **Not ported.** Boot goes from the Game Freak logo to the title; only its music (`mus_intro`) is used (`notes/MUSIC.md`, `patches/title.py` doc) | Possible. It ends with Rayquaza appearing, and it leads into the title, which the user also asked about |
| Ending / credits (`pem/src/credits.c`) | after the Hall of Fame | n/a | **No.** `credits.c` has no `SPECIES_`, Rayquaza, Groudon or Kyogre [code] |
| Sky Pillar awakening | Ch10 | field scene (camera pan, cries) | Rayquaza wakes there, but it does not stop anyone |

**Conclusion:** Sootopolis. Worth one question to the user: "the Sootopolis scene, or the opening movie before the
title?" The same three models and rigs would serve both, and the title too (§12), so the answer changes the shot list
but not the toolchain.

**Per version:** the scene is Emerald-only. In Sapphire and Ruby the player ends the crisis by catching Kyogre or
Groudon in the Cave of Origin, and Rayquaza is post-game (`notes/EMERALD_STORY.md` §Ch10). Sapphire/Ruby builds must
not change.

## 2. What HoennB2 does now

- **Rayquaza scene (Emerald):** 2D, byte-faithful port. pokeemerald's `rayquaza_scene.c` and its engine files
  (`sprite.c`, `task.c`, `bg.c`, `palette.c`, `dma3_manager.c`, `trig.c`) are compiled by arm-none-eabi-gcc into one
  file. It is appended to arc 211 ('EMRQ'), with a stub in the Frontier code area and script command 494. Its
  51 graphics files are the user's Emerald dump's own compressed bytes. Sounds are Black 2 stand-ins, plus Rayquaza's
  Black 2 cry [code: `patches/emerald_rayquaza_scene.py` doc]. The scene script closes the field, runs the scene and
  opens the field again on a black screen, like Black 2's 3D demos (`em_rayquaza_scene.inc`).
- **Title (all versions):** ov162 `TitleG3D_*` (Black 2's 3D Kyurem) is replaced in place by
  `patches/title_scene.c`, which plays each version's own GBA title scene (Emerald: Rayquaza and clouds from
  pokeemerald's files). The top screen has a Gen 5-style logo, Black 2's crystal strip and PRESS START (`notes/RESEARCH_TITLE.md` §9–10,
  `notes/DECISIONS.md` 2026-10-12). Switches keep the older titles: `HOENN_TITLE_MCSS=1` (Black 2's animated
  battle sprite) and `HOENN_TITLE_STILL=1`.
- **3D demos:** `src/field_scripts/common/boat.inc` plays Black 2's demos 4 (Briney's boat) and 26 (the ferry).
  `patches/boat_demos.py` hides Castelia's pier in a/1/5/8 by turning mesh draw commands into NOPs, keeping file
  sizes the same.
- **Our G3D writer today:** `b2tools/java/ToNsbmd.java` drives CTRMapV's `NSBMDWriter` from DAE/OBJ. Options:
  `--vcol` (vertex colours), `--tex` (embedded textures, as the trainer-card badges use), `--quads` (flat triangle
  pairs written as DS quads: the 2048-polygon fix, `notes/WORLD.md` "The DS's 2048 polygons a frame").
  `b2tools/java/MergeNsbtx.java` and `b2tools/nsbtx.py` handle texture files. `b2tools/nsbmd_fix.py` makes each polygon's first vertex
  absolute, working around a CTRMap writer bug. Nothing in b2tools writes NSBCA, NSBTA, NSBTP, NSBMA or NSBVA yet.
  All our models are static: rigid, one node, no animation. The only "animated" models we ship are Black 2's own,
  copied as they are.

## 3. Black 2's own 3D: title and cutscenes

### 3.1 The title (overlay 162): decompiled and data-driven
Fully covered in `notes/RESEARCH_TITLE.md` §1:
- `bw2/src/ov162/title.c` loads three actors from a/1/5/8 (ARCID_DEMO3D_RESOURCE 158):
  - 447 `title_b_01` (Black Kyurem: 25 joints, 9 textures) with 446 BCA (7,781 frames);
  - 449 with 448 BCA (ice and rock pieces);
  - 451 with 452 BTA and 450 BCA (mist).
- A camera-curve file (453) drives the camera.
- VRAM: textures 256 KB (banks A+B), texture palettes 64 KB (E), and VRAM D for the motion-blur capture.
- The code is generic: `sResources` / `sActors` / `CURVE_FILE` are tables.
- **New models and animations need no new code.** The only fixed numbers are the curve frames 7001 / 7300 / 7780
  (`title.c:59-61`) and the cry species/form, which HoennB2 already patches.

### 3.2 Cutscenes: the 3D demo engine (overlay 293)
- **Entry points** [code]:
  - script command 0x154 `Call3DDemo id, param` → `Event3DDemo_Create` (`bw2/src/ov012/scrcmd_proc.c:257`,
    `bw2/src/ov012/event_3d_demo.c`) → queues overlay 293 with `Demo3DParam` (`bw2/include/app/demo3d.h`);
  - also from the game-clear event (demo 6 in Black 2, 7 in White 2: the ending) and from the first field load (demo 5,
    the opening).
- **Not decompiled:** ov293's units are `demo3d.c`, `demo3d_graphic.c`, `demo3d_engine.c`, `demo3d_data.c`,
  `demo3d_cmdsys.c` and `demo3d_exp_c_cruiser.c`, and none is marked complete in its `delinks.txt`. Base 0x021A1B20.
  ov293 is compressed and signed, like the ov162 and ov036 that HoennB2 already patches.
- **The demo table** [bytes]: at 0x021A6E4C, 27 entries × 20 bytes: `(scene header*, command list*, ?*, actor list*,
  actor count)`.
  - The scene header's first u16 is the camera-curve file in a/1/5/8.
  - Curve files are **the title's format** (u32 frame count, flags `00 01 01 00`, then 24 bytes a frame: Euler
    rotation in degrees and the position, as f32; `notes/RESEARCH_TITLE.md` "Camera-curve format"). Checked in curves
    263, 441, 445, 453, 468 and 472–474: 24.0 bytes a frame in each. The rotation turns forward (0, 0, −1) and up
    (0, 1, 0) (arm9 0x0208FFF8 / 0x02090004) [bytes].
  - Actors are lists of a/1/5/8 file ids: model first, then its animations. Demo 11's lists read
    `447, 446` and `451, 452, 450`: **demo 11 is the title's Kyurem set played as a demo**, with camera 453 [bytes].
  - The other header fields (lights, colours, fog?, flags) are not decoded.
- **Command list** [bytes]: 40-byte records `(cmd, frame, 8 params)` ending in 19. Types seen in all 26 demos:
  - 1 = sound effect, 2 = stop SE, 3 = SE volume/pan;
  - 6 = BGM, 8 = BGM fade/volume, 10 = screen fade, 19 = end;
  - 11, 14, 15 and 18 are not decoded. 14 takes a text id in the Ferris-wheel demo; 18 takes fx32 values.
  - Frames run at 30 fps (`common/boat.inc`).
  - **No cry command was seen.**
- **What a/1/5/8 holds:** 479 files: 156 BMD0, 96 BCA0, 76 BTA0, 47 BMA0, 39 BVA0, 39 BTP0, and about 26 camera curves.
  So Black 2's demos use **every** G3D animation type [bytes].
- **Demos Hoenn never plays:** every one except 3, 4 and 26 (`src/` grep). Demos 16–22 are the Giant Chasm / Kyurem
  scenes. Their models `ak_*`, `bk_b03`, `wk_w03` and `km_00` and the backgrounds `bg_*` are the closest Black 2
  equivalent of "legendaries in a 3D cutscene". Demos 20/21/22 have 6/5/4 actors and curves of 1,100/870/1,010
  frames [bytes].
- **The opening movie** is overlay 264 (`cdemo_main.c`). HoennB2 skips it (`patches/title.py`).

### 3.3 Can we reuse them?
| Need | Black 2 has it? | New code? |
|---|---|---|
| Skinned models, skeletal animation (BCA), UV scroll (BTA), texture flipbook (BTP), material colour (BMA), visibility (BVA) | yes, both engines (title: BMD/BCA/BTA) | no |
| Camera path | yes, the curve file; sampled per frame, so hard cuts between shots are free | no; a writer (§6) |
| Timed SE, BGM, fades | Demo3D command list | no |
| Rayquaza's cry | not in the decoded Demo3D commands | play it from the field script before the scene; or a small hook; or an SE stand-in |
| Rain, lightning, flashes, screen shake | lightning = fade command; the rest is unknown (commands 11/15/18 undecoded; 2D layers in ov293 unknown) | maybe: rain as a BTA-scrolled quad (cheap) or a hook |
| More actors than an existing entry has | the table is fixed-size rodata | repoint the entry to new lists: needs room in ov293, or reuse a big entry (demo 5: 7 actors; 17/20: 6) |

**Recommendation:** use **Demo3D** for the Sootopolis scene. Put it in two unused entries (the fight-only version
and the full version, matching `em_rayquaza_scene 0/1`), for example demos 20 and 21. Replace their a/1/5/8 files, and
keep each entry's shape: actor count and command-list length. The script then does what `boat_ride` does: FadeOut,
FieldClose, `Call3DDemo`, FieldOpen. Keep the 2D port behind a switch, as the title keeps its older styles.

**Fallback if the demo table resists decoding:** a scene player of our own, built from the decompiled `title.c`
G3D code. It is C, compiled with clang the way `title_mcss.c` / `title_scene.c` are, and loaded from an arc as the 2D
scene is now. That is more code (a few hundred lines), but every call is known.

## 4. DS G3D tools (macOS, animation, licence, maintenance)

| Tool | What it does for us | macOS | Skeletal (NSBCA) | Texture/material anim | Licence, status | Link |
|---|---|---|---|---|---|---|
| **CTRMap-CE + CTRMapV** (on disk: `tools/CTRMap.jar`, `tools/ctrmap-plugins/CTRMapV-1.4.1.jar`) | **Writers:** NSBMD (skinning: `NodeMtxBlendApply`, joints, polystrips, 4×4 texture compression), NSBTX, **NSBCA** (`NSBCAWriter(skeleton, anims)`, `forceTargetAllJoints`), **NSBTA** (`NSBTAWriter(MaterialAnimation…)`), **NSBVA**. **Readers** for all seven types. Imports COLLADA (skin + animations), SMD, OBJ, PLY and CMIF. GUI: CreativeStudio | **yes** (Java; headless use proven here) | **write** | NSBTA, NSBVA write; **no NSBTP or NSBMA writer** | GPL-3.0 plus a no-monetisation clause [web]; CTRMap-CE pushed 2026-04-28, CTRMapV 1.4.1 released 2026-04-28 = ours | [CTRMap-CE](https://github.com/ds-pokemon-hacking/CTRMap-CE), [CTRMapV](https://github.com/ds-pokemon-hacking/CTRMapV) |
| **apicula** (on disk: `tools/apicula/bin/apicula`, git 3d4e91e) | Viewer/converter **from** DS: NSBMD/NSBTX/NSBCA/NSBTP/NSBTA → DAE/glTF with skeletal animation; `info` dumps everything. Use it to bring Black 2's Kyurem rig and animation into Blender as a reference, and to read back our own files as a check | **yes** (built from source, runs here) | read/convert only | read; the converter skips pattern and material anims [web] | 0BSD; last push 2025-01-21 | [apicula](https://github.com/scurest/apicula) |
| **Blender 4.5 LTS** (installed: 4.5.7) | Modelling, rigging, animation, camera; built-in **COLLADA** export (legacy in 4.x, **removed in Blender 5.0** [web]); glTF export everywhere | yes | via DAE → CTRMap | SRT/visibility keys exported as data by our own script (§6) | GPL; 4.5 LTS is supported into 2027 [web] | [COLLADA legacy thread](https://devtalk.blender.org/t/moving-collada-i-o-to-legacy-status/34621) |
| **Rigged NSBMD guide** (DS Pokémon Hacking) | The community's tested recipe: Blender DAE → CTRMap CreativeStudio → NSBMD + NSBCA ("Target all bones (bugfix)"). Rules: normalised weights, deform bones only, scale up tiny models 8–10×, split concave quads, scene FPS = Blender FPS, debug weighting with EveryFileExplorer [web] | n/a | yes | n/a | docs | [guide](https://ds-pokemon-hacking.github.io/docs/universal/guides/rigged_nsbmd_creation) |
| **NitroPaint** | 2D (NCLR/NCGR/NSCR/NCER/NANR) and NSBTX textures (all DS formats incl. 4×4, shows VRAM use). Good for title art and texture checks; no models or animation | **no** (Win32 C); Wine/CrossOver untested | no | no | BSD-2-Clause; very active (v2.10.1.0 2026-10-07, push 2026-12-01) | [NitroPaint](https://github.com/Garhoogin/NitroPaint) |
| **EveryFileExplorer** (PabloMK7 fork) | NSBMD viewer/debugger; reports matrix-stack errors from bad weights (used by the guide) | no (C#/.NET); Wine untested | view | view | no licence file; push 2025-05-13 | [EFE](https://github.com/PabloMK7/EveryFileExplorer) |
| **nns-blender-plugin** | Blender add-on exporting Nintendo's *intermediate* `.imd/.ica/.ita` (+ itp) | yes (Python) | writes `.ica` | `.ita` | no licence file; push 2026-09 | [repo](https://github.com/jellees/nns-blender-plugin) |
| **MKDS Course Modifier** (Gericom) | Old all-in-one: OBJ → NSBMD, opens NSBCA/NSBTA | no (.NET) | not as an exporter that I could confirm | no | closed freeware, v4 2015, no official download | (none official) |
| **Tinke** | DS file explorer/viewer | no (.NET) | no | no | GPL-3.0, **archived** 2022 | [tinke](https://github.com/pleonex/tinke) |
| **dsma-library** | MD5 → libnds homebrew display lists | yes | its own format, **not NNS** | no | archived 2024 | [repo](https://github.com/AntonioND/dsma-library) |
| Nintendo NITRO-System plugins / `g3dcvtr` (and PDSMS's NSBMD export, which calls it) | the official IMD/ICA → NSBMD/NSBCA path | Windows | yes | yes | **proprietary SDK: not usable** (`notes/TOOLCHAIN.md` rule) | n/a |

**Not usable, and why:** nns-blender-plugin's `.imd/.ica` need Nintendo's `g3dcvtr` to become binaries. That breaks
the project's no-Nintendo-SDK rule, and I found no open IMD → NSBMD converter. MKDS CM, Tinke and EFE are
Windows-only viewers or editors with no skinned-animation export we need. **No open Blender add-on writes
NSBMD/NSBCA directly.**

## 5. Recommended pipeline

1. **Model, rig and animate in Blender 4.5 LTS** (pin it; Blender 5 has no COLLADA).
   - Low-poly at the §9 budget, with quads on flat parts.
   - One root bone, deform bones only, ≤ ~28 joints per creature.
   - Rigid skinning (one bone per vertex) wherever possible; normalised weights elsewhere.
   - Textures as indexed PNGs (16 or 256 colours) ≤ 256×256.
   - One Blender action per shot, at the demo's 30 fps.
2. **Export headless** (`blender --background --python …`, as `b2tools/blender/` already does):
   - a COLLADA file with armature and actions;
   - a JSON sidecar for what DAE cannot carry: material SRT keys, visibility keys, texture-pattern and colour keys;
   - the camera per frame.
3. **Convert** with a new Java driver over CTRMapV (§6.1):
   - NSBMD with embedded textures (`--tex`), then `nsbmd_fix` and skin-aware `--quads`;
   - NSBCA with `forceTargetAllJoints`;
   - NSBTA and NSBVA from the sidecar.
   - Python writes the camera curve, plus NSBTP/NSBMA only if needed.
4. **Check offline:**
   - every file reads back in apicula (`info`, `convert`);
   - the budget checker (§6.5): polygons, vertices, joints, texture/palette bytes and BCA joint order against the model.
5. **Pack:** the demo-table patch (§6.4) writes a/1/5/8 and ov293, and the scene script calls `Call3DDemo`.
6. **Test:**
   - a DeSmuME per-frame polygon count over the whole demo (polylimit's method, `notes/WORLD.md`);
   - the user checks the look in melonDS (it drops past 2048 like hardware) and plays it once on DS/3DS;
   - cold-boot states only (`common/boat.inc`: older states cannot play a demo).

## 6. What we would write or extend ourselves

| # | Piece | Why | Effort |
|---|---|---|---|
| 6.1 | `b2tools/java/ToG3D.java` (or `ToNsbmd` extended): DAE with skin + actions → skinned NSBMD + NSBCA (+ NSBTA/NSBVA from the JSON sidecar, built as CTRMap `MaterialAnimation` / `VisibilityAnimation`) | CTRMapV has the writers but our driver only writes static models. Make `quadify` keep joint bindings: merge only triangles with the same joint and weights | 1–2 days |
| 6.2 | Python NSBTP and NSBMA writers (`b2tools/g3d_anim.py`) | CTRMap has no writers for these. Needed only for eye/mouth flipbooks (BTP) or glowing markings (BMA, or a BTP palette swap). Formats are small; `anim_tex_check.py` already parses BTP0 | 0.5–1 day each, if needed |
| 6.3 | Camera-curve writer + Blender camera export (`b2tools/demo3d_curve.py`) | Format known (§3.2): per frame, Euler degrees (ZYX, wrapped 0–360) turning (0, 0, −1)/(0, 1, 0), plus the position | 0.5–1 day incl. a check that frame 0 matches |
| 6.4 | `b2tools/patches/demo3d_rayquaza.py`: decode and rewrite two unused demo entries (camera id, actor id lists, command list: SE/BGM/fade/end), write the a/1/5/8 files, add a RESERVE entry for a/1/5/8, swap `em_rayquaza_scene` to `Call3DDemo` behind a switch | the demo table is ov293 rodata (not decompiled); the boat patch is the precedent | 1–2 days (decoding the header and actor fields is most of it) |
| 6.5 | `b2tools/g3d_budget.py` checker + a demo mode for polylimit's `pl.py` | §9 limits are silent on hardware. Offline: stored polygons/vertices per model and per shot, joints ≤ 28, texture+palette bytes against the demo's VRAM, BCA joint count = model's. In emulator: polygons after clipping and culling, every frame | 1 day |
| 6.6 | `b2tools/blender/` export scripts (DAE settings, sidecars, budget report in Blender) | repeatable exports, no clicking | 0.5–1 day |

Nothing needs a new compiler or SDK. Java 21 (Temurin), arm-none-eabi-gcc/clang and Blender 4.5.7 are already set up.

## 7. Where the models could come from

No DS-native 3D model of Rayquaza, Groudon or Kyogre exists. Black 2 has only Kyurem, Reshiram and Zekrom, and
Gen 4 shows these three as sprites. Options:

| Source | Effort | Notes |
|---|---|---|
| **Made new in Blender** (the user, or a commissioned artist) at DS budget | experienced: 2–4 weeks for three creatures (model, texture, rig, about six shots of animation) plus background and effects; a beginner: much longer | Cleanest legally; matches Black 2's look if textures are 16/256-colour. Credit like the DiegoWT sprites |
| **The user's own art** (drawings → textures; or their own models) | depends on the art | a 2D concept sheet still needs a modeller |
| **Derived from other games' models**, above all the user's own Omega Ruby dump (§7.1) | ~1–2 weeks incl. the reader. Start from ORAS's overworld models: cut to ~650–1,300 DS polygons, rebake to 16/256-colour textures, re-rig to ≤ 28 joints | **A decision for the user:** a built scene needs the converted models inside the release patch, a step beyond the project's current sources (Black 2's data, the user's GBA dumps, credited community art). ORAS audio was already "not pursued" (DECISIONS 2026-10-08) |
| **AI 3D generators** (Tripo, Meshy, Hunyuan3D, Rodin; also reachable through MCP for Blender) | fast drafts, slow cleanup | Heavy, messy meshes and baked textures. Still needs retopology and rigging. Paid credits, and unclear rights for Pokémon likenesses |
| **Claude through Blender** (headless or MCP) | props and blockouts: hours | Good for the background (Sootopolis crater, sea plane, sky dome, clouds, rain planes), camera paths, timing and keyframes on a finished rig. **Not** a substitute for an artist on organic, recognisable creatures |
| **2.5D instead of models:** Black 2's own animated battle sprites (MCSS, as `title_mcss.c` already does) or Emerald's 2D scene art on cards, in a 3D camera scene | 2–4 days, no modelling | Cheapest "3D look"; tiny polygon cost; Rayquaza's long body works poorly as a flat card |

### 7.1 Source models: the user's own Omega Ruby dump (research 2026-12-03)
**What was done.**
- The user's decrypted Omega Ruby cartridge dump (.cci, NCSD; NCCH flags say NoCrypto) was read **in place** by a
  small Python reader.
- Nothing was copied or extracted wholesale. Only the files of these three species were decompressed into a
  temporary folder outside the repo (27 MB).
- The dump and anything taken from it stay local.
- The reader (outside the repo, not committed) does: RomFS level 3 → GARC → LZ11 → GF's 2-letter packs
  (PC/PT/PB/PK/MM) → BCH (H3D) relocation and the model, texture and animation headers. That is about 250 lines.
- BCH layout follows Ohana3DS Rebirth / SPICA.
- Tags as above. Counts are [bytes]: triangles = index count / 3; every draw uses triangle lists.

**Where they live.**

| GARC | What | For these three |
|---|---|---|
| `a/0/0/8` (1,071 MB, 8,067 entries) | **battle models**. Entry 0 = a table, 4 bytes a species: u16 first model, u8 model count, u8 flags. Then 8 entries per model from entry 3: PC (model BCH + shadow BCH), PF, PT (textures), PT (shiny), PT (id maps), **PB** (battle animations), **PK** (Pokémon-Amie animations), PC | Kyogre 382 = models 519 (normal) / 520 (**Primal**); Groudon 383 = 521 / 522 (**Primal**); Rayquaza 384 = 523 / 524 (**Mega**) |
| `a/0/2/1` (544 entries, "MM" packs) | **overworld (field) models**: model BCH + GF motion pack + eye material anim | entries 473 `pm0383_00_fi`, 475 `pm0382_00_fi`, 477 `pm0384_00_fi`; 507 `pm0383a_00_fi`, 508 `pm0382a_00_fi` (same mesh and rig as the normal ones, own texture; purpose not checked) |
| `a/1/5/2` (1,263 entries) | **cutscenes ("ad" demos)**: BCH keyframed skeletal/material/visibility animations bound to the battle or field rigs, plus a few scene models | listed below |

**Battle models** (`a/0/0/8`) [bytes]:

| Model | Triangles | Bones | Meshes | Most bones in one draw | Colour textures (plus normal/env/mask maps) |
|---|---|---|---|---|---|
| Kyogre `pm0382_00` | 8,904 | 62 | 10 | 16 | BodyA/B 256×256, BodyC 128×256, Eye 128×256 (+ Inc, Nor) |
| Primal Kyogre `pm0382_51` | 11,406 | 74 | 16 | 20 | BodyA 256×512, BodyB 64×128, Eye 64×128 (+ Env, Mask 512×1024, Nor) |
| Groudon `pm0383_00` | 7,006 | 99 | 10 | 16 | BodyA/B 256×256, BodyC 128×256, Eye 128×256 (+ Nor) |
| Primal Groudon `pm0383_51` | 10,398 | 104 | 13 | 16 | BodyA 256×512, Eye 128×256 (+ Env ×2, Inc, Mask, Nor) |
| Rayquaza `pm0384_00` | 6,978 | 57 | 10 | 19 | BodyA/B 256×256, BodyC 128×256, Eye 128×256 (+ Mask, Nor) |
| Mega Rayquaza `pm0384_51` | 10,918 | 178 | 12 | 20 | BodyA 256×512, BodyB 32×256, Eye 128×256 (+ Env ×3, Mask, Nor) |

- Each battle model also has a shadow mesh: 782–1,866 triangles, same rig.
- All are smooth-skinned (several weights a vertex).
- Texture formats read from the GPU registers are 24/32-bit colour [bytes; not decoded to pixels].

**Overworld models** (`a/0/2/1`), the best starting point [bytes]:

| Model | Triangles | Bones | Draws (most bones in one) | Textures | Motions (frames) |
|---|---|---|---|---|---|
| Groudon `pm0383_00_fi` | 2,888 | 38 | 7 (12) | body atlas 512×256, eye 128×32 | a 1-frame pose, one 80-frame motion |
| Kyogre `pm0382_00_fi` | 2,446 | 33 | 4 (18) | 512×256, 128×32 | 50, 50, 75 |
| Rayquaza `pm0384_00_fi` | 2,930 | 34 | 4 (17) | 512×256, 128×32 | 96 (idle loop), 140 |

No Primal or Mega overworld model was found; the `a` entries share the normal mesh.

**Animations that exist** [bytes; names from the BCH material/visibility tracks that go with each motion]:
- **Battle** (PB, 29 motion slots; GF's bit-packed "GF1" motion format in slot 0 of the pack, BCH material/visibility
  tracks in the other slots):
  - `ba10_waitA/B` (idle), and `ba01_land`, the **battle intro** (Kyogre 30, Rayquaza 20 frames; Groudon `landA/B/C`
    15/20/30);
  - `ba20_buturi01/02` (physical), `ba21_tokusyu01/02` (special; Primal Groudon also `tokusyu03`);
  - `ba30_damageS`, `ba41_down` (faint).
  - **Primal Reversion / Mega Evolution:** `ba02_megaappeal01` on the Primal/Mega models (Primal Kyogre 120, Primal
    Groudon 108, Mega Rayquaza 90 frames). This is the model's pose after the change. The change itself is a battle
    effect, not a model animation [inferred].
  - Two unnamed motions: slot 19 (Primal Groudon 400 frames, Mega Rayquaza 120) and slot 26 (70 frames in all six).
- **Pokémon-Amie** (PK): wait, hate, happy, eat ×3 (Rayquaza also drowse ×3 and mad); none on the Primal/Mega forms.
- **Cutscenes** (`a/1/5/2`, ordinary BCH keyframed skeletal animations, so far easier to read than GF1):

  | Group | Content |
  |---|---|
  | `ad01_r/s_title` | ORAS's title screen: Groudon 500 / Kyogre 501 frames |
  | `ad02_r/s_title_battle` | **the opening movie's Groudon-vs-Kyogre fight**: 3,080 frames normal, 3,500 Primal; a background card and shadow models |
  | `ad60_*_rebirth_A/B` | the Primal awakening: 799 / 745 frames; a cave background of 7,959 triangles; unrigged "stone" copies (Groudon 6,944 / Kyogre 2,979 triangles) |
  | `ad62_*_sp` | a scene with a separate close-up Kyogre `ad62_s_sp_pm0382_eye`: 41 bones, 8,904 triangles, a 1,024×1,024 eye texture |
  | other groups | `ad65` ride, `ad70` Rayquaza smoke, `ad80` poses |
  | `ad90_rs_space` | Rayquaza's space flight: 860 frames on the field rig; a separate `pm0384a_00_fi` with 12 bones, 5,538 triangles, body 512×256 and a beam texture |
  | `ad80_s05_rekkuuza` | a 2-triangle card with 512×256 images, i.e. pre-rendered [inferred] |

**Is the Sootopolis version a separate model?**
- ORAS has no scene where Rayquaza stops Groudon and Kyogre. That is Emerald's; in ORAS Rayquaza belongs to the
  Delta Episode [inferred from the names and ORAS's story].
- ORAS's cutscenes mostly **reuse the battle models** with their own animations.
- The separate models are:
  - the overworld set;
  - a few cutscene variants: the stone copies, the close-up Kyogre and `pm0384a`;
  - backgrounds.
- The closest choreography to Emerald's duo fight is the opening movie's `ad02` fight.

**Readers on a Mac.**
- **Our own Python (recommended).** The reader above already finds and lists everything. To export to Blender (glTF):
  - vertex buffers: decode PICA attribute formats and scales, bone indices and weights;
  - index buffers, the skeleton, and textures (ETC1/ETC1A4/RGB(A), 3DS tile order);
  - 2–3 days.
  - BCH keyframed animations (cutscenes, material, visibility): +1–2 days.
  - GF1 bit-packed battle/field motions: +1–2 days, by porting SPICA's `GF1Motion.cs`.
- **SPICA** (gdkchan, Unlicense, C#, active: push 2026-10-24): reads BCH and GF1 motion packs and exports DAE/SMD. It
  builds on macOS with Mono (`README.mono.md`), but that is a large install that does not fit the disk right now.
  [repo](https://github.com/gdkchan/SPICA).
- **Ohana3DS Rebirth** (Windows .NET, no licence, last push 2022) and **pk3DS** (GARC tools, Windows): Wine only.
- The CTRMap-CE core jar in `tools/` has no BCH reader.

**How far each needs cutting for a DS** (DS polygons ≈ triangles × 0.6–0.7 once flat pairs become quads [inferred];
targets from §9: hero ~1,200–1,400 polygons, wide ~650, ≤ 28 joints, ~48 KB of textures):

| Source | Triangles → hero / wide target | Cut | Bones → ≤ 28 | Textures |
|---|---|---|---|---|
| Overworld Kyogre / Groudon / Rayquaza | 2,446–2,930 → ~2,000 / ~1,000 tris | **~25–35% / ~60–65%** | drop 5–10 (claws, fins, helpers) | 512×256 atlas → 256×128 8bpp (32 KB) + a small eye: fits |
| Rayquaza `pm0384a` (cutscene) | 5,538 → same | ~65% / ~80% | 12: fits as is | 512×256 → as above |
| Battle normal forms | 6,978–8,904 → same | ~70–80% / ~85–90% | 57–99: a new rig or a bake | 3–4 colour maps → one atlas; drop normal/env/mask maps (no DS equivalent: bake shading into colour or vertex colours) |
| Primal / Mega forms | 10,398–11,406 → same | ~80–85% / ~90–92% | 74–178: a new rig (Mega Rayquaza's 178 is the worst) | as above |

**Skinning on the DS.**
- The 3DS models use up to 20 bone matrices per draw and several weights per vertex.
- NNS on the DS has a 31-entry matrix stack, and every distinct weight mix costs a slot. So skinning must become
  mostly rigid (one bone a vertex, a few 2-bone blends).
- ORAS animations made for the full rigs must be **baked onto the reduced rig** in Blender (constrain the DS rig to
  the imported ORAS rig, bake, resample to 30 fps).

**Conclusion.**
- For the cutscene: start from the three overworld models. They are closest to the DS budget in triangles, bones and
  texture.
- Use the battle or cutscene animations (the opening movie's fight, Rayquaza's flight) as motion references, baked
  onto the reduced rigs.
- Primal/Mega forms only if the user wants them: Emerald has none.

**Privacy and release.**
- Anything derived from the dump that the scene uses must be in the release .bps, because the patch has to carry it.
- The user's rule is that nothing from the dump goes into the public repo or a release. As it stands, an ORAS-based
  scene is therefore for local builds only, until the user decides otherwise.
- This note is exported publicly by `public/export.sh` unless excluded.

## 8. Rough effort

| Work | Effort |
|---|---|
| Decode the Demo3D table; play a "hello" model (cube + BCA + curve) in an unused slot | 1–2 days |
| Toolchain pieces 6.1–6.6 | 3–5 days |
| Integration: two demos, sounds/BGM/cry/fades, script swap, 2D switch kept | 1–2 days |
| Tests: per-frame polygon count, cold-boot runs, the user's melonDS + hardware check | 1–2 days |
| **Art** (§7) | **1–4 weeks**, depending on the source |
| 3D title on the same assets (§12) | +1–2 days |
| 2D custom title, once the art exists | 0.5–1 day |

Code and tools: about 1.5–2.5 weeks. Art comes on top, and is the larger part.

## 9. Hardware limits and a budget for three legendaries + a background

| Limit | Value | Source |
|---|---|---|
| Polygons a frame | **2048** after clipping and back-face culling; the rest are dropped silently (melonDS and hardware drop, DeSmuME does not) | `notes/WORLD.md` (measured; Fortree's people vanished on a 2DS) |
| Vertices a frame | **6144** | same |
| Matrix stack | **31** entries (0–30); 31 sets the overflow flag | [GBATEK](https://problemkaputt.de/gbatek-ds-3d-matrix-stack.htm) [web] |
| Weighted skinning | each distinct weight mix becomes an extra matrix; too many → errors or a hang on hardware | the rigged-NSBMD guide [web] |
| Texture VRAM | the title maps 256 KB of textures (A+B) + 64 KB palettes (E); Demo3D's VRAM setup is **not decoded** | `title.c:248-261` [code] |
| Frame rate | Demo3D 30 fps; title 60 | `boat.inc`, `title.c` |

**What Black 2's own scenes spend** (stored polygons; counted from the display lists this session [bytes]):

| Model | Polygons | Vertices | Joints | Textures |
|---|---|---|---|---|
| title Black Kyurem 447 | 1,413 | 2,891 | 25 | 98 KB |
| title ice 449 / mist 451 | 951 / 1,484 | 2,011 / 4,121 | 4 / 7 | 80 / 16 KB |
| Giant Chasm Kyurem `ak_00` / `bk_b03` / `wk_w03` / `km_00` | 1,540 / 1,911 / 1,739 / 1,342 | 2,886 / 4,107 / 3,487 / 2,370 | 29 / 28 / 28 / 21 | 80 / 118 / 122 / 76 KB |
| other legendaries `mu_b01`, `shin_w01`, `n_legend_born_b_` (311) | 1,403 / 1,326 / 1,362 | ~2,700–3,000 | 29 | 43–113 KB |
| Giant Chasm backgrounds `bg_00` / `bg_b02` / `bg_b03` | 1,777 / 1,737 / 1,361 | 4,600 / 4,828 / 3,804 | 1 | 7–21 KB |

These are polygons stored in the file. The DS counts only what survives culling and clipping. For a closed creature
roughly half to two thirds faces the camera [inferred]. Black 2's own shots evidently rely on that.

**A budget that fits** [inferred; to be confirmed by the per-frame count]:
- **Wide shots with all three plus the background:**
  - each legendary ≤ ~650 stored polygons (a "wide" level of detail);
  - background ≤ ~400 (sky dome and sea as a few big quads, crater walls simple);
  - effects ≤ ~100 (rain and lightning as a scrolled quad and the fade command, not particles);
  - about 2,450 stored, about 1,400–1,700 drawn.
- **Close-ups** (one creature fills the screen): a "hero" model of ~1,200–1,400 polygons plus the background.
- So **two levels of detail per legendary**, switched per shot with visibility animation (BVA). Hidden shapes are not
  sent at all.
- **Vertices:** with quads and strips about 2 a polygon, under 6,144 at this budget.
- **Textures:** about 48 KB per legendary (for example one 256×128 8bpp body + small 4bpp parts; both levels of detail
  share them), about 48 KB background, about 16 KB effects. About 210 KB, inside a 256 KB setup. Three legendaries at
  Black 2's sizes (43–122 KB each) would not fit next to a background.
- **Joints:** ≤ 28 each. Rayquaza's long body is the risk: use rigid segments, not weighted blends.
- **Target ≤ ~1,800 drawn polygons** a frame, to leave a margin, and measure every frame of both demos.

## 10. Main risks

1. **The 2048-polygon limit on hardware:** silent and invisible in DeSmuME. Things vanish on a DS/3DS, as the Fortree
   report showed. Mitigation: §9 budget, levels of detail, and a per-frame count over the whole demo before any user
   test.
2. **Art is the long pole.** There is no source of DS-sized models. Whoever makes them sets the schedule and the quality.
3. **ov293 is not decompiled.** Only part of the demo table is decoded (camera, actors, command list). Actor limits,
   heap, VRAM setup and the undecoded commands are unknown. Fallback: our own player from `title.c`'s G3D code (§3.3).
4. **Untested writers here:** we have never written a skinned NSBMD or an NSBCA in this repo.
   - NNS binds animation tracks to joints by index, so the BCA must match the model's joint order.
   - `nsbmd_fix` and `--quads` must handle skinned meshes.
   - The community guide reports CTRMap needs its "target all bones" workaround.
5. **Blender 5 has no COLLADA.** Pin Blender 4.5 LTS, or later write a glTF loader for the Java driver.
6. **Faithfulness:** Emerald's scene is 2D. A 3D remake is a new interpretation and should go into DECISIONS. Keep the
   2D port as a switch, as the title keeps its older styles.
7. **ROM layout:** a/1/5/8 grows. It needs a RESERVE entry in `build_rom.py`, and the base savestates must be rebuilt
   once (`notes/RESEARCH_TITLE.md` §6).
8. **Hardware-only failures:** too much texture VRAM shows white textures; matrix-stack overflow can hang a real DS.
   Seams are already known from the field.
9. **Release rights for ORAS-derived models** (§7.1). The release patch would have to carry them. Until the user
   decides, an ORAS-based scene stays a local build.

## 11. Claude-side plugins (MCP)

- **Catalogs searched:** the user's plugin catalog and the MCP connector registry. Neither has a Blender plugin or
  connector (only unrelated 3D tools such as SketchUp).
- **MCP for Blender** (formerly `blender-mcp`, ahujasid) [web]:
  - A Blender add-on runs a local socket server, and an MCP server connects Claude to it.
  - Tools: `execute_blender_code` (any Python in the live Blender), `look` (viewport/camera renders),
    `get_scene_info`, asset search/import (Poly Haven, Sketchfab, Poly Pizza) and paid generators (`generate_3d` etc.).
  - Blender ≥ 3.0, so 4.5.7 is fine; macOS supported.
  - GPL-3.0 from 2.4.0 (MIT up to 2.3.4).
  - Telemetry: anonymous usage by default; `DISABLE_TELEMETRY=true` turns it off.
  - The socket has no authentication: keep it on localhost.
  - Install (the user):
    1. install uv (official installer or `brew install uv`);
    2. `claude mcp add blender uvx mcp-for-blender`;
    3. `uvx mcp-for-blender install-addon`;
    4. in Blender: Preferences → Add-ons → enable "Interface: MCP for Blender";
    5. in the 3D view, N panel → "Start MCP Server".
  - Link: [MCP for Blender](https://github.com/ahujasid/blender-mcp).
- **Without any install:** Claude already drives Blender from the shell:
  `"/Applications/Blender 4.5.7.app/Contents/MacOS/Blender" --background --python script.py`, as `b2tools/blender/`
  does. That covers every export and batch job in §5–6.
- **What the MCP adds:** live renders Claude can look at while modelling or animating with the user. Recommended
  only for those sessions. Do not use its asset downloads or AI generators for game assets (rights, paid credits).
- **For the user's own previews:** CTRMap CreativeStudio (on disk) opens NSBMD/NSBCA. Its 3D viewport on this Mac
  is untested (`notes/TOOLCHAIN.md`).

## 12. The title screen

| Option | What it takes | Tools | New code |
|---|---|---|---|
| **2D custom art** (new logo, new bottom scene) | indexed PNGs within today's limits: top logo + strip ≤ 512 8bpp tiles and one 256-colour palette; bottom BG ≤ 512 4bpp tiles, 16 palettes of 16; sub OBJ 16 KB (`notes/RESEARCH_TITLE.md` §1) | any pixel editor (Aseprite, LibreSprite, GIMP); NitroPaint optional (Windows) | none: `title_art.py` packs it (`drafts`/`use N`); a new animated bottom scene means a `title_scene.c` branch |
| **3D Rayquaza title** (Black 2's style: camera flight, motion blur, the 29 s swap to the top screen) | the cutscene's Rayquaza (and clouds/rain) in a/1/5/8 446–453, a camera curve ≥ 7,781 frames (or patch 7001/7300/7780) | the §5 pipeline | Emerald only: stop replacing `TitleG3D_*` (keep Black 2's decompiled code), keep the cry patch (Rayquaza). Demo 11 uses the same files, so the title set could double as a short demo |
| **Hybrid** | keep today's top screen (logo, strip, PRESS START); 3D Rayquaza over clouds on the bottom | as above | as above |

The title is per version: Sapphire/Ruby keep theirs unless asked. Changing Emerald's title replaces the 2026-10-12
decision ("the bottom screen stays Emerald's ported Rayquaza and clouds scene"), so it goes into DECISIONS.

## 13. Open points for the user

1. Sootopolis scene, or the opening movie before the title? (§1)
2. Where the three models come from: new art, a commission, models derived from the user's Omega Ruby dump (local
   builds only unless the user allows them in a release), or 2.5D sprites. (§7, §7.1)
3. 3D replaces the faithful 2D scene by default, or is an option? (§10.6)
4. Title: 2D custom art, or 3D Rayquaza on the cutscene's assets? (§12)
5. Install MCP for Blender for interactive sessions, or keep to headless Blender? (§11)

## 14. Preview (2026-12-03): what was made, and what it proves

A video preview of the 3D Sootopolis scene and of three 3D titles, made without touching the ROM, so the user could
decide. Both were approved (Sootopolis v5, the titles as first sent). Scripts: `b2tools/rayquaza3d/`. Output:
`~/Desktop/Rayquaza_3D_preview/` (not in git). Work files: `work/agents/rayquaza3d/` (git-ignored; no ORAS data in git).

### 14.1 Pipeline
1. **ORAS models** read in place from the user's Omega Ruby dump (`romfs.py`, `garc.py`, `lzfast.py`, `bch.py`,
   `oras_export.py`): overworld models a/0/2/1 (mesh, skeleton, ETC1 textures, motion pack), battle motion packs
   a/0/0/8.
2. **Motion format** (`oras_motion.py`, decoded this session): a slot table; slot 0 is the skeleton's bone names; a
   motion is a bit stream of 3-bit codes per bone and channel (bind / constant 0, ±π/2, π / constant f32 / Hermite
   keys), then key frame lists, then values and slopes (slopes per second). The same format serves field and battle
   packs. Code 6 is not decoded (Groudon's physical attacks use it). The cutscene animations (a/1/5/2) are not decoded.
3. **Battle motions on the overworld rigs:** `Retarget` moves each bone's world rotation, relative to the battle bind
   pose, onto the field rig by bone name. Used: Kyogre 1/7/10/13/17/18, Groudon 1/13/17, Rayquaza 1/7/13.
4. **DS levels of detail** (`ds_prep.py`, Blender Decimate, rigid skin, helper bones folded):

   | Model | full | hero | mid | wide | Joints | Textures |
   |---|---|---|---|---|---|---|
   | Rayquaza | 2,930 | 1,500 | 1,000 | 620 | 27 | body 256×128 256 colours (32 KB), eye 64×16 16 colours |
   | Groudon | 2,888 | 1,500 | 1,000 | 620 | 25 | same sizes |
   | Kyogre | 2,446 | 1,500 | 1,000 | 620 | 26 | same sizes |

5. **Background:** HoennB2's own Sootopolis map models through apicula (`soot_import.sh/.py`): the lake and near shore
   stay polygons (about 530 drawn); **the far town is a flat 256-colour picture per camera** (`scene_soot.py mattes`,
   `matte_quant.py`), because the whole terrain would draw 1,470–4,400 polygons from these cameras.
6. **Render** (`dsr.py`): Blender EEVEE held to DS rules: 256×192, one sample, nearest texels, texture × vertex colour,
   vertex lighting computed in numpy and rounded to 5 bits, rigid skinning, back-face culling, alpha test, polygon
   alpha. A counter logs the polygons that survive frustum rejection and culling, per model, every frame.
7. **Encode** (`encode_soot.py`, `encode_title.py`): 6-bit colour, 16-step master brightness, letterbox, black bottom
   screen, 3× nearest; the 2D scene / current titles from headless DeSmuME alongside.
8. **Sound** (`mix_sound.py`): Black 2's own effects and cries, recorded in game (`work/.../sfx/index.json` has every
   clip's sequence IDs), over the scene's own music.

### 14.2 The scene as approved (v5), and its numbers
Emerald's five shots in order and at the 2D port's lengths (1,314 frames at 30 fps, 43.9 s):

| Shot | Frames | What happens | Max polygons a frame | Most of it |
|---|---|---|---|---|
| duo_fight | 10–239 | Kyogre surfaces; water blast hits Groudon; sun; Groudon's slam and ground ring knock Kyogre back; rain; both charge and clash. Two close-up cuts | 1,564 | shore 527, Groudon mid 508, Kyogre mid 487 |
| takes_flight | 253–459 | Rayquaza climbs through the clouds on an S-curve | 1,546 | Rayquaza full |
| descends | 470–717 | the hole of light opens, the shaft comes down, Rayquaza glides into it | 547 | Rayquaza mid |
| charges | 728–805 | three-quarter view over Emerald's stripes; it surges at the camera and whips past | 1,532 | Rayquaza full |
| chases_away | 816–1283 | arrival; low-angle still beat; roar with rings; both flinch; Groudon backs away step by step, Kyogre dives; the sky clears | 1,630 | hero shot: Rayquaza full; wide: 1,580 |

- **Vertices:** not measured. At worst 3 a polygon, so at most about 4,900 of 6,144; strips and quads lower it.
- **Texture memory (estimate):** three bodies 96 KB, eyes 1.5 KB, terrain textures 9.7 KB, effect textures about 18 KB:
  **about 125 KB of textures and 3 KB of palettes**, against the 256 KB + 64 KB the title's setup maps. The five
  backdrops are 2D pictures (48 KB of BG memory each as a bitmap, one loaded per cut), not textures.
- **Hand-made motion:** Rayquaza's flight paths (`serpent.py`, a follow-path rig baked per bone), the lunges and
  knock-backs, Groudon's steps (the overworld rig has only a pose and a roar), Kyogre's dive placement, all effects.

### 14.3 What the preview fakes, or a build may not match
- The renderer is Blender imitating DS rules, not the DS rasteriser: texture warping, the order of translucent
  polygons, edge quality and z precision can differ. Polygons are counted as triangles (a DS quad counts once).
- The far town is a picture; it does not shift with the camera shake except as a whole layer.
- The 2D layers (backdrop, rain, cloud band and wisps, letterbox) are quads here, composited as the DS would: colour 0
  transparent, one blend factor in 16ths per layer. They are still counted as 2 polygons each.
- Spray, dust, rocks and motes are camera-facing quads here; as sprites they cost no polygons, as a model they cost 2 each.
- Kyogre's and Groudon's cries were recorded through the call the script uses for Rayquaza; the 2D scene never plays them.
- The scene's song is 26.3 s and does not loop; the preview starts it a second time after the roar.
- Not checked on hardware or melonDS at all. Sound was mixed but not auditioned.

### 14.4 Effects plan (Sootopolis)

Cost: **data** = files only; **small code** = a few lines in the scene player per effect; **new code** = a piece that
does not exist yet. Risk is for hardware and emulator parity.

| Effect | How on a DS | Cost | Risk |
|---|---|---|---|
| Far town and sky backdrop per camera | 256-colour BG behind the 3D layer, swapped at each cut | small code + data | low; 48 KB load per cut must land in vblank or under a 1-frame black |
| Rain | 4bpp BG in front of 3D, hardware scroll | small code | low |
| Storm cloud band, cloud wisps | BG in front of 3D, blended (BLDCNT, one factor), scrolled | small code | medium: blending a BG over the 3D layer must be tested on melonDS and hardware |
| Letterbox | two rows of black tiles on the top BG, or a window | small code | low |
| Weather flips (light colours, tints) | light colours and the backdrop palette fade per frame | small code | low |
| Lightning, hit flashes, fades | master brightness | small code | low (the 2D port does it already) |
| Camera shake | camera offset + BG scroll by the same pixels | small code | low |
| Quick cuts, low-angle shot, still beat | camera curve; per-shot visibility | data | low |
| Level-of-detail swaps | one model per level, shown per shot | data + small code | low |
| Water blast, ground ring, roar rings, foam ring | textured quads with texture scroll / scale keys | data | low |
| Light shaft (soft) | one quad, A5I3 texture, polygon alpha | data | medium: translucent polygon order against the creature |
| Hole of light | one quad, A3I5 texture | data | low |
| Spray, dust, rocks, motes | joints of one particle model (billboard by the player) or OBJ sprites | small code | low; sprites would need OBJ memory on the main screen |
| Speed stripes | one quad, texture scroll | data | low |
| Groudon's steps, flight paths | baked joint animation | data | low |
| Music duck for the still beat | BGM volume call | small code | low |
| Cries of all three | `PokeVoice_Play` | small code | low |
| **Hardware fog** | not used: the cutscene and title code turn fog off, and the tints do the job | skipped | n/a |
| **3D on both screens** | not used: `gfl/double3Ddisp.c` exists but nothing decompiled calls it. Bottom screen stays black, as in the 2D port | skipped | n/a |
| **Edge marking, toon** | not used: Black 2 turns edge marking on only in the field and sets no toon table | skipped | n/a |

### 14.5 Sound cue sheet (frames of the 30 fps scene)
Effects go through `GFL_SndSEPlay(seq)` (0x02006254), cries through `PokeVoice_Play(species, 0, 64, 0, 0, 0, 0, NULL)`
(0x020069f4), music through `GFL_SndBGMPlay(2397, 0xFFFF)`. Black 2 gives effects four sample players and one PSG
player, one sequence each, sharing channels 11–15; the sheet never has more than 5 effect sounds at once. Whole-move
recordings were cut to the listed sequences; a build plays those sequences directly.

| Frame | Time | What happens | Sound |
|---|---|---|---|
| 245 | 8.2 s | music starts (the 2D scene starts it at the same shot) | mus_rayquaza_appears, sequence 2397: GFL_SndBGMPlay(2397, 0xFFFF) |
| 1066 | 35.6 s | music started again (it is 26.3 s long and does not loop), faded out with the picture | the same call |
| 950-1004 | 31.8-33.6 s | music volume down to 40 % for the still beat | BGM volume |
| 10-94 | 0.3-3.1 s | rain | SEQ_SE_FLD_84 (1763), looping |
| 160-243 | 5.3-8.1 s | rain | SEQ_SE_FLD_84 (1763), looping |
| 470-722 | 15.7-24.1 s | rain | SEQ_SE_FLD_84 (1763), looping |
| 816-928 | 27.3-31.0 s | rain | SEQ_SE_FLD_84 (1763), looping |
| 16 | 0.5 s | Kyogre surfaces | cry 382: PokeVoice_Play(382, ...) |
| 18 | 0.6 s | the splash | SEQ_SE_FLD_83 (1762), Dive |
| 24 | 0.8 s | lightning | SEQ_SE_FLD_32 (1681) |
| 40 | 1.3 s | Kyogre's water blast | Hydro Pump: SEQ_SE_FLD_129 (1896) + W121_01 (1475) |
| 64 | 2.1 s | the blast hits Groudon | SEQ_SE_KOUKA_H (1379) |
| 94 | 3.1 s | the sun comes out | Sunny Day: SEQ_SE_W235_01 (1495) |
| 102 | 3.4 s | Groudon rears up | cry 383 |
| 122 | 4.1 s | Groudon's slam and the ground ring | Earthquake: W121_01 (1475) x5, W157_01 (1416), W157_03 (1418) |
| 130 | 4.3 s | the shock reaches Kyogre | SEQ_SE_KOUKA_M (1380) |
| 150 | 5.0 s | lightning | SEQ_SE_FLD_32 (1681) |
| 160 | 5.3 s | the rain comes back | Rain Dance: SEQ_SE_FLD_31 (1680) |
| 170 | 5.7 s | both charge; the hit lands on the clash (frame 206) | Giga Impact: W295_02 (1505), W121_01 x4, hit |
| 206 | 6.9 s | the clash | SEQ_SE_W307_EXP (1884) |
| 258 | 8.6 s | Rayquaza takes flight | Fly: W216_01 (1489), W239_01 (1497), W019_01 (1538) |
| 348 | 11.6 s | Rayquaza calls in the clouds | cry 384 |
| 348 | 11.6 s | (paired with the cry, as the scripts do) | SEQ_SE_FLD_126 (1893) |
| 558 | 18.7 s | Rayquaza dives into the light | Dragon Rush: W017_01 (1438), W121_01 |
| 728 | 24.3 s | the charge: wind | SEQ_SE_W556_KAZE (1944) |
| 738 | 24.7 s | the charge: bursts (the 2D scene plays 13 of these) | SEQ_SE_W307_EXP (1884) |
| 750 | 25.1 s | the charge: bursts (the 2D scene plays 13 of these) | SEQ_SE_W307_EXP (1884) |
| 762 | 25.5 s | the charge: bursts (the 2D scene plays 13 of these) | SEQ_SE_W307_EXP (1884) |
| 776 | 25.9 s | Rayquaza whips past the camera | Dragon Rush: W017_01 (1438) |
| 818 | 27.3 s | Rayquaza arrives between them | SEQ_SE_TOUJOU_LARGE (1398) |
| 1010 | 33.8 s | the roar | cry 384 |
| 1010 | 33.8 s | (paired with the cry) | SEQ_SE_FLD_126 (1893) |
| 1020 | 34.1 s | first roar ring | SEQ_SE_W556_KAZE (1944) |
| 1036 | 34.6 s | Groudon and Kyogre flinch | SEQ_SE_KOUKA_M (1380) |
| 1052 | 35.2 s | second roar ring | SEQ_SE_W556_KAZE (1944) |
| 1090 | 36.4 s | Kyogre turns away | SEQ_SE_W250_UZUSHIO (1819) |
| 1109 | 37.1 s | Groudon's step 1 | Stomp: W023_01 (1703) + W121_01 (1475) |
| 1118 | 37.4 s | Kyogre dives | SEQ_SE_FLD_83 (1762), Dive |
| 1137 | 38.0 s | Groudon's step 2 | Stomp: W023_01 (1703) + W121_01 (1475) |
| 1165 | 38.9 s | Groudon's step 3 | Stomp: W023_01 (1703) + W121_01 (1475) |
| 1193 | 39.9 s | Groudon's step 4 | Stomp: W023_01 (1703) + W121_01 (1475) |
| 1221 | 40.8 s | Groudon's step 5 | Stomp: W023_01 (1703) + W121_01 (1475) |
| 1249 | 41.8 s | Groudon's step 6 | Stomp: W023_01 (1703) + W121_01 (1475) |
| 1277 | 42.7 s | Groudon's step 7 | Stomp: W023_01 (1703) + W121_01 (1475) |

### 14.6 The titles as approved
Top screen unchanged (logo, crystal strip, PRESS START). Bottom screen 3D, 300-frame loop, 60° field of view (the
engine's): Sapphire = Kyogre swimming, light rays, bubbles (935–1,086 polygons a frame); Ruby = Groudon in a magma
glow, embers (1,534–1,570); Emerald = Rayquaza circling over clouds, wisps in front (692–774). `scene_title.py`.

## 15. Build plan: the three 3D titles and the 3D Sootopolis scene (approved 2026-12-03)

Keep both exactly as previewed. Nothing here is built yet.

### 15.1 Shared exporter (first milestone)
- **Input:** what the preview already computes per frame: for each model the joints' world matrices, per-shot
  visibility, material texture offsets, and the camera. `b2tools/rayquaza3d/export_ds.py` (new) writes one COLLADA
  file per model (rigid skin, one action per scene, baked keys every frame) and a JSON sidecar (texture scroll,
  visibility, camera).
- **Converter:** `b2tools/java/ToG3D.java` (new, beside `ToNsbmd.java`) on CTRMapV: skinned NSBMD with embedded
  textures, NSBCA with every joint targeted, NSBTA and NSBVA from the sidecar. Quad merging only between triangles on
  the same joint.
- **Camera:** `b2tools/demo3d_curve.py` (new) writes the title's curve format (u32 frames, flags, 24 bytes a frame).
- **Round-trip checks, offline:** every file read back with apicula; vertex positions at sampled frames compared with
  the preview's numpy skinning (tolerance = fixed-point rounding); joint count and order of each NSBCA against its
  model; `b2tools/g3d_budget.py` (new) for stored polygons, vertices, joints ≤ 28, texture and palette bytes.

### 15.2 Titles
- **Files:** a/1/5/8 446–453 are the title's set (447+446 creature model and animation; 449+448 second actor; 451+452+450
  third actor with texture scroll; 453 camera curve). Per version they become: the creature (full model, 300-frame
  loop), the backdrop quad with texture scroll, the particle model (bubbles / embers; for Emerald the wisps as a
  translucent mist model, as Kyurem's mist is), and a camera curve.
- **Code:** the title's 3D code (`TitleG3D_*`) is what HoennB2 replaced with `patches/title_scene.c`. A switch
  (`HOENN_TITLE_3D=1`, default once tested) keeps Black 2's code in place and patches only: the curve frame constants
  (loop over our 600 curve frames at 60 fps, or step the 300-frame data every second frame), the screen the 3D layer
  is shown on (bottom, as today's titles), the lights per version, and the cry (already patched). The top screen's
  logo, strip and PRESS START stay as they are. The older titles stay behind their switches.
- **Fit:** stored polygons 2,446–2,930 + 2 + 32, drawn at most 1,570 (Ruby). Textures: body 32 KB + eye + backdrop
  2 KB + particles: about 35 KB of the 256 KB. Joints 25–27 + particle joints 16 in their own model. a/1/5/8 grows or
  shrinks: check against the RESERVE rule in `build_rom.py` as `title.py` does for a/0/2/6.
- **Per version:** Emerald is built on main. Sapphire and Ruby live on sr-next: main gets the code, and
  `b2tools/release_kit/next/titles_3d.patch` carries it to sr-next (must pass `git apply --check` there).
- **No always-loaded memory or ITCM:** the patches are inside ov162, which is loaded only for the title.

### 15.3 Sootopolis: the route, decided
**Our own player, loaded the way the 2D scene is. Not overlay 293.** Evidence:
- The approved scene needs, per frame: light colours, master brightness, camera shake with matching BG scroll, three
  2D layers around the 3D layer with blending, a backdrop swap at every cut, level-of-detail switches, three cries
  and a music volume change. In ov293, lights and 2D layers are undecoded, commands 11/14/15/18 are undecoded, no cry
  command was seen, and none of its six units is decompiled (§3.2). Every one of those would be a guess or a hook
  into code we cannot read.
- The 2D scene already runs as our own code between FieldClose and FieldOpen: script command 494 → a 150-byte stub
  in the Frontier code area → the scene's file in arc 211, on Black 2's user heap, freed at the end
  (`b2tools/patches/emerald_rayquaza_scene.py`). The 3D player takes the same slot, so the script, the flags, the
  weather, the map and the player's position are untouched by construction, and the end state equals the 2D port's.
- The 3D calls it needs are all in decompiled code: `title.c` (G3D system, resources, actors, camera, lights, curve)
  and `gfl/g3d_system.c`.
- Cost of the choice: a few hundred lines of C instead of a table patch; no dependence on ov293's fixed table sizes.

**The player** (`b2tools/patches/emerald_rayquaza3d.c`, new; chosen by `HOENN_RAYQUAZA_3D=1`, the 2D scene stays as
the fallback and for `em_rayquaza_scene 0`'s short version until that is made too):
- sets the title's VRAM layout for the main screen (textures A+B, palettes E, BG for the layers), 3D as BG0;
- loads the models, animations and one timeline file from its arc; steps at 30 fps;
- the **timeline** is data, written by `scene_soot.py`'s export: per frame the shot, camera, which models show,
  light colours, brightness, shake, layer scroll and blend, letterbox height, backdrop number; plus the cue sheet
  (§14.5) as (frame, call, id) rows;
- particles: the timeline gives each particle's position and size; the player draws them as camera-facing quads
  (2 polygons each, counted in the preview's totals);
- at the end: stop the rain loop, restore the field's music as the 2D scene does, free everything, restore the
  VRAM banks the field expects (the 2D scene's own exit path does this already).

**Fit:** textures about 125 KB of 256 KB, palettes about 3 KB of 64 KB; heap: models and animations (estimate
400–600 KB for seven model files with 1,314-frame baked animations: the largest risk; fall back to keys every second
frame, or per-shot animation files loaded at the cuts) from the user heap the 2D scene uses, to be measured;
polygons as §14.2; **ITCM: none; always-loaded memory: the existing 150-byte stub only** (it is reused).

### 15.4 Tests (on one combined build, run by the lead)
- the bad-read watcher over each version's title and the whole scene;
- polygons and vertices per frame from DeSmuME (polylimit's method) against the preview's log;
- after the scene: flags, weather, map and position equal to a run of the 2D scene from the same save; save, reset,
  Continue;
- an emulator recording of each title and of the scene, next to the approved preview;
- the user's part: melonDS and hardware for the blended layers and the translucent shaft.

### 15.5 Effort and order
| Step | Effort |
|---|---|
| Exporter + converter + round-trip checks | 2–3 days |
| Titles (three versions, switch, sr-next patch) | 1–2 days |
| Scene player + timeline export + packing | 3–4 days |
| Tests and fixes after the first build | 1–2 days |

## 16. Resume here (2026-12-03, after the restart)

State: previews approved (Sootopolis v5, the three titles); the short scene's preview sent, no verdict yet. Commits on
main: `e9931004` (preview scripts + notes), `8ed3b363` (exporter, round-trip checks, short cut), `f24e47f7` (ToG3D
material/texture kinds, `.mat.json`, `--textures`). No game code written yet. No build asked for yet.

### Measured heap (release ROMs, DeSmuME on cp -c clones; work/agents/rayquaza3d/sfx/heap_measure.json + .py)
- Emerald v4.1, script command 494 entry (after FieldClose, before the scene allocates): heap 1 (USER) free
  1,382,536 B in one block; overlays loaded 12 and 27 only. The 2D scene takes 125,668 B at its peak
  (117,348 its file). After FieldOpen heap 1 has 28,776 free again (as before the scene).
- Title, all three versions the same (Emerald v4.1, Sapphire/Ruby v21.1, 900 frames in): heap 22 (TITLE) size
  1,179,648, free 1,098,984 (largest 1,098,876), used 80,664; heap 1 free 317,592.
  (Heap 22 with size 0x70000 is the boot screens, not the title.)

### Decisions from those numbers
- Titles: step-1 animations (as approved; no keyframe thinning needed): model + animation is 234-261 KB, and
  about 400 KB with the animation doubled to 60 fps (below), of 1,099 KB free.
- chases_away is NOT split: it is loaded whole with the `--trim` animation files, about 1.0 MB while loading and
  865 KB after the texture images are released, plus terrain/effects/timeline (est. 150-250 KB) in a child heap of
  heap 1 made from the 1.38 MB free at entry (child size = largest free block - 64 KB). The lowest free heap must be
  logged in the test build. Section 15's estimates and "the short scene stays 2D" are superseded: the short scene
  (`em_rayquaza_scene 0`) is 3D too = the first 172 frames of duo_fight (SHORT_SHOTS in scene_soot.py).
- Shots load at the cuts (synchronous reads in the black frames between shots). The player's clock is the VBlank
  count / 2 (30 fps) and is never held back by a load: after a slow load on hardware the next shot starts a few frames
  in (inside its 8-frame fade-in), every skipped sound cue still fires, so picture, effects and music stay in step.
  Hardware-only risk to flag: chases_away's load (about 1 MB) may eat its first frames.

### Facts found for the title (ov162 title.c)
- The title runs at 60 updates a second (TIMEOUT 6780 frames = 113 s): TitleG3D_Draw steps each animation by one
  frame per update and StepCurve steps the camera once per VBlank. The preview is 300 frames at 30 fps, so title data
  must be 600 frames (each frame twice): animations exported doubled at step 1, the camera curve doubled, then
  repeated to 7781 frames (`demo3d_curve.py --loop-to 7781`).
- Engine layout: 3 actors drawn in order with an identity transform; actor 0 = resource 0 (model) + 1 (one animation);
  actor 1 = 2 + 3; actor 2 = 4 + two animations (5, 6). Black 2: a/1/5/8 447+446, 449+448, 451+452+450, curve 453
  (738 KB together; White 2's 454-461, 840 KB, are unused in Black 2, so the archive need not grow).
  4 fixed lights (sLightSetups, data in ov162), G3X_AlphaBlend on, alpha test off, anti-alias on, far plane 2048.
- Plan: actor 0 = the creature; actor 1 = the backdrop quad; actor 2 = particles (16 one-quad joints; Emerald: the
  wisps quad). Backdrop, particles and wisps are models whose joints carry the per-frame placement (they follow the
  camera), exported like the creatures. Texture scroll without NSBTA: the quad is one texture period larger and slides
  in its own plane (joint translation = -(scroll mod 1) periods). The preview's ambient = material emission (ToG3D
  `"emission"`); lights = sLightSetups patched per version. Ruby's magma light pulses (glow 0.85 +- 0.15, 3 a loop):
  needs a few bytes of code (light 0's colour per frame) in TitleG3D_SetFrame's dead room (0x0219d7d8, 0x6c; SetFrame
  itself becomes `bx lr` so Start does not jump the camera), called from StepCurve; or it is left out and said so.
- Any ov162 change needs the compressed-size check (title.py FILL / `tune`, a rig build): ask the coordinator.

### Facts found for the scene player
- The 2D scene is a relocatable blob (arm-none-eabi-gcc, linked twice to find relocations) in arc 211, loaded by
  emerald_rayquaza_stub.c (command 494, Frontier code area, ~150 B, nothing in ITCM) and run as a proc
  (CreateScrCmdOverlayProcess 0x021574f4; Init/Main/Exit). The 3D player is built the same way with the same stub
  and header ('EMRQ'), chosen by HOENN_RAYQUAZA_3D=1: no new always-loaded code.
- Black 2's 3D library is decompiled (external/pokebw2/src/gfl/g3d_system.c, g3d_util.c). Addresses (thumb):
  GFL_G3DSysCreate 0x02048d28, SysFree 0x02048f44, MtxSetProjection 0x02048fbc, MtxSetViewLookAt 0x02049188,
  MtxViewFlush 0x02049af0, ReqSwapBuffers 0x02049aa0, SysLightSet 0x02049100, ResGetAllocSize 0x02049290,
  ResSetup 0x020492bc, ResUploadAndReleaseTexData 0x02049518, ResFreeTexData 0x02049534, ResFree 0x02049404,
  MdlCreate 0x0204972c, MdlFree 0x020497d4, AnmCreate 0x0204980c, AnmFree 0x02049888, ActorCreate 0x020498b8,
  ActorFree 0x02049934, ActorBindAnm 0x02049974, ActorSetAnmFrame 0x020499e4, SysDrawObj 0x02049b5c,
  GFL_HeapCreateChild 0x0203a15c, HeapDelete 0x0203a1d0, GFL_VBlankTCBAdd 0x020056fc, GFL_TCBRemove 0x0203a6a8,
  GFL_ArcSysReadHeapNew 0x0204a934, gfxClearColor 0x02074f24. Create the 3D system with dtcmAllocSize 0 (no NNS
  command buffer), so the player's own geometry commands stay in order with NNS's.
- Player design: creatures and the near terrain (1,548 stored triangles, 16 materials, one static joint) are
  NSBMD models drawn through GFL_G3DSysDrawObj in shot coordinates; LOD models share one texture set
  (`embed_textures: false`). Creature light = DS light 0, terrain light = light 1 (light masks 1 / 2); the preview's
  ambient x tint is written into each material's emission word every frame (offsets from `.mat.json`).
  Everything else (sky, far-town matte, rain, cloud layer, stripes, beam, rings, foam, shaft, glow, billboards) is
  drawn as the preview draws it: textured quads sent as geometry commands by the player, from a per-frame timeline the
  exporter bakes out of scene_soot.py (camera with shake, view matrix, FOV, lights, visibility, brightness, bars,
  quads, sound cues), so the DS repeats the approved frames without re-deriving any motion.
  Effect textures and mattes live in the player's own VRAM area (banks C+D as texture slots 2-3, palette bank F),
  NNS manages A+B and E. Letterbox bars = BG1 (bank G) in front of the 3D layer. Bottom screen black.
  Texture formats: table in the ToG3D report (fx_glow a3i5, fx_shaft a5i3, mattes palette256 + colour 0 clear,
  most effects palette4/16 + colour 0 clear). Texture names are at most 13 characters.

### Next steps, in order
1. export_ds.py: title extras (backdrop / particles / wisps models, 600 frames, emission + light table per version);
   Sootopolis: terrain model, timeline per shot, texture pack; re-run ToG3D (also to make the `.mat.json` files).
2. Title: `HOENN_TITLE_3D=1` style in b2tools/patches/title.py (files into a/1/5/8 446-453, light data, CODE edits);
   Emerald on main; Sapphire/Ruby as b2tools/release_kit/next/titles_3d.patch (`git apply --check` on ~/HoennB2_srnext).
3. Scene: b2tools/patches/emerald_rayquaza3d.c + .py (blob, arc 211 files), both `em_rayquaza_scene 0` and `1`.
4. Report "code ready to build" (what to build, the ov162 size check); then the tests on the coordinator's ROM.

Paths: scripts b2tools/rayquaza3d/, b2tools/java/ToG3D.java, b2tools/g3d_roundtrip.py, b2tools/demo3d_curve.py;
work data (git-ignored) work/agents/rayquaza3d/ (g3d/ exporter output, g3d_out/ converted files, ds/ textures,
soot/ terrain, sfx/ sounds + heap numbers, scratchpad_backup_20261203/); previews ~/Desktop/Rayquaza_3D_preview/.
Rules: section 15's list; Trash only, no builds by this agent, ORAS data and work/ never in git.

## 17. What was built (2026-12-03): code ready for the first test build

Nothing below has run in a ROM yet. Offline checks done: the converters' round trips, the timelines read back the way
the player reads them (check_soot.py: OK), the title files dry-run into copies of a/1/5/8 and ov162, the player
compiled and linked (no undefined symbols), the 2D scene's file byte-identical after the shared link step was split
out of emerald_rayquaza_scene.py.

### Switches
- `HOENN_TITLE_3D=1`: title.py's style '3d' (section 16; commits 787b67da, 7898bf49 = Sapphire/Ruby as
  b2tools/release_kit/next/titles_3d.patch). Needs roms/3d/title_<version>/.
- `HOENN_RAYQUAZA_3D=1` (Emerald): emerald_rayquaza_scene.py builds b2tools/patches/emerald_rayquaza3d.c in the 2D
  scene's place (same 'EMRQ' file in arc 211, same stub, same command 494, same script lines; both
  `em_rayquaza_scene 0` = the first 172 frames of the fight, 190 frames in all, and `1` = the whole scene, 1,314
  frames). Needs roms/3d/soot/. Without the switch the build is the 2D scene, unchanged.
- Data never in git (made from the user's Omega Ruby dump): roms/3d (or $HOENN_3D_DATA). To make it again:
  Blender runs b2tools/rayquaza3d/export_ds.py (`soot`, `timeline full`, `timeline short`, `title <version>`), then
  `python3 b2tools/rayquaza3d/pack_soot.py work/agents/rayquaza3d roms/3d/soot` and
  `python3 b2tools/rayquaza3d/check_soot.py work/agents/rayquaza3d roms/3d/soot`.

### The scene's files (arc 211, after a directory file 'RQ3D' + count; 31 files, 2,394,996 B)
scene.json (in roms/3d/soot, not in the ROM) lists them and everything the patch turns into ray3d_data.h: the shots
(first frame, length, timeline, matte pack, models with their animation file, first shown frame and material emission
offsets), the 18 effect textures (TEXIMAGE_PARAM, palette base, size), the cue sheets.
- `.rqtx` texture pack: 'RQTX', count, texBytes, palBytes, then 36 B a texture {TEXIMAGE_PARAM with the address, palette
  base, width*16, height*16, pad, texOff, texSize, vramOff, palOff, palSize, palVramOff}, then the data. The player's
  textures are at 0x40000-0x7FFFF of texture VRAM (banks C+D); its palettes at 0x8000-0xFFFF of bank E.
  (They were first put in bank F at 0x10000: wrong, a 4-colour texture's palette base is 13 bits of 8 bytes and
  cannot point past 64 KB. Found before any build.)
- `.rqtl` timeline: 'RQTL', frames, shapes, shapesOff, indexOff, size; a 112 B record a frame (brightness, bars, sky
  colour, sin/cos of half the field of view, the creatures' light colour + emission + direction, the terrain's light
  colour + emission, model mask, terrain on, the camera's right and up, item count, eye, target, the 4x3 view matrix)
  followed by its items: SHAPE 12 B (a quad whose corners stay the same all shot, in world or camera space, with a
  texture offset), SPRITE 12 B (a billboard: centre, half size), QUAD 48 B (four corners; `space` 0 world in 1/8 unit,
  2 camera space in 1/512 unit for quads close to the lens). Opaque items first, then translucent ones far to near with
  polygon ids 1-62. The C structs in emerald_rayquaza3d.c mirror pack_soot.py.

### The player (emerald_rayquaza3d.c; 6.4 KB file, 6.2 KB in memory, all of it inside the scene's own file)
- Heap: Black 2's user heap (1) directly, no child heap: 1.38 MB free at entry (measured). Every file read is checked
  against the largest free block first; a file that does not fit is not loaded, its model is not drawn, and
  `R3_failed` counts it (the scene still ends normally). The largest shot (chases_away) needs about 1.02 MB + the
  terrain (62 KB) + the trimmed texture files.
- Test counters in the file's memory (addresses = the stub's `RQ_lastBlob` + 32 + the offsets the patch prints):
  `R3_minFree` (smallest largest-free-block after a load), `R3_failed`, `R3_drawn`, `R3_skipped`, `R3_maxItems`.
- Per frame: projection (near 4, far 6000), look-at, light 0 (creatures) and light 1 (terrain) through Black 2's G3D
  library; emission written into the materials; terrain and models drawn with GFL_G3DSysDrawObj; then the items as
  geometry commands through the per-command ports (0x04000400 + 4 x command); SWAP_BUFFERS = 3 (manual sort, W buffer).
  Brightness (master brightness, also the white flashes), bars and sky colour are written at the VBlank that shows
  the picture.
- Clock: VBlanks / 2, counted in an HBlank task at the first VBlank line (Black 2 runs VBlank tasks from its main
  loop, not the interrupt: GFL_VBlankTCBAdd would stop counting during a file read).
- Bars: BG1 tiles (bank G), 9 tiles with 0-8 black lines, flipped for the bottom bar; pixel-exact, no window.
- Sound: mix_sound.py's cue sheet with Black 2's own calls (cries, GFL_SndSEPlay, GFL_SEPlayKeepVol on the captured
  player, rain 1763 on/off). Music as the 2D scene and only with the Hoenn music answer: the whole scene stops the
  map's song at its first frame, starts mus_rayquaza_appears at frame 245 and again at 1066, stops it at the end;
  the short one leaves the music alone. Exit is the 2D scene's (rain off, the field's song again, fade to black).

### Not the same as the preview, or not verified (to flag at every report until tested)
- Sound: the preview's per-clip gains, cut lengths and the music's dip to 40 % (frames 950-1004) are not reproduced:
  Black 2 plays each sound at its own volume and length.
- Loading: on a real DS the read before chases_away (about 1 MB) is probably longer than the 10 black frames; the
  shot then begins some frames in (the picture stays black, the sound cues still play). Emulators read instantly, so
  this needs a real-hardware run or melonDS with its card timing.
- Never run: texture binding of a model without textures to a separate .nsbtx by name; NNS's handling of the material
  kinds ToG3D writes (clip, blend, unlit, emission); the direct VRAMCNT writes (C, D, E to LCDC and back); writing
  commands to the ports right after NNS's own (NNS_G3DWaitFIFO is called first); the HBlank-task clock.
- Polygons and vertices a frame are the preview's numbers (its own count of facing, on-screen polygons); the DS's
  count after clipping is to be read from the emulator in the test.
- g3d_roundtrip.py reports FAIL for terrain.nsbmd: the checker pairs each stored vertex with the nearest exporter vertex
  by position only, and the terrain has many vertices at one position with different texture coordinates and normals.
  Checked another way (position + texture coordinates + normal together): all 4,062 stored vertices match, positions
  within the bound, texture coordinates within 0.06 texel, normals within 0.003; 1,548 triangles as exported.
- Title: ov162's compressed size is not tuned (`FILL['3d']` empty; Ruby has no dead bytes left to tune with), the
  title keeps Black 2's anti-aliasing (the preview had none), heap use about 830 KB of 1,099 KB free.
- ROM layout: arc 211 grows by 2.4 MB with the switch (not in build_rom.py's RESERVE table).

## 18. Closed without a ROM build (2026-12-03, after the "code ready" report)

- **Arc 211**: `RESERVE[211] = 4 MB` in build_rom.py, Emerald only (commit 06933787). v4.1 has 223 KB there, the 3D
  scene makes it about 2.54 MB; Sapphire and Ruby keep their layout. Emerald's base savestates must be made again.
- **ov162's size needs no rig build.** b2tools/blz_size.py works out the size dsd compresses an overlay to. The rule
  was found from the ROMs and checked on every compressed overlay of Emerald v4.0/v4.1, Sapphire v21.1 and Ruby v21.1
  (332 each, size and uncompressed start both equal): greedy backward LZ, and the start of the file stays uncompressed
  from the first token at which compressed + rest falls below the size of the whole file compressed.
  title.py's `code_3d` uses it: `FILL['3d'] = (keep, noise)` per version (TITLE3D_DOC), 15204 B for all three with
  ov162 as the releases have it (hoenn_intro + sprite_switch): Sapphire (122, 33), Ruby (6, 0), Emerald (122, 35).
  Ruby's fix: 122 bytes of title code that nothing reaches since the 29 s layer swap was turned off (plus the 8 bytes
  left of StepCurve) are zeroed except the first 6; Sapphire and Emerald keep that code and get 33 / 35 bytes of fixed
  noise after SetFrame's `bx lr`. If another patch's ov162 bytes change (sprite_switch's four calls move with its
  code), `code_3d` notices the size is off, searches a new pair and prints "SEARCHED": store the pair it names.
  This only sees edits made before title's code step; after a build, check with
  `python3 b2tools/blz_size.py work/rom/code/arm9_ov162.bin` (must print 15204) or rom_layout_diff.py.
- **Sound**: the cue sheet now carries the preview's levels and cuts (pack_soot.py `cues`): every effect's gain as a
  player volume (GFL_SndPlayerSetVolume on the sequence's player right after it starts, as Black 2's intro does;
  volume = 127 x sqrt(gain), the SDK's square curve), `se_stop` where the preview cuts a clip short, the rain at 30 %,
  the music at 75 % with its dip to 40 % at frames 950-1004 (five steps each way) and its fade over the last 20
  frames; the field's song is put back to 127 at exit. Cries stay at Black 2's own volume (the preview had 0.9-1.0).
  Not heard yet: the volume curve is from the SDK's documentation of it, to check by ear.

### Test list for the build (run in this order on cp -c clones, one emulator at a time, muted, headless)
Counters: the scene file's address is the stub's `RQ_lastBlob` (frontier area; the build's patch report gives the
stub's address); counters at that address + 32 + R3_minFree 0x1aa0, R3_failed 0x1b60, R3_drawn 0x1b64, R3_skipped
0x1b68, R3_maxItems 0x1b6c (the patch report of the build repeats them: use its numbers if the code changed).
1. Layout: `blz_size.py` on each version's code/arm9_ov162.bin = 15204; rom_layout_diff.py Sapphire vs Ruby (same
   FAT); arc 211's size = 24,052 + 4 MB in Emerald; title files in a/1/5/8 at their original sizes.
2. Title, each version: boot to the title with the bad-read watcher on; 700 frames (one loop + wrap); frame dumps
   at loop frames 0, 150, 300, 450 next to the approved preview's; polygon and vertex counts from the emulator a
   frame (limit 2,048 / 6,144); heap 22 free; Ruby's light 0 colour over 200 updates (22..31 red); A -> cry -> menu;
   timeout (113 s) -> restart; the bottom screen's credit line.
3. Scene, full (`em_rayquaza_scene 1`): from a save before Sootopolis's scene, watcher on from command 494 to
   FieldOpen; a frame dump every 2 VBlanks next to the preview's 1,314 frames (per shot: first, middle, last and
   every cue frame); polygon/vertex counts a frame; R3_failed = 0, R3_skipped = 0 (emulator), R3_minFree,
   R3_maxItems = 31; heap 1 free before = after; sound channel log at the cue frames (which sequence, which player,
   volume), music with the Hoenn answer and silence change with the Unova answer.
4. Scene, short (`em_rayquaza_scene 0`): the same, 190 frames, music untouched.
5. State after each: flags, vars, weather, map, position, facing, party, the field's song = the 2D build's at the same
   point (the same save run through a 2D build of the same commit, or v4.1); then save, reset, Continue; then
   walk, open the bag and a battle (3D system and VRAM banks back in the field's hands).
6. Twice in a row (the scene's file loaded again, counters fresh), and once with the step-limit/clock switches the
   test builds turn off left on.
7. DeSmuME and melonDS both for 2-4 (frame dumps compared with each other).

### For the user's own check (melonDS, and a real DS if one is at hand): what an emulator run of mine cannot settle
- The bars and the 3D picture: the letterbox is a 2D layer (BG1) over the 3D layer; master brightness does the
  fades and the white flashes. Look for a line of the wrong colour where bar and picture meet, in fades and flashes.
- The light shaft (descends, frames 470-718) and the cloud layers are translucent polygons over translucent
  polygons: look for the shaft cutting holes in the clouds or flickering (polygon-id rules differ a little between
  DeSmuME, melonDS's software renderer, its OpenGL renderer and hardware: use the software renderer).
- The cut into the last shot (frame 806-816, after the charge): on a real DS the read of about 1 MB will likely take
  longer than the 10 black frames; the shot then starts a little way in. Say how long the black lasts.
- The title: anti-aliasing is on (Black 2's), the previews had none: edges look softer.
- Sound levels by ear: rain under the cries, the music dip before the roar.

## 19. Ruby title v2: Groudon in three-quarter view (approved 2026-12-03)

The user on the first Ruby title: "if possible can we position Groudon a little to the side, he looks a tiny bit
awkward full facing the camera like that", then "I like the angle you have for Kyogre". On the v2 preview:
"yes use that one for ruby".

- What changed: Groudon's model is turned 32 degrees (yaw -32, head towards screen left, the side Kyogre shows on the
  Sapphire title), no sideways shift (a try with X -5 pushed him too far left). Only the model turns: the camera, the
  lights and magma glow, the backdrop, the embers, the pulse and the logo are the approved ones. Sapphire and Emerald
  are untouched.
- Where: `b2tools/rayquaza3d/scene_title.py`, `RUBY_YAW` (default now -32; `TITLE_RUBY_YAW=0` gives the first title
  back) and `RUBY_X`.
- Checked on the preview's 300 frames: the loop seam moves the vertices 0.348 units against 0.346 for a normal step
  (no jump); Groudon stays inside x 52-195 of 256 and y 21-161 of 192 (feet and tail clear of the edges); 1,453-1,493
  polygons a frame (the first title: 1,534-1,570), so the budget is a little better.
- Game data: `roms/3d/title_ruby` still holds the FIRST angle. It is regenerated after the combined test build ends
  (the Sapphire/Ruby build reads roms/3d), with the round-trip and polygon checks. It is data only: no code change for
  Sapphire/Ruby, ov162's size tuning stands, no new titles_3d.patch. So the combined test ROM shows Ruby's first angle.
- Previews: `~/Desktop/Rayquaza_3D_preview/titles/Title_Ruby_3D_loop_v2.mp4`, `still_title_ruby_v2.png`,
  `still_title_ruby_old_vs_v2.png`.

## 20. rc1 in the emulator (2026-12-03): first ROM results, and what round 2 needs

ROMs: Emerald 323f8233, Sapphire 17c67da7, Ruby 5f285c8b (cp -c clones in work/agents/rayquaza3d/rc1/rom). DeSmuME
only (py-desmume, muted), with the bad-read watcher, the alloc-fail / assert / exit traps and the DS-rule polygon
count of polylimit's Meter (clipped and culled, as polygon RAM stores them). Scripts: work/agents/rayquaza3d/rc1/
title_test.py, scene_test.py, save_test.py, run.sh (not in git). No melonDS run of mine: that is the user's check.

**Titles (cold boot, 700 frames, A):** all three draw, loop without a jump (frame 0 = frame 600), no ARM9 bad
read, no trap, A opens the menu. Stored polygons / vertices a frame, worst: Emerald 774 / 1,620, Sapphire 1,087 /
2,020, Ruby 1,571 / 3,048 (limits 2,048 / 6,144). Ruby's glow pulses (bottom screen's mean red 71-82). Ruby in rc1
is the first angle; the -32 degree data is in roms/3d/title_ruby for round 2 (only groudon_full__loop.nsbca changed,
179,408 B; round trip OK, up to 1,465 triangles facing the camera). Not tested: the 113 s timeout restart, the
title heap's free figure (no allocation failed).

**ov162:** rc1 Ruby 15,208 B, Sapphire and Emerald 15,204 B. Cause: title's size tuning ran before sprite_switch put
its four calls into ov162 (it is later in the patch list), and those bytes moved with this build. Fix ae29355a:
build_rom.py calls a patch's `finish_code` after the last patch; title.finish_code tunes again on the finished
overlay and stops the build if it is not 15,204 B. On rc1's own overlays all three come out 15,204 B. Sapphire/Ruby:
b2tools/release_kit/next/titles_3d_fit.patch. Ruby has only 131 settings to try (no noise room): if none fits one
day the build stops with a clear message.

**Scene (Emerald; test setup by RAM: a party Pokémon, the story variables of the moment before the scene, the house's
stairs warp pointed at Sootopolis's Pokémon Center door; then the game's own script):**

| run | VBlanks | drawn | skipped | failed | maxItems | minFree | polygons / vertices, worst |
|---|---|---|---|---|---|---|---|
| short (`em_rayquaza_scene 0`) | 438 | 172 | 0 | 0 | 31 | 0xC7A1C (818 KB) | 1,539 / 3,791 |
| short again, same game | 438 | 172 | 0 | 0 | 31 | 0xC7A1C | 1,539 / 3,791 |
| full (`1`), Hoenn music | 2,686 | 1,217 | 36 | 0 | 31 | 0x3CED4 (250 KB) | 1,625 / 3,934 |
| full, Unova music | 2,686 | 1,218 | 35 | 0 | 31 | 0x3CED4 | 1,625 / 3,934 |

No ARM9 bad read, no trap, bottom screen black, bars at their heights (16 lines, 9 at the end, both edges). The
pictures match the preview's (out/scene_e_full_sheet.png, grabs beside the preview's frames).
- "skipped" in rc1 counts the frames that pass while a shot's files load: 5, 5, 3 at the first three cuts (inside
  their 10-13 black frames, nothing lost) and 22 at the cut into chases_away (10 black frames): **the last shot
  begins 13 frames in, already in the emulator.** Fixed for round 2 (a65a32c8): the clock goes back to the shot's
  first frame when a load overruns (`R3_held` counts it), and `R3_skipped` no longer counts the gap.
- **White flashes turn the letterbox bars grey** (master brightness lights the BG layer too; the preview keeps them
  black). Fixed for round 2 (a35ca155): the flash is the colour effect "brightness up" on the 3D layer alone
  (BLDCNT 0x0081, BLDY = level). Tried on rc1 by writing those registers from the test at the flash frames: bars
  0, picture whitened (out/bld_tryout.png). The compiled change itself has not run in a ROM.
- Sound calls arrive at their cue frames with their volumes (log/e_full.txt). Hoenn answer: the scene's song starts
  at frames 245 and 1066 and the field's song is asked for again at the end; Unova answer: no music call at all.
  Not judged by ear (muted). Open: for a sound started on a chosen player (GFL_SEPlayKeepVol) the volume goes to
  the player GFL_SndSeqGetPlayerIndex names, which in the log is not always the chosen one; to hear in melonDS.
- **End state against the 2D port** (v4.1, the same setup and inputs): zone 319, tile (61, 53), Sootopolis state 2
  (short) / 5 with Sky Pillar state 3 (full), the legends' hide flags, the party: equal. The flag and variable block
  differs in one bit, FLAG_MEGA_EVOLUTION (rc1's new question), in both runs. The last song call is the same in
  both (the scene's own, then the field's at exit).
- After the full scene: walk OK; in-game save OK ("saved the game"); cold boot, the 3D title, Continue: Sootopolis
  (61, 55), party intact, walk OK. Not done: the bag and a battle after the scene (the harness tapped SAVE, not
  BAG), a run on melonDS.
- Round 2's counters (the blob grew to 7,320 B): file address + 32 + R3_minFree 0x1ac4, R3_failed 0x1b84, R3_drawn
  0x1b88, R3_skipped 0x1b8c, R3_maxItems 0x1b90, R3_held: the build's patch report.

Recordings (no sound; DeSmuME): ~/Desktop/Rayquaza_3D_preview/ingame/ Title_Emerald_ingame_rc1.mp4,
Title_Sapphire_ingame_rc1.mp4, Title_Ruby_ingame_rc1_old_angle.mp4, Sootopolis_short_ingame_rc1.mp4,
Sootopolis_full_ingame_rc1.mp4 (rc1 as built: grey bars in the flashes, the last shot starting late).

**Round 2 needs:** main at a65a32c8 or later (flash, clock, finish_code); titles_3d_fit.patch on sr-next; the
regenerated roms/3d/title_ruby; then the scene and the Ruby title once more on the new ROMs, and the bag / a battle.

### 20b. Round 2 in the emulator (2026-12-03; Emerald 20caab04, Ruby fe0ad2e0; work/agents/rayquaza3d/rc2/)

All pass (DeSmuME, muted, bad-read watcher, traps, polygon meter):
- Flashes: 76 frames with BLDCNT 0x0081 in 7 flashes, master brightness never raised; the bars' rows (0-8, 183-191)
  are 0 on every flash frame and the one after (out/scene_e2_full_flash_f0448.png).
- chases_away starts at its own frame 0: R3_held 12 (one hold at the cut; the clock goes back to 816); frames match
  the preview through the fade-in (out/scene_e2_full_chases_away_vs_preview.png). Frame 816 shows for one VBlank
  instead of two after the hold; it is black (start of the fade-in), so nothing visible.
- Full scene, Hoenn music: VBlanks 2,711, drawn 1,230, skipped 4, held 12, failed 0, maxItems 31, minFree 0x3CE5C,
  worst 1,625 polygons / 3,934 vertices; ARM9 bad reads 0 (ARM7 hits only, the same 56 addresses as rc1).
- After the scene: the Bag opens and closes; one wild battle (Route 119 grass via a RAM door warp) opens and ends
  normally; ARM9 0 (post_test.py).
- Ruby title at -32 degrees: 1,454-1,494 polygons / 2,826-2,907 vertices, loops, glow pulses, A opens the menu
  (out/title_ruby_rc2_bottom.png).
- Round 2's counter offsets (blob 7,404 B; file address + 32): minFree 0x1b14, failed 0x1bd4, drawn 0x1bd8, skipped
  0x1bdc, maxItems 0x1be0, held 0x1be4. The build log does not print them: compile emerald_rayquaza3d.py from the
  build tree to read them.
- Left for the user (melonDS): bars in fades/flashes, the light shaft and clouds, the black before the last shot,
  the title edges, sound levels by ear.
