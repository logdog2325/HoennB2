/* Mega Evolution: the shared module (b2tools/megas/, the same files in SisterProjectA and HoennB2; megas_core.py has the hook
 * sites, megas_sync_check.py compares the two copies). Written by the SisterProjectA session for SisterProjectA (its notes/MEGAS.md),
 * made project-neutral for HoennB2 (notes/MEGA_EVOLUTION_RESEARCH.md section 14.6). Our own code, written against the
 * pokebw2 decomp's names; Black 2 functions are called by address, struct fields by their offsets (checked with clang's
 * offsetof on the decomp's headers: BattleMon, BattleMonCore, ActionOrderEntry, BtlServerFlow, BtlvScd).
 *
 * The Megas are forms of their species (personal records, sprites, icons: megas_core.py). kMegas (megas_config.h,
 * written by megas_core.py from megas.json and the project's config) lists each one: species, form, stone (0 = no
 * stone item).
 *
 * Server (ov167):
 *   Megas_BuildOrder   BtlServerFlow_RunTurn's `bl ActionOrder_Build`: Black 2's order, then each Pokémon that Mega
 *                      Evolves this turn, in that order: "X's [stone] is reacting to the Key Stone!", the form change
 *                      (Black 2's own, as Darmanitan's), the new ability, "X has Mega Evolved!"; then, with
 *                      MEGA_RECALC_ORDER (Gen 7's rule), the order is worked out again with the new Speed; without it
 *                      (Gen 6's rule) the turn keeps the order it had before the Megas.
 *   Megas_ChangeForm   the `bl ChangeForm` in BattleHandler_ChangeForm and in the client's SC_CHANGE_FORM handler:
 *                      Black 2's ChangeForm; into a Mega form, the form and the ability also become the Pokémon's base
 *                      ones for this battle, so switching out and back in keeps the Mega (Black 2 puts a switched-out
 *                      Pokémon back in its base form).
 *   Megas_StartFormChange the client's `bl BtlvCore_StartFormChange` in SC_CHANGE_FORM, with the animation in the build
 *                      (MEGA_END_EFFECT, megas_anim.py: SisterProjectB's, after its 17f6fb2): a form change into a Mega swaps
 *                      the sprite at once (Black 2's "immediate" way, as when skipping), not with the mosaic: the
 *                      sprite is white inside the ball of light then (MEGA_EFFECT, played after the "reacting" line),
 *                      and MEGA_END_EFFECT, played after the form change, breaks the ball to show the Mega.
 *   Megas_KeepFormStub BattleMon_WriteToSrc's "base form" branch (the party written back after the battle): a Mega
 *                      goes back to form 0 there, with its own ability (PokeParty_ChangeForme). A Mega never leaves the
 *                      battle.
 * Move screen (ov169, BtlvScd_StartMoveSelect's two pointers):
 *   Megas_MoveInit     clears the choice, then Black 2's MoveInit.
 *   Megas_MoveMain     Y switches Mega Evolution on or off when this Pokémon may Mega Evolve (Megas_Toggle: a sound
 *                      each way, and the move panels glow while it is on: MegaGlow), then
 *                      Black 2's MoveMain; the choice rides in bit 28 of the BattleAction (a spare bit of the move
 *                      choice), which BattleAction_SetFightParam clears, so it is put back after a move is picked.
 *                      Megas_May and Megas_Toggle are also the touch button's (megas_touch.c, in front of these two
 *                      when the project's config has "touch_button").
 * Target screen (ov169, BtlvScd_StartTargetSelect's Main pointer; double and triple battles):
 *   Megas_TargetMain   Black 2's TargetMain sets the action again with the target (BattleAction_SetFightParam, which
 *                      clears bit 28), so the choice made on the move screen is put back (found in the rc1 test,
 *                      2026-12-03: a double battle's Mega was lost after the target pick).
 *
 * Who may Mega Evolve: on a save with FLAG_MEGAS (the project's opt-in question), a Pokémon holding the stone of one of
 * its Megas, not in a Mega form, not transformed, whose trainer has no Mega in this battle yet. The player also needs
 * the Key Stone and picks it with Y; NPC trainers (not wild Pokémon) do it on their own (kCast). Never in a link battle
 * unless MEGAS_IN_LINK (both games would have to agree). megas_config.h: FLAG_MEGAS, KEY_STONE, MSG_REACT, MSG_EVOLVED
 * (battle text file 18: each is three lines, ours / wild / foe's), MEGA_RECALC_ORDER, MEGAS_IN_LINK, MEGA_EFFECT and
 * MEGA_END_EFFECT (the animation's effect numbers, 0 = none), kMegas, kCast. */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned int u32;
