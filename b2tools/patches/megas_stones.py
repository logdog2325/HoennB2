"""The Mega Stones in the world (notes/MEGA_EVOLUTION_RESEARCH.md "Resume here"): HoennB2's side of the shared module's
megas_stones.c. data/megas_config.json "stones" has every place: an item ball, or a person who gives it (a gift).

The gate (megas_stones.c, hooked by megas.py apply_code at CheckNPCSpawnFlag, before any actor of a zone is made): a
stone ball shows only on a save with FLAG_MEGA_EVOLUTION (Birch's ninth answer YES; NO saves and saves from before
Megas never have it) and the gate flag (FLAG_RECEIVED_DEVON_SCOPE: Steven's Key Stone on Route 120), its own extra
flags (after the crisis / the Champion, other regions), and while its own flag is clear (the item-ball script sets it
when you take it). Nothing is set or cleared at a zone change, so the balls need no zone script at all.

The balls: Black 2's item-ball scripts of file 1240 (Script_n: script 6999 + n, flag 1099 + n), slots 361-400 (no
Hoenn ball uses one: data/hoenn_items.json up to 133, Emerald's up to 184); each slot's Script_n gives its stone.
data/story/megas/stones.json has the ball objects (story.py places them when megas.enabled(), as our C).

The gifts: a person's script calls mg_gift_<slot> (src/field_scripts/scenes/megas_gifts.inc, generated) right after the
greeting; it tests the same flags in the script (FLAG_MEGA_EVOLUTION, the gate, the gift's own) and sets 1099 + slot
when given. Its lines go after the room text file's own, per version (megas.py text: src/text/megas/[<version>/]
overrides_megas.json). A new giver (the Altaria fan) is a person object whose flag is a stone flag: the gate shows her.

  python3 b2tools/patches/megas_stones.py gen     writes data/story/megas/stones.json, scenes/megas_gifts.inc and the
                                                  slots' stones in src/field_scripts/1240_items.s and emerald/1240_items.s
                                                  (then `megas.py text` for the gifts' lines)
  python3 b2tools/patches/megas_stones.py check   offline, read-only (temporary files only): the places against the
      config and the stone list (every in-game stone placed once per version but the not_placed ones); the slots free;
      the generated files current; each ball's tile in its version's Gen 3 map (walkable, nobody and nothing else on
      it, reached on foot or by surfing, not the only way through); its zone; and the proof that NO saves and older
      saves never see a stone ball, per zone: megas_stones.c compiled for this computer with each version's table and
      run on the flag states of a NO save, an older save (every flag but FLAG_MEGA_EVOLUTION) and a YES save before and
      after each condition; FLAG_MEGA_EVOLUTION set nowhere but Birch's ninth answer (our scripts, Black 2's, every
      release tag); no other object, script or data file uses a stone flag or script; the gifts: each giver's script
      includes megas_gifts.inc and calls its macro once (a new person: from her ScriptEntry), its lines after the room's
      own in each version (no other text set touches those files), fitting the window.
"""
import glob, json, os, re, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
import megas  # noqa: E402

VERSIONS = ('sapphire', 'ruby', 'emerald')
STORY = os.path.join(ROOT, 'data', 'story', 'megas', 'stones.json')
ITEMS_1240 = [os.path.join(ROOT, 'src', 'field_scripts', '1240_items.s'),
              os.path.join(ROOT, 'src', 'field_scripts', 'emerald', '1240_items.s')]
BALL_MODEL = 110
UID0 = 564                 # a stone object's uid: UID0 + slot - 360 = 565..596, low bytes 53..84. Saves keep a person's uid
                           # in 8 bits, so the low byte must be unique in its zone and not a follower's (0xfb, 0xfc,
                           # followers.UIDS): 53..99 is used by no person in any zone of the three versions (checked
                           # 2026-12-03 on Emerald round 2 + S/R rc1). 500 gave 507/508 = the follower's, and 515/526 =
                           # uids 3/14 in Steven's house and the Contest Lobby.
BLACK2_SCRIPTS = os.path.join(ROOT, 'external', 'pokebw2', 'data', 'field_scripts')


def cfg():
    return megas.config()['stones']


def flag_of(n): return 1099 + n
def script_of(n): return 6999 + n


def resolve(p, ver):
    """A place as `ver` has it ("<key>_<ver>" replaces "<key>"), or None when it is not in that version"""
    if ver not in p.get('versions', VERSIONS) or p.get('skip_' + ver): return None
    sfx = '_' + ver
    out = {k: v for k, v in p.items() if not any(k.endswith('_' + w) for w in VERSIONS)}
    out.update({k[:-len(sfx)]: v for k, v in p.items() if k.endswith(sfx)})
    return out


def megas_of(p):
    return p['mega'] if isinstance(p['mega'], list) else [p['mega']]


def stones_of(p, m=None):
    m = m or megas.model()
    return [m.form_of(x)[2] for x in megas_of(p)]


def balls(ver):
    return [q for q in (resolve(p, ver) for p in cfg()['places'] if p['how'] == 'ball') if q]


def gifts(ver):
    return [q for q in (resolve(p, ver) for p in cfg()['places'] if p['how'] == 'gift') if q]


def people(ver):
    """the gifts' new people (a gift with "npc"), as places: slot = the person's own flag slot, its giver's slot"""
    out = []
    for g in gifts(ver):
        if 'npc' not in g: continue
        n = resolve(dict(g['npc'], map=g['map']), ver)
        out.append(dict(n, gift=g['slot']))
    return out


def stones_header(ver):
    """megas_core config_header's `stones` for this version: a row per ball and per gift person (no extra flags)"""
    c = cfg()
    rows = [(flag_of(b['slot']), [megas.hoenn_id(f) for f in b.get('need', [])]) for b in balls(ver)]
    rows += [(flag_of(n['slot']), []) for n in people(ver)]
    return {'gate': megas.hoenn_id(c['gate']), 'first': flag_of(c['first_slot']), 'last': flag_of(c['last_slot']),
            'rows': rows}


