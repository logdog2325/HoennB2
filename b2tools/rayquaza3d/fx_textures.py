"""Effect textures for the preview, made here at DS sizes and colour counts (16 colours, colour 0 transparent
where there is alpha).  fx_textures.py <out_dir>
  fx_cloud.png  128x64  storm cloud layer, tiles both ways (scrolled like an NSBTA texture animation)
  fx_rain.png   64x64   rain streaks, alpha-tested
  fx_streak.png 64x64   speed lines for the 'charges' shot
  fx_ring.png   64x64   the roar ring, alpha-tested
  fx_glow.png   64x64   the hole of light in the clouds (4-bit alpha steps, DS A3I5-like)
  fx_spray.png  32x32   water spray billboard; fx_dust.png 32x32 dust puff; fx_water.png 64x16 water blast
  fx_rock.png   16x16   a rock chunk; fx_foam.png 64x32 foam where a body meets the water
  fx_cloudfg.png 128x64 cloud wisps with holes, for the 2D layer in front of the 3D picture
"""
import sys, os
import numpy as np
from PIL import Image
rng = np.random.default_rng(384)
def noise(w, h, cells):
    g = rng.random((cells[1], cells[0])); ys = np.arange(h) * cells[1] / h; xs = np.arange(w) * cells[0] / w
    y0 = ys.astype(int); x0 = xs.astype(int); fy = (ys - y0)[:, None]; fx = (xs - x0)[None, :]
    fy = fy * fy * (3 - 2 * fy); fx = fx * fx * (3 - 2 * fx)
    y1 = (y0 + 1) % cells[1]; x1 = (x0 + 1) % cells[0]
    return (g[y0][:, x0] * (1 - fy) * (1 - fx) + g[y0][:, x1] * (1 - fy) * fx + g[y1][:, x0] * fy * (1 - fx) + g[y1][:, x1] * fy * fx)
def levels(a, n): return np.floor(np.clip(a, 0, 0.9999) * n) / (n - 1)
def save(path, rgb, alpha=None):
    rgb = (np.clip(rgb, 0, 1) * 31).round() / 31
    a = np.ones(rgb.shape[:2]) if alpha is None else alpha
    Image.fromarray((np.dstack([rgb, a]) * 255).round().astype(np.uint8), 'RGBA').save(path)
