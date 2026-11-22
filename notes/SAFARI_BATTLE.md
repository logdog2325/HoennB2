# Gen 3's Safari battle in HoennB2 (research and design, 2026-11-13)

The user's decision (notes/DECISIONS.md 2026-11-13, extending 2026-11-10): wild battles in the Safari Zone become Gen 3's
Safari battle in all three versions. The player has no Pokémon of their own out, and the menu is Ball / Pokéblock /
Go Near / Run, with Gen 3's catch and flee odds. Fly, Teleport and a whiteout still end the game when the player
arrives elsewhere.

This file is research and design only. Nothing has been built and the decomp has not been changed. Today's Safari Zone
code is in decomp `include/hoennb2/safari.h` and `src/hoennb2/resident/safari.c`, and notes/STORY_HANDOFFS.md
"Safari Zone" describes it.

**Mockups.** They are in `screenshots/safari_battle/mockups/`, with `sheet_2x.png` showing all three at double size.
They are built from real Emerald NDS v3.1 battle frames and Gen 3 art, with every label in Black 2's own font.
The tools and source frames are in `work/agents/safari_battle/` (`cap.py`, `cap2.py`, `mock.py`; not committed).
- **A:** the recommended look. The four buttons are on the move screen, the top screen has Gen 3's Safari box, and the
  ball count is also on the bottom screen.
- **B:** Black 2's command screen relabelled.
- **C:** choosing a Pokéblock inside the battle screen. This is open point 3.1 (b).

## Implementation status (2026-11-13: built; the Emerald test ROM 93f7a6ca passes, S/R next)

The user's choices (notes/DECISIONS.md 2026-11-13 "Safari battle design"): look **B**, the real Pokéblock **Case**
full-screen, **DexNav** battles as Safari battles, and the lead's defaults (Gen 3's formula, the escape-factor-0 quirk
kept, Black 2's lines where it has one, the doubles guard, no Retire / step window / Feeders).

| Piece | Where (decomp external/pokebw2_new, branch hoennb2; HoennB2 main) | State |
|---|---|---|
| The switch | ov012 `event_battle.c` `EventWildBattleCall_Callback`: `GameEvent_Create` -> `HoennB2_SafariBattle_CreateEvent` (same size; `changed` lists its 4 bytes); `EventBattleCallWork` moved to `include/field/event_battle.h` (no code change) | built, layout kept |
| The event | `src/hoennb2/resident/safari_battle.c` (+768 B resident, ov344 34,912 B): music, encounter effect, field close, the scene, the Case between runs (`POKEBLOCK_CASE_MODE_BATTLE`), ov330 after a catch, "seen" otherwise, the result (`BTL_RESULT_CAPTURE` / `FLEE` / `FLEE_FOE`), field open; a double or a partner falls back to Black 2's battle (the doubles guard) | built |
| The scene | overlay **350** `src/hoennb2/safari_battle/safari_scene.c` at the app address (0x021998C0-0x0219BCE0, 9,248 B; ends before ov330 0x0219CE80 and ov168 0x021DDA60): Entree Forest's view (0x231 the Pokémon, 0x23e the trainer that stays), Gen 3's turn, the command screen with BALL / POKéBLOCK / GO NEAR / RUN, Gen 3's Safari box on main BG 2 | built |
| Gen 3's rules | `src/hoennb2/safari_battle/safari_logic.c` | `b2tools/safari_battle_check.py`: 10,189 cases = pokeemerald's (start, flee roll, Go Near, Pokéblocks incl. the quirk, ball shakes) |
| Art | `include/hoennb2/safari_battle_art.h`, made by `b2tools/safari_battle_art.py` (Gen 3's healthbox_safari.png + Black 2's font; the labels from the real frame `screenshots/safari_battle/source/command_screen.png`) | generated |
| The Case | `src/hoennb2/pokeblock/case_app.c`: battle mode USE / CANCEL, returns the slot; `PokeblockParam.mode/.slot` | built |
| Text | `src/text/overrides_safari.json` script/0434 lines 34-42 (`HOENNB2_SAFARI_TEXT_*`); Black 2's own system 19 / 106 lines | `scripts.py check_safari` checks them |
| Balls out mid-battle | global script 10385 `Script_SafariOutOfBallsSilent` (warp only; Gen 3's `OutOfBallsMidBattle`); safari.c picks it after a battle whose last ball missed | built |
| ROM table | `b2tools/patches/safari_battle.py` puts overlay 350 in the ROM's overlay table (build_rom.py, after dexnav) and checks it ends before ov168 | ready |
| Tests | `work/agents/safari_battle/test_safari.sh e|s|r ROM` (`test_safari.py` stages: intro, gonear, ball, block, run, lastball, flee, fleeroll, shiny, shakes3, dexnav, savecont / cont, outside, steps; `run_batch.sh VER stage...`, `watch_<stage>` under the bad-read watcher) | run on the Emerald test ROMs edd2f585 and 93f7a6ca (below) |

**First emulator run (Emerald test ROM edd2f585, 2026-11-13):** the battle starts and its intro runs, but the game hung at
the menu: `BtlvInput_SetScreen(1)` (the command screen's transition expects a battle: the camera zoom on the player's
Pokémon and Black 2's idle camera) ended in a jump into stale memory (backtrace: BtlvInput_StandbyToCommandTask ->
StartButtonRise). Fixed in decomp 944816ab8: the scene shows the command screen itself (archive 11 maps 361 / 0x174 on
BG 4 / 5, the waiting ball's BG 7 off, the palettes faded back as the battle does), so the six party markers are gone too;
the trainer comes from `BtlvEffect_SetTrainer` (effect 0x23e showed none); the Safari box appears with the trainer; the
wild line is system 19 line 1. The real 500-step game (path only, no battle) passed on that ROM.

**Second run (Emerald test ROM 93f7a6ca: main ec53c1ee, decomp bdd098558; work/agents/safari_battle/test_safari.sh,
screenshots/safari_battle/tests/contact_sheet_e_round2.png):** intro (trainer stays, Safari box, BALL / POKéBLOCK /
GO NEAR / RUN, no "Go!"), Go Near x5 (catch +4/+3/+2/+1/+1 to 20, escape +4, counter to 3, three "crept closer" then
"can't get any closer"), Ball (one a throw, the box's "Left:" drops, catch -> Pokédex/nickname -> party), Pokéblock (the
real Case full-screen; B in it uses no turn; a thrown block's line and Gen 3's escape change incl. the 0 quirk; the block
used up), Run, the last ball (the announcer, then the gate with no second line), three shakes and no catch ("Shoot! It
was so close, too!"; Black 2's effect 0x23a takes 3 shakes with no catch), the trainer's throw (slot 8), a shiny (the
DexNav's shiny bonus: the shiny colours and Black 2's sparkle, as effect 0x231 checks the wild slot's shiny flag; the
`shiny` stage's RAM edit comes after the sprite is made, so it shows the usual colours), the DexNav (its search becomes a
Safari battle; the caught Pokémon keeps the search's species, level and ability, and with the bonuses set in RAM 3
perfect IVs, shiny, egg move Swords Dance; the chain 0 -> 1), a catch, save and Continue (the catch kept, still in the game, another Safari battle), the
real 500 steps, Black 2's battle on Route 121, the girl's NEW style (May's back): all pass. The wild Pokémon fled in 3 of
38 first turns (8%); the turn's own roll, sampled at 150 menus (`fleeroll`: `SafariBattleParam.wildFlees`, escape
factor 3), fled 19 times (12.7%; Gen 3: 15%, within the spread: 22.5 +/- 4.4 expected). Bad-read
watcher over a full battle with a catch and over the Case round trip: no ARM9 bad reads.

**Sapphire / Ruby v20.2 candidates (2026-11-19; sr-next 1331ef88, release/Pokemon_Sapphire_NDS_v20.2.nds 49e24b8f,
Pokemon_Ruby_NDS_v20.2.nds afcde395, run on clones; screenshots/safari_battle/tests/contact_sheet_sr_v20.2.png):**
Sapphire / Ruby's Safari Zone (pokeruby's four areas) puts the arrival on the same tile as Emerald's (zone 40, (96, 99)),
so the stages' places hold. Sapphire, every stage: intro (boy CLASSIC, girl NEW), Go Near x5, Ball with a catch, the
Case round trip (B: no turn; a curious block takes the escape factor 3 -> 0, Gen 3's quirk), Run, the last ball, the
wild Pokémon fleeing (8 of 39 first turns) and the roll sampled (25 of 160, 15.6%), three shakes and no catch, the DexNav
with its bonuses set (3 perfect IVs, shiny with the sparkle, egg move 14 kept; chain 0 -> 1), save and Continue, Black
2's battle on Route 121, the real 500 steps, and the watcher over a battle with a catch (the same 56 ARM7-only addresses
as Emerald's, no ARM9 bad read): all pass. Ruby: intro (boy CLASSIC, girl NEW), Ball with a catch, the Case round trip
(an ignored block: escape stays 3), the last ball: all pass. Test fix only: intro's "Go!" check read the shared
log.txt's last 4,000 characters (the previous run's RESULT line names "Go!"), now this run's own lines.

**Emerald v3.2 candidate (2026-11-19; main e73bc25a, release/Pokemon_Emerald_NDS_v3.2.nds d7eb6f7f, on a clone;
screenshots/safari_battle/tests/contact_sheet_e_v3.2.png):** the short regression (intro boy CLASSIC and girl NEW, Ball
with a catch, the Case round trip with an enthralled block (escape 3 -> 1), the last ball, Black 2's battle outside on
Route 121): all pass.

**Final Sapphire / Ruby v20.2 candidates (2026-11-19; sr-next 8a411487 with the Discord fixes, Sapphire 27222a5d, Ruby
1967a9e0, on clones; screenshots/safari_battle/tests/contact_sheet_sr_v20.2_final.png):** Sapphire intro (boy CLASSIC),
Ball with a catch, the Case round trip (a curious block: escape 3 -> 0), the last ball, Black 2's battle outside; Ruby
intro (girl NEW) and Ball with a catch: all pass.

**The trainer's throw loop (2026-11-22, the user in melonDS):** after the first Safari Ball the trainer's back sprite
kept playing its throw. Black 2's throw effects never stop that animation: they take the trainer off the screen after
it (effect 0x234 slides it away), and ours stays. Fixed in decomp ec1c122c5 (overlay 350, 9,344 B):
`Trainer_Throw` watches the throw's end (`BtlvMcss_WatchAnimationEnd`, as btlv_effvm.c's CmdMcssPlayAnim does), and
`Trainer_Update` puts the sprite back on animation 0 (its still frame) when the throw has played once (at most 120
frames). Checked in DeSmuME on a clone of the v3.2 release with the new overlay 350 patched in (and the resident's one
literal of `HOENNB2_SAFARI_SCENE_PROC` moved to it): `test_safari.py throwanim` reads the trainer's sprite frame
(BtlvMcss entry of pos 8 -> MCSS mcAnim.animCtrl.pCurrent) every 3 frames. Before: 10-13 different frames over 60
frames at the menu after each Ball, the Pokéblock and a Go Near. After: the throw plays its 11 frames once, then the
first frame stays (1 frame over 60) after two break-outs, a Pokéblock and a Go Near, for the boy and the girl in
CLASSIC and NEW. (Girl CLASSIC after the Pokéblock: the Case round trip makes the sprite again, so its still frame has
another address than the intro's; still one frame.) The Go Near step and "watching carefully" start no animation.

Not done (listed): the Pokéblock's flying sprite (Gen 3's `General_PokeblockThrow`; the trainer throws, the lines
follow). Docs: gen_docs' Safari rules describe the battle (main e73bc25a); the release lines are drafted in
work/agents/docs/drafts/ (v20.2). Checked in the emulator in the second run: the trainer's MCSS slot
(8) for the throw, effect 0x23a with 3 shakes and no catch, the labels and the box under the screens' fades (the intro
frames), the shiny sparkle (0x231), the Case round trip's look. For the user in melonDS: the look and sound only.

