"""ORAS textures -> DS-style textures: halved with nearest sampling, fixed palette, no dithering.
  ds_textures.py <oras_dir> <out_dir>     body 512x256 -> 256x128, 256 colours; eye 128x32 -> 64x16, 16 colours.
Colours are rounded to the DS's 15-bit RGB (5 bits a channel)."""
import sys, glob, os
from PIL import Image
import numpy as np
def ds(img, size, colours):
    img = img.convert('RGB').resize(size, Image.BOX)
    q = img.quantize(colours, method=Image.MEDIANCUT, dither=Image.NONE)
    pal = np.array(q.getpalette()[:colours * 3], np.uint8).reshape(-1, 3)
    pal = (pal >> 3) << 3 | (pal >> 5)
    q.putpalette(pal.flatten().tolist()); return q
if __name__ == '__main__':
    src, out = sys.argv[1:3]; os.makedirs(out, exist_ok=True)
    for name in ('rayquaza', 'groudon', 'kyogre'):
        body = glob.glob(f'{src}/{name}_*_body.png')[0]; eye = glob.glob(f'{src}/{name}_*_eye.png')[0]
        ds(Image.open(body), (256, 128), 256).save(f'{out}/{name}_body.png')
        ds(Image.open(eye), (64, 16), 16).save(f'{out}/{name}_eye.png')
        print(name, 'body 256x128 8bpp (32 KB + 512 B palette), eye 64x16 4bpp (512 B + 32 B)')
