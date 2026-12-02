"""Measure coloured rectangles in a reference PNG: for each target colour, list connected row-runs."""
import sys
from collections import defaultdict

from PIL import Image

path = sys.argv[1]
targets = {}
for spec in sys.argv[2:]:
    hexs, _, label = spec.partition(':')
    targets[hexs] = label or hexs

im = Image.open(path).convert('RGB')
w, h = im.size
px = im.load()

for hexs, label in targets.items():
    r, g, b = int(hexs[0:2], 16), int(hexs[2:4], 16), int(hexs[4:6], 16)
    target = (r, g, b)
    rows = defaultdict(list)
    for y in range(h):
        for x in range(w):
            if px[x, y] == target:
                rows[y].append(x)
    if not rows:
        print(f'{label} #{hexs}: not found')
        continue
    # group rows into runs
    runs = []
    ys = sorted(rows)
    start = prev = ys[0]
    for y in ys[1:] + [None]:
        if y is None or y != prev + 1:
            runs.append((start, prev))
            start = y
        prev = y
    print(f'--- {label} #{hexs} ---')
    for a, b in runs:
        if b - a < 1:
            continue
        xs = [x for y in range(a, b + 1) for x in rows[y]]
        print(f'  y[{a:>4}..{b:>4}] h={b - a + 1:>3}  x[{min(xs):>3}..{max(xs):>3}] w={max(xs) - min(xs) + 1:>3}')
