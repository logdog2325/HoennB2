/* Weather lines keep their people (map_polish 2026-11-22; notes/MAP_POLISH.md point 4, user decision 2026-11-22).
 * Compiled and placed in ITCM by b2tools/patches/zone_keep_people.py, which has the findings.
 *
 * Black 2 swaps zone the moment the player's tile is in another zone (ov036 Field_SwapZoneByMatrix) and deletes every
 * actor, then spawns the new zone's people (their sprites load over the next frames). Hoenn's fixed-weather parts
 * (patches/fixed_weather.py) are copies of their map's zone with their own weather and the SAME entity file, so on
 * Routes 123, 119, 113 and 111, Jagged Pass, Mt. Pyre and Emerald's Safari Zone the same people and berry trees
 * vanished and came back about a second later at their starting spots. Here, when the new zone's entity file is the old
 * one's, the actors stay: no DeleteAllActors, no respawn. Everything else of the swap runs as before (entities reloaded
 * from the same file, weather, music, fog, camera box, banner, zone-init scripts). */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned int u32;

#ifndef KEEP_VAR
#error "KEEP_VAR (the address of the keep flag) comes from zone_keep_people.py"
#endif
#define KEEP (*(volatile u8 *)KEEP_VAR)

#define FN(type, addr) ((type)((addr) | 1))
#define GetZoneEntitiesID        FN(u32 (*)(u32), 0x02018d30)                          /* arm9: zone header +0x16 */
#define DeleteAllActors          FN(void (*)(void *), 0x02167a9c)                      /* ov012 */
#define Field_HotswapSpawnActors FN(void (*)(void *, void *, void *, void *, u32), 0x02180d34)   /* ov036 */

/* the call at ov036 0x02180c4a (DeleteAllActors(field->actorSystem)), through KP_Delete below: r1 = the new zone (the
 * caller's r4), r2 = the zone being left (the caller's r7 = &field->playerZoneState, zoneId at +4) */
void KP_Decide(void *mmsys, u32 newZone, u32 oldZone) {
    u32 keep = newZone < 0xFFFF && oldZone < 0xFFFF && newZone != oldZone &&
               GetZoneEntitiesID(newZone) == GetZoneEntitiesID(oldZone);
    KEEP = (u8)keep;
    if (!keep) DeleteAllActors(mmsys);
}

/* the call at ov036 0x02180d02 (Field_HotswapSpawnActors(field, gameData, actorSystem, eventData, zoneId)) */
void KP_Spawn(void *field, void *gameData, void *mmsys, void *eventData, u32 zoneId) {
    u32 keep = KEEP;
    KEEP = 0;
    if (!keep) Field_HotswapSpawnActors(field, gameData, mmsys, eventData, zoneId);
}

__asm__(".text\n.thumb\n.global KP_Delete\n.thumb_func\n.type KP_Delete, %function\n"
        "KP_Delete:\n"
        "    ldrh r2, [r7, #4]\n"
        "    adds r1, r4, #0\n"
        "    b KP_Decide\n");
