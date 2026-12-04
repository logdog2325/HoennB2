/* Electric Surge and Electric Terrain (Mega Raichu X; SisterProjectA's user, 2026-12-03). Shared module b2tools/megas/,
 * written by the SisterProjectA session. Our own code against the pokebw2 decomp, linked in main RAM by megas_core.py (only
 * when a Mega of the game has Electric Surge), which also points Black 2 at it.
 *
 * Electric Terrain is a field effect of Black 2's own field status (btl_field.c), in its slot 0: that slot belongs to
 * "weather", which Black 2 keeps apart and never adds as an effect, so the slot is free. Black 2's code then does the
 * rest: the effect's turn count (5 turns, SetConditionTurns), sending it to the clients, ending it. Three changes make
 * the slot work (megas_core.py SITES_TERRAIN):
 *   - field_handlers.c's table (ov169): slot 0's handlers are ETerrain_EventAdd's instead of the empty weather one;
 *   - BtlField_TurnCheck counts turns from slot 0 instead of 1;
 *   - the end-of-effect callback goes to ETerrain_End, which shows our end message for slot 0, then Black 2's.
 *
 * While it lasts (Gen 8 values): a grounded Pokémon's Electric moves x1.3; grounded Pokémon cannot fall asleep or be
 * made drowsy (Yawn), with a message. Grounded = Black 2's own floating check fails (Flying type, Levitate, Air Balloon,
 * Magnet Rise; Gravity grounds everyone).
 * Electric Surge (the ability; megas_abilities.c registers ES_TABLE for it): on entering battle or getting the ability
 * (Mega Evolution), Electric Terrain starts for 5 turns, with the ability's pop-up and a message, unless it is already up.
 * -D from megas_core.py: MSG_ET_START, MSG_ET_END (battle text file 17), MSG_ET_GUARD (file 18, three lines). */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned int u32;
typedef int s32;

#define FN(type, addr) ((type)((addr) | 1))
#define GetPokeParam            FN(void *(*)(void *, u32), 0x0219d210)
#define ServerControl_FieldEffectEnd FN(void (*)(void *, u32), 0x021a8710)
#define ServerControl_CheckFloating FN(u32 (*)(void *, void *, u32), 0x021aaa24)
#define BattleHandler_StringSetup FN(void (*)(void *, u32, u32), 0x021ac378)
#define BattleHandler_AddArg    FN(void (*)(void *, u32), 0x021ac3a0)
#define BattleHandler_PushRun   FN(void (*)(void *, u32, u32), 0x021ac3f4)
#define BattleHandler_PushWork  FN(u8 *(*)(void *, u32, u32), 0x021ac3e4)
#define BattleHandler_PopWork   FN(void (*)(void *, void *), 0x021ac408)
#define BtlServerCmdQueue_PutMessage FN(void (*)(void *, u32, u32, u32), 0x021b15d0)
#define BattleEventVar_RewriteValue FN(u32 (*)(u32, s32), 0x021bced0)
#define BattleEventVar_MulValue FN(void (*)(u32, s32), 0x021bcf18)
#define BattleEventVar_GetValue FN(s32 (*)(u32), 0x021bcf70)
#define SetConditionTurns       FN(u32 (*)(u32), 0x021ce180)
#define IsFieldEffectActive     FN(u32 (*)(u32), 0x021d5a74)

#define EV_CHECK_SLEEP_PREVENTED 0x0e
#define EV_MOVE_POWER 0x38
#define EV_MEMBER_IN 0x55
#define EV_MOVE_CONDITION_CHECK_FAIL 0x65
#define EV_ADD_CONDITION_FAILED 0x67
#define EV_CHANGE_ABILITY_AFTER 0x8a
#define EVAR_MON 0x02
#define EVAR_ATTACKER 0x03
#define EVAR_DEFENDER 0x04
#define EVAR_MOVE_TYPE 0x16
#define EVAR_CONDITION 0x1d
#define EVAR_POWER_RATIO 0x31
#define EVAR_FAIL_FLAG 0x41
#define H_ABILITY_POPUP_ADD 2
#define H_ABILITY_POPUP_REMOVE 3
#define H_MESSAGE 4
#define H_ADD_FIELD_EFFECT 27
#define SC_MESSAGE_STD 0x5a
#define SC_MESSAGE_ARG_END 0xffff0000
#define CONDITION_SLEEP 2
#define CONDITION_YAWN 14
#define TYPE_ELECTRIC 12
#define X1_3 5325
#define TERRAIN 0                   /* the field effect slot */
#define TURNS 5
#define FLOW_POKECON(f) (*(void **)((u8 *)(f) + 0x08))
#define FLOW_QUEUE(f)   (*(void **)((u8 *)(f) + 0x0c))

