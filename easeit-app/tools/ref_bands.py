"""Print vertical colour bands of a reference PNG: for each row, the dominant colour."""
import sys
from collections import Counter

from PIL import Image

path = sys.argv[1]
im = Image.open(path).convert('RGB')
w, h = im.size
px = im.load()

rows = []
for y in range(h):
    c = Counter(px[x, y] for x in range(w))
    col, n = c.most_common(1)[0]
    rows.append((col, n / w))

# group consecutive rows sharing (approximately) the same dominant colour
prev = None
start = 0
for y in range(h + 1):
    col = rows[y][0] if y < h else None
    if prev is None:
        prev, start = col, y
        continue
    if col != prev:
        if y - start >= 2:
            print(f'y[{start:>4}..{y - 1:>4}] h={y - start:>3}  #{prev[0]:02X}{prev[1]:02X}{prev[2]:02X}')
        prev, start = col, y
