"""Camera paths of the 3D scenes -> Black 2's camera-curve file (the title's file 453 of a/1/5/8, and every 3D demo's).

  python3 b2tools/demo3d_curve.py CAMERA.f32 OUT.bin [--loop-to N] [--fov-out OUT.fov]
  python3 b2tools/demo3d_curve.py --all G3D_DIR OUT_DIR       every camera__<anim>.f32 of a folder -> OUT_DIR/camera__<anim>.curve
  python3 b2tools/demo3d_curve.py --selfcheck                 the parser / writer against Black 2's own curves (read-only)
  python3 b2tools/demo3d_curve.py --dump CURVE.bin            print a curve file

Input: b2tools/rayquaza3d/export_ds.py's camera__<anim>.f32 = (frames, 7) f32: eye xyz, target xyz, vertical field of
view in degrees, in the shot's own coordinates (the same origin as the shot's models).

The format (notes/RESEARCH_TITLE.md "Camera-curve format", notes/3D_SCENE_TITLE_RESEARCH.md section 3.2):
  u32 frame count; u8 hasScale, u8 hasRotation, u8 hasTranslation, u8 0 (cameras: 00 01 01 00);
  then for every frame the tracks that are there, 3 x f32 each, in that order: here 24 bytes a frame, the rotation
  as Euler angles in DEGREES and the camera's position.
The game turns the angles into a matrix with MAT3_RotationEulerZYX (external/pokebw2/src/gfl/calctool.c: X first, then
Y, then Z, in NNS's row-vector products = Rz * Ry * Rx for column vectors) and turns forward (0, 0, -1) and up
(0, 1, 0) with it; the position is the eye. So for a camera without roll, looking along f (unit):
  x = asin(f.y)   y = atan2(-f.x, -f.z)   z = 0        since Ry * Rx * (0, 0, -1) = (-cos x sin y, sin x, -cos x cos y)
The exporter's cameras have no roll (its camera rows carry none and the scenes pass none).

Field of view: NOT in the file. The title engine's projection is fixed (title.c TitleG3D_Init: a frustum of 30 degrees
up and down = 60 degrees vertical, 4:3), which is what the three title loops were previewed with. The Sootopolis shots
use 40 to 60 degrees and two of them change it during the shot: --fov-out writes those values beside the curve for the
scene player (u32 frame count, then fx32 tan(fov / 2) a frame = the frustum's top / near), and the tool says so.

--loop-to N repeats the frames in a loop until there are N (the title's code relies on frames 7001, 7300 and 7780 of
its curve: a new title curve must keep at least 7781 frames, or those constants must be patched).

Checks on every write: the file parses back to the same numbers; the forward vector rebuilt from the WRITTEN angles (as
f32, with the game's matrix order) matches eye -> target on every frame (limit 0.01 degree), and the same through the
DS's own angle steps (FX_DEG_TO_IDX, then the 4096-entry sine table: 0.088 degree a step) is printed.
"""
import sys, os, struct, glob
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEMO3D_NARC = os.path.join(ROOT, 'external/pokebw2/extract/b2_us/files/a/1/5/8')     # Black 2's own files, read-only
TITLE_CURVE = 453
FORWARD, UP = np.array([0.0, 0.0, -1.0]), np.array([0.0, 1.0, 0.0])

def parse(data):
    """-> dict(frames, scale / rotation / translation: (frames, 3) float32 arrays or None). Raises on a bad size."""
    n, has_s, has_r, has_t, pad = struct.unpack_from('<IBBBB', data, 0)
    tracks = [k for k, has in (('scale', has_s), ('rotation', has_r), ('translation', has_t)) if has]
    if any(x not in (0, 1) for x in (has_s, has_r, has_t)) or pad or len(data) != 8 + n * 12 * len(tracks):
        raise ValueError(f'not a curve file: {n} frames, flags {has_s} {has_r} {has_t} {pad}, {len(data)} bytes')
    a = np.frombuffer(data, '<f4', n * 3 * len(tracks), 8).reshape(n, len(tracks), 3)
    out = dict(frames=n, scale=None, rotation=None, translation=None)
    for i, k in enumerate(tracks): out[k] = a[:, i].copy()
    return out

