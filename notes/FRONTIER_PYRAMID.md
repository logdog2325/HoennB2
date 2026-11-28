# Battle Pyramid (frontier_pyramid, Emerald only)

Status 2026-10-12: the core works in game (tested on an Emerald build, muted). Brandon, Rest/Continue and a real
battle loss were not tested (the lead scoped the work down). Claims and code space: notes/FRONTIER.md section 6.

## How it is built
- Rooms: lobby (zone 347) and top (zone 420) are built rooms (data/interior_layouts/BattleFrontier_BattlePyramid{Lobby,Top}.json,
  style `_styles_frontier_pyramid.json`: Relic Castle textures of map set 291). The writer is
  work/agents/frontier_pyramid/tools/rooms.py (also data/interiors/emerald/347, 388, 420.json).
- Floor (zone 388): no room. b2tools/pyramid_models.py makes a 32x32 base model, Emerald's 16 square wall models and the exit
  panel; the frontier_pyramid patch installs them as an RD chunk (matrix 1x1, area 291). At load the engine
  (b2tools/patches/frontier_pyramid.c) rewrites the floor's collision and places the 16 squares as props, from Emerald's
  algorithm (templates, layout offsets, entrance/exit, object placement), seeded by the save's randoms.
- Darkness: Black 2's Flash circle (zone_effects' `h_flash_scale`, script command 0x1C9) at Emerald's radius: 32 px on
  arrival, +4 per battle won, up to 120. Tested: the circle shows on arrival and grows after battles (light 32 -> 36).
