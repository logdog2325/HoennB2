"""Contact sheet of rendered frames (letterbox and brightness applied): sheet.py <work> <out.png> f0,f1,..."""
import sys, json, os
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import encode_soot
work, out, fr = sys.argv[1], sys.argv[2], [int(x) for x in sys.argv[3].split(',')]
log = json.load(open(work + '/frames/soot_log.json'))
cols = 5; s = Image.new('RGB', (256 * cols, 192 * ((len(fr) + cols - 1) // cols)))
for i, f in enumerate(fr):
    e = log.get(str(f), {}); a = encode_soot.ds_screen(f'{work}/frames/soot_{f:04d}.png', e.get('bright', 0), e.get('bars', 0))
    s.paste(Image.fromarray(a), (256 * (i % cols), 192 * (i // cols)))
s.save(out)
