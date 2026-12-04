"""DS-style preview renderer on Blender 4.5 (EEVEE), driven from numpy. Import inside Blender.

What it reproduces of the DS's 3D hardware:
  - 256x192, one sample a pixel, no filtering (film filter 0.01 px), no anti-aliasing;
  - textures sampled nearest, no mipmaps, raw texel value x vertex colour (DS 'modulate'), nothing else;
  - lighting per vertex, computed here the way the DS does: up to 4 directional lights, diffuse + ambient + emission,
    rounded to 5 bits a channel, then interpolated across the polygon;
  - skinning: one bone a vertex (rigid), matrices from the ORAS skeleton;
  - back-face culling, a z-buffer, alpha-tested texels, translucent polygons (DS polygon alpha) for a few effects;
  - a per-frame count of the polygons that survive frustum rejection and back-face culling (count_polys).
What it does not reproduce: see the "Preview" section of notes/3D_SCENE_TITLE_RESEARCH.md.
All geometry here is y-up (DS / ORAS); it is turned to Blender's z-up when written to a mesh.
"""
import bpy, os, json, math
import numpy as np
from mathutils import Matrix, Vector

W, H = 256, 192

def to_bl(p):
    p = np.asarray(p, float)
    return np.stack([p[..., 0], -p[..., 2], p[..., 1]], -1)

def q5(c):
    return np.floor(np.clip(c, 0, 1) * 31 + 0.5) / 31

def setup(fps=30):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = 'BLENDER_EEVEE_NEXT'
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = W, H, 100
    sc.render.filter_size = 0.01
    sc.eevee.taa_render_samples = 1
    sc.eevee.use_shadows = False
    sc.eevee.use_gtao = False if hasattr(sc.eevee, 'use_gtao') else False
    sc.view_settings.view_transform = 'Raw'
    sc.view_settings.look = 'None'
    sc.render.dither_intensity = 0.0
    sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_mode = 'RGB'
    sc.render.image_settings.compression = 30
    sc.render.fps = fps
    world = bpy.data.worlds.new('clear'); sc.world = world; world.use_nodes = True
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam
    cam.data.sensor_fit = 'VERTICAL'; cam.data.clip_start = 4.0; cam.data.clip_end = 6000.0
    return sc

def clear_colour(rgb):
    bg = bpy.context.scene.world.node_tree.nodes['Background']
    bg.inputs[0].default_value = (*q5(np.array(rgb, float)), 1); bg.inputs[1].default_value = 1.0

_images = {}
def image(path):
    if path not in _images:
        im = bpy.data.images.load(path); im.colorspace_settings.name = 'Non-Color'; im.alpha_mode = 'STRAIGHT'
        _images[path] = im
    return _images[path]

def material(name, tex=None, mode='OPAQUE', cull=True, clamp=False):
    """mode: OPAQUE, CLIP (alpha-tested texels), BLEND (translucent polygon: texture alpha x vertex alpha)."""
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial'); em = nt.nodes.new('ShaderNodeEmission')
    at = nt.nodes.new('ShaderNodeAttribute'); at.attribute_name = 'col'; at.attribute_type = 'GEOMETRY'
    col = at.outputs['Color']; alpha = at.outputs['Alpha']
    if tex:
        tx = nt.nodes.new('ShaderNodeTexImage'); tx.image = image(tex); tx.interpolation = 'Closest'
        tx.extension = 'EXTEND' if clamp else 'REPEAT'
        mul = nt.nodes.new('ShaderNodeMix'); mul.data_type = 'RGBA'; mul.blend_type = 'MULTIPLY'
        mul.inputs['Factor'].default_value = 1.0
        nt.links.new(tx.outputs['Color'], mul.inputs['A']); nt.links.new(col, mul.inputs['B']); col = mul.outputs['Result']
        if mode != 'OPAQUE':
            ma = nt.nodes.new('ShaderNodeMath'); ma.operation = 'MULTIPLY'
            nt.links.new(tx.outputs['Alpha'], ma.inputs[0]); nt.links.new(alpha, ma.inputs[1]); alpha = ma.outputs[0]
    nt.links.new(col, em.inputs['Color'])
    if mode == 'OPAQUE':
        nt.links.new(em.outputs[0], out.inputs['Surface'])
    else:
        if mode == 'CLIP':
            th = nt.nodes.new('ShaderNodeMath'); th.operation = 'GREATER_THAN'; th.inputs[1].default_value = 0.5
            nt.links.new(alpha, th.inputs[0]); alpha = th.outputs[0]
        tr = nt.nodes.new('ShaderNodeBsdfTransparent'); mix = nt.nodes.new('ShaderNodeMixShader')
        nt.links.new(alpha, mix.inputs[0]); nt.links.new(tr.outputs[0], mix.inputs[1]); nt.links.new(em.outputs[0], mix.inputs[2])
        nt.links.new(mix.outputs[0], out.inputs['Surface'])
        m.surface_render_method = 'BLENDED' if mode == 'BLEND' else 'DITHERED'
    m.use_backface_culling = cull
    return m