typedef int s32;
typedef struct BattleMon BattleMon;

#define MEGAS_WANT_TABLES 1
#include "megas_config.h"

#define FN(type, addr) ((type)((addr) | 1))
/* arm9 */
#define SaveControl_GetInstance FN(void *(*)(void), 0x020072fc)
#define getConstDataBlock       FN(void *(*)(void *), 0x02017a5c)     /* the save's EventWork */
#define EventWork_FlagGet       FN(u32 (*)(void *, u32), 0x020191ac)
#define PokeParty_GetParam      FN(u32 (*)(void *, u32, void *), 0x0201ccf8)
#define PokeParty_ChangeForme   FN(u32 (*)(void *, u32), 0x0201c864)
#define BagSave_CheckAmount     FN(u32 (*)(void *, u32, u32, u32), 0x02008474)
#define GCTX_HIDGetPressedKeys  FN(u32 (*)(void), 0x0203defc)
#define GFL_SndSEPlay           FN(void (*)(u32), 0x02006254)
#define OS_GetTick              FN(unsigned long long (*)(void), 0x0207bb0c)
#define PaletteFade_GetActiveMask FN(u32 (*)(void *), 0x02027780)
#define PaletteFade_BlendPalettes FN(void (*)(void *, u32, u32, u32, u32), 0x020278ac)
/* ov167 (battle) */
#define BtlSetup_GetBattleType  FN(u32 (*)(void *), 0x0219bed4)
#define GetCommMode             FN(u32 (*)(void *), 0x0219bee4)
#define GetBagSave              FN(void *(*)(void *), 0x0219c954)
#define GetPartyData            FN(void *(*)(void *, u32), 0x0219d3c8)
#define IsClientNPCTrainer      FN(u32 (*)(void *, u32), 0x0219d888)
#define GetClientTrainerID      FN(u32 (*)(void *, u32), 0x0219d91c)
#define GetClientTrainerClass   FN(u32 (*)(void *, u32), 0x0219d938)
#define ActionOrder_RecalcAndSort FN(void (*)(void *, void *, u32), 0x0219fb3c)
#define ActionOrder_Build       FN(u32 (*)(void *, void *, void *, u32), 0x021a00a4)
#define ServerDisplay_SetMessage FN(void (*)(void *, u32, u32, const u32 *), 0x021a9a14)
#define ServerEvent_ChangeAbilityAfter FN(void (*)(void *, u32), 0x021ab694)
#define BattleHandler_ChangeForm FN(u32 (*)(void *, void *), 0x021ae260)
#define PushState               FN(u32 (*)(void *, u32), 0x021b084c)
#define PopState                FN(void (*)(void *, u32, u32), 0x021b08d0)
#define BtlServerCmdQueue_Put   FN(void (*)(void *, u32, u32, u32), 0x021b1434)
#define GetMonID                FN(u32 (*)(BattleMon *), 0x021bac40)
#define ChangeForm              FN(void (*)(BattleMon *, u32), 0x021bbed8)
#define AbilityEvent_AddItem    FN(void (*)(BattleMon *), 0x021bdcac)
#define AbilityEvent_RemoveItem FN(void (*)(BattleMon *), 0x021bdd38)
/* ov168 (battle effects) */
#define BtlvEffect_GetPaletteFade FN(void *(*)(void), 0x021e00b8)
/* the animation (MEGA_EFFECT, MEGA_END_EFFECT) */
#define ServerDisplay_AddEffectAtPosition FN(void (*)(void *, BattleMon *, u32), 0x021a8f98)
#define BtlvScu_StartChangeForm FN(void (*)(void *, u32, u32), 0x021d363c)
#define BtlvCore_StartFormChange FN(void (*)(void *, u32), 0x021d0460)
#define CORE_UPPER(c)       (*(void **)((u8 *)(c) + 0x1c0))   /* BtlvCore's upper screen (BtlvCore_StartFormChange) */
/* ov169 (battle view, runs from VRAM) */
#define BtlvScd_MoveInit        FN(u32 (*)(s32 *, void *), 0x0689a9b0)
#define BtlvScd_MoveMain        FN(u32 (*)(s32 *, void *), 0x0689aac0)
#define BtlvScd_TargetMain      FN(u32 (*)(s32 *, void *), 0x0689b340)

