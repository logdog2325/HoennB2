/* New abilities for the Megas (the shared module b2tools/megas/; written by the SisterProjectA session, notes/MEGAS.md there:
 * the user's call 2026-12-03, implement the abilities Black 2 lacks).
 * Our own code against the pokebw2 decomp: a Black 2 ability is a table of {event, handler} registered by
 * AbilityEvent_AddItem (handler_ability_handlers.c), which looks the ability up in its own 158-entry table and returns
 * NULL when it is not there. megas_core.py points that NULL exit at NewAbility_AddStub, which registers ours the same
 * way (BattleEvent_AddItem, factor 4 = ability, priority 5 as Black 2's default) and returns as the function would.
 * Ability ids (megas_config.h): AB_TOUGH_CLAWS ... AB_PIERCING_DRILL, the lines after Black 2's 165 in the ability
 * name and description texts. -D from megas_core.py: FAIRY_IS_ON, fairy.py's Fairy_IsOn (0 = no fairy.py: Pixilate
 * does nothing); ES_TABLE, megas_terrain.c's ElectricSurge_Table (0 = not linked: no Mega of the game has Electric
 * Surge). The call sites of Mega Sol, Stalwart, Piercing Drill and Parental Bond are hooked only when a Mega of the game
 * has that ability (megas_core.py).
 *
 * Effects (official, as Gen 6 / Legends Z-A give them; multipliers in Black 2's 4096 = 1.0):
 *   Tough Claws    the holder's contact moves x1.3
 *   Mega Launcher  pulse moves (Water Pulse, Aura Sphere, Dark Pulse, Dragon Pulse) x1.5
 *   Strong Jaw     biting moves (Bite, Hyper Fang, Crunch, Poison Fang, the three Fangs) x1.5
 *   Pixilate, Refrigerate, Aerilate: Normal moves become Fairy / Ice / Flying and x1.3 (not Weather Ball, Natural Gift,
 *                  Judgment, Techno Blast, Hidden Power, Struggle, which set their own type). Pixilate with the Fairy
 *                  type off (Oak's question 1 NO) does nothing.
 *   Dragonize      (Legends Z-A) Normal moves become Dragon, x1.2
 *   Mega Sol       (Legends Z-A, Mega Meganium) the holder's moves act as in harsh sunlight, whatever the weather,
 *                  and the field's weather is not changed. Where Black 2 asks for the weather for a move, the call goes
 *                  to ours (megas_core.py SITES_SOL), which answers sunlight when the Pokémon using the move has Mega
 *                  Sol: the damage step's weather factor (Fire x1.5, Water x0.5, and rain no longer weakens its Fire),
 *                  Solar Beam (no charging turn, never halved), Weather Ball (Fire-type, double power), Growth (+2),
 *                  Morning Sun, Synthesis and Moonlight (2/3 of its HP). Other Pokémon's moves see the real weather.
 *   Electric Surge (Mega Raichu X) Electric Terrain for 5 turns on entry: src/code/megas_terrain.c (ES_TABLE).
 *   Parental Bond  (Mega Kangaskhan) a damaging move that hits once hits twice, the second hit at 1/4 power (Gen 7's
 *                  value; Gen 6 had 1/2). Black 2's own multi-hit path does the hits ("Hit 2 time(s)!"): ServerControl_
 *                  DamageMove's call of ServerEvent_CheckMultihitHits goes to ParentalBond_CheckHits (megas_core.py),
 *                  which, after Black 2's count, makes it 2 and marks the hit work (its spare byte); the power handler
 *                  quarters the hit after the first. As in Gen 7, not for moves that hit more than one target (Black 2
 *                  runs those once anyway), moves that already hit more than once, charging moves, Fling,
 *                  Self-Destruct, Explosion, Final Gambit, Endeavor, Uproar, Rollout, Ice Ball, Sky Drop. Fixed-damage
 *                  moves (Seismic Toss ...) hit twice in full, as in the official games.
 *   Innards Out    (Mega Victreebel) when a move makes it faint, the attacker loses the HP it had before that hit (the
 *                  damage the hit did: Black 2 clamps it to the HP left), with the ability pop-up and Aftermath's
 *                  "hurt" line; any move, contact or not (Gen 7). Black 2's own damage handler (Magic Guard stops it).
 *   Stalwart       (Mega Skarmory) its moves go where it aimed them: Follow Me, Rage Powder, Lightning Rod and Storm
 *                  Drain do not draw them (Gen 8). The two calls that ask who draws a move (ServerEvent_
 *                  DecideMoveTarget, ServerEvent_BaitMoveTarget) go to ours, which answers "nobody" for it.
 *   Piercing Drill (Legends Z-A, Mega Excadrill) its contact moves hit a Pokémon that used Protect or Detect, at 1/4 of
 *                  the damage: the Protect check's call (ServerEvent_CheckProtectBreak) goes to ours, which lets
 *                  its contact moves through; the power handler quarters them against a protected target. */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned int u32;