# ---- generated files -----------------------------------------------------------------------------------------------
def story_objects():
    objs = []
    for p in cfg()['places']:
        if p['how'] != 'ball': continue
        n = p['slot']
        o = {'kind': 'npc', 'map': p['map'], 'at': p['at'], 'uid': UID0 + n - 360, 'model': BALL_MODEL,
             'script': script_of(n), 'flag': flag_of(n), 'dir': 1, 'move': 0}
        for k, v in p.items():
            if any(k.endswith('_' + w) for w in VERSIONS) and k.split('_')[0] in ('map', 'at', 'zone', 'x', 'z', 'main'):
                o[k] = v
        for w in VERSIONS:
            if w not in p.get('versions', VERSIONS): o['skip_' + w] = True
        o['what'] = f'Mega Stone ball, slot {n}: {", ".join(megas_of(p))} ({p["what"]}); megas_stones.c shows it'
        objs.append(o)
    for p in cfg()['places']:
        if p['how'] != 'gift' or 'npc' not in p: continue
        q = p['npc']
        o = {'kind': 'npc', 'map': p['map'], 'at': q['at'], 'uid': UID0 + q['slot'] - 360, 'model': q['model'],
             'script': q['entry'], 'flag': flag_of(q['slot']), 'dir': q.get('dir', 1), 'move': q.get('move', 0)}
        o.update({k: v for k, v in q.items() if k.startswith('at_')})
        for w in VERSIONS:
            if w not in p.get('versions', VERSIONS): o['skip_' + w] = True
        o['what'] = f'gift person, slot {p["slot"]} ({", ".join(megas_of(p))}): {q["what"]}'
        objs.append(o)
    return {'_doc': 'The Mega Stone balls (written by b2tools/patches/megas_stones.py gen from data/megas_config.json '
                    '"stones"; do not edit). Placed by story.py only when megas.enabled(); megas_stones.c (our C, hooked '
                    'at CheckNPCSpawnFlag) shows each only on a save with FLAG_MEGA_EVOLUTION, the Key Stone and its '
                    'own conditions, until picked up.', 'objects': objs}


SCRIPT_RE = re.compile(r'^Script_(\d+):((?:\n(?!Script_|L_).*)*)', re.M)


def fix_1240(s, m=None):
    """file 1240's text with each ball slot's Script_n giving its stone (one); converter/gen_items.py calls this too"""
    want = {}
    for p in cfg()['places']:
        if p['how'] == 'ball':
            st = stones_of(p, m)
            assert len(st) == 1, p
            assert want.get(p['slot'], st[0]) == st[0], f'slot {p["slot"]}: two stones'
            want[p['slot']] = st[0]

    def fix(mt):
        n = int(mt.group(1)); body = mt.group(2)
        if n not in want: return mt.group(0)
        body = re.sub(r'WorkSetConst 0x800c, \w+', f'WorkSetConst 0x800c, {want[n]}', body, count=1)
        body = re.sub(r'WorkSetConst 0x800d, \w+', 'WorkSetConst 0x800d, 1', body, count=1)
        return f'Script_{n}:{body}'
    return SCRIPT_RE.sub(fix, s)


# ---- the gifts: their lines (megas.py text puts them in each version's Mega text) and macros ----------------------------
GIFTS_INC = os.path.join(ROOT, 'src', 'field_scripts', 'scenes', 'megas_gifts.inc')
LINE_ORDER = ('give', 'after', 'full', 'ask')


def _rooms():
    return json.load(open(os.path.join(ROOT, 'data', 'hoenn_interiors.json')))['rooms']


def text_file(g, ver):
    """(the giver's room text file in `ver`: src/text/script/<ver>/NNNN_*.txt over the shared one, as version.overlay
    picks it for text.py; its line count = the first gift line)"""
    p = os.path.join(ROOT, g['text'])
    if ver != 'sapphire':
        alt = glob.glob(os.path.join(os.path.dirname(p), ver, os.path.basename(p)[:4] + '*.txt'))
        assert len(alt) <= 1, alt
        p = alt[0] if alt else p
    return p, len(open(p, encoding='utf-8').read().rstrip('\n').split('\n'))


def gift_text(ver):
    """{'script/<room's own text number>_<name>.txt': {line: text}} for `ver` (lines after the file's own)"""
    out = {}
    rooms = _rooms()
    for g in gifts(ver):
        p, first = text_file(g, ver)
        key = 'script/%04d%s' % (rooms[g['map']]['own_text'], os.path.basename(p)[4:])
        out.setdefault(key, {}).update({str(first + i): g['lines'][k].replace('\n', '\\n')
                                        for i, k in enumerate(LINE_ORDER) if k in g['lines']})
    return out


