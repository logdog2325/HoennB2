"""ORAS field-model motions (the second file of an 'MM' pack) + skeleton evaluation, numpy only.

Motion pack: u32 slot count, u32 offsets[count] (0 = empty). Slot 0 is the motion skeleton (bone count, names).
A motion slot, worked out from the bytes of the three models' packs (not from SPICA):
  u16 group count, u16 frame count,
  a little-endian bit stream of 3-bit codes: 2 header codes, then for every skeleton bone except the model root
    three vectors in the order translation, rotation, scale; a vector is one code 1 (= stays at the bind pose) or
    three axis codes: 0 = 0.0, 2 = pi/2, 3 = pi, 4 = -pi/2, 5 = a constant (one f32), 7 = a keyed curve,
  [0 to 4 zero bytes: rule unknown, so each is tried and the one that uses up the slot's bytes exactly is kept],
  for every keyed curve, in stream order: u8 n, n frame numbers (keys at 0 and at the last frame are implied),
  padding to 4 bytes, then in stream order: one f32 per constant, and per key of a curve f32 value, f32 slope
  (Hermite; slope per second at 30 fps).
Checks: the codes use up the group count exactly in all seven slots; five slots decode to the last byte with every
curve returning to its first value (Rayquaza 1/118, Kyogre 1/40, Groudon 1); Groudon 118: 77 of 80 curves loop;
Kyogre 118 does not decode cleanly and is not used. Rotations are Euler XYZ in radians (matrix Rz*Ry*Rx).
"""
import struct
import numpy as np
CONST = {0: 0.0, 2: np.pi / 2, 3: np.pi, 4: -np.pi / 2}

def _slot(d, o, end, nbones, lead):
    ngroups, frames = struct.unpack_from('<HH', d, o)
    nbytes = (ngroups * 3 + 7) // 8
    bits = int.from_bytes(d[o + 4:o + 4 + nbytes], 'little')
    codes = [(bits >> (3 * k)) & 7 for k in range(ngroups)]
    chans = []; g = 2
    for bone in range(1, nbones):
        for vec in 'TRS':
            if codes[g] == 1: g += 1; continue
            for ax in range(3): chans.append(((bone, vec, ax), codes[g + ax]))
            g += 3
    if g != ngroups: return None
    p = o + 4 + nbytes + lead; lists = []
    for key, c in chans:
        if c == 7:
            if p >= end: return None
            n = d[p]; lists.append([0] + list(d[p + 1:p + 1 + n]) + [frames]); p += 1 + n
    p = (p + 3) & ~3; li = iter(lists); curves = {}; loops = 0
    for key, c in chans:
        if c == 5:
            v = struct.unpack_from('<f', d, p)[0]; p += 4
            curves[key] = (np.array([0.0, frames]), np.array([v, v]), np.zeros(2))
        elif c == 7:
            fr = next(li)
            if p + 8 * len(fr) > end or fr != sorted(set(fr)): return None
            v = np.frombuffer(d, '<f4', 2 * len(fr), p).reshape(-1, 2); p += 8 * len(fr)
            curves[key] = (np.array(fr, float), v[:, 0].astype(float), v[:, 1].astype(float) / 30.0)
            loops += abs(v[0, 0] - v[-1, 0]) < 1e-3
        elif c in CONST:
            curves[key] = (np.array([0.0, frames]), np.full(2, CONST[c]), np.zeros(2))
    return dict(frames=frames, curves=curves, loops=int(loops), keyed=len(lists), tail=end - p, lead=lead,
                unknown=sum(1 for _, c in chans if c == 6))

def parse_pack(d, nbones):
    """{slot: dict(frames, curves={(bone_index, 'T'|'R'|'S', axis): (frames[], values[], slopes[])}, ...)}.
    bone_index is the model's bone index (bone 0 = the model root, which has no track)."""
    cnt = struct.unpack_from('<I', d, 0)[0]; offs = struct.unpack_from('<%dI' % cnt, d, 4)
    out = {}
    for slot in range(1, cnt):
        o = offs[slot]
        if not o: continue
        end = min([x for x in offs if x > o] + [len(d)])
        cands = [c for c in (_slot(d, o, end, nbones, lead) for lead in (0, 1, 2, 3, 4)) if c]
        if cands: out[slot] = max(cands, key=lambda c: (0 <= c['tail'] < 4, c['loops']))
    return out

def hermite(curve, t):
    fr, val, sl = curve
    t = min(max(t, fr[0]), fr[-1])
    i = int(np.searchsorted(fr, t, side='right')) - 1
    i = min(max(i, 0), len(fr) - 2)
    h = fr[i + 1] - fr[i]; s = (t - fr[i]) / h if h else 0.0
    s2, s3 = s * s, s * s * s
    return ((2 * s3 - 3 * s2 + 1) * val[i] + (s3 - 2 * s2 + s) * h * sl[i]
            + (-2 * s3 + 3 * s2) * val[i + 1] + (s3 - s2) * h * sl[i + 1])

