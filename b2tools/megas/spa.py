"""Black 2's particle files (SPA, Nintendo's SPL library; a/0/0/6 holds the battle effects'): read, change, write.
Vendored from SisterProjectB's b2tools/spa.py (the same author's sister project; its make_texture, vanilla() and command
line left out) for the Mega Evolution animation (megas_anim.py).

Layout from the decomp's lib/spl/include/spl/spl.h (SPLFileHeader, SPLResourceHeader, the animations, the
behaviours, SPLTextureResource). `parse(data)` gives a Spa: `.emitters` (dicts of named fields) and `.textures`;
`Spa.build()` writes the file back (every file of Black 2's a/0/0/6 comes out byte for byte: SisterProjectB's check).
"""
import struct

FX = 4096

class Bits:
    """A struct of little-endian words cut into named bit fields: [(word format, [(name, bits), ...]), ...]."""
    def __init__(self, words):
        self.words = words
        self.size = sum(struct.calcsize('<' + f) for f, _ in words)

    def unpack(self, data, off=0):
        out = {}
        for fmt, fields in self.words:
            v = struct.unpack_from('<' + fmt, data, off)[0]; off += struct.calcsize('<' + fmt)
            if len(fields) == 1 and fields[0][1] == 0: out[fields[0][0]] = v; continue
            v &= (1 << 8 * struct.calcsize('<' + fmt)) - 1
            for name, n in fields:
                out[name] = v & ((1 << n) - 1); v >>= n
        return out

    def pack(self, d):
        out = b''
        for fmt, fields in self.words:
            if len(fields) == 1 and fields[0][1] == 0: out += struct.pack('<' + fmt, d.get(fields[0][0], 0)); continue
            v, sh = 0, 0
            for name, n in fields:
                x = d.get(name, 0); assert 0 <= x < (1 << n), (name, x)
                v |= x << sh; sh += n
            out += struct.pack('<' + fmt.upper(), v)
        return out


def plain(*names_fmt):
    return [(f, [(n, 0)]) for n, f in names_fmt]


HEADER = Bits(
    [('I', [('emissionType', 4), ('drawType', 2), ('emissionAxis', 2), ('hasScaleAnim', 1), ('hasColorAnim', 1),
            ('hasAlphaAnim', 1), ('hasTextureAnim', 1), ('hasRotation', 1), ('randomInitAngle', 1),
            ('autoTerminate', 1), ('followEmitter', 1), ('hasChildResource', 1), ('polygonRotAxis', 2),
            ('polygonReferencePlane', 1), ('randomLoopOffset', 1), ('drawChildrenFirst', 1), ('hideParent', 1),
            ('relativeToBasePos', 1), ('hasGravity', 1), ('hasRandom', 1), ('hasMagnet', 1), ('hasSpin', 1),
            ('hasCollision', 1), ('hasConvergence', 1), ('fixedPolygonID', 1), ('childFixedPolygonID', 1)])]
    + plain(('baseX', 'i'), ('baseY', 'i'), ('baseZ', 'i'), ('emissionCount', 'i'), ('radius', 'i'), ('length', 'i'),
            ('axisX', 'h'), ('axisY', 'h'), ('axisZ', 'h'), ('color', 'H'), ('initVelPos', 'i'), ('initVelAxis', 'i'),
            ('baseScale', 'i'), ('aspect', 'h'), ('startDelay', 'H'), ('minRotation', 'h'), ('maxRotation', 'h'),
            ('initAngle', 'H'), ('reserved', 'H'), ('emitterLife', 'H'), ('particleLife', 'H'),
            ('scaleVariance', 'B'), ('lifeVariance', 'B'), ('velocityVariance', 'B'), ('unk43', 'B'),
            ('emissionInterval', 'B'), ('baseAlpha', 'B'), ('airResistance', 'B'), ('texture', 'B'))
    + [('I', [('loopTime', 8), ('dirStretch', 16), ('repeatS', 2), ('repeatT', 2), ('scaleAnimDir', 3),
              ('dirFromPosition', 1)]),
       ('I', [('flipS', 1), ('flipT', 1), ('pad50', 30)])]
    + plain(('polygonX', 'h'), ('polygonY', 'h'), ('userData', 'I')))
assert HEADER.size == 0x58

