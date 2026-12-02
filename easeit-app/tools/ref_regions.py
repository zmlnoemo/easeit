"""Analyse a reference PNG: report dominant colour regions and their bounding boxes."""
import sys
from collections import Counter

from PIL import Image


def regions(path, min_px=300):
    im = Image.open(path).convert('RGB')
    w, h = im.size
    data = im.load()
    counts = Counter(im.getdata())
    print(f'{path}  {w}x{h}')
    out = []
    for col, n in counts.most_common(24):
        if n < min_px:
            continue
        xs0, xs1, ys0, ys1 = w, -1, h, -1
        for y in range(h):
            for x in range(w):
                if data[x, y] == col:
                    xs0 = min(xs0, x)
                    xs1 = max(xs1, x)
                    ys0 = min(ys0, y)
                    ys1 = max(ys1, y)
        out.append((col, n, (xs0, ys0, xs1, ys1)))
    for col, n, bb in out:
        r, g, b = col
        print(
            f'  #{r:02X}{g:02X}{b:02X}  n={n:>7}  bbox x[{bb[0]:>3}..{bb[2]:>3}] y[{bb[1]:>4}..{bb[3]:>4}]'
        )


for p in sys.argv[1:]:
    regions(p)
    print()
