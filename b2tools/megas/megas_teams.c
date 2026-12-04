/* Team twins for the Megas (shared module b2tools/megas/; HoennB2 notes/MEGA_EVOLUTION_RESEARCH.md section 13.2: Wally's
 * Gardevoir is a Gallade on a Megas-YES save, as in ORAS). Our own code against the pokebw2 decomp.
 *
 * TrainerUtil_LoadParty (arm9 0x020308c0) reads the trainer's record (TrainerData) and then its party
 * (TrainerData_ReadParty) into heap buffers before it creates the Pokémon. megas_core.py points that `bl
 * TrainerData_ReadParty` (0x0203092e) at Megas_ReadPartyStub, which passes the record too (the caller keeps it at
 * [sp, #0x70]). Megas_ReadParty reads the party as Black 2 would (the same call, so whatever another patch does in
 * TrainerData_ReadParty still happens), then, on a save with FLAG_MEGAS only, changes each kTwins row's Pokémon:
 * trainer id, slot, the species it must be (else nothing changes), the species it becomes (form 0, either sex and
 * ability), and its four moves when the party lists moves. Level, difficulty and held item stay. A NO save reads every
 * team as before. megas_config.h: FLAG_MEGAS, N_TWINS, kTwins. */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned int u32;

#define MEGAS_WANT_TWINS 1
#include "megas_config.h"

#define FN(type, addr) ((type)((addr) | 1))
#define SaveControl_GetInstance FN(void *(*)(void), 0x020072fc)
#define getConstDataBlock       FN(void *(*)(void *), 0x02017a5c)     /* the save's EventWork */
#define EventWork_FlagGet       FN(u32 (*)(void *, u32), 0x020191ac)
#define TrainerData_ReadParty   FN(void (*)(u32, void *), 0x02030724)

/* TrainerData (trainer_data.h): partyKind, trainerClass, battleStyle, pokeCount, ... */
#define TD_KIND 0
#define TD_COUNT 3
/* TrainerPoke: difficulty, genderAbility, u16 level, u16 species, u16 form; + u16 item (kinds 2, 3); + u16 moves[4]
 * (kinds 1, 3) */
#define TP_GENDER_ABILITY 1
#define TP_SPECIES 4
#define TP_FORM 6

static const u8 kStride[4] = {8, 16, 10, 18};
static const u8 kMoves[4] = {0, 8, 0, 10};

void Megas_ReadParty(u32 trainerId, u8 *pokes, const u8 *data) {
    u32 i, j, kind, count;
    void *ev;
    TrainerData_ReadParty(trainerId, pokes);
    if (!pokes || !data || N_TWINS == 0) return;
    ev = getConstDataBlock(SaveControl_GetInstance());
    if (!ev || !EventWork_FlagGet(ev, FLAG_MEGAS)) return;
    kind = data[TD_KIND] & 3;
    count = data[TD_COUNT];
    for (i = 0; i < N_TWINS; i++) {
        u8 *p;
        if (kTwins[i].trainer != trainerId || kTwins[i].slot >= count || kTwins[i].slot >= 6) continue;
        p = pokes + kStride[kind] * kTwins[i].slot;
        if (*(u16 *)(p + TP_SPECIES) != kTwins[i].from) continue;
        *(u16 *)(p + TP_SPECIES) = kTwins[i].to;
        *(u16 *)(p + TP_FORM) = 0;
        p[TP_GENDER_ABILITY] = 0;
        if (kMoves[kind])
            for (j = 0; j < 4; j++) *(u16 *)(p + kMoves[kind] + 2 * j) = kTwins[i].moves[j];
    }
}

/* TrainerUtil_LoadParty's `bl TrainerData_ReadParty` (r0 = trainer id, r1 = the party buffer; the record's buffer at
 * [sp, #0x70] of its frame, which this stub keeps): Megas_ReadParty(r0, r1, record) */
__attribute__((naked)) void Megas_ReadPartyStub(void) {
    __asm__ volatile("ldr r2, [sp, #0x70]\n\tb Megas_ReadParty\n");
}