def gifts_inc():
    c = cfg()
    m = megas.model()
    L = ['// GENERATED by b2tools/patches/megas_stones.py gen from data/megas_config.json "stones" (the gifts): do not edit.',
         '// The Mega Stone gifts (notes/MEGA_EVOLUTION_RESEARCH.md). A giver\'s script calls mg_gift_<slot> right after its',
         '// greeting: on a save without FLAG_MEGA_EVOLUTION (NO saves, saves from before Megas), before the Key Stone',
         '// (FLAG_RECEIVED_DEVON_SCOPE), without the gift\'s conditions or once given, it jumps to `skip` (the person\'s own',
         '// script, as before); else its lines, the stone(s) and the received flag (1099 + slot). Lines: MG_T<slot> + 0 give,',
         '// 1 after, 2 Bag full, 3 ask (megas.py text appends them to the room\'s text file, per version).',
         '#ifndef MEGAS_GIFTS_INC', '#define MEGAS_GIFTS_INC']
    for p in c['places']:
        if p['how'] != 'gift': continue
        firsts = {v: text_file(p, v)[1] for v in VERSIONS if v in p.get('versions', VERSIONS)}
        if len(set(firsts.values())) == 1:
            L.append(f'#define MG_T{p["slot"]} {list(firsts.values())[0]}')
        else:
            L += ['#if defined(HOENN_EMERALD)', f'#define MG_T{p["slot"]} {firsts["emerald"]}', '#elif defined(HOENN_RUBY)',
                  f'#define MG_T{p["slot"]} {firsts["ruby"]}', '#else', f'#define MG_T{p["slot"]} {firsts["sapphire"]}', '#endif']
    for p in c['places']:
        if p['how'] != 'gift': continue
        n, f, T = p['slot'], flag_of(p['slot']), f'MG_T{p["slot"]}'
        st = stones_of(p, m)
        L += ['', f'// {p["giver"]}: {", ".join(megas_of(p))} ({p["what"]})', f'    .macro mg_gift_{n} skip',
              f'    h_goto_if_unset {megas.config()["flag"]}, \\skip', f'    h_goto_if_unset {c["gate"]}, \\skip']
        L += [f'    h_goto_if_unset {x}, \\skip' for x in p.get('need', [])]
        if len(st) == 3:                      # the starter stones: the two the player's starter is not
            f2 = flag_of(p['slot2'])
            L += [f'    h_goto_if_set {f2}, \\skip', '    h_goto_if_eq VAR_STARTER_MON, 0, .Lmgt\\@',
                  '    h_goto_if_eq VAR_STARTER_MON, 1, .Lmgc\\@',
                  f'    mg_two_{n} {st[0]}, {st[1]}                // Mudkip', '.Lmgt\\@:',
                  f'    mg_two_{n} {st[1]}, {st[2]}                // Treecko', '.Lmgc\\@:',
                  f'    mg_two_{n} {st[0]}, {st[2]}                // Torchic', '    .endm', '',
                  f'    .macro mg_two_{n} a, b',
                  f'    h_goto_if_set {f}, .Lmg2\\@                // the first given (the Bag was full for the second)',
                  '    h_buffer_player', f'    h_msgbox ({T} + 0)', '    h_closemessage', '    h_giveitem \\a',
                  '    h_goto_if_eq HLIB_RESULT, 0, .Lmgf\\@', f'    h_setflag {f}', '.Lmg2\\@:', '    h_giveitem \\b',
                  '    h_goto_if_eq HLIB_RESULT, 0, .Lmgf\\@', f'    h_setflag {f2}', f'    h_msgbox ({T} + 1)', '    h_release',
                  '.Lmgf\\@:', f'    h_bag_is_full ({T} + 2)', '    h_release', '    .endm']
            continue
        assert len(st) == 1, p
        L.append(f'    h_goto_if_set {f}, \\skip')
        if 'show' in p:                       # shown a Pokémon of this species in the party
            L += [f'    PokePartyGetCountBySpecies {p["show"]}, HLIB_RESULT', '    h_goto_if_eq HLIB_RESULT, 0, .Lmga\\@']
        L += ['    h_buffer_player', f'    h_msgbox ({T} + 0)', '    h_closemessage', f'    h_giveitem {st[0]}',
              '    h_goto_if_eq HLIB_RESULT, 0, .Lmgf\\@', f'    h_setflag {f}', f'    h_msgbox ({T} + 1)', '    h_release',
              '.Lmgf\\@:', f'    h_bag_is_full ({T} + 2)', '    h_release']
        if 'show' in p:
            L += ['.Lmga\\@:', f'    h_msgbox ({T} + 3)', '    h_release']
        L.append('    .endm')
    L += ['#endif', '']
    return '\n'.join(L)


def _wanted():
    out = {STORY: json.dumps(story_objects(), indent=1, ensure_ascii=False) + '\n', GIFTS_INC: gifts_inc()}
    m = megas.model()
    for p in ITEMS_1240:
        out[p] = fix_1240(open(p, encoding='utf-8').read(), m)
    return out


def gen():
    os.makedirs(os.path.dirname(STORY), exist_ok=True)
    done = []
    for p, text in _wanted().items():
        if not os.path.exists(p) or open(p, encoding='utf-8').read() != text:
            open(p, 'w', encoding='utf-8').write(text); done.append(os.path.relpath(p, ROOT))
    return 'written: ' + (', '.join(done) if done else 'nothing (current)')


# ---- per version (run with HOENN_VERSION set: the world and map readers follow it) ---------------------------------------
def _version_object(o, ver):
    """version.version_object (a story object as `ver` places it, None when skipped); here too for trees whose version.py
    predates it (sr-next)"""
    sfx = '_' + ver
    over = {k[:-len(sfx)]: v for k, v in o.items() if k.endswith(sfx) and len(k) > len(sfx)}
    o = dict(o, **over) if over else o
    return None if o.get('skip') else o


def _taken(name, ver):
    """tiles of `name` other story objects use in `ver`"""
    out = set()
    for p in sorted(set(glob.glob(os.path.join(ROOT, 'data', 'story', '**', '*.json'), recursive=True))):
        if os.path.abspath(p) == STORY: continue
        try: objs = json.load(open(p)).get('objects', [])
        except (ValueError, OSError): continue
        for o in objs:
            o = _version_object(o, ver)
            if o and o.get('map') == name and 'at' in o and 'zone' not in o: out.add(tuple(o['at']))
    return out


