"""Structural layout extraction for a reference PNG.

Prints, per horizontal band of "content", the bounding boxes of connected
non-background regions grouped by their dominant colour.
"""
import sys
from collections import Counter, defaultdict

from PIL import Image

path = sys.argv[1]
im = Image.open(path).convert('RGB')
w, h = im.size
px = im.load()

# background = most common colour
bg = Counter(im.getdata()).most_common(1)[0][0]

# classify each pixel into a colour key
def key(c):
    return c


rows = defaultdict(lambda: defaultdict(int))
for y in range(h):
    for x in range(w):
        c = px[x, y]
        if c == bg:
            continue
        rows[y][c] += 1

# group rows into bands where the set of colours is similar
bands = []
cur = None
for y in range(h):
    sig = tuple(sorted(rows[y].items(), key=lambda kv: -kv[1])[:3])
    if cur and cur[2] == sig:
        cur[1] = y
    else:
        if cur:
            bands.append(cur)
        cur = [y, y, sig]
if cur:
    bands.append(cur)

print(f'{path} {w}x{h} bg=#{bg[0]:02X}{bg[1]:02X}{bg[2]:02X}')
for a, b, sig in bands:
    if b - a < 1:
        continue
    # bbox per colour over the band
    info = []
    for c, _ in sig:
        xs = [x for y in range(a, b + 1) for x in range(w) if px[x, y] == c]
        if xs:
            info.append((f'#{c[0]:02X}{c[1]:02X}{c[2]:02X}', min(xs), max(xs)))
    s = '  '.join(f'{cc} x[{x0}..{x1}]' for cc, x0, x1 in info)
    print(f'  y[{a:>4}..{b:>4}] h={b - a + 1:>3}  {s}')
