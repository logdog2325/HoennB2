/* Mega Stones in the world (shared module b2tools/megas/; HoennB2 notes/MEGA_EVOLUTION_RESEARCH.md "Resume here", the
 * stone placement). Our own code against the pokebw2 decomp.
 *
 * A Black 2 zone person (an item ball too) is made only while its spawn flag is clear: SpawnAllZoneNPCs (every zone
 * load: warps, the zone swap on foot after the zone-init scripts) and SpawnZoneNPCByUID (ActorAdd) both ask
 * CheckNPCSpawnFlag (ov012 0x0216801c), which is `ldr r3, [pc]; bx r3; .word EventWork_FlagGet`. megas_core.py points
 * that literal (0x02168020) at Megas_SpawnFlag, so this runs before any actor of the zone exists. Same arguments, same
 * answer (TRUE = not made) for every flag outside the stones' range.
 *
 * A flag in STONE_FLAG_FIRST..STONE_FLAG_LAST (the stone balls' own flags) shows its object only when
 *   - the save has FLAG_MEGAS (the project's opt-in answer: a NO save and every save from before Megas never has it),
 *   - and STONE_GATE (the moment the Key Stone is given),
 *   - and its row's extra flags (kStones: "after the Champion", "other regions" ...),
 *   - and the flag itself is clear (set when the ball is picked up: the item-ball script's ActorGetSpawnFlag + FlagSet).
 * A flag of the range with no row is never shown. A NULL EventWork shows no stone (Black 2 never passes one).
 * megas_config.h (MEGAS_WANT_STONES): FLAG_MEGAS, STONE_GATE, STONE_FLAG_FIRST, STONE_FLAG_LAST, N_STONE_ROWS, kStones. */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned int u32;

#define MEGAS_WANT_STONES 1
#include "megas_config.h"

#ifdef MEGAS_HOST_TEST
u32 EventWork_FlagGet(void *ev, u32 flag);           /* the offline check's own (megas_stones.py check) */
#else
#define FN(type, addr) ((type)((addr) | 1))
#define EventWork_FlagGet FN(u32 (*)(void *, u32), 0x020191ac)
#endif

u32 Megas_SpawnFlag(void *ev, u32 flag) {
    u32 i, j;
    flag &= 0xffff;
    if (flag < STONE_FLAG_FIRST || flag > STONE_FLAG_LAST) return EventWork_FlagGet(ev, flag);
    if (ev == 0) return 1;
    if (EventWork_FlagGet(ev, flag)) return 1;                 /* picked up */
    if (!EventWork_FlagGet(ev, FLAG_MEGAS)) return 1;          /* Megas off: NO and older saves */
    if (!EventWork_FlagGet(ev, STONE_GATE)) return 1;          /* no Key Stone yet */
    for (i = 0; i < N_STONE_ROWS; i++) {
        if (kStones[i].flag != flag) continue;
        for (j = 0; j < 3; j++)
            if (kStones[i].need[j] && !EventWork_FlagGet(ev, kStones[i].need[j])) return 1;
        return 0;
    }
    return 1;
}
