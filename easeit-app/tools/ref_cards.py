#!/usr/bin/env python3
"""Detect large solid rectangles (cards/bubbles) in a PNG.

Usage: ref_cards.py <png> [min_run]
"""
import sys
from collections import defaultdict

from PIL import Image

path = sys.argv[1]
min_run = int(sys.argv[2]) if len(sys.argv) > 2 else 40

im = Image.open(path).convert('RGB')
w, h = im.size
px = im.load()

runs_by_color = defaultdict(lambda: defaultdict(list))
for y in range(h):
    x = 0
    while x < w:
        c = px[x, y]
        x2 = x
        while x2 + 1 < w and px[x2 + 1, y] == c:
            x2 += 1
        if x2 - x + 1 >= min_run:
            runs_by_color[c][y].append((x, x2))
        x = x2 + 1

print(f'{path} {w}x{h}')
for c in sorted(runs_by_color, key=lambda k: -sum(len(v) for v in runs_by_color[k].values())):
    rows = runs_by_color[c]
    ys = sorted(rows)
    if not ys:
        continue
    groups = []
    cur = [ys[0], ys[0]]
    for y in ys[1:]:
        if y == cur[1] + 1:
            cur[1] = y
        else:
            groups.append(cur)
            cur = [y, y]
    groups.append(cur)
    out = []
    for a, b in groups:
        xs0 = min(r[0] for r in rows[y] for y in [y] if True) if False else None
        all_r = [r for y in range(a, b + 1) for r in rows.get(y, [])]
        if not all_r:
            continue
        x0 = min(r[0] for r in all_r)
        x1 = max(r[1] for r in all_r)
        out.append(f'y[{a}..{b}] x[{x0}..{x1}]')
    print(f'  #{c[0]:02X}{c[1]:02X}{c[2]:02X}  ' + '  '.join(out[:6]))
