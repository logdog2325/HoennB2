# Map polish: audit, plan and fixes (map_polish agent, 2026-11-22)

Why: a public video review of Emerald NDS v3.1 ("A Flawed Masterpiece", 2026-11-19) called rough mapping the game's
biggest flaw. Phase 1 (from "In plain words" on): find, measure, rank, nothing changed. Phase 2 (next): the fixes. Measured on the released
v20.2 (Sapphire/Ruby, sr-next 8a411487, ~/HoennB2_lead/work/world_rel) and Emerald v3.2 (main e73bc25a,
~/HoennB2_em/work/world_emerald) builds; screenshots from APFS clones of release/Pokemon_Emerald_NDS_v3.2.nds and
release/Pokemon_Sapphire_NDS_v20.2.nds in headless DeSmuME (muted). Ruby shares Sapphire's world (notes/RUBY.md).

## Phase 2: the fixes (branch map-polish, ~/HoennB2_polish, 2026-11-22)

The user's answers: notes/DECISIONS.md (64019ddf). Done for all three versions (Ruby uses Sapphire's world and building
pack). No ROM was built: the worktree rebuilt the building models, both worlds (work/world_rel, work/world_emerald) and
the four waterfall caves; the two code patches were tested by patching RAM in DeSmuME on clones of the v20.2 / v3.2
ROMs. Everything below is in the builder, the building pack, the world/rooms inputs and two new patch files; nothing
in src/field_scripts, scenes, water.py or the ice/current textures.

### In plain words
- **People stay on screen at the invisible weather lines** (Routes 123, 119, 113, 111, Jagged Pass, Mt. Pyre, Emerald's
  Safari Zone): nobody vanishes and comes back any more. Weather, music and the banner still change there.
- **Twelve busy area lines moved** a few tiles to where nobody is on screen when you cross them (Rustboro/104,
  Routes 121/122, Mauville/110 and /111, Routes 133/134, Slateport/109 and /110, Verdanturf/117, Mossdeep/125,
  Fallarbor/114, Fortree/120, Oldale/101). The banner, music and wild Pokémon change a few tiles earlier or later there.
- **Doors**: every Gym has Humilau Gym's door, every Mart and big building (Department Store, Museum, Game Corner,
  Contest Hall, Space Center, Devon, Safari Zone, League, Battle Tower, PWT) Black 2's automatic glass door, with a flat
  canopy; Centers keep their Poké Ball door. The Mart's roof no longer has the Center's Poké Ball.
- **Signs are one tile wide**: you can no longer stand inside a signboard.
- **Sand and desert meet grass softly**: Black 2's grass-tuft edge strip, drawn from Black 2's own path-edge art in
  each season's colours, instead of a hard stair-step line (sand towns and paths, beaches, Route 111's desert).
- **Cave waterfalls** (Meteor Falls, Victory Road) are Black 2's waterfall sheet with side streaks, spray at the foot
  and falling drops, not a blue wall. Meteor Falls' entrance has no white slab and shows less black beside it.
- **Riding the Bike**, map pieces load four times faster, so buildings no longer pop in at the top of the screen.
- Smaller: Route 109's beach chairs are low enough to walk over; walkable rock (Route 117) has no rock drawn on it;
  rocks keep 2 units off cliff faces (melonDS flicker).