def euler(rx, ry, rz):
    cx, sx, cy, sy, cz, sz = np.cos(rx), np.sin(rx), np.cos(ry), np.sin(ry), np.cos(rz), np.sin(rz)
    Rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    Ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    Rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    return Rz @ Ry @ Rx

def local_matrix(s, r, t):
    m = np.eye(4); m[:3, :3] = euler(*r) * np.array(s)[None, :]; m[:3, 3] = t
    return m

class Skeleton:
    def __init__(self, bones):
        self.names = [b['name'] for b in bones]; self.parent = [b['parent'] for b in bones]
        self.bind_srt = [(list(b['scale']), list(b['rot']), list(b['trans'])) for b in bones]
        self.index = {n: i for i, n in enumerate(self.names)}
        self.bind_world = self.world(self.bind_srt)
        self.inv_bind = [np.linalg.inv(m) for m in self.bind_world]
    def world(self, srt):
        out = []
        for i, (s, r, t) in enumerate(srt):
            m = local_matrix(s, r, t)
            out.append(out[self.parent[i]] @ m if self.parent[i] >= 0 else m)
        return out
    def pose(self, motion=None, t=0.0, extra=None, loop=True):
        """SRT list at motion frame t. extra: {bone name: (drx, dry, drz)} added to the Euler angles,
        or {bone name: ('T', dx, dy, dz)} added to the translation."""
        srt = [(list(s), list(r), list(tr)) for s, r, tr in self.bind_srt]
        if motion:
            if loop: t = t % motion['frames']
            for (bone, vec, ax), c in motion['curves'].items():
                srt[bone]['SRT'.index(vec)][ax] = hermite(c, t)
        for name, d in (extra or {}).items():
            i = self.index[name]
            if d[0] == 'T':
                for k in range(3): srt[i][2][k] += d[1 + k]
            else:
                for k in range(3): srt[i][1][k] += d[k]
        return srt
    def skin_matrices(self, srt):
        w = self.world(srt)
        return np.array([w[i] @ self.inv_bind[i] for i in range(len(w))])

# ---- battle motions (a/0/0/8, the 'PB' pack's first file: the same motion-pack format) on the field rig ----
ALIAS = {'Neck1': 'Neck', 'Tail1': 'Tail', 'LToeA': 'LToe', 'RToeA': 'RToe'}

def pack_bone_names(d):
    """Bone names of a motion pack's skeleton slot (slot 0): u32 count, 3 bytes a bone, then C strings.
    The first bone (Origin) has no name."""
    o = struct.unpack_from('<I', d, 4)[0]; n = struct.unpack_from('<I', d, o)[0]
    p = o + 4 + 3 * (n - 2) + 1; names = []
    while len(names) < n - 1:
        e = d.index(b'\0', p); names.append(d[p:e].decode('latin1')); p = e + 1
    return ['Origin'] + names

class Retarget:
    """Battle motions played on a field rig. Per frame the battle skeleton is posed (its own bind pose + the motion),
    and every field bone that has a battle bone of the same name takes that bone's world rotation relative to its
    bind pose (so different rest axes and the battle rig's extra in-between bones do not matter); other field bones
    keep their bind rotation under their parent. Bone positions come from the field rig's own bone offsets; the
    waist's travel is scaled by k (field size / battle size)."""
    def __init__(self, field, battle_bones, pack, k):
        self.f = field; self.b = Skeleton(battle_bones); self.k = k
        names = pack_bone_names(pack); self.motions = {}
        for slot, m in parse_pack(pack, len(names) + 1).items():
            if m['unknown'] or not 0 <= m['tail'] < 4: continue          # code 6 (unknown) or bytes left over
            curves = {(self.b.index[names[b - 1]], vec, ax): c for (b, vec, ax), c in m['curves'].items() if names[b - 1] in self.b.index}
            self.motions[slot] = dict(m, curves=curves)
        inv = {v: k_ for k_, v in ALIAS.items()}
        self.map = [self.b.index.get(n, self.b.index.get(inv.get(n))) for n in field.names]
        self.bind_b = self.b.bind_world; self.local_f = [local_matrix(*srt) for srt in field.bind_srt]
    def world(self, slot, t, loop=True):
        srt = self.b.pose(self.motions[slot], t, None, loop); wb = self.b.world(srt); out = []
        wi = self.b.index['Waist']
        for i, j in enumerate(self.map):
            par = out[self.f.parent[i]] if self.f.parent[i] >= 0 else np.eye(4)
            m = par @ self.local_f[i]
            if j is not None and self.f.names[i] not in ('Origin',) and self.f.parent[i] >= 0:
                m[:3, :3] = wb[j][:3, :3] @ np.linalg.inv(self.bind_b[j][:3, :3]) @ self.f.bind_world[i][:3, :3]
                if self.f.names[i] == 'Waist':
                    m[:3, 3] = self.f.bind_world[i][:3, 3] + (wb[wi][:3, 3] - self.bind_b[wi][:3, 3]) * self.k
            out.append(m)
        return out