## 0. In short

- **Gen 3's Safari battle is a small, separate set of rules.** The wild Pokémon never attacks. Every turn the player
  picks one of four actions, and the wild Pokémon then either watches or runs away. Two hidden numbers decide
  everything:
  - the *catch factor* (1-20), which Go Near raises;
  - the *escape factor* (0-20, times 5 % per turn to run), which Go Near raises and Pokéblocks lower.
  Ruby/Sapphire and Emerald run the same code with the same tables. The only Emerald addition is a TV counter with no
  effect on play.
- **Black 2 already has the screen we need.** Entree Forest's capture (overlay 172 `pdc_main.c`, with overlay 330
  `event_pdc_return.c`) is a battle *view* with no battle engine behind it:
  - the 3D stage, the wild Pokémon and its HP gauge;
  - the player's back sprite staying on screen with no Pokémon of the player's own;
  - its own bottom-screen buttons;
  - a ball-throw effect whose shake count and outcome the caller chooses;
  - a hand-off to the Pokédex, nickname and party/Box screens.
- **Recommended design ("path B"):** a HoennB2 scene built the way Entree Forest's is, with Gen 3's logic in plain C.
  Every wild battle in a Safari game goes there through one same-size call swap in overlay 12. Black 2's battle engine
  (ov167) is never started, so:
  - normal battles cannot be affected;
  - no stand-in party is needed;
  - abilities, the AI and items cannot get in the way.
- **Correction to the brief: we do have Pokéblocks and a Pokéblock Case.**
  - They shipped with the Contests in v19.0 / Emerald v2.0: notes/CONTESTS.md, and decomp `src/hoennb2/pokeblock/`,
    a 40-slot Case in the save.
  - The Berry Blender makes them.
  - The Safari gate already asks for the Case (`h_checkitem ITEM_POKEBLOCK_CASE` in
    `src/field_scripts/1138_room_Route121_SafariZoneEntrance.s`).
  - So the Pokéblock button can work as it did in Gen 3, using the player's own blocks (open point 3.1).
- **Finding: today's Safari Ball is not 1.5x.** Black 2's `GetBallCaptureMod` (ov167 `btl_server_flow_sub.c`) has no
  Safari Ball case, so today's Safari Ball catches like a Poké Ball. notes/STORY_HANDOFFS.md is wrong here: it says
  "Black 2's Safari Ball is a real 1.5x ball". Gen 3's Safari battle multiplies by 1.5 (`sBallCatchBonuses`), and the
  new battle will too.

## 1. Gen 3, exactly, per version

All references are pokeemerald (E) and pokeruby (R/S). pokeruby's names are older, so both are given where they differ.

### 1.1 Start and end
- **Start:**
  - E `battle_setup.c` `BattleSetup_StartWildBattle`: `GetSafariZoneFlag()` leads to `DoSafariBattle`, which sets
    `gBattleTypeFlags = BATTLE_TYPE_SAFARI` and the end callback `CB2_EndSafariBattle`, then calls
    `CreateBattleStartTask(GetWildBattleTransition(), 0)`.
  - R/S `battle_setup.c` `DoSafariBattle` does the same, with the callback `sub_80C824C`.
  - Unlike `DoStandardWildBattle`, it increments no game stats (total or wild battles).
  - Every wild battle while the Safari flag is set is a Safari battle: grass, water and fishing alike.