class Mesh:
    """A numpy-driven mesh: pos (n,3) y-up, tris (m,3), tuv (m,3,2), tmat (m,), materials [bpy material]."""
    all = []
    def __init__(self, name, pos, tris, tuv, tmat, mats, cull=True):
        self.name = name; self.pos = np.asarray(pos, float); self.tris = np.asarray(tris, int); self.cull = cull
        me = bpy.data.meshes.new(name)
        me.from_pydata(to_bl(self.pos).tolist(), [], self.tris.tolist())
        uv = me.uv_layers.new(name='uv'); uv.data.foreach_set('uv', np.asarray(tuv, float).reshape(-1))
        me.polygons.foreach_set('material_index', np.asarray(tmat, int))
        for m in mats: me.materials.append(m)
        self.attr = me.color_attributes.new('col', 'FLOAT_COLOR', 'POINT')
        self.me = me; self.ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(self.ob)
        self.colour(np.ones((len(self.pos), 4))); self.visible = True
        Mesh.all.append(self)
    def move(self, pos):
        self.pos = np.asarray(pos, float); self.me.vertices.foreach_set('co', to_bl(self.pos).reshape(-1)); self.me.update()
    def colour(self, rgba):
        rgba = np.asarray(rgba, float)
        if rgba.ndim == 1: rgba = np.tile(rgba, (len(self.pos), 1))
        if rgba.shape[1] == 3: rgba = np.concatenate([rgba, np.ones((len(rgba), 1))], 1)
        rgba = rgba.copy(); rgba[:, :3] = q5(rgba[:, :3])
        self.me.attributes['col'].data.foreach_set('color', rgba.reshape(-1)); self.me.update()
    def show(self, on):
        self.visible = bool(on); self.ob.hide_render = not on
    def scroll(self, du, dv):
        """UV scroll, as an NSBTA texture-matrix animation would do."""
        uv = self.me.uv_layers[0].data; a = np.zeros(len(uv) * 2); uv.foreach_get('uv', a)
        if not hasattr(self, 'uv0'): self.uv0 = a.copy()
        a = self.uv0.copy(); a[0::2] += du; a[1::2] += dv; uv.foreach_set('uv', a); self.me.update()

def vertex_normals(pos, tris):
    n = np.zeros_like(pos); fn = np.cross(pos[tris[:, 1]] - pos[tris[:, 0]], pos[tris[:, 2]] - pos[tris[:, 0]])
    for k in range(3): np.add.at(n, tris[:, k], fn)
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)

def light(normals, lights, ambient=(0.35, 0.35, 0.35), diffuse=(1, 1, 1), emission=(0, 0, 0)):
    """DS vertex lighting: lights = [(direction the light travels, colour)], at most 4."""
    assert len(lights) <= 4
    c = np.tile(np.array(ambient, float) + np.array(emission, float), (len(normals), 1))
    for d, col in lights:
        d = np.array(d, float); d /= np.linalg.norm(d)
        c += np.maximum(0, -(normals @ d))[:, None] * np.array(col, float) * np.array(diffuse, float)
    return np.clip(c, 0, 1)

def srt_matrix(pos=(0, 0, 0), yaw=0.0, pitch=0.0, roll=0.0, scale=1.0):
    """Placement matrix (y-up): scale, roll about z, pitch about x, yaw about y, then translate."""
    cy, sy, cp, sp, cr, sr = math.cos(yaw), math.sin(yaw), math.cos(pitch), math.sin(pitch), math.cos(roll), math.sin(roll)
    Ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]]); Rx = np.array([[1, 0, 0], [0, cp, -sp], [0, sp, cp]])
    Rz = np.array([[cr, -sr, 0], [sr, cr, 0], [0, 0, 1]])
    m = np.eye(4); m[:3, :3] = Ry @ Rx @ Rz * scale; m[:3, 3] = pos
    return m

BATTLE_SCALE = {'rayquaza': 0.403, 'groudon': 0.131, 'kyogre': 0.13}     # field size / battle size (waist heights)

