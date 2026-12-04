"""The approved previews -> the data a DS build needs, in a plain form for the converter (b2tools/java/ToG3D.java).

  Blender --background --python export_ds.py -- <work_dir> soot              # the Sootopolis scene, per shot
  Blender --background --python export_ds.py -- <work_dir> title <version>   # one title loop (+ backdrop, particles)
  Blender --background --python export_ds.py -- <work_dir> timeline full|short  # the scene's frames for the DS player

It steps the same scene code as the preview (no rendering) and records, for every creature model that is shown in a
shot, each used joint's skin matrix per frame. Written to <work>/g3d/<set>/:

  <model>.json      the manifest (below); every array is a little-endian file beside it
  <model>.pos.f32   vertices in the bind pose, (n,3);  .nrm.f32 normals (n,3);  .vj.i32 one joint index a vertex (n)
  <model>.tri.i32   triangles (m,3);  .uv.f32 texture coordinates per corner (m,3,2), v up, in texture widths/heights;
  <model>.tm.i32    material index per triangle (m)
  <model>__<anim>.srt.f32   (frames, joints, 15): scale xyz, rotation matrix row-major (9), translation xyz
  <model>__<anim>.chk.f32   skinned vertex positions at the manifest's check frames, (len(check), n, 3)
  camera__<anim>.f32        (frames, 7): eye xyz, target xyz, vertical field of view in degrees

The skeleton is flat on purpose: every joint is a child of the root and its animated transform is the whole skin
matrix (bind space -> scene space), so a vertex is drawn as  R * S * v + T  of its one joint, with no bind matrices to
get wrong. Positions are relative to the shot's origin (in the manifest), which keeps them small for fixed point.
Rigid skinning only (one joint a vertex), as the preview draws it.
"""
import sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, dsr

def decompose(A):
    """(…,4,4) skin matrices -> (…,15): scale, rotation (row-major), translation."""
    L = A[..., :3, :3]; s = np.linalg.norm(L, axis=-2)                       # column lengths
    R = L / s[..., None, :]
    return np.concatenate([s, R.reshape(*R.shape[:-2], 9), A[..., :3, 3]], -1).astype('<f4')

class ModelOut:
    def __init__(self, out, actor, work):
        self.a = actor; self.out = out; self.name = actor.mesh.name
        z = np.load(f'{work}/ds/{actor.name}_{actor.lod}.npz'); self.joints = [int(j) for j in z['joints']]
        used = sorted(set(int(b) for b in actor.bone)); assert set(used) <= set(self.joints), 'a vertex is on a folded joint'
        self.joints = used; idx = {b: i for i, b in enumerate(used)}
        f = lambda ext, arr, dt: np.asarray(arr).astype(dt).tofile(f'{out}/{self.name}.{ext}')
        f('pos.f32', actor.bind, '<f4'); f('nrm.f32', actor.nrm, '<f4'); f('vj.i32', [idx[int(b)] for b in actor.bone], '<i4')
        f('tri.i32', actor.mesh.tris, '<i4'); f('uv.f32', z['tuv'], '<f4'); f('tm.i32', z['tmat'], '<i4')
        ds = f'{work}/ds/{actor.name}'
        self.man = dict(name=self.name, vertices=len(actor.bind), triangles=len(actor.mesh.tris),
                        joints=[actor.sk.names[b] or f'joint{b}' for b in used],
                        textures=[dict(name=f'{actor.name}_body', png=ds + '_body.png', format='palette256'),
                                  dict(name=f'{actor.name}_eye', png=ds + '_eye.png', format='palette16')],
                        materials=[dict(name='body', texture=f'{actor.name}_body', mode='opaque', cull='back', lit=True),
                                   dict(name='eye', texture=f'{actor.name}_eye', mode='opaque', cull='back', lit=True)],
                        anims=[])
        self.rec = None
    def begin(self, anim, origin): self.rec = dict(name=anim, origin=[float(x) for x in origin], srt=[], vis=[], chk=[])
    def sample(self, check):
        r = self.rec; shown = self.a.mesh.visible
        if shown:
            A = self.a.skin[self.joints].copy(); A[:, :3, 3] -= r['origin']; r['last'] = A
        elif 'last' not in r:
            return False                                   # not on yet: filled with its first shown frame at the end
        r['srt'].append(r['last']); r['vis'].append(int(shown))
        if check and shown: r['chk'].append((len(r['srt']) - 1, self.a.mesh.pos - r['origin']))
        return True
    def end(self, lead):
        r = self.rec; self.rec = None
        if not r['srt'] or not any(r['vis']): return
        srt = [r['srt'][0]] * lead + r['srt']; vis = [0] * lead + r['vis']
        decompose(np.array(srt)).tofile(f"{self.out}/{self.name}__{r['name']}.srt.f32")
        np.array([p for _, p in r['chk']], '<f4').tofile(f"{self.out}/{self.name}__{r['name']}.chk.f32")
        self.man['anims'].append(dict(name=r['name'], frames=len(srt), origin=r['origin'], visible=vis, check=[lead + i for i, _ in r['chk']]))
    def close(self): json.dump(self.man, open(f'{self.out}/{self.name}.json', 'w'))