- **End:** E `safari_zone.c` `CB2_EndSafariBattle`, R/S `safari_zone.c` `sub_80C824C`:
  - **balls left:** back to the field;
  - **`B_OUTCOME_NO_SAFARI_BALLS`** (the last ball missed): `RunScriptImmediately(SafariZone_EventScript_OutOfBallsMidBattle)`.
    That script (`data/scripts/safari_zone.inc`) sets `VAR_SAFARI_ZONE_STATE` 1, runs `special ExitSafariMode` and
    `setwarp` to the entrance (2,5) with no message, then loads the map there directly. The player never sees the zone
    again;
  - **`B_OUTCOME_CAUGHT` with 0 balls:** back to the field, then `SafariZone_EventScript_OutOfBalls` plays SE_DING_DONG
    and says "You've run out of SAFARI BALLS. Your SAFARI Game is over.", then warps to the exit.
- **Emerald only:** `CB2_EndSafariBattle` also counts `gBattleResults.pokeblockThrows` and the catches for
  `TryPutSafariFanClubOnAir` in `ExitSafariMode`. That is a TV show; it changes nothing in play.

### 1.2 One battle, step by step
1. **Intro:**
   - the normal wild transition (`GetWildBattleTransition`);
   - the normal wild-battle music. There is no Safari song: E `pokemon.c` `GetBattleBGM` falls through to `MUS_VS_WILD`;
   - the intro slide brings the player's back sprite and the wild Pokémon in together (`SafariHandleIntroSlide`, which
     calls `HandleIntroSlide`);
   - "Wild X appeared!";
   - there is **no "Go! X!"**: E `battle_main.c` skips `STRINGID_INTROSENDOUT` when `BATTLE_TYPE_SAFARI` is set;
   - instead of a send-out, the **Safari box** slides in where the player's HP box would be (E
     `SafariHandleIntroTrainerBallThrow`, R/S `SafariHandleTrainerBallThrow`, with `HEALTHBOX_SAFARI_ALL_TEXT`);
   - the player's battler data is zeroed (E `battle_main.c`, the `BATTLE_TYPE_SAFARI` branch that clears `gBattleMons`
     for the player side).
2. **Menu** (E `SafariHandleChooseAction`, R/S `SafariHandlecmd18`):
   - the 2x2 menu is `gText_SafariZoneMenu` "BALL / {POKEBLOCK} / GO NEAR / RUN" (R/S `BattleText_MenuOptionsSafari`);
   - the prompt is "What will {PLAYER} do?" (`gText_WhatWillPkmnDo2`, R/S `BattleText_PlayerMenu`);
   - input is E `HandleInputChooseAction`, R/S `bx_battle_menu_t6_2`: the D-pad moves in the 2x2 grid, A picks, and
     **B does nothing**. There is no cancel at this level;
   - the cursor position is kept between turns (`gActionSelectionCursor`).
3. **The wild Pokémon chooses during the same selection phase**, before anything runs:
   - E `battle_controller_opponent.c` `OpponentHandleChooseMove` calls `BattleAI_ChooseMoveOrAction`, which runs
     `AI_Safari` (`data/battle_ai_scripts.s`): `if_random_safari_flee` leads to `flee`, otherwise `watch`;
   - `Cmd_if_random_safari_flee` (E `battle_ai_script_commands.c`; R/S `BattleAICmd_if_random_100`) is
     `Random() % 100 < safariEscapeFactor * 5`;
   - the result is `B_ACTION_RUN` or `B_ACTION_SAFARI_WATCH_CAREFULLY`;
   - **so the roll uses the escape factor from before this turn's action.** A Go Near or Pokéblock first counts on the
     next turn.
4. **Order** (E `SetActionsAndBattlersTurnOrder`, R/S `SetActionsAndBanksTurnOrder`, Safari branch): battler order, so
   the player always acts first, then the wild Pokémon. Speed plays no part.
5. **The player's action** (1.3). A catch, a run, or the last ball missing ends the battle there, and the wild Pokémon
   gets no turn.
6. **The wild Pokémon's action:**
   - "X is watching carefully!" (`BattleScript_ActionWatchesCarefully`);
   - or it flees (`HandleAction_Run`, wild side), giving `B_OUTCOME_MON_FLED`. `HandleEndTurn_MonFled` then prints
     "Wild X fled!" with SE_FLEE. Nothing traps it: the player has no Pokémon.

### 1.3 The four actions and their messages

| Action | Handler (E `battle_util.c`; R/S `battle_main.c`) | What it does | Messages (E `battle_message.c`; R/S `src/data/battle_strings_en.h`) |
|---|---|---|---|
| **Ball** | `HandleAction_SafariZoneBallThrow` | `gNumSafariBalls--`, then `BattleScript_SafariBallThrow` (`data/battle_scripts_2.s`): prints the "used" line, `updatestatusicon` (the box's "Left:" updates now), then `handleballthrow` (1.4) | "{PLAYER} used SAFARI BALL!" (`sText_PlayerUsedItem`); the throw with the trainer's arm (1.7); shake lines `gBallEscapeStringIds` ("Oh, no! The POKéMON broke free!", "Aww! It appeared to be caught!", "Aargh! Almost had it!", "Shoot! It was so close, too!"); catch: "Gotcha! X was caught!" and then the Pokédex and nickname flow. Safari catches skip `GAME_STAT_POKEMON_CAPTURES` (`BattleScript_SuccessBallThrow`). If the party and Boxes are full, choosing Ball prints "The BOX is full! You can't catch any more!" (`BattleScript_PrintFullBox`) and goes back to the menu (E `battle_main.c` `HandleTurnActionSelectionState`) |
| **Pokéblock** | `HandleAction_ThrowPokeblock` | opens the Case (1.5); cancelling returns to the menu and uses no turn; throwing changes the escape factor only (1.4) | "{PLAYER} threw a POKéBLOCK at the X!" (`sText_ThrewPokeblockAtPkmn`, R/S `BattleText_ThrewBlock`); `B_ANIM_POKEBLOCK_THROW`; then one of "X is curious about the {block}!", "X is enthralled by the {block}!", "X completely ignored the {block}!" (`gSafariPokeblockResultStringIds`) |
| **Go Near** | `HandleAction_GoNear` | catch factor + {4,3,2,1}[counter] (cap 20), escape factor + 4 (cap 20); counter + 1 while below 3 | "{PLAYER} crept closer to X!" / "{PLAYER} can't get any closer!" (`gSafariGetNearStringIds`). **The "can't" case still adds +1 catch and +4 escape**: index 3 is used again |
| **Run** | `HandleAction_SafariZoneRun` (R/S `HandleAction_SafriZoneRun`, sic) | SE_FLEE, `B_OUTCOME_RAN`; always works | "Got away safely!" (`HandleEndTurn_RanFromBattle`) |
| (the wild Pokémon) | `HandleAction_WatchesCarefully` / `HandleAction_Run` | nothing changes | "X is watching carefully!" (`sText_PkmnWatchingCarefully`) / "Wild X fled!" |
| (last ball missed) | `BattleScript_ShakeBallThrow` | if Safari and `gNumSafariBalls == 0`: `B_OUTCOME_NO_SAFARI_BALLS` | "{SE_DING_DONG}ANNOUNCER: You're out of SAFARI BALLS! Game over!" (`sText_OutOfSafariBalls`, R/S `BattleText_SafariOver`) |

### 1.4 The two factors
- **Start of battle** (E `battle_main.c` ~3113, R/S `battle_main.c` ~3465):
  - `safariGoNearCounter = 0`;
  - `safariPkblThrowCounter = 0`;
  - `safariCatchFactor = species catchRate * 100 / 1275` (integer: catch rate 45 gives 3, 255 gives 20);
  - `safariEscapeFactor = 3` (R/S calls it `safariFleeRate`), which is **15 %** a turn.
- **Go Near** (tables E `sGoNearCounterToCatchFactor` {4,3,2,1} / `sGoNearCounterToEscapeFactor` {4,4,4,4}; R/S
  `gUnknown_081FA71B` / `gUnknown_081FA71F` in `data/btl_attrs.s`):
  - the first Go Near takes the flee chance from 15 % to 35 %, and the catch factor from 3 to 7;
  - the escape factor caps at 20 (100 %).
- **Pokéblock** (E `sPkblToEscapeFactor`, R/S `gUnknown_081FA70C`; columns curious / enthralled / ignored):

  | throw | curious | enthralled | ignored |
  |---|---|---|---|
  | 1st | -3 | -5 | 0 |
  | 2nd | -2 | -3 | 0 |
  | 3rd and later | -1 | -2 | 0 |

  - The code: `if (escape > 1) { if (escape < t) escape = 1; else escape -= t; }`, after
    `safariPkblThrowCounter = min(counter + 1, 3)`. The table's fifth row {1,1,0} is never reached.
  - **Gen 3's bug** (E's `BUG:` comment, "the pokeblock throw glitch"): when `escape == t` the factor becomes **0**,
    and the Pokémon never flees again until a Go Near (0 is not > 1, so no further block changes it).
  - Example: a first "curious" block at the starting 3 makes the Pokémon stay for good.
  - Both decomps have it (E only fixes it under `BUGFIX`).