if __name__ == '__main__':
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    c = 0.6 * noise(128, 64, (4, 2)) + 0.28 * noise(128, 64, (8, 4)) + 0.12 * noise(128, 64, (16, 8))
    c = levels((c - 0.2) * 1.6, 12)[..., None] * np.array([0.62, 0.64, 0.70]) + 0.30
    save(out + '/fx_cloud.png', c)
    a = np.zeros((64, 64))
    for _ in range(14):
        x, y, ln = rng.integers(0, 64), rng.integers(0, 64), rng.integers(5, 10)
        for k in range(ln): a[(y + k) % 64, (x - k // 3) % 64] = 1
    save(out + '/fx_rain.png', np.full((64, 64, 3), [0.82, 0.86, 1.0]), a)
    s = np.zeros((64, 64, 3)) + np.array([0.25, 0.5, 1.0]); yy = np.arange(64)[:, None] + np.zeros((1, 64))
    band = levels(noise(64, 64, (1, 16)), 4)
    s = s + band[..., None] * np.array([0.75, 0.5, 0.0])
    save(out + '/fx_streak.png', s)
    y, x = np.mgrid[0:64, 0:64]; r = np.hypot(x - 31.5, y - 31.5)
    save(out + '/fx_ring.png', np.full((64, 64, 3), [1.0, 0.95, 0.35]), ((r > 27.5) & (r < 31)).astype(float))
    save(out + '/fx_glow.png', np.full((64, 64, 3), [0.95, 1.0, 0.95]), levels(1.25 - r / 30, 8) * (r < 31.5))
    # spray: a cluster of droplets; dust: a puff with rock chips; water: the blast's streaks (scrolled along u)
    a = np.zeros((32, 32)); col = np.zeros((32, 32, 3)) + np.array([0.85, 0.93, 1.0])
    for _ in range(22):
        cx, cy, rr = rng.integers(3, 29), rng.integers(3, 29), rng.choice([1.2, 1.8, 2.6])
        if np.hypot(cx - 16, cy - 16) > 14: continue
        yy, xx = np.mgrid[0:32, 0:32]; a[np.hypot(xx - cx, yy - cy) < rr] = 1
    save(out + '/fx_spray.png', col, a)
    yy, xx = np.mgrid[0:32, 0:32]; r = np.hypot(xx - 15.5, yy - 15.5) + 5 * noise(32, 32, (4, 4))
    # a soft puff: three lobes, a ragged rim that thins out in a checker pattern (no blending needed)
    d = np.minimum(np.minimum(np.hypot(xx - 12, yy - 17) - 8, np.hypot(xx - 20, yy - 14) - 9), np.hypot(xx - 17, yy - 21) - 7) + 4 * (noise(32, 32, (6, 6)) - 0.5)
    a = ((d < -2) | ((d < 1.5) & ((xx + yy) % 2 == 0))).astype(float)
    puff = levels(0.55 - d / 14 - (yy - 16) / 60.0, 4)[..., None] * np.array([0.22, 0.20, 0.16]) + np.array([0.70, 0.62, 0.50])
    save(out + '/fx_dust.png', puff, a)
    w = levels(0.6 * noise(64, 16, (8, 4)) + 0.4 * noise(64, 16, (16, 2)), 4)
    edge = 1 - np.abs(np.arange(16) - 7.5)[:, None] / 8.0
    save(out + '/fx_water.png', w[..., None] * np.array([0.6, 0.45, 0.1]) + np.array([0.4, 0.6, 0.95]), ((edge + 0.35 * w) > 0.4).astype(float))
    yy, xx = np.mgrid[0:16, 0:16]                              # rock chunk: an angular shard, lit from the top left
    a = ((xx + yy > 7) & (xx - yy < 6) & (yy - xx < 7) & (xx + 0.6 * yy < 19) & (yy < 14)).astype(float)
    rock = np.where(((xx - yy) < -1)[..., None], np.array([0.30, 0.24, 0.20]), np.array([0.52, 0.44, 0.36])) + 0 * a[..., None]
    rock[(xx + yy < 10) & (a > 0)] = [0.68, 0.60, 0.50]
    save(out + '/fx_rock.png', rock, a)
    yy, xx = np.mgrid[0:32, 0:64]                              # foam: a broken ellipse ring
    r = np.hypot((xx - 31.5) / 31.0, (yy - 15.5) / 15.0) + 0.16 * (noise(64, 32, (16, 8)) - 0.5)
    a = ((r > 0.62) & (r < 0.93) & (noise(64, 32, (16, 8)) > 0.3)).astype(float)
    save(out + '/fx_foam.png', np.full((32, 64, 3), [0.9, 0.96, 1.0]), a)
    c = 0.55 * noise(128, 64, (4, 2)) + 0.30 * noise(128, 64, (8, 4)) + 0.15 * noise(128, 64, (16, 8))
    yy, xx = np.mgrid[0:64, 0:128]
    a = ((c > 0.52) | ((c > 0.47) & ((xx + yy) % 2 == 0))).astype(float)
    save(out + '/fx_cloudfg.png', levels((c - 0.4) * 2.2, 6)[..., None] * np.array([0.5, 0.5, 0.52]) + 0.45, a)
    # light shaft: soft edges from the texture's own alpha (A5I3 on a DS: 8 colours, 32 alpha steps), fading out at the foot
    yy, xx = np.mgrid[0:64, 0:32]; al = np.clip(1 - np.abs(xx - 15.5) / 15.5, 0, 1) ** 1.4 * np.clip((63 - yy) / 5.0, 0, 1)
    save(out + '/fx_shaft.png', np.full((64, 32, 3), [0.92, 1.0, 0.95]), np.floor(al * 31 + 0.5) / 31)
    yy, xx = np.mgrid[0:8, 0:8]; r = np.hypot(xx - 3.5, yy - 3.5)
    save(out + '/fx_mote.png', np.full((8, 8, 3), [1.0, 1.0, 0.85]), (r < 2.2).astype(float))
    # title backdrops (64x64, 16 colours, tile both ways) and their particles
    yy, xx = np.mgrid[0:64, 0:64]; g = 1 - yy / 63.0
    rays = levels(0.5 + 0.5 * np.sin((xx + 0.35 * yy) * 2 * np.pi / 32.0) * noise(64, 64, (4, 1)), 4)
    sea = levels(0.15 + 0.55 * g + 0.25 * rays * g, 12)[..., None] * np.array([0.25, 0.55, 1.0]) + np.array([0.0, 0.03, 0.22])
    save(out + '/title_sapphire.png', sea)
    mag = levels(0.6 * noise(64, 64, (4, 4)) + 0.4 * noise(64, 64, (8, 8)), 8)
    save(out + '/title_ruby.png', mag[..., None] ** 2.0 * np.array([0.62, 0.20, 0.04]) + np.array([0.06, 0.0, 0.0]))
    cl = levels(0.6 * noise(64, 64, (4, 2)) + 0.4 * noise(64, 64, (8, 4)), 10)
    save(out + '/title_emerald.png', cl[..., None] * np.array([0.22, 0.52, 0.40]) + np.array([0.04, 0.24, 0.22]))
    yy, xx = np.mgrid[0:16, 0:16]; r = np.hypot(xx - 7.5, yy - 7.5)
    bub = np.full((16, 16, 3), [0.7, 0.88, 1.0]); bub[(np.hypot(xx - 5, yy - 5) < 1.6)] = [1, 1, 1]
    save(out + '/title_sapphire_p.png', bub, ((r > 5.2) & (r < 7.2) | (np.hypot(xx - 5, yy - 5) < 1.6)).astype(float))
    save(out + '/title_ruby_p.png', np.where((r < 2.5)[..., None], np.array([1.0, 0.95, 0.6]), np.array([1.0, 0.5, 0.1])), (r < 4.5).astype(float))
    save(out + '/title_emerald_p.png', np.ones((16, 16, 3)), (r < 2).astype(float))
    print('fx textures written')