#define PKM_PARAM_ABILITY 0x0a
#define BATTLE_ACTION_FIGHT 1
#define BTL_TYPE_WILD 0
#define SC_OP_CHANGE_ABILITY 29
#define PAD_BUTTON_Y 0x800
#define SE_ON 0x54d             /* SEQ_SE_DECIDE2 */
#define SE_OFF 0x552            /* SEQ_SE_CANCEL2 */
#define MEGA_BIT (1u << 28)

/* BattleMon (btl_pokeparam.h) */
#define MON_SRC(m)          (*(void **)(m))
#define MON_SPECIES(m)      (*(u16 *)((u8 *)(m) + 0x0c))
#define MON_HP(m)           (*(u16 *)((u8 *)(m) + 0x10))
#define MON_ITEM(m)         (*(u16 *)((u8 *)(m) + 0x12))
#define MON_BASE_ABILITY(m) (*(u16 *)((u8 *)(m) + 0x16))
#define MON_FLAGS(m)        (*((u8 *)(m) + 0x1b))      /* baseForm : 5, transformed : 1, ... */
#define MON_ABILITY(m)      (*(u16 *)((u8 *)(m) + 0x13c))
#define MON_FORM(m)         (*((u8 *)(m) + 0x141))
/* BtlServerFlow */
#define FLOW_MAIN(f)        (*(void **)((u8 *)(f) + 0x04))
#define FLOW_POKECON(f)     (*(void **)((u8 *)(f) + 0x08))
#define FLOW_QUEUE(f)       (*(void **)((u8 *)(f) + 0x0c))
#define FLOW_STATE(f)       ((void *)((u8 *)(f) + 0x1d78))
/* BtlvScd (btlv_scd.c) */
#define SCD_MON(s)          (*(BattleMon **)((u8 *)(s) + 0x6c))
#define SCD_ACTION(s)       (*(u32 **)((u8 *)(s) + 0x70))
#define SCD_MAIN(s)         (*(void **)((u8 *)(s) + 0xac))
#define SCD_PARTY(s)        (*(void **)((u8 *)(s) + 0xb4))

typedef struct { BattleMon *mon; u32 action; u32 key; u8 clientId, done, interrupting, pad; } OrderEntry;
typedef struct { BattleMon *mons[6]; u8 count; } BattleParty;
typedef struct {            /* BattleHandlerChangeFormParam (btl_handler.h), 48 bytes; string disabled */
    u32 bits; u8 monIndex; u8 form; u8 pad[2]; u32 string[10];
} ChangeFormParam;

static u32 FlagOn(u32 flag) {
    void *ev = getConstDataBlock(SaveControl_GetInstance());
    return ev && EventWork_FlagGet(ev, flag);
}

static u32 MegasOn(void) { return FlagOn(FLAG_MEGAS); }

/* Link battles (Black 2's comm mode: wireless, Wi-Fi; a Battle Video of one keeps its mode) have no Megas unless
 * MEGAS_IN_LINK: the other game may not have them */
static u32 MegasHere(void *main) { return MegasOn() && (MEGAS_IN_LINK || GetCommMode(main) == 0); }

/* The player's Key Stone. A battle without a bag is a Battle Video's playback (BtlSetup_InitForRecord): its trainers
 * are taken to have had one, as the battle that was recorded did (Megas need it before anyone may use them) */
static u32 HasKeyStone(void *main) {
    void *bag = GetBagSave(main);
    return !bag || BagSave_CheckAmount(bag, KEY_STONE, 1, 0);
}

static u32 IsMegaForm(u32 species, u32 form) {
    u32 i;
    if (form == 0) return 0;
    for (i = 0; i < N_MEGAS; i++)
        if (kMegas[i].species == species && kMegas[i].form == form) return 1;
    return 0;
}