typedef int s32;
typedef struct BattleMon BattleMon;

#include "megas_config.h"

#define FN(type, addr) ((type)((addr) | 1))
#define getMoveFlag             FN(u32 (*)(u32, u32), 0x02021410)
#define PML_MoveGetParam        FN(u32 (*)(u32, u32), 0x02021280)
#define GetMonID                FN(u32 (*)(void *), 0x021bac40)
#define BattleEvent_AddItem     FN(void *(*)(u32, u32, u32, u32, u32, const void *, u32), 0x021bc71c)
#define BattleEventVar_RewriteValue FN(u32 (*)(u32, s32), 0x021bced0)
#define BattleEventVar_MulValue FN(void (*)(u32, s32), 0x021bcf18)
#define BattleEventVar_GetValue FN(s32 (*)(u32), 0x021bcf70)
#define ServerEvent_CheckMultihitHits FN(u32 (*)(void *, void *, u32, u8 *), 0x021aacf8)
#define ServerEvent_GetWeather  FN(u32 (*)(void *), 0x021a6560)
#define GetPokeParam            FN(void *(*)(void *, u32), 0x0219d210)
#define calculationAbilHandlerSubPriority FN(u32 (*)(void *), 0x021bddd8)
#define GetBattleMon            FN(void *(*)(void *, u32), 0x021ab834)
#define IsFainted               FN(u32 (*)(void *), 0x021bb368)
#define GetTurnFlag             FN(u32 (*)(void *, u32), 0x021bb3b0)
#define BattleHandler_PushWork  FN(u8 *(*)(void *, u32, u32), 0x021ac3e4)
#define BattleHandler_PopWork   FN(void (*)(void *, void *), 0x021ac408)
#define BattleHandler_StrSetup  FN(void (*)(void *, u32, u32), 0x021ac378)
#define BattleHandler_AddArg    FN(void (*)(void *, u32), 0x021ac3a0)
#define ServerEvent_DecideMoveTarget FN(u32 (*)(void *, void *, void *), 0x021aed4c)
#define ServerEvent_BaitMoveTarget FN(u32 (*)(void *, void *, void *, u32), 0x021aedac)
#define ServerEvent_CheckProtectBreak FN(u32 (*)(void *, void *, void *, u32), 0x021aa180)

