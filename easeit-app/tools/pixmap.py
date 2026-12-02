#!/usr/bin/env python3
"""Pixel-analyse Figma reference PNGs to locate coloured elements objectively."""
import sys
from collections import defaultdict
from PIL import Image

path = sys.argv[1]
im = Image.open(path).convert("RGB")
W, H = im.size
px = im.load()
print(f"{path}  {W}x{H}")

TARGETS = {
    "blue_text #3081EC": (0x30, 0x81, 0xEC),
    "dark_text #333": (0x33, 0x33, 0x33),
    "lightblue #CBE1FF": (0xCB, 0xE1, 0xFF),
    "yellow #F0E487": (0xF0, 0xE4, 0x87),
    "cream #FFF8D3": (0xFF, 0xF8, 0xD3),
    "midblue #99C2F9": (0x99, 0xC2, 0xF9),
    "topblue #D7E8FA": (0xD7, 0xE8, 0xFA),
    "orange #FECC4A": (0xFE, 0xCC, 0x4A),
}

for name, c in TARGETS.items():
    rows = defaultdict(list)
    for y in range(H):
        for x in range(W):
            p = px[x, y]
            if abs(p[0] - c[0]) <= 6 and abs(p[1] - c[1]) <= 6 and abs(p[2] - c[2]) <= 6:
                rows[y].append(x)
    if not rows:
        continue
    ys = sorted(rows)
    # group into contiguous bands
    bands = []
    cur = [ys[0]]
    for y in ys[1:]:
        if y - cur[-1] <= 2:
            cur.append(y)
        else:
            bands.append(cur)
            cur = [y]
    bands.append(cur)
    print(f"\n--- {name} : {len(bands)} bands")
    for b in bands:
        xs = [x for y in b for x in rows[y]]
        print(f"   y {b[0]:>4}-{b[-1]:>4} (h={b[-1]-b[0]+1:>3})  x {min(xs):>4}-{max(xs):>4} (w={max(xs)-min(xs)+1:>4})  px={len(xs)}")
