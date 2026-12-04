"""Read the DS model and motion files b2tools/java/ToG3D.java wrote back and compare them with the exporter's check frames.

  python3 b2tools/g3d_roundtrip.py MODEL.json OUT_DIR [ANIM]     one model (every animation, or the one named)
  python3 b2tools/g3d_roundtrip.py --all G3D_DIR OUT_DIR         every model and animation of a folder, one table
  (add --apicula to also convert each pair with tools/apicula and compare its result: a second, independent reader)
  python3 b2tools/g3d_roundtrip.py --textures MANIFEST.json OUT_DIR   OUT_DIR/NAME.nsbtx (ToG3D --textures) against the PNGs
  python3 b2tools/g3d_roundtrip.py --selfcheck                   this reader against Black 2's own NSBCA files

MODEL.json is b2tools/rayquaza3d/export_ds.py's manifest (its docstring is the format), OUT_DIR holds NAME.nsbmd and
NAME__ANIM.nsbca. The files are parsed here, byte for byte, and drawn the way NNS G3D draws them:

  - the NSBCA gives every node a scale, a 3x3 rotation and a translation per frame (its packed 1.12 matrices, fx32
    translations, frame steps of 2 and 4 with NNS's interpolation);
  - the model's render commands (SBC) are run with those node matrices and a 32-entry matrix stack;
  - the display lists are run with the DS geometry commands' rules (MTX_RESTORE / MTX_SCALE, the five vertex formats),
    which gives every stored vertex its position in the scene.

Each stored vertex is matched to the exporter's vertex of the same joint at the same bind position and its position
is compared with <model>__<anim>.chk.f32 at the manifest's check frames (a file written with ToG3D --trim holds only
the frames from the first shown to the last shown: recognised by its frame count, and checked at frame - first). Printed: the largest error in scene units
and as a fraction of the model's size (the diagonal of the checked pose's box), and per file the bytes, the stored
polygons and vertices (triangles / quads / strips), joints, the deepest matrix-stack entry used, texture and palette
bytes. Texture coordinates are checked too (in texels, against the exporter's corners).

Tolerance (FAIL above it), all from fixed point, for a vertex at distance |v| from the model's origin under joint
scale S:
  positions   fx16 times the scale P its display list sets after loading the joint's matrix (CTRMapV scales each
              joint's vertices by their own box, so P is per joint and axis; the largest is used): half a step an
              axis, a whole one allowed in case of truncation; P itself is fx32 (half a step, times a
              coordinate of up to 8)                                              S * sqrt(3) * (P / 4096 + 8 / 8192)
              (CTRMapV stores a few vertices in the DS's 10-bit format, 6 fraction bits: for a model that has
              any, P / 4096 becomes 64 * P / 4096; the count is printed)
  rotation    six 1.12 entries, each cut towards zero by CTRMapV (1 step) and shared with an equal-within-1 matrix
              (1 more): 2 steps; the third row is their cross product (up to 6): the matrix is off by at most
              sqrt(6 * 2^2 + 3 * 6^2) = 11.5 steps                                S * |v| * 11.5 / 4096
  scale       fx32, cut towards zero: a step an axis                              |v| * sqrt(3) / 4096
  translation fx32 (or fx16 when it fits), a step an axis                         sqrt(3) / 4096
The rotation term is the big one because the skeleton is flat: a joint's matrix turns the vertex about the MODEL's
origin, not about the joint, so |v| is the model's size, not a limb's. A file written with a frame step (--step 2/4)
also carries the interpolation's own error on the frames between stored ones; that is motion, not rounding, so those
files get the same bound plus 0.5 % of the model's size (a choice for the eye: about one pixel when the model fills
the screen's height) and the error is printed for judging. The flat skeleton makes this error larger than a normal
rig's: NNS blends a joint's two rotation matrices and renormalises them, but blends the translations linearly, and
with the pivot far from the model's origin the two no longer agree exactly (about |pivot| * angle^2 / 8).

A second reader: --apicula converts the pair to glTF with tools/apicula and skins its vertices with its samples. It
agrees with this reader on every step-1 file. On tracks with a frame step apicula's exporter keeps one key per stored
value but its key times drift (by frame / frame count of a frame: the same on Black 2's own stepped file, a/1/5/8
file 9), so its figure for stepped files is not a check of them; this reader's rule for stepped tracks is NNS's index
rule, which --selfcheck confirms against the track sizes of all of Black 2's own animations.

Also printed per animation: how many of the model's triangles face the camera and have a corner in view at the check
frames (from the exporter's pose and camera__<anim>.f32): what counts against the DS's 2048 polygons a frame.

Materials and textures (ToG3D.java's header comment has the manifest keys). Every texture of the file is decoded from
the TEX0 block (palette4 / 16 / 256, a3i5, a5i3: index and alpha level of every pixel, 15-bit palette colours) and
compared with its PNG after the same quantisation (colour = 8 bits >> 3 a channel; alpha -> shown or not at 128 for the
palette formats, round(a * 7 / 255) or round(a * 31 / 255) for a3i5 / a5i3): the level of every pixel and the colour
of every pixel above level 0 must be equal, exactly. With transparent0, index 0 must be exactly the pixels under alpha
128 and bit 29 of the texture's parameter word set (and clear without). Palettes other than 4-colour ones must sit at
multiples of 16 bytes (NNS halves their offset), every name must be found by NNS's own dictionary walk (the patricia
tree; --selfcheck runs the same walk over Black 2's dictionaries), and with "embed_textures": false there must be no
TEX0 block. Each material's DIF_AMB, SPE_EMI, polygon attribute, texture parameter and flag words are computed here
again from the manifest and compared (a lit material without "lights" may have any light mask but 0: --lights is the
converter's option); an unlit material's display lists must have no normal and no colour command (either would
replace its DIF_AMB vertex colour), a lit one's must have normals. NAME.mat.json must name every material with the
offsets this reader finds itself and the values that are in the file at those offsets.

Not emulated: the DS's own 20.12 matrix multiplies at run time (each truncates to 1/4096; with these scales that is of
the order of the errors above, not more), and nothing here runs on hardware or in an emulator.
"""
import sys, os, json, struct, subprocess, glob, tempfile
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APICULA = os.path.join(ROOT, 'tools/apicula/bin/apicula')

u8 = lambda d, o: d[o]
u16 = lambda d, o: struct.unpack_from('<H', d, o)[0]
s16 = lambda d, o: struct.unpack_from('<h', d, o)[0]
u32 = lambda d, o: struct.unpack_from('<I', d, o)[0]
s32 = lambda d, o: struct.unpack_from('<i', d, o)[0]
FX = 4096.0

def blocks(d, magic):
    assert d[:4] == magic, f'not a {magic} file'
    assert u32(d, 8) == len(d), 'file size field'
    return {d[o:o + 4]: o for o in (u32(d, 0x10 + 4 * k) for k in range(u16(d, 0xE)))}

def name_dict(d, o):
    """NNS name dictionary at o -> [(name, offset of its data unit)], unit size."""
    n = d[o + 1]; e = o + u16(d, o + 6); unit = u16(d, e); names = e + u16(d, e + 2)
    return [(d[names + 16 * i:names + 16 * i + 16].split(b'\0')[0].decode('ascii'), e + 4 + i * unit) for i in range(n)], unit

PIVOT = [(4, 5, 7, 8), (3, 5, 6, 8), (3, 4, 6, 7), (1, 2, 7, 8), (0, 2, 6, 8), (0, 1, 6, 7), (1, 2, 4, 5), (0, 2, 3, 5), (0, 1, 3, 4)]

def pivot_matrix(idx, neg, revc, revd, a, b):
    """NNS's two-number rotation (one axis is +-1): -> 3x3 in NNS's row-vector layout (_rc at [r][c])."""
    m = [0.0] * 9; p = PIVOT[idx]
    m[idx] = -1.0 if neg else 1.0
    m[p[0]] = a; m[p[1]] = b; m[p[2]] = -b if revc else b; m[p[3]] = -a if revd else a
    return np.array(m).reshape(3, 3)

def sext(v, bits):
    v &= (1 << bits) - 1
    return v - (1 << bits) if v >> (bits - 1) else v

def rot5_matrix(p):
    """NNS's packed 3x3 (5 x s16): p[0..4] hold _00, _01, _02, _10, _11 in their top 13 bits (1.12); _12's bits 0-2,
    3-5, 6-8, 9-11 are the low 3 bits of p[3], p[2], p[1], p[0] and its sign those of p[4]; the third row is the
    cross product of the two. -> 3x3 in NNS's row-vector layout."""
    _00, _01, _02, _10, _11 = [x >> 3 for x in p]
    _12 = sext((p[3] & 7) | (p[2] & 7) << 3 | (p[1] & 7) << 6 | (p[0] & 7) << 9 | (p[4] & 7) << 12, 13)
    r0 = np.array([_00, _01, _02]) / FX; r1 = np.array([_10, _11, _12]) / FX
    return np.array([r0, r1, np.cross(r0, r1)])

