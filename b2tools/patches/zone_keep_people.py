"""Weather lines keep their people (map_polish 2026-11-22; notes/MAP_POLISH.md point 4, user decision 2026-11-22).

Black 2 swaps zone the moment the player's tile is in another zone (ov036 fieldmap.c Field_SwapZoneByMatrix 0x02180bf4,
run every frame by Field_CheckDoRealTimeLoad): DeleteAllActors (ov012 0x02167a9c, keeps only the player and flag-0x20
actors), EventData_Reset + EventData_LoadEntities (the new zone's entity file), BGM, fog, weather, camera box, place
name, zone-init scripts, then Field_HotswapSpawnActors (ov036 0x02180d34: SpawnAllZoneNPCs). The fixed-weather parts
(patches/fixed_weather.py: Route 123's 586 and 550, Route 119's 608 and 609, Route 113's ash 611, Route 111's sandstorm
610, Jagged Pass 612, Mt. Pyre 613, Emerald's Safari Zone 436) copy their map zone's header, entity file included, so
stepping over one of their lines deleted and respawned the very same people: in DeSmuME on Route 123 (v20.2 / v3.2)
the man and all the berry trees vanished 4-8 frames after the step, the man came back at his start after ~16 frames,
the trees after ~60 (screenshots/map_polish/sheet_p4_route123_weather_line*.png). Walkers snapped back to their start.

The patch (zone_keep_people.c, in ITCM after the other patches' code, the arena literal arm9 0x0207B400 as rods.py):
  ov036 0x02180c4a  bl DeleteAllActors           -> bl KP_Delete  (KP_Decide: same entity file as the zone being left?
                                                    then remember it and keep the actors, else DeleteAllActors)
  ov036 0x02180d02  bl Field_HotswapSpawnActors  -> bl KP_Spawn   (no respawn when kept)
The entity data is still reloaded (the same file: the actors' entries come back byte for byte), and weather, music, fog,
banner, camera box and the zone-init scripts change as before. A zone pair that does not share an entity file (every
other line, and every warp: those do not go through this function) behaves exactly as before. The kept actors still
carry the zone id they were spawned with; Black 2 reads it only in its Join Avenue/resort code (ov137)."""
import os, re, struct, subprocess, sys, tempfile, importlib.util

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
LLVM = '/opt/homebrew/opt/llvm/bin'
ITCM_BASE, ARENA_ITCM_LIT, ARM9 = 0x01FF8000, 0x0207B400, 0x02004000
OV036 = 0x0217F600
DELETE_CALL, DELETE_ALL_ACTORS = 0x02180C4A, 0x02167A9C
SPAWN_CALL, HOTSWAP_SPAWN = 0x02180D02, 0x02180D34


def _roamers():
    spec = importlib.util.spec_from_file_location('roamers_link', os.path.join(HERE, 'roamers.py'))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


def _bl(src, dst):
    off = dst - (src + 4)
    assert -(1 << 22) <= off < (1 << 22) and not off & 1, hex(off)
    return struct.pack('<HH', 0xF000 | (off >> 12) & 0x7FF, 0xF800 | (off >> 1) & 0x7FF)


def _put(d, base, addr, old, new, what):
    o = addr - base
    cur = bytes(d[o:o + len(new)])
    assert cur in (old, new), f'{what} at {addr:#x}: {cur.hex()} (expected {old.hex()})'
    d[o:o + len(new)] = new


def _load(code, name):
    p = os.path.join(code, name); return p, bytearray(open(p, 'rb').read())


def _save(p, d):
    if os.path.islink(p): os.unlink(p)
    open(p + '.tmp', 'wb').write(d); os.replace(p + '.tmp', p)


def build(base, workdir):
    """zone_keep_people.c linked at base + 4 (the keep flag is the byte at base)."""
    obj = os.path.join(workdir, 'zone_keep_people.o')
    subprocess.run([f'{LLVM}/clang', '--target=thumbv5te-none-eabi', '-mthumb', '-march=armv5te', '-Os', '-ffreestanding',
                    '-fno-builtin', '-fno-jump-tables', '-fno-pic', '-fno-unwind-tables', '-fno-asynchronous-unwind-tables',
                    '-fno-exceptions', '-fno-common', '-mno-unaligned-access', '-Wall', '-Werror', f'-DKEEP_VAR={base:#x}',
                    '-c', os.path.join(HERE, 'zone_keep_people.c'), '-o', obj], check=True)
    und = subprocess.run([f'{LLVM}/llvm-nm', '--undefined-only', obj], capture_output=True, text=True, check=True).stdout.split()
    assert not und, f'zone_keep_people.c needs {und}: call Black 2 functions by address only'
    return _roamers().link(obj, base + 4)


def call_patches(sym):
    """[(ov036 address, old bytes, new bytes, what)] (also used by the map_polish RAM test)."""
    return [(DELETE_CALL, _bl(DELETE_CALL, DELETE_ALL_ACTORS), _bl(DELETE_CALL, sym['KP_Delete'] & ~1),
             'Field_SwapZoneByMatrix: bl DeleteAllActors'),
            (SPAWN_CALL, _bl(SPAWN_CALL, HOTSWAP_SPAWN), _bl(SPAWN_CALL, sym['KP_Spawn'] & ~1),
             'Field_SwapZoneByMatrix: bl Field_HotswapSpawnActors')]


def apply_code(code):
    yml = os.path.join(code, 'itcm.yaml')
    text = open(yml).read()
    size = int(re.search(r'^code_size: (\d+)$', text, re.M).group(1))
    assert re.search(r'^base_address: (\d+)$', text, re.M).group(1) == str(ITCM_BASE)
    base = ITCM_BASE + size
    p9, arm9 = _load(code, 'arm9.bin')
    lit = ARENA_ITCM_LIT - ARM9
    assert struct.unpack_from('<I', arm9, lit)[0] == base, 'the ITCM arena literal is not at the end of ITCM (run zone_keep_people after hoenn_world)'
    with tempfile.TemporaryDirectory(dir=code) as tmp:
        blob, sym = build(base, tmp)
    end = (base + 4 + len(blob) + 31) & ~31
    assert end <= 0x02000000, f'ITCM full: {end:#x}'
    struct.pack_into('<I', arm9, lit, end)
    _save(p9, arm9)
    pi, itcm = _load(code, 'itcm.bin')
    assert len(itcm) == size
    _save(pi, bytes(itcm) + bytes(4) + blob + bytes(end - base - 4 - len(blob)))
    open(yml, 'w').write(re.sub(r'^code_size: \d+$', f'code_size: {end - ITCM_BASE}', text, flags=re.M))
    p036, ov036 = _load(code, 'arm9_ov036.bin')
    for at, old, new, what in call_patches(sym):
        _put(ov036, OV036, at, old, new, what)
    _save(p036, ov036)
    return (f'zone_keep_people: {len(blob)} B of ITCM at {base + 4:#x} (keep flag {base:#x}, arena from {end:#x}); '
            f'Field_SwapZoneByMatrix keeps the actors across zones that share an entity file')


if __name__ == '__main__':                       # python3 zone_keep_people.py: compile and link at a dummy base
    with tempfile.TemporaryDirectory() as tmp:
        blob, sym = build(0x01FFDE00, tmp)
        print(len(blob), {k: hex(v) for k, v in sym.items() if k.startswith('KP_')})