def camera_row(cam, origin):
    return [*(np.array(cam[0], float) - origin), *(np.array(cam[1], float) - origin), float(cam[2])]

def soot(work):
    """The Sootopolis scene's models. Every creature model is lit by DS light 0 only and has no textures of its own:
    the levels of detail of one creature share <creature>.nsbtx (ToG3D --textures <creature>_tex.json)."""
    import scene_soot as ss
    out = work + '/g3d/soot'; os.makedirs(out, exist_ok=True); S = ss.Scene(work)
    cams = {}; real = dsr.camera
    def spy(eye, target, fov=40.0, roll=0.0): cams['now'] = (np.array(eye, float), np.array(target, float), fov); real(eye, target, fov, roll)
    dsr.camera = spy; ss.dsr.camera = spy
    models = {k: ModelOut(out, a, work) for k, a in S.act.items()}
    for (creature, _), m in models.items():
        m.man['embed_textures'] = False
        for mat in m.man['materials']: mat['lights'] = 1
        json.dump(dict(name=creature, textures=m.man['textures'], materials=[]), open(f'{out}/{creature}_tex.json', 'w'))
    for name, f0, n in ss.SHOTS:
        origin = shot_origin(ss, name)
        for m in models.values(): m.begin(name, origin)
        lead = {k: 0 for k in models}; cam = []
        for t in range(n):
            S.hide_all(); getattr(S, name)(t, n); cam.append(camera_row(cams['now'], origin))
            for k, m in models.items():
                if not m.sample(t % 23 == 5) and lead[k] == t: lead[k] += 1
        for k, m in models.items(): m.end(lead[k])
        np.array(cam, '<f4').tofile(f'{out}/camera__{name}.f32'); print('SHOT', name, n, 'frames')
    for m in models.values(): m.close()
    terrain(work, ss, out)

def shot_origin(ss, name):
    return ss.SKY if name in ('takes_flight', 'charges') else np.array([ss.CX, 0.0, 780.0])

TERRAIN_LIGHT = ((-0.3, -1, -0.4), (0.7, 0.7, 0.7)); TERRAIN_AMBIENT = (0.45, 0.45, 0.45)       # soot.load's defaults