# ---- NSBMD ---------------------------------------------------------------------------------------------------------
GX_PARAMS = {0x00: 0, 0x10: 1, 0x11: 0, 0x12: 1, 0x13: 1, 0x14: 1, 0x15: 0, 0x16: 16, 0x17: 12, 0x18: 16, 0x19: 12, 0x1A: 9,
             0x1B: 3, 0x1C: 3, 0x20: 1, 0x21: 1, 0x22: 1, 0x23: 2, 0x24: 1, 0x25: 1, 0x26: 1, 0x27: 1, 0x28: 1, 0x29: 1,
             0x2A: 1, 0x2B: 1, 0x30: 1, 0x31: 1, 0x32: 1, 0x33: 1, 0x34: 32, 0x40: 1, 0x41: 0, 0x50: 1, 0x60: 1, 0x70: 3,
             0x71: 2, 0x72: 1}

def gx_commands(dl):
    """A packed DS display list -> [(command, [u32 parameters])]."""
    out = []; o = 0
    while o < len(dl):
        cmds = dl[o:o + 4]; o += 4
        for c in cmds:
            n = GX_PARAMS[c]
            out.append((c, list(struct.unpack_from(f'<{n}I', dl, o)))); o += 4 * n
    return out

class Model:
    def __init__(self, d, mdl, name):
        self.name = name
        o_sbc, o_mat, o_shp = mdl + u32(d, mdl + 4), mdl + u32(d, mdl + 8), mdl + u32(d, mdl + 12)
        info = mdl + 0x14
        self.num_node, self.num_mat, self.num_shp, self.first_unused = d[info + 3], d[info + 4], d[info + 5], d[info + 6]
        self.pos_scale = s32(d, info + 8) / FX; self.inv_pos_scale = s32(d, info + 12) / FX
        self.counts = dict(vertices=u16(d, info + 16), polygons=u16(d, info + 18), triangles=u16(d, info + 20), quads=u16(d, info + 22))
        nodes, _ = name_dict(d, mdl + 0x40)
        self.nodes = [n for n, _ in nodes]; self.node_mtx = []; self.node_srt = []
        for _, e in nodes:
            o = mdl + 0x40 + u32(d, e); flag = u16(d, o); m00 = s16(d, o + 2) / FX; o += 4
            T = np.zeros(3); R = np.eye(3); S = np.ones(3)
            if not flag & 1: T = np.array(struct.unpack_from('<3i', d, o)) / FX; o += 12
            if not flag & 2:
                if flag & 8:
                    R = pivot_matrix((flag >> 4) & 15, flag & 0x100, flag & 0x200, flag & 0x400, s16(d, o) / FX, s16(d, o + 2) / FX); o += 4
                else:
                    R = np.array([m00, *[x / FX for x in struct.unpack_from('<8h', d, o)]]).reshape(3, 3); o += 16
            if not flag & 4: S = np.array(struct.unpack_from('<3i', d, o)) / FX; o += 24
            self.node_srt.append((S, R.T, T)); self.node_mtx.append(srt(S, R.T, T))                             # NNS's _rc is the transpose of a column-vector matrix
        mats, _ = name_dict(d, o_mat + 4)
        self.materials = []
        for n, e in mats:
            o = o_mat + u32(d, e)
            self.materials.append(dict(name=n, dif_amb=u32(d, o + 4), spe_emi=u32(d, o + 8), poly_attr=u32(d, o + 12),
                                       teximage=u32(d, o + 20), flag=u16(d, o + 30), w=u16(d, o + 32), h=u16(d, o + 34),
                                       off=o, poly_mask=u32(d, o + 16), teximage_mask=u32(d, o + 24), cmds=set()))
        for which, key in ((0, 'texture'), (2, 'palette')):                   # the texture / palette name -> material lists
            for n, e in name_dict(d, o_mat + u16(d, o_mat + which))[0]:
                cnt = d[e + 2]; lst = o_mat + u16(d, e)
                for k in range(cnt): self.materials[d[lst + k]][key] = n
        self.dicts = [mdl + 0x40, o_mat + 4, o_mat + u16(d, o_mat), o_mat + u16(d, o_mat + 2), o_shp]   # for tree_lookup_errors
        shps, _ = name_dict(d, o_shp)
        self.shapes = []
        for n, e in shps:
            o = o_shp + u32(d, e)
            self.shapes.append((n, d[o + u32(d, o + 8):o + u32(d, o + 8) + u32(d, o + 12)]))
        self.sbc = d[o_sbc:o_mat]
        self.max_scale = 0.0        # the largest scale a display list applies to its fx16 vertices (set by draw)
        self.vtx10 = 0; self.vtx10_scale = 0.0     # vertices stored in the 10-bit format (6 fraction bits), and their largest scale

    def draw(self, node_mtx=None):
        """Run the render commands with the given node matrices (4x4, column vectors; default: the model's own).
        -> vertices [(position in the scene, position as stored * scales (bind space here), node, material, shape,
        (s, t) in texels, normal)], polygon counts by primitive, the deepest matrix-stack entry used."""
        node_mtx = self.node_mtx if node_mtx is None else node_mtx
        self.vtx10 = 0
        cur = np.eye(4); cur_node = -1; stack = {}; stack_node = {}; deepest = -1; mat = -1
        verts = []; prims = dict(triangles=0, quads=0, tri_strips=0, quad_strips=0, strip_triangles=0, strip_quads=0)
        sbc = self.sbc; o = 0
        while True:
            op = sbc[o] & 0x1F; opt = sbc[o] >> 5; o += 1
            if op == 0: continue
            if op == 1: break
            if op == 2: o += 2                                                 # NODE: node, visible
            elif op == 3:                                                      # MTX: restore
                cur = stack[sbc[o]]; cur_node = stack_node[sbc[o]]; deepest = max(deepest, sbc[o]); o += 1
            elif op == 4: mat = sbc[o]; o += 1
            elif op == 5:
                cur, cur_node, deepest = self.run_dl(sbc[o], cur, cur_node, stack, stack_node, deepest, mat, verts, prims); o += 1
            elif op == 6:                                                      # NODEDESC: node, parent, flags [, store] [, restore]
                node = sbc[o]; o += 3
                store = restore = None
                if opt & 1: store = sbc[o]; o += 1
                if opt & 2: restore = sbc[o]; o += 1
                if restore is not None: cur = stack[restore]; deepest = max(deepest, restore)
                cur = cur @ node_mtx[node]; cur_node = node
                if store is not None: stack[store] = cur; stack_node[store] = node; deepest = max(deepest, store)
            elif op in (7, 8):                                                 # billboards (not written by ToG3D)
                raise ValueError('billboard command in the render commands')
            elif op == 9: raise ValueError('weighted (NODEMIX) skinning in the render commands: the models are rigid')
            elif op == 10: o += 8
            elif op == 11:
                s = self.inv_pos_scale if opt & 1 else self.pos_scale
                cur = cur @ np.diag([s, s, s, 1.0])
            elif op in (12, 13): o += 2
            else: raise ValueError(f'unknown render command {op:#x}')
        return verts, prims, deepest

    def run_dl(self, shp, cur, cur_node, stack, stack_node, deepest, mat, verts, prims):
        last = np.zeros(3); uv = (0.0, 0.0); nrm = np.zeros(3); kind = None; n = 0; scale = np.ones(3)
        def end():
            if kind is None: return
            if kind == 0: assert n % 3 == 0; prims['triangles'] += n // 3
            elif kind == 1: assert n % 4 == 0; prims['quads'] += n // 4
            elif kind == 2: prims['tri_strips'] += 1; prims['strip_triangles'] += n - 2
            else: prims['quad_strips'] += 1; prims['strip_quads'] += (n - 2) // 2
        for c, p in gx_commands(self.shapes[shp][1]):
            if mat >= 0: self.materials[mat]['cmds'].add(c)
            if c == 0x14:
                i = p[0] & 31; cur = stack[i]; cur_node = stack_node[i]; deepest = max(deepest, i); scale = np.ones(3)
            elif c == 0x1B:
                sc = np.array([sext(x, 32) / FX for x in p]); cur = cur @ np.diag([*sc, 1.0]); scale = scale * sc
            elif c in (0x10, 0x11, 0x12, 0x13, 0x15, 0x16, 0x17, 0x18, 0x19, 0x1A, 0x1C):
                raise ValueError(f'matrix command {c:#x} in a display list: not expected from ToG3D')
            elif c == 0x21: nrm = np.array([sext(p[0] >> (10 * k), 10) / 512.0 for k in range(3)])
            elif c == 0x22: uv = (sext(p[0], 16) / 16.0, sext(p[0] >> 16, 16) / 16.0)
            elif c == 0x40: end(); kind = p[0] & 3; n = 0
            elif c == 0x41: end(); kind = None
            elif 0x23 <= c <= 0x28:
                if c == 0x23: last = np.array([sext(p[0], 16), sext(p[0] >> 16, 16), sext(p[1], 16)]) / FX
                elif c == 0x24: last = np.array([sext(p[0] >> (10 * k), 10) * 64 for k in range(3)]) / FX
                elif c == 0x25: last = np.array([sext(p[0], 16) / FX, sext(p[0] >> 16, 16) / FX, last[2]])
                elif c == 0x26: last = np.array([sext(p[0], 16) / FX, last[1], sext(p[0] >> 16, 16) / FX])
                elif c == 0x27: last = np.array([last[0], sext(p[0], 16) / FX, sext(p[0] >> 16, 16) / FX])
                else: last = last + np.array([sext(p[0] >> (10 * k), 10) for k in range(3)]) / FX
                n += 1
                if c == 0x24: self.vtx10 += 1; self.vtx10_scale = max(self.vtx10_scale, float(np.abs(scale).max()))
                self.max_scale = max(self.max_scale, float(np.abs(scale).max()))
                verts.append(((cur @ [*last, 1.0])[:3], last * scale, cur_node, mat, shp, uv, nrm))
        end()
        return cur, cur_node, deepest