typedef void (*Handler)(void *item, void *flow, u8 id, s32 *work);
typedef struct { u32 event; Handler fn; } Entry;

static u32 Grounded(void *flow, u32 monId) {
    return !ServerControl_CheckFloating(flow, GetPokeParam(FLOW_POKECON(flow), monId), 1);
}

/* ---- the field effect ---- */
static void ETPower(void *item, void *flow, u8 id, s32 *work) {
    if (BattleEventVar_GetValue(EVAR_MOVE_TYPE) == TYPE_ELECTRIC && Grounded(flow, BattleEventVar_GetValue(EVAR_ATTACKER)))
        BattleEventVar_MulValue(EVAR_POWER_RATIO, X1_3);
}

static void ETCheckFail(void *item, void *flow, u8 id, s32 *work) {
    u32 c = BattleEventVar_GetValue(EVAR_CONDITION);
    if ((c == CONDITION_SLEEP || c == CONDITION_YAWN) && Grounded(flow, BattleEventVar_GetValue(EVAR_DEFENDER)))
        work[0] = BattleEventVar_RewriteValue(EVAR_FAIL_FLAG, 1);
}

static void ETFixFail(void *item, void *flow, u8 id, s32 *work) {
    if (work[0]) {
        u32 def = BattleEventVar_GetValue(EVAR_DEFENDER);
        u8 *msg = BattleHandler_PushWork(flow, H_MESSAGE, def);
        BattleHandler_StringSetup(msg + 4, 2, MSG_ET_GUARD);
        BattleHandler_AddArg(msg + 4, def);
        BattleHandler_PopWork(flow, msg);
        work[0] = 0;
    }
}

static void ETSleepCheck(void *item, void *flow, u8 id, s32 *work) {
    if (Grounded(flow, BattleEventVar_GetValue(EVAR_MON))) BattleEventVar_RewriteValue(EVAR_FAIL_FLAG, 1);
}

static const Entry kTerrain[] = {{EV_MOVE_POWER, ETPower}, {EV_MOVE_CONDITION_CHECK_FAIL, ETCheckFail},
                                 {EV_ADD_CONDITION_FAILED, ETFixFail}, {EV_CHECK_SLEEP_PREVENTED, ETSleepCheck}};

/* field_handlers.c's table, slot 0 */
const Entry *ETerrain_EventAdd(u32 *count) {
    *count = sizeof(kTerrain) / sizeof(kTerrain[0]);
    return kTerrain;
}

/* ServerControl_FieldEffectEndCallback's jump (r0 = flow, r1 = effect) */
void ETerrain_End(void *flow, u32 effect) {
    if (effect == TERRAIN) BtlServerCmdQueue_PutMessage(FLOW_QUEUE(flow), SC_MESSAGE_STD, MSG_ET_END, SC_MESSAGE_ARG_END);
    ServerControl_FieldEffectEnd(flow, effect);
}

/* ---- Electric Surge ---- */
static void ElectricSurge(void *item, void *flow, u8 monId, s32 *work) {
    u8 *p;
    if (BattleEventVar_GetValue(EVAR_MON) != monId || IsFieldEffectActive(TERRAIN)) return;
    BattleHandler_PushRun(flow, H_ABILITY_POPUP_ADD, monId);
    p = BattleHandler_PushWork(flow, H_ADD_FIELD_EFFECT, monId);
    *(u32 *)(p + 4) = TERRAIN;
    *(u32 *)(p + 8) = SetConditionTurns(TURNS);
    BattleHandler_StringSetup(p + 0x10, 1, MSG_ET_START);
    BattleHandler_PopWork(flow, p);
    BattleHandler_PushRun(flow, H_ABILITY_POPUP_REMOVE, monId);
}

const Entry ElectricSurge_Table[] = {{EV_MEMBER_IN, ElectricSurge}, {EV_CHANGE_ABILITY_AFTER, ElectricSurge}};
