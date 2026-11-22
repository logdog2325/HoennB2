"""Offline check of a built ROM for the currents' art and the Sootopolis Gym's cracked ice (visuals agent, 2026-11-22;
notes/TERRAIN_WATER.md "Current art", notes/INTERIORS.md "Sootopolis Gym ice").

    HOENN_VERSION=sapphire|ruby|emerald python3 visuals_check.py ROM.nds|files_dir

1. a/0/6/8 (terrain SRT animations): files 0 and 47 (area 2's) carry a sea_nagare01 track (240 frames) and file 16
   (the d0 caves' area 332) one of 480 frames, t falling 0.25 a frame (Route 17/18's, file 44); the archive is as long
   as Black 2's (no layout change: patches/hoenn_textures.py current_anims replaces unused tracks in place).
2. a/0/1/3: area 2's four records name SRT file 0 or 47, area 332 file 16.
3. a/0/1/4: the overworld's sets (areas 2-5) and the d0 caves' set 332 hold the texture sea_nagare01.
4. a/0/0/8: the overworld chunks that draw sea_nagare01 (Routes 132-134), Seafloor Cavern Rooms 6 / 7 draw it; every
   chunk drawing it stays within Black 2's 110,600-byte chunk buffer.
5. a/0/4/7 + a/0/4/8: objects 0x2006-0x2008 are 3D objects whose models are this version's (b2tools/sootopolis_ice.py).
6. zone 23 (Sootopolis Gym 1F): its chunk is a 'GC' chunk; layer 1 lies 32 units under every thin-ice and ramp tile
   of this version and equals layer 0 everywhere else.
Exit status 1 on any failure."""
import json, os, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import nsbtx, version
from npc_check import Files

BASE = os.path.join(ROOT, 'external', 'pokebw2', 'build', 'b2_us', 'files')
CHUNK_LIMIT = 110600

def srt_tracks(d):
    """{material: (frames, [(info, data)] * 5, anim bytes)} of a BTA0's one animation."""
    s0 = struct.unpack_from('<I', d, 0x10)[0]
    (_, ent), = nsbtx._dict(d, s0 + 8)
    a = d[s0 + struct.unpack_from('<I', ent, 0)[0]:]
    n = struct.unpack_from('<H', a, 4)[0]
    return {m: (n, [struct.unpack_from('<II', e, 8 * k) for k in range(5)], a) for m, e in nsbtx._dict(a, 8)}

def gf(d):
    n = struct.unpack_from('<H', d, 2)[0]
    offs = struct.unpack_from('<%dI' % (n + 1), d, 4)
    return [d[offs[i]:offs[i + 1]] for i in range(n)]

