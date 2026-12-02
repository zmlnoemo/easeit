"""Print per-row extents of given exact colours."""
import sys

from PIL import Image

path = sys.argv[1]
hexes = sys.argv[2:]
im = Image.open(path).convert('RGB')
w, h = im.size
px = im.load()
targets = {}
for spec in hexes:
    hx, _, label = spec.partition(':')
    targets[(int(hx[0:2], 16), int(hx[2:4], 16), int(hx[4:6], 16))] = label or hx

for c, label in targets.items():
    print(f'--- {label} #{c[0]:02X}{c[1]:02X}{c[2]:02X} ---')
    for y in range(h):
        xs = [x for x in range(w) if px[x, y] == c]
        if xs:
            print(f'  y={y:>4} n={len(xs):>4} x[{min(xs):>3}..{max(xs):>3}]')
