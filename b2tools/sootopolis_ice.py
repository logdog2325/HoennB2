"""The Sootopolis Gym's cracked ice, shown (visuals agent, 2026-11-22; notes/INTERIORS.md "Sootopolis Gym ice").

    python3 sootopolis_ice.py            write the three 3D objects (src/objects3d/2006-*, 2007-*, 2008-*) and the
                                         script include src/field_scripts/scenes/sootopolis_ice.inc
    python3 sootopolis_ice.py --check    the same, compared with the files on disk (exit 1 if any differs)

Discord (Emerald v3.1): "When stepping on the ice tiles, the cracks that should indicate which tiles have already been
stepped on are not visible." Gen 3 (pokeruby / pokeemerald field_tasks.c SootopolisGymIcePerStepCallback): a first step
on thin ice (MB_THIN_ICE) puts the cracked-ice metatile there (METATILE_SootopolisGym_Ice_Cracked 0x20E) and sets the
tile's bit in its row's VAR_TEMP_1-A (MarkIcePuzzleCoordVisited); the map's ON_LOAD script puts the cracks back from those
bits (SetSootopolisGymCrackedIceMetatiles) and, by VAR_ICE_STEP_COUNT (8 / 28 / 69, Emerald 67), turns the three ice
ramps into stairs (METATILE_SootopolisGym_Stairs 0x207; CheckSetStairMetatiles, also run by each UnlockStairs). Our
Gym (src/field_scripts/0046_room_SootopolisCity_Gym_1F.s) keeps the same state - one map-local work per ice row,
0x4001-0x400A, bit x-3 (Sapphire x), and VAR_ICE_STEP_COUNT - but its floor is one terrain model, so nothing showed it.

Why field objects (3D actors), not the other ways Black 2 has to change a map:
- props (building models: BMChangeMdlID / BMSetVisible): a chunk holds at most 32 props (the room builder refuses more,
  facilities agent) and the Gym has 66 thin-ice tiles (Emerald 64) in one chunk; and the script commands find "the
  first prop of a type within 2 tiles across and 3 tiles up or down" (FieldPropSearchArea_Set), not one tile.
- map replacements (MapReplaceSetEvent): the ten events are all taken (patches/interiors.py), they swap whole chunks,
  and Black 2 shows the swap only after a map change, which runs the zone init and clears the row works.
- a texture swap: no script command changes a terrain material's texture.
3D actors (entityType 2, as the Trick House's holes and arrows) are placed one per tile by ActorNew, kept by Black 2's
actor system through battles, menus and saves (it saves them with the game), and dropped by any map change - exactly
the life of Gen 3's VAR_TEMP rows: leaving the Gym, or falling to B1F, starts the puzzle again in both games.

Three problems and their answers:
- An actor blocks its tile, and Gen 3 lets you step onto cracked ice (and fall). Black 2 tests actor against actor only
  on the same 16-unit level (field_actor_tool.c CheckActorNewPosOtherActorCollision: dy < 1), and an actor's height
  follows the collision layer nearest to it (FieldG3DMapper_GetTerrain). So the room gets a second collision layer
  (models_interior.py "under_layer": a 'GC' chunk, as the caves' walk-under bridges) that lies UNDER_Y units under the
  walkable tiles of the ice rooms and ramps (the same elsewhere: ties go to layer 0); every ice actor is set onto it
  (ActorSetGPos y -2) and its model draws UNDER_Y + 2 units up, 2 over the floor (the Trick House's decal height).
  The player stays on layer 0 and walks over the cracks.
- Black 2 has 64 actors (FldActSys_Create). Sapphire's 66 tiles + Wallace, the guide, the player and the follower are
  over that, so when rooms 1 and 2 are both cracked through (VAR_ICE_STEP_COUNT 28: the second ramp opens; nobody can
  stand on either room again without falling) their tiles become one actor (code 0x2006, the 23 tiles the versions
  share) plus the 3 tiles only that version has: at most 40 + 4 + 3 stairs + the people = ~51 actors.
- No empty object record was left: Black 2's unused 3D records 0x2006-0x2008 take the models (patches/objects3d.py
  REPURPOSED_3D). The versions' ice palettes differ (Sapphire/Ruby blue, Emerald teal): model.nsbmd / model_emerald.nsbmd.

Pictures: the cracked ice is Gen 3's own metatile 0x20E at its size (16 px a tile, one Black 2 unit a pixel, as the
Cold Storage ice), each version's own tileset; an opened ramp shows the room's own stairs (Black 2's d5kaidan1, as the
stairs below the first ice room), where Gen 3 puts its stairs metatile 0x207."""
import json, os, struct, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, 'converter'))