def terrain(work, ss, out):
    """The lake and shore the scene keeps as polygons (scene_soot.NEAR), one static joint, lit by DS light 1 only.
    Its textures are listed with the alpha the preview draws (texels under half alpha are clear: soot.load)."""
    z = np.load(f'{work}/soot/soot.npz'); names = [str(n) for n in z['names']]
    pos, tris, tuv, tmat = z['pos'], z['tris'], z['tuv'], z['tmat']
    k = ss.NEAR(pos[tris].mean(1), z['cell'], np.array(names)[tmat]); tris, tuv, tmat = tris[k], tuv[k], tmat[k]
    used, inv = np.unique(tris, return_inverse=True); pos = pos[used]; tris = inv.reshape(-1, 3)
    nrm = dsr.vertex_normals(pos, tris); origin = shot_origin(ss, 'duo_fight')
    mats = sorted(set(int(m) for m in tmat)); textures = {}; materials = []
    for m in mats:
        n = names[m]; p = f'{work}/soot/tex/{n}.png'
        if not os.path.exists(p): p = f'{work}/soot/tex/{n.rsplit("_", 1)[0]}.png'
        tex = os.path.basename(p)[:-4] if os.path.exists(p) else 'ter_white'
        clip = False
        if os.path.exists(p):
            im = dsr.image(p); px = np.array(im.pixels[:]).reshape(-1, 4); clip = bool((px[:, 3] < 0.5).any())
        textures[tex] = dict(name=tex, png=f'{work}/ds/ter_{tex}.png', src=p if os.path.exists(p) else None, format='palette16', transparent0=clip)
        materials.append(dict(name=n, texture=tex, mode='clip' if clip else 'opaque', cull='back', lit=True, lights=2, wrap='repeat'))
    o = f'{out}/terrain'; f = lambda ext, arr, dt: np.asarray(arr).astype(dt).tofile(f'{o}.{ext}')
    f('pos.f32', pos - origin, '<f4'); f('nrm.f32', nrm, '<f4'); f('vj.i32', np.zeros(len(pos)), '<i4'); f('tri.i32', tris, '<i4')
    f('uv.f32', tuv, '<f4'); f('tm.i32', [mats.index(int(m)) for m in tmat], '<i4')
    json.dump(dict(name='terrain', vertices=len(pos), triangles=len(tris), joints=['ground'], textures=list(textures.values()),
                   materials=materials, anims=[], origin=[float(x) for x in origin],
                   light=dict(direction=TERRAIN_LIGHT[0], colour=TERRAIN_LIGHT[1], ambient=TERRAIN_AMBIENT)), open(o + '.json', 'w'))
    print('TERRAIN', len(tris), 'triangles', len(pos), 'vertices', len(materials), 'materials')