- **Pokéblocks never change the catch factor in R/S/E.** FireRed's bait does; Hoenn's blocks don't.
  `safariPkblThrowCounter` is only ever raised. "Watching carefully" changes nothing.
- **The catch** (E `battle_script_commands.c` `Cmd_handleballthrow`, R/S `atkEF_handleballthrow`):
  - the Safari Ball's catch rate is `safariCatchFactor * 1275 / 100` (a u8) instead of the species' rate, times
    `sBallCatchBonuses` 15/10 (1.5);
  - in a Safari battle the wild Pokémon is always at full HP with no status, so the odds are `rate * 1.5 / 3`;
  - above 254 it is a sure catch, which never happens here (the most is 127);
  - otherwise `b = 1048560 / isqrt(isqrt(16711680 / odds))`, with **four** checks of `Random() < b` (16-bit). Each
    passed check is a shake; four is a catch;
  - there is no critical capture;
  - per-ball catch chance by catch factor (computed with Gen 3's integer steps):

  | factor | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8-9 | 10-11 | 12-13 | 14-16 | 17-20 |
  |---|---|---|---|---|---|---|---|---|---|---|---|---|
  | catch % | 2.6 | 4.9 | 8.1 | 10.7 | 12.3 | 16.8 | 19.8 | 23.4 | 28.0 | 33.7 | 41.0 | 50.3 |

  - Examples: Pinsir, Heracross and Wobbuffet (rate 45, factor 3) start at 8.1 %, and reach 19.8 / 28.0 / 33.7 % after
    1-3 Go Nears. Doduo, Natu and Pikachu (190, factor 14) start at 41 %. Oddish (255) is 50.3 % from the start.

### 1.5 Pokéblocks: how the block is chosen and what decides the result
- **Choosing:**
  - `B_ACTION_SAFARI_POKEBLOCK` leads to `BtlController_EmitChooseItem` and then E `SafariHandleChooseItem` (R/S
    `SafariHandleOpenBag`): a fade to black, then `OpenPokeblockCaseInBattle` (E `pokeblock.c`; R/S `sub_810BADC`);
  - that is **the full Pokéblock Case screen**, with the menu USE / CANCEL (`sActionsInBattle`);
  - it returns with `CB2_SetUpReshowBattleScreenAfterMenu2`;
  - an empty Case simply shows nothing; B goes back;
  - the result 0 (cancelled) sends the player back to the action menu with no turn used (E `battle_main.c`,
    `case B_ACTION_SAFARI_POKEBLOCK` in the wait state).
- **The result** (E `PokeblockAction_UseInBattle`, R/S `sub_810C788`):
  - `gain = PokeblockGetGain(GetNature(&gEnemyParty[0]), block)`, the sum over the five flavours of
    `flavour level x gPokeblockFlavorCompatibilityTable[nature][flavour]`;
  - each table entry is +1 when the nature likes the flavour, -1 when it dislikes it, else 0. A nature likes the
    flavour of the stat it raises (Spicy Attack, Dry Sp. Atk, Sweet Speed, Bitter Sp. Def, Sour Defense);
  - `gain == 0` gives **curious**, `> 0` **enthralled**, `< 0` **completely ignored**;
  - the five neutral natures (Hardy, Docile, Serious, Bashful, Quirky) are always curious;
  - the player can't see the wild Pokémon's nature, so choosing a block is a guess, as in Gen 3;
  - the block's colour name goes into the message, and the block is used up (`TryClearPokeblock`, R/S
    `PokeblockClearIfExists`).
- HoennB2 already has the same formula: decomp `src/hoennb2/pokeblock/pokeblock_logic.c` `PokeblockGetGain` and
  `GetFlavorRelationByNature`, in overlay 347.

### 1.6 Ball counting and the end of the game
- Gen 3's balls are a counter, not items: `gNumSafariBalls`, set to 30 by `EnterSafariMode` and to 0 by
  `ExitSafariMode`.
- HoennB2 keeps 30 real Safari Balls in the Bag (the gate's flow), so the count shown is the Bag's.
- The count drops before the throw and shows at once in the Safari box.
- How each way out ends: 1.1. The step limit is checked on the field (`SafariZoneTakeStep`), never during a battle.
- Gen 3's start menu in a Safari game also shows a "SAFARI BALLS / Stock: nn" window and a RETIRE option (E
  `start_menu.c` `ShowSafariBallsWindow`, `StartMenuSafariZoneRetireCallback`). HoennB2 has neither (open point 3.8).

### 1.7 What the screen shows
- **Trainer back sprite** (E `SafariHandleDrawTrainerPic`, R/S `SafariHandleTrainerThrow`):
  - it is the player's own back sprite (Emerald: its own Brendan/May; R/S: theirs), placed at the player's spot;
  - it slides in during the intro (`SpriteCB_TrainerSlideIn`) and **stays for the whole battle**;
  - each Safari Ball is thrown **with the trainer**: `B_ANIM_BALL_THROW_WITH_TRAINER` (E `SafariHandleBallThrowAnim`,
    R/S `SafariHandleBallThrow`) plays the back sprite's throw frames, then the ball's flight.
- **Pokéblock throw** (`General_PokeblockThrow` in `data/battle_anim_scripts.s`):
  - a Pokéblock sprite is tossed from the player's side (SE_M_JUMP_KICK);
  - the target sways (`AnimTask_SwayMon`, SE_M_TAIL_WHIP);
  - no trainer frames.
