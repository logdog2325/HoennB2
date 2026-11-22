// Map scripts of SootopolisCity_Gym_1F (zone 23), chapter Ch10: ON_TRANSITION = zone init = script 2 (VAR_ICE_STEP_COUNT 1, the ice rows cleared). ---- story
#include "asm/field_script.inc"
#include "hoenn.h"

    MapScript 2, 2
    MapScript 3, 2                          // (visuals 2026-11-22) field load / return: GY_Init's second half puts the
    MapScript 4, 2                          // cracked ice and the opened stairs back (Gen 3's ON_LOAD)
    MapScriptsEnd
    .balign 4, 0