SCALE = Bits(plain(('start', 'h'), ('mid', 'h'), ('end', 'h'), ('in', 'B'), ('out', 'B'))
             + [('H', [('loop', 1), ('pad', 15)])] + plain(('pad2', 'H')))
COLOR = Bits(plain(('start', 'H'), ('end', 'H'), ('in', 'B'), ('peak', 'B'), ('out', 'B'), ('pad', 'B'))
             + [('H', [('randomStart', 1), ('loop', 1), ('interpolate', 1), ('pad1', 13)])] + plain(('pad2', 'H')))
ALPHA = Bits([('H', [('start', 5), ('mid', 5), ('end', 5), ('pad', 1)]),
              ('H', [('randomRange', 8), ('loop', 1), ('pad1', 7)])] + plain(('in', 'B'), ('out', 'B'), ('pad2', 'H')))
TEXANIM = Bits(plain(*[(f't{i}', 'B') for i in range(8)])
               + [('I', [('count', 8), ('step', 8), ('randomStart', 1), ('loop', 1), ('pad', 14)])])
CHILD = Bits([('H', [('hasBehaviors', 1), ('hasScaleAnim', 1), ('hasAlphaAnim', 1), ('rotationType', 2),
                     ('followEmitter', 1), ('useChildColor', 1), ('drawType', 2), ('polygonRotAxis', 2),
                     ('polygonReferencePlane', 1), ('pad', 4)])]
             + plain(('randomInitVelMag', 'h'), ('endScale', 'h'), ('lifeTime', 'H'), ('velocityRatio', 'B'),
                     ('scaleRatio', 'B'), ('color', 'H'), ('emissionCount', 'B'), ('emissionDelay', 'B'),
                     ('emissionInterval', 'B'), ('texture', 'B'))
             + [('I', [('repeatS', 2), ('repeatT', 2), ('flipS', 1), ('flipT', 1), ('dirFromPosition', 1),
                       ('pad1', 25)])])
GRAVITY = Bits(plain(('x', 'h'), ('y', 'h'), ('z', 'h'), ('pad', 'H')))
RANDOM = Bits(plain(('x', 'h'), ('y', 'h'), ('z', 'h'), ('interval', 'H')))
MAGNET = Bits(plain(('x', 'i'), ('y', 'i'), ('z', 'i'), ('force', 'h'), ('pad', 'H')))
SPIN = Bits(plain(('angle', 'H'), ('axis', 'H')))
COLLISION = Bits(plain(('y', 'i'), ('elasticity', 'h')) + [('H', [('type', 2), ('pad', 14)])])
CONVERGENCE = MAGNET
TEXPARAM = Bits([('I', [('format', 4), ('s', 4), ('t', 4), ('repeat', 2), ('flip', 2), ('palColor0', 1),
                        ('useShared', 1), ('sharedTexID', 8), ('pad', 6)])])

# (flag, key in the emitter dict, codec), in the file's order after the header
PARTS = [('hasScaleAnim', 'scaleAnim', SCALE), ('hasColorAnim', 'colorAnim', COLOR), ('hasAlphaAnim', 'alphaAnim', ALPHA),
         ('hasTextureAnim', 'textureAnim', TEXANIM), ('hasChildResource', 'child', CHILD),
         ('hasGravity', 'gravity', GRAVITY), ('hasRandom', 'random', RANDOM), ('hasMagnet', 'magnet', MAGNET),
         ('hasSpin', 'spin', SPIN), ('hasCollision', 'collision', COLLISION),
         ('hasConvergence', 'convergence', CONVERGENCE)]

FORMATS = {1: 'A3I5', 2: '4 colours', 3: '16 colours', 4: '256 colours', 5: '4x4', 6: 'A5I3', 7: 'direct'}


class Spa:
    def __init__(self): self.emitters, self.textures, self.version = [], [], b'12_1'

    def build(self):
        res = b''
        for e in self.emitters:
            h = dict(e)
            for flag, key, codec in PARTS: h[flag] = 1 if e.get(key) is not None else 0
            res += HEADER.pack(h)
            for flag, key, codec in PARTS:
                if e.get(key) is not None: res += codec.pack(e[key])
        tex = b''
        for t in self.textures:
            body = t['data'] + bytes(-len(t['data']) % 4)
            pal = t['palette']
            tex += struct.pack('<4sIIIIIII', b' TPS', struct.unpack('<I', TEXPARAM.pack(t))[0], len(t['data']),
                               0x20 + len(body), len(pal), t.get('unused0', 0), t.get('unused1', 0),
                               0x20 + len(body) + len(pal)) + body + pal
        return struct.pack('<4s4sHHIIII I', b' APS', self.version, len(self.emitters), len(self.textures), 0,
                           len(res), len(tex), 0x20 + len(res), 0) + res + tex


