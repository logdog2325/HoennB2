"""Assemble src/field_scripts/NNNN_*.s with the decomp's field-script macros (clang, as the decomp's build does) and put
each one into the script archive a/0/5/6 as entry NNNN."""
import os, sys, json, glob, subprocess, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import narcio, version
ROOT = os.path.join(os.path.dirname(__file__), '..', '..')
SRC = os.path.join(ROOT, 'src', 'field_scripts')   # + src/field_scripts/ruby/ in a Ruby build (version.overlay)
import b2decomp  # noqa: E402  (the Black 2 decomp's source tree and build base: notes/POKEBW2_UPGRADE.md section 7)
DECOMP = b2decomp.SRC
LLVM = '/opt/homebrew/opt/llvm/bin'

def assemble(src):
    """Assemble one field-script source with the decomp's macros; returns the binary."""
    with tempfile.TemporaryDirectory() as t:
        o, b = os.path.join(t, 'x.o'), os.path.join(t, 'x.bin')
        test = [a for v in ('HOENN_TEST_PARTY', 'HOENN_TEST_TRUCK', 'HOENN_TEST_SPRITES', 'HOENN_TEST_MOVES', 'HOENN_TEST_TWO', 'HOENN_TEST_GAME_CLEAR', 'HOENN_TEST_COMMON') if os.environ.get(v) for a in ('-D', v)]   # see 0778 Script_9 / Script_1 / Script_2; scenes/Route131.inc
        # chapter test switches (notes/STORY_PORTING.md "Test switches"): every HOENN_TEST_CH<n>=v in the environment
        # is passed on as -D HOENN_TEST_CH<n>=v, so a chapter's scene file can #ifdef its start-of-chapter setup
        test += [a for k, v in sorted(os.environ.items()) if k.startswith('HOENN_TEST_CH') for a in ('-D', f'{k}={v}')]
        if os.environ.get('HOENN_TEST_SPRITES'):  # "trainer,code" (or 1 = 345,353): Littleroot's town sign (0778 Script_1)
            v = os.environ['HOENN_TEST_SPRITES']; trainer, code = v.split(',') if ',' in v else ('345', '353')
            test += ['-D', f'TEST_SPRITES_TRAINER={trainer}', '-D', f'TEST_SPRITES_CODE={code}']
        if os.environ.get('HOENN_TEST_WARP'):     # "zone,x,z": Littleroot's town sign warps there (0778 Script_1)
            zone, x, z = os.environ['HOENN_TEST_WARP'].split(',')
            test += ['-D', 'HOENN_TEST_WARP', '-D', f'TEST_WARP_ZONE={zone}', '-D', f'TEST_WARP_X={x}', '-D', f'TEST_WARP_Z={z}']
        test += version.ASM_DEFINES      # -D HOENN_SAPPHIRE / HOENN_RUBY, HOENN_VERSION_ID (src/include/hoenn_version.inc)
        if os.environ.get('HOENN_BERRY_PLANTING', '1') != '0':   # berry planting (notes/BERRY_PLANTING.md; off by default:
            test += ['-D', 'HOENN_BERRY_PLANTING']          #  1241_hidden_items.s, scenes/Route130.inc)
        if b2decomp.c_on():                      # the followers' talk script (needs our C: notes/FOLLOWERS.md)
            test += ['-D', 'HOENN_FOLLOWERS', '-D', 'HOENN_DEXNAV',   # (and the DexNav's: notes/DEXNAV.md; the Safari
                     '-D', 'HOENN_SAFARI',                            #  Zone's announcements, 1260: check_safari; the
                     '-D', 'HOENN_OTHER_REGIONS']                     #  other regions' lab worker, 0792: notes/OTHER_REGIONS_PLAN.md)
        subprocess.run([f'{LLVM}/clang', '--target=armv5te-none-eabi', '-x', 'assembler-with-cpp', '-c', *test,
                        '-I', f'{DECOMP}/include', '-I', f'{DECOMP}/lib/nitro/include', '-I', f'{DECOMP}/build/include/generated',   # the newer decomp's generated constants headers (notes/POKEBW2_UPGRADE.md; absent = ignored)
                        '-I', os.path.join(ROOT, 'src', 'include'), '-I', os.path.join(ROOT, 'src', 'field_scripts'), '-D', 'BLACK2',   # field_scripts: "common/x.inc" (notes/STORY_COMMON.md)
                        '-o', o, os.path.abspath(src)], check=True, cwd=DECOMP)
        # an unknown name (e.g. a FLAG_ without #include "hoenn.h") would silently assemble as 0: refuse it
        undef = subprocess.run([f'{LLVM}/llvm-nm', '--undefined-only', o], capture_output=True, text=True, check=True).stdout.split()
        undef = [w for w in undef if w != 'U']
        if undef: raise SystemExit(f'{src}: undefined names {undef}')
        subprocess.run([f'{LLVM}/llvm-objcopy', '-O', 'binary', o, b], check=True)
        return open(b, 'rb').read()