def srt(S, R, T):
    M = np.eye(4); M[:3, :3] = np.asarray(R) * np.asarray(S)[None, :]; M[:3, 3] = T
    return M

TEX_BPP = {1: 8, 2: 2, 3: 4, 4: 8, 5: 2, 6: 8, 7: 16}
TEX_FORMAT = {1: 'a3i5', 2: 'palette4', 3: 'palette16', 4: 'palette256', 5: 'compressed4x4', 6: 'a5i3', 7: 'direct'}
PAL_COLOURS = {'a3i5': 32, 'palette4': 4, 'palette16': 16, 'palette256': 256, 'a5i3': 8}

def tree_lookup(d, o, name):
    """NNS_G3dGetResDictIdxByName: walk the dictionary's patricia tree (nodes of u8 refBit, left, right, entry) with
    the 16-byte name's bits -> the entry index it ends on (the caller compares the names)."""
    nm = name.encode('ascii').ljust(16, b'\0'); tree = o + 8
    node = lambda i: d[tree + 4 * i:tree + 4 * i + 4]
    p = node(0); x = node(p[1])
    while p[0] > x[0]:
        p = x; x = node(x[2] if (nm[x[0] >> 3] >> (x[0] & 7)) & 1 else x[1])
    return x[3]

def tree_lookup_errors(d, dict_offsets):
    """Names of the dictionaries at the offsets that NNS's walk does not find, and the number of names tried."""
    bad = []; n = 0
    for o in dict_offsets:
        for k, (name, _) in enumerate(name_dict(d, o)[0]):
            n += 1
            if tree_lookup(d, o, name) != k: bad.append(name)
    return bad, n