#define EV_GET_MOVE_PARAM 40
#define EV_MOVE_POWER 56
#define EV_DAMAGE_REACTION 0x4b
#define EVAR_MON 2
#define EVAR_ATTACKER 3
#define EVAR_DEFENDER 4
#define EVAR_DAMAGE 0x32
#define BTL_HANDLER_DAMAGE 7
#define MONID_NONE 0x1f
#define TURNFLAG_PROTECT 7
#define EVAR_MOVE 18
#define EVAR_MOVE_TYPE 22
#define EVAR_POWER_RATIO 49
#define FLAG_CONTACT 0
#define TYPE_NORMAL 0
#define TYPE_FLYING 2
#define TYPE_FIRE 9
#define TYPE_WATER 10
#define TYPE_ICE 14
#define TYPE_DRAGON 15
#define TYPE_FAIRY 17
#define X1_2 4915
#define X1_3 5325
#define X1_5 6144
#define X0_5 2048
#define X0_25 1024
#define MON_ABILITY(m)  (*(u16 *)((u8 *)(m) + 0x13c))   /* BattleMon (megas.c) */
#define FLOW_HIT_WORK(f) (*(u8 **)((u8 *)(f) + 0x4b4))  /* BattleServerFlow.hitWork (ServerControl_DamageMove's literal) */
#define HW_COUNT 0                                      /* BattleFlowHitWork: count, hitsDone, checkEachHit, multiHit, */
#define HW_DONE 1                                       /* padding04 (our mark), effectiveness */
#define HW_EACH 2
#define HW_MULTI 3
#define HW_MARK 4
#define PB_MARK 0x7b
#define FLOW_POKECON(f) (*(void **)((u8 *)(f) + 0x08))
#define WEATHER_SUN 1

typedef void (*Handler)(void *item, void *flow, u8 monId, s32 *work);
typedef struct { u32 event; Handler fn; } Entry;

static u32 InList(u32 move, const u16 *list, u32 n) {
    u32 i;
    for (i = 0; i < n; i++) if (list[i] == move) return 1;
    return 0;
}

static u32 Attacking(u8 monId) { return BattleEventVar_GetValue(EVAR_ATTACKER) == monId; }
static u32 Move(void) { return BattleEventVar_GetValue(EVAR_MOVE); }

static void ToughClaws(void *item, void *flow, u8 monId, s32 *work) {
    if (Attacking(monId) && getMoveFlag(Move(), FLAG_CONTACT)) BattleEventVar_MulValue(EVAR_POWER_RATIO, X1_3);
}

static const u16 kPulse[] = {352, 396, 399, 406};
static void MegaLauncher(void *item, void *flow, u8 monId, s32 *work) {
    if (Attacking(monId) && InList(Move(), kPulse, 4)) BattleEventVar_MulValue(EVAR_POWER_RATIO, X1_5);
}

static const u16 kBite[] = {44, 158, 242, 305, 422, 423, 424};
static void StrongJaw(void *item, void *flow, u8 monId, s32 *work) {
    if (Attacking(monId) && InList(Move(), kBite, 7)) BattleEventVar_MulValue(EVAR_POWER_RATIO, X1_5);
}

/* -ate abilities: the type, and the power for the moves it changed */
static const u16 kOwnType[] = {311, 363, 449, 546, 237, 165};
static u32 Changes(u32 move) { return PML_MoveGetParam(move, 0) == TYPE_NORMAL && !InList(move, kOwnType, 6); }

static void AteParam(u8 monId, u32 type) {
    if (BattleEventVar_GetValue(EVAR_MON) == monId && Changes(Move())) BattleEventVar_RewriteValue(EVAR_MOVE_TYPE, type);
}
static void AtePower(u8 monId, s32 ratio) {
    if (Attacking(monId) && Changes(Move())) BattleEventVar_MulValue(EVAR_POWER_RATIO, ratio);
}
static u32 FairyOn(void) {
#if FAIRY_IS_ON
    return FN(u32 (*)(void), FAIRY_IS_ON)();
#else
    return 0;
#endif
}
static void PixilateType(void *i, void *f, u8 m, s32 *w)    { if (FairyOn()) AteParam(m, TYPE_FAIRY); }
static void PixilatePower(void *i, void *f, u8 m, s32 *w)   { if (FairyOn()) AtePower(m, X1_3); }
static void RefrigerateType(void *i, void *f, u8 m, s32 *w) { AteParam(m, TYPE_ICE); }
static void AerilateType(void *i, void *f, u8 m, s32 *w)    { AteParam(m, TYPE_FLYING); }
static void AtePower13(void *i, void *f, u8 m, s32 *w)      { AtePower(m, X1_3); }
static void DragonizeType(void *i, void *f, u8 m, s32 *w)   { AteParam(m, TYPE_DRAGON); }
static void DragonizePower(void *i, void *f, u8 m, s32 *w)  { AtePower(m, X1_2); }

