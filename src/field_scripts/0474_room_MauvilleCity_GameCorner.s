// MauvilleCity_GameCorner (zone 237): Sapphire's simple people and signs (as converter/gen_interiors.py makes them),
// plus people that turn back after their message (Common_Movement_FaceOriginalDirection), by the specials agent
// (b2tools/specials.py people). Messages: src/text/script/0302_room_MauvilleCity_GameCorner.txt
#include "asm/field_script.inc"
#include "hoenn.h"  // ch3b
#include "hoenn_trainers.h"  // ch3b
#include "hoenn_story.inc"  // ch3b
#include "common/secret_base_defs.inc"  // Secret Bases (notes/SECRET_BASES.md)
#include "scenes/ch3b_lib.inc"  // ch3b

    ScriptEntry Script_1
    ScriptEntry Script_2
    ScriptEntry GC_CoinsClerk       // 3: object 3  // story:
    ScriptEntry GC_PrizeCorner      // 4: objects 4 (dolls) and 9 (TMs)  // story:
    ScriptEntry GC_Girl             // 5: object 5 (the starter Doll)  // story:
    ScriptEntry GC_PokefanM         // 6: object 6  // story:
    ScriptEntry GC_OldMan           // 7: object 7  // story:
    ScriptEntry GC_Cook             // 8: object 8  // story:
    ScriptEntry GC_Man              // 9: object 10  // story:
    ScriptEntry GC_Maniac           // 10: object 11  // story:
    ScriptEntry GC_Woman            // 11: object 12  // story:
    ScriptEntry GC_SlotMachine      // 12: the twelve slot machines (SlotMachine0-11)  // story:
    ScriptEntry GC_Roulette         // 13: the two roulette tables (six tiles each: 1C407E, 1C40AC)  // story:
    ScriptEntriesEnd

Script_1:
    ActorsPauseAll
    WordSetPlayerName 0
    SEPlay SEQ_SE_MESSAGE
    ActorSetEyeToEye
    ParentActorMsg MSGFILE_SCRIPT, 0, 0, 0
    LastKeyWait
    ActorMsgClose
    FinishAllEvents
    ActorsUnpauseAll
    VMHalt

Script_2:
    ActorsPauseAll
    WordSetPlayerName 0
    SEPlay SEQ_SE_MESSAGE
    ActorSetEyeToEye
    ParentActorMsg MSGFILE_SCRIPT, 1, 0, 0
    LastKeyWait
    ActorMsgClose
    FinishAllEvents
    ActorsUnpauseAll
    VMHalt
    .balign 4, 0

// ---- story (chapter Ch3 part 3b, ch3b agent 2026-10-07: Sapphire data/maps/MauvilleCity_GameCorner/scripts.inc;
// generators must keep everything from this line on; entries above marked "// story:"). People and machines:
// data/story/ch3b.json (uid = Sapphire local id); text lines 2-19 of 0302 (0-1 are the generated people's).
// Black 2 has no Coins, no Slots and no Roulette (no coin count in its save, no coin/slot/roulette script command:
// external/pokebw2/tools/scripts/field_commands.json). The Game Corner keeps Sapphire's people and lines and plays
// nothing, as the Contest counters register nobody (decision 2026-10-07): the Coins clerk and the prize ladies greet
// you (and the clerk says you need a Coin Case when you have none), the machines say you cannot play without a Coin
// Case and do nothing with one, the 20 Coins of the Pokéfan (FLAG_RECEIVED_20_COINS) are never given. The girl's
// starter Doll is a decoration: given since v18.4 (notes/SECRET_BASES.md).
// The prize counter (user decision 2026-11-25, Discord: TM35 Flamethrower had no source): the two prize ladies sell
// Gen 3's prizes for money instead of Coins, at Gen 3's own coin rate, 20 Poké Dollars a Coin (COINS_PRICE_50 =
// 1000 for 50 Coins in both decomps). Their lists are pokeruby's and pokeemerald's MauvilleCity_GameCorner prize lists,
// the same in Ruby, Sapphire and Emerald (MULTI_GAME_CORNER_DOLLS / _TMS): object 4 the three starter Dolls, 1,000
// Coins each; object 9 TM32 1,500, TM29 3,500, TM35 / TM24 / TM13 4,000 Coins (Black 2's TMs of those numbers teach
// the same moves). As Gen 3: a menu with the money box, "So your choice is ...?", the bag / decoration room checks,
// no jingle, back to the menu. Not Gen 3: no Coin Case needed, and a TM the Bag already holds is not sold again (Black
// 2's TMs never run out). MoneyCheck / MoneySub read a u16 (ov012 ScriptReadAny), so a price over 65,535 is checked
// and paid in two halves (GC_P1 + GC_P2). b2tools/gen_docs.py (tms_page) reads GC_COIN_PRICE and the GC_PRIZE_ lines.
#define T_ThisIsGameCorner 2
#define T_NeedCoinCase 3
#define T_ExchangeForPrizes 4
#define T_TwoDolls 5
#define T_NoRoomTreecko 6
#define T_NoRoomTorchic 7
#define T_NoRoomMudkip 8
#define T_WantItNotNow 9
#define T_DontBeNegative 10
#define T_CantWinJackpot 11
#define T_NeedCoinCaseNextDoor 12
#define T_SomethingForEveryone 13
#define T_RouletteRates 14
#define T_LoseTrackOfTime 15
#define T_UpTo3Coins 16
#define T_StopOn7 17
#define T_SlotsInfo 18
#define T_CantPlayNoCase 19
#define T_WhichPrize 20
#define T_MenuTreecko 21
#define T_MenuTorchic 22
#define T_MenuMudkip 23
#define T_MenuExit 24
#define T_MenuTM32 25
#define T_MenuTM29 26
#define T_MenuTM35 27
#define T_MenuTM24 28
#define T_MenuTM13 29
#define T_ChoiceDoll 30
#define T_ChoiceTM 31
#define T_SendToPC 32
#define T_HereYouGo 33
#define T_NotEnoughMoney 34
#define T_OhIsThatSo 35
#define T_BagFull 36
#define T_NoRoomDoll 37
#define T_HaveTM 38