- Go Near, watching and running have no animation.
- **Safari box:**
  - the art is `graphics/battle_interface/healthbox_safari.png`, used in mockups A and C;
  - two lines: "SAFARI BALLS" and "Left: nn", right-aligned (E `battle_interface.c`
    `UpdateSafariBallsTextOnHealthbox` / `UpdateLeftNoOfBallsTextOnHealthbox`; R/S `battle_interface.c` around 975 /
    1819);
  - E's text uses `{HIGHLIGHT DARK_GRAY}`, R/S's `{HIGHLIGHT RED}`, as the text's background colour code.
- The wild Pokémon's HP box is normal.

### 1.8 Ruby/Sapphire vs Emerald
- **The same everywhere:**
  - the rules and tables (start values, Go Near, Pokéblock rows, flee roll, catch formula, 1.5x);
  - the order and the scripts (`data/battle_scripts_2.s` is line for line the same);
  - the menu and the messages. Only the `CLEAR_TO` positions and the highlight colour differ;
  - the Pokéblock result code.
- **Emerald only:**
  - the Safari Fan Club TV counts;
  - `#ifdef BUGFIX` around the glitch, which is off in the game;
  - Emerald's back sprites;
  - the Safari Zone's two extra areas after the Hall of Fame (map only).
- So one implementation serves all three versions. Only the back sprite differs, and HoennB2 already picks it per
  version and sprite style.

## 2. How Black 2 could host it

### 2.1 What Black 2 has (and Gen 4's leftovers)
| Piece | Where | Use for us |
|---|---|---|
| **Entree Forest's capture** | ov172 `pdc.c` / `pdc_main.c` / `pdc_msg.c` (885 lines), launched by ov012 `scrcmd_entree_forest.c` `EventEntreeForestBattleCall_Callback`; ov330 `event_pdc_return.c` | **The model for the whole scene.** See the breakdown after this table |
| Battle view | ov168 `btlv_effect.c`, `btlv_mcss.c`, `btlv_gauge.c`, `btlv_input.c` | stage, Pokémon, trainer, gauge, effects, bottom-screen input. ov169 `btlv_scd.c` holds the battle's own touch rectangles; Entree Forest doesn't need it |
| Ball-throw effect | `BtlvEffect_StartEffect23A(pos, item, shakes, caught, critical)`, effect 0x23a; the battle's own caller is ov167 `btl_client.c` `BattleClient_ScBallThrow` | the shake count and outcome are arguments, so Gen 3's four checks drive it directly. The battle's messages for 0-3 shakes are std 0x3d-0x40, and "Gotcha!" is 0x41 with jingle 0x518 then BGM 0x47c: all reusable |
| Trainer sprite | effect 0x232 shows the back (`BtlvEffect_SetTrainer` → `btlv_mcss.c` `BtlvMcss_AddTrainer`, slot 8); 0x234 plays its throw (animation 1) and removes it; **0x23e shows it and slides it into place** (Entree Forest) | 0x23e for the intro; `BtlvMcss_SetAnimation(mcss, 8, 1)` before each 0x23a for Gen 3's throw with the trainer |
| Gen 4 leftovers | AI flag 12 `res/trainers/ai/safari.s`: Gen 4's Safari routine, broken for Gen 5's commands (`Dummy3E` reads no argument; commands 62/63 are no-ops in ov170 `tr_ai.c`), and never given to a wild Pokémon (ov167 `btl_main.c` `GetClientAIFlags`). `SEQ_BGM_PALPARK` and ov181's "Pal Park" are Poké Transfer, not a battle mode. `res/items/safari_ball` still has Gen 4's Great Marsh text (HoennB2 overrides it). There is no Safari battle type, style, action, bait/rock or ball-count code, and no Safari Ball case in `GetBallCaptureMod` | nothing to reuse except the idea; Entree Forest is the real precedent |
| Battle engine | ov167 `btl_client.c`, `btl_server_flow*.c`, `btl_main.c` | only for path A (2.4) |