/* The Mega form this Pokémon's held stone calls, or 0 */
static u32 StoneForm(BattleMon *mon) {
    u32 i, item = MON_ITEM(mon);
    if (item == 0 || MON_FORM(mon) != 0 || (MON_FLAGS(mon) & 0x20)) return 0;
    for (i = 0; i < N_MEGAS; i++)
        if (kMegas[i].stone == item && kMegas[i].species == MON_SPECIES(mon)) return kMegas[i].form;
    return 0;
}

/* Whether a Pokémon of this party is in a Mega form (its base form for this battle once it Mega Evolved) */
static u32 PartyHasMega(BattleParty *party) {
    u32 i;
    for (i = 0; i < party->count && i < 6; i++) {
        BattleMon *m = party->mons[i];
        if (m && IsMegaForm(MON_SPECIES(m), MON_FLAGS(m) & 0x1f)) return 1;
    }
    return 0;
}

/* ---- trainers' Megas (the project's config -> kCast in megas_config.h), so no stone is put in any team's data and a
 * NO save sees every team unchanged. Only once the player has the Key Stone (nobody Mega Evolves before it). A row
 * matches a trainer's Pokémon by: its species; the trainer's class (CAST_ANY: any); the trainer's id (CAST_ANY: any);
 * its slot in the team as the trainer's data lists it (CAST_ANY_SLOT: any; a battle Pokémon's id keeps it, whatever
 * the switches did: GetMonID % 6); an event flag that must be set (0: none; e.g. the game-clear flag for rematches).
 * A fallback row is used only when the trainer's team has none of the species of the non-fallback rows that match
 * that trainer. */
static u32 PartyHas(BattleParty *party, u32 species) {
    u32 i;
    for (i = 0; i < party->count && i < 6; i++) if (party->mons[i] && MON_SPECIES(party->mons[i]) == species) return 1;
    return 0;
}

static u32 CastMatches(u32 i, u32 cls, u32 id) {
    return (kCast[i].cls == CAST_ANY || kCast[i].cls == cls) && (kCast[i].id == CAST_ANY || kCast[i].id == id)
        && (kCast[i].flag == 0 || FlagOn(kCast[i].flag));
}

static u32 TrainerForm(void *main, u32 clientId, BattleParty *party, BattleMon *mon, u32 *stone) {
    u32 cls, id, i, j, sp = MON_SPECIES(mon), slot = GetMonID(mon);
    if (MON_FORM(mon) != 0 || (MON_FLAGS(mon) & 0x20) || !party) return 0;
    slot = slot >= 18 ? slot - 18 : slot >= 12 ? slot - 12 : slot >= 6 ? slot - 6 : slot;   /* client 0-3: 0, 12, 6, 18 + slot */
    if (!HasKeyStone(main)) return 0;
    cls = GetClientTrainerClass(main, clientId);
    id = GetClientTrainerID(main, clientId);
    for (i = 0; i < N_CAST; i++) {
        if (kCast[i].species != sp || (kCast[i].slot != CAST_ANY_SLOT && kCast[i].slot != slot)) continue;
        if (!CastMatches(i, cls, id)) continue;
        if (kCast[i].fallback)
            for (j = 0; j < N_CAST; j++)
                if (!kCast[j].fallback && CastMatches(j, cls, id) && PartyHas(party, kCast[j].species)) return 0;
        *stone = kCast[i].stone;
        return kCast[i].form;
    }
    return 0;
}

/* ---- server ---- */
static u32 MegaEvolve(void *flow, BattleMon *mon, u32 form, u32 stone) {
    ChangeFormParam p;
    u32 args[2], i, monId = GetMonID(mon), old = MON_ABILITY(mon), state;
    u8 *q = (u8 *)&p;

    args[0] = monId; args[1] = stone;
    ServerDisplay_SetMessage(flow, MSG_REACT, 2, args);
#if MEGA_EFFECT
    ServerDisplay_AddEffectAtPosition(flow, mon, MEGA_EFFECT);         /* the ball of light closes round it */
#endif
    for (i = 0; i < sizeof(p); i++) q[i] = 0;
    p.monIndex = monId; p.form = form;
    if (!BattleHandler_ChangeForm(flow, &p)) return 0;
#if MEGA_END_EFFECT
    ServerDisplay_AddEffectAtPosition(flow, mon, MEGA_END_EFFECT);     /* the ball breaks */
#endif
    /* Megas_ChangeForm has set the new ability; its events replace the old one's */
    if (MON_ABILITY(mon) != old) {
        u32 ability = MON_ABILITY(mon);
        MON_ABILITY(mon) = old;
        AbilityEvent_RemoveItem(mon);
        MON_ABILITY(mon) = ability;
        BtlServerCmdQueue_Put(FLOW_QUEUE(flow), SC_OP_CHANGE_ABILITY, monId, ability);
        AbilityEvent_AddItem(mon);
    }
    ServerDisplay_SetMessage(flow, MSG_EVOLVED, 1, args);
    if (MON_ABILITY(mon) != old) {
        state = PushState(FLOW_STATE(flow), 0x3d06);   /* as BattleHandler_AbilityChange (weather, Intimidate) */
        ServerEvent_ChangeAbilityAfter(flow, monId);
        PopState(FLOW_STATE(flow), state, 0x3d08);
    }
    return 1;
}