def source_for(num):
    """Our source file for script-archive entry num, or None."""
    found = version.overlay(SRC, f'{num:04d}_*.s')      # a Ruby file in src/field_scripts/ruby/ replaces Sapphire's
    return found[0] if found else None

def room_numbers():
    """Black 2 script-file number of a Hoenn room -> the room's own number after Black 2's files
    (data/hoenn_interiors.json own_scripts/own_init, converter/allocate_interiors.py): room files are named after the
    zone's Black 2 numbers but must not overwrite Black 2's files (code reads some directly: a cold boot hung)."""
    p = os.path.join(ROOT, 'data', 'hoenn_interiors.json')
    # (version.load_json: an Emerald build adds data/emerald/hoenn_interiors.json's claimed rooms, the Battle Frontier's;
    # Sapphire and Ruby have no such file: the same numbers as before; frontier_factory_dome 2026-10-12)
    rooms = version.load_json(p)['rooms'].values() if os.path.exists(p) else []
    return {r[a]: r[b] for r in rooms if 'own_scripts' in r for a, b in (('scripts', 'own_scripts'), ('init_scripts', 'own_init'))}

LOCAL_WORK_MAX = 0x8061   # a script's own works: Black 2's ScriptWork.localWork[0x62] (pokebw2 include/field/field_script.h)

def check_local_works():
    """Refuse script works 0x8062-0x80FF in our sources (hof_fix 2026-10-25): past localWork[0x62] they write over the
    ScriptWork's own pointers (actorAnmProc, stadiumTrainers, subwork) and the next heap block. The Hall of Fame's
    0x8066/0x8067 became ScriptWork.subwork, freed when the script ended: a data abort (black screen) on melonDS, Delta
    and hardware; DeSmuME has no protection unit and went on. Comments are skipped."""
    import re, glob
    bad = []
    paths = glob.glob(os.path.join(SRC, '**', '*.s'), recursive=True) + glob.glob(os.path.join(SRC, '**', '*.inc'), recursive=True)
    paths += glob.glob(os.path.join(ROOT, 'src', 'include', '*.inc'))
    for p in paths:
        for n, line in enumerate(open(p, encoding='utf-8', errors='replace'), 1):
            code = re.sub(r'/\*.*?\*/', '', line.split('//')[0])
            for m in re.finditer(r'\b0x(80[0-9a-fA-F]{2})\b', code):
                if int(m.group(1), 16) > LOCAL_WORK_MAX:
                    bad.append(f'{os.path.relpath(p, ROOT)}:{n}: {m.group(0)}')
    if bad:
        raise SystemExit('scripts: script works past 0x8061 (Black 2 has 0x8000-0x8061 only):\n  ' + '\n  '.join(bad))