#define GC_COIN_PRICE 20                // Poké Dollars a Coin (Gen 3: 50 Coins for 1,000)
#define GC_PRIZE_TREECKO_DOLL 1000      // the prizes in Coins: price = Coins x GC_COIN_PRICE (the menu lines say it)
#define GC_PRIZE_TORCHIC_DOLL 1000
#define GC_PRIZE_MUDKIP_DOLL 1000
#define GC_PRIZE_TM32 1500
#define GC_PRIZE_TM29 3500
#define GC_PRIZE_TM35 4000
#define GC_PRIZE_TM24 4000
#define GC_PRIZE_TM13 4000
#define GC_TM_LADY 9                    // object 9 (PrizeCornerTMs); object 4 (PrizeCornerDolls) runs the same script
#define GC_SEL C3B_SEL
#define GC_ITEM C3B_X                   // the TM's item id or the Doll's decoration id
#define GC_P1 C3B_Z                     // the price: GC_P1 + GC_P2 (each at most 65,535)
#define GC_P2 C3B_B
#define GC_RES C3B_A

GC_CoinsClerk:                     // MauvilleCity_GameCorner_EventScript_CoinsClerk
    c3_talk
    h_msgbox T_ThisIsGameCorner     // This is Mauville Game Corner.
    h_checkitem ITEM_COIN_CASE, 1, C3B_A
    h_goto_if_eq C3B_A, 1, L_GC_End
    h_msgbox T_NeedCoinCase         // Okay, you wanted some Coins for the games? But you don't have a Coin Case ...
L_GC_End:
    h_release

GC_PrizeCorner:                     // MauvilleCity_GameCorner_EventScript_PrizeCornerDolls / PrizeCornerTMs
    c3_talk
    h_msgbox T_ExchangeForPrizes    // Welcome. You can buy our prizes with money here, instead of Coins.
    ActorGetGPos GC_TM_LADY, C3B_X, C3B_Z   // which lady: the player stands in front of her (across the counter)
    PlayerGetGPos C3B_A, C3B_B
    MoneyWinDisp 10, 21             // showcoinsbox 0, 0 (the money instead): bottom left, as the ladies' balloon is
                                   // at the top (they stand above the player) and covers rows 0-5 (tested 2026-11-25)
    h_goto_if_eq_var C3B_A, C3B_X, L_GC_TMMenu