class Actor:
    """An ORAS creature at a DS level of detail: rigid skin, ORAS motion, DS vertex lighting."""
    def __init__(self, name, lod, work, mats=None):
        import oras_motion
        model = json.load(open(f'{work}/oras/{name}.json'))
        self.sk = oras_motion.Skeleton(model['bones'])
        self.motions = oras_motion.parse_pack(open(f'{work}/oras/{name}_motion.bin', 'rb').read(), len(model['bones']))
        bp = f'{work}/oras/{name}_battle_motion.bin'       # battle motions, retargeted by bone name: keys 'b<slot>'
        self.rt = None
        if os.path.exists(bp):
            bb = json.load(open(f'{work}/oras/{name}_battle_skeleton.json'))['bones']
            self.rt = oras_motion.Retarget(self.sk, bb, open(bp, 'rb').read(), BATTLE_SCALE[name])
            for slot, m in self.rt.motions.items(): self.motions[f'b{slot}'] = m
        z = np.load(f'{work}/ds/{name}_{lod}.npz')
        self.bind = z['pos']; self.bone = z['bone']; self.joints = len(z['joints'])
        tuv = z['tuv'].copy()
        mats = mats or [material(f'{name}_body', f'{work}/ds/{name}_body.png'), material(f'{name}_eye', f'{work}/ds/{name}_eye.png')]
        self.mesh = Mesh(f'{name}_{lod}', self.bind, z['tris'], tuv, z['tmat'], mats)
        self.nrm = vertex_normals(self.bind, z['tris'])
        self.name, self.lod = name, lod
    def pose(self, M, motion=None, t=0.0, extra=None, lights=(), ambient=(0.4, 0.4, 0.4), tint=(1, 1, 1), loop=True, lock_root=False):
        if isinstance(motion, str) and motion.startswith('b'):
            world = self.rt.world(int(motion[1:]), t, loop)
        elif callable(motion):
            world = motion(self.sk)                       # a function that returns the bones' world matrices
        else:
            srt = self.sk.pose(self.motions[motion] if motion else None, t, extra, loop)
            if lock_root:      # keep the creature on its mark: drop the motion's sideways / forward root travel
                w = self.sk.index['Waist']; srt[w][2][0] = self.sk.bind_srt[w][2][0]; srt[w][2][2] = self.sk.bind_srt[w][2][2]
            world = self.sk.world(srt)
        self.world = [M @ w for w in world]
        self.skin = M @ np.array([w @ ib for w, ib in zip(world, self.sk.inv_bind)])     # per bone: bind space -> world
        A = self.skin[self.bone]
        pos = np.einsum('nij,nj->ni', A[:, :3, :3], self.bind) + A[:, :3, 3]
        n = np.einsum('nij,nj->ni', A[:, :3, :3], self.nrm); n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
        self.mesh.move(pos); self.mesh.colour(light(n, lights, ambient) * np.array(tint))
    def show(self, on): self.mesh.show(on)

def camera(eye, target, fov_deg=40.0, roll=0.0):
    cam = bpy.context.scene.camera
    e = Vector(to_bl(eye)); t = Vector(to_bl(target))
    q = (t - e).to_track_quat('-Z', 'Y')
    cam.matrix_world = Matrix.Translation(e) @ q.to_matrix().to_4x4() @ Matrix.Rotation(roll, 4, 'Z')
    cam.data.angle_y = math.radians(fov_deg)

def view_proj():
    sc = bpy.context.scene; cam = sc.camera; bpy.context.view_layer.update()
    P = np.array(cam.calc_matrix_camera(bpy.context.evaluated_depsgraph_get(), x=W, y=H))
    V = np.array(cam.matrix_world.inverted())
    return P @ V

def count_polys(meshes=None):
    """{mesh name: polygons drawn} for this frame: triangles not wholly outside one frustum plane and, for
    culled meshes, facing the camera. A DS quad would count once; everything here is counted as triangles."""
    VP = view_proj(); out = {}
    for m in (meshes or Mesh.all):
        if not m.visible: continue
        p = to_bl(m.pos); h = np.concatenate([p, np.ones((len(p), 1))], 1) @ VP.T
        x, y, z, w = h.T
        planes = np.stack([x < -w, x > w, y < -w, y > w, z < -w, z > w], 1)[m.tris]      # (m,3,6)
        keep = ~planes.all(axis=1).any(axis=1)
        if m.cull:
            ww = w[m.tris]; front_ok = (ww > 1e-6).all(axis=1)
            ndc = (h[:, :2] / np.where(np.abs(w) < 1e-9, 1e-9, w)[:, None])[m.tris]
            a = np.cross(ndc[:, 1] - ndc[:, 0], ndc[:, 2] - ndc[:, 0])
            keep &= ~(front_ok & (a <= 0))
        out[m.name] = int(keep.sum())
    return out

def render(path):
    sc = bpy.context.scene; sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
