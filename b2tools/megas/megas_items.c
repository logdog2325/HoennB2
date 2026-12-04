/* Items past Black 2's last (638): the Mega Stones 639-ITEM_LAST_NEW (shared module b2tools/megas/; written by the
 * SisterProjectA session, its notes/MEGAS.md "Item numbers"; megas_core.py has the sites). Linked in main RAM (SisterProjectA's
 * main-RAM area, HoennB2's Frontier code area), after which megas_core.py puts its tables (the
 * item pockets, the item icons, the bag's name order, each Black 2's own with the stones added) and points Black 2's
 * words at them. Here: the small changes where a table cannot grow. Our own code against the pokebw2 decomp.
 *
 * The bag's Free Space keeps a bit per item in the save (BagSave.freeSpace[21], items 0-671), and the bag keeps a byte
 * per item (BagItemList.inBag[639], inside ItemMenuWork): neither can grow without moving save or heap data, so the
 * Mega Stones never go to the Free Space (the bag offers no "Free Space" for them) and are left out of inBag:
 *   MegaItems_FreeSpaceBit  replaces BagSave_IsItemFreeSpaceBit: an item past 638 is never in the Free Space
 *   MegaItems_OwnedStub     BagSave_GetOwnedItemFlags' loop: an item past 638 writes inBag[0] (unused) instead
 *   MegaItems_InBagStub     BagItemList_CountShown's pocket loop: an item past 638 counts as in the bag (it is: the loop
 *                           walks the pocket's own slots)
 *   MegaItems_ActionStub    ItemMenu_GetItemActions: no "Free Space" action for an item past 638
 * The shop (never sells a stone now, but may later):
 *   MegaItems_ShopIconStub  ShopUI_LoadItemSprite's "item <= 638" -> ITEM_LAST_NEW (its register keeps 638 for other
 *                           uses)
 *   MegaItems_ShopDescStub  ShopUI_PrintDescription's 638 -> ITEM_LAST_NEW
 * megas_config.h: ITEM_LAST_NEW (685 in both games), as ITEM_LAST_NEW_HI * 4 + ITEM_LAST_NEW_LO for the stubs' movs /
 * lsls / adds. */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned int u32;

#include "megas_config.h"

#define ITEM_LAST_B2 638
#define BAG_FREE_SPACE 0x998                /* BagSave.freeSpace */
#define S_(x) #x
#define S(x) S_(x)
#define LAST_NEW(r) "movs " r ", #" S(ITEM_LAST_NEW_HI) "\n\tlsls " r ", " r ", #2\n\tadds " r ", #" S(ITEM_LAST_NEW_LO) "\n"
_Static_assert(ITEM_LAST_NEW_HI * 4 + ITEM_LAST_NEW_LO == ITEM_LAST_NEW && ITEM_LAST_NEW_HI < 256, "ITEM_LAST_NEW");

u32 MegaItems_FreeSpaceBit(const u32 *bag, u32 item) {
    item &= 0xffff;
    if (item > ITEM_LAST_B2) return 0;
    return (bag[BAG_FREE_SPACE / 4 + (item >> 5)] >> (item & 31)) & 1;
}

/* r1 = item; inBag[r1] is written next (strb r4, [r5, r1]); r3 free */
__attribute__((naked)) void MegaItems_OwnedStub(void) {
    __asm__ volatile("movs r3, #0x9f\n\tlsls r3, r3, #2\n\tadds r3, #2\n\tcmp r1, r3\n\tbls 1f\n\tmovs r1, #0\n"
                     "1:\n\tbx lr\n");
}

/* r1 = item (kept), r5 = list, r0 = offset of inBag; -> r0 = inBag[item]; r2 free */
__attribute__((naked)) void MegaItems_InBagStub(void) {
    __asm__ volatile("movs r2, #0x9f\n\tlsls r2, r2, #2\n\tadds r2, #2\n\tcmp r1, r2\n\tbhi 1f\n"
                     "\tadds r2, r5, r1\n\tldrb r0, [r2, r0]\n\tbx lr\n1:\n\tmovs r0, #1\n\tbx lr\n");
}

/* r0 = actions[3] (8 = Free Space), r4 = actions, r6 = the slot (BagItem *); does `strb r0, [r4, #3]; movs r0, #10` */
__attribute__((naked)) void MegaItems_ActionStub(void) {
    __asm__ volatile("ldrh r1, [r6]\n\tmovs r2, #0x9f\n\tlsls r2, r2, #2\n\tadds r2, #2\n\tcmp r1, r2\n\tbls 1f\n"
                     "\tcmp r0, #8\n\tbne 1f\n\tmovs r0, #0xff\n1:\n\tstrb r0, [r4, #3]\n\tmovs r0, #10\n\tbx lr\n");
}

/* does `adds r6, r1, #0; adds r5, r0, #0`, then compares the item (r6) with the last item; bhi follows */
__attribute__((naked)) void MegaItems_ShopIconStub(void) {
    __asm__ volatile("adds r6, r1, #0\n\tadds r5, r0, #0\n\t" LAST_NEW("r0") "\tcmp r6, r0\n\tbx lr\n");
}

/* r0 = the last item (ITEM_LAST_NEW), as `adds r0, r4, #0; adds r0, #0xde` gave 638 */
__attribute__((naked)) void MegaItems_ShopDescStub(void) {
    __asm__ volatile(LAST_NEW("r0") "\tbx lr\n");
}

