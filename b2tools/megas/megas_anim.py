"""Mega Evolution's animation (the shared module, b2tools/megas/): Ultra Moon's, as SisterProjectB made it for Black 2's own
move-effect system (SisterProjectB b2tools/patches/moveanim.py mega_spa / mega_end_spa, zanim.py's texture and emitter
helpers, src/battle_anims/mega_evolution.s / mega_end.s; as after its commits 17f6fb2, the form change at once with
no mosaic and MEGA_END breaking the ball of light, and 2ccc3ac, the foe's side at 1.5 times). Mega Evolution only.

What a build adds (the adapter's apply: build() from the archives' file counts):
  a/0/0/6  two particle files (SPA, spa.py) appended: PTC_MEGA, PTC_MEGA_END, their textures redrawn from Ultra
           Moon's own effect textures (a/0/8/7 resources RESOURCES, read with um_read.py from the user's dump or a
           git-ignored cache; nothing of Ultra Moon's goes in git): grey shapes, coloured by each emitter
  a/0/6/6  two effect scripts appended: EFFECT_MEGA (0x231 + the count before), EFFECT_MEGA_END (the next), written
           here in the effect VM's encoding (the decomp's include/asm/btlv_effvm.inc macros: a u16 command, then u32
           arguments; the header is the variant count and 14 words of the variant's offset)
megas.c plays EFFECT_MEGA after "X's [stone] is reacting to the Key Stone!" and EFFECT_MEGA_END after the form
change (megas_config.h MEGA_EFFECT, MEGA_END_EFFECT), and Megas_StartFormChange makes a change into a Mega at once
(Black 2's "immediate" way, no mosaic): the sprite is white in the ball of light then.

The textures need Pillow. check(): each particle file no bigger than Black 2's biggest a/0/0/6 file, at most 24
emitters, read back byte for byte."""
import struct

import spa

RESOURCES = (1535, 1539, 1540, 1541, 1542, 1543, 1544)       # Ultra Moon a/0/8/7: the em000 set (sequences 1168-1215)
EFFECT_FIRST = 0x231                                          # the game's first effect number (btlv_effvm.c)
ARC_PARTICLES, ARC_EFFECT_SCRIPTS = 6, 66
FX = 4096


# ---- textures (SisterProjectB zanim.py) ----------------------------------------------------------------------------------
def grey(im):
    """An RGBA or L picture as its shape: brightness times alpha."""
    from PIL import ImageChops
    if im.mode == 'L': return im
    im = im.convert('RGBA')
    return ImageChops.multiply(im.convert('L'), im.getchannel('A'))


def frames(strip, n, size, pick=None):
    """The frames of a flip-book laid out left to right (then top to bottom), each resized to `size`."""
    from PIL import Image
    fw = strip.width // n if strip.width >= strip.height * 2 or n <= 4 and strip.width > strip.height else None
    out = []
    if fw is None:                                   # a 2x2 sheet
        fw, fh = strip.width // 2, strip.height // 2
        boxes = [(x * fw, y * fh, x * fw + fw, y * fh + fh) for y in range(2) for x in range(2)]
    else:
        boxes = [(i * fw, 0, i * fw + fw, strip.height) for i in range(n)]
    for k, b in enumerate(boxes):
        if pick is None or k in pick: out.append(strip.crop(b).resize(size, Image.LANCZOS))
    return out