OBJ = os.path.join(ROOT, 'src', 'objects3d')
INC = os.path.join(ROOT, 'src', 'field_scripts', 'scenes', 'sootopolis_ice.inc')
DECOMP = {'rs': os.path.join(ROOT, 'external', 'pokeruby'), 'e': os.path.join(ROOT, 'external', 'pokeemerald')}
MAP = 'SootopolisCity_Gym_1F'
ORIGIN = (1, 0)                         # room tile = Sapphire tile + (1, 0) (gyms_league_rooms / emerald_gyms "origin")
UNDER_Y = -32                           # the second collision layer under the ice (models_interior "under_layer")
LIFT = 2                                # decal height over the floor (Black 2's rug spacing; Trick House hole)
CODE_ROOMS12, CODE_CRACK, CODE_STAIRS = 0x2006, 0x2007, 0x2008
MT_CRACKED, MT_STAIRS, MT_THIN = 0x20E, 0x207, 0x20D
ROWS = [6, 7, 8, 9, 12, 13, 14, 17, 18, 19]          # their works 0x4001-0x400A (0046 GY_Init), bit x - 3
ROOM_RECTS = {3: (3, 6, 13, 9), 2: (5, 12, 11, 14), 1: (7, 17, 9, 19)}   # Sapphire tiles (gyms_league SOOTO_ROOMS)
RAMPS = {1: (8, 15), 2: (8, 10), 3: (8, 4)}           # the top tile of each two-tile ice ramp (MB_SLIDE_SOUTH)
THRESHOLDS = {'rs': (8, 28, 69), 'e': (8, 28, 67)}   # OnFrame map_script_2 VAR_ICE_STEP_COUNT (CheckSetStairMetatiles)
ANCHOR12 = (8, 12)                    # the merged rooms-1-and-2 actor stands here (a tile both versions crack)
ID_ROOMS12, ID_STAIRS = 0xB4, {1: 0xB5, 2: 0xB6, 3: 0xB7}
def tile_id(x, z):
    """ActorNew id of a thin-ice tile (Sapphire x, z): 0x40 + 11 * row + (x - 3): 0x40-0xAD, none of Black 2's or ours
    (the people are uids 1-2, the follower 0xFC/0xFD, Black 2's scripts' 251, the player 255)."""
    return 0x40 + 11 * ROWS.index(z) + (x - 3)

def zone_tile(x, z):
    return x + ORIGIN[0], z + ORIGIN[1]

# ------------------------------------------------------------------------------------------------ Gen 3 data
def gen3(v):
    from gba import Repo, MetatileRenderer
    r = Repo(DECOMP[v])
    g, lay = r.layout_grid(r.map_json(MAP)['layout'])
    mr = MetatileRenderer(r, lay['primary_tileset'], lay['secondary_tileset'])
    ice = sorted(((x, z) for z in range(g.shape[0]) for x in range(g.shape[1]) if mr.behavior(int(g[z, x]) & 0x3FF) == 0x26),
                 key=lambda t: (t[1], t[0]))
    ramps = sorted((x, z) for z in range(g.shape[0]) for x in range(g.shape[1]) if mr.behavior(int(g[z, x]) & 0x3FF) == 0x47)
    assert ramps == sorted(t for x, z in RAMPS.values() for t in ((x, z), (x, z + 1))), (v, ramps)
    pic = lambda m: np.asarray(mr.render(m), dtype=np.uint8).copy()
    return ice, pic

def room_of(t):
    return next(k for k, (x0, z0, x1, z1) in ROOM_RECTS.items() if x0 <= t[0] <= x1 and z0 <= t[1] <= z1)

