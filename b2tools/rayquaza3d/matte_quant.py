"""Far-town backdrops -> DS textures: 256x192 render in a 256x256 texture, 255 colours + colour 0 transparent,
colours rounded to 15-bit.  matte_quant.py <work_dir>   (reads tmp/matte_<shot>_raw.png, writes ds/matte_<shot>.png)"""
import sys, glob, os
import numpy as np
from PIL import Image
work = sys.argv[1]
for p in sorted(glob.glob(work + '/tmp/matte_*_raw.png')):
    im = Image.open(p).convert('RGBA'); a = np.array(im)[..., 3] > 127
    q = im.convert('RGB').quantize(255, method=Image.MEDIANCUT, dither=Image.NONE).convert('RGB')
    rgb = np.array(q); rgb = (rgb >> 3) << 3 | (rgb >> 5)
    out = np.zeros((256, 256, 4), np.uint8); out[:192, :, :3] = rgb; out[:192, :, 3] = a * 255
    name = os.path.basename(p).replace('_raw', '')
    Image.fromarray(out, 'RGBA').save(f'{work}/ds/{name}'); print(name, 'colours', len(np.unique(rgb.reshape(-1, 3), axis=0)))
