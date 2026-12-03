#!/usr/bin/env python3
"""Measure landmark geometry directly in the Figma reference PNG (no HTML guessing)."""
import sys
from collections import Counter
from PIL import Image

P = sys.argv[1] if len(sys.argv) > 1 else "/Users/zml/aiwork/easeit/figma-ref/records_4046-12394.png"
im = Image.open(P).convert("RGB")
W, H = im.size
print(f"{P}  size={W}x{H}")
px = im.load()

# 1. horizontal color profile: unique colors with counts
cnt = Counter()
for y in range(H):
    for x in range(W):
        cnt[px[x, y]] += 1
print("\nTop 18 colors:")
for c, n in cnt.most_common(18):
    print(f"  #{c[0]:02X}{c[1]:02X}{c[2]:02X}  {n:>7}  {n/(W*H)*100:5.2f}%")

def near(c, t, tol=18):
    return max(abs(c[0]-t[0]), abs(c[1]-t[1]), abs(c[2]-t[2])) <= tol

# 2. find the yellow bar color #FFF5AA / gradient, and #F0E487
for name, target in [("FFF5AA", (255, 245, 170)), ("F0E487", (240, 228, 135)),
                     ("FFF8D3", (255, 248, 211)), ("E9D978", (233, 217, 120)),
                     ("3081EC", (48, 129, 236))]:
    rows = []
    for y in range(H):
        n = sum(1 for x in range(W) if near(px[x, y], target))
        if n > 3:
            rows.append((y, n))
    if not rows:
        print(f"\n{name}: none")
        continue
    # group contiguous
    groups = []
    cur = [rows[0]]
    for r in rows[1:]:
        if r[0] == cur[-1][0] + 1:
            cur.append(r)
        else:
            groups.append(cur); cur = [r]
    groups.append(cur)
    print(f"\n{name} row bands:")
    for g in groups:
        y0, y1 = g[0][0], g[-1][0]
        if y1 - y0 < 2:
            continue
        xs = [x for x in range(W) for y in range(y0, y1+1) if near(px[x, y], target)]
        if xs:
            print(f"   y {y0}..{y1} (h={y1-y0+1})  x {min(xs)}..{max(xs)}  maxcount={max(n for _,n in g)}")