def build(curve):
    """The inverse of parse (same bytes for a parsed file)."""
    tracks = [curve[k] for k in ('scale', 'rotation', 'translation') if curve[k] is not None]
    n = curve['frames']
    head = struct.pack('<IBBBB', n, curve['scale'] is not None, curve['rotation'] is not None, curve['translation'] is not None, 0)
    return head + np.stack([np.asarray(t, '<f4').reshape(n, 3) for t in tracks], 1).astype('<f4').tobytes()

def euler_matrix(deg):
    """MAT3_RotationEulerZYX as a column-vector matrix: Rz * Ry * Rx (degrees in, (..., 3, 3) out)."""
    x, y, z = [np.radians(np.asarray(deg, float)[..., k]) for k in range(3)]
    cx, sx, cy, sy, cz, sz = np.cos(x), np.sin(x), np.cos(y), np.sin(y), np.cos(z), np.sin(z)
    o, l = np.zeros_like(x), np.ones_like(x)
    Rx = np.stack([l, o, o, o, cx, -sx, o, sx, cx], -1).reshape(*x.shape, 3, 3)
    Ry = np.stack([cy, o, sy, o, l, o, -sy, o, cy], -1).reshape(*x.shape, 3, 3)
    Rz = np.stack([cz, -sz, o, sz, cz, o, o, o, l], -1).reshape(*x.shape, 3, 3)
    return Rz @ Ry @ Rx

def ds_angles(deg):
    """The angle the DS really uses: degrees -> fx32 -> wrapped to 0-360 -> a 16-bit turn (FX_DEG_TO_IDX) -> the sine
    table's 4096 steps a turn. -> degrees."""
    fx = np.round(np.asarray(deg, float) * 4096) % (360 * 4096)
    idx = np.floor(fx * 65536 / (360 * 4096)).astype(np.int64) & 0xFFFF
    return (idx >> 4) * (360.0 / 4096)

def from_camera(cam):
    """(frames, 7) eye, target, fov -> (rotation degrees (frames, 3), position (frames, 3)) as float32."""
    cam = np.asarray(cam, float); eye, f = cam[:, :3], cam[:, 3:6] - cam[:, :3]
    f = f / np.linalg.norm(f, axis=1, keepdims=True)
    rot = np.stack([np.degrees(np.arcsin(np.clip(f[:, 1], -1, 1))), np.degrees(np.arctan2(-f[:, 0], -f[:, 2])), np.zeros(len(f))], 1)
    return rot.astype('<f4'), eye.astype('<f4')

def angle_between(a, b):
    return np.degrees(np.arccos(np.clip(np.sum(a * b, -1) / (np.linalg.norm(a, axis=-1) * np.linalg.norm(b, axis=-1)), -1, 1)))