L_GC_DollMenu:                      // ..._ChooseDollPrizeMessage / _ReturnToChooseDollPrize (multichoice DOLLS)
    ParentActorMsg MSGFILE_SCRIPT, T_WhichPrize, 0, 0      // Which prize would you like?
    ListMenu_AnchorTopRight 31, 7, 0, 1, GC_SEL     // below the top balloon (row 5 was under it)
    ListMenuAdd T_MenuTreecko, 65535, 1
    ListMenuAdd T_MenuTorchic, 65535, 2
    ListMenuAdd T_MenuMudkip, 65535, 3
    ListMenuAdd T_MenuExit, 65535, 0
    ListMenuShow
    WorkSetConst GC_ITEM, 88        // DECOR_TREECKO_DOLL
    WorkSetConst GC_P1, (GC_PRIZE_TREECKO_DOLL*GC_COIN_PRICE)
    h_goto_if_eq GC_SEL, 1, L_GC_Doll
    WorkSetConst GC_ITEM, 89        // DECOR_TORCHIC_DOLL
    WorkSetConst GC_P1, (GC_PRIZE_TORCHIC_DOLL*GC_COIN_PRICE)
    h_goto_if_eq GC_SEL, 2, L_GC_Doll
    WorkSetConst GC_ITEM, 90        // DECOR_MUDKIP_DOLL
    WorkSetConst GC_P1, (GC_PRIZE_MUDKIP_DOLL*GC_COIN_PRICE)
    h_goto_if_eq GC_SEL, 3, L_GC_Doll
    VMJump L_GC_Cancel              // EXIT or B: ..._CancelDollSelect
L_GC_Doll:                          // ..._ConfirmDollPrize, _BuyTreeckoDoll ...
    WorkSetConst GC_P2, 0
    VMStackPush 0x8010
    WorkSet 0x8010, GC_ITEM         // bufferdecorationname: word 0 (SB_W_ARG = 0x8010)
    SBCmd SB_OP_WORD, 0
    SBCmd SB_OP_UNLOAD, 0
    VMStackPop 0x8010
    h_yesno T_ChoiceDoll, GC_SEL    // So your choice is the {doll}?
    h_goto_if_no GC_SEL, L_GC_Cancel
    VMCall Sub_GC_CheckMoney        // checkcoins + goto_if_lt ..._NotEnoughCoinsForDoll
    h_goto_if_eq GC_RES, 0, L_GC_DollPoor
    VMStackPush 0x8010              // checkdecorspace
    VMStackPush 0x8012
    WorkSet 0x8010, GC_ITEM
    RTCallGlobal SB_GLOBAL_HAS_ROOM
    WorkSet GC_RES, 0x8012
    VMStackPop 0x8012
    VMStackPop 0x8010
    h_goto_if_eq GC_RES, 0, L_GC_DollNoRoom
    VMCall Sub_GC_Pay               // removecoins (the money), updatecoinsbox
    VMStackPush 0x8010              // adddecoration: into the PC, no jingle
    VMStackPush 0x8012
    WorkSet 0x8010, GC_ITEM
    SBCmd SB_OP_GIVE, 0
    SBCmd SB_OP_UNLOAD, 0
    VMStackPop 0x8012
    VMStackPop 0x8010
    h_playse SE_SHOP
    h_msgbox T_SendToPC             // Thank you! We'll send it to your PC at home.
    VMJump L_GC_DollMenu
L_GC_DollPoor:                      // ..._NotEnoughCoinsForDoll
    h_msgbox T_NotEnoughMoney
    VMJump L_GC_DollMenu
L_GC_DollNoRoom:                    // ..._NoRoomForDoll: Common_EventScript_NoRoomForDecor
    h_msgbox T_NoRoomDoll
    VMJump L_GC_DollMenu