def _tile(b, ver):
    """[] when the ball's tile is fine in this version's Gen 3 map, else what is wrong"""
    from collections import deque
    sys.path.insert(0, os.path.join(ROOT, 'converter'))
    from gba import world_repo, MetatileRenderer
    import outdoor_check as oc
    name, (x, y) = b['map'], b['at']
    r = world_repo()
    mj = r.map_json(name)
    g, lay = r.layout_grid(mj['layout'])
    mr = MetatileRenderer(r, lay['primary_tileset'], lay['secondary_tileset'])
    H, W = g.shape
    bad = []
    occ = {(o['x'], o['y']): 'a map object' for o in mj.get('object_events') or []}
    warps = {(w['x'], w['y']) for w in mj.get('warp_events') or []}
    occ.update({k: 'a warp' for k in warps})
    occ.update({(e['x'], e['y']): 'a sign / hidden item' for e in mj.get('bg_events') or []})
    occ.update({(e['x'], e['y']): 'a trigger' for e in mj.get('coord_events') or []})
    occ.update({k: 'a story object' for k in _taken(name, ver)})
    if (x, y) in occ: bad.append(f'{occ[(x, y)]} is on ({x},{y})')
    cell = lambda t: int(g[t[1], t[0]])
    beh = lambda t: mr.behavior(cell(t) & 0x3ff)
    inside = lambda t: 0 <= t[0] < W and 0 <= t[1] < H
    land = lambda t: inside(t) and (cell(t) >> 10) & 3 == 0 and not oc.surfable(beh(t)) and beh(t) not in (0x38, 0x39, 0x3a, 0x3b)
    water = lambda t: inside(t) and (cell(t) >> 10) & 3 == 0 and oc.surfable(beh(t))
    elev = lambda t: cell(t) >> 12
    step = lambda a, c: elev(a) in (0, 15) or elev(c) in (0, 15) or elev(a) == elev(c)
    if not inside((x, y)) or not land((x, y)): return bad + [f'({x},{y}) is not walkable land']
    if beh((x, y)) in (0x02, 0x03): bad.append(f'({x},{y}) is tall grass')
    surf = bool(b.get('surf'))
    ok = lambda t: land(t) or (surf and water(t))
    starts = {(wx + dx, wy + dy) for wx, wy in warps for dx, dy in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1))}
    starts |= {(i, j) for i in range(W) for j in (0, H - 1)} | {(i, j) for j in range(H) for i in (0, W - 1)}

    def reach(blocked=None):
        seen = {s for s in starts if ok(s) and s != blocked}
        q = deque(seen)
        while q:
            a = q.popleft()
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                c = (a[0] + dx, a[1] + dy)
                if c in seen or c == blocked or not ok(c): continue
                if land(a) and land(c) and not step(a, c): continue
                seen.add(c); q.append(c)
        return seen
    R = reach()
    if (x, y) not in R: bad.append(f'({x},{y}) is not reached from a warp or the map edge' + (' (on foot)' if not surf else ''))
    elif len(reach((x, y))) != len(R) - 1: bad.append(f'({x},{y}) is the only way to other tiles (a ball there blocks them)')
    if any((x + dx, y + dy) in warps for dx in (-1, 0, 1) for dy in (-1, 0, 1)): bad.append(f'({x},{y}) is next to a warp')
    return bad


def _zone(b):
    """(zone, x, z) of a ball as story.py places it in this version"""
    import version
    if 'zone' in b: return b['zone'], b['x'], b['z']
    rooms = json.load(open(os.path.join(ROOT, 'data', 'hoenn_interiors.json')))['rooms']
    m, (ax, ay) = b['map'], b['at']
    rooms_dir = os.environ.get('HOENN_INTERIORS_DIR') or os.path.join(ROOT, 'work', 'interiors')
    if m in rooms:
        mr = version.room_variant(m) if version.is_emerald() and os.path.exists(
            os.path.join(rooms_dir, version.room_variant(m), 'room.json')) else m
        ox, oz = json.load(open(os.path.join(rooms_dir, mr, 'room.json')))['origin']
        return rooms[m]['zone'], ax + ox, ay + oz
    import world as W
    from story import W_zone_of
    wd = version.world_dir()
    c, lay = W.load()
    _, _, main = W.compose(c, lay)
    wj = json.load(open(os.path.join(wd, 'world.json')))
    if m in main:
        cells = {(e['cx'], e['cz']): e['zone'] for e in wj['cells']}
        wx, wz = main[m]['ox'] + ax, main[m]['oz'] + ay
        return W_zone_of(cells, wx, wz, wj.get('zone_rects', [])), wx, wz
    for _, _, fm, fo in W.standalone_frames(c):
        if m in fm:
            wx, wz = fm[m]['ox'] + ax, fm[m]['oz'] + ay
            return W_zone_of(fo, wx, wz, ()), wx, wz
    raise KeyError(m)


def version_report():
    """JSON for this HOENN_VERSION: each ball's tile problems and zone"""
    import version
    ver = version.VERSION
    out = []
    for b in balls(ver) + people(ver):
        try: z = _zone(b)
        except Exception as e: z = f'zone not found ({type(e).__name__}: {e})'
        if 'zone' in b:          # an Emerald-only room: its tiles are the zone's from the room's origin
            ox, oz = json.load(open(os.path.join(ROOT, 'work', 'interiors', b['map'], 'room.json')))['origin']
            if (b['x'], b['z']) != (b['at'][0] + ox, b['at'][1] + oz): z = f'zone tiles {b["x"], b["z"]} != at + origin'
        out.append({'slot': b['slot'], 'map': b['map'], 'at': b['at'], 'zone': z, 'tile': _tile(b, ver)})
    return out