def timeline(work, tag):
    """Every frame of the scene as the preview sets it, for the DS player's timeline (b2tools/patches/
    emerald_rayquaza3d.py packs it): camera, lights, what is shown, and every effect quad's corners, texture
    coordinates and colour. tag: 'full' or 'short' (Emerald's first-arrival cut). -> <work>/g3d/soot/timeline_<tag>.json.gz"""
    import scene_soot as ss, gzip, bpy
    if tag == 'short': ss.SHOTS, ss.TOTAL = ss.SHORT_SHOTS, ss.SHORT_TOTAL
    mats = {}; real_mat = dsr.material
    def spy_mat(name, tex=None, mode='OPAQUE', cull=True, clamp=False):
        m = real_mat(name, tex, mode, cull, clamp); mats[m.name] = dict(tex=os.path.basename(tex)[:-4] if tex else None, mode=mode, cull=cull, clamp=clamp); return m
    dsr.material = spy_mat; ss.dsr.material = spy_mat
    S = ss.Scene(work); st = {}
    real_cam = dsr.camera
    def spy_cam(eye, target, fov=40.0, roll=0.0): st['cam'] = (np.array(eye, float), np.array(target, float), float(fov)); assert roll == 0.0; real_cam(eye, target, fov, roll)
    dsr.camera = spy_cam; ss.dsr.camera = spy_cam
    real_clear = dsr.clear_colour
    def spy_clear(rgb): st['clear'] = [float(x) for x in dsr.q5(np.array(rgb, float))]; real_clear(rgb)
    dsr.clear_colour = spy_clear; ss.dsr.clear_colour = spy_clear
    real_pose = dsr.Actor.pose
    def spy_pose(self, M, motion=None, t=0.0, extra=None, lights=(), ambient=(0.4, 0.4, 0.4), tint=(1, 1, 1), loop=True, lock_root=False):
        self.lit = (lights, ambient, tint); real_pose(self, M, motion, t, extra, lights, ambient, tint, loop, lock_root)
    dsr.Actor.pose = spy_pose
    real_view = S.view
    def spy_view(cam_name, tint, *a, **k): st['tint'] = [float(x) for x in tint]; return real_view(cam_name, tint, *a, **k)
    S.view = spy_view
    actor_mesh = {a.mesh.name: a for a in S.act.values()}
    shots = []
    for name, f0, n in ss.SHOTS:
        origin = shot_origin(ss, name); frames = []
        for t in range(n):
            st.clear(); shot, bright, bars = S.frame(f0 + t); assert shot == name
            eye, tgt, fov = st['cam']; VP = dsr.view_proj()
            fr = dict(bright=float(bright), bars=int(bars), clear=st.get('clear', [0, 0, 0]), eye=(eye - origin).tolist(), target=(tgt - origin).tolist(), fov=fov,
                      terrain=bool(S.near.visible), tint=st.get('tint', [1, 1, 1]), models={}, quads=[])
            lit = None
            for mn, a in actor_mesh.items():
                if not a.mesh.visible: continue
                fr['models'][mn] = 1; L, amb, tint = a.lit; assert len(L) == 1
                cur = [list(map(float, L[0][0])), [float(c * x) for c, x in zip(L[0][1], tint)], [float(c * x) for c, x in zip(amb, tint)]]
                assert lit is None or np.allclose(np.concatenate(lit), np.concatenate(cur)), ('two creature lights in one frame', name, t)
                lit = cur
            fr['light'] = lit
            for m in dsr.Mesh.all:
                if not m.visible or m.name in actor_mesh or m is S.near: continue
                me = m.me; mat = mats[me.materials[0].name]; nq = len(m.pos) // 4
                uv = np.zeros(len(me.loops) * 2); me.uv_layers[0].data.foreach_get('uv', uv); uv = uv.reshape(-1, 6, 2)[:, [0, 1, 2, 5]]
                col = np.zeros(len(m.pos) * 4); me.attributes['col'].data.foreach_get('color', col); col = col.reshape(-1, 4)
                for q in range(nq):
                    c4 = m.pos[4 * q:4 * q + 4]
                    if np.abs(c4 - c4[0]).max() < 1e-9: continue                      # an unused billboard slot
                    if mat['cull'] and m.cull is not False or (mat['cull'] and me.materials[0].use_backface_culling):
                        h = np.concatenate([dsr.to_bl(c4), np.ones((4, 1))], 1) @ VP.T
                        if (h[:, 3] > 1e-6).all():
                            nd = h[:, :2] / h[:, 3:4]
                            if np.cross(nd[1] - nd[0], nd[2] - nd[0]) <= 0: continue   # faces away: the preview does not draw it
                    fr['quads'].append(dict(mesh=m.name, tex=mat['tex'], mode=mat['mode'], clamp=mat['clamp'], sprite=nq > 1,
                                            p=(c4 - origin).round(4).tolist(), uv=uv[q].round(5).tolist(), rgba=col[4 * q].round(5).tolist()))
            frames.append(fr)
        shots.append(dict(name=name, f0=f0, n=n, origin=origin.tolist(), frames=frames)); print('TIMELINE', tag, name, n)
    json.dump(dict(tag=tag, total=ss.TOTAL, bar=ss.BAR, shots=shots), gzip.open(f'{work}/g3d/soot/timeline_{tag}.json.gz', 'wt'))