def main(src):
    F = Files(src)
    bad, ok = [], []
    def check(cond, what):
        (ok if cond else bad).append(what)
    # 1. animations
    srt = F.narc(68)
    for f, frames in ((0, 240), (47, 240), (16, 480)):
        t = srt_tracks(srt[f]).get('sea_nagare01')
        good = t is not None and t[0] == frames and (t[1][4][0] & 0xF000FFFF) == frames
        if good:
            vals = struct.unpack_from(f'<{frames}i', t[2], t[1][4][1])
            good = all(v == -1024 * (k + 1) for k, v in enumerate(vals))
        check(good, f'a/0/6/8 file {f}: sea_nagare01 track, {frames} frames, t -0.25 a frame')
    base_len = os.path.getsize(os.path.join(BASE, 'a', '0', '6', '8'))
    check(len(F.read(F.arc(68))) == base_len, f'a/0/6/8 is {base_len} bytes, as Black 2\'s (no layout change)')
    # 2. area records
    area = F.read('a/0/1/3')
    srt_of = lambda a: area[a * 10 + 4]
    check(all(srt_of(a) in (0, 47) for a in range(2, 6)), f'areas 2-5 animate with SRT 0 / 47: {[srt_of(a) for a in range(2, 6)]}')
    check(srt_of(332) == 16, f'area 332 animates with SRT 16: {srt_of(332)}')
    # 3. textures
    tex = F.narc(14)
    for s in (2, 3, 4, 5, 332):
        names = {n for n, _ in nsbtx._parse(tex[s])['texs']}
        check('sea_nagare01' in names, f'map texture set {s} holds sea_nagare01')
    # 4. chunks
    chunks = F.narc(8)
    users = [i for i, c in enumerate(chunks) if b'sea_nagare01' in c[:min(len(c), 0x20000)]]
    check(len(users) >= 16, f'{len(users)} chunks draw sea_nagare01 (Routes 132-134 + seasons, Seafloor Rooms 6/7)')
    big = [(i, len(c)) for i, c in enumerate(chunks) if i in users and len(c) > CHUNK_LIMIT]
    check(not big, f'chunks with current art within {CHUNK_LIMIT} B (largest {max(len(chunks[i]) for i in users) if users else 0})')
    import zoneheaders
    H = zoneheaders.parse(F.narc(12)[0])
    mats = F.narc(9)
    def zone_chunks(z):
        m = mats[H[z]['matrix']]
        w, h = struct.unpack_from('<HH', m, 4)
        return [c for c in struct.unpack_from(f'<{w * h}I', m, 8) if c != 0xFFFFFFFF]
    rooms = version.load_json(os.path.join(ROOT, 'data', 'hoenn_interiors.json'))['rooms']
    for r in ('SeafloorCavern_Room6', 'SeafloorCavern_Room7'):
        cs = zone_chunks(rooms[r]['zone'])
        check(any(b'sea_nagare01' in chunks[c] for c in cs), f'{r} (zone {rooms[r]["zone"]}) draws sea_nagare01')
    # 5. 3D objects
    import sootopolis_ice as SI
    t = F.narc(47)[0]; sheets = F.narc(48)
    FMT = '<HBBBBBBBBBBBbbbHHHHH'
    em = version.is_emerald()
    for code, folder in ((SI.CODE_ROOMS12, 'ice-rooms12'), (SI.CODE_CRACK, 'ice-crack'), (SI.CODE_STAIRS, 'ice-stairs')):
        r = struct.unpack_from(FMT, t, 4 + 28 * (code - 0x1C1B))
        d = os.path.join(ROOT, 'src', 'objects3d', f'{code:04x}-{folder}')
        mf = os.path.join(d, 'model_emerald.nsbmd' if em else 'model.nsbmd')
        check(r[0] == code and r[1] == 2 and sheets[r[15]] == open(mf, 'rb').read(),
              f'object {code:#x} is the 3D {folder} with this version\'s model')
    # 6. the Gym's under-layer
    v = 'e' if em else 'rs'
    ice, _ = SI.gen3(v)
    cs = zone_chunks(23)
    c = chunks[cs[0]]
    check(c[:2] == b'GC', f'zone 23 chunk {cs[0]} is a two-layer (GC) chunk: {c[:2]}')
    if c[:2] == b'GC':
        secs = gf(c)
        l0, l1 = secs[1], secs[2]
        from terrain import heights
        lo = heights.flat_index(SI.UNDER_Y)
        want = {SI.zone_tile(x, z) for x, z in ice} | {SI.zone_tile(x, z + dz) for x, z in SI.RAMPS.values() for dz in (0, 1)}
        wrong = []
        for i in range(1024):
            a0, a1 = struct.unpack_from('<HHHH', l0, 4 + 8 * i), struct.unpack_from('<HHHH', l1, 4 + 8 * i)
            tile = (i % 32, i // 32)
            exp = (a0[0], lo, a0[2], a0[3]) if tile in want else a0
            if a1 != exp: wrong.append(tile)
        check(not wrong, f'zone 23 layer 1: {len(want)} tiles {SI.UNDER_Y} units under the floor, the rest as layer 0 {wrong[:6]}')
    for w in ok: print('ok  ', w)
    for w in bad: print('FAIL', w)
    print(f'visuals_check ({version.NAME}): {len(ok)} ok, {len(bad)} failed')
    return 1 if bad else 0

if __name__ == '__main__':
    sys.exit(main(sys.argv[1]))