Entree Forest's capture, in detail:
- the field closes;
- `GSYS_QueueProcAsEvent` runs `PDC_PROC_FUNCTIONS`. The proc loads ov168 and a 0xC0000 child heap;
- `PdcMain_Create` builds the view: `BtlvEffect_Create` / `Init`, `BtlvInput_CreateSimple`;
- `PdcMain_ProcIntro`:
  - `BtlvEffect_AddPokemon(pkm, 1)`;
  - effect 0x231 (the Pokémon appears);
  - the gauge from a `PartyPkm` (`BtlvEffect_AddGaugeByPkm`);
  - effect 0x23e (the player's trainer, which stays);
- `PdcMain_ProcAsk`: its own buttons (`BtlvInput_SetScreen(…, 7)` + `BtlvInput_CheckInput` with its own
  `sButtonSet` / `sKeyStops`);
- `PdcMain_ProcBag`: the battle Bag, then `BtlvEffect_StartEffect23A(1, item, 4, 1, 0)`, the catch jingle;
- then ov330 `EventPdcReturn_Main` does the rest:
  - Pokédex registration;
  - the Pokédex registration screen (ov297 `ZUKAN_TOROKU_PROC_FUNCTIONS`);
  - the nickname (ov280);
  - party or Box;
  - met data;
  - and for a Pokémon only seen, `PDC_RESULT_SEEN` registers "seen".

### 2.2 Two ways to build it
- **Path A: inside Black 2's battle engine.**
  - Give the player's client a one-Pokémon stand-in party, and hide it.
  - Skip its send-out, entry abilities and copy-back.
  - Remap the command buttons, encode Ball / Pokéblock / Go Near as item actions with reserved ids, and turn the wild
    Pokémon's move into a skip.
  - Replace `CheckBallCapture`.
  - The engine survey found about **ten same-size hooks** across ov167/ov168/ov169 (2.4).
- **Path B (recommended): our own scene, the way Entree Forest is built.**
  - No battle engine at all.
  - **One** same-size call swap in a game file (ov012) chooses it.
  - The rest is our own code: resident, plus one new overlay at the app address.

| | Path A (engine) | Path B (own scene) |
|---|---|---|
| Changes in game files (same-size) | ~10, in ov167/168/169, several on every battle's path | 1 in ov012 (+1 in ov168 for the button labels) |
| Risk to normal battles | every hook runs in every battle (guarded by the Safari flag) | none: the engine never starts in a Safari game |
| The player's party | stand-in party; copy-back, level-up check and Pokérus must be steered round it | untouched by design |
| Entry abilities, weather, AI, held items, Shadow Tag | each needs suppressing (Intimidate, Trace, Frisk, Imposter, Arena Trap…) | don't exist |
| Gen 3's order and odds | forced through the engine's action order and its 3-check capture | written as Gen 3 has them |
| What we must add | little UI; a lot of steering | intro sequence, menu, messages, throw, flee, end, the Safari box; all modelled on `pdc_main.c` |
| Anti-piracy (ov337) | the battle event's DSProt states 5-7 run as now | our event doesn't run them (as Entree Forest's doesn't); ov337 untouched |
| Gen 3 match | approximate | close: Gen 3 also uses a separate Safari controller |

### 2.3 Path B in detail

**The switch: where a Safari battle is chosen.**
- ov012 `event_battle.c` `EventWildBattleCall_Callback`, case 0, creates the battle with
  `GameEvent_Create(gsys, NULL, EventBattleCall_Callback, sizeof(EventBattleCallWork))`.
- Swap that one call for a resident `HoennB2_Safari_CreateBattleEvent`, with the same arguments: a `bl` target change,
  as `safari.c`'s existing hooks are done.
- Outside a Safari game it calls `GameEvent_Create` unchanged.
- In a Safari game (safari.c's `sInSafari` and state 3) it creates our event with a work that starts with the same
  fields as `EventBattleCallWork`. The typedef moves to a header under `HOENNB2`, a header-only change.
- The lines after it still run unchanged into our work:
  - `EventBattleCall_Setup`;
  - `EventBattleCall_DecideEnvWild`, which fills in the encounter effect and **the wild-battle BGM**: HoennB2's
    converted Hoenn wild theme when Hoenn music is on.
- So every wild-battle path reaches it: random grass and water, Sweet Scent, fishing (`HoennB2_FeebasSetup`), and the
  DexNav's battles (dexnav.c `CreateBattle` calls `EventWildBattleCall_CreateCore`).
- The DexNav's bonuses are already applied to the wild Pokémon (`ApplyBonuses`) before this point.

**The event (resident, about 1 KB).** It follows `EventBattleCall_Callback`'s states without the DSProt ones:
1. `EventBattleBGMPlay_Create` with the setup's BGM.
2. `EncEff_StartEvent` with the encounter effect.
3. `CreateFieldCloseEvent`.
4. Load our overlay and queue the scene proc. It takes `setup->party[1]` slot 0 as the wild Pokémon, and the
   `BtlFieldStatus` for the stage and time of day.
5. On a catch, unload it, load ov330 and queue `EVENT_PDC_RETURN_PROC_FUNCTIONS` (Pokédex, nickname, party/Box). On a
   run or a flee, register "seen" (`PDC_RESULT_SEEN`).
6. `GameData_SetLastBtlResult`:
   - `BTL_RESULT_CAPTURE` for a catch;
   - `BTL_RESULT_FLEE` for a run or no balls left;
   - `BTL_RESULT_FLEE_FOE` when the wild Pokémon fled.

   `EventWildBattleCall_Callback` state 1 and dexnav.c's `DexNavBattle_Callback` read it.
7. `EventBGMFadePop_Create`, `EventFieldOpen_CreateHeadless`, then release the setup.

**The scene (new overlay, e.g. 350, at the app address like 346/347).**
- It is our own code, so it has no size constraint. It loads at 0x021998C0, where ov167 and ov172 go, and must end
  before ov168 (0x021DDA60), which gives about 272 KB.
- It loads ov168 and a child heap as `Pdc_ProcInit` does.
- It unloads before ov330 (0x0219CE80) loads, as Entree Forest unloads ov172.

The scene's state machine follows Gen 3's order (1.2):
1. **Intro:**
   - `BtlvEffect_AddPokemon(wild, 1)` and effect 0x231 (the wild Pokémon appears). The shiny sparkle comes
     with it: `btlv_mcss.c` flags a shiny `PartyPkm`, BTLV_MCSS_FLAG_RARE, and 0x231's script checks the flag of each
     enemy slot (effect VM variables 21/23/25/27); seen in the second run;
   - "A wild X appeared!" (Black 2's own line, std 1);
   - `BtlvEffect_AddGaugeByPkm`;
   - effect 0x23e (the trainer, which stays);
   - the Safari box.
   - No "Go!".
2. **Turn:**
   - roll the flee first, from the escape factor as it stands (Gen 3's timing);
   - then the player's action;
   - then, unless the battle has ended, "X is watching carefully!" or "The wild X fled!" (Black 2's line, SE 0x56a as
     the engine uses).
3. **Ball:**
   - check party + Box room first. If both are full, print Black 2's "Box is full" refusal and go back to the menu;
   - `BagSave_SubItem(ITEM_SAFARI_BALL, 1)`;
   - Black 2's own "used" line for the ball (std 0x21, which `UseBagItem` prints);
   - `BtlvMcss_SetAnimation(mcss, 8, 1)` (the throw);
   - Gen 3's four checks (1.4), then `BtlvEffect_StartEffect23A(1, ITEM_SAFARI_BALL, shakes, caught, 0)` and
     Black 2's shake or "Gotcha!" lines;
   - if 0 balls are left after a miss: the announcer line, and the scene ends.
4. **Go Near / Pokéblock / Run:** Gen 3's tables and lines.
5. **The Pokéblock throw:**
   - the trainer's throw animation;
   - Gen 3's block icon (`graphics/pokeblock/pokeblock.png` in the block's colour palette) as a 2D sprite arcing to
     the wild Pokémon;
   - the wild Pokémon sways a little (an MCSS position wobble).

   Black 2 has no Pokéblock effect. A new effect-VM script (archive 66, data only, next id 0x2a4) is the alternative.

**Keeping the party out.** There is nothing to do: the scene never reads the party, except the room check and ov330's
party/Box choice. No stand-in party is needed, and no Exp., Pickup, Pokérus spread or level-up check happens. Gen 3's
Safari battle has none of these either.

**Bottom screen: four buttons.**
- The labels FIGHT / BAG / POKéMON / RUN are drawn into the command screen's BG graphics (archive 11, BG4 maps 0x169…
  from `BtlvInput_ChooseButtonMap`). They are not text, so relabelling that screen (mockup B) needs new art.
- **Recommended: the move screen** (`BtlvInput_SetScreen(input, 2, …)`), which is a 2x2 grid like Gen 3's
  (mockup A):
  - Its four tiles print text (`BtlvInput_DrawMoveTiles` centres names at x 64/192, y 42/90) and take their colours
    from palette rows 9-12 (archive 11 files 464-480).
  - We swap that call in `BtlvInput_SetScreen` case 2 for a resident function, a same-size change in ov168. In the
    Safari scene it prints Ball / Pokéblock / Go Near / Run with four type palettes and enables the four tiles;
    everywhere else it calls the original.
  - `BtlvInput` is private, so its fields go to a header (header-only).
  - Touch: `BtlvInput_CheckInput` with our own copy of the move rectangles: {0x20,0x50,0,0x80}, {0x20,0x50,0x80,0xff},
    {0x50,0x80,0,0x80}, {0x50,0x80,0x80,0xff}, the same as ov169's `data_ov169_0689dcf8`.
  - Key stops form a 2x2 grid with no cancel. **B does nothing**, as in Gen 3.
- The move screen's Cancel tile and the six party balls are not wanted:
  - blank the Cancel tile with its neighbour's art (`GFL_BGSysFillScrArea`), or simply leave it disabled;
  - don't create the party balls;
  - the notch where they were then holds the ball count (Gen 3's Safari Ball icon and "×30").

**Top screen.**
- Black 2's message window and the wild gauge, as in any battle.
- Where the player's gauge would be, **Gen 3's Safari box**: `healthbox_safari.png` as an OBJ (16 colours, about
  104x40), with "SAFARI BALLS" / "Left: nn" printed in Black 2's small font. This is mockups A and C.
- The other option is editing Black 2's gauge art (0x1b6). It has "Lv" and the HP frame baked in.

**Messages (new text, all versions).**
- Gen 3's lines in Black 2's casing:
  - "{player} threw a Pokéblock at the {wild}!"
  - "{wild} is curious about the {block}!"
  - "{wild} is enthralled by the {block}!"
  - "{wild} completely ignored the {block}!"
  - "{player} crept closer to {wild}!"
  - "{player} can't get any closer!"
  - "{wild} is watching carefully!"
  - "Announcer: You're out of Safari Balls! Game over!"
  - "What will {player} do?"
- The Pokéblock colour names already exist in the Contest text.
- Black 2's own lines are kept where Black 2 has one (open point 3.6): "A wild X appeared!", the "used" line,
  the four shake lines, "Gotcha!", "Got away safely!" (Gen 3's too), "The wild X fled!".
- New lines go through `src/text` overrides, as the Exp. Share's and the Bag's Safari lines do, with ids checked by
  `b2tools/patches/scripts.py check_safari`.

**The game's end.** safari.c's field check stays as it is.
- **Last ball missed** (Gen 3's `NO_SAFARI_BALLS`): the scene has already shown the announcer. The field check must
  not print the attendant's line again, so it needs a new global script that only warps (Gen 3's
  `OutOfBallsMidBattle`), chosen by a flag the event sets.
- **Last ball caught:** today's script 10384 ("You've run out of Safari Balls.") is Gen 3's `OutOfBalls`, unchanged.
- **500 steps, Fly, Teleport, whiteout:** unchanged.

**What stays from today's hooks.**
- The battle Bag's "no Safari Ball outside the Safari Zone" check (`HoennB2_Safari_BagCheckUse`).
- The 15 % flee (`HoennB2_Safari_AIChosenMove`) and the sure Run (`HoennB2_Safari_CheckEscapeBlocked` /
  `HoennB2_Safari_CheckSureEscape`) no longer matter, because no engine battle starts in a Safari game. They stay as
  the fallback for open point 3.3.

**Layout safety (rules: notes/POKEBW2_UPGRADE.md 8.4 and 9).**

The pattern is the one safari.c's Run hook already uses. In ov167 `btl_client.c` `BattleClient_ActionSelectEscape`, an
`#if HOENNB2` block calls `HoennB2_Safari_CheckEscapeBlocked` in place of `CheckEscapeBlocked`:
- the same arguments, so the same size (only the `bl` target changes), with the original call in `#else`;
- the original function is made reachable with `HOENNB2_STATIC` (static when `HOENNB2` is 0);
- the resident function calls it unchanged outside the Safari Zone.


| Change | Kind |
|---|---|
| ov012 `EventWildBattleCall_Callback` case 0: `GameEvent_Create` → `HoennB2_Safari_CreateBattleEvent` | same-size call swap, original in `#else` |
| ov168 `BtlvInput_SetScreen` case 2: `BtlvInput_DrawMoveTiles` → resident wrapper | same-size call swap |
| `EventBattleCallWork`, `BtlvInput` typedefs to headers | header only, no code |
| resident: the event, the two wrappers, the flee/catch maths | src/hoennb2/resident/, about 1.5 KB more. ov344 is 34,144 B today, including its 16 KB pool; every byte is permanent RAM and raises the arena start |
| new overlay 350 (scene, Safari box OBJ, block sprite) | `tools/hoennb2/link_overlays.py` `APP_OVERLAYS` + `APP_ADDRESS_OVERLAYS`; costs the arena nothing. About 8-12 KB |
| art (Gen 3 Safari box, Pokéblock icon, Safari Ball icon) | archive 271 (Pokéstar's, as the Contests' art) or the overlay's own data |
| text | src/text overrides |

- There are no ITCM changes.
- `decomp_build.py vanilla` (`HOENNB2 0`) must still give the dump, and `changed` should list only the two calls and
  the resident section.
- If the Pokéblock choice uses the real Case (3.1 a), it gets a "throw" mode in ov347 `case_app.c`: our own overlay,
  free layout.

### 2.4 Path A in detail (kept for the record; not recommended)
From the engine survey of `btl_main.c`, `btl_client.c`, `btl_server_flow*.c` and `btlv_scu.c`.

Each item is a same-size call swap:
1. `BtlMain_LoadSetupParties`' `SetClientSrcParty(…, 0, …)`: a stand-in party.
2. `BtlMain_StorePartiesToSetup`'s `PokeParty_Copy(party, setup->party[0])`: skipped, so ov166's level-up check and
   party copy see the real party.
3. `btl_server_flow.c` `BtlServerFlow_StartBattle`'s `ServerControl_AfterSwitchIn`: skipped, so no entry abilities.
4. `btlv_scu.c` `BtlvScu_EncountWildSingle`: cases 6-9 skipped (no "Go!", no player gauge).
5. `btl_client.c` `BattleClient_ActionSelectRoot`'s `BtlvCore_WaitCommandSelect`: the buttons remapped.
6. `ActionSelectItem`'s Bag calls and `selItemWork_Reserve`: no Bag opens, and a reserved id never reaches the Bag.
7. `BattleClient_SetActionPromptMsg`: the player-name prompt (std 0x46).
8. The AI's `BattleAction_SetFightParam`: becomes `BATTLE_ACTION_SKIP`.
9. `ActionOrder_Proc`'s `UseBagItem` (reserved ids) and `ServerDisplay_MustRecharge` (the watch line).
10. `btl_server_flow_sub.c` `ThrowBall`'s `CheckBallCapture`: Gen 3's formula.

The stand-in also needs:
- no trapping ability, or it blocks the wild Pokémon's flight;
- protection from end-of-turn weather, since a stand-in knocked out counts as a loss.

This is workable, but it is ten hooks on every battle's path, against path B's one.

## 3. Open points for the user

### 3.1 The Pokéblock button
We have Pokéblocks, the Case and the Blender (section 0).

Options:
- **(a) Gen 3's way: the real Pokéblock Case, full screen.** Ending the scene, running the Case and rebuilding the
  scene works, because they share the app address.
  - The Case gets a battle mode: list + USE/CANCEL, returning a slot, as Gen 3's `sActionsInBattle`.
  - The scene keeps its factors in the event's work and comes back without the intro.
  - Each throw costs about 1-2 s of fades, as in Gen 3, which also fades to the Case.
- **(b) A list inside the battle screen** (mockup C): four blocks a page on the move tiles, with colour, level and
  Gen 3's block icon. Cancel goes back. It is faster, but it is not Gen 3's look.
- **(c) Hide the button** (three buttons). This is not faithful.
- **(d) A fixed set of blocks** handed out at the gate. Gen 3 has no such thing.
- **(e) Berry-based blocks.** These are not needed, since real ones exist.

**Recommendation: (a).** It is faithful and reuses the existing Case with a small mode switch. Use (b) as the fallback
if rebuilding the scene looks wrong in the emulator.

### 3.2 DexNav battles in the Safari Zone
Options:
- **(a) They become Safari battles too.** The bonuses are kept, since they are rolled before the battle: hidden
  ability, egg move, perfect IVs, shiny tries.
- **(b) DexNav battles stay normal battles.** The player's own Pokémon would then appear in some Safari battles.
- **(c) The DexNav is switched off inside.**

**Recommendation: (a).** It matches 2026-11-10's "its battles follow the same rules", and it comes for free (the hook
is shared). One consequence for the notes: you can't knock a Pokémon out in a Safari battle, so search level and the
chain grow only by **catching**, and a run or flee resets the chain, as the DexNav rules already say.

### 3.3 Double battles and hordes
**They can't happen.**
- Black 2 makes wild doubles only in dark grass, 40 % (ov036 `enc_pokeset.c`), or with a walking partner
  (`GameData_CheckPairFlag`).
- Every Hoenn table has dark grass rate 0 (`converter/gen_encounters.py`), no Safari partner exists, and the DexNav
  forces singles.
- Hordes are Gen 6; Black 2 has none.

**Recommendation:** a guard. If a Safari setup ever has two wild Pokémon, or a partner, start a normal battle under
today's rules (the hooks in 2.3 stay).

### 3.4 Gen 3's Pokéblock bug
- **(a) Keep it.** All three versions have it: a block that brings the escape factor exactly to 0 makes the Pokémon
  never flee until a Go Near.
- **(b) Fix it** (pokeemerald's `BUGFIX`: `<=`).

**Recommendation: (a)**, faithful. Mention it in the notes if players ask.

### 3.5 Catch maths
- **(a) Gen 3's formula:** four checks, ×1.5, no critical capture (1.4's table).
- **(b) Black 2's formula** with the Safari factor as the rate.

**Recommendation: (a)**, since the decision says Gen 3's odds. This also fixes today's ×1 Safari Ball (section 0) for
the Safari Zone.

### 3.6 Wording
- **(a) Black 2's lines where Black 2 has one** ("A wild X appeared!", "The wild X fled!", "Oh, no! The Pokémon broke
  free!" and the other shake lines), and Gen 3's lines in Black 2's casing for the rest.
- **(b) Gen 3's exact lines throughout** ("Wild X appeared!", "Wild X fled!", "Shoot! It was so close, too!").

**Recommendation: (a)**, like every other battle in HoennB2.

### 3.7 Menu look and ball count
- **Menu:** **(a) the move screen** (mockup A) or **(b) the command screen relabelled** (mockup B; needs new BG art for
  four labels).
- **Ball count:** Gen 3's Safari box on top, the bottom-screen notch, or both.

**Recommendation:** mockup A, with the count in both places. The box is Gen 3's; the notch is where the player looks
on a touch screen.

### 3.8 Extras found (not part of the decision; each a yes/no)
- **Gen 3's start-menu Safari window** ("SAFARI BALLS / Stock: nn" and the steps) **and RETIRE** (end the game
  early). HoennB2 has neither today. The camper at the door is the only early exit.
- **Pokéblock Feeders** (Gen 3's Safari Zone feeders: a block put in one draws Pokémon whose nature likes its flavour
  for 100 steps). notes/CONTESTS.md lists them as not built.
- **Today's ×1 Safari Ball outside a Safari game.** It only matters for leftover balls, which the game takes away, so
  no fix is needed.

**Recommendation:** no to all three for this update. The start-menu window is the most visible of them, so maybe
later.

## 4. Work plan

### 4.1 Pieces, in order
Code offline first, then one combined test ROM (notes on the lead's rules: one full build, all tests on it).
1. **Decomp, game files:** the two same-size call swaps and the header-only typedef moves. Check with
   `decomp_build.py` layout check, `vanilla`, and `changed`.
2. **Resident:**
   - `HoennB2_Safari_CreateBattleEvent`;
   - the event (2.3);
   - the button-label wrapper;
   - a `HoennB2_Safari_*` result flag for the field check;
   - the warp-only out-of-balls global script.
3. **Overlay 350, the scene:**
   - a copy of `pdc_main.c`'s skeleton: intro, trainer stays, gauge, message window;
   - the four buttons and the ball count;
   - Ball (Gen 3 catch, effect 0x23a), Go Near, Run;
   - the watch/flee turn;
   - the end and the result;
   - then the Safari box OBJ;
   - then the Pokéblock (3.1: the Case's battle mode, or the in-scene list) and its throw sprite.
4. **Data and text:**
   - the new lines (src/text overrides);
   - the art (Gen 3 Safari box, block and ball icons; `b2tools` converter + `contest_data.py`-style archive member);
   - `scripts.py check_safari` for the new ids;
   - a host-side checker, `safari_check.py`. It runs the scene's maths, compiled for the Mac, against a Python port of
     pokeemerald's: every factor, every Go Near/Pokéblock sequence, and the shake counts for fixed random values.
5. **Docs on publish:** gen_docs pages, READMEs and the Hackdex text, plus the release-notes line "Safari battles as in
   Gen 3". Fix STORY_HANDOFFS' 1.5x line.

### 4.2 Test plan
Only new and changed things are tested, plus the checkers and SHA-1 comparisons. Emerald runs on the combined ROM;
S/R run on sr-next + patches. RAM is written only for test setups.
- **Safari battle, all three versions, both sprite styles, boy and girl** (four back sprites per version):
  - the intro: the trainer stays, no own Pokémon, no "Go!", the Safari box, the wild BGM;
  - each action's lines;
  - Go Near ×5 ("can't get any closer" still raises the flee chance);
  - Pokéblocks:
    - one of each result: set the wild nature in RAM (liked / disliked / neutral);
    - the glitch case (first "curious" at 3, then no flee over 30 turns);
    - Cancel uses no turn;
    - an empty Case;
  - flee rate over about 100 turns (≈15 %; ≈35 % after one Go Near);
  - a catch:
    - Pokédex page, nickname, party;
    - a full party (to the Box, and the message);
    - party and Box full: the refusal;
  - the last ball missed: the announcer, then straight to the gate with no second line;
  - the last ball caught: the field line;
  - Run;
  - a shiny (RAM): the sparkle;
  - fishing in the zone;
  - Emerald's two extra areas.
- **DexNav in the zone:** the search, the battle as a Safari battle, the chain grows on a catch and resets on a run.
- **Not changed, to check once:**
  - a wild battle outside the zone (normal), and the Bag refusing Safari Balls outside;
  - the camper exit, Time's up, Fly, Teleport, whiteout;
  - save and Continue in the zone;
  - an old v20.1 / v3.1 save inside the zone.
- **One real 500-step run** with the step limit on. The test-switch rule applies: the build's real rules, no shortcuts.
- **Hardware-side checks:**
  - the bad-read watcher (`work/agents/battle_crash/tests/watcher.py`) over intro → every action → catch → ov330 →
    field, and over the Case round trip if 3.1 (a);
  - melonDS cold boot plus one Safari battle, muted, with the GDB stub's data-abort watch;
  - a DS-mode run if the setup allows. The scene's heap (Entree Forest's 0xC0000) must fit in DS mode with the
    resident section's 34 KB.

### 4.3 Risks
- **Hardware only:**
  - *Bad reads.* New code reads the battle view's private structs through header offsets. A wrong offset reads garbage
    that DeSmuME forgives and hardware or melonDS abort on. Hence the watcher run, and the typedefs moved to headers
    rather than hard-coded offsets.
  - *Memory.* DS mode has no DSi extra RAM. The 0xC0000 child heap plus the Case round trip must fit. Entree Forest
    proves the heap, but not with our resident growth.
  - *Anti-piracy.* Our event skips `EventBattleCall_Callback`'s DSProt states (ov337), as Entree Forest's does. ov337
    itself, which the game checksums, stays untouched. `b2tools/patches/antipiracy.py`'s "detected → OK" branches are
    unaffected. So there is no new exposure, but the loaders' header-CRC rule still means no help from flashcarts:
    test on melonDS.
  - *Overlay addresses.* Overlay 350 must end before ov168 (0x021DDA60) and must be unloaded before ov330 loads at
    0x0219CE80. Add a link-map check, like the DexNav's slot check.
- **The trainer intro:** effect 0x23e's camera and slide are Entree Forest's. If they look off, use 0x232 (the battle
  intro's) and stop before 0x234 (the throw that removes the trainer). The fallback is the current frame:
  `screenshots/safari_battle/mockups` top screens are frame 36 of a real battle intro.
- **Following Pokémon:** check what the normal battle event does for the follower across the field close and open. Our
  event must leave the follower as a normal battle does.
- **ov330's records:** `EventPdcReturn_Main` adds records 7 and 0x54 and a Join Avenue activity, as for an Entree
  Forest catch. This is harmless in Hoenn, but if a records screen shows "Entree Forest" counts, copy the needed part
  into overlay 350 instead.
- **Text:** the message bank's free lines and the Black 2 std ids we reuse. Checked by scripts.py.
- **Scope creep:** a Pokéblock throw effect script (archive 66) is optional. Start with the 2D block sprite.
