/* The Mega touch button on the move screen (the shared module, b2tools/megas/; megas_touch.py draws it and checks the
 * ROM's data; megas_core.py has the sites). SisterProjectB's (its src/code/touch_buttons.c, notes/MEGAS_ZMOVES.md section 8),
 * its Mega part only, written here against Black 2's addresses (the decomp's names; b2_us) as megas.c is.
 *
 * One button, in the bottom left corner of the move screen (the mirror of the Back button): shown when this Pokémon
 * may Mega Evolve (megas.c Megas_May). Nothing is decided here: a tap calls Megas_Toggle, what Y calls, and the button
 * is lit while the Mega bit of the BattleAction is set, whoever set it (so it stays in step with Y).
 *
 * The button is a bitmap window of its own on the lower screen's text layer (BG 6, which does not scroll), with
 * lower-screen BG palette 14 (zero in Black 2's palette file, used by none of its move and target maps). It is made
 * when the move screen has come to rest and freed when a move or Back is picked, and by any change of the lower screen
 * (TB_ClearScreen: the target screen of a double battle, the command screen, ...), so it never outlives the screen it
 * was made on.
 *
 *   TB_MoveInit     the move screen's first pointer (ov169 BtlvScd_StartMoveSelect's literal), in front of megas.c's:
 *                   a new move screen, nothing decided.
 *   TB_MoveMain     its second: shows the button once the screen is at rest, reads the tap, calls Megas_MoveMain (Y is
 *                   read there), then gives the button the look of the Mega bit.
 *   TB_ClearScreen  ov168 BtlvInput_SetScreen's `bl BtlvInput_ClearScreen`: the button goes, then Black 2's.
 *
 * Not shown in a triple battle (the Shift button is in that corner) nor in a rotation battle (its own screens: Black 2's
 * other ClearScreen call, BtlvInput_RotationSwitchTask, is left alone); Y works as before there.
 * State in .bss (the code area is RAM; zeros in the image). -D from megas_core.py: NEXT_MOVE_INIT, NEXT_MOVE_MAIN
 * (megas.c Megas_MoveInit / Megas_MoveMain), MEGAS_MAY, MEGAS_TOGGLE. */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned int u32;
typedef int s32;

#include "megas_touch_data.h"

#define FN(type, addr) ((type)((addr) | 1))
/* arm9 */
#define BmpWin_CreateDynamic      FN(void *(*)(u8, u8, u8, u8, u8, u8, u8), 0x020480c0)
#define BmpWin_Free               FN(void (*)(void *), 0x02048210)
#define BmpWin_FlushChar          FN(void (*)(void *), 0x02048244)
#define BmpWin_FlushMap           FN(void (*)(void *), 0x0204826c)
#define BmpWin_GetBitmap          FN(void *(*)(void *), 0x020484f4)
#define GFL_BitmapGetPixelData    FN(u8 *(*)(void *), 0x02046ef4)
#define GFL_BGSysLoadScr          FN(void (*)(u8), 0x02044f90)
#define GFL_BGSysFillScrArea      FN(void (*)(u8, u16, u8, u8, u8, u8, u8), 0x02045604)
#define PaletteFade_LoadData      FN(void (*)(void *, const void *, u32, u16, u16), 0x02026e64)
#define PaletteFade_GetActiveMask FN(u32 (*)(void *), 0x02027780)
#define GFL_HIDGetTouchPressedRect FN(u32 (*)(const void *), 0x0203da0c)
/* ov167 (battle) */
#define BtlSetup_GetBattleStyle   FN(u32 (*)(void *), 0x0219bd80)
/* ov168 (battle view) */
#define BtlvInput_ClearScreen     FN(void (*)(void *), 0x021ee240)
/* megas.c (its addresses, from megas_core.py) */
#define Next_MoveInit             FN(u32 (*)(s32 *, void *), NEXT_MOVE_INIT)
#define Next_MoveMain             FN(u32 (*)(s32 *, void *), NEXT_MOVE_MAIN)
#define Megas_May                 FN(u32 (*)(void *), MEGAS_MAY)
#define Megas_Toggle              FN(u32 (*)(void *), MEGAS_TOGGLE)

#define MEGA_BIT (1u << 28)     /* megas.c's */
#define LOWER_TEXT_BG 6
#define PALFADE_SUB_BG 1
#define BTL_STYLE_TRIPLE 2
#define BTL_STYLE_ROTATION 3
#define TOUCH_RECT_END 0xff