/* Mega Sol: the weather a move of `mon` sees */
u32 MegaSol_WeatherFor(void *flow, void *mon) {
    u32 w = ServerEvent_GetWeather(flow);
    return mon && MON_ABILITY(mon) == AB_MEGA_SOL ? WEATHER_SUN : w;
}
static u32 WeatherOf(void *flow, u32 evar) {
    return MegaSol_WeatherFor(flow, GetPokeParam(FLOW_POKECON(flow), BattleEventVar_GetValue(evar)));
}
/* for `bl GetWeather` in move handlers that have just checked that the attacker (or the move's user) is theirs */
u32 MegaSol_WeatherAtk(void *flow) { return WeatherOf(flow, EVAR_ATTACKER); }
u32 MegaSol_WeatherMon(void *flow) { return WeatherOf(flow, EVAR_MON); }
/* for the damage step's `bl ServerEvent_GetWeather` (r0 = flow; the attacker is at [sp, #4] of the caller's frame) */
__attribute__((naked)) void MegaSol_WeatherDamage(void) {
    __asm__ volatile("ldr r1, [sp, #4]\n\tb MegaSol_WeatherFor\n");
}

static const u16 kNoBond[] = {13, 19, 76, 91, 130, 143, 291, 340, 467, 553, 554,    /* charging moves */
                               374, 120, 153, 515, 283, 253, 205, 301, 507};
u32 ParentalBond_CheckHits(void *flow, void *mon, u32 move, u8 *hw) {
    u32 r = ServerEvent_CheckMultihitHits(flow, mon, move, hw);
    hw[HW_MARK] = 0;
    if (!hw[HW_MULTI] && MON_ABILITY(mon) == AB_PARENTAL_BOND && !InList(move, kNoBond, sizeof(kNoBond) / 2)) {
        hw[HW_COUNT] = 2; hw[HW_EACH] = 0; hw[HW_MULTI] = 1; hw[HW_MARK] = PB_MARK;
        r = 1;
    }
    return r;
}

static void ParentalBond(void *item, void *flow, u8 monId, s32 *work) {
    u8 *hw = FLOW_HIT_WORK(flow);
    if (Attacking(monId) && hw[HW_MARK] == PB_MARK && hw[HW_DONE] >= 1) BattleEventVar_MulValue(EVAR_POWER_RATIO, X0_25);
}

/* Innards Out: Aftermath's handler with the damage taken as the amount and no contact check */
static void InnardsOut(void *item, void *flow, u8 monId, s32 *work) {
    u32 atk, damage;
    u8 *p;
    if (BattleEventVar_GetValue(EVAR_DEFENDER) != monId || !IsFainted(GetBattleMon(flow, monId))) return;
    atk = BattleEventVar_GetValue(EVAR_ATTACKER);
    damage = BattleEventVar_GetValue(EVAR_DAMAGE);
    if (atk == monId || damage == 0) return;
    p = BattleHandler_PushWork(flow, BTL_HANDLER_DAMAGE, monId);
    *(u32 *)p |= 1u << 23;                      /* popup */
    *(u16 *)(p + 4) = damage;                   /* amount */
    p[6] = atk;                                 /* targetIndex */
    p[7] |= 1;                                  /* checkSemi */
    BattleHandler_StrSetup(p + 12, 2, 0x192);   /* Aftermath's line */
    BattleHandler_AddArg(p + 12, atk);
    BattleHandler_PopWork(flow, p);
}

/* Stalwart: nobody draws its moves */
u32 Stalwart_DecideTarget(void *flow, void *mon, void *param) {
    return MON_ABILITY(mon) == AB_STALWART ? MONID_NONE : ServerEvent_DecideMoveTarget(flow, mon, param);
}
u32 Stalwart_BaitTarget(void *flow, void *mon, void *param, u32 target) {
    return MON_ABILITY(mon) == AB_STALWART ? MONID_NONE : ServerEvent_BaitMoveTarget(flow, mon, param, target);
}