def convert(cam_path, out_path, loop_to=None, fov_out=None, quiet=False):
    cam = np.fromfile(cam_path, '<f4').reshape(-1, 7)
    rot, pos = from_camera(cam)
    want = cam[:, 3:6].astype(float) - cam[:, :3]
    fov = cam[:, 6].astype(float)
    if loop_to and loop_to > len(cam):
        reps = -(-loop_to // len(cam)); rot, pos = np.tile(rot, (reps, 1))[:loop_to], np.tile(pos, (reps, 1))[:loop_to]
    data = build(dict(frames=len(rot), scale=None, rotation=rot, translation=pos))
    back = parse(data)
    assert build(back) == data and np.array_equal(back['rotation'], rot) and np.array_equal(back['translation'], pos), 'the file does not read back'
    n = len(cam)
    fwd = euler_matrix(back['rotation'][:n]) @ FORWARD; up = euler_matrix(back['rotation'][:n]) @ UP
    err = float(angle_between(fwd, want).max())
    err_ds = float(angle_between(euler_matrix(ds_angles(back['rotation'][:n])) @ FORWARD, want).max())
    pos_err = float(np.abs(back['translation'][:n].astype(float) - cam[:, :3]).max())
    assert err < 0.01, f'{cam_path}: forward vector off by {err:.4f} degrees'
    assert up[:, 1].min() > 0, 'the camera is upside down'
    assert pos_err < 1e-4
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    open(out_path, 'wb').write(data)
    note = ''
    if fov.min() != 60.0 or fov.max() != 60.0:
        note = f'  FOV {fov.min():g}-{fov.max():g} deg is not the title engine\'s fixed 60' + (': written to ' + os.path.basename(fov_out) if fov_out else ' (not stored: use --fov-out)')
    if fov_out:
        open(fov_out, 'wb').write(struct.pack('<I', n) + np.round(np.tan(np.radians(fov) / 2) * 4096).astype('<i4').tobytes())
    if not quiet:
        print(f'{os.path.basename(out_path):28s} {len(data):7d} B  frames {len(rot):5d}' + (f' ({n} looped)' if len(rot) != n else '')
              + f'  forward error {err:.5f} deg (through the DS\'s angle steps {err_ds:.3f} deg)  eye-target distance {np.linalg.norm(want, axis=1).min():.0f}-{np.linalg.norm(want, axis=1).max():.0f}'
              + note)
    return dict(bytes=len(data), frames=len(rot), err=err, err_ds=err_ds, fov=(float(fov.min()), float(fov.max())))

def selfcheck():
    """Black 2's own curves: the title's (453) must parse and re-write to identical bytes, with the documented
    header; so must every other file of the archive that has a curve's size. Read-only."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import b2files
    entries = b2files.narc_entries(DEMO3D_NARC); ok = True; n = 0
    t = entries[TITLE_CURVE]; c = parse(t)
    same = build(c) == t
    print(f'file {TITLE_CURVE}: {len(t)} bytes, {c["frames"]} frames, flags {t[4:8].hex(" ")}, frame 0 rotation {c["rotation"][0].astype(float).round(2).tolist()} '
          f'position {c["translation"][0].astype(float).round(2).tolist()}: re-written {"identical" if same else "DIFFERENT"}')
    ok &= same and c['frames'] == 7781 and t[4:8] == bytes([0, 1, 1, 0]) and len(t) == 8 + 7781 * 24
    fwd = euler_matrix(c['rotation']) @ FORWARD
    print(f'  its forward vector on frame 0: {fwd[0].round(3).tolist()} from the eye at {c["translation"][0].astype(float).round(1).tolist()}')
    for i, e in enumerate(entries):
        if e[:4] in (b'BMD0', b'BCA0', b'BTA0', b'BMA0', b'BVA0', b'BTP0', b'BTX0') or len(e) < 8: continue
        try: c = parse(e)
        except ValueError: continue
        n += 1
        if build(c) != e: print(f'file {i}: re-written bytes differ'); ok = False
    print(f'{n} curve files in a/1/5/8 parse and re-write to identical bytes' if ok else 'FAILED')
    return 0 if ok else 1

def main(a):
    if not a: print(__doc__); return 2
    if a[0] == '--selfcheck': return selfcheck()
    if a[0] == '--dump':
        c = parse(open(a[1], 'rb').read()); print(c['frames'], 'frames')
        for k in ('scale', 'rotation', 'translation'):
            if c[k] is not None: print(k, 'min', c[k].min(0).astype(float).round(3).tolist(), 'max', c[k].max(0).astype(float).round(3).tolist(), 'first', c[k][0].astype(float).round(3).tolist())
        return 0
    if a[0] == '--all':
        for f in sorted(glob.glob(os.path.join(a[1], 'camera__*.f32'))):
            base = os.path.join(a[2], os.path.basename(f)[:-4])
            cam = np.fromfile(f, '<f4').reshape(-1, 7)
            convert(f, base + '.curve', fov_out=base + '.fov' if (cam[:, 6] != 60.0).any() else None)
        return 0
    loop_to = int(a[a.index('--loop-to') + 1]) if '--loop-to' in a else None
    fov_out = a[a.index('--fov-out') + 1] if '--fov-out' in a else None
    convert(a[0], a[1], loop_to, fov_out)
    return 0

if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