- Trainers: the floor's people 1-8 get places, sprites and scripts at zone init; sight is checked each step
  (EventTrainerEye_CalcLineOfSight); battles use trainer slot 532 filled with Emerald's Frontier trainer and party
  (frontier_pike's data file). After a win, talking to the trainer gives Emerald's hint.
- Wild Pokemon: Emerald's per-floor tables, rate and level rules (Lv. 50: table level -5..+5).
- Lv. 50 takes any level since 2026-11-27 (user): a Pokemon above 50 battles at 50 (PY_LoadParty), its HP scaled to
  the Lv. 50 maximum and back (emerald_mech's EM_PartyCopyBack); the real party is never lowered (notes/FRONTIER.md 2.4).
- Items: Emerald's pickup tables; found items go into the Battle Bag.
- Battle Bag: while in the Pyramid, the game's bag pointer (gd+0x190) points at a heap bag built from the Pyramid's
  own store (10 items x 2 level modes in save block 0x3e). The player's own bag (save block 0x19) is never touched; the
  pointer is put back when the challenge ends. Save block 0x3e grows 16 -> 112 B inside its 256-byte slot.
- Start menu Save on a floor or the top = Emerald's Rest / Retire menu.
- Code: engine ~11.8 KB + 2.8 KB RAM loaded into heap 4 on demand; 4 B ITCM; hooks in ov012 / ov036 dead code.
  Script command 530 `EmPyr var, op, a`; its permission byte is 7 so map scripts may run it (with Black 2's 1 the
  floor's zone init stopped the script VM: a black screen).

## Tested (screenshots/frontier_pyramid/)
Lobby menus and the 3 picks (01-02); floor 1 dark arrival (03); a trainer spots the player, battle, Hyper Potion from
the Battle Bag used in battle (04-09); hint after the battle (10); an item ball into the Battle Bag (11-12); the exit
panel to floor 2 with the quiet save (13); a wild battle (Minun Lv. 40) and the light growing after it (14-15); the
Rest/Retire menu, Retire -> lobby, the Battle Bag cleared and the player's own Bag (with a Potion put there for the
test) back (16-19). Retire runs the same script path as a battle loss (L_PYF_Lost).

## Left to do
- Test Rest -> Continue -> resume on the rested tile; a real battle loss; floors 3-7; the top and Brandon (slot 533,
  Emerald's streaks 21/70/35); Open Level.
- The battle's "X defeated Y" line shows "Player" instead of the player's name (seen once; not looked into).
- (Done 2026-10-18) The field Bag opened on the Items pocket, empty in the Battle Bag (its items are Medicine / Berries).
  Now the Battle Bag has its own position (pokeemerald's Pyramid Bag keeps its own): the player's Bag cursor (GameData +
  0x18C: scroll[6], index[6], pocket at 0x18) is put aside at bag_swap and back at bag_unswap; the Battle Bag starts on its
  first pocket with items, and when its pocket is empty the Bag opens on the first one with items: frontier_pyramid.c
  bag_pocket, run when the field Bag opens (ov012's launcher func_ov012_0215bd48: its func_02034ad0 / func_020088a4 calls
  -> frontier_pyramid_stub.c PY_I_BagNew / PY_I_BagPocket -> engine entry PY_BagOpen) and on every field frame of a floor.
  Tested in DeSmuME (screenshots/emerald_fidelity/py_*): floor 1 opens on Medicine (Hyper Potion, Ether); the player's
  own pocket (Berries, set before the challenge) is back in the lobby.
- (Done 2026-10-18) The lobby's "{0100:0} got the Bag back." (the lost and didn't-save lines) showed no name: the
  library's lines read word buffer 0, which Sub_PYL_Lost / Sub_PYL_Quit never set. Both now end with WordSetPlayerName 0
  (0694_room_BattleFrontier_BattlePyramidLobby.s), as Sub_PYL_Won already did.
- Self-test 2026-10-18 (work/agents/emerald_fidelity/tests/pyramid_floors.py, log/pyramid_floors*.txt): streak 14 (floors
  15-21), floors 1-7: each layout as pyr.py recomputes it, exits to the next floor, an item ball, trainers that see the
  player, wild battles; the top, Brandon (Regirock / Registeel / Regice, silver) and the lost path back to the lobby.
- Area 291 is shared with zones 526-530 (not checked whether any is a Hoenn zone; check before changing its textures).
- The lead's world needs a rebuild (with the claim, world.py opens zone 17's door 3 to the lobby) and
  rebuild_interiors must build the two rooms. Add `frontier_pyramid` after `rods` in the Emerald build lists.

## Testing
work/agents/frontier_pyramid/tools: build.sh (env HOENN_TEST_WARP=347,7,13 puts a test door at Littleroot (183,366));
boot.py, drive.py (Q state, F floor map, Ox,z / In walking on the floor), pyr.py (reads the challenge from RAM and
recomputes the floor). The test party switch was removed; a test now needs three Pokemon in the party.

## Bad reads found 2026-11-27 (ARM9 watcher, Emerald v4.1 candidate; all three also on v4.0: pre-existing) - fixed
**Causes and fixes (main, the same day; to be re-tested on candidate 2 with the watcher):**
- Black 2 keeps every field message window in ONE pointer (ov036 scrcmd_msg.c getMapDisplayInfoPtr) with a sub-event
  flag per kind. A balloon (ActorMsg) opened while a system window (SystemMsg) is still registered overwrites the
  pointer; MsgWinCloseAll then deletes the balloon as a system window, clears the pointer and runs the balloon's close
  on NULL (DeleteTalkWin(NULL), then WaitTalkWinClose(NULL) until MI_CpuFill8(NULL, 0, ...) zeroes the start of ITCM,
  which is mapped at 0: mainRenderer at 0x01ff8020 is wiped, hence the REST spin). Fixed by closing the system window
  first: h_closemessage before fr_rest_and_quit (0776 L_PYF_Rest, 0840 L_PYT_Rest) and after the symbol's SystemMsg +
  LastKeyWait, before Brandon's next balloon (0840, silver and gold). An audit of every Frontier / tent / Trainer Hill /
  Battle Tower source (a second kind of window opened over another, script_check's window model) found exactly these
  four, and none after the fix.
  The whole tree (every script file, every branch: window_close 2026-11-27, notes/TESTING.md) has no other Hoenn case;
  script_check's msg rule now reports the pattern, and the build's run checks this floor's file too.
  Re-tested on Emerald v4.1 candidate 2 (main 84eb5f36) under the ARM9 watcher, 2026-11-28: floor REST -> Continue,
  top REST -> Continue, Brandon silver and gold, a lost wild battle on a floor: all PASS, 0 ARM9 bad reads
  (notes/FRONTIER.md 2.4; screenshots/discord_2026-11-28/).
- A scripted wild battle (CallWildBattle) runs Black 2's battle event with unk14 and without unk18: lost, it returns
  with the field closed (Black 2's scripts then black out: CallWildLose); the floor's CallWildBattleEnd then built the
  map entrance on the closed field. frontier_pike.c PK_WildBattleCallSetup (ov012 0x02168504) sets unk18 in a Pike or
  Pyramid challenge, as their trainer battles have it (CallTrainerBattle ..., 1): the field opens again, then the
  script's own lost path (the lobby) runs, as Emerald's WarpToLobbyLost. The Pike's wild room had the same path.

Findings as recorded:
Found by work/agents/gc_research/tools (fr_lv50.py under w_log.py, the hits logged with PC/LR as they happen:
out/v41/*_hits.txt; proof sheets screenshots/discord_2026-11-27/). DeSmuME masks the addresses and goes on (or spins);
real hardware data-aborts, as the Palace's NULL heap name did (main 1bc1cec8). Not fixed here (testing only).
- **REST on a floor hangs after "Saving…"** (v4.0 identical): ActorMsgWin_CloseAsync (ov036) ->
  MsgBGPrinter_DeleteTalkWin on a NULL talk window -> GFL_BitmapFree reads 0x0 (pc 0x02046ee6), MsgBGPrinter_Free ->
  GFL_StrBufFree writes 0x4 (pc 0x02048568), then ITCM mainRenderer (pc 0x01ff8020-0x01ff830c, from
  NNS_G2dEndRendering, lr 0x020623f1) spins reading 0x0 / 0x60 (~5 x 10^8 reads in 2 minutes): no save-and-reset.
  Likely cause: PYF_Menu asks with SystemMsg + YesNoWin and, without closing that window, fr_rest_and_quit opens an
  ActorMsg balloon on PY_PLAYER for "Saving…" and ends with MsgWinCloseAll (the Pike's REST uses the attendant's talk
  window and works). Probable fix: h_closemessage before fr_rest_and_quit (0776 floor, 0840 top), then re-test.
- **The top, Brandon** (v4.1 and v4.0 alike; v4.0 also reads 0x0 at 0x0203a2ec x3, the NULL heap name that 1bc1cec8
  fixed: gone on v4.1): ScriptNative_ActorMsgWinWaitClosed polls a NULL
  window (reads 0x1 / 0x8 at 0x021887f8 / 0x021887fa, ~50,000 times), MsgBGPrinter_DeleteSysFrameWindow /
  ClearSysWindowFrame on NULL (0x02048214, 0x020484ec), DeleteTalkWin(NULL) (0x021887d8), GFL_BGSysLoadScr reads 0x0
  (0x02044ff4). The game goes on in DeSmuME (Brandon beaten, symbol given). Same window-mixing class.
- **A lost wild battle on a floor** (v4.0 identical): 6 reads of 0x4 (PokeParty_GetPkmCount on a NULL party, pc
  0x0201fdf8, and pc 0x0219c4c0 / 0x0219c51e, lr 0x021aecb9 / 0x021aece9 / 0x0219d4ef in the overlay loaded then).
  The lobby then has the party back with its true levels.