L_GC_TMMenu:                        // ..._ChooseTMPrizeMessage / _ReturnToChooseTMPrize (multichoice TMS)
    ParentActorMsg MSGFILE_SCRIPT, T_WhichPrize, 0, 0
    ListMenu_AnchorTopRight 31, 7, 0, 1, GC_SEL     // below the top balloon (row 5 was under it)
    ListMenuAdd T_MenuTM32, 65535, 1
    ListMenuAdd T_MenuTM29, 65535, 2
    ListMenuAdd T_MenuTM35, 65535, 3
    ListMenuAdd T_MenuTM24, 65535, 4
    ListMenuAdd T_MenuTM13, 65535, 5
    ListMenuAdd T_MenuExit, 65535, 0
    ListMenuShow
    WorkSetConst GC_ITEM, ITEM_TM32     // Double Team
    WorkSetConst GC_P1, (GC_PRIZE_TM32*GC_COIN_PRICE)
    WorkSetConst GC_P2, 0
    h_goto_if_eq GC_SEL, 1, L_GC_TM
    WorkSetConst GC_ITEM, ITEM_TM29     // Psychic
    WorkSetConst GC_P1, (GC_PRIZE_TM29*GC_COIN_PRICE/2)
    WorkSetConst GC_P2, (GC_PRIZE_TM29*GC_COIN_PRICE/2)
    h_goto_if_eq GC_SEL, 2, L_GC_TM
    WorkSetConst GC_ITEM, ITEM_TM35     // Flamethrower
    WorkSetConst GC_P1, (GC_PRIZE_TM35*GC_COIN_PRICE/2)
    WorkSetConst GC_P2, (GC_PRIZE_TM35*GC_COIN_PRICE/2)
    h_goto_if_eq GC_SEL, 3, L_GC_TM
    WorkSetConst GC_ITEM, ITEM_TM24     // Thunderbolt
    WorkSetConst GC_P1, (GC_PRIZE_TM24*GC_COIN_PRICE/2)
    WorkSetConst GC_P2, (GC_PRIZE_TM24*GC_COIN_PRICE/2)
    h_goto_if_eq GC_SEL, 4, L_GC_TM
    WorkSetConst GC_ITEM, ITEM_TM13     // Ice Beam
    WorkSetConst GC_P1, (GC_PRIZE_TM13*GC_COIN_PRICE/2)
    WorkSetConst GC_P2, (GC_PRIZE_TM13*GC_COIN_PRICE/2)
    h_goto_if_eq GC_SEL, 5, L_GC_TM
    VMJump L_GC_Cancel              // EXIT or B: ..._CancelTMSelect
L_GC_TM:                            // ..._ConfirmTMPrize, _BuyTMDoubleTeam ...
    WordSetItemName 0, GC_ITEM      // BufferTMHMMoveName: "the TM35 Flamethrower"
    WordSetTMMoveName 1, GC_ITEM
    h_yesno T_ChoiceTM, GC_SEL      // So your choice is the {TM} {move}?
    h_goto_if_no GC_SEL, L_GC_Cancel
    h_checkitem GC_ITEM, 1, GC_RES  // (not Gen 3: a TM the Bag holds is not sold twice)
    h_goto_if_eq GC_RES, 1, L_GC_HaveTM
    VMCall Sub_GC_CheckMoney        // checkcoins + goto_if_lt ..._NotEnoughCoinsForTM
    h_goto_if_eq GC_RES, 0, L_GC_TMPoor
    ItemCheckSpace GC_ITEM, 1, GC_RES   // checkitemspace
    h_goto_if_eq GC_RES, 0, L_GC_BagFull
    VMCall Sub_GC_Pay               // removecoins (the money), updatecoinsbox
    ItemAdd GC_ITEM, 1, GC_RES      // additem: no jingle, as Gen 3
    h_playse SE_SHOP
    h_msgbox T_HereYouGo            // Here you go!
    VMJump L_GC_TMMenu
L_GC_TMPoor:                        // ..._NotEnoughCoinsForTM
    h_msgbox T_NotEnoughMoney
    VMJump L_GC_TMMenu
L_GC_BagFull:                       // ..._NoRoomForTM: Common_EventScript_BagIsFull
    h_msgbox T_BagFull
    VMJump L_GC_TMMenu
L_GC_HaveTM:
    h_msgbox T_HaveTM
    VMJump L_GC_TMMenu
L_GC_Cancel:                        // ..._CancelDollSelect / _CancelTMSelect: hidecoinsbox
    h_msgbox T_OhIsThatSo           // Oh, is that so? You need to save some money before coming back here.
    MoneyWinClose
    h_release

Sub_GC_CheckMoney:                  // GC_RES = 1 when the money covers GC_P1 + GC_P2 (each a u16 for MoneyCheck)
    MoneyCheck GC_RES, GC_P1
    h_goto_if_eq GC_RES, 0, L_GC_CheckEnd
    h_goto_if_eq GC_P2, 0, L_GC_CheckEnd
    MoneySub GC_P1                  // the second half is checked with the first taken, which is put back at once
    MoneyCheck GC_RES, GC_P2
    MoneyAdd GC_P1
L_GC_CheckEnd:
    VMReturn
Sub_GC_Pay:
    MoneySub GC_P1
    MoneySub GC_P2
    MoneyWinUpdate
    VMReturn