u32 Megas_BuildOrder(void *flow, void *clientActions, OrderEntry *order, u32 max) {
    u32 n = ActionOrder_Build(flow, clientActions, order, max), i, form, stone, done = 0;
    void *main = FLOW_MAIN(flow);

    if (!main || !MegasHere(main)) return n;
    for (i = 0; i < n; i++) {
        OrderEntry *e = &order[i];
        BattleParty *party;
        u32 npc;
        if (!e->mon || (e->action & 0xf) != BATTLE_ACTION_FIGHT || MON_HP(e->mon) == 0
            || (done & (1u << e->clientId))) continue;
        npc = IsClientNPCTrainer(main, e->clientId);
        if (npc ? BtlSetup_GetBattleType(main) == BTL_TYPE_WILD : !(e->action & MEGA_BIT)) continue;
        e->action &= ~MEGA_BIT;
        party = GetPartyData(FLOW_POKECON(flow), e->clientId);
        form = StoneForm(e->mon);
        stone = MON_ITEM(e->mon);
        if (form == 0 && npc) form = TrainerForm(main, e->clientId, party, e->mon, &stone);
        if (form == 0 || !party || PartyHasMega(party)) continue;
        if (MegaEvolve(flow, e->mon, form, stone)) done |= 1u << e->clientId;
    }
#if MEGA_RECALC_ORDER
    if (done) ActionOrder_RecalcAndSort(flow, order, n);
#endif
    return n;
}

/* Set by Megas_ChangeForm for a change into a Mega (the client's call comes just before its view's form change) */
static u32 mega_now;

void Megas_ChangeForm(BattleMon *mon, u32 form) {
    ChangeForm(mon, form);
    mega_now = IsMegaForm(MON_SPECIES(mon), form);
    if (mega_now && MON_SRC(mon)) {
        u32 ability = PokeParty_GetParam(MON_SRC(mon), PKM_PARAM_ABILITY, 0);   /* the Mega record's (ChangeForme) */
        MON_FLAGS(mon) = (MON_FLAGS(mon) & ~0x1f) | form;
        MON_BASE_ABILITY(mon) = ability;
        MON_ABILITY(mon) = ability;
    }
}

/* The client's view of SC_CHANGE_FORM: Black 2's BtlvCore_StartFormChange, or for a Mega with the animation in the
 * build its body with `immediate` set (core->upperScreen at 0x1c0) */
void Megas_StartFormChange(void *core, u32 pos) {
    u32 now = mega_now;
    mega_now = 0;
#if MEGA_END_EFFECT
    if (now && core && CORE_UPPER(core)) { BtlvScu_StartChangeForm(CORE_UPPER(core), pos, 1); return; }
#else
    (void)now;
#endif
    BtlvCore_StartFormChange(core, pos);
}

/* BattleMon_WriteToSrc's form when it writes the base form: a Mega is put back in form 0 */
u32 Megas_KeepForm(BattleMon *mon) {
    u32 form = MON_FLAGS(mon) & 0x1f;
    void *src = MON_SRC(mon);
    if (src && IsMegaForm(PokeParty_GetParam(src, 5 /* PKM_PARAM_SPECIES */, 0), form)) {
        PokeParty_ChangeForme(src, 0);       /* the base form's ability back too */
        form = 0;
    }
    return form;
}

/* Called from BattleMon_WriteToSrc with r5 = mon; the form goes back in r2 (r4-r6 kept, r0, r1, r3 free there) */
__attribute__((naked)) void Megas_KeepFormStub(void) {
    __asm__ volatile("push {lr}\n\tadds r0, r5, #0\n\tbl Megas_KeepForm\n\tadds r2, r0, #0\n\tpop {pc}\n");
}