# ---- the gate on this computer ---------------------------------------------------------------------------------------
HARNESS = r'''
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
typedef unsigned int u32;
u32 Megas_SpawnFlag(void *ev, u32 flag);
static unsigned char F[8192];
u32 EventWork_FlagGet(void *ev, u32 flag) { return ev == F && flag < 8192 ? F[flag] : 0; }
int main(void) {
    char line[65536];
    while (fgets(line, sizeof line, stdin)) {     /* "<flag> <ALL|NULL|n|-n> ..." */
        char *t = strtok(line, " \n");
        u32 flag = (u32)atoi(t);
        void *ev = F;
        memset(F, 0, sizeof F);
        while ((t = strtok(NULL, " \n"))) {
            if (!strcmp(t, "ALL")) memset(F, 1, sizeof F);
            else if (!strcmp(t, "NULL")) ev = 0;
            else if (t[0] == '-') F[atoi(t + 1)] = 0;
            else F[atoi(t)] = 1;
        }
        printf("%u\n", Megas_SpawnFlag(ev, flag));
    }
    return 0;
}
'''


def gate_runner(ver, tmp):
    """compile megas_stones.c + the harness for this computer with `ver`'s table -> run(lines) -> [0/1]"""
    m = megas.model()
    d = os.path.join(tmp, ver)
    os.makedirs(d, exist_ok=True)
    hdr = m.config_header(megas.hoenn_id(megas.config()['flag']), megas.config()['battle_text_first'],
                          megas.cast(m, ver), megas.twins(ver), stones=stones_header(ver))
    open(os.path.join(d, 'megas_config.h'), 'w').write(hdr)
    open(os.path.join(d, 'harness.c'), 'w').write(HARNESS)
    exe = os.path.join(d, 'gate')
    src = os.path.join(os.path.dirname(HERE), 'megas', 'megas_stones.c')
    subprocess.run(['cc', '-O1', '-DMEGAS_HOST_TEST', '-I', d, '-o', exe, src, os.path.join(d, 'harness.c')],
                   check=True, capture_output=True)

    def run(lines):
        r = subprocess.run([exe], input='\n'.join(lines) + '\n', capture_output=True, text=True, check=True)
        return [int(v) for v in r.stdout.split()]
    return run


def gate_cases(ver):
    """[(flag, state words, expected, label)] for every ball of `ver` and the range's edges"""
    st = stones_header(ver)
    mf, gate = megas.hoenn_id(megas.config()['flag']), st['gate']
    cases = []
    for f, need in st['rows']:
        yes = [str(mf), str(gate)] + [str(n) for n in need]
        cases += [(f, [], 1, 'NO save (no flags)'),
                  (f, ['ALL', f'-{mf}'], 1, 'older save / NO save (every flag but FLAG_MEGA_EVOLUTION)'),
                  (f, ['ALL', f'-{mf}', f'-{f}'], 1, 'older save, its own flag clear too'),
                  (f, [str(mf)], 1, 'YES, before the Key Stone'),
                  (f, ['ALL', f'-{gate}', f'-{f}'], 1, 'YES, everything but the Key Stone'),
                  (f, yes, 0, 'YES with the Key Stone and its conditions: shown'),
                  (f, yes + [str(f)], 1, 'YES, picked up'),
                  (f, ['ALL', f'-{f}', 'NULL'], 1, 'no EventWork')]
        cases += [(f, ['ALL', f'-{f}', f'-{n}'], 1, f'YES, condition {n} not met') for n in need]
    rowf = {f for f, _ in st['rows']}
    for f in range(st['first'], st['last'] + 1):
        if f not in rowf: cases.append((f, ['ALL', f'-{f}'], 1, 'a stone flag without a ball: never shown'))
    for f in (st['first'] - 1, st['last'] + 1, 1, megas.hoenn_id('FLAG_SYS_GAME_CLEAR')):
        cases += [(f, [], 0, 'another flag, clear: as Black 2 (shown)'), (f, [str(f)], 1, 'another flag, set: as Black 2')]
    return cases


# ---- the check ------------------------------------------------------------------------------------------------------
def _set_sites(names_re, numbers):
    """script lines that set one of these flags: [(file, line)]"""
    pat = re.compile(r'(h_setflag|FlagSet|setflag|h_clearflag|FlagReset|clearflag)\s+(%s)\b' % '|'.join(
        [names_re] + [str(n) for n in numbers]))
    hits = []
    for p in glob.glob(os.path.join(ROOT, 'src', 'field_scripts', '**', '*'), recursive=True):
        if not p.endswith(('.s', '.inc')) or os.path.abspath(p) == GIFTS_INC: continue   # (the gifts': step 7)
        for i, line in enumerate(open(p, encoding='utf-8', errors='ignore'), 1):
            if pat.search(line.split('//')[0]): hits.append((os.path.relpath(p, ROOT), i, line.strip()))
    return hits


WINDOW_PX = 208          # a line's width in Black 2's font 0, the player's name as 7 W's (Sapphire's lines here: <= 222)


def _defines(src, ver):
    """{name: int} of the #defines `ver`'s build sees (#if / #elif defined(HOENN_<VER>), #else, #endif; one level)"""
    out, live, taken = {}, [True], [True]
    for line in src.split('\n'):
        t = line.strip()
        mt = re.match(r'#(if|elif)\s+defined\((HOENN_\w+)\)', t)
        if mt:
            hit = mt.group(2) == 'HOENN_' + ver.upper()
            if mt.group(1) == 'if': live.append(hit); taken.append(hit)
            else: live[-1] = hit and not taken[-1]; taken[-1] |= hit
        elif t.startswith('#else'): live[-1] = not taken[-1]; taken[-1] = True
        elif t.startswith('#endif') and len(live) > 1: live.pop(); taken.pop()
        elif all(live):
            mt = re.match(r'#define\s+(\w+)\s+(\d+)\s*$', t)
            if mt: out[mt.group(1)] = int(mt.group(2))
    return out