def read_tex0(d, t):
    """The TEX0 block at t (NNSG3dResTex) -> dict: sizes, the textures (their parameter word, and where their image
    is) and the palettes (their offset in the palette data and the 4-colour flag)."""
    tex = dict(texture_bytes=u16(d, t + 0x0C) * 8 + u16(d, t + 0x1C) * 8 * 3 // 2,           # 4x4 blocks: data + half as much index data
               palette_bytes=u16(d, t + 0x30) * 8, textures=[], palettes=[], block_bytes=u32(d, t + 4), pltt_flag=u16(d, t + 0x32))
    ofs_tex = u32(d, t + 0x14); td = u16(d, t + 0x0E); pd = u16(d, t + 0x34); ofs_pal = u32(d, t + 0x38)
    tex['dicts'] = [t + td, t + pd]; tex['data'] = d; tex['pal_at'] = t + ofs_pal; tex['pal_end'] = t + ofs_pal + tex['palette_bytes']
    for n, e in name_dict(d, t + td)[0]:
        p = u32(d, e); fmt = (p >> 26) & 7; w = 8 << ((p >> 20) & 7); h = 8 << ((p >> 23) & 7)
        tex['textures'].append(dict(name=n, w=w, h=h, format=TEX_FORMAT.get(fmt, str(fmt)), param=p, colour0=bool(p >> 29 & 1),
                                    at=t + (u32(d, t + 0x24) if fmt == 5 else ofs_tex) + (p & 0xFFFF) * 8, bytes=w * h * TEX_BPP.get(fmt, 0) // 8,
                                    extra=u32(d, e + 4), in_block=(p & 0xFFFF) * 8 + w * h * TEX_BPP.get(fmt, 0) // 8 <= u16(d, t + (0x1C if fmt == 5 else 0x0C)) * 8))
    for n, e in name_dict(d, t + pd)[0]:
        tex['palettes'].append(dict(name=n, at=t + ofs_pal + u16(d, e) * 8, ofs=u16(d, e) * 8, four=bool(u16(d, e + 2) & 1)))
    tex['palette_names'] = [x['name'] for x in tex['palettes']]
    # GFL_G3DResUploadAndReleaseTexData (external/pokebw2/src/gfl/g3d_system.c) shrinks the file's heap block to
    # end where the texture images begin: everything it still needs (both dictionaries) must be before that, and
    # the texture block must be the file's last
    tex['keep_after_upload'] = t + ofs_tex
    tex['layout_ok'] = td + u16(d, t + td + 2) <= ofs_tex and pd + u16(d, t + pd + 2) <= ofs_tex and ofs_pal >= ofs_tex
    return tex

def decode_texture(tex, x, palette=None):
    """One texture of read_tex0's result with its palette (default NAME_pl) -> (index, alpha level, 15-bit colour) of
    every pixel, (h, w) arrays. Level: 0 / 1 for the palette formats (0 = index 0 of a colour-0-transparent
    texture), 0-7 for a3i5, 0-31 for a5i3."""
    d = tex['data']; fmt = x['format']; w, h = x['w'], x['h']
    if fmt not in PAL_COLOURS: raise ValueError(f'texture {x["name"]}: format {fmt} is not decoded here')
    pal = next((p for p in tex['palettes'] if p['name'] == (palette or x['name'] + '_pl')), None)
    if pal is None: raise ValueError(f'texture {x["name"]}: no palette {palette or x["name"] + "_pl"}')
    raw = np.frombuffer(d, np.uint8, x['bytes'], x['at']).astype(int)
    if fmt == 'palette4': idx = np.stack([(raw >> (2 * k)) & 3 for k in range(4)], 1).ravel(); level = np.ones_like(idx)
    elif fmt == 'palette16': idx = np.stack([raw & 15, raw >> 4], 1).ravel(); level = np.ones_like(idx)
    elif fmt == 'palette256': idx = raw; level = np.ones_like(idx)
    elif fmt == 'a3i5': idx = raw & 31; level = raw >> 5
    else: idx = raw & 7; level = raw >> 3
    if x['colour0'] and fmt.startswith('palette'): level = (idx != 0).astype(int)
    n = min(PAL_COLOURS[fmt], (tex['pal_end'] - pal['at']) // 2)               # a palette may be cut short at the data's end
    if idx.max() >= n: raise ValueError(f'texture {x["name"]}: index {idx.max()} is past the palette data')
    colours = np.frombuffer(d, '<u2', n, pal['at']).astype(int) & 0x7FFF
    return idx.reshape(h, w), level.reshape(h, w), colours[idx].reshape(h, w)

def quantise_png(path, fmt, transparent0):
    """A PNG the way ToG3D stores it in a format -> (alpha level, 15-bit colour) of every pixel, the number of colours
    among the pixels above level 0, the number of pixels under alpha 128."""
    from PIL import Image
    a = np.array(Image.open(path).convert('RGBA')).astype(int)
    c = (a[..., 0] >> 3) | (a[..., 1] >> 3) << 5 | (a[..., 2] >> 3) << 10
    if fmt in ('a3i5', 'a5i3'):
        top = 7 if fmt == 'a3i5' else 31; level = (a[..., 3] * top * 2 + 255) // 510
    else: level = (a[..., 3] >= 128).astype(int)
    return level, c, len(np.unique(c[level > 0])), int((a[..., 3] < 128).sum())

def texture_problems(tex, man_tex):
    """One manifest texture against the decoded TEX0 texture of its name -> list of problems."""
    name = man_tex['name']; x = next((t for t in tex['textures'] if t['name'] == name), None)
    if x is None: return [f'texture {name} is not in the file']
    fmt = man_tex.get('format'); t0 = bool(man_tex.get('transparent0')); out = []
    if fmt and x['format'] != fmt: return [f'texture {name}: {x["format"]}, manifest says {fmt}']
    if x['colour0'] != t0: out.append(f'texture {name}: colour 0 transparent bit is {int(x["colour0"])}, manifest says {int(t0)}')
    if x['extra'] != (0x80000000 | x['h'] << 11 | x['w']): out.append(f'texture {name}: size word {x["extra"]:#x}')
    if not x['in_block']: out.append(f'texture {name}: image past the texture data')
    pal = next((p for p in tex['palettes'] if p['name'] == name + '_pl'), None)
    if pal is None: return out + [f'texture {name}: no palette {name}_pl']
    if pal['four'] != (x['format'] == 'palette4'): out.append(f'palette {name}_pl: 4-colour flag {int(pal["four"])} for {x["format"]}')
    if not pal['four'] and pal['ofs'] % 16: out.append(f'palette {name}_pl at {pal["ofs"]}: not a multiple of 16 (NNS halves it)')
    if pal['four'] and not tex['pltt_flag'] & 0x8000: out.append('a 4-colour palette, but the palette info flag 0x8000 is clear')
    try:
        idx, level, colour = decode_texture(tex, x)
        want_level, want_colour, ncol, clear = quantise_png(man_tex['png'], x['format'], t0)
    except Exception as e: return out + [f'texture {name}: {e}']
    if want_level.shape != level.shape: return out + [f'texture {name}: {x["w"]}x{x["h"]}, the PNG is {want_level.shape[1]}x{want_level.shape[0]}']
    if (level != want_level).any(): out.append(f'texture {name}: {int((level != want_level).sum())} pixels with another alpha level than the PNG')
    else:
        diff = (colour != want_colour) & (level > 0)
        if diff.any(): out.append(f'texture {name}: {int(diff.sum())} pixels with another colour than the PNG')
    if t0 and ((idx == 0) != (want_level == 0)).any(): out.append(f'texture {name}: index 0 is not exactly the PNG\'s transparent pixels')
    x['checked'] = f'{int(level.size)} pixels equal, {ncol} colours, {len(np.unique(level))} alpha level(s)'
    return out

def read_nsbmd(path):
    d = open(path, 'rb').read(); b = blocks(d, b'BMD0'); mdl0 = b[b'MDL0']
    models = [Model(d, mdl0 + u32(d, e), n) for n, e in name_dict(d, mdl0 + 8)[0]]
    tex = dict(texture_bytes=0, palette_bytes=0, textures=[], palettes=[], palette_names=[], dicts=[], keep_after_upload=len(d), embedded=False)
    if b'TEX0' in b:
        t = b[b'TEX0']; tex = read_tex0(d, t); tex['embedded'] = True
        tex['trim_ok'] = t == max(b.values()) and tex['layout_ok']
    bad, n = tree_lookup_errors(d, [mdl0 + 8] + [o for m in models for o in m.dicts] + tex['dicts'])
    return dict(bytes=len(d), models=models, tex=tex, mdl0_bytes=u32(d, mdl0 + 4), data=d, tree_bad=bad, tree_names=n)

def read_nsbtx(path):
    d = open(path, 'rb').read(); b = blocks(d, b'BTX0'); tex = read_tex0(d, b[b'TEX0'])
    bad, n = tree_lookup_errors(d, tex['dicts'])
    return dict(bytes=len(d), tex=tex, tree_bad=bad, tree_names=n)

def col15(v, default):
    return default if v is None else sum(int(np.floor(float(x) * 31 + 0.5)) << (5 * k) for k, x in enumerate(v))

def material_words(m):
    """A manifest material -> the words ToG3D must have written: diffAmb, specEmi, polyAttr without the light mask,
    the light mask (None: any but 0), the wrap bits of texImageParam."""
    lit = bool(m.get('lit')); mode = m.get('mode', 'opaque')
    faces = {'back': 0x80, 'front': 0x40}.get(m.get('cull'), 0xC0)
    alpha = int(m['alpha']) if mode == 'blend' else 31
    attr = faces | alpha << 16 | int(m.get('polygon_id', 0)) << 24
    lights = (int(m['lights']) if 'lights' in m else None) if lit else 0
    return dict(dif_amb=0x7FFF if lit else col15(m.get('colour'), 0x7FFF) | 0x8000, spe_emi=col15(m.get('emission'), 0) << 16,
                poly_attr=attr, lights=lights, wrap=0x30000 if m.get('wrap', 'repeat') == 'repeat' else 0)

def material_problems(m, want, man):
    """One file material against its manifest material -> list of problems."""
    out = []; n = m['name']; w = material_words(want)
    if m.get('texture') != want['texture'] or m.get('palette') != want['texture'] + '_pl': out.append(f'material {n}: texture {m.get("texture")} / palette {m.get("palette")}')
    if m['dif_amb'] != w['dif_amb']: out.append(f'material {n}: DIF_AMB {m["dif_amb"]:#x}, expected {w["dif_amb"]:#x}')
    if m['spe_emi'] != w['spe_emi']: out.append(f'material {n}: SPE_EMI {m["spe_emi"]:#x}, expected {w["spe_emi"]:#x}')
    if m['poly_attr'] & ~0xF != w['poly_attr']: out.append(f'material {n}: polygon attributes {m["poly_attr"]:#x}, expected {w["poly_attr"]:#x} + lights')
    lights = m['poly_attr'] & 0xF
    if w['lights'] is None and not lights: out.append(f'material {n}: no light enabled')
    if w['lights'] is not None and lights != w['lights']: out.append(f'material {n}: light mask {lights}, expected {w["lights"]}')
    if m['poly_mask'] & 0x3F1F00FF != 0x3F1F00FF: out.append(f'material {n}: polygon attribute mask {m["poly_mask"]:#x} leaves material bits to the global value')
    if m['teximage'] & 0x30000 != w['wrap']: out.append(f'material {n}: texture parameter {m["teximage"]:#x}, repeat bits expected {w["wrap"]:#x}')
    if m['teximage'] & 0x3FFCFFFF: out.append(f'material {n}: texture parameter {m["teximage"]:#x} has format / size / flip bits (those come from the texture when it is bound)')
    if m['flag'] & 0x7C0 != 0x7C0: out.append(f'material {n}: flag {m["flag"]:#x}: not all of diffuse / ambient / vertex colour / specular / emission are the material\'s own')
    t = next((t for t in man['textures'] if t['name'] == want['texture']), None)
    if t is None: out.append(f'material {n}: texture {want["texture"]} is not in the manifest')
    else:
        from PIL import Image
        if Image.open(t['png']).size != (m['w'], m['h']): out.append(f'material {n}: texture size {m["w"]}x{m["h"]} is not the PNG\'s')
        if want.get('mode') == 'clip' and not t.get('transparent0'): out.append(f'material {n}: clip with a texture that is not transparent0')
    if m['cmds']:                                                              # (no commands: no triangles on this material)
        if want.get('lit') and 0x21 not in m['cmds']: out.append(f'material {n}: lit, but no normals in its display lists')
        if not want.get('lit') and m['cmds'] & {0x20, 0x21}: out.append(f'material {n}: unlit, but its display lists set normals or colours (the DIF_AMB vertex colour is lost)')
    return out

MAT_JSON = (('diffAmb', 4, 4, 'dif_amb'), ('specEmi', 8, 4, 'spe_emi'), ('polyAttr', 12, 4, 'poly_attr'), ('polyAttrMask', 16, 4, 'poly_mask'),
            ('texImageParam', 20, 4, 'teximage'), ('flag', 30, 2, 'flag'))

def mat_json_problems(path, md, model):
    """NAME.mat.json against the NSBMD: every material, the reader's own offsets, the file's bytes at them."""
    if not os.path.exists(path): return [f'{os.path.basename(path)} is missing']
    j = json.load(open(path)); d = md['data']; out = []
    if [x['name'] for x in j['materials']] != [m['name'] for m in model.materials]: return ['mat.json: material names / order differ from the file']
    for i, (x, m) in enumerate(zip(j['materials'], model.materials)):
        if x['index'] != i or x['offset'] != m['off']: out.append(f'mat.json: material {m["name"]} index / offset')
        for key, rel, size, mine in MAT_JSON:
            e = x[key]; at = e['offset']
            got = u16(d, at) if size == 2 else u32(d, at)
            if at != m['off'] + rel or e['size'] != size or e['value'] != got or got != m[mine]:
                out.append(f'mat.json: material {m["name"]} {key}: offset {at} value {e["value"]}, the file has {got:#x} at {m["off"] + rel}')
    return out

# ---- NSBCA ---------------------------------------------------------------------------------------------------------
class JointAnim:
    def __init__(self, d, o, name):
        assert d[o:o + 4] == b'J\0AC', 'joint animation magic'
        self.d, self.o, self.name = d, o, name
        self.frames, self.num_node = u16(d, o + 4), u16(d, o + 6)
        self.rot3, self.rot5 = o + u32(d, o + 12), o + u32(d, o + 16)
        self.tags = [o + u16(d, o + 20 + 2 * k) for k in range(self.num_node)]
        self.steps = set(); self.fx16_tracks = 0; self.tracks = 0; self.const_tracks = 0
        self.node_ids = [u32(d, t) >> 24 for t in self.tags]

    def track(self, info, off, frame, read):
        """NNS's rule for a track value at a frame: (index a, index b, weight of b) -> blended by the caller."""
        step = (info >> 30) & 3; last = (info >> 16) & 0x1FFF
        self.steps.add(1 << step)
        if step == 0: return read(frame), None, 0
        mask = (1 << step) - 1
        if frame & mask == 0: return read(frame >> step), None, 0
        if frame > last: return read((last >> step) + (frame & mask)), None, 0
        return read(frame >> step), read((frame >> step) + 1), (frame & mask) / (mask + 1)

    def rot(self, idx):
        d = self.d
        if idx & 0x8000:
            o = self.rot3 + 6 * (idx & 0x7FFF); info = u16(d, o)
            return pivot_matrix(info & 15, info & 0x10, info & 0x20, info & 0x40, s16(d, o + 2) / FX, s16(d, o + 4) / FX)
        return rot5_matrix(struct.unpack_from('<5h', d, self.rot5 + 10 * idx))

    def node(self, k, frame, count=False):
        """-> (S, R as a column-vector matrix, T) of the k-th animated node at a frame, or None for 'not animated'."""
        d = self.d; o = self.tags[k]; tag = u32(d, o); o += 4
        T = np.zeros(3); R = np.eye(3); S = np.ones(3)
        if tag & 1: return S, R, T
        base = self.o
        def note(const, info=0):
            if count:
                self.tracks += 1; self.const_tracks += const; self.fx16_tracks += (not const) and bool(info & 0x20000000)
        if not tag & 6:                                                        # not IDENTITY_T, not BASE_T
            for c in range(3):
                if tag & (8 << c): T[c] = s32(d, o) / FX; o += 4; note(1)
                else:
                    info, off = u32(d, o), base + u32(d, o + 4); o += 8; note(0, info)
                    rd = (lambda i: s16(d, off + 2 * i) / FX) if info & 0x20000000 else (lambda i: s32(d, off + 4 * i) / FX)
                    a, b, w = self.track(info, off, frame, rd); T[c] = a if b is None else a * (1 - w) + b * w
        elif tag & 4: T = None
        if not tag & 0xC0:
            if tag & 0x100: R = self.rot(u32(d, o)).T; o += 4; note(1)
            else:
                info, off = u32(d, o), base + u32(d, o + 4); o += 8; note(0)
                a, b, w = self.track(info, off, frame, lambda i: self.rot(u16(d, off + 2 * i)))
                if b is None: R = a.T
                else:                                                          # NNS: blend the two, renormalise two rows, cross
                    m = a * (1 - w) + b * w
                    r0 = m[0] / np.linalg.norm(m[0]); r1 = m[1] / np.linalg.norm(m[1])
                    R = np.array([r0, r1, np.cross(r0, r1)]).T
        elif tag & 0x80: R = None
        if not tag & 0x600:
            for c in range(3):
                if tag & (0x800 << c): S[c] = s32(d, o) / FX; o += 8; note(1)
                else:
                    info, off = u32(d, o), base + u32(d, o + 4); o += 8; note(0, info)
                    rd = (lambda i: s16(d, off + 4 * i) / FX) if info & 0x20000000 else (lambda i: s32(d, off + 8 * i) / FX)
                    a, b, w = self.track(info, off, frame, rd); S[c] = a if b is None else a * (1 - w) + b * w
        elif tag & 0x400: S = None
        return S, R, T

    def matrices(self, frame, model, count=False):
        """Node matrices of a model at a frame (the model's own where the animation says 'base' or has no node)."""
        out = list(model.node_mtx)
        for k in range(self.num_node):
            n = self.node_ids[k]; S, R, T = self.node(k, frame, count)
            S0, R0, T0 = model.node_srt[n]                                     # 'base' flags: the model's rest value
            out[n] = srt(S0 if S is None else S, R0 if R is None else R, T0 if T is None else T)
        return out

def read_nsbca(path):
    d = open(path, 'rb').read(); b = blocks(d, b'BCA0'); j = b[b'JNT0']
    return dict(bytes=len(d), anims=[JointAnim(d, j + u32(d, e), n) for n, e in name_dict(d, j + 8)[0]])

# ---- the comparison --------------------------------------------------------------------------------------------------
def load_manifest(path):
    man = json.load(open(path)); base = path[:-5]
    A = lambda ext, dt, shape: np.fromfile(f'{base}.{ext}', dt).reshape(shape)
    man['pos'] = A('pos.f32', '<f4', (-1, 3)).astype(float); man['vj'] = A('vj.i32', '<i4', -1)
    man['tri'] = A('tri.i32', '<i4', (-1, 3)); man['uv'] = A('uv.f32', '<f4', (-1, 3, 2)).astype(float); man['tm'] = A('tm.i32', '<i4', -1)
    man['nrm'] = A('nrm.f32', '<f4', (-1, 3)).astype(float)
    man['base'] = base
    return man

def match_vertices(man, verts, model):
    """Each stored vertex -> the exporter's vertex of its joint nearest in the bind pose. -> indices, largest distance."""
    idx = np.zeros(len(verts), int); worst = 0.0
    by_joint = {}
    for i, j in enumerate(man['vj']): by_joint.setdefault(int(j), []).append(i)
    by_joint = {j: np.array(v) for j, v in by_joint.items()}
    for k, v in enumerate(verts):
        j = v[2] - 1                                                           # node 0 is the root
        if j not in by_joint: raise ValueError(f'a stored vertex is on node {v[2]}, which has no vertices in the manifest')
        cand = by_joint[j]; dist = np.linalg.norm(man['pos'][cand] - v[1], axis=1); a = int(np.argmin(dist))
        idx[k] = cand[a]; worst = max(worst, float(dist[a]))
    return idx, worst

def uv_error(man, verts, idx, model):
    """Largest distance in texels between a stored vertex's texture coordinates and the nearest of its exporter
    corners' (s = u * w, t = (1 - v) * h; whole repeats of the texture ignored)."""
    corners = {}
    for t in range(len(man['tri'])):
        for c in range(3): corners.setdefault((int(man['tri'][t, c]), int(man['tm'][t])), []).append(man['uv'][t, c])
    worst = 0.0
    order = [x['name'] for x in man['materials']]                             # the file's materials are in CTRMapV's order (by name)
    for k, v in enumerate(verts):
        m = model.materials[v[3]]; w, h = m['w'], m['h']
        if m['name'] not in order: return float('inf')
        cs = np.array(corners.get((int(idx[k]), order.index(m['name'])), []))
        if not len(cs): return float('inf')
        d = np.stack([cs[:, 0] * w - v[5][0], (1 - cs[:, 1]) * h - v[5][1]], 1)
        d[:, 0] -= np.round(d[:, 0] / w) * w; d[:, 1] -= np.round(d[:, 1] / h) * h
        worst = max(worst, float(np.abs(d).max(1).min()))
    return worst

def position_bound(model):
    """The largest distance a stored vertex can be from the exporter's, before any joint scale (see the docstring)."""
    return np.sqrt(3) * (max(model.max_scale, 64 * model.vtx10_scale) / 4096 + 8 / 8192)

def tolerance(man, model, anim_srt, stepped, size):
    S = float(np.abs(anim_srt[..., :3]).max()); vmax = float(np.linalg.norm(man['pos'], axis=1).max()); P = model.max_scale
    tol = S * position_bound(model) + S * vmax * 11.5 / 4096 + vmax * np.sqrt(3) / 4096 + np.sqrt(3) / 4096
    return tol + (0.005 * size if stepped else 0.0)

def runs(flags):
    """[0/1 a frame] -> 'first-last, ...' of the frames that are 1."""
    out = []; start = None
    for i, v in enumerate(list(flags) + [0]):
        if v and start is None: start = i
        if not v and start is not None: out.append(f'{start}-{i - 1}'); start = None
    return ', '.join(out) or 'none'

def facing_count(man, chk_pose, cam):
    """Triangles of a pose that face the camera and have a corner in view (the DS keeps only those: culled and
    off-screen polygons do not use its 2048-polygon / 6144-vertex buffers). An estimate from the exporter's own check
    pose and camera row (eye, target, vertical fov; 4:3): no clipping of triangles that straddle the screen's edge."""
    eye, f = cam[:3], cam[3:6] - cam[:3]; f = f / np.linalg.norm(f)
    r = np.cross(f, [0.0, 1.0, 0.0]); r /= np.linalg.norm(r); u = np.cross(r, f); t = np.tan(np.radians(cam[6]) / 2)
    p = chk_pose - eye; z = p @ f; inside = (z > 1.0) & (np.abs(p @ r) <= z * t * 4 / 3) & (np.abs(p @ u) <= z * t)
    tri = man['tri']; a, b, c = chk_pose[tri[:, 0]], chk_pose[tri[:, 1]], chk_pose[tri[:, 2]]
    front = np.einsum('ij,ij->i', np.cross(b - a, c - a), eye - a) > 0
    return int((front & inside[tri].any(1)).sum())

def check(man_path, out_dir, only=None, apicula=False):
    """-> rows (dicts) for the table: one for the model, one per animation."""
    man = load_manifest(man_path); name = man['name']; rows = []
    md_path = os.path.join(out_dir, name + '.nsbmd'); md = read_nsbmd(md_path); model = md['models'][0]
    verts, prims, deepest = model.draw()
    idx, bind_err = match_vertices(man, verts, model)
    used = set(int(i) for i in man['tri'].ravel()); missing = len(used - set(int(i) for i in idx))
    polys = prims['triangles'] + prims['quads'] + prims['strip_triangles'] + prims['strip_quads']
    tris = prims['triangles'] + 2 * prims['quads'] + prims['strip_triangles'] + 2 * prims['strip_quads']
    joints_ok = model.nodes == ['root'] + man['joints']
    by_name = {m['name']: m for m in man['materials']}
    lit_mat = [bool(by_name.get(m['name'], {}).get('lit')) for m in model.materials]       # normals are only stored for lit materials
    nrm_err = max([float(np.linalg.norm(v[6] - man['nrm'][idx[k]])) for k, v in enumerate(verts) if lit_mat[v[3]]], default=0.0)
    row = dict(file=os.path.basename(md_path), bytes=md['bytes'], polygons=polys, verts=len(verts), prims=prims, joints=model.num_node,
               stack=deepest, tex=md['tex'], bind_err=bind_err, uv_err=uv_error(man, verts, idx, model), nrm_err=nrm_err,
               lights=[m['poly_attr'] & 15 for m in model.materials], cull=[(m['poly_attr'] >> 6) & 3 for m in model.materials],
               mats=model.materials, pos_scale=model.pos_scale, mdl0=md['mdl0_bytes'], vtx10=model.vtx10)
    problems = []
    if tris != man['triangles']: problems.append(f'{tris} triangles drawn, {man["triangles"]} in the manifest')
    if missing: problems.append(f'{missing} of the exporter\'s vertices are in no display list')
    if not joints_ok: problems.append('joint names / order differ from the manifest')
    if bind_err > position_bound(model): problems.append(f'bind positions off by {bind_err:.4f}')
    if row['uv_err'] > 0.51: problems.append(f'texture coordinates off by {row["uv_err"]:.2f} texels')
    if nrm_err > 0.02: problems.append(f'normals off by {nrm_err:.3f}')
    if deepest > 30: problems.append(f'matrix stack entry {deepest} used (the DS has 0-30)')
    if sorted(m['name'] for m in model.materials) != sorted(by_name): problems.append('material names differ from the manifest')
    for m in model.materials:
        if m['name'] in by_name: problems += material_problems(m, by_name[m['name']], man)
    problems += mat_json_problems(os.path.join(out_dir, name + '.mat.json'), md, model)
    if md['tree_bad']: problems.append(f'names NNS\'s dictionary walk does not find: {md["tree_bad"]}')
    if man.get('embed_textures', True):
        if not md['tex']['embedded']: problems.append('no TEX0 block')
        else:
            if not md['tex'].get('trim_ok'): problems.append('texture block layout: the images cannot be freed after upload')
            for t in man['textures']:
                # CTRMapV leaves out a texture no material uses (ToG3D's own TEX0 has every listed one)
                if not any(m['texture'] == t['name'] for m in man['materials']) and not any(x['name'] == t['name'] for x in md['tex']['textures']): continue
                problems += texture_problems(md['tex'], t)
    elif md['tex']['embedded']: problems.append('embed_textures is false, but the file has a TEX0 block')
    row['problems'] = problems; rows.append(row)

    if apicula and md['tex']['embedded']: row['apicula_tex'] = apicula_textures(md_path, man, md['tex'])
    for an in man.get('anims', []):
        if only and an['name'] != only: continue
        ca_path = os.path.join(out_dir, f'{name}__{an["name"]}.nsbca'); ca = read_nsbca(ca_path); ja = ca['anims'][0]
        srt_in = np.fromfile(f'{man["base"]}__{an["name"]}.srt.f32', '<f4').reshape(an['frames'], -1, 15)
        chk = np.fromfile(f'{man["base"]}__{an["name"]}.chk.f32', '<f4').reshape(len(an['check']), -1, 3).astype(float)
        worst = 0.0; worst_at = None; size = 0.0; facing = None
        cam_path = os.path.join(os.path.dirname(man_path), f'camera__{an["name"]}.f32')
        if os.path.exists(cam_path):
            cam = np.fromfile(cam_path, '<f4').reshape(-1, 7).astype(float)
            facing = max(facing_count(man, chk[ci], cam[f]) for ci, f in enumerate(an['check']))
        shown = [i for i, v in enumerate(an['visible']) if v]; offset = 0     # ToG3D --trim: only the first to the last shown frame
        if shown and ja.frames != an['frames'] and ja.frames == shown[-1] - shown[0] + 1: offset = shown[0]
        for ci, f in enumerate(an['check']):
            v2, _, _ = model.draw(ja.matrices(f - offset, model, count=ci == 0))
            got = np.array([v[0] for v in v2]); want = chk[ci][idx]
            e = np.linalg.norm(got - want, axis=1); k = int(np.argmax(e))
            if e[k] > worst: worst, worst_at = float(e[k]), (f, int(idx[k]))
            size = max(size, float(np.linalg.norm(chk[ci].max(0) - chk[ci].min(0))))
        stepped = ja.steps != {1} and bool(ja.steps)
        tol = tolerance(man, model, srt_in, stepped, size)
        problems = []
        if ja.frames != an['frames'] and not offset and not (shown and shown[-1] - shown[0] + 1 == ja.frames): problems.append(f'{ja.frames} frames in the file, {an["frames"]} in the manifest')
        if sorted(ja.node_ids) != list(range(model.num_node)): problems.append('not every joint is targeted')
        if worst > tol: problems.append(f'error {worst:.4f} over the tolerance {tol:.4f}')
        r = dict(file=os.path.basename(ca_path), bytes=ca['bytes'], frames=ja.frames, joints=ja.num_node, err=worst, frac=worst / size if size else 0.0,
                 tol=tol, size=size, at=worst_at, steps=sorted(ja.steps), checks=len(an['check']), problems=problems,
                 tracks=(ja.tracks, ja.const_tracks, ja.fx16_tracks), origin=an['origin'], shown=runs(an['visible']), offset=offset, shot_frames=an['frames'], facing=facing)
        if apicula: r['apicula'] = apicula_check(md_path, ca_path, man, dict(an, check=[f - offset for f in an['check']]), chk, model)
        rows.append(r)
    return rows

# ---- a second reader: apicula's glTF ---------------------------------------------------------------------------------
def apicula_check(md_path, ca_path, man, an, chk, model):
    """apicula convert -f gltf, then skin its vertices with its own animation samples -> largest error at the check
    frames (or a string saying why not)."""
    tmp = os.path.join(tempfile.gettempdir(), 'g3d_apicula')                  # one folder, overwritten every time
    try:
        r = subprocess.run([APICULA, 'convert', '-f', 'gltf', '--overwrite', md_path, ca_path, '-o', tmp], capture_output=True, text=True)
        g = os.path.join(tmp, man['name'] + '.gltf')
        if r.returncode or not os.path.exists(g): return 'no glTF: ' + (r.stderr or r.stdout).strip()[-120:]
        return gltf_error(g, man, an, chk)
    except Exception as e:
        return f'{type(e).__name__}: {e}'

def apicula_textures(md_path, man, tex):
    """apicula's own decoding of the file's textures (the PNGs its glTF conversion writes) against ours, pixel by pixel
    in the DS's own units: 15-bit colour where shown, and the alpha level (apicula writes 8-bit alpha: any of the
    usual expansions of our level is accepted). -> a string for the table."""
    from PIL import Image
    tmp = os.path.join(tempfile.gettempdir(), 'g3d_apicula_tex')
    r = subprocess.run([APICULA, 'convert', '-f', 'gltf', '--overwrite', md_path, '-o', tmp], capture_output=True, text=True)
    if r.returncode: return 'no conversion: ' + (r.stderr or r.stdout).strip()[-120:]
    same = 0; notes = []
    for x in tex['textures']:
        p = os.path.join(tmp, x['name'] + '.png')
        if not os.path.exists(p): notes.append(f'{x["name"]}: no PNG (not used by a material?)'); continue
        a = np.array(Image.open(p).convert('RGBA')).astype(int); idx, level, colour = decode_texture(tex, x)
        if a.shape[:2] != level.shape: notes.append(f'{x["name"]}: size'); continue
        c = (a[..., 0] >> 3) | (a[..., 1] >> 3) << 5 | (a[..., 2] >> 3) << 10
        top = {'a3i5': 7, 'a5i3': 31}.get(x['format'], 1)
        l5 = level * 4 + level // 2 if top == 7 else level                     # the DS's own 3 -> 5 bit alpha
        alphas = [level * 255 // top, (level * 255 * 2 + top) // (2 * top), (l5 << 3) | (l5 >> 2), l5 << 3, l5 * 255 // 31, (l5 * 510 + 31) // 62] if top > 1 else [level * 255]
        if any((a[..., 3] == e).all() for e in alphas) and (c == colour)[level > 0].all(): same += 1
        else: notes.append(f'{x["name"]}: differs')
    return f'{same} of {len(tex["textures"])} textures decode the same' + (' (' + '; '.join(notes) + ')' if notes else '')

def check_textures(man_path, out_dir):
    """OUT_DIR/NAME.nsbtx (ToG3D --textures) against the manifest's PNGs. -> ok"""
    man = json.load(open(man_path)); path = os.path.join(out_dir, man['name'] + '.nsbtx'); bt = read_nsbtx(path); tex = bt['tex']; problems = []
    if not tex['layout_ok']: problems.append('texture block layout')
    if bt['tree_bad']: problems.append(f'names NNS\'s dictionary walk does not find: {bt["tree_bad"]}')
    if [t['name'] for t in man['textures']] != [x['name'] for x in tex['textures']]: problems.append('texture names / order differ from the manifest')
    for t in man['textures']: problems += texture_problems(tex, t)
    print(f"{os.path.basename(path):34s} {bt['bytes']:7d} B  textures {tex['texture_bytes']} B + palettes {tex['palette_bytes']} B, {bt['tree_names']} names found by NNS's dictionary walk")
    for x in tex['textures']: print(f"{'':34s} {x['name']:16s} {x['w']}x{x['h']} {x['format']}{' colour 0 transparent' if x['colour0'] else ''}: {x.get('checked', 'NOT COMPARED')}")
    for p in problems: print(f"{'':34s} FAIL: {p}")
    print('OK' if not problems else 'FAILED')
    return not problems

def gltf_error(path, man, an, chk):
    G = json.load(open(path)); bufs = [open(os.path.join(os.path.dirname(path), b['uri']), 'rb').read() for b in G['buffers']]
    CT = {5120: 'i1', 5121: 'u1', 5122: '<i2', 5123: '<u2', 5125: '<u4', 5126: '<f4'}
    NC = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}
    def acc(i):
        a = G['accessors'][i]; bv = G['bufferViews'][a['bufferView']]; n = NC[a['type']]; dt = np.dtype(CT[a['componentType']])
        off = bv.get('byteOffset', 0) + a.get('byteOffset', 0); stride = bv.get('byteStride', 0) or dt.itemsize * n
        raw = np.frombuffer(bufs[bv['buffer']], np.uint8, stride * (a['count'] - 1) + dt.itemsize * n, off)
        if stride == dt.itemsize * n: out = raw.view(dt).reshape(a['count'], n)
        else: out = np.stack([raw[k * stride:k * stride + dt.itemsize * n].view(dt) for k in range(a['count'])])
        out = out.astype(float)
        if a.get('normalized'): out /= {'u1': 255.0, '<u2': 65535.0}[CT[a['componentType']]]
        return out
    nodes = G['nodes']; parent = {c: i for i, n in enumerate(nodes) for c in n.get('children', [])}
    mesh_node = next(i for i, n in enumerate(nodes) if 'mesh' in n and 'skin' in n); skin = G['skins'][nodes[mesh_node]['skin']]
    ibm = acc(skin['inverseBindMatrices']).reshape(-1, 4, 4).transpose(0, 2, 1); joints = skin['joints']
    P = []; J = []; W = []
    for prim in G['meshes'][nodes[mesh_node]['mesh']]['primitives']:
        at = prim['attributes']; P.append(acc(at['POSITION'])); J.append(acc(at['JOINTS_0'])); W.append(acc(at['WEIGHTS_0']))
    P, J, W = np.concatenate(P), np.concatenate(J).astype(int), np.concatenate(W)
    anim = G['animations'][0]; tracks = {}
    for ch in anim['channels']:
        s = anim['samplers'][ch['sampler']]; tracks[(ch['target']['node'], ch['target']['path'])] = (acc(s['input'])[:, 0], acc(s['output']))
    def at(tt, vv, t, quat):                                                   # glTF LINEAR sampling (apicula keeps fewer keys on stepped tracks)
        k = int(np.searchsorted(tt, t, 'right')) - 1
        if k < 0: return vv[0]
        if k >= len(tt) - 1: return vv[-1]
        w = (t - tt[k]) / (tt[k + 1] - tt[k]); a, b = vv[k], vv[k + 1]
        if quat and a @ b < 0: b = -b
        return a * (1 - w) + b * w
    def local(i, f):
        n = nodes[i]
        if 'matrix' in n: return np.array(n['matrix'], float).reshape(4, 4).T
        v = dict(translation=np.array(n.get('translation', [0, 0, 0]), float), rotation=np.array(n.get('rotation', [0, 0, 0, 1]), float),
                 scale=np.array(n.get('scale', [1, 1, 1]), float))
        for path in v:
            if (i, path) in tracks: v[path] = at(*tracks[(i, path)], f / 60.0, path == 'rotation')     # apicula writes 60 frames a second
        x, y, z, w = v['rotation'] / np.linalg.norm(v['rotation'])
        R = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                      [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
        return srt(v['scale'], R, v['translation'])
    def world(i, f): return (world(parent[i], f) if i in parent else np.eye(4)) @ local(i, f)
    # apicula's vertices -> the exporter's: same joint (by name), nearest position in the bind pose
    jn = [nodes[j].get('name', '') for j in joints]; idx = np.zeros(len(P), int)
    for k in range(len(P)):
        name = jn[J[k][int(np.argmax(W[k]))]]
        if name not in man['joints']: return f'vertex on joint {name!r}'
        cand = np.nonzero(man['vj'] == man['joints'].index(name))[0]
        idx[k] = cand[int(np.argmin(np.linalg.norm(man['pos'][cand] - P[k], axis=1)))]
    Ph = np.concatenate([P, np.ones((len(P), 1))], 1); worst = 0.0
    for ci, f in enumerate(an['check']):
        M = np.array([world(j, f) @ ibm[k] for k, j in enumerate(joints)])
        got = np.zeros((len(P), 3))
        for c in range(J.shape[1]):
            got += W[:, c:c + 1] * np.einsum('nij,nj->ni', M[J[:, c]], Ph)[:, :3]
        worst = max(worst, float(np.linalg.norm(got - chk[ci][idx], axis=1).max()))
    return worst

# ---- self-check against Black 2's own animations ---------------------------------------------------------------------
def selfcheck(narc=os.path.join(ROOT, 'external/pokebw2/extract/b2_us/files/a/1/5/8')):
    """This reader on every NSBCA of Black 2's demo archive (read-only): the packed rotations must decode to
    orthonormal rows (the bit layout), every node record must end where the next begins (the record layout: constant
    and animated T / R / S, the two words of a constant scale) and every animated track must be as long as NNS's
    index rule says (the frame-step layout ToG3D --step writes)."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import b2files
    files = rots = tracks = stepped = recs = 0; worst = 0.0; bad = []
    for i, e in enumerate(b2files.narc_entries(narc)):
        if e[:4] != b'BCA0': continue
        files += 1; j = blocks(e, b'BCA0')[b'JNT0']
        for n, ent in name_dict(e, j + 8)[0]:
            a = JointAnim(e, j + u32(e, ent), n); offs = {}; ends = {}
            def trk(o, small, big, rot=False):
                info, off = u32(e, o), u32(e, o + 4); st = (info >> 30) & 3; last = (info >> 16) & 0x1FFF
                cnt = a.frames if st == 0 else (last >> st) + 1 + max(0, a.frames - 1 - last)
                offs[off] = (cnt * (2 if rot else small if info & 0x20000000 else big), st); return cnt, off
            for k in range(a.num_node):
                o = a.tags[k]; tag = u32(e, o); o += 4
                if not tag & 1:
                    if not tag & 6:
                        for c in range(3):
                            if tag & (8 << c): o += 4
                            else: trk(o, 2, 4); o += 8
                    if not tag & 0xC0:
                        if tag & 0x100: idxs = [u32(e, o)]; o += 4
                        else: cnt, off = trk(o, 0, 0, True); o += 8; idxs = struct.unpack_from(f'<{cnt}H', e, a.o + off)
                        for idx in set(idxs):
                            if idx & 0x8000: continue
                            m = rot5_matrix(struct.unpack_from('<5h', e, a.rot5 + 10 * idx)); rots += 1
                            worst = max(worst, abs(m[0] @ m[1]), abs(np.linalg.norm(m[0]) - 1), abs(np.linalg.norm(m[1]) - 1))
                    if not tag & 0x600:
                        for c in range(3):
                            if tag & (0x800 << c): o += 8
                            else: trk(o, 4, 8); o += 8
                ends[a.tags[k]] = o
            ts = sorted(set(a.tags))
            for t0, t1 in zip(ts, ts[1:]):
                recs += 1
                if ends[t0] != t1: bad.append(f'file {i}: node record at {t0 - a.o:#x} ends at {ends[t0] - a.o:#x}, next at {t1 - a.o:#x}')
            ks = sorted(offs)
            for o1, o2 in zip(ks, ks[1:]):
                tracks += 1; stepped += bool(offs[o1][1])
                if not 0 <= o2 - o1 - offs[o1][0] < 4: bad.append(f'file {i}: track at {o1:#x} is {o2 - o1} bytes, expected {offs[o1][0]} (step {1 << offs[o1][1]})')
    vis = 0
    for i, e in enumerate(b2files.narc_entries(narc)):                         # NSBVA: the layout ToG3D writes itself
        if e[:4] != b'BVA0': continue
        v = blocks(e, b'BVA0')[b'VIS0']; a = v + u32(e, name_dict(e, v + 8)[0][0][1]); vis += 1
        fr, nn, size, zero = struct.unpack_from('<4H', e, a + 4)
        if e[a:a + 4] != b'V\0AV' or size != 12 + (fr * nn + 31) // 32 * 4 or zero or u32(e, v + 4) != a - v + size:
            bad.append(f'file {i}: NSBVA layout')
    # the dictionary walk and the texture reader (g3d checks of ToG3D's own TEX0 blocks rest on them)
    names = texs = 0; fmts = {}
    for i, e in enumerate(b2files.narc_entries(narc)):
        if e[:4] != b'BMD0': continue
        b = {e[o:o + 4]: o for o in (u32(e, 0x10 + 4 * k) for k in range(u16(e, 0xE)))}; m0 = b[b'MDL0']; ds = [m0 + 8]
        for n, ent in name_dict(e, m0 + 8)[0]:
            mdl = m0 + u32(e, ent); o_mat = mdl + u32(e, mdl + 8)
            ds += [mdl + 0x40, o_mat + 4, o_mat + u16(e, o_mat), o_mat + u16(e, o_mat + 2), mdl + u32(e, mdl + 12)]
        if b'TEX0' in b:
            tex = read_tex0(e, b[b'TEX0']); ds += tex['dicts']
            if not tex['layout_ok']: bad.append(f'file {i}: TEX0 layout')
            for o, unit in zip(tex['dicts'], (8, 4)):                          # the size field ToG3D writes
                cnt = e[o + 1]
                if u16(e, o + 2) != 8 + (cnt + 1) * 4 + 4 + cnt * (unit + 16): bad.append(f'file {i}: dictionary size field')
            for x in tex['textures']:
                texs += 1; fmts[x['format']] = fmts.get(x['format'], 0) + 1
                if not x['in_block'] or x['extra'] & 0x803FFFFF != (0x80000000 | x['h'] << 11 | x['w']): bad.append(f'file {i}: texture {x["name"]} size / place')
            for p in tex['palettes']:
                if not p['four'] and p['ofs'] % 16: bad.append(f'file {i}: palette {p["name"]} at {p["ofs"]}')
            if any(p['four'] for p in tex['palettes']) != bool(tex['pltt_flag'] & 0x8000): bad.append(f'file {i}: 4-colour palette flag')
        wrong, n = tree_lookup_errors(e, ds); names += n
        if wrong: bad.append(f'file {i}: the dictionary walk does not find {wrong[:3]}')
    print(f'{names} names in the dictionaries of Black 2\'s models and textures: all found by the patricia-tree walk; {texs} textures ({fmts}): '
          f'sizes, places, palette offsets (16-byte steps unless 4-colour) and flags as this reader and ToG3D have them')
    print(f'{vis} NSBVA files of Black 2: header and size = 12 + one bit a frame and node, in 32-bit words')
    print(f'{files} NSBCA files of Black 2: {rots} packed rotations, worst departure from orthonormal {worst:.5f}; {recs} node records; '
          f'{tracks} animated tracks ({stepped} with a frame step of 2 or 4)')
    if worst > 0.002: bad.append('packed rotations are not orthonormal: wrong bit layout')
    for b in bad[:10]: print('FAIL:', b)
    print('OK' if not bad else 'FAILED')
    return 0 if not bad else 1

# ---- output ------------------------------------------------------------------------------------------------------------
def print_rows(rows, verbose=True):
    ok = True
    for r in rows:
        if r['file'].endswith('.nsbmd'):
            p = r['prims']; t = r['tex']
            print(f"{r['file']:34s} {r['bytes']:7d} B  polygons {r['polygons']:4d} (tri {p['triangles']}, quad {p['quads']}, in {p['tri_strips']} tri strips {p['strip_triangles']}, "
                  f"in {p['quad_strips']} quad strips {p['strip_quads']})  stored vertices {r['verts']:4d}  joints {r['joints']:2d}  deepest stack entry {r['stack']:2d}  "
                  f"textures {t['texture_bytes']} B + palettes {t['palette_bytes']} B")
            if verbose:
                print(f"{'':34s} position scale {r['pos_scale']:g}, bind error {r['bind_err']:.4f}, uv error {r['uv_err']:.2f} texels, normal error {r['nrm_err']:.3f}, "
                      f"{r['vtx10']} vertices in the coarse 10-bit format, light masks {r['lights']}, textures {[(x['name'], x['w'], x['h'], x['format']) for x in t['textures']]}, palettes {t['palette_names']}")
                for m in r['mats']:
                    print(f"{'':34s} material {m['name']:16s} at {m['off']:#x}: DIF_AMB {m['dif_amb']:#010x} SPE_EMI {m['spe_emi']:#010x} polygon {m['poly_attr']:#010x} "
                          f"(lights {m['poly_attr'] & 15:#x}, faces {(m['poly_attr'] >> 6) & 3}, alpha {(m['poly_attr'] >> 16) & 31}, id {(m['poly_attr'] >> 24) & 63}) "
                          f"texture {m['teximage']:#010x} flag {m['flag']:#06x}  {m.get('texture')}")
                for x in t['textures']:
                    print(f"{'':34s} texture {x['name']:16s} {x['w']}x{x['h']} {x['format']}{' colour 0 transparent' if x['colour0'] else ''}: {x.get('checked', 'not compared')}")
                if not t['embedded']: print(f"{'':34s} no TEX0 block (embed_textures false)")
                if 'apicula_tex' in r: print(f"{'':34s} apicula: {r['apicula_tex']}")
        else:
            trimmed = f" (shot frames {r['offset']}-{r['offset'] + r['frames'] - 1} of {r['shot_frames']})" if r['frames'] != r['shot_frames'] else ''
            print(f"{r['file']:34s} {r['bytes']:7d} B  frames {r['frames']:3d}{trimmed} step {'/'.join(map(str, r['steps'])) or '-'}  joints {r['joints']:2d}  "
                  f"max error {r['err']:.4f} units = {r['frac'] * 100:.4f} % of {r['size']:.0f} (tolerance {r['tol']:.4f}; {r['checks']} frames checked)"
                  + (f"  facing the camera in view: up to {r['facing']} triangles" if r.get('facing') is not None else '')
                  + (f"  apicula: {r['apicula'] if isinstance(r['apicula'], str) else format(r['apicula'], '.4f')}" if 'apicula' in r else ''))
        for p in r['problems']: print(f"{'':34s} FAIL: {p}"); ok = False
    return ok

def print_shots(rows):
    """The files a shot needs (the animation's name is the shot): its models and their animations of that name."""
    shots = {}; model = None
    for r in rows:
        if r['file'].endswith('.nsbmd'): model = r; continue
        shots.setdefault(r['file'].split('__')[1][:-6], []).append((model, r))
    print()
    for shot, pairs in shots.items():
        md = sum(m['bytes'] for m, _ in pairs); ca = sum(c['bytes'] for _, c in pairs)
        keep = sum(m['tex']['keep_after_upload'] for m, _ in pairs)
        print(f"shot {shot:13s} {len(pairs)} model(s): NSBMD {md:7d} B + NSBCA {ca:7d} B = {md + ca:7d} B on the heap as loaded; "
              f"{keep + ca:7d} B once the texture images are in VRAM and freed (NSBMD {keep} B); texture VRAM {sum(m['tex']['texture_bytes'] for m, _ in pairs)} B, "
              f"palette VRAM {sum(m['tex']['palette_bytes'] for m, _ in pairs)} B; stored polygons {sum(m['polygons'] for m, _ in pairs)}, "
              f"stored vertices {sum(m['verts'] for m, _ in pairs)}; frames {pairs[0][1]['shot_frames']}")
        for m, c in pairs:
            print(f"     {m['file']:24s} origin {c['origin']}  shown on frames {c['shown']} of 0-{c['shot_frames'] - 1}"
                  + (f"  (animation frame = shot frame - {c['offset']})" if c['offset'] else ''))

def main(a):
    apicula = '--apicula' in a; a = [x for x in a if x != '--apicula']
    if a and a[0] == '--selfcheck': return selfcheck()
    if a and a[0] == '--textures': return 0 if check_textures(a[1], a[2]) else 1
    if a and a[0] == '--all':
        rows = []
        for man in sorted(glob.glob(os.path.join(a[1], '*.json'))): rows += check(man, a[2], apicula=apicula)
    elif len(a) >= 2: rows = check(a[0], a[1], a[2] if len(a) > 2 else None, apicula=apicula)
    else: print(__doc__); return 2
    ok = print_rows(rows)
    if a and a[0] == '--all': print_shots(rows)
    print('OK' if ok else 'FAILED')
    return 0 if ok else 1

if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
