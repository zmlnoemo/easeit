#!/usr/bin/env python3
"""Compare coloured-band positions between Figma ref PNG and live screenshot PNG."""
import sys
from collections import defaultdict
from PIL import Image

TARGETS = {
    "blue #3081EC": (0x30, 0x81, 0xEC),
    "dark #333": (0x33, 0x33, 0x33),
    "lightblue #CBE1FF": (0xCB, 0xE1, 0xFF),
    "yellow #F0E487": (0xF0, 0xE4, 0x87),
    "cream #FFF8D3": (0xFF, 0xF8, 0xD3),
    "midblue #99C2F9": (0x99, 0xC2, 0xF9),
}


def bands(path, tol=8):
    im = Image.open(path).convert("RGB")
    if im.width > 500:
        im = im.resize((im.width // 2, im.height // 2), Image.LANCZOS)
    W, H = im.size
    px = im.load()
    out = {}
    for name, c in TARGETS.items():
        rows = defaultdict(list)
        for y in range(H):
            for x in range(W):
                p = px[x, y]
                if abs(p[0] - c[0]) <= tol and abs(p[1] - c[1]) <= tol and abs(p[2] - c[2]) <= tol:
                    rows[y].append(x)
        bs = []
        if rows:
            ys = sorted(rows)
            cur = [ys[0]]
            for y in ys[1:]:
                if y - cur[-1] <= 3:
                    cur.append(y)
                else:
                    bs.append(cur)
                    cur = [y]
            bs.append(cur)
            for b in bs:
                xs = [x for y in b for x in rows[y]]
                if len(xs) < 12:
                    continue
                bs_x = (min(xs), max(xs))
                out.setdefault(name, []).append((b[0], b[-1], bs_x[0], bs_x[1], len(xs)))
    return out, im.size


def show(tag, d):
    print(f"\n########## {tag}")
    for name in TARGETS:
        for (y0, y1, x0, x1, n) in d.get(name, []):
            print(f"  {name:<18} y {y0:>4}-{y1:>4}  x {x0:>4}-{x1:>4}  px={n}")


a, sa = bands(sys.argv[1])
b, sb = bands(sys.argv[2])
show(f"FIGMA {sys.argv[1]} {sa}", a)
show(f"LIVE  {sys.argv[2]} {sb}", b)