/* BtlvScd (btlv_scd.c, as megas.c reads it) and BtlvInput (btlv_input.c) */
#define SCD_ACTION(s)  (*(u32 **)((u8 *)(s) + 0x70))
#define SCD_MAIN(s)    (*(void **)((u8 *)(s) + 0xac))
#define SCD_INPUT(s)   (*(void **)((u8 *)(s) + 0xbc))
#define IN_FADE(w)     (*(void **)((u8 *)(w) + 0x64))
#define IN_BUSY(w)     (*(u32 *)((u8 *)(w) + 0x68) & 1)

static struct {
    void *window;               /* the button on screen, or NULL */
    u8 mega;                    /* this move screen shows the button */
    u8 lit;
    u8 decided;                 /* `mega` is this move screen's */
    u8 pad;
} st;

typedef struct { u8 top, bottom, left, right; } TouchRect;
static const TouchRect kRect[2] = {
    { TB_TILE_Y * 8, (TB_TILE_Y + TB_TILES_H) * 8, TB_TILE_X * 8, (TB_TILE_X + TB_TILES_W) * 8 },
    { TOUCH_RECT_END, 0, 0, 0 },
};

static void Look(void *fade, u32 lit) {
    PaletteFade_LoadData(fade, kPalettes[lit ? 1 : 0], PALFADE_SUB_BG, TB_PALETTE * 16, 0x20);
    st.lit = lit;
}

static void Show(void *fade, u32 lit) {
    void *w = BmpWin_CreateDynamic(LOWER_TEXT_BG, TB_TILE_X, TB_TILE_Y, TB_TILES_W, TB_TILES_H, TB_PALETTE, 1);
    void *bmp;
    u8 *dst;
    u32 i;

    if (w == 0) return;
    bmp = BmpWin_GetBitmap(w);
    dst = bmp ? GFL_BitmapGetPixelData(bmp) : 0;
    if (dst == 0) { BmpWin_Free(w); return; }
    for (i = 0; i < sizeof(kTiles); i++) dst[i] = kTiles[i];
    st.window = w;
    Look(fade, lit);
    BmpWin_FlushChar(w);
    BmpWin_FlushMap(w);
    GFL_BGSysLoadScr(LOWER_TEXT_BG);
}

static void Hide(void) {
    void *w = st.window;
    if (w == 0) return;
    st.window = 0;
    /* the layer's blank character is 0x3ff (BtlvInput_CreateBGs fills it with that) */
    GFL_BGSysFillScrArea(LOWER_TEXT_BG, 0x3ff, TB_TILE_X, TB_TILE_Y, TB_TILES_W, TB_TILES_H, 0);
    GFL_BGSysLoadScr(LOWER_TEXT_BG);
    BmpWin_Free(w);
}

void TB_ClearScreen(void *work) {
    Hide();
    BtlvInput_ClearScreen(work);
}

u32 TB_MoveInit(s32 *seq, void *scd) {
    st.decided = 0;
    return Next_MoveInit(seq, scd);
}

u32 TB_MoveMain(s32 *seq, void *scd) {
    void *in = SCD_INPUT(scd), *main = SCD_MAIN(scd), *fade = in ? IN_FADE(in) : 0;
    u32 *action = SCD_ACTION(scd), style, done;
    u32 rest = in && fade && action && main && !IN_BUSY(in) && PaletteFade_GetActiveMask(fade) == 0;

    if (rest && !st.decided) {
        st.decided = 1;
        style = BtlSetup_GetBattleStyle(main);
        st.mega = style != BTL_STYLE_TRIPLE && style != BTL_STYLE_ROTATION && Megas_May(scd);
        if (st.mega && st.window == 0) Show(fade, (*action & MEGA_BIT) != 0);
    }
    if (rest && st.window != 0 && GFL_HIDGetTouchPressedRect(kRect) == 0) Megas_Toggle(scd);
    done = Next_MoveMain(seq, scd);
    if (done) st.decided = 0;       /* (Black 2 may resume this move screen without MoveInit: a refused move) */
    if (st.window != 0) {
        if (done) Hide();
        else if (action && fade && ((*action & MEGA_BIT) != 0) != st.lit) Look(fade, !st.lit);
    }
    return done;
}
