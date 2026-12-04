"""Blender (background) step: ORAS model JSON -> DS-budget models.

  Blender --background --python ds_prep.py -- <oras_dir> <out_dir>

Per creature and level of detail: weld the UV-split vertices, Blender's Decimate (collapse) to the triangle budget,
turn the smooth skin into rigid skin (one bone a vertex, as a DS model would mostly have), fold unused / helper bones
into their parents until the rig has <= 28 joints. Writes <out>/<name>_<lod>.npz (y-up, ORAS units).
"""
import bpy, bmesh, json, sys, os
import numpy as np

LODS = {'hero': 1500, 'mid': 1000, 'wide': 620}
MAX_JOINTS = 28
# helper bones that never carry skin on a DS model, then the order in which leaf bones are folded into parents
FOLD_FIRST = ('loc_eye', 'loc_head', 'loc_mouth')
FOLD_ORDER = ('FingerD', 'FingerC', 'FingerB', 'FingerA', 'Toe', 'Tail15', 'FeelerB3', 'Tail14')

def build(model):
    bm = bmesh.new(); uvl = bm.loops.layers.uv.new('uv'); dl = bm.verts.layers.deform.verify()
    for mi, me in enumerate(model['meshes']):
        vs = []
        for p, bones, ws in zip(me['pos'], me['bone'], me['weight']):
            v = bm.verts.new(p)
            tot = sum(ws) or 1.0
            for b, w in zip(bones, ws):
                if w > 0: v[dl][b] = v[dl].get(b, 0.0) + w / tot
            vs.append(v)
        for a, b, c in me['tris']:
            if len({a, b, c}) < 3: continue
            try: f = bm.faces.new((vs[a], vs[b], vs[c]))
            except ValueError: continue
            f.material_index = mi; f.smooth = True
            for loop, vi in zip(f.loops, (a, b, c)): loop[uvl].uv = me['uv'][vi]
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    mesh = bpy.data.meshes.new(model['name']); bm.to_mesh(mesh); bm.free()
    return mesh

def lod(model, mesh0, target):
    mesh = mesh0.copy()
    ob = bpy.data.objects.new('tmp', mesh); bpy.context.scene.collection.objects.link(ob)
    for i in range(len(model['bones'])): ob.vertex_groups.new(name=str(i))
    ntri = len(mesh.polygons)
    if target < ntri:
        mod = ob.modifiers.new('dec', 'DECIMATE'); mod.ratio = target / ntri; mod.use_collapse_triangulate = True
    dg = bpy.context.evaluated_depsgraph_get(); ev = ob.evaluated_get(dg); m = ev.to_mesh()
    m.calc_loop_triangles()
    nv = len(m.vertices)
    pos = np.zeros(nv * 3); m.vertices.foreach_get('co', pos); pos = pos.reshape(-1, 3)
    bone = np.zeros(nv, int)
    for v in m.vertices:
        if v.groups: bone[v.index] = int(ob.vertex_groups[max(v.groups, key=lambda g: g.weight).group].name)
    uv = m.uv_layers[0].data
    tris = []; tuv = []; tmat = []
    for t in m.loop_triangles:
        tris.append(list(t.vertices)); tuv.append([list(uv[l].uv) for l in t.loops]); tmat.append(t.material_index)
    ev.to_mesh_clear(); bpy.data.objects.remove(ob)
    # joints: fold helpers and small leaves into parents
    parent = [b['parent'] for b in model['bones']]; names = [b['name'] for b in model['bones']]
    def fold(pred):
        for i, n in enumerate(names):
            if pred(n): bone[bone == i] = parent[i]
    fold(lambda n: n in FOLD_FIRST)
    for i in (0, 1):  # model root and Origin carry no skin
        if (bone == i).any(): bone[bone == i] = 2
    def joints():
        used = set(np.unique(bone).tolist()); full = set()
        for b in used:
            while b >= 0 and b not in full: full.add(b); b = parent[b]
        return full
    for suffix in FOLD_ORDER:
        if len(joints()) <= MAX_JOINTS: break
        fold(lambda n: n.endswith(suffix))
    return dict(pos=pos, bone=bone, tris=np.array(tris), tuv=np.array(tuv), tmat=np.array(tmat),
                joints=np.array(sorted(joints())))

if __name__ == '__main__':
    src, out = sys.argv[sys.argv.index('--') + 1:][:2]
    os.makedirs(out, exist_ok=True)
    for name in ('rayquaza', 'groudon', 'kyogre'):
        model = json.load(open(f'{src}/{name}.json'))
        mesh0 = build(model)
        for ln, target in dict(LODS, full=10 ** 6).items():
            r = lod(model, mesh0, target)
            np.savez_compressed(f'{out}/{name}_{ln}.npz', **r)
            print(f'DSPREP {name} {ln}: {len(r["tris"])} triangles, {len(r["pos"])} vertices, {len(r["joints"])} joints '
                  f'(source {len(mesh0.polygons)} triangles, {len(model["bones"])} bones)')