def _labels_of(src):
    """{label: the code lines under it, to the next label of the file's top level}"""
    out, cur = {}, None
    for line in src.split('\n'):
        mt = re.match(r'^(\w+):', line)
        if mt: cur = mt.group(1); out[cur] = []
        elif cur: out[cur].append(line.split('//')[0])
    return out


def check_gifts():
    """[what is wrong] with the gifts: scripts, text, flags (prints what it checked)"""
    import b2font
    font = b2font.load(0)
    c = cfg()
    out = []
    inc = open(GIFTS_INC, encoding='utf-8').read() if os.path.exists(GIFTS_INC) else ''
    rooms = _rooms()
    em_rooms = json.load(open(os.path.join(ROOT, 'data', 'emerald', 'hoenn_interiors.json'))).get('rooms', {})
    others = [p for p in glob.glob(os.path.join(ROOT, 'src', 'text', '**', '*.json'), recursive=True)
              if os.sep + 'megas' + os.sep not in p]
    texts = {v: json.load(open(megas.text_path(v), encoding='utf-8')) for v in VERSIONS}
    want_sets = {}
    for g in (p for p in c['places'] if p['how'] == 'gift'):
        n = g['slot']
        want_sets[flag_of(n)] = n
        if 'slot2' in g: want_sets[flag_of(g['slot2'])] = g['slot2']
        src = open(os.path.join(ROOT, g['script']), encoding='utf-8').read()
        code = '\n'.join(l.split('//')[0] for l in src.split('\n'))
        if not re.search(r'^#include "scenes/megas_gifts\.inc"', src, re.M): out.append(f'{g["script"]}: no megas_gifts.inc')
        calls = re.findall(r'^\s*mg_gift_%d\s+(\w+)' % n, code, re.M)
        if len(calls) != 1: out.append(f'{g["script"]}: mg_gift_{n} called {len(calls)} times'); continue
        if not re.search(r'^%s:' % calls[0], code, re.M): out.append(f'{g["script"]}: no label {calls[0]}')
        labs = _labels_of(code)
        who = [k for k, v in labs.items() if any(re.match(r'\s*mg_gift_%d\b' % n, x) for x in v)]
        entries = re.findall(r'^\s*ScriptEntry\s+(\w+)', code, re.M)
        if not who or who[0] not in entries: out.append(f'{g["script"]}: mg_gift_{n} not in a ScriptEntry\'s script ({who})')
        elif 'npc' in g and entries.index(who[0]) + 1 != g['npc']['entry']:
            out.append(f'{g["script"]}: {who[0]} is entry {entries.index(who[0]) + 1}, the person has {g["npc"]["entry"]}')
        keys = [k for k in LINE_ORDER if k in g['lines']]
        if keys != (['give', 'after', 'full', 'ask'] if 'show' in g else ['give', 'after', 'full']):
            out.append(f'slot {n}: lines {keys}')
        r = rooms[g['map']]
        if g['map'] in em_rooms and em_rooms[g['map']].get('own_text', r['own_text']) != r['own_text']:
            out.append(f'{g["map"]}: Emerald\'s own_text differs')
        nums = {'%04d' % r['own_text'], '%04d' % r['text']}
        for p in others:
            try: d = json.load(open(p, encoding='utf-8'))
            except (ValueError, OSError): continue
            hit = [k for k in d if isinstance(k, str) and k.startswith('script/') and k[7:11] in nums]
            if hit: out.append(f'{os.path.relpath(p, ROOT)} also changes {hit}')
        for ver in VERSIONS:
            if ver not in g.get('versions', VERSIONS): continue
            path, first = text_file(g, ver)
            if _defines(inc, ver).get(f'MG_T{n}') != first: out.append(f'{ver} slot {n}: MG_T{n} != {first} (lines of {path})')
            key = 'script/%04d%s' % (r['own_text'], os.path.basename(path)[4:])
            want = {str(first + i): g['lines'][k].replace('\n', '\\n') for i, k in enumerate(keys)}
            if texts[ver].get(key) != want: out.append(f'{ver}: {os.path.relpath(megas.text_path(ver), ROOT)} {key} != slot {n}\'s lines')
            for k in keys:
                t = g['lines'][k].replace('{0100:0}', 'W' * 7)
                for seg in re.split(r'\{be0[01]\}|\n', t):
                    if '{' in seg or '}' in seg: out.append(f'slot {n} {k}: a code other than the name and be00/be01: {seg!r}')
                    elif font.width(seg) > WINDOW_PX: out.append(f'slot {n} {k}: {seg!r} is {font.width(seg)} px')
                    elif any(not font.has(ch) for ch in seg): out.append(f'slot {n} {k}: a character font 0 lacks in {seg!r}')
            print(f'  {ver:8} slot {n} {g["map"]}: lines {first}-{first + len(keys) - 1} of {os.path.relpath(path, ROOT)} '
                  f'(as {key}), MG_T{n} = {first}')
        print(f'  slot {n}: {g["script"]} {who[0] if who else "?"} calls mg_gift_{n} once, skip label {calls[0]}'
              + (f'; the person is ScriptEntry {g["npc"]["entry"]}' if 'npc' in g else ''))
    sets = {}
    for f in re.findall(r'h_setflag (\d+)', inc): sets[int(f)] = sets.get(int(f), 0) + 1
    if set(sets) != set(want_sets): out.append(f'megas_gifts.inc sets {sorted(sets)}, the gifts\' flags are {sorted(want_sets)}')
    objs = {o['flag'] for o in story_objects()['objects']}
    if objs & set(want_sets): out.append(f'a gift\'s received flag is an object\'s flag: {sorted(objs & set(want_sets))}')
    print(f'  megas_gifts.inc sets only the gifts\' received flags {sorted(want_sets)} (no object has one); lines fit '
          f'{WINDOW_PX} px with a 7-letter name' if not out else '')
    return out