# ------------------------------------------------------------------------------------------------ models
def quad(m, tex, x0, z0, x1, z1, y, u1=1.0, v1=1.0):
    """A floor quad over model x0..x1, z0..z1 (z south) at y, the image upright seen from above (north = its top)."""
    m.quad(tex, [(x0, y, z0, 0, v1), (x0, y, z1, 0, 0), (x1, y, z1, u1, 0), (x1, y, z0, u1, v1)])

def model(name, tex, px, tiles, anchor):
    """BMD0 of `tiles` (Sapphire x, z) drawn with picture px, one tile each, relative to the actor's tile `anchor`
    (the actor's origin is its tile's centre) and UNDER_Y + LIFT up (the actor stands UNDER_Y under the floor)."""
    import models_objects as MO
    from dae import Model
    m = Model(name)
    y = -UNDER_Y + LIFT
    for x, z in tiles:
        dx, dz = (x - anchor[0]) * 16, (z - anchor[1]) * 16
        quad(m, tex, dx - 8, dz - 8, dx + 8, dz + 8, y)
    px = px.copy(); px[..., 3] = 255
    mdl = MO.to_mdl0(m, {tex: px})
    return MO.bmd0(mdl, MO.tex0_block([(tex, px, 3)]))

def kaidan():
    """Black 2's Cold Storage stairs d5kaidan1 (map set 292, 16x16): the room's own stairs below the first ice room
    (gyms_league_rooms SOOTO_LINKS[3], one repeat a tile), so an opened ramp looks like them."""
    import b2files, nsbtx
    FILES = os.path.join(ROOT, 'external', 'pokebw2', 'build', 'b2_us', 'files')
    img = next(im for n, im, _ in nsbtx.decode(b2files.map_textures(FILES, 292)) if n == 'd5kaidan1')
    return np.asarray(img.convert('RGBA'), dtype=np.uint8).copy()

def stairs_model(px):
    """The two ramp tiles (x, z) and (x, z+1) drawn as the room's stairs, one repeat a tile, the actor on the top one."""
    return model('icestairs', 'icestairs', kaidan(), [(0, 0), (0, 1)], (0, 0))

RECORD = {'collWidth': 1, 'collHeight': 1, 'offX': 0, 'offY': 0, 'offZ': 0}

def objects():
    """{folder: {file: bytes}} of the three 3D objects (both versions' models)."""
    out = {}
    data = {v: gen3(v) for v in ('rs', 'e')}
    ice = {v: data[v][0] for v in data}
    common12 = sorted(set(t for t in ice['rs'] if room_of(t) in (1, 2)) & set(t for t in ice['e'] if room_of(t) in (1, 2)),
                      key=lambda t: (t[1], t[0]))
    assert ANCHOR12 in common12
    defs = [(CODE_CRACK, 'ice-crack', 'icecrack', MT_CRACKED,
             "the Sootopolis Gym's cracked ice (Gen 3 metatile 0x20E, SetSootopolisGymCrackedIceMetatiles): one tile, "
             f"{-UNDER_Y + LIFT} units over the actor, which stands on the room's under-layer (b2tools/sootopolis_ice.py)",
             lambda px: model('icecrack', 'icecrack', px, [(0, 0)], (0, 0))),
            (CODE_STAIRS, 'ice-stairs', 'icestairs', MT_STAIRS,
             "the Sootopolis Gym's stairs on an opened ice ramp (Gen 3: metatile 0x207, CheckSetStairMetatiles; drawn with the "
             "room's own stairs, Black 2's d5kaidan1): the ramp's two tiles from the top one (b2tools/sootopolis_ice.py)", stairs_model),
            (CODE_ROOMS12, 'ice-rooms12', 'icecrack', MT_CRACKED,
             f"the Sootopolis Gym's first two ice rooms cracked through (the {len(common12)} tiles Sapphire/Ruby and Emerald "
             f"share, from {ANCHOR12}): one actor instead of {len(common12)} (Black 2's 64 actors) (b2tools/sootopolis_ice.py)",
             lambda px: model('icerooms12', 'icecrack', px, common12, ANCHOR12))]
    for code, name, tex, mt, what, make in defs:
        files = {}
        for v, fn in (('rs', 'model.nsbmd'), ('e', 'model_emerald.nsbmd')):
            px = data[v][1](mt)
            files[fn] = make(px)
            from PIL import Image
            import io
            b = io.BytesIO(); Image.fromarray(px).save(b, 'PNG')
            files['source.png' if v == 'rs' else 'source_emerald.png'] = b.getvalue()
        files['object.json'] = (json.dumps(dict(code=code, name=name, what=what, record_from=0x2009, record=RECORD,
                                                made_by='b2tools/sootopolis_ice.py'), indent=1) + '\n').encode()
        out[f'{code:04x}-{name}'] = files
    return out, ice, common12

