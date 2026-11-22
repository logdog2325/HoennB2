"""The Safari battle (notes/SAFARI_BATTLE.md; user decision 2026-11-13): overlay 350, the scene the decomp's
src/hoennb2/safari_battle/ links at the app address (tools/hoennb2/link_overlays.py APP_ADDRESS_OVERLAYS), into the ROM's
overlay table, as patches/contests.py puts 345-348 and patches/dexnav.py 349. Its art is compiled in
(include/hoennb2/safari_battle_art.h, b2tools/safari_battle_art.py) and its text is src/text/overrides_safari.json's
(text.py), so this module has no NitroFS part. Runs after dexnav (build_rom.py's list): ids stay contiguous.
Its link-map checks: the scene ends before overlay 168 (0x021DDA60), which it loads beside itself, as Entree Forest's
overlay 172 does."""
import os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

OVERLAY = 350
OV168_START = 0x021DDA60   # the battle view, which the scene loads (config/b2_us/arm9/overlays/ov168/delinks.txt)


def _sym(name, code):
    import decomp_build
    return decomp_build.symbol(name, code)


def apply_code(code):
    start = _sym(f'OV{OVERLAY}_TEXT_START', code)
    if start is None:
        return 'safari_battle: this decomp has no Safari battle (src/hoennb2/safari_battle/, overlay 350)'
    bss, end = _sym(f'OV{OVERLAY}_BSS_START', code), _sym(f'OV{OVERLAY}_BSS_END', code)
    ctor, ctor_end = _sym(f'OV{OVERLAY}_CTOR_START', code), _sym(f'OV{OVERLAY}_CTOR_END', code)
    assert end <= OV168_START, f'safari_battle: overlay {OVERLAY} ends at {end:#x}, over overlay 168 at {OV168_START:#x}'
    yml = os.path.join(code, 'arm9_overlays.yaml')
    text = open(yml).read()
    rows = re.split(r'(?m)^(?=  - id: )', text)
    head, rows = rows[0], rows[1:]
    have = {int(re.match(r'  - id: (\d+)', r).group(1)) for r in rows}
    if OVERLAY in have:
        return f'safari_battle: overlay {OVERLAY} already in the table'
    path = os.path.join(code, f'arm9_ov{OVERLAY:03d}.bin')
    assert os.path.getsize(path) == bss - start, f'{path}: {os.path.getsize(path)} B, the link says {bss - start}'
    rows.append(f'  - id: {OVERLAY}\n    base_address: {start}\n    code_size: {bss - start}\n    bss_size: {end - bss}\n'
                f'    ctor_start: {ctor}\n    ctor_end: {ctor_end}\n    file_id: {OVERLAY}\n'
                f'    compressed: false\n    signed: false\n    file_name: {path}\n')
    rows.sort(key=lambda r: int(re.match(r'  - id: (\d+)', r).group(1)))
    ids = [int(re.match(r'  - id: (\d+)', r).group(1)) for r in rows]
    assert ids == list(range(ids[0], ids[0] + len(ids))), f'safari_battle: overlay ids not contiguous: {ids[-6:]}'
    if os.path.islink(yml):
        os.unlink(yml)
    open(yml, 'w').write(head + ''.join(r.rstrip('\n') + '\n' for r in rows))
    return f'safari_battle: overlay {OVERLAY} ({end - start} B at {start:#x}, ends {OV168_START - end} B before overlay 168)'
