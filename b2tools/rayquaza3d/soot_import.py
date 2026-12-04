"""Blender (background) step: HoennB2's built Sootopolis map chunks (terrain.nsbmd, converted with apicula to glTF)
-> one npz of world-space triangles + the chunk textures.

  soot_import.sh runs apicula on the 9 cells (the 3 'legends battle' alt cells replace theirs), then
  Blender --background --python soot_import.py -- <gltf_root> <cells_dir> <out_dir>

Output: <out>/soot.npz (pos, tris, tuv, tmat, cell per triangle; y-up, DS map units, 16 = one tile, cell (0,0)'s
centre at the origin + (cx*512, cz*512)) and <out>/tex/<material>.png copied from the cell folders.
Buildings and other placed models (placements.bin: Black 2's own building models) are not part of the terrain model.
"""
import bpy, sys, os, json, shutil
import numpy as np

def main(root, cells, out):
    os.makedirs(out + '/tex', exist_ok=True)
    P, T, UV, M, C = [], [], [], [], []; names = []; base = 0
    for d in sorted(os.listdir(root)):
        cj = json.load(open(f'{cells}/{d}/chunk.json')); cx, cz = cj['cell']
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.gltf(filepath=f'{root}/{d}/terrain.gltf')
        dg = bpy.context.evaluated_depsgraph_get()
        for ob in bpy.context.scene.objects:
            if ob.type != 'MESH': continue
            ev = ob.evaluated_get(dg); m = ev.to_mesh(); m.calc_loop_triangles()
            mw = np.array(ev.matrix_world)
            co = np.zeros(len(m.vertices) * 3); m.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
            co = co @ mw[:3, :3].T + mw[:3, 3]
            co = np.stack([co[:, 0], co[:, 2], -co[:, 1]], 1)            # Blender z-up -> y-up
            co += np.array([cx * 512.0, 0, cz * 512.0])
            uv = m.uv_layers[0].data if m.uv_layers else None
            for t in m.loop_triangles:
                T.append([base + v for v in t.vertices])
                UV.append([list(uv[l].uv) if uv else [0, 0] for l in t.loops])
                mn = ob.material_slots[t.material_index].material.name.split('.')[0] if ob.material_slots else 'none'
                if mn not in names:
                    names.append(mn)
                    src = f'{cells}/{d}/{mn}.png'
                    if os.path.exists(src): shutil.copy(src, f'{out}/tex/{mn}.png')
                M.append(names.index(mn)); C.append(cx + 3 * cz)
            P.append(co); base += len(co)
            ev.to_mesh_clear()
        print('SOOT', d, (cx, cz), 'triangles so far', len(T))
    np.savez_compressed(out + '/soot.npz', pos=np.concatenate(P), tris=np.array(T), tuv=np.array(UV), tmat=np.array(M),
                        cell=np.array(C), names=np.array(names))
    print('SOOT materials', names)

if __name__ == '__main__':
    main(*sys.argv[sys.argv.index('--') + 1:][:3])
