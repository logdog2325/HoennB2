"""Frames -> MP4s and stills for the Sootopolis preview.

  encode_soot.py <work_dir> <out_dir>

Per frame: the 256x192 render is rounded to the DS's 6 bits a channel, the DS master brightness (16 steps, from
soot_log.json: fades and lightning) is applied, a black bottom screen is added (the 2D port leaves it black too),
and the 256x384 picture is scaled 3x with nearest-neighbour. The side-by-side puts every 2nd frame of the 59.83 fps
capture of the current 2D scene on the left. Both files get the sound from mix_sound.py (Black 2's own effects and cries over the scene's music), so the
side-by-side's 2D half is silent: its picture is the comparison, not its sound.
"""
import sys, os, json, subprocess
import numpy as np
from PIL import Image, ImageDraw
FPS = '29.91305'; N = 1314
def ds_screen(path, bright, bars=0):
    if path is None or not os.path.exists(path): return np.zeros((192, 256, 3), np.uint8)
    c = np.array(Image.open(path).convert('RGB')).astype(int) >> 2          # 6 bits
    b = int(round(bright))
    if b > 0: c = c + (63 - c) * min(b, 16) // 16
    elif b < 0: c = c - c * min(-b, 16) // 16
    if bars: c[:bars] = 0; c[192 - bars:] = 0          # letterbox: a black BG layer (or a window) over everything
    return (c << 2 | c >> 4).astype(np.uint8)
def up3(a): return np.repeat(np.repeat(a, 3, 0), 3, 1)
def label(a, text, y):
    im = Image.fromarray(a); ImageDraw.Draw(im).text((10, y), text, fill=(150, 150, 150)); return np.array(im)
def ff(out, w, h, wav):
    cmd = ['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{w}x{h}', '-r', FPS, '-i', '-']
    if wav: cmd += ['-i', wav, '-c:a', 'aac', '-b:a', '128k', '-shortest']
    cmd += ['-c:v', 'libx264', '-crf', '17', '-preset', 'medium', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', out]
    return subprocess.Popen(cmd, stdin=subprocess.PIPE)
if __name__ == '__main__':
    work, out = sys.argv[1:3]; os.makedirs(out, exist_ok=True)
    if len(sys.argv) > 3 and sys.argv[3] == 'short':      # the short first-arrival scene: 3D alone (no capture of its 2D version)
        log = json.load(open(work + '/frames/short_log.json')); wav = work + '/short3d.wav'
        solo = ff(out + '/Sootopolis_short_3D_preview.mp4', 768, 1152, wav if os.path.exists(wav) else None)
        for f in range(len(log)):
            en = log[str(f)]; top = ds_screen(f'{work}/frames/short_{f:04d}.png' if en['shot'] else None, en['bright'], en.get('bars', 0))
            s3 = up3(np.concatenate([top, np.zeros_like(top)], 0))
            s3 = label(s3, f"short scene (first arrival)    polygons this frame: {en['total']} of 2048", 620); solo.stdin.write(s3.tobytes())
            if f == 134: Image.fromarray(s3[:576]).save(f'{out}/still_short_scene.png')
        solo.stdin.close(); solo.wait(); print('short encoded; max polygons', max(v['total'] for v in log.values())); sys.exit(0)
    log = json.load(open(work + '/frames/soot_log.json'))
    wav = work + '/soot3d.wav'; wav = wav if os.path.exists(wav) else None      # mix_sound.py: Black 2's own sounds
    dec = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', work + '/capture/soot2d.mp4', '-vf', "select='not(mod(n,2))'", '-vsync', '0',
                            '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], stdout=subprocess.PIPE)
    solo = ff(out + '/Sootopolis_3D_preview.mp4', 768, 1152, wav); sbs = ff(out + '/Sootopolis_2D_vs_3D.mp4', 1536, 1152, wav)
    stills = {76: 'duo_fight_water_blast', 134: 'duo_fight_groudon_slam', 350: 'takes_flight', 690: 'descends', 772: 'charges', 1000: 'rayquaza_low_angle', 1040: 'chases_away_roar', 1150: 'groudon_backs_away'}
    for f in range(N):
        e = log[str(f)]; top = ds_screen(f'{work}/frames/soot_{f:04d}.png' if e['shot'] else None, e['bright'], e.get('bars', 0))
        s3 = up3(np.concatenate([top, np.zeros_like(top)], 0))
        solo.stdin.write(s3.tobytes())
        raw = dec.stdout.read(256 * 384 * 3)
        d2 = np.frombuffer(raw, np.uint8).reshape(384, 256, 3) if len(raw) == 256 * 384 * 3 else np.zeros((384, 256, 3), np.uint8)
        left = label(up3(d2), 'Current 2D scene (Emerald v4.1, DeSmuME)', 600)
        right = label(s3, '3D preview (not a ROM build): DS rules, 256x192 at 3x', 600)
        right = label(right, f"shot: {e['shot'] or '-'}    polygons this frame: {e['total']} of 2048", 620)
        sbs.stdin.write(np.concatenate([left, right], 1).tobytes())
        if f in stills:
            Image.fromarray(s3[:576]).save(f'{out}/still_{stills[f]}.png')
    for p in (solo, sbs): p.stdin.close(); p.wait()
    dec.kill(); print('encoded')