/* Piercing Drill: its contact moves go through Protect, at 1/4 */
u32 PiercingDrill_ProtectBreak(void *flow, void *mon, void *target, u32 move) {
    if (MON_ABILITY(mon) == AB_PIERCING_DRILL && getMoveFlag(move & 0xffff, FLAG_CONTACT)) return 1;
    return ServerEvent_CheckProtectBreak(flow, mon, target, move);
}
static void PiercingDrill(void *item, void *flow, u8 monId, s32 *work) {
    if (Attacking(monId) && getMoveFlag(Move(), FLAG_CONTACT)
        && GetTurnFlag(GetBattleMon(flow, BattleEventVar_GetValue(EVAR_DEFENDER)), TURNFLAG_PROTECT))
        BattleEventVar_MulValue(EVAR_POWER_RATIO, X0_25);
}

static const Entry kToughClaws[] = {{EV_MOVE_POWER, ToughClaws}};
static const Entry kMegaLauncher[] = {{EV_MOVE_POWER, MegaLauncher}};
static const Entry kStrongJaw[] = {{EV_MOVE_POWER, StrongJaw}};
static const Entry kPixilate[] = {{EV_GET_MOVE_PARAM, PixilateType}, {EV_MOVE_POWER, PixilatePower}};
static const Entry kRefrigerate[] = {{EV_GET_MOVE_PARAM, RefrigerateType}, {EV_MOVE_POWER, AtePower13}};
static const Entry kAerilate[] = {{EV_GET_MOVE_PARAM, AerilateType}, {EV_MOVE_POWER, AtePower13}};
static const Entry kDragonize[] = {{EV_GET_MOVE_PARAM, DragonizeType}, {EV_MOVE_POWER, DragonizePower}};
static const Entry kParentalBond[] = {{EV_MOVE_POWER, ParentalBond}};
static const Entry kInnardsOut[] = {{EV_DAMAGE_REACTION, InnardsOut}};
static const Entry kPiercingDrill[] = {{EV_MOVE_POWER, PiercingDrill}};

static const struct { u16 ability; u16 count; const Entry *table; } kNew[] = {
    {AB_TOUGH_CLAWS, 1, kToughClaws}, {AB_MEGA_LAUNCHER, 1, kMegaLauncher}, {AB_STRONG_JAW, 1, kStrongJaw},
    {AB_PIXILATE, 2, kPixilate}, {AB_REFRIGERATE, 2, kRefrigerate}, {AB_AERILATE, 2, kAerilate},
    {AB_DRAGONIZE, 2, kDragonize}, {AB_PARENTAL_BOND, 1, kParentalBond},
    {AB_ELECTRIC_SURGE, ES_TABLE ? 2 : 0, (const Entry *)ES_TABLE},     /* megas_terrain.c, when linked */
    {AB_INNARDS_OUT, 1, kInnardsOut}, {AB_PIERCING_DRILL, 1, kPiercingDrill},   /* Stalwart: call sites only */
};

void *NewAbility_Add(void *mon, u32 ability) {
    u32 i;
    for (i = 0; i < sizeof(kNew) / sizeof(kNew[0]); i++)
        if (kNew[i].ability == ability && kNew[i].count && kNew[i].table)
            return BattleEvent_AddItem(4, ability, 5, calculationAbilHandlerSubPriority(mon), GetMonID(mon),
                                       kNew[i].table, kNew[i].count);
    return 0;
}

/* AbilityEvent_AddItem's "not found" exit (ov167 0x021bdd0a, r6 = mon, r4 = ability, 0x10 bytes of frame + r3-r7,
 * lr pushed): ours, then that function's own epilogue */
__attribute__((naked)) void NewAbility_AddStub(void) {
    __asm__ volatile("adds r0, r6, #0\n\tadds r1, r4, #0\n\tbl NewAbility_Add\n\tadd sp, #0x10\n\tpop {r3, r4, r5, r6, r7, pc}\n");
}
