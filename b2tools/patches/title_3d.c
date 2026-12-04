/* The 3D title (2026-12-03, notes/3D_SCENE_TITLE_RESEARCH.md sections 14-16): Black 2's own title engine
 * (src/ov162/title.c TitleG3D_*) stays as it is and draws our files (title.py TITLE3D_DOC). This is the one piece of
 * new code, Ruby only: Groudon's magma light pulses (scene_title.py: light 0's colour x (0.85 + 0.15 sin), three
 * times a 300-frame loop = every 200 title updates). It replaces TitleG3D_StepCurve (which jumps here) and sits in
 * the room of TitleG3D_SetFrame, which title.py turns into `bx lr`.
 * The sine is the parabola 4x(1-x) (within 0.06 of it: at most one 5-bit colour step off for a frame or two). */
typedef unsigned int u32;
typedef unsigned short u16;
typedef struct { void *manager; u16 scene; void *light; void *curve; void *camera; } TitleG3D;
#define FN(type, addr) ((type)((addr) | 1))
#define GFL_G3DCurveFrameStep    FN(u32 (*)(void *, int), 0x02015c78)
#define GFL_G3DCurveGetNowFrame  FN(int (*)(void *), 0x02015ccc)
#define GFL_G3DSysLightSet       FN(void (*)(u32, const void *), 0x02049100)   /* (id, {VecFx16 direction, GXRgb colour}) */

void Title3D_Step(TitleG3D *g) {
    u32 f, h;
    int d;
    GFL_G3DCurveFrameStep(g->curve, 0x1000);
    f = (u32)GFL_G3DCurveGetNowFrame(g->curve) >> 12;
    while (f >= 200) { f -= 200; __asm__ volatile(""); }     /* (kept a loop: no division routine in the overlay) */
    h = f >= 100 ? f - 100 : f;
    d = (int)((h * (100 - h) * 61) >> 7);              /* 0.15 * 31 * 256 * sin, 0..1191 */
    if (f >= 100) d = -d;
    d += 6746;                                          /* 0.85 * 31 * 256 */
    d = (d + 128) >> 8;                                 /* red, 22..31 */
    ((u16 *)g->light)[3] = (u16)(d | (((d * 27 + 32) >> 6) << 5) | (4 << 10));   /* (1.0, 0.42, 0.12) x glow */
    GFL_G3DSysLightSet(0, g->light);                    /* G3DLight = Light lights[4]: light 0 is its first 8 bytes */
}