GC_Girl:                            // MauvilleCity_GameCorner_EventScript_Girl
    c3_talk
    h_goto_if_set FLAG_RECEIVED_STARTER_DOLL, L_GC_GirlReceived
    h_yesno T_TwoDolls, C3B_A       // I made a mistake and got two of the same Dolls. Would you like one of them?
    h_goto_if_no C3B_A, L_GC_GirlDecline
    h_goto_if_eq VAR_STARTER_MON, 1, L_GC_TorchicDoll
    h_goto_if_eq VAR_STARTER_MON, 2, L_GC_MudkipDoll
    sb_checkdecorspace 88, C3B_A    // checkdecorspace DECOR_TREECKO_DOLL
    h_goto_if_eq C3B_A, 0, L_GC_NoRoomTreecko
    h_closemessage
    sb_givedecoration 88, C3B_A
    h_setflag FLAG_RECEIVED_STARTER_DOLL
    h_release
L_GC_NoRoomTreecko:
    h_msgbox T_NoRoomTreecko        // Common_EventScript_NoRoomForDecor
    VMJump L_GC_GirlNotNow
L_GC_TorchicDoll:
    sb_checkdecorspace 89, C3B_A    // DECOR_TORCHIC_DOLL
    h_goto_if_eq C3B_A, 0, L_GC_NoRoomTorchic
    h_closemessage
    sb_givedecoration 89, C3B_A
    h_setflag FLAG_RECEIVED_STARTER_DOLL
    h_release
L_GC_NoRoomTorchic:
    h_msgbox T_NoRoomTorchic
    VMJump L_GC_GirlNotNow
L_GC_MudkipDoll:
    sb_checkdecorspace 90, C3B_A    // DECOR_MUDKIP_DOLL
    h_goto_if_eq C3B_A, 0, L_GC_NoRoomMudkip
    h_closemessage
    sb_givedecoration 90, C3B_A
    h_setflag FLAG_RECEIVED_STARTER_DOLL
    h_release
L_GC_NoRoomMudkip:
    h_msgbox T_NoRoomMudkip
L_GC_GirlNotNow:                    // MauvilleCity_GameCorner_EventScript_NoRoomForStarterDoll
    h_msgbox T_WantItNotNow         // Huh? You want it, but not right now?
    h_release
L_GC_GirlDecline:
    h_msgbox T_DontBeNegative       // Oh, don't be so negative! You can have this!
    h_release
L_GC_GirlReceived:
    h_msgbox T_CantWinJackpot
    h_release

// the people at the machines turn back to them after talking (MauvilleCity_GameCorner_EventScript_NPCReturnToSlots)
GC_PokefanM:                        // MauvilleCity_GameCorner_EventScript_PokefanM (object 6, FACE_DOWN)
    c3_talk
    h_checkitem ITEM_COIN_CASE, 1, C3B_A
    h_goto_if_eq C3B_A, 1, L_GC_PokefanMNormal
    h_msgbox T_NeedCoinCaseNextDoor // Hey, kid, if you want to play here, you need a Coin Case. ...
    VMJump L_GC_PokefanMBack
L_GC_PokefanMNormal:                // (the 20 Coins: no Coins in Black 2)
    h_msgbox T_SomethingForEveryone // Mauville has something for everyone. For me, it's the Game Corner.
L_GC_PokefanMBack:
    ActorMsgClose
    h_turnobject 6, 1
    h_release
GC_OldMan:                          // object 7, FACE_LEFT
    c3_say_turn_back T_RouletteRates, 7, 2
GC_Cook:                            // object 8, FACE_RIGHT
    c3_say_turn_back T_LoseTrackOfTime, 8, 3
GC_Man:                             // object 10, FACE_RIGHT
    c3_say_turn_back T_UpTo3Coins, 10, 3
GC_Maniac:                          // object 11, FACE_LEFT
    c3_say_turn_back T_StopOn7, 11, 2
GC_Woman:                           // object 12, FACE_LEFT
    c3_say_turn_back T_SlotsInfo, 12, 2

GC_SlotMachine:                     // MauvilleCity_GameCorner_EventScript_SlotMachine0-11 (lockall; playslotmachine)
GC_Roulette:                        // MauvilleCity_GameCorner_EventScript_1C407E / 1C40AC (playroulette)
    h_lock
    h_checkitem ITEM_COIN_CASE, 1, C3B_A
    h_goto_if_eq C3B_A, 1, L_GC_MachineEnd
    SEPlay SEQ_SE_MESSAGE
    h_msgbox_info T_CantPlayNoCase  // MauvilleCity_GameCorner_EventScript_NoCoinCase
    h_closemessage
L_GC_MachineEnd:
    h_release
    .balign 4, 0