/* ---- The Mega Stones as one block at the bottom of the Items pocket, in Pokedex order (the user, 2026-12-03), whatever
 * order they were picked up, moved or sorted in. One pass, MegaItems_Settle, after every change of the pocket's order:
 *   MegaItems_AddItemCore   both calls of BagSave_AddItemCore (BagSave_AddItem: every item the player gets;
 *                           BagSave_AddItemAsFirst): the item is added, the pocket settled, its slot found again
 *   MegaItems_CopyPocket    the bag menu's write-backs (an item moved by hand; ItemMenu_SortByType/Name/Number/Count
 *   MegaItems_CopyPocketRaw all end in BagSave_CopyPocketRaw(..., FALSE)); a read (load = TRUE) is left alone
 *   MegaItems_ForceItemAsLast BagItemList_Remove's call (an item back from the Free Space goes last: above the stones)
 * Settle keeps every other item in its order, then the stones by STONE_ORDER, then the empty slots.
 * megas_config.h: STONE_ORDER (the stone items, species then form), N_STONES. */
typedef struct { u16 item, count; } BagItem;
#define BagSave_GetPocketPtr    ((u32 (*)(void *, u32, BagItem **, u32 *))0x020080FD)
#define BagSave_AddItemCore     ((BagItem *(*)(void *, u32, int))0x0200824D)
#define BagSave_CopyPocket      ((void (*)(void *, BagItem *, u32, u32))0x02007FE9)
#define BagSave_CopyPocketRaw   ((void (*)(void *, BagItem *, u32, u32))0x02008075)
#define BagSave_ForceItemAsLast ((void (*)(void *, u32))0x020085E1)
#define BAG_POCKET_ITEMS 0

static const u16 kStoneOrder[N_STONES] = STONE_ORDER;

static u32 StoneRank(u32 item) {
    for (u32 i = 0; i < N_STONES; i++)
        if (kStoneOrder[i] == item) return i + 1;
    return 0;
}

void MegaItems_Settle(void *bag) {
    BagItem *items, stones[N_STONES];
    u32 max, n = 0, k = 0, i, j;
    BagSave_GetPocketPtr(bag, BAG_POCKET_ITEMS, &items, &max);
    for (i = 0; i < max; i++) {
        BagItem it = items[i];
        if (it.item == 0 || it.count == 0) continue;
        if (StoneRank(it.item) && k < N_STONES) { stones[k++] = it; continue; }
        items[n++] = it;
    }
    for (i = 1; i < k; i++)                                     /* insertion sort by rank */
        for (j = i; j > 0 && StoneRank(stones[j - 1].item) > StoneRank(stones[j].item); j--) {
            BagItem t = stones[j]; stones[j] = stones[j - 1]; stones[j - 1] = t;
        }
    for (i = 0; i < k; i++) items[n++] = stones[i];
    for (; n < max; n++) { items[n].item = 0; items[n].count = 0; }
}

BagItem *MegaItems_AddItemCore(void *bag, u32 item, int count) {
    BagItem *slot = BagSave_AddItemCore(bag, item, count), *items;
    u32 max, i;
    if (!slot) return slot;
    MegaItems_Settle(bag);
    BagSave_GetPocketPtr(bag, BAG_POCKET_ITEMS, &items, &max);
    if (slot >= items && slot < items + max)                    /* an Items pocket item: where it is now */
        for (i = 0; i < max; i++)
            if (items[i].item == (item & 0xffff)) return &items[i];
    return slot;
}

/* Only the bag menu's hand move calls this with load = FALSE (ItemMenu_StateMoveItem: A/SELECT and the touch release),
 * with items = ItemMenuWork.items (+0x24). The stones settle in the save; then the list is drawn again from the save
 * at once (movingItem cleared first, as that state does right after; ItemMenu_RedrawList), so the stones jump to the
 * bottom on screen, not only when the bag opens again. The sorts need nothing more: their "Sorted" message redraws
 * the list from the save when it closes. */
#define ITEMMENU_ITEMS 0x24
#define ITEMMENU_MOVING 0x83c                                   /* ItemMenuWork.movingItem (ov142 0x02199f68) */
#define ItemMenu_RedrawList ((void (*)(void *))0x021998DD)     /* ov142 */
void MegaItems_CopyPocket(void *bag, BagItem *items, u32 pocket, u32 load) {
    BagSave_CopyPocket(bag, items, pocket, load);
    if (!load && pocket == BAG_POCKET_ITEMS) {
        u8 *work = (u8 *)items - ITEMMENU_ITEMS;
        MegaItems_Settle(bag);
        *(u32 *)(work + ITEMMENU_MOVING) = 0;
        ItemMenu_RedrawList(work);
    }
}

void MegaItems_CopyPocketRaw(void *bag, BagItem *items, u32 pocket, u32 load) {
    BagSave_CopyPocketRaw(bag, items, pocket, load);
    if (!load && pocket == BAG_POCKET_ITEMS) MegaItems_Settle(bag);
}

void MegaItems_ForceItemAsLast(void *bag, u32 item) {
    BagSave_ForceItemAsLast(bag, item);
    MegaItems_Settle(bag);
}