def check():
    import version  # noqa: F401
    m = megas.model()
    c = cfg()
    ok = True

    def bad(msg):
        nonlocal ok
        ok = False
        print('  BAD: ' + msg)
    # 1. places against the config and the stone list
    print('places:')
    slots = [p['slot'] for p in c['places']] + [p['slot2'] for p in c['places'] if 'slot2' in p] + \
        [p['npc']['slot'] for p in c['places'] if 'npc' in p]           # (a gift's second stone, a new giver's flag)
    if len(set(slots)) != len(slots): bad(f'a slot twice: {sorted(s for s in slots if slots.count(s) > 1)}')
    for s in slots:
        if not c['first_slot'] <= s <= c['last_slot'] or s in c['skip_slots']: bad(f'slot {s} outside the range')
    used = set()
    for p in (os.path.join(ROOT, 'data', 'hoenn_items.json'), os.path.join(ROOT, 'data', 'emerald', 'hoenn_items.json')):
        used |= {v['n'] for v in json.load(open(p))['balls'].values()}
    if used & set(slots): bad(f'slots Hoenn item balls use: {sorted(used & set(slots))}')
    print(f'  {len(c["places"])} places, {len(slots)} slots {min(slots)}-{max(slots)} (skipped: {c["skip_slots"]}); '
          f'Hoenn item balls use up to {max(used)}')
    for p in c['places']:
        for x in megas_of(p):
            if x not in m.cfg['in_game']: bad(f'slot {p["slot"]}: {x} is not an in-game Mega')
        for f in p.get('need', []): megas.hoenn_id(f)
    for ver in VERSIONS:
        have = {}
        for p in balls(ver) + gifts(ver):
            for x in megas_of(p): have.setdefault(x, []).append(p['slot'])
        skip = set(c['not_placed']['all']) | set(c['not_placed'].get(ver, []))
        missing = [x for x in m.cfg['in_game'] if x not in have and x not in skip]
        twice = {x: s for x, s in have.items() if len(s) > 1}
        if missing: bad(f'{ver}: no place for {missing}')
        if twice: bad(f'{ver}: two places for {twice}')
        if set(have) & skip: bad(f'{ver}: placed though not_placed: {sorted(set(have) & skip)}')
        print(f'  {ver:8} {len(balls(ver))} balls, {len(gifts(ver))} gifts; every in-game stone placed once '
              f'(not placed: {sorted(skip & set(m.cfg["in_game"]))})' if not (missing or twice) else '')
    # 2. generated files
    stale = [os.path.relpath(p, ROOT) for p, t in _wanted().items()
             if not os.path.exists(p) or open(p, encoding='utf-8').read() != t]
    if stale: bad(f'not current (run `megas_stones.py gen`): {stale}')
    else: print('generated files: current (data/story/megas/stones.json, scenes/megas_gifts.inc, both 1240_items.s)')
    story_src = open(os.path.join(HERE, 'story.py'), encoding='utf-8').read()
    if "'story', 'megas'" not in story_src or 'megas.enabled()' not in story_src:
        bad('story.py does not place data/story/megas/*.json under megas.enabled()')
    # 3. no other user of a stone flag / script
    lo, hi = flag_of(c['first_slot']), flag_of(c['last_slot'])
    others = []
    for p in glob.glob(os.path.join(ROOT, 'data', '**', '*.json'), recursive=True):
        if os.path.abspath(p) in (STORY, os.path.abspath(megas.CONFIG)): continue
        try: d = json.load(open(p, encoding='utf-8'))
        except (ValueError, OSError, UnicodeDecodeError): continue
        stack = [d]
        while stack:
            v = stack.pop()
            if isinstance(v, list): stack.extend(v)
            elif isinstance(v, dict):
                if isinstance(v.get('flag'), int) and lo <= v['flag'] <= hi: others.append(f'{os.path.relpath(p, ROOT)} flag {v["flag"]}')
                if isinstance(v.get('script'), int) and script_of(c['first_slot']) <= v['script'] <= script_of(c['last_slot']):
                    others.append(f'{os.path.relpath(p, ROOT)} script {v["script"]}')
                stack.extend(v.values())
    hh = open(megas.HOENN_H).read()
    names = [n for n, v in re.findall(r'#define\s+(FLAG_\w+)\s+(\d+)', hh) if lo <= int(v) <= hi]
    if names: others.append(f'hoenn.h names a stone flag: {names}')
    sets = _set_sites(r'(?!)', range(lo, hi + 1))
    others += [f'{f}:{i} {t}' for f, i, t in sets]
    b2 = []
    for p in sorted(glob.glob(os.path.join(BLACK2_SCRIPTS, '*.s'))):
        for i, line in enumerate(open(p, errors='ignore'), 1):
            mt = re.search(r'Flag(Set|Reset)\s+(\d+)\b', line)
            if mt and lo <= int(mt.group(2)) <= hi: b2.append((os.path.basename(p), i, int(mt.group(2))))
    for f, i, fl in b2:
        if fl - 1099 not in c['skip_slots']: others.append(f'Black 2 {f}:{i} sets {fl} (slot {fl - 1099} is not skipped)')
    if others: bad('another user of a stone flag or script: ' + '; '.join(others))
    else: print(f'stone flags {lo}-{hi} / scripts {script_of(c["first_slot"])}-{script_of(c["last_slot"])}: no other '
                f'object, data file, hoenn.h name or script of ours; Black 2 scripts: {b2} (its slots skipped)')
    # 4. FLAG_MEGA_EVOLUTION: set only by Birch's ninth answer
    mf = megas.hoenn_id(megas.config()['flag'])
    sets = _set_sites(megas.config()['flag'], [mf, hex(mf)])
    if sets: bad(f'{megas.config()["flag"]} set by a script: {sets}')
    pys = [os.path.relpath(p, ROOT) for p in glob.glob(os.path.join(ROOT, 'b2tools', '**', '*.py'), recursive=True)
           if megas.config()['flag'] in open(p, errors='ignore').read() and not p.endswith(('megas.py', 'megas_stones.py'))]
    if pys != [os.path.join('b2tools', 'patches', 'fairy.py')]: bad(f'build code naming {megas.config()["flag"]}: {pys}')
    b2 = [f for f in glob.glob(os.path.join(BLACK2_SCRIPTS, '*.s'))
          if re.search(r'Flag(Set|Reset)\s+(%d|%#x)\b' % (mf, mf), open(f, errors='ignore').read())]
    if b2: bad(f'Black 2 scripts set {mf}: {b2}')
    tags = subprocess.run(['git', 'tag'], cwd=ROOT, capture_output=True, text=True).stdout.split()
    old = []
    for t in tags:
        r = subprocess.run(['git', 'grep', '-nE', r'(FlagSet|setflag|h_setflag)\s+(%d|%s)\b' % (mf, megas.config()['flag']),
                            t, '--', 'src'], cwd=ROOT, capture_output=True, text=True)
        if r.stdout.strip(): old.append(t)
    if old: bad(f'releases whose scripts set flag {mf}: {old}')
    print(f'{megas.config()["flag"]} ({mf}): no script sets it (ours: {len(glob.glob(os.path.join(ROOT, "src", "field_scripts", "**", "*.s"), recursive=True))} '
          f'.s files and the .inc scenes; Black 2\'s {len(glob.glob(os.path.join(BLACK2_SCRIPTS, "*.s")))}; the {len(tags)} '
          f'release tags {(tags[0] + ".." + tags[-1]) if tags else "(none in this tree)"}); only fairy.py\'s intro list (Birch\'s ninth answer YES) sets it'
          if not (sets or b2 or old) else '')
    # 5. tiles and zones (each version in its own process: the map and world readers follow HOENN_VERSION)
    reports = {}
    for ver in VERSIONS:
        r = subprocess.run([sys.executable, os.path.abspath(__file__), '_report'], cwd=ROOT, capture_output=True,
                           text=True, env=dict(os.environ, HOENN_VERSION=ver))
        if r.returncode: bad(f'{ver}: tile / zone report failed: {r.stderr[-800:]}'); continue
        reports[ver] = {e['slot']: e for e in json.loads(r.stdout.strip().split('\n')[-1])}
    # 6. the gate, per version and zone
    names = m.stone_names()
    with tempfile.TemporaryDirectory() as tmp:
        for ver in VERSIONS:
            run = gate_runner(ver, tmp)
            cases = gate_cases(ver)
            got = run([' '.join([str(f)] + w) for f, w, _, _ in cases])
            wrong = [(f, lab, g) for (f, w, e, lab), g in zip(cases, got) if g != e]
            for f, lab, g in wrong: bad(f'{ver} flag {f}: {lab}: Megas_SpawnFlag returned {g}')
            print(f'\n{ver}: megas_stones.c on {len(cases)} flag states, {len(cases) - len(wrong)} as expected '
                  f'(1 = not made, 0 = made)')
            by_zone = {}
            spots = [(b['map'], tuple(b['at'])) for b in balls(ver) + people(ver)]
            if len(set(spots)) != len(spots): bad(f'{ver}: two of our objects on one tile: '
                                                  f'{sorted(x for x in spots if spots.count(x) > 1)}')
            for b in balls(ver) + people(ver):
                e = reports.get(ver, {}).get(b['slot'], {})
                z = e.get('zone')
                for t in e.get('tile', []): bad(f'{ver} slot {b["slot"]} {b["map"]}: {t}')
                if not isinstance(z, list): bad(f'{ver} slot {b["slot"]} {b["map"]}: {z}'); z = ['?', '?', '?']
                by_zone.setdefault(z[0], []).append((b, z))
            for zone in sorted(by_zone, key=str):
                for b, z in by_zone[zone]:
                    f = flag_of(b['slot'])
                    res = {lab: g for (ff, w, e, lab), g in zip(cases, got) if ff == f}
                    no = 'hidden' if res.get('NO save (no flags)') == 1 and res.get(
                        'older save / NO save (every flag but FLAG_MEGA_EVOLUTION)') == 1 and res.get(
                        'older save, its own flag clear too') == 1 else 'SHOWN'
                    yes = 'shown' if res.get('YES with the Key Stone and its conditions: shown') == 0 else 'NOT SHOWN'
                    if no != 'hidden' or yes != 'shown': bad(f'{ver} zone {zone} slot {b["slot"]}: NO/old {no}, YES {yes}')
                    what = (f'{names[stones_of(b, m)[0]]}, slot {b["slot"]} flag {f} script {script_of(b["slot"])}'
                            if 'gift' not in b else f'the giver of slot {b["gift"]} (a person), flag {f}')
                    print(f'  zone {zone:>4} {b["map"]:32} ({b["at"][0]},{b["at"][1]}) -> zone tile ({z[1]},{z[2]}) '
                          f'{what}; needs {["FLAG_MEGA_EVOLUTION", c["gate"]] + b.get("need", [])}: NO / older saves '
                          f'{no}, YES {yes}')
    # 7. the gifts
    print('\ngifts:')
    for bad_msg in check_gifts(): bad(bad_msg)
    return ok


if __name__ == '__main__':
    cmd = sys.argv[1:]
    if cmd == ['gen']: print(gen())
    elif cmd == ['check']: sys.exit(0 if check() else 1)
    elif cmd == ['_report']: print(json.dumps(version_report()))
    else: print(__doc__)
