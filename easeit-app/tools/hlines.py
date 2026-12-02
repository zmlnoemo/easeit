#!/usr/bin/env python3
"""Detect long horizontal runs of a colour (element borders) in a PNG."""
import sys
from PIL import Image

path = sys.argv[1]
hexes = sys.argv[2].split(",")
minrun = int(sys.argv[3]) if len(sys.argv) > 3 else 120

im = Image.open(path).convert("RGB")
if im.width > 500:
    im = im.resize((im.width // 2, im.height // 2), Image.LANCZOS)
W, H = im.size
px = im.load()
print(f"{path} {W}x{H}")

for hx in hexes:
    c = tuple(int(hx[i:i+2], 16) for i in (0, 2, 4))
    print(f"\n-- #{hx} rows with run >= {minrun}")
    for y in range(H):
        run = 0
        best = (0, 0, 0)
        for x in range(W):
            p = px[x, y]
            if abs(p[0]-c[0]) <= 10 and abs(p[1]-c[1]) <= 10 and abs(p[2]-c[2]) <= 10:
                run += 1
                if run > best[2]:
                    best = (x - run + 1, x, run)
            else:
                run = 0
        if best[2] >= minrun:
            print(f"   y={y:>4}  x {best[0]:>4}-{best[1]:>4} (len {best[2]})")