def check_safari():
    """The Safari Zone's ids that our C (the decomp's include/hoennb2/safari.h) shares with the scripts and texts: the state
    var (hoenn.h), the two announcements' global script numbers (1260's entries: 10380 + index) and the battle bag's two
    lines (src/text/overrides_safari.json). Only with our C on and the header there."""
    import re
    hdr = os.path.join(DECOMP, 'include', 'hoennb2', 'safari.h')
    if not b2decomp.c_on() or not os.path.exists(hdr):
        return
    c = {k: int(v, 0) for k, v in re.findall(r'^#define (HOENNB2_\w+) (0x[0-9A-Fa-f]+|\d+)', open(hdr).read(), re.M)}
    h = open(os.path.join(ROOT, 'src', 'include', 'hoenn.h')).read()
    var = int(re.search(r'^#define VAR_SAFARI_ZONE_STATE\s+(0x[0-9A-Fa-f]+)', h, re.M).group(1), 16)
    assert var == c['HOENNB2_VAR_SAFARI_ZONE_STATE'], f'VAR_SAFARI_ZONE_STATE {var:#x} is not safari.h\'s'
    entries = re.findall(r'^\s*ScriptEntry (\w+)', open(source_for(1260)).read(), re.M)
    for name, key in (('Script_SafariTimesUp', 'HOENNB2_SCRID_SAFARI_TIMES_UP'),
                      ('Script_SafariOutOfBalls', 'HOENNB2_SCRID_SAFARI_OUT_OF_BALLS'),
                      ('Script_SafariOutOfBallsSilent', 'HOENNB2_SCRID_SAFARI_OUT_OF_BALLS_SILENT')):
        assert 10380 + entries.index(name) == c[key], f'{name} is not global script {c[key]}'
    overrides = json.load(open(os.path.join(ROOT, 'src', 'text', 'overrides_safari.json'), encoding='utf-8'))
    lines = overrides['system/0001.txt']
    for key in ('HOENNB2_MSG_SAFARI_BALLS_ONLY', 'HOENNB2_MSG_SAFARI_BALLS_OUTSIDE'):
        assert str(c[key]) in lines, f'{key} {c[key]} is not a line of overrides_safari.json'
    # the Safari battle's lines (include/hoennb2/safari_battle.h, notes/SAFARI_BATTLE.md): text 434's, in this order
    hdr2 = os.path.join(DECOMP, 'include', 'hoennb2', 'safari_battle.h')
    if os.path.exists(hdr2):
        b = {k: int(v, 0) for k, v in re.findall(r'^#define (HOENNB2_\w+) (0x[0-9A-Fa-f]+|\d+)', open(hdr2).read(), re.M)}
        assert b['HOENNB2_SAFARI_TEXT_FILE'] == 434, 'the Safari battle reads text 434 (overrides_safari.json)'
        script = overrides['script/0434.txt']
        for key, words in (('THREW_POKEBLOCK', 'threw a Pokéblock'), ('CURIOUS', 'curious'), ('CREPT_CLOSER', 'crept closer'),
                           ('CANT_GET_CLOSER', 'get any closer'), ('WATCHING', 'watching'),
                           ('OUT_OF_BALLS', 'out of'), ('BOX_FULL', 'Box is full')):
            n = b['HOENNB2_SAFARI_TEXT_' + key]
            assert words in script.get(str(n), ''), f'HOENNB2_SAFARI_TEXT_{key} {n}: not its line in overrides_safari.json'
        for n, words in ((b['HOENNB2_SAFARI_TEXT_CURIOUS'] + 1, 'enthralled'), (b['HOENNB2_SAFARI_TEXT_CURIOUS'] + 2, 'ignored')):
            assert words in script.get(str(n), ''), f'text 434 line {n} is not the "{words}" line'

def apply(files):
    check_local_works()
    check_safari()
    entries = narcio.load(files, 56)
    done = []
    moved = room_numbers()
    for src in version.overlay(SRC, '*.s'):
        num = moved.get(int(os.path.basename(src)[:4]), int(os.path.basename(src)[:4]))
        while len(entries) <= num: entries.append(b'')    # new files after Black 2's (rooms' own script files)
        entries[num] = assemble(src)
        done.append(f'{num} ({len(entries[num])} B)')
    while moved and len(entries) <= max(moved.values()): entries.append(b'')   # every room's own number exists (as
    # the files before it: a room whose number lies past the last source, e.g. a cave's init file, had none; caves_east)
    narcio.save(files, 56, entries)
    return 'scripts ' + ', '.join(done)
