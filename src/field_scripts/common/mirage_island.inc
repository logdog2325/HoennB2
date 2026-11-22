// Mirage Island's check (Sapphire / Emerald src/time_events.c IsMirageIslandPresent), one copy for the two scripts that
// ask it in Gen 3: Route 130's zone init (Route130_OnTransition: the island's layout, scenes/Route130.inc) and the
// Pacifidlog watcher (PacifidlogTown_House5_EventScript_MirageIslandWatcher, 0880_room_PacifidlogTown_House5.s), so
// he sees the island exactly when it is there (Discord 2026-11-19: he always said he couldn't). The rules are Route
// 130's (postgame_maps 2026-10-07, notes in scenes/Route130.inc): the day's value VAR_MIRAGE_RND_H, drawn by whichever
// of the two asks first that day (FLAG_DAILY_MIRAGE_RND, cleared by Black 2 at midnight), its low MI_MASK bits against
// the low bits of each party Pokémon's personality (eggs too).
//   h_mirage_present out      out = 1 if the island is there today, else 0 (scratch works 0x8050-0x8053, 0x8055)
#ifndef HOENN_MIRAGE_ISLAND_INC
#define HOENN_MIRAGE_ISLAND_INC
#define MI_MASK 0x7F                /* bits compared (user 2026-10-07): 1 in 128 per party Pokémon a day, a full party
                                       of six 1-(127/128)^6 = 4.6 % = about 1 in 22 days (0x3F: 9.0 %, 1 in 11) */
    .macro h_mirage_present out, a=0x8050, b=0x8051, n=0x8052, i=0x8053, r=0x8055
    h_goto_if_set FLAG_DAILY_MIRAGE_RND, .Lmir_rolled\@  // UpdateMirageRnd: a new value once a day
    FlagSet FLAG_DAILY_MIRAGE_RND
    Random \a, 256
    Random \b, 256
    WorkMul \a, 256
    WorkAdd \a, \b
    WorkSet VAR_MIRAGE_RND_H, \a
.Lmir_rolled\@:
#if defined(HOENN_TEST_CHPM_MIRAGE) && HOENN_TEST_CHPM_MIRAGE == 3
    PokePartyGetParam VAR_MIRAGE_RND_H, 0, 0             // TEST ONLY: the first Pokémon's personality + 1: its low bits
    WorkAdd VAR_MIRAGE_RND_H, 1                          // differ (a party of one doesn't match)
#elif defined(HOENN_TEST_CHPM_MIRAGE)
    PokePartyGetParam VAR_MIRAGE_RND_H, 0, 0             // TEST ONLY: the first Pokémon's personality matches
#endif
    PokePartyGetCount \n, 0                              // IsMirageIslandPresent: every Pokémon of the party (eggs too)
    WorkSetConst \i, 0
    WorkSetConst \out, 0
    WorkSet \r, VAR_MIRAGE_RND_H                         // (user 2026-10-07: ~1 in 20 days) only the low 7 bits are
    WorkAnd \r, MI_MASK                                  // compared: Sapphire's 16 bits (1 in 65,536 per Pokémon)
.Lmir_loop\@:
    WorkCmpWork \i, \n
    VMJumpIf CMP_GE, .Lmir_done\@
    PokePartyGetParam \a, \i, 0                          // personality & 0xFFFF
    WorkAnd \a, MI_MASK
    WorkCmpWork \a, \r
    VMJumpIf CMP_EQ, .Lmir_here\@
    WorkAdd \i, 1
    VMJump .Lmir_loop\@
.Lmir_here\@:
    WorkSetConst \out, 1
.Lmir_done\@:
    .endm
#endif