def tex(im, size=None, mirror=False):
    """A DS particle texture from a grey shape: A5I3 with a white palette, as Black 2's own (the alpha is the shape,
    the emitter gives the colour). mirror: the texture repeats mirrored, so a quarter of a ring draws a whole one."""
    from PIL import Image
    im = grey(im)
    if size: im = im.resize(size, Image.LANCZOS)
    w, h = im.size
    s, t = (w // 8).bit_length() - 1, (h // 8).bit_length() - 1
    assert 8 << s == w and 8 << t == h, (w, h)
    data = bytes(7 | (v * 31 + 127) // 255 << 3 for v in im.tobytes())
    return dict(format=6, s=s, t=t, repeat=3 if mirror else 0, flip=3 if mirror else 0, palColor0=1, useShared=0,
                sharedTexID=0, pad=0, data=data, palette=struct.pack('<8H', *[0x7fff] * 8))


class UltraMoon:
    """um(rid, emitter): the grey texture (mode L) of one emitter of an Ultra Moon particle file. fetch(rid) -> the
    resource's bytes (um_read.fetch with the adapter's caches and dump)."""
    def __init__(self, fetch):
        self.fetch, self.files = fetch, {}

    def __call__(self, rid, emitter):
        import um_read
        if rid not in self.files: self.files[rid] = um_read.spbd(self.fetch(rid))
        name, textures = self.files[rid]
        for i, w, h, fmt, im in textures:
            if i == emitter and im is not None: return im
        raise SystemExit(f'Ultra Moon effect {rid}: no texture at emitter {emitter}')


# ---- emitters (SisterProjectB zanim.py) ----------------------------------------------------------------------------------
def rgb(r, g, b): return spa.bgr555(r, g, b)


def fx(v): return int(round(v * FX))


def emitter(**kw):
    """An emitter with Black 2's usual settings; lengths, speeds and scales in the scene's units, times in frames."""
    e = dict(emissionType=0, drawType=0, emissionAxis=1, autoTerminate=1, drawChildrenFirst=1, emissionCount=FX,
             axisY=FX, color=0x7fff, baseScale=FX, aspect=FX, emitterLife=1, particleLife=30, emissionInterval=1,
             baseAlpha=31, airResistance=128, loopTime=1)
    for flag, key, codec in spa.PARTS: e[key] = None
    e.update(kw)
    return e


def scale_anim(start, mid, end, i=64, o=192, loop=0):
    return dict(start=fx(start), mid=fx(mid), end=fx(end), **{'in': i, 'out': o}, loop=loop)


def alpha_anim(start, mid, end, i=40, o=180, rand=0):
    return dict(start=start, mid=mid, end=end, randomRange=rand, **{'in': i, 'out': o})


def color_anim(start, end, i=0, peak=128, o=255, random=0):
    return dict(start=rgb(*start), end=rgb(*end), **{'in': i, 'peak': peak, 'out': o}, randomStart=random, interpolate=1)


def tex_anim(ids, loop=0, random=0, step=None):
    d = {f't{i}': (ids[i] if i < len(ids) else 0) for i in range(8)}
    d.update(count=len(ids), step=step or 256 // len(ids), randomStart=random, loop=loop)
    return d


POINT, SPHERE_SURFACE, CIRCLE_BORDER, SPHERE, CIRCLE, CYLINDER = 0, 1, 2, 4, 5, 7
BILLBOARD, DIR_BILLBOARD = 0, 1
WHITE = (255, 255, 255)
RAINBOW = [(255, 130, 220), (130, 230, 255), (255, 240, 130)]


# ---- the particle files (SisterProjectB moveanim.py) ---------------------------------------------------------------------
def mega_spa(um):
    """Mega Evolution, after Ultra Moon's sequences 1168-1215 (em000, 204 frames): a glimmer on the Pokemon (c00),
    sparks rising (c01 cam_fire01), energy streaming in and a ring rolling round it (c02 at_enagy01, at_ringroll01),
    a ball of light closing round it with a starburst (c03 at_ball_appea01), the ball breaking (c04 at_ballbreak01),
    a shine of sparkles and streaks, the mark's aura (c06). Ultra Moon's rainbow models: emitters in its colours.
    Emitters: 0 the glimmer, 1 sparks rising, 2 energy streaming in, 3 flames rising, 4 the ring, 5 the ball,
    6 the starburst, 7 the break, 8 sparkles, 9 streaks, 10 the aura."""
    s = spa.Spa()
    s.textures = [tex(um(1535, 0), (32, 32), mirror=True)]                                       # 0 a glow
    s.textures.append(tex(um(1539, 1), (32, 32)))                                               # 1 sparks
    s.textures += [tex(f) for f in frames(um(1540, 1), 4, (32, 32))]                            # 2-5 spikes
    s.textures.append(tex(um(1540, 3), (32, 64)))                                               # 6 a flame
    s.textures += [tex(f) for f in frames(um(1541, 0), 8, (32, 32), pick=(1, 3, 5, 7))]         # 7-10 a ring
    s.textures.append(tex(um(1542, 2), (64, 64), mirror=True))                                  # 11 the ball
    s.textures.append(tex(um(1542, 3), (64, 64)))                                               # 12 a starburst
    s.textures.append(tex(um(1543, 1), (64, 64), mirror=True))                                  # 13 the break
    s.textures.append(tex(frames(um(1544, 0), 4, (32, 32))[0]))                                 # 14 sparkles
    s.textures.append(tex(um(1544, 2), (64, 32)))                                               # 15 streaks
    pink, cyan, yel = RAINBOW
    s.emitters = [
        emitter(texture=0, repeatS=1, repeatT=1, particleLife=24, baseScale=fx(2.2), color=rgb(*WHITE),
                scaleAnim=scale_anim(0.3, 1.0, 0.6, 60, 200), alphaAnim=alpha_anim(0, 31, 0, 40, 180)),
        emitter(emissionType=CYLINDER, texture=1, radius=fx(1.6), length=fx(0.4), emissionInterval=2,
                emitterLife=110, particleLife=24, initVelAxis=fx(0.12), baseScale=fx(0.8), scaleVariance=60,
                color=rgb(*cyan), colorAnim=color_anim(pink, cyan, random=1), alphaAnim=alpha_anim(0, 31, 0, 40, 180)),
        emitter(emissionType=SPHERE_SURFACE, drawType=DIR_BILLBOARD, texture=2, radius=fx(3.0), emissionInterval=2,
                emissionCount=fx(2), emitterLife=60, particleLife=18, initVelPos=fx(-0.16), baseScale=fx(0.9),
                aspect=fx(0.6), color=rgb(*yel), colorAnim=color_anim(yel, pink, random=1),
                textureAnim=tex_anim([2, 3, 4, 5]), alphaAnim=alpha_anim(0, 31, 0, 40, 170)),
        emitter(emissionType=CIRCLE, texture=6, radius=fx(1.2), emissionInterval=2, emitterLife=70, particleLife=18,
                initVelAxis=fx(0.12), baseScale=fx(1.2), color=rgb(*cyan), colorAnim=color_anim(cyan, pink),
                alphaAnim=alpha_anim(0, 26, 0, 40, 170)),
        emitter(texture=7, particleLife=60, baseScale=fx(3.0), color=rgb(*pink), hasRotation=1, minRotation=800,
                maxRotation=800, textureAnim=tex_anim([7, 8, 9, 10], loop=1), colorAnim=color_anim(pink, cyan),
                alphaAnim=alpha_anim(0, 28, 0, 40, 200)),
        emitter(texture=11, repeatS=1, repeatT=1, particleLife=56, baseScale=fx(3.2), color=rgb(*WHITE),
                scaleAnim=scale_anim(0.2, 1.0, 1.05, 110, 200), colorAnim=color_anim(pink, WHITE),
                alphaAnim=alpha_anim(0, 31, 31, 60, 250)),
        emitter(texture=12, particleLife=56, baseScale=fx(3.6), color=rgb(*yel), hasRotation=1, minRotation=300,
                maxRotation=300, scaleAnim=scale_anim(0.3, 1.0, 1.1, 100, 200), alphaAnim=alpha_anim(0, 24, 0, 80, 220)),
        emitter(texture=13, repeatS=1, repeatT=1, particleLife=22, baseScale=fx(4.0), color=rgb(*WHITE),
                scaleAnim=scale_anim(0.7, 1.1, 1.6, 40, 200), colorAnim=color_anim(WHITE, cyan),
                alphaAnim=alpha_anim(31, 31, 0, 1, 140)),
        emitter(emissionType=SPHERE_SURFACE, texture=14, radius=fx(0.6), emissionCount=fx(18), particleLife=26,
                lifeVariance=60, initVelPos=fx(0.24), velocityVariance=100, baseScale=fx(0.6), airResistance=116,
                color=rgb(*yel), colorAnim=color_anim(WHITE, pink, random=1), alphaAnim=alpha_anim(31, 31, 0, 1, 160)),
        emitter(emissionType=SPHERE_SURFACE, drawType=DIR_BILLBOARD, texture=15, radius=fx(0.5), emissionCount=fx(10),
                particleLife=16, initVelPos=fx(0.36), baseScale=fx(1.2), aspect=fx(0.4), color=rgb(*cyan),
                alphaAnim=alpha_anim(31, 31, 0, 1, 140)),
        emitter(texture=0, repeatS=1, repeatT=1, particleLife=50, baseScale=fx(4.0), color=rgb(*cyan),
                colorAnim=color_anim(pink, cyan), alphaAnim=alpha_anim(0, 18, 0, 40, 200)),
    ]
    return s


def mega_end_spa(um, m=None):
    """The end of Mega Evolution (MEGA_END, after the form change): mega_spa's ball, held whole for a moment, and its
    emitters 7-10 (the break, sparkles, streaks, the aura). Emitters: 0 the ball, 1 the break, 2 sparkles, 3 streaks,
    4 the aura."""
    m = m or mega_spa(um)
    s = spa.Spa()
    s.textures = [m.textures[i] for i in (0, 11, 13, 14, 15)]
    remap = {0: 0, 11: 1, 13: 2, 14: 3, 15: 4}
    ball = dict(m.emitters[5], particleLife=10, baseScale=fx(3.36), scaleAnim=None, colorAnim=None,   # as it closed
                alphaAnim=alpha_anim(31, 31, 0, 1, 100))
    s.emitters = [dict(e, texture=remap[e['texture']]) for e in [ball] + m.emitters[7:11]]
    return s


# ---- the effect scripts (SisterProjectB src/battle_anims/mega_evolution.s, mega_end.s) ----------------------------------
# btlv_effvm.inc's command numbers (EffvmCommand id) and argument counts
CMD = {'CameraShake': (3, 6), 'ParticleLoad': (6, 1), 'EmitterAdd': (7, 11), 'ParticleDelete': (11, 1),
       'MultiCellSpritePaletteFade': (27, 5), 'PaletteFade': (42, 5), 'PlaySE': (52, 9), 'Wait': (56, 1),
       'WaitFrames': (57, 1), 'SetYield': (58, 1), 'End': (77, 0)}
EFFECT_VM_ATTACKER, EFFECT_VM_EMIT_ATTACKER, EFFECT_VM_WAIT_ALL = 14, 9, 0
SEQ_SE_SDEMO_03, SEQ_SE_SHINKA_W060C, SEQ_SE_W229_KIIN = 0x7b7, 0x636, 0x718
# Radius and size 1.5 times on the foe's side, where the far side's perspective made them small (SisterProjectB 2ccc3ac).
# Black 2 applies these two scales only when the Pokemon's position is odd (the foe's: the effect VM's emitter
# set-up), so the player's side is unchanged.
FOE_SCALE = 0x1800


def script(cmds):
    """One effect script file with one variant: [(command name, args...)] -> bytes (ScriptHeader 1, ScriptVariant,
    the code, .balign 4)."""
    code = b''
    for name, *args in cmds:
        n, count = CMD[name]
        assert len(args) == count, (name, args)
        code += struct.pack('<H', n) + b''.join(struct.pack('<i' if a < 0 else '<I', a) for a in args)
    head = struct.pack('<I', 1) + struct.pack('<14I', *[4 + 14 * 4] * 14)
    out = head + code
    return out + bytes(-len(out) % 4)


def _on(ptc, e, dy=0x2000):
    return ('EmitterAdd', ptc, e, EFFECT_VM_EMIT_ATTACKER, 8, dy, 0, 0, FOE_SCALE, 0x1000, FOE_SCALE, 0x1000)


def mega_script(ptc):
    """A glimmer, sparks and energy streaming in, a ring rolling round the Pokemon, a ball of light closing round it
    with the sprite turning white; the dark backdrop stays for MEGA_END."""
    return script([
        ('SetYield', 0),
        ('PlaySE', SEQ_SE_SDEMO_03, 1, EFFECT_VM_ATTACKER, 0, 0, 127, 0, 0, 0),
        ('PlaySE', SEQ_SE_SHINKA_W060C, 2, EFFECT_VM_ATTACKER, 40, 0, 127, 0, 0, 0),
        ('PlaySE', SEQ_SE_W229_KIIN, 1, EFFECT_VM_ATTACKER, 100, 0, 127, 0, 0, 0),
        ('SetYield', 1),
        ('PaletteFade', 4, 0, 10, 1, 0),
        ('ParticleLoad', ptc),
        _on(ptc, 0),
        ('WaitFrames', 12),
        _on(ptc, 1, 0), _on(ptc, 2), _on(ptc, 3, 0x800),       # sparks rising, energy streaming in, flames
        ('WaitFrames', 14),
        _on(ptc, 4),                                           # the ring
        ('WaitFrames', 24),
        _on(ptc, 5), _on(ptc, 6),                              # the ball of light closes round the Pokemon
        ('MultiCellSpritePaletteFade', EFFECT_VM_ATTACKER, 0, 16, 3, 0x7fff),
        ('WaitFrames', 54),
        ('Wait', EFFECT_VM_WAIT_ALL),
        ('ParticleDelete', ptc),
        ('End',)])


def mega_end_script(ptc):
    """After the form change (made at once while the sprite is white): the ball of light breaks in a shine and the
    Mega shows as the white fades."""
    return script([
        ('SetYield', 1),
        ('ParticleLoad', ptc),
        ('MultiCellSpritePaletteFade', EFFECT_VM_ATTACKER, 16, 0, 2, 0x7fff),
        _on(ptc, 0),
        ('CameraShake', 0, 0x333, 0, 1, 1, 6),
        _on(ptc, 1), _on(ptc, 2), _on(ptc, 3), _on(ptc, 4),
        ('WaitFrames', 40),
        ('PaletteFade', 4, 10, 0, 1, 0),
        ('Wait', EFFECT_VM_WAIT_ALL),
        ('ParticleDelete', ptc),
        ('End',)])


def build(fetch, n_particles, n_effects):
    """Everything the animation adds, from a/0/0/6's and a/0/6/6's file counts before it: {'ptc': (PTC_MEGA,
    PTC_MEGA_END), 'effects': (EFFECT_MEGA, EFFECT_MEGA_END), 'particles': [2 files], 'scripts': [2 files]}."""
    um = UltraMoon(fetch)
    m = mega_spa(um)
    particles = [m.build(), mega_end_spa(um, m).build()]
    for d in particles: assert spa.parse(d).build() == d
    ptc = (n_particles, n_particles + 1)
    return dict(ptc=ptc, effects=(EFFECT_FIRST + n_effects, EFFECT_FIRST + n_effects + 1), particles=particles,
                scripts=[mega_script(ptc[0]), mega_end_script(ptc[1])])


def check(built, vanilla_particles):
    """-> (lines, problems): each particle file against Black 2's a/0/0/6 (its biggest file, 24 emitters)."""
    biggest = max(len(d) for d in vanilla_particles)
    lines, bad = [], []
    for name, d in zip(('mega', 'mega_end'), built['particles']):
        s = spa.parse(d)
        lines.append(f'{name}.spa: {len(d)} B (Black 2\'s biggest a/0/0/6 file: {biggest}), {len(s.emitters)} emitters, '
                     f'{len(s.textures)} textures')
        if len(d) > biggest or len(s.emitters) > 24 or s.build() != d: bad.append(name)
    lines.append(f'scripts: {[len(x) for x in built["scripts"]]} B; particle files {built["ptc"]}, effects '
                 f'{tuple(hex(e) for e in built["effects"])}')
    return lines, bad