class QuadModel:
    """Quads as a flat-skeleton model for the title engine: each joint places its quads (bind space: the unit square
    x, y in -1..1 at z 0, or wider for a sliding texture), one srt row a joint a frame."""
    def __init__(self, out, name, texture, material):
        self.out, self.name = out, name; self.pos = []; self.vj = []; self.tri = []; self.uv = []; self.joints = []
        self.man = dict(name=name, textures=[texture], materials=[material], anims=[]); self.rows = []
    def add(self, joint, x1=1.0, y1=1.0, u1=1.0, v1=1.0):
        """One quad on a new joint: bind corners (-1,-1)..(x1,y1), texture coordinates (0,0)..(u1,v1)."""
        j = len(self.joints); self.joints.append(joint); b = len(self.pos)
        self.pos += [(-1, -1, 0), (x1, -1, 0), (x1, y1, 0), (-1, y1, 0)]; self.vj += [j] * 4
        uv = [(0, 0), (u1, 0), (u1, v1), (0, v1)]
        for a in ((0, 1, 2), (0, 2, 3)): self.tri.append([b + k for k in a]); self.uv.append([uv[k] for k in a])
    @staticmethod
    def place(c4, slide=(0.0, 0.0)):
        """Corners (bl, br, tr, tl) of the square's -1..1 part -> its 4x4 matrix; slide moves it in its own plane (bind units)."""
        c4 = np.asarray(c4, float); c = c4.mean(0); x = (c4[1] - c4[0]) / 2; y = (c4[3] - c4[0]) / 2
        z = np.cross(x, y); n = np.linalg.norm(z); z = z / n if n > 1e-12 else np.array([0, 0, 1.0])
        if np.linalg.norm(x) < 1e-9: x, y = np.array([1e-4, 0, 0]), np.array([0, 1e-4, 0])      # an unused slot: a speck
        A = np.eye(4); A[:3, 0], A[:3, 1], A[:3, 2] = x, y, z; A[:3, 3] = c + x * slide[0] + y * slide[1]
        return A
    def sample(self, mats): self.rows.append(np.array(mats))
    def close(self, anim, repeat=1):
        o = f'{self.out}/{self.name}'; f = lambda ext, arr, dt: np.asarray(arr).astype(dt).tofile(f'{o}.{ext}')
        n = len(self.pos); f('pos.f32', self.pos, '<f4'); f('nrm.f32', np.tile([0, 0, 1.0], (n, 1)), '<f4'); f('vj.i32', self.vj, '<i4')
        f('tri.i32', self.tri, '<i4'); f('uv.f32', self.uv, '<f4'); f('tm.i32', [0] * len(self.tri), '<i4')
        rows = np.repeat(np.array(self.rows), repeat, axis=0); frames = len(rows)
        decompose(rows).tofile(f'{o}__{anim}.srt.f32')
        chk = [5, frames // 2]; P = np.array(self.pos, float); J = np.array(self.vj)
        np.array([np.einsum('nij,nj->ni', rows[c][J][:, :3, :3], P) + rows[c][J][:, :3, 3] for c in chk], '<f4').tofile(f'{o}__{anim}.chk.f32')
        self.man.update(vertices=n, triangles=len(self.tri), joints=self.joints)
        self.man['anims'].append(dict(name=anim, frames=frames, origin=[0.0, 0.0, 0.0], visible=[1] * frames, check=chk))
        json.dump(self.man, open(f'{o}.json', 'w'))

TITLE_BACK = {'sapphire': (2, 1.0), 'ruby': (2, 1.5), 'emerald': (2, 1.5)}          # the backdrop's texture repeats (scene_title.py)
TITLE_TINT = {'sapphire': (0.75, 0.9, 1.0), 'ruby': (1.0, 0.8, 0.5)}               # the particles' colour
TITLE_LIGHTS = {     # scene_title.py's lights (direction the light travels, colour) and ambient; Ruby's first pulses (glow)
    'sapphire': dict(lights=[((0.2, -1, -0.3), (0.60, 0.80, 1.0)), ((0, 0.3, -1), (0.12, 0.18, 0.30))], ambient=(0.15, 0.22, 0.42)),
    'ruby': dict(lights=[((0, 1, -0.5), (1.0, 0.42, 0.12)), ((0.4, -1, -0.3), (0.45, 0.14, 0.10)), ((-0.3, -0.2, -1), (0.85, 0.55, 0.40))],
                 ambient=(0.26, 0.10, 0.07), pulse=dict(light=0, mean=0.85, swing=0.15, cycles=3)),
    'emerald': dict(lights=[((-0.3, -1, -0.4), (0.85, 1.0, 0.85))], ambient=(0.22, 0.34, 0.28))}

def title(work, v, rate=2):
    """One title loop. rate: engine updates a preview frame (Black 2's title runs at 60 updates a second, the preview
    is 30 frames a second), so every frame is written `rate` times."""
    import scene_title as st
    out = f'{work}/g3d/title_{v}'; os.makedirs(out, exist_ok=True); T = st.Title(work, v); ds = work + '/ds'
    cams = {}; real = dsr.camera; scr = {}
    def spy(eye, target, fov=40.0, roll=0.0): cams['now'] = (np.array(eye, float), np.array(target, float), fov); real(eye, target, fov, roll)
    dsr.camera = spy; st.dsr.camera = spy
    real_scroll = dsr.Mesh.scroll
    def spy_scroll(self, du, dv): scr[self.name] = (du, dv); real_scroll(self, du, dv)
    dsr.Mesh.scroll = spy_scroll
    m = ModelOut(out, T.a, work); m.begin('loop', np.zeros(3)); cam = []
    L = TITLE_LIGHTS[v]
    for mat in m.man['materials']: mat['emission'] = [float(x) for x in L['ambient']]       # the preview's ambient term
    U, V = TITLE_BACK[v]
    back = QuadModel(out, 'backdrop', dict(name=f'ttl_{v[:3]}', png=f'{ds}/title_{v}.png', format='palette16'),
                     dict(name='back', texture=f'ttl_{v[:3]}', mode='opaque', cull='none', lit=False, wrap='repeat'))
    back.add('back', 1 + 2.0 / U, 1 + 2.0 / V, U + 1, V + 1)                              # one texture period larger each way: it slides to scroll
    if v == 'emerald':
        front = QuadModel(out, 'wisps', dict(name='ttl_wisp', png=f'{ds}/fx_cloudfg.png', format='palette16', transparent0=True),
                          dict(name='wisp', texture='ttl_wisp', mode='blend', alpha=12, cull='none', lit=False, colour=[0.6, 1.0, 0.8], wrap='repeat'))
        front.add('wisp', 1 + 2.0 / 2, 1 + 2.0 / 3, 3, 4)
    else:
        front = QuadModel(out, 'particles', dict(name=f'ttl_{v[:3]}_p', png=f'{ds}/title_{v}_p.png', format='palette4', transparent0=True),
                          dict(name='part', texture=f'ttl_{v[:3]}_p', mode='clip', cull='none', lit=False, colour=list(TITLE_TINT[v]), wrap='clamp'))
        for i in range(16): front.add(f'p{i}')
    fr = lambda x: x - math.floor(x)
    for t in range(st.N):
        scr.clear(); T.frame(t)
        for _ in range(rate): cam.append(camera_row(cams['now'], np.zeros(3))); m.sample(t % 23 == 5)
        du, dv = scr['backdrop']; back.sample([QuadModel.place(T.back.pos, (-fr(du) * 2.0 / U, -fr(dv) * 2.0 / V))])
        if v == 'emerald':
            du, dv = scr['wisps']; front.sample([QuadModel.place(T.wisps.pos, (-fr(du) * 2.0 / 2, -fr(dv) * 2.0 / 3))])
        else:
            front.sample([QuadModel.place(T.parts.mesh.pos[4 * i:4 * i + 4]) for i in range(16)])
    m.end(0); m.close(); back.close('loop', rate); front.close('loop', rate)
    np.array(cam, '<f4').tofile(f'{out}/camera__loop.f32')
    json.dump(dict(version=v, frames=st.N * rate, rate=rate, fov=st.FOV, lights=L, front=front.name), open(f'{out}/title.json', 'w'))
    print('TITLE', v, st.N * rate, 'frames')

if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--') + 1:]; dsr.setup()
    if args[1] == 'soot': soot(args[0])
    elif args[1] == 'timeline': timeline(args[0], args[2])
    else: title(args[0], args[2])
