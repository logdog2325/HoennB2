#!/usr/bin/env python3
"""The Safari battle's rules, checked on the Mac (notes/SAFARI_BATTLE.md): compiles the decomp's
src/hoennb2/safari_battle/safari_logic.c with the host's clang (SAFARI_LOGIC_HOST) and compares every function with this
file's own reading of Gen 3 (pokeemerald battle_main.c / battle_util.c / battle_ai_script_commands.c /
battle_script_commands.c; pokeruby the same tables in data/btl_attrs.s), case by case:
  - the start: every catch rate 0-255 -> safariCatchFactor, the escape factor 3;
  - the flee roll: every factor 0-20 x every random 0-99;
  - Go Near: five in a row from every start factor (the fourth and fifth "can't get any closer" still change both);
  - Pokéblocks: every sequence of up to four results from every escape factor 0-20 (Gen 3's escape-factor-0 glitch kept);
  - the Safari Ball: every catch factor 0-20 against fixed random streams (the shakes and the catch);
and that the scene's nature table (safari_scene.c PokeblockGain) is overlay 347's (pokeblock_logic.c).
    python3 b2tools/safari_battle_check.py           (no game files, no ROM; writes only work/agents/safari_battle/host/)"""
import itertools, math, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DECOMP = os.path.join(ROOT, 'external', 'pokebw2_new')
LOGIC = os.path.join(DECOMP, 'src', 'hoennb2', 'safari_battle', 'safari_logic.c')
HEADER = os.path.join(DECOMP, 'include', 'hoennb2', 'safari_battle.h')
OUT = os.path.join(ROOT, 'work', 'agents', 'safari_battle', 'host')


# ---- Gen 3, read from the decomps --------------------------------------------------------------------------------------------
GO_NEAR_CATCH, GO_NEAR_ESCAPE = [4, 3, 2, 1], [4, 4, 4, 4]
PKBL = [[0, 0, 0], [3, 5, 0], [2, 3, 0], [1, 2, 0], [1, 1, 0]]