def parse(data):
    sig, ver, nres, ntex, r0, ressize, texsize, texoff, r1 = struct.unpack_from('<4s4sHHIIIII', data, 0)
    assert sig == b' APS', sig
    s = Spa(); s.version = ver
    off = 0x20
    for _ in range(nres):
        e = HEADER.unpack(data, off); off += HEADER.size
        for flag, key, codec in PARTS:
            if e.pop(flag):
                e[key] = codec.unpack(data, off); off += codec.size
            else:
                e[key] = None
        s.emitters.append(e)
    assert off == texoff, (off, texoff)
    for _ in range(ntex):
        tsig, param, tsize, paloff, palsize, u0, u1, total = struct.unpack_from('<4sIIIIIII', data, off)
        assert tsig == b' TPS'
        t = TEXPARAM.unpack(struct.pack('<I', param))
        t.update(data=data[off + 0x20:off + 0x20 + tsize], palette=data[off + paloff:off + paloff + palsize],
                 unused0=u0, unused1=u1)
        s.textures.append(t); off += total
    return s


def rgb(c): return tuple(((c >> s & 31) * 255 + 15) // 31 for s in (0, 5, 10))


def bgr555(r, g, b): return (r * 31 + 127) // 255 | (g * 31 + 127) // 255 << 5 | (b * 31 + 127) // 255 << 10


def texture_image(t):
    """A texture as a Pillow RGBA picture (formats 1-4, 6, 7; a 4x4 texture comes out grey)."""
    from PIL import Image
    w, h, f, d = 8 << t['s'], 8 << t['t'], t['format'], t['data']
    pal = [rgb(c) for c in struct.unpack(f'<{len(t["palette"]) // 2}H', t['palette'])] or [(255, 255, 255)]
    px = []
    for i in range(w * h):
        if f == 1: v = d[i]; px.append(pal[(v & 31) % len(pal)] + ((v >> 5) * 255 // 7,))
        elif f == 6: v = d[i]; px.append(pal[(v & 7) % len(pal)] + ((v >> 3) * 255 // 31,))
        elif f == 2: v = d[i // 4] >> 2 * (i % 4) & 3; px.append(pal[v % len(pal)] + (0 if v == 0 and t['palColor0'] else 255,))
        elif f == 3: v = d[i // 2] >> 4 * (i % 2) & 15; px.append(pal[v % len(pal)] + (0 if v == 0 and t['palColor0'] else 255,))
        elif f == 4: v = d[i]; px.append(pal[v % len(pal)] + (0 if v == 0 and t['palColor0'] else 255,))
        elif f == 7: v = struct.unpack_from('<H', d, 2 * i)[0]; px.append(rgb(v) + (255 * (v >> 15),))
        else: px.append((128, 128, 128, 255))
    im = Image.new('RGBA', (w, h)); im.putdata(px)
    return im



def describe(s):
    out = []
    for i, e in enumerate(s.emitters):
        parts = [k for f, k, c in PARTS if e[k] is not None]
        out.append(f'emitter {i}: emit type {e["emissionType"]} draw {e["drawType"]} tex {e["texture"]} '
                   f'count {e["emissionCount"] / FX:g} every {e["emissionInterval"]} for {e["emitterLife"]} f, '
                   f'life {e["particleLife"]} f, scale {e["baseScale"] / FX:g}, radius {e["radius"] / FX:g}, '
                   f'colour {rgb(e["color"])}, alpha {e["baseAlpha"]}, vel {e["initVelPos"] / FX:g}/{e["initVelAxis"] / FX:g}; '
                   + ' '.join(parts))
    for i, t in enumerate(s.textures):
        out.append(f'texture {i}: {8 << t["s"]}x{8 << t["t"]} {FORMATS.get(t["format"])} {len(t["data"])} B')
    return '\n'.join(out)