# ------------------------------------------------------------------------------------------------ scripts
def script(ice, common12):
    """The include file of 0046_room_SootopolisCity_Gym_1F.s: gyi_show (one cracked tile, from gy_ice) and GY_IceVis
    (every actor the state wants: zone init / field load / return, and each opened ramp)."""
    full = {v: {z: sum(1 << (x - 3) for x, zz in ice[v] if zz == z) for z in ROWS} for v in ice}
    L = []
    w = L.append
    w('// Generated by b2tools/sootopolis_ice.py (visuals 2026-11-22): do not edit; notes/INTERIORS.md "Sootopolis Gym ice".')
    w('// The cracked ice and the opened stairs as 3D actors on the room\'s under-layer (y -2: 32 units under the floor),')
    w('// so the player walks over them (Black 2 blocks an actor only on its own level). Included by')
    w('// 0046_room_SootopolisCity_Gym_1F.s; uses C10_B, C10_C (0x8051, 0x8052).')
    w(f'#define GYI_CRACK {CODE_CRACK:#06x}                  // src/objects3d/{CODE_CRACK:04x}-ice-crack')
    w(f'#define GYI_STAIRS {CODE_STAIRS:#06x}                 // src/objects3d/{CODE_STAIRS:04x}-ice-stairs')
    w(f'#define GYI_ROOMS12 {CODE_ROOMS12:#06x}                // src/objects3d/{CODE_ROOMS12:04x}-ice-rooms12')
    w(f'#define GYI_UNDER 0x{(UNDER_Y // 16) & 0xFFFF:04X}                  // {UNDER_Y // 16} levels: the under-layer ({UNDER_Y} units)')
    w('')
    w('// one actor at zone tile (x, z) with id `id`, of object `code`, unless it is there already (ActorGetSpawnFlag writes')
    w('// only for an actor that exists: the 0x1234 stays when there is none)')
    w('    .macro gyi_actor x, z, id, code')
    w('    WorkSetConst C10_B, 0x1234')
    w('    ActorGetSpawnFlag \\id, C10_B')
    w('    WorkCmpConst C10_B, 0x1234')
    w('    VMJumpIf CMP_NE, .Lgyia\\@')
    w('    ActorNew \\x, \\z, 0, \\id, \\code, 0')
    w('    WorkSetConst C10_C, GYI_UNDER')
    w('    ActorSetGPos \\id, \\x, C10_C, \\z, 0')
    w('.Lgyia\\@:')
    w('    .endm')
    w('// a cracked thin-ice tile (gy_ice: bx, bz = the B1F tile = Sapphire + (1, -4); the 1F tile is Sapphire + (1, 0))')
    w('    .macro gyi_show rowwork, bx, bz')
    w('    gyi_actor \\bx, (\\bz)+4, 0x40+11*((\\rowwork)-0x4001)+(\\bx)-4, GYI_CRACK')
    w('    .endm')
    w('// the same from the row work\'s bit (GY_IceVis)')
    w('    .macro gyi_tile rowwork, mask, bx, bz')
    w('    WorkSet C10_B, \\rowwork')
    w('    WorkAnd C10_B, \\mask')
    w('    WorkCmpConst C10_B, 0')
    w('    VMJumpIf CMP_EQ, .Lgyit\\@')
    w('    gyi_show \\rowwork, \\bx, \\bz')
    w('.Lgyit\\@:')
    w('    .endm')
    w('')
    def tile_line(x, z, what='tile'):
        k = ROWS.index(z)
        bx, bz = x + 1, z - 4
        return f'    gyi_tile 0x{0x4001 + k:04X}, 0x{1 << (x - 3):04X}, {bx}, {bz}          // ({x},{z}) id 0x{tile_id(x, z):02X}'
    def version_block(v):
        out = []
        t1, t2, t3 = THRESHOLDS[v]
        mine12 = [t for t in ice[v] if room_of(t) in (1, 2)]
        own12 = [t for t in mine12 if t not in common12]
        out.append(f'// {"Emerald" if v == "e" else "Sapphire / Ruby"}: {len(ice[v])} thin-ice tiles; ramps open at {t1} / {t2} / {t3}')
        out.append('GY_IceVis:')
        out.append('// rooms 1 and 2 cracked through (their six row works full): one actor for the shared tiles, the version\'s own ones')
        for z in (12, 13, 14, 17, 18, 19):
            out.append(f'    WorkCmpConst 0x{0x4001 + ROWS.index(z):04X}, 0x{full[v][z]:04X}         // row {z}')
            out.append('    VMJumpIf CMP_NE, L_GYV_Tiles12')
        for x, z in common12:
            out.append(f'    ActorDelete 0x{tile_id(x, z):02X}                       // ({x},{z})')
        zx, zz = zone_tile(*ANCHOR12)
        out.append(f'    gyi_actor {zx}, {zz}, 0x{ID_ROOMS12:02X}, GYI_ROOMS12             // anchored on {ANCHOR12}')
        for x, z in own12:
            out.append(tile_line(x, z))
        out.append('    VMJump L_GYV_Room3')
        out.append('L_GYV_Tiles12:')
        for x, z in mine12:
            out.append(tile_line(x, z))
        out.append('L_GYV_Room3:')
        for x, z in [t for t in ice[v] if room_of(t) == 3]:
            out.append(tile_line(x, z))
        out.append('// the ramps turned into stairs (CheckSetStairMetatiles)')
        for k, need in ((1, t1), (2, t2), (3, t3)):
            x, z = RAMPS[k]
            zx, zz = zone_tile(x, z)
            out.append(f'    WorkCmpConst VAR_ICE_STEP_COUNT, {need}')
            out.append('    VMJumpIf CMP_LT, L_GYV_Done')
            out.append(f'    gyi_actor {zx}, {zz}, 0x{ID_STAIRS[k]:02X}, GYI_STAIRS             // ramp {k}: ({x},{z})-({x},{z + 1})')
        out.append('L_GYV_Done:')
        out.append('    VMReturn')
        return out
    w('#ifdef HOENN_EMERALD')
    L.extend(version_block('e'))
    w('#else')
    L.extend(version_block('rs'))
    w('#endif')
    w('    .balign 4, 0')
    return '\n'.join(L) + '\n'

# ------------------------------------------------------------------------------------------------ main
def main(args):
    check = '--check' in args
    objs, ice, common12 = objects()
    want = {os.path.join(OBJ, d, f): data for d, files in objs.items() for f, data in files.items()}
    want[INC] = script(ice, common12).encode()
    bad = []
    for p, data in sorted(want.items()):
        have = open(p, 'rb').read() if os.path.exists(p) else None
        if have == data: continue
        if p.endswith('.nsbmd') and have is not None and check:   # (ToNsbmd: same model, compare the blocks' sizes)
            if len(have) == len(data): continue
        if check: bad.append(p); continue
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, 'wb').write(data)
        print('wrote', os.path.relpath(p, ROOT))
    for v in ('rs', 'e'):
        print(f'{v}: {len(ice[v])} thin-ice tiles, rooms 1+2 shared {len(common12)}, own {[t for t in ice[v] if room_of(t) in (1, 2) and t not in common12]}')
    if check:
        print('differs:', *[os.path.relpath(p, ROOT) for p in bad]) if bad else print('sootopolis_ice: files up to date')
        return 1 if bad else 0
    return 0

if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
