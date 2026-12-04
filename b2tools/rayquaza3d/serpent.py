"""Rayquaza flying like a serpent: the head leads along a path and every spine and tail bone sits on the same path
further back, turned along it, so the body bends through the path's S-curves and the tail trails (the result of a
spline-IK / follow-path rig, computed directly; a real build would bake it to NSBCA keys the same way).
Arms, jaw and the helper bones keep a pose from an ORAS motion and ride on their parents."""
import numpy as np
import oras_motion

class Path:
    def __init__(self, pts):
        self.p = np.asarray(pts, float); d = np.linalg.norm(np.diff(self.p, axis=0), axis=1)
        self.s = np.concatenate([[0], np.cumsum(d)]); self.length = self.s[-1]
    def at(self, s):
        if s <= 0: return self.p[0] + (self.p[1] - self.p[0]) / (self.s[1] - self.s[0]) * s
        if s >= self.length: return self.p[-1] + (self.p[-1] - self.p[-2]) / (self.s[-1] - self.s[-2]) * (s - self.length)
        i = int(np.searchsorted(self.s, s, side='right')) - 1; x = (s - self.s[i]) / (self.s[i + 1] - self.s[i])
        return self.p[i] * (1 - x) + self.p[i + 1] * x
    def tangent(self, s, h=4.0):
        t = self.at(s + h) - self.at(s - h); return t / np.linalg.norm(t)

SPINE = ('Waist', 'Spine1', 'Spine2', 'Neck1', 'Neck2', 'Head')
TAIL = ('Hips',) + tuple(f'Tail{i}' for i in range(1, 16))

def world(sk, path, s_head, belly, scale=1.0, pose_srt=None, twist=0.0):
    """Bone world matrices (already scaled; pass an identity placement to Actor.pose).
    belly: the direction the belly should face where it can (made perpendicular to the path at each bone);
    a function of the bone's position gives a different direction along the body (banking into a turn)."""
    srt = pose_srt or sk.bind_srt
    off = {}; a = 0.0
    for n in SPINE:
        a += srt[sk.index[n]][2][0] if n != 'Waist' else 0.0; off[n] = a
    head = off['Head']; a = 0.0
    for n in TAIL:
        a -= srt[sk.index[n]][2][0] if n != 'Hips' else 0.0; off[n] = a
    out = [None] * len(sk.names); belly = belly if callable(belly) else np.asarray(belly, float)
    for i, n in enumerate(sk.names):
        par = out[sk.parent[i]] if sk.parent[i] >= 0 else np.eye(4) * np.array([scale, scale, scale, 1.0])
        if n in off:
            s = s_head + (off[n] - head) * scale
            T = path.tangent(s); b = np.asarray(belly(path.at(s)), float) if callable(belly) else belly
            F = b - (b @ T) * T; F /= max(np.linalg.norm(F), 1e-6)
            if twist:
                c, sn = np.cos(twist * s), np.sin(twist * s); F = F * c + np.cross(T, F) * sn
            Y = np.cross(F, T); m = np.eye(4)
            if n in SPINE: m[:3, 0], m[:3, 1], m[:3, 2] = T, Y, F
            else: m[:3, 0], m[:3, 1], m[:3, 2] = -T, -Y, F
            m[:3, :3] *= scale; m[:3, 3] = path.at(s)
            out[i] = m
        else:
            out[i] = par @ oras_motion.local_matrix(*srt[i])
    return out