### What changed (commits on map-polish)
| Fix (plan #) | Commit | Where | Checked |
|---|---|---|---|
| A1 weather lines keep their people | 9f645f89 | b2tools/patches/zone_keep_people.py + .c (ITCM, 128 B: two bl's in ov036 Field_SwapZoneByMatrix; same entity file as the zone left = keep the actors, no respawn), rebuild_slice.sh | DeSmuME RAM test on a v20.2 clone: Route 123's line keeps the man and all berry trees (after_p4_weather_line_route123_s202.png); a round trip keeps the actors' spawn zone; talking unchanged |
| A2 twelve lines moved | 8ec993d2 | data/zone_edge_moves.json (per version), world.py zone_edge_moves (first in zone_rects, so ZoneLookup and every converter see them), outdoor_check `zone` accepts them; HOENN_ZONE_MOVES=0 turns them off | line_moves.py (no event, sign, trigger, warp or tall grass of the old zone in a moved band; every band holds one zone only); popin_npc.py before/after below |
| B doors, B2 Mart emblem | 3731675b | buildings.py (door_origin_for, flat_door_hood), models_*.py, data/buildings/*.json, polish.json imports door_auto01 (264, pack 8) and door_c14_gym (444, pack 57) into pack 0, area2_buildings.py | door_check: 0 findings (3 porch doors accepted); outdoor_check bld 0; pack 0 381,772 B, menu-save field heap keeps ~19,936 B (> 10 KB); the imported records carry no texture-pattern animation (anim_tex_check unaffected); after_p2_doors_models_offline.png (door_check's renders; the area previews draw the imported doors black, a gap of that offline renderer) |
| C one-tile signboards | 3731675b, 8ec993d2 | models_polish.py: sign01/02/04 (151/152/154), board and shadow 22 units wide on the tile's centre (Black 2's board 26, x -13..13: 5 units over each neighbour), same res ids | walkthrough_check: sign tiles 198 -> 0 (S/R), 234 -> 0 (Emerald) |
| D1 soft sand/desert edges | 1e672f3c, 8ec993d2 | terrain/ground.py draw_grass_edges (a decal 4 units over the sand, 2 clear of the shadows and tall-grass layers at 2 and 6, drawn 1.5 further south so the camera sees it where a decal at 2 would be; straight runs one quad, corners 2x2 as Black 2's path_tile), patches/polish_textures.py (michi01a_es / _ed in area 2's four seasonal sets, made from Black 2's michi01a and the sand), world.py chunk_fit (below) | outdoor_check fast kinds clean (tex 1: Sky Pillar's, as before); layer: the decals clear of the shadows (below); previews after_p2_petalburg_doors_signs_edges_sr.png, after_p2_route111_desert_edges_sr.png |
| E1 cave waterfalls, E3 Meteor Falls entrance | 64cad1a0 | models_cave.py, models_cave_levels.py, data/cave_layouts/_looks.json (d0), MeteorFalls_1F_1R(_Emerald).json | caves_check: the same findings as before on all four caves (a stretched rock-face texture, small holes: pre-existing); chunks <= 110,148 B; after_p5_meteorfalls_fall_offline_sr.png |
| F rock cards off cliffs | 8ec993d2 | world.py clear_tree_layers moves rock01 / searock1.1 cards like tree parts | outdoor_check layer (below) |
| G beach chairs, walkable rock | 1e672f3c | terrain/ground.py | walkthrough_check: chairs 6 -> 0 / 17 -> 0, rocks 7 -> 4 / 11 -> 8 (S/R / Emerald; the rest: Route 125's low sea rocks) |
| H chunk streaming | 75b0dc20 | patches/chunk_stream.py: streamerBufSize 0x800 -> 0x2000 (one byte in ov036) | DeSmuME RAM test on a v3.2 clone, Route 117 -> Mauville on the Bike: the Gym and Game Corner scroll in (after_p4_bike_chunk_stream_e32.png) |

**The chunk buffer and the cracks fix.** The edge decals cost triangles, and the fullest cells (Mossdeep, Route 120/121)
went over 110,600 B, where world.py chunk_fit gives back crack protection. The decals now yield first: they are left
out of terrain/tjunction.py's splits (a crack in a decal shows the sand under it), and a cell over the limit draws its
corner tiles as one quad (or one triangle) each, then drops its water seams (the least of the cracks fix, which always
went first), then draws no edges at all, and only then gives back T-junction splits or the under-floor as before
(a cell that must give those back anyway keeps cheap edges if they fit there). World reports, against v20.2 / v3.2:

| Cell | Sapphire/Ruby | Emerald |
|---|---|---|
| Route 119 (10, 2), Route 112 (7, 3) | as before (no T-junction splits, no under-floor); cheap edges | the same |
| Route 120 north (13, 2) | cheap edges, **no water seams** (v20.2: full) | cheap edges, full |
| Route 120/121 (13, 4) | as before (no water seams); **no sand edges** | the same |
| Route 111 (8, 5) | - | as before (no T-junction splits); cheap edges |
| Mossdeep (22, 5) | full; **no sand edges** | full; **no sand edges** |
| Mossdeep (23, 5) | as before (no T-junction splits); **no sand edges** | as before; cheap edges |
| Mossdeep (22, 6), Sootopolis (1, 1) | as before | as before |

So the crack protection is the same as in the releases everywhere except Sapphire/Ruby's Route 120 north cell, which
gives its water seams to the edges; and the sand edges are missing in the middle of Mossdeep (one cell in Emerald,
two in Sapphire/Ruby) and in one cell of Route 120/121, where nothing is left in the chunk buffer even for the cheap
ones. Those cells need a leaner ground mesh (also what would give the other cells their crack protection back).

### Numbers before / after (the same tools as phase 1, work/agents/map_polish/out/*_after.*)
| | Sapphire/Ruby v20.2 -> map-polish | Emerald v3.2 -> map-polish | Tool |
|---|---|---|---|
| Zone lines (directed) where people pop in view | 98 -> 71 (87 found, 16 of them weather lines kept by zone_keep_people) | 104 -> 74 (94, 20 weather lines) | popin_npc.py |
| ... map-edge lines with 4+ people on screen | 9 -> 6 | 12 -> 6 | popin_npc.py |
| People vanishing at the worst weather line (Route 123) | 26 -> 0 | 30 -> 0 | DeSmuME RAM test (S/R), same patch |
| Non-Center buildings with the Center's door | 30 -> 0 | 33 -> 0 | data/buildings (door 93: only the Center model) |
| Signboard tiles you can stand in | 198 -> 0 | 234 -> 0 | walkthrough_check.py |
| Beach chairs / rocks you walk through | 6 / 7 -> 0 / 4 | 17 / 11 -> 0 / 8 | walkthrough_check.py |
| melonDS: surfaces under 2 units apart (outdoor_check layer, open) | 66 -> 65 | 108 -> 106 | outdoor_check.py layer |
| Cells that give back crack protection | 6 -> 7 (one gives water seams only) | 8 -> 8 (same levels) | world reports chunk_fit |
| Chunk streaming per frame | 2 KB -> 8 KB | the same | patches/chunk_stream.py |

The layer list in detail. Gone: a signboard against a Mauville house wall (176, 214), a sign's shadow in Route 111's
tall grass (232, 66). Fewer samples, same spots: a signboard by Dewford Gym's roof (60 -> 30, gap 0.69), two
planters (20 -> 10), Petalburg Woods' sign shadows in tall grass (18 -> 8), Emerald's Battle Tower sign by its wall
(10 -> 5). The rock card at Route 103: 0.66 -> 1.69 from its cliff. The water-seam sheets at
Route 120 (416, 78) are gone with that cell's water seams (S/R, above). New and small: a signboard 0.31 from
Slateport's pier (261, 371) and 1.31 from a cliff at Lilycove (546, 137) (Emerald also (174, 203)), one tree shadow
over a sand edge on Route 117 (227, 209, 8 samples). Holes 9 / 10 and back faces 254 / 320: as before.
Outputs: work/agents/map_polish/out/*_after.* (main repo).

### Not done, and why
- **E2 tall outdoor waterfalls** (Route 114, Route 119, Ever Grande, Emerald's Frontier and Safari Zone). Raising the
  rivers is fine by the user, but the levels are not just low, they are inverted: the water above Route 114's fall is
  at -8 and the pool below at 24, Ever Grande's -24 above / -8 below; Route 119 and the Frontier are 8 / 8; only the
  Safari Zone drops (56 -> 24). terrain/heights.py solves each water body to its shores (level_water), so a real drop
  means new rules there for the banks, the paths down to them and the surf-start limits, then walk_diff and surf/
  Waterfall tests on a ROM in every version. That is its own M-L job with ROM tests; the plan is in the fix table (E2).
- **Water-layer flicker** (waterfall pieces 0.5-1.5 over the ground, foam over rock tops, sea_mizu1 sheets 1 apart):
  terrain/water.py, which the currents/ice work is changing now; left for after that merges.
- **D2 rock tops, D3 map-edge clean-up, A3 sprite preload**: not in this round's list.
- **Crack protection back in the full cells** (F), and the sand edges in Mossdeep's middle: both need a leaner ground
  mesh in those 7-8 cells (the T-junction splits alone add ~330 triangles to Mossdeep's (22, 5)); not started. This
  round makes the new edges yield to the cracks fix everywhere but one cell's water seams.
- **House backs on walk-behind roof rows**: by design: the player walks behind the house there, as in Gen 3, and the
  house hides the back. **Emerald's Frontier stand-ins**: the proper Frontier models are planned separately.
  **Route 125's low sea rocks** (4 tiles of foam you can wade through): kept as Sapphire draws them.
- Lines not moved: Slateport/134, Lilycove/124, Littleroot/101 and Pacifidlog/131 are crossed on the water or by
  Littleroot's own people, so no band a few tiles deep empties the screen (line_moves.py: no gain or 1).

### Test plan for the combined builds
Static (no emulator): build_rom's own checks, plus outdoor_check (fast kinds, layer, view), door_check, walk_diff,
caves_check (MeteorFalls_1F_1R, VictoryRoad_B2F and _Emerald), rooms_check, script_check, anim_tex_check, npc_check, the
field-heap line (> 10 KB) and the world reports' chunk_fit lines (as above). walk_diff, rooms_check, script_check,
anim_tex_check and npc_check read a ROM, so they were not run here (the worktree builds none); outdoor_check,
door_check (models) and caves_check were. Expected: zone_keep_people and chunk_stream applied in the patch log (both
check their bytes and refuse to patch otherwise). In game (DeSmuME first, then melonDS):
1. Every weather line both ways, standing still on it and walking: Route 123 (berry trees, the man), Route 119 both
   parts (Kecleon and the weather), Route 113's ash line, Route 111's sandstorm, Jagged Pass, Mt. Pyre outside,
   Emerald's Safari Zone (the step counter). Save on a part, reload, cross again; Fly in and out.
2. The twelve moved lines both ways: the banner and music change, the wild Pokémon of the right route in the grass
   beyond, no person or sign lost (Rustboro/104, Routes 121/122, Mauville/110 and /111, Routes 133/134, Slateport/109
   and /110, Verdanturf/117, Mossdeep/125, Fallarbor/114, Fortree/120, Oldale/101).
3. Doors: enter and leave a Center, a Mart, a Gym, the Department Store, the Museum, the Contest Hall, the League,
   the Battle Tower: the door opens and closes, no gap or black square round it.
4. Signs: read one from below; walk beside a few (Mauville, Rustboro). Sand edges by the Centers and signs
   (Petalburg, Dewford, Slateport's beach): no flicker in melonDS.
5. Meteor Falls 1F (both ways through the Route 114 entrance, up the falls with Waterfall) and Victory Road B2F.
6. Bike east from Route 117 into Mauville, down Route 110's Cycling Road, Route 119: nothing pops in; no slowdown.

### For the user's eye in melonDS
- The sand edges: Petalburg, Dewford, Mossdeep, Route 109's beach, Route 111's desert, in each season (the tufts take
  each season's colours). Does the strip read like Black 2's path edges? Any line or flicker along it?
- The cave waterfall: Black 2's cave area has no animation for this sheet, so it stands still while the drops and
  spray move. Acceptable, or would you rather keep the old blue pool sheet in caves?
- The new doors' look and their open/close animation; the Mart without the emblem.
- Riding the Bike past big towns (the 8 KB-a-frame streaming): any slowdown or stutter in melonDS / on a DS.
- Flicker and cracks where it was reported (Route 103's rock by the cliff, Slateport's square), along the water at
  Route 120's north end in Sapphire/Ruby (its water seams gave way to the sand edges), and the few signboards still
  close to a roof, planter or pier (Dewford Gym, Petalburg, Slateport's beach).
- Mossdeep: its middle has no sand edges (no room in the chunk buffer) while the rest of the town and the other sand
  towns have them. Does it read uneven, or is it fine?

## In plain words (phase 1: the audit)

What the reviewer saw is real, and we found what causes each part:

1. **Odd edges between ground types** (point 1). Where grass meets sand, a path, paving or the top of a rock, the
   game draws a hard, straight, tile-by-tile edge with square "stair-step" corners. Black 2's own maps blend those
   edges with a soft border strip and rounded corners. About **11,000 such edges in Sapphire/Ruby and 12,000 in
   Emerald** are pairs of textures that Black 2 itself never puts side by side. They are in every town and route,
   worst on the mountain and desert routes (111-116, 119), Sootopolis, Mt. Pyre, Mt. Chimney, Jagged Pass and Ever
   Grande. This can be fixed for the whole game at once in the map builder.
2. **Every Pokémon Center, Poké Mart and Gym has the same door** (point 2): Black 2's Pokémon Center door, blue glass
   with a Poké Ball on it. It is also on the Department Store, Museum, Game Corner, Contest Hall, Space Center,
   Devon, the Safari Zone and the League: **30 buildings in Sapphire/Ruby and 33 in Emerald that are not a Center**.
   Black 2 has other doors we can use (an automatic glass door, a Gym door). Small, safe fix.
3. **Things you can walk into** (point 3). Mostly **signs**: Black 2's signboard is two tiles wide, Hoenn's signs
   are one tile, so half a board hangs over the walkable tile on each side and you can stand "inside" it (about 120
   signs in Sapphire/Ruby, 145 in Emerald). Also: the backs of some houses on the row Gen 3 lets you walk behind,
   Emerald's stand-in Battle Frontier buildings standing on the path, Route 109's beach chairs and a few rocks. All
   boulders you can push or smash are solid (they are people-like objects); none of those is affected.
4. **People and berry trees popping in and out** (point 4). This is the game, not the emulator: Black 2 deletes
   everyone on screen and loads the next area's people whenever you step from one area into the next. We drew the
   area lines exactly where Sapphire's maps end, which is often in open ground with people in view on both sides:
   **53 of the 65 area lines in Sapphire/Ruby and 55 of 68 in Emerald** show it. Worst: the invisible "weather
   lines" inside Routes 123, 119, 113 and 111, Jagged Pass and Mt. Pyre (and Emerald's Safari Zone): stepping over
   one makes everyone on screen vanish and come back about a second later. Buildings do not pop the way people do
   (checked); the only open question is a big piece of map arriving late when riding the Bike fast (one test to do).
5. **Waterfalls look wrong** (point 5). In caves (Meteor Falls, Victory Road) the waterfall is a tilted sheet of
   still pool water, so it reads as a blue wall, not falling water. Outdoors (Route 114, Route 119, Ever Grande, and
   Emerald's Battle Frontier and Safari Zone) the waterfall is a low step with a line of foam. Meteor Falls also has
   a white slab at the Route 114 entrance and a black void beside it.
6. Rayquaza's scene at Sootopolis still plays the GBA cutscene: a separate big feature, noted only.

Some problems only show in melonDS and on a real DS, not in DeSmuME: flickering where two surfaces lie too close
(66 places in Sapphire/Ruby), thin cracks along tile edges in the 6-7 fullest map pieces (they had to drop their crack
protection to fit), and see-through backs at the screen's sides.

**Suggested order** (most noticed first, cheapest first where equal): the vanishing people (A), the doors (B), the
signs (C), the ground edges (D), the waterfalls (E), the melonDS-only flicker and cracks (F), the smaller walk-through
bits (G). Details and the choices you need to make are in "The fix plan" below.

## The numbers at a glance

| | Sapphire/Ruby v20.2 | Emerald v3.2 | Tool (work/agents/map_polish/tools/) |
|---|---|---|---|
| Tile edges between two ground textures Black 2 never pairs | 10,886 (42 maps) | 12,338 (43 maps) | seams_check.py |
| ... of which on a line between two maps / on a chunk edge (main world) | 146 / 471 | 151 / 475 | seams_mapedge.py |
| Same texture with a jump in its pattern at the tile edge | 732 (Black 2 sample: 0.5% of edges, ours 0.2%) | 800 | seams_check.py |
| Non-Center buildings with the Center's door | 30 (of 45 door_pc) | 33 (of 49) | (inline, see point 2) |
| Signs whose board hangs over a walkable tile | ~122 signs, 198 tiles | ~145 signs, 234 tiles | walkthrough_check.py |
| Model backs on a walk-behind roof row | 54 tiles | 74 tiles | walkthrough_check.py |
| Emerald Frontier stand-in buildings on the path | - | 18 tiles | walkthrough_check.py |
| Beach chairs / rocks you walk through | 6 / 7 | 17 / 11 | walkthrough_check.py |
| Area lines where people pop in view | 53 of 65 (8 weather lines) | 55 of 68 (9 weather lines) | popin_npc.py |
| People on screen that vanish + reappear, worst line | 26 (Route 123 weather line) | 30 (same) | popin_npc.py |
| Chunks drawn missing on screen (2x2 window) | 26 pairs, 11 deeper than 8 rows, 0 buildings | 25 / 11 / 0 | popin_geom.py |
| Chunk streaming late (theory, see 4c) walk / run / bike | 76 / 224 / 400 | 85 / 244 / 433 | popin_stream.py |
| Waterfall tiles: caves / outdoors | 17 / 132 | 17 / 201 | (inline) |
| melonDS-only: surfaces < 2 units apart / back faces seen / holes | 66 / 253 / 9 | 108 / 320 / 10 | b2tools/outdoor_check.py layer,view |
| Map chunks that dropped crack protection to fit 110,600 B | 6 | 7 (+ Sootopolis's other layout) | world_*.report.txt chunk_fit |

Ruled out as causes of pop-in: the chunks' and buildings' cull boxes (all 710 / 789 chunks and 85 models hold their
geometry: box_check.py, box_check_models.py), the 32-buildings-per-chunk limit (outdoor_check `place` 0), the people
sprite limit (b2tools/npc_check.py on both release ROMs: 398 zones, 0 over 32 / 40), scripts hiding buildings (only
Littleroot's test-build truck uses BMSetVisible).

## Point 1: strange tile boundaries, inconsistent textures

**What it is.** The builder draws the ground tile by tile from Sapphire's metatile classes (world.py, terrain/ground.py,
terrain/heights.py), each class with one Black 2 texture laid flat on the tile. Where two classes meet, the textures
meet on the straight tile edge. Black 2 lays its grass/dirt-path edges with a fringe strip (michi01a) and mitred,
rounded corners, and in the 40-chunk sample below never puts sand, desert or its rock top straight against grass on
a tile edge. Ours: sand (sea_jimen, sabaku01), Accumula paving (t02michi_*), raised rock tops (gake_michi) and the ash
ground (grass01ax_y) have no such strip, so their edges are hard and their corners stair-stepped:
sheet_p1_tile_edges.png, e32_p2_petalburg_gym.png (Petalburg's sand paths), e32_p1_route111_north.png (a square sand
patch), e32_p5_route114_waterfall.png (rock tops and lips). Screenshots are in screenshots/map_polish/.

**How it was measured** (seams_check.py): the ground seen from above is sampled 1 unit either side of every tile edge
of every cell (texture, height, texture coordinates). The same sampler on 40 of Black 2's own overworld chunks
(apicula DAEs, work/agents/map_polish/b2ref: Aspertia, Floccesy, Routes 19/20, Nuvema, Accumula, Route 6, Humilau and a
random sample) is the baseline: a texture pair Black 2 never puts side by side on a tile edge is "unnatural".

| Unnatural pair (edges, S/R) | What you see | Where most |
|---|---|---|
| gake1_0 (rock lip) / gake_michi (rock top), 4,142 | rock tops in a path texture; Black 2 tops its rock with gake_futa | Routes 111-115, 119, Ever Grande, sea rocks |
| grass01ax / sea_jimen (beach sand), 1,496 | hard grass-sand edge, square corners | Routes 104, 117, 119, 120, 123, Petalburg, Mossdeep, Safari |
| out57_gake1_0 / out57_yuka01, 1,051 | Mt. Chimney / Jagged Pass rock lip on its floor | Route 112, Mt. Chimney, Jagged Pass |
| c8_gake1_w / grass_ishi, 868 | Sootopolis crater lip on stony grass | Sootopolis |
| gake_michi / grass01ax, 607 | rock top meeting grass with no lip | mountain routes |
| grass01ax / sabaku01 (desert), 273 | the desert's straight edge | Route 111 |
| michi02b, grass01ax / t02michi_a2, 379 | paving edges | Slateport, Emerald's paved towns (+t02michi_b/c 418+318+244 in Emerald) |
| grass01ax / grass01ax_y (ash), 195 | a straight line where the ash starts | Route 113, Fallarbor |

Per map (S/R; Emerald alike, plus the Battle Frontier 987): Sootopolis 1,129, Route 111 1,120, Route 112 779, Mt. Pyre
outside 626, Mt. Chimney 575, Ever Grande 556, Route 119 543, Mt. Pyre summit 539, Jagged Pass 519, Route 113 456,
Route 114 442, Route 115 437, Route 116 322, ... The ten worst maps hold 60%. Inside one map: 6,782 (main world);
on the line between two maps: 146; on chunk edges: 471 (chunk edges are about 2% of all edges but 6% of these). Example of
a map-edge seam on a chunk edge: Route 114 / Fallarbor, x 127/128, z 84-89 (rock top against grass).

Also counted: 732 edges where one texture's pattern jumps (mostly the cliff lips gake1_0 263, gake1_1 175, gake01a
126: the lip pattern restarts at tile edges) and 1,298 height steps of 1-20 units inside one texture (raised rock tops
in terraces, gake_michi 467, Sootopolis grass_ishi 378). The grass itself is continuous everywhere (0 jumps).

**melonDS / hardware only** (DeSmuME hides these, notes/GEN5_TERRAIN.md, PearlB2 MAP_LOOK "Flashing lines"):
- outdoor_check `layer` (two surfaces under 2 units apart: flicker): 66 open in S/R (11 more accepted); v16.4 had 36.
  Sure ones: the waterfall pieces 0.5-1.5 units over the ground and rock (kawa01a / kawa01b / taki_shibu: Route 114
  (97-100, 70-73), Route 119 (345-351, 85-143)), Route 120's bridge 1 unit from the cliff (402, 74), two water sheets
  1 unit apart (sea_mizu1 / sea_mizu1_1, Route 115 (58, 132) and Route 104 (62, 290)), a rock card 0.66 from a cliff
  (Route 103 (192, 294)), sea rock cards in foam (Route 125). Most of the rest are same-texture copies at gap 0 (grass
  on grass, rock top on rock top) in the event islands, Sootopolis, the Battle Tower island, the Safari Zone and the
  other layouts of Routes 103/130/131, where neighbouring cells draw the same strip: they flicker only if the two
  copies' texture coordinates differ (a melonDS look settles it).
- `view`: back faces seen at the screen's sides 253 (main 172, Sootopolis 20, Mt. Pyre 15, Safari 9); holes (clear
  colour through cracks) 9 small ones: Mt. Pyre outside 117 px, Route 125 by Mossdeep (730-754, 126-155) 65 px, Mt.
  Chimney 16 px, Sootopolis 10, Safari 5.
- Emerald: layer 108 open (20 accepted), back faces 320, holes 10. On top of the above: Dewford's houses' doors flush
  with their walls (gap 0: (115, 428), (124, 434)), a sign 1 unit from Dewford Gym's roof edge (118, 436), Black 2's
  building shadows 1 unit over fences (Route 117 (236, 205), Route 111 (258, 170), Route 110 (286, 290)), and the
  Battle Frontier stand-ins.
- Crack protection dropped to fit the 110,600 B chunk limit (world.py chunk_fit): Route 119 (10,2) no T-junction
  splits and no under-floor, Route 112 (7,3) the same, Route 120 (13,4) no water seams, Mossdeep (23,5) and (22,6),
  Sootopolis's middle cell (1,1); Emerald also Route 111 (8,5). There the 1-pixel "flashing lines" can show.
  Output: work/agents/map_polish/out/outdoor_check_view_sr.txt (Emerald: _e.txt).

## Point 2: buildings share the Pokémon Center door

The door is a separate Black 2 model drawn at the building's door record (field_buildmodel.c), chosen per model in
data/buildings/*.json (`door`). door_pc (res 93, blue glass, half a Poké Ball on each leaf) is Black 2's Center door
(only pc_01 and icepc_01 use it there). Ours (placed, S/R / E): Centers 15 / 16, Marts 11 / 12, Gyms 8 / 8, and one
each of Devon, Oceanic Museum, Game Corner (E: 2), Lilycove Department Store, Contest Hall, Mossdeep Space Center,
Safari Zone entrance (both sides), Pokémon League (E: 3 with the Frontier stand-ins), Battle Tower, PWT entrance.
Shots: sheet_p2_doors.png (Petalburg and Rustboro, both versions). The Mart also has the Center's Poké Ball emblem on
its roof (blue roof instead of red), so a Center, a Mart and a Gym read alike from a distance.

Black 2 doors we could use (exported for this audit, work/agents/map_polish/doors; texture atlases in
p2_black2_door_textures.png): door_auto01 (264, the plain blue automatic door of labs and Pal Park; plate like the
house doors, 18 x 26), door_c14_gym (444, Humilau Gym), door_c01gym (176, Striaton's restaurant/Gym double door),
door_c05_build / door_c05_hotel (257 / 401, Nimbasa), door_c8_b (263, Opelucid), door_c12_01 (320, Aspertia). Only
door_pc and the house doors are in every pack, so a new door's model and texture go into pack 0 (+1-3 KB each; the menu
save keeps 20,192 B of field heap today, keep it above ~10 KB). Offline mock (not the game's renderer):
p2_doors_petalburg_preview_offline.png (Mart = door_auto01, Gym = door_c14_gym).

## Point 3: objects you can walk into

walkthrough_check.py: every walkable land tile of every frame, every terrain or placed-model triangle clipped to the
tile's middle 10x10 units; reported when something stands on the floor (starts within 6 units of it) and rises 8+ units.

| Kind | S/R tiles | E tiles | Cause | Example |
|---|---|---|---|---|
| Black 2 signboard over a neighbour | 198 (~122 signs) | 234 (~145) | sign01/02/04 (res 151/152/154) are 30 units wide (x -13..+17): 5 units over the west tile, 9 over the east; Hoenn signs are 1 tile and their neighbours walkable | Mauville (258-260, 206), Route 110 (11 signs), Rustboro (8): sheet_p3_walkthrough.png |
| A house's back on a walk-behind roof row | 54 | 74 | Gen 3 lets you walk behind a roof's top row; the model's back wall stands there | Rustboro 15, Mossdeep 8 (E 24), the 4-wide General house on Petalburg / Routes 111, 117, 123, 124 (9), Lilycove 7, Oldale 4, Dewford 4 |
| Emerald Frontier stand-ins | - | 18 | the League (res 409), Weather Institute (407) and Fan Club (342) models placed for Frontier buildings are bigger than the footprint | Battle Frontier (30-40, 30), (112-122, 69) |
| Beach chairs | 6 | 17 | ground.py draws nagaisu 12 high on tiles Sapphire lets you walk over | Route 109 (265, 388): e32_p3_route109_on_beach_chair.png |
| Rocks | 7 | 11 | Sapphire's walkable rock tiles drawn as rock cards | Route 117 (221-223, 200); sea rocks on Route 125's shallows (457, 333) |
| Others | 25 | 37 | Mossdeep palms and Fortree's big tree on walk-behind tree tops, Slateport's stall posts (12), Sootopolis's Cave of Origin entrance (res 472) and Mt. Pyre's altar (479) edges | |

Not objects (counted by the check, left out): shore foam sheets on walkable shallows (sea_zanami, 256 / 262) and stair
ramps (kaidan01a). Strength boulders, smashable rocks, Cut trees, item balls and berry trees are people-like actors:
always solid. Caves and rooms were not swept here (walk_diff's cave/room THROUGH counts are 0 open).
Offline mock of a one-tile board: p3_signs_mauville_preview_offline.png (squeezed: a real fix needs its own model).

## Point 4: pop-in

### 4a. People reload at every area line (the main cause; seen in both emulators, as the reviewer says)
Black 2 swaps zone the moment the player's tile is in another zone (ov036 fieldmap.c Field_SwapZoneByMatrix, every
frame): DeleteAllActors, load the new zone's entities, SpawnAllZoneNPCs; each new sprite sheet then loads over the
next frames. Gen 3 keeps the neighbouring map's objects; since 2026-10-08 (zone rectangles, notes/WORLD.md) our lines
follow Sapphire's map edges, often across open ground. Black 2 places its own lines where little is in view.

popin_npc.py: for every pair of side-by-side passable tiles in different zones (cells + ZoneLookup's rectangles), the
people of both zones (the ROM's entity files) whose sprite is on the 256x192 screen with the player on the new tile
(camera 0: eye 185.73 up / 142.05 south, fov y 40, verified in ov036 fieldmap.c).

Seen in game (DeSmuME):
- sheet_p4_route123_weather_line.png (Sapphire) / _emerald.png: Route 123, crossing the weather-part line at
  x 386/387: 4-8 frames after the step the man and all berry trees vanish (shadows stay); the man is back after ~16
  frames at his starting spot, the berry trees after ~60 (1 s).
- sheet_p4_mauville_route110_line.png (Emerald): Mauville -> Route 110: the man by the house vanishes at frame 8, a
  Route 110 person appears ~60 frames later.

**Weather lines** (patches/fixed_weather.py parts: a copy of the map's zone with its own weather, sharing the map's
entity file; the same people are deleted and spawned again): Route 123 586 (26 people / trees on screen; E 30),
Route 119 609 (12; E 16) and 608 (10), Route 113 611 ash (4; E 6), Jagged Pass 612 (4; E 6), Route 111 610 sandstorm
(2; E 4), Route 123 550 (2; E 4), Mt. Pyre 613 (2), Emerald Safari Zone 436 (6).

**Map-edge lines with people in view** (S/R worst first; E alike): Rustboro / Route 104 (81, 239/240) 6, Route 121 /
122 5, Slateport / Route 134 (surf) 5, Littleroot / Route 101 4, Lilycove / Route 124 4, Slateport / Route 109 3,
Pacifidlog / Route 131 3, Mauville / Route 110 3, Route 133 / 134 3, Route 117 / Verdanturf 3, Mauville / Route 111 3,
then 34 lines with 1-2. Full lists: work/agents/map_polish/out/popin_npc_s.txt, popin_npc_e.txt.

### 4b. The 2x2 chunk window (minor)
Black 2 loads 2x2 chunks round the player (ov036 FieldG3DMapper_GenLocators1); each chunk draws its own terrain and
the buildings it places. popin_geom.py projects every vertex of the chunks outside the window from every passable
tile: no building is ever on screen while its chunk is unloaded; terrain is in 26 chunk pairs (S/R; E 25), 11 of
them deeper than 8 screen rows: Mossdeep looking at Route 125 (up to 62 rows, tiles (750-756, 142-176)), Fortree /
Route 119 (30 rows, (360, 80)), Route 120 (10). Those are tall rock and cliffs near a chunk edge.

### 4c. Chunk streaming (unconfirmed)
A newly entered chunk streams 0x800 B per update (field_g3d_mapper.c streamerBufSize), one update per 60 Hz frame
(fieldmap.c runs the loader on the main and the alternate frame) and is drawn only when whole. Ours are bigger than
Black 2's (median 45 KB vs 30 KB, 90th percentile 84 vs 47, largest 110 vs 61; 82 of ours over 60 KB, Black 2 has 1).
popin_stream.py estimates where a new chunk would come on screen before it has loaded: walking 76 cases (3 bigger than
48 rows), running 224 (24), biking 400 (146). Running from Route 117 into Mauville (89 KB) showed no pop in DeSmuME
(sheet_p4_stream_running.png). A bike test is still to do (fast routes: Route 110 and Cycling Road, Route 119, Route
111); if it shows, the fix is smaller chunks where it happens.

## Point 5: waterfalls and Meteor Falls

| Where | Tiles | How it is built now |
|---|---|---|
| Meteor Falls 1F_1R (+ Emerald copy) | 8 + 3 | models_cave_levels.py: one tilted sheet of the cave's own still water (d0_miz, "Black 2's caves have no waterfall art", DECISIONS 2026-10-06) from the upper pool (88) to the lower (24) per tile, three 2-unit drop strips (d0sizuku) and a foam strip |
| Victory Road B2F (+ Emerald copy) | 6 | the same |
| Route 114, Route 119, Ever Grande (96: the way to the League), Emerald's Battle Frontier east (60) and Safari Zone SE (9) | 132 S/R, 201 E | terrain/water.py `_waterfall`: "flat for now": Route 11's pieces (kawa01b sheet, kawa01a streaks, taki_shibu spray) laid on a one-step drop; the upper water is barely above the lower |

Shots: sheet_p5_waterfalls.png. The cave fall reads as a blue wall of pool water with sparkles and a thin line at its
foot; the outdoor ones as a weir. In melonDS the outdoor pieces also flicker (outdoor_check `layer`: kawa01a 0.5 and
kawa01b 1.5 units over the ground at Route 114 and Route 119). Meteor Falls' Route 114 entrance (27, 30): the cave
exit template's bright "outside" ground (models_cave.py arch, d0ana_001b/002b) shows as a white slab in the middle of
the floor, and the map's east edge is open black void beside it (e32_p5_meteorfalls_entrance.png).

Black 2 does have tall waterfalls: Route 11 chunk 72 drops 80 units (water 72 -> -8) with the waterfall row between,
and Waterfall carries the surfer over any height (notes/CAVES.md); its sheet is animated by area 3's SRT entry 0.

## Point 6 (noted only)
Rayquaza at Sootopolis uses the GBA cutscene: a separate feature, not part of this pass.

## The fix plan (ranked by how much a player notices it: how often x how bad)

Effort: S = under a day of agent work, M = 1-3 days, L = more. "World" = needs the S/R world_rel and Emerald
world_emerald rebuilt; "pack 0" = building pack and models only (no world rebuild); "code" = a ROM patch.

| # | Fix | Fixes | General or per area | Effort | Risk | Rebuild |
|---|---|---|---|---|---|---|
| A1 | Weather lines keep their people: when the new zone has the same entity file as the old one, skip DeleteAllActors / entity reload / respawn in Field_SwapZoneByMatrix (weather, music and banner still swap) | the worst pop-in (Routes 123, 119, 113, 111, Jagged Pass, Mt. Pyre, Emerald Safari) | general (code, ITCM: 12.5 KB free) | M | medium: the parts' map scripts still run on entry (Route 119's Kecleon check); test every line both ways, saves on the lines | code only |
| A2 | Move busy map-edge lines to a quiet spot: per line, shift the zone rectangle a few tiles so no person of either zone is on screen at the step (events on the moved tiles follow; banner/music/wild change a few tiles earlier or later) | pop at the ~12 busiest lines (Rustboro/104, 121/122, Slateport/134 and /109, Littleroot/101, Lilycove/124, Mauville/110 and /111, Verdanturf/117, Pacifidlog/131) | per line (world.py zone_rects + override data, generators rerun) | M-L | medium: zone_edges checks (outdoor_check zone/ent, script triggers by zone) | world |
| A3 | Optional: preload the next areas' people sprites (zone header npc_cache lists) so newcomers appear at once instead of ~1 s later | the "appear late" half everywhere | general data | M | medium: only 24 list slots (Black 2's, reused), the 32/40 sprite cache, VRAM: npc_check | code/data |
| B | New doors: Marts (and the Department Store, Museum, Space Center, Game Corner, Safari, League...) get door_auto01; Gyms a Gym door (door_c14_gym or door_c01gym, your pick); only Centers keep door_pc. Reshape the PC door hood on those models (buildings.pc_door_hood) for a flat door; door_check.py | point 2 everywhere | general | S | low (field-heap margin; door animation records) | pack 0 |
| B2 | Optional: a Mart emblem instead of the Center's Poké Ball on the Mart roof (check Sapphire's Mart sign; Black 2 art) | Center vs Mart from afar | general | S | low | pack 0 |
| C | One-tile signboards: our own versions of res 151/152/154 (Black 2's board textures, one tile wide), same res ids | ~120 / 145 signs | general | S | low | pack 0 |
| D1 | Soft edges for sand, desert and paving: a fringe strip with rounded corners like Black 2's paths (michi01a), from Black 2 texture art (a sand-coloured fringe is new art made from Black 2's: your call), or draw Sapphire's sandy town paths as Black 2 dirt paths | ~2,000 hard edges (grass/sand, grass/desert, paving) | general (ground.py, world.py) | M | low (drawing only, collision unchanged); chunk size (+triangles; 5-7 chunks are full) | world |
| D2 | Rock tops like Black 2 (gake_futa instead of gake_michi) and continuous lips (no pattern restart per tile) | ~5,000 rock edges, 560 lip jumps | general (heights.py, ground.py) | M | low-medium (look: shots before/after for you) | world |
| D3 | Per-map edge clean-up where two maps meet badly (e.g. Route 114/Fallarbor x 127/128) and the ash line | 146 + 471 edges, Route 113 | per area | M | low | world |
| E1 | Real waterfalls in caves: Black 2's river waterfall pieces (kawa01b sheet + kawa01a + taki_shibu) instead of tilted pool water, in the cave texture set, with an SRT animation for the cave area that moves both (a new a/0/6/8 entry) | Meteor Falls, Victory Road | general (models_cave_levels.py) | M | medium (texture budget of the cave sets; animation) | rooms/caves |
| E2 | Tall outdoor waterfalls: give the water above a fall its real height (Sapphire's column length x 16) and draw a hanging sheet like Route 11 chunk 72 | Route 114, 119, Ever Grande, Emerald Frontier, Safari | general (water.py, heights.py) | M-L | medium: surf water levels and the 2-tile Waterfall carry (test up and down, HM-free option) | world |
| E3 | Meteor Falls entrance: no white exit slab mid-floor, close the void at the east edge | Meteor Falls | per area | S | low | rooms/caves |
| F | melonDS-only flicker and cracks: lift coplanar layers 2+ units apart (grass on grass, waterfall pieces, sea rock cards), put crack protection back in the full chunks by trimming elsewhere, back faces at the sides | flicker / flashing lines | general | M | low; measure with outdoor_check layer/view; user check in melonDS | world |
| G | Smaller walk-through bits: trim house backs on walk-behind roof rows (54 / 74 tiles), lower the beach chairs, drop rock cards on walkable rocks, proper Emerald Frontier models (already planned) | point 3 leftovers | per model | S-M each | low | pack 0 (models) / world (chairs, rocks) |
| H | Chunk streaming and window: after a bike test, split or slim the few chunks that come on screen late; lower tall rock near chunk edges at Mossdeep, Fortree/Route 119, Route 120 | rare pop at the top of the screen | per area | S-M | low | world |

**Your choices:** A2 moves where the banner, music and wild Pokémon change by a few tiles at those lines; D1 may need
a sand fringe made from Black 2's art (or sandy paths drawn as Black 2 dirt paths); which Gym door (B); a Mart emblem
(B2); E2 changes how high the rivers above waterfalls sit.

## Rebuilds and how long they take
- A world rebuild is part of every full release build. From the v20.2 / v3.2 release logs' file times: Emerald's full
  build ~45 min (world step ~20 min: buildings 12:27, cells 12:43-12:51, ROM 13:01), Sapphire ~30 min, Ruby ~20 min
  (it reuses most of Sapphire's work); all three ~1.5-2 h, one at a time.
- Needs the world: A2, D1-D3, E2, F, H, and G's chairs/rocks. Pack 0 only: B, B2, C, G's house backs. Rooms/caves
  only (rebuild_interiors): E1, E3. Code only: A1, A3.
- Checks after any world change: outdoor_check (fast kinds + layer,view), walk_diff, caves_check, npc_check, the
  field-heap line (menu save margin > ~10 KB), chunk sizes < 110,600 B, and this audit's tools again (before/after).

## Tools (work/agents/map_polish/tools, read-only on a built tree; run with PYTHONDONTWRITEBYTECODE=1 HOENN_VERSION=...)
- walkthrough_check.py TREE WORLD OUT.json: objects standing on walkable tiles.
- seams_check.py ours|borders WORLD OUT.json, seams_check.py b2 ../b2ref OUT.json (the Black 2 baseline);
  seams_mapedge.py: the same split by inside a map / map edge / chunk edge.
- popin_npc.py TREE WORLD ROM OUT.json: people on screen at every zone line. popin_geom.py, popin_stream.py: chunk window
  and streaming. box_check.py, box_check_models.py: cull boxes.
- shots.py SCENE (FF_ROM, STDIR = work/agents/discord_fixes/d3/st/t3e|t3s, VER): the screenshots (one scene per
  process: DeSmuME does not start twice in one process). preview_doors_signs.py: the offline mocks.
- Outputs: work/agents/map_polish/out/ (JSON + text per version).

## DeSmuME vs melonDS
All screenshots here are DeSmuME. DeSmuME hides 1-pixel cracks, most z-fighting and lights Black 2's own models
darker (notes/GEN5_TERRAIN.md). Point F and the waterfall flicker need a melonDS look (the user's, or a muted melonDS
run restoring the user's config). The pop-in in 4a is game logic: the same in every emulator and on hardware.
