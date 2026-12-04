"""Frames -> looping MP4, side-by-side and a still for one 3D title preview.

  encode_title.py <work_dir> <out_dir> <sapphire|ruby|emerald>

The top screen is today's title (logo, crystal strip, PRESS START), taken frame by frame from the capture of the
current title; the bottom screen is the 3D render with the engine's own frame blend (title.c captures the screen
and mixes 12/16 of the new frame with 4/16 of the last, 60 times a second; two of those steps per frame here) and
today's "Developed by GAME FREAK inc." line copied from the capture. 256x384 at 3x nearest-neighbour, 30 fps.
"""
import sys, os, json, subprocess
import numpy as np
from PIL import Image, ImageDraw
from encode_soot import up3, label, FPS
N = 300; SKIP = 60                                  # capture frames (at 60 fps) before the title has faded in
def ff(out, w, h):
    return subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{w}x{h}', '-r', FPS, '-i', '-',
                             '-c:v', 'libx264', '-crf', '17', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', out], stdin=subprocess.PIPE)
if __name__ == '__main__':
    work, out, v = sys.argv[1:4]; os.makedirs(out, exist_ok=True)
    log = json.load(open(f'{work}/frames/title_{v}_log.json'))
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', f'{work}/capture/title_{v}.mp4', '-vf', "select='not(mod(n,2))'", '-vsync', '0',
                          '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], stdout=subprocess.PIPE).stdout
    cap = np.frombuffer(raw, np.uint8).reshape(-1, 384, 256, 3)[SKIP // 2:]
    credit = cap[0][368:384]; cmask = credit.min(2) > 150                       # the white credit line of today's title
    cmask[:, 150:] = False
    def bottom(f, prev):
        c = np.array(Image.open(f'{work}/frames/title_{v}_{f % N:04d}.png').convert('RGB')).astype(int) >> 2
        if prev is not None: c = (c * 15 + prev) // 16                          # two 12/4 blends of the same frame
        return c
    def screen(c, top):
        b = (c << 2 | c >> 4).astype(np.uint8); s = b[176:192]; s[cmask] = credit[cmask]
        return np.concatenate([top, b], 0)
    prev = None
    for f in range(N - 8, N): prev = bottom(f, prev)                            # run-in, so the first frame follows the last
    solo = ff(f'{out}/Title_{v.capitalize()}_3D_loop.mp4', 768, 1152); sbs = ff(f'{out}/Title_{v.capitalize()}_2D_vs_3D.mp4', 1536, 1152)
    for f in range(len(cap)):
        prev = bottom(f, prev); s3 = up3(screen(prev, cap[f][:192]))
        if f < N: solo.stdin.write(s3.tobytes())
        if f == 40: Image.fromarray(s3).save(f'{out}/still_title_{v}.png')
        left = label(up3(cap[f]), f'Current {v.capitalize()} title (DeSmuME)', 560)
        right = label(s3, f"3D preview (not a ROM build)   polygons this frame: {log[str(f % N)]['total']} of 2048", 560)
        sbs.stdin.write(np.concatenate([left, right], 1).tobytes())
    for p in (solo, sbs): p.stdin.close(); p.wait()
    t = [e['total'] for e in log.values()]; print(v, 'encoded; polygons per frame', min(t), 'to', max(t))
