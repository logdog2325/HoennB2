"""Textures the terrain modules make from Black 2's art (map_polish 2026-11-22; notes/MAP_POLISH.md point 1), into
Hoenn's map texture sets: area 2's four seasonal sets (a/0/1/4 2-5; summer 3 is Hoenn's base set). Run right after
hoenn_textures (the standalone groups' sets start from set 3 afterwards: patches/standalone.py map_textures).

A terrain module names such a texture 'derived:<source>:<sand>' in its TEXTURES (terrain/ground.py: michi01a_es /
michi01a_ed, the grass edge over beach sand and Route 111's desert, ground.grass_edge_image). Each season's copy is made
from that season's own Black 2 set (its michi01a in the season's colours; the tufts' shape from summer's), as a
16-colour texture with colour 0 clear (nsbtx.image_source), palette <name>_pl. hoenn_textures skips these names."""
import os, sys, struct
import narcio
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))
import nsbtx, terrain

HOENN_AREA = 2                    # area records 2-5 = spring, summer, autumn, winter (patches/hoenn_textures.py)

def derived():
    return [(name, ts) for f in terrain.modules() for name, ts in getattr(f, 'TEXTURES', {}).items()
            if str(ts).startswith('derived:')]

def apply(files):
    import world
    todo = derived()
    if not todo: return 'no derived textures'
    raw = open(os.path.join(files, 'a', '0', '1', '3'), 'rb').read()
    tex = lambda a: struct.unpack_from('<H', raw, a * 10 + 2)[0]
    sets = narcio.load(files, 14)
    out = []
    for season in range(4):
        s = tex(HOENN_AREA + season)
        adds = [(nsbtx.image_source(name, world.derived_texture(name, ts, s), transparent=True), name, name + '_pl')
                for name, ts in todo]
        before = len(sets[s])
        sets[s] = nsbtx.merge(sets[s], adds)
        out.append(f'set {s} {before} -> {len(sets[s])} B')
    narcio.save(files, 14, sets)
    return f'{len(todo)} derived textures {[n for n, _ in todo]}: ' + ', '.join(out)