/* ---- move screen ---- */
/* Whether this Pokémon may Mega Evolve now (Y and the touch button) */
u32 Megas_May(void *scd) {
    BattleMon *mon = SCD_MON(scd);
    void *main = SCD_MAIN(scd), *bag;
    if (!mon || !main || !SCD_PARTY(scd) || !MegasHere(main) || !StoneForm(mon)) return 0;
    bag = GetBagSave(main);
    return bag && BagSave_CheckAmount(bag, KEY_STONE, 1, 0) && !PartyHasMega((BattleParty *)SCD_PARTY(scd));
}

u32 Megas_MoveInit(s32 *seq, void *scd) {
    if (SCD_ACTION(scd)) *SCD_ACTION(scd) &= ~MEGA_BIT;
    return BtlvScd_MoveInit(seq, scd);
}

/* The sign that Mega Evolution is on: the four move panels (sub-screen BG palettes 9-12, which BtlvInput_DrawMoveTiles
 * loads with each move's type colours) glow, pulsing toward a Mega pink-violet, as long as it is on; Black 2's own
 * palette blend (PaletteFade_BlendPalettes: from the unfaded copy into the faded one, which the battle sends to VRAM
 * every frame). Off, or a move picked or Back: the panels' own colours again (fraction 0), at once, so no later screen
 * that uses these palettes inherits the glow. The pulse waits while a fade of that buffer runs (a button's flash). */
#define PALFADE_BUFFER_SUB_BG 1
#define MOVE_PANELS 0x1e00
#define MEGA_GLOW 0x7e9f                                    /* RGB 31, 20, 31 */
static void MegaGlow(u32 on, u32 force) {
    void *fade = BtlvEffect_GetPaletteFade();
    u32 t, f = 0;
    if (!fade) return;
    if (!force && (PaletteFade_GetActiveMask(fade) & (1 << PALFADE_BUFFER_SUB_BG))) return;
    if (on) {
        t = (u32)(OS_GetTick() >> 14) & 31;                 /* about 2 frames a step, 64 frames a pulse */
        f = 3 + (t < 16 ? t : 31 - t) / 3;                  /* 3..8 of 16 */
    }
    PaletteFade_BlendPalettes(fade, PALFADE_BUFFER_SUB_BG, MOVE_PANELS, f, MEGA_GLOW);
}

/* Y, or the touch button (megas_touch.c): Mega Evolution on or off for this Pokémon, when it may. 1 when switched */
u32 Megas_Toggle(void *scd) {
    u32 *action = SCD_ACTION(scd);
    if (!action || !Megas_May(scd)) return 0;
    *action ^= MEGA_BIT;
    GFL_SndSEPlay(*action & MEGA_BIT ? SE_ON : SE_OFF);
    MegaGlow(*action & MEGA_BIT, 1);
    return 1;
}

u32 Megas_MoveMain(s32 *seq, void *scd) {
    u32 *action = SCD_ACTION(scd), mega, done;
    if (!action) return BtlvScd_MoveMain(seq, scd);
    if (GCTX_HIDGetPressedKeys() & PAD_BUTTON_Y) Megas_Toggle(scd);
    mega = *action & MEGA_BIT;
    if (mega) MegaGlow(mega, 0);
    done = BtlvScd_MoveMain(seq, scd);
    if (done && mega) MegaGlow(0, 1);
    if (done && (*action & 0xf) == BATTLE_ACTION_FIGHT) *action |= mega;
    else if (!done) *action |= mega;
    return done;
}

/* The target screen (after the move screen in double and triple battles) writes the move's action again with its
 * target through BattleAction_SetFightParam, which clears the whole word: the Mega choice is kept across it. Backing
 * out goes through the move screen again (Megas_MoveInit clears the choice there). */
u32 Megas_TargetMain(s32 *seq, void *scd) {
    u32 *action = SCD_ACTION(scd), keep, done;
    if (!action) return BtlvScd_TargetMain(seq, scd);
    keep = *action & MEGA_BIT;
    done = BtlvScd_TargetMain(seq, scd);
    if (keep && (*action & 0xf) == BATTLE_ACTION_FIGHT) *action |= keep;
    return done;
}
