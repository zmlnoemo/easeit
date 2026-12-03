#!/usr/bin/env python3
"""Precise bar-chart + row measurement of the Figma records reference PNG."""
import sys
from PIL import Image

P = sys.argv[1] if len(sys.argv) > 1 else "/Users/zml/aiwork/easeit/figma-ref/records_4046-12394.png"
im = Image.open(P).convert("RGB")
W, H = im.size
px = im.load()


def is_bar(c):
    # yellow-ish bar pixels (gradient family) but NOT the pale cream #FFF8D3
    r, g, b = c
    return 200 <= r <= 255 and 190 <= g <= 250 and 90 <= b <= 200 and (r - b) > 40


print("=== bar columns (yellow family) ===")
cols = []
for x in range(W):
    ys = [y for y in range(260, 460) if is_bar(px[x, y])]
    if ys:
        cols.append((x, min(ys), max(ys), len(ys)))
# group contiguous columns
groups = []
cur = [cols[0]]
for c in cols[1:]:
    if c[0] == cur[-1][0] + 1:
        cur.append(c)
    else:
        groups.append(cur); cur = [c]
groups.append(cur)
for g in groups:
    x0, x1 = g[0][0], g[-1][0]
    tops = [t for _, t, _, _ in g]
    bots = [b for _, _, b, _ in g]
    counts = [n for _, _, _, n in g]
    # a bar: consistent vertical run
    print(f"  x {x0}..{x1} (w={x1-x0+1})  top~{min(tops)}..{max(tops)}  bot~{min(bots)}..{max(bots)}  h~{max(bots)-min(tops)+1}  dens={min(counts)}..{max(counts)}")

print("\n=== horizontal Avg line scan (row 330..370, wide yellow run) ===")
for y in range(320, 375):
    n = sum(1 for x in range(W) if is_bar(px[x, y]))
    if n > 200:
        xs = [x for x in range(W) if is_bar(px[x, y])]
        print(f"  y={y}: {n} px, x {min(xs)}..{max(xs)}")

print("\n=== record row blocks: F0E487 (right yellow) ===")
for y in range(480, 740):
    n = sum(1 for x in range(W) if is_bar(px[x, y]) and abs(px[x, y][0]-0xF0) < 26 and abs(px[x, y][1]-0xE4) < 26)
    if n > 100:
        xs = [x for x in range(W) if is_bar(px[x, y]) and abs(px[x, y][0]-0xF0) < 26 and abs(px[x, y][1]-0xE4) < 26]
        print(f"  y={y}: {n} px x {min(xs)}..{max(xs)}")
