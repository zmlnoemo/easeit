#!/usr/bin/env python3
"""Detect dark-text blocks in a PNG and print their bounding boxes.

Usage: ref_text.py <png> [max_gap_y] [min_size]
"""
import sys
from collections import defaultdict

from PIL import Image

path = sys.argv[1]
gap = int(sys.argv[2]) if len(sys.argv) > 2 else 6
min_w = int(sys.argv[3]) if len(sys.argv) > 3 else 3
min_h = int(sys.argv[4]) if len(sys.argv) > 4 else 4

im = Image.open(path).convert('RGB')
w, h = im.size
px = im.load()

dark = [[False] * w for _ in range(h)]
for y in range(h):
    row = dark[y]
    for x in range(w):
        r, g, b = px[x, y]
        if r < 170 and g < 170 and b < 170:
            row[x] = True

# group dark pixels into lines by rows
rows = [y for y in range(h) if any(dark[y])]
lines = []
cur = None
for y in rows:
    if cur and y - cur[1] <= gap:
        cur[1] = y
    else:
        if cur:
            lines.append(cur)
        cur = [y, y]
if cur:
    lines.append(cur)

print(f'{path} {w}x{h}')
for y0, y1 in lines:
    xs = [x for y in range(y0, y1 + 1) for x in range(w) if dark[y][x]]
    if not xs:
        continue
    x0, x1 = min(xs), max(xs)
    if x1 - x0 + 1 < min_w or y1 - y0 + 1 < min_h:
        continue
    n = sum(1 for y in range(y0, y1 + 1) for x in range(w) if dark[y][x])
    print(f'  y[{y0:>4}..{y1:>4}] h={y1 - y0 + 1:>3}  x[{x0:>3}..{x1:>3}] w={x1 - x0 + 1:>3}  n={n}')