def g3_start(rate):
    return dict(catch=rate * 100 // 1275 & 0xff, escape=3, near=0, pkbl=0)


def g3_go_near(s):
    s['catch'] = min(20, s['catch'] + GO_NEAR_CATCH[s['near']])
    s['escape'] = min(20, s['escape'] + GO_NEAR_ESCAPE[s['near']])
    if s['near'] < 3:
        s['near'] += 1
        return 1
    return 0


def g3_pokeblock(s, result):
    if s['pkbl'] < 3:
        s['pkbl'] += 1
    if s['escape'] > 1:
        t = PKBL[s['pkbl']][result]
        s['escape'] = 1 if s['escape'] < t else s['escape'] - t      # pokeemerald without BUGFIX
    return result


def g3_shakes(catch, randoms):
    rate = catch * 1275 // 100 & 0xff
    odds = (rate * 15 // 10) // 3          # (maxHP * 3 - hp * 2) / (3 * maxHP) at full HP: a third
    if odds > 254:
        return 4
    if odds == 0:
        return 0
    odds = 1048560 // math.isqrt(math.isqrt(16711680 // odds))
    shakes = 0
    for r in randoms:
        if shakes >= 4 or not r < odds:
            break
        shakes += 1
    return shakes


# ---- the decomp's C, on the host ---------------------------------------------------------------------------------------------
HARNESS = r'''
#include <stdio.h>
#include "safari_logic_host.h"
static unsigned sRandoms[8]; static int sNext;
static u32 Next(void) { return sRandoms[sNext++]; }
int main(void) {
    SafariBattleParam p; unsigned a, b, c, d, n; int i;
    char cmd[16];
    while (scanf("%15s", cmd) == 1) {
        if (cmd[0] == 'S') { scanf("%u", &a); SafariLogic_Start(&p, a);
            printf("%u %u %u %u\n", p.safariCatchFactor, p.safariEscapeFactor, p.safariGoNearCounter, p.safariPkblThrowCounter); }
        else if (cmd[0] == 'F') { scanf("%u %u", &a, &b); p.safariEscapeFactor = a; printf("%u\n", SafariLogic_FleeRoll(&p, b)); }
        else if (cmd[0] == 'G') { scanf("%u %u %u", &a, &b, &c); p.safariCatchFactor = a; p.safariEscapeFactor = b;
            p.safariGoNearCounter = c; d = SafariLogic_GoNear(&p);
            printf("%u %u %u %u\n", d, p.safariCatchFactor, p.safariEscapeFactor, p.safariGoNearCounter); }
        else if (cmd[0] == 'P') { scanf("%u %u %d", &a, &b, &i); p.safariEscapeFactor = a; p.safariPkblThrowCounter = b;
            d = SafariLogic_ThrowPokeblock(&p, i); printf("%u %u %u\n", d, p.safariEscapeFactor, p.safariPkblThrowCounter); }
        else if (cmd[0] == 'B') { scanf("%u", &a); p.safariCatchFactor = a; for (n = 0; n < 8; n++) scanf("%u", &sRandoms[n]);
            sNext = 0; printf("%u\n", SafariLogic_BallShakes(&p, Next)); }
    }
    return 0;
}
'''


def build():
    os.makedirs(OUT, exist_ok=True)
    text = open(HEADER).read()
    struct = re.search(r'typedef struct \{.*?\} SafariBattleParam;', text, re.S).group(0)
    struct = struct.replace('GameData *', 'void *').replace('BtlSetup *', 'void *').replace('PartyPkm *', 'void *')
    protos = '\n'.join(re.findall(r'^(?:void|u32|BOOL) SafariLogic_\w+\(.*?\);', text, re.M | re.S))
    shim = ('#include <stdint.h>\ntypedef uint8_t u8; typedef uint16_t u16; typedef uint32_t u32; typedef int32_t s32;\n'
            'typedef int BOOL;\n#define TRUE 1\n#define FALSE 0\n#define HOENNB2 1\n' + struct + '\n' + protos + '\n')
    open(os.path.join(OUT, 'safari_logic_host.h'), 'w').write(shim)
    open(os.path.join(OUT, 'harness.c'), 'w').write(HARNESS)
    exe = os.path.join(OUT, 'safari_logic_check')
    subprocess.run(['clang', '-O1', '-Wall', '-Werror', '-DSAFARI_LOGIC_HOST', '-I', OUT, LOGIC,
                    os.path.join(OUT, 'harness.c'), '-o', exe], check=True)
    return exe


def main():
    exe = build()
    cases, expect = [], []
    for rate in range(256):
        s = g3_start(rate)
        cases.append(f'S {rate}'); expect.append(f"{s['catch']} {s['escape']} 0 0")
    for f in range(21):
        for r in range(100):
            cases.append(f'F {f} {r}'); expect.append(str(int(r < f * 5)))
    for c0 in range(21):
        s = dict(catch=c0, escape=3, near=0, pkbl=0)
        for _ in range(5):
            cases.append(f"G {s['catch']} {s['escape']} {s['near']}")
            d = g3_go_near(s)
            expect.append(f"{d} {s['catch']} {s['escape']} {s['near']}")
    gains = {0: 0, 1: 7, 2: -4}
    for e0 in range(21):
        for seq in itertools.product(range(3), repeat=4):
            s = dict(catch=0, escape=e0, near=0, pkbl=0)
            for result in seq:
                cases.append(f"P {s['escape']} {s['pkbl']} {gains[result]}")
                g3_pokeblock(s, result)
                expect.append(f"{result} {s['escape']} {s['pkbl']}")
    streams = [[0] * 8, [65535] * 8, [30000, 40000, 20000, 60000, 1, 2, 3, 4], [12345, 54321, 33333, 22222] * 2]
    streams += [[(i * 7919 + k * 104729) % 65536 for k in range(8)] for i in range(40)]
    for c in range(21):
        for st in streams:
            cases.append(f'B {c} ' + ' '.join(map(str, st))); expect.append(str(g3_shakes(c, st)))
    out = subprocess.run([exe], input='\n'.join(cases) + '\n', capture_output=True, text=True, check=True).stdout.split('\n')
    bad = [(c, e, o) for c, e, o in zip(cases, expect, out) if e != o]
    assert len(out) >= len(cases), f'the harness answered {len(out)} of {len(cases)}'
    # the nature table: the scene's copy against overlay 347's
    table = lambda p: re.findall(r'\{ ?(-?\d+), ?(-?\d+), ?(-?\d+), ?(-?\d+), ?(-?\d+) ?\}',
                                 re.search(r'sNatureFlavor\[25\]\[5\] = \{(.*?)\};', open(p).read(), re.S).group(1))
    scene = table(os.path.join(DECOMP, 'src', 'hoennb2', 'safari_battle', 'safari_scene.c'))
    case = table(os.path.join(DECOMP, 'src', 'hoennb2', 'pokeblock', 'pokeblock_logic.c'))
    assert len(scene) == 25 and scene == case, 'safari_scene.c PokeblockGain\'s nature table is not pokeblock_logic.c\'s'
    if bad:
        for c, e, o in bad[:20]:
            print('MISMATCH', c, 'expected', e, 'got', o)
        raise SystemExit(f'safari_battle_check: {len(bad)} of {len(cases)} cases differ')
    # a summary for the notes: the catch chance a ball by factor
    pct = []
    for c in (3, 7, 10, 14, 20):
        rate = c * 1275 // 100 & 0xff
        odds = (rate * 15 // 10) // 3
        b = 1048560 // math.isqrt(math.isqrt(16711680 // odds))
        pct.append(f'{c}: {100 * (min(b, 65536) / 65536) ** 4:.1f}%')
    print(f'safari_battle_check: {len(cases)} cases match Gen 3; nature table = overlay 347\'s; a ball catches',
          ', '.join(pct))


if __name__ == '__main__':
    main()
