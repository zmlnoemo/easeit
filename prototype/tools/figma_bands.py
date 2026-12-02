#!/usr/bin/env python3
"""Extract text/graphic regions from a Figma screenshot by colour banding."""
import sys

import numpy as np
from PIL import Image


def bands(a, target, tol, minrow=3, gap=6, minpix=8):
    m = np.abs(a - np.array(target)).sum(axis=2) < tol
    rows = m.sum(axis=1)
    idx = np.nonzero(rows >= minrow)[0]
    out = []
    if len(idx) == 0:
        return out
    s = p = idx[0]
    for k in idx[1:]:
        if k - p > gap:
            out.append((s, p))
            s = k
        p = k
    out.append((s, p))
    res = []
    for y0, y1 in out:
        sub = m[y0 : y1 + 1]
        xs = np.nonzero(sub.any(axis=0))[0]
        if len(xs) == 0:
            continue
        runs = []
        s2 = p2 = xs[0]
        for x in xs[1:]:
            if x - p2 > 12:
                runs.append((s2, p2))
                s2 = x
            p2 = x
        runs.append((s2, p2))
        res.append((y0, y1, runs))
    return res


if __name__ == "__main__":
    f = sys.argv[1]
    im = Image.open(f).convert("RGB")
    a = np.array(im).astype(int)
    print(f, a.shape)
    specs = [
        ("INK333", [51, 51, 51], 60),
        ("BLUE3081EC", [48, 129, 236], 30),
        ("YELLOW_F0E487", [240, 228, 135], 30),
        ("PALE_CBE1FF", [203, 225, 255], 25),
        ("DARK_042E5A", [4, 46, 90], 40),
    ]
    for name, t, tol in specs:
        print(f"\n-- {name}")
        for y0, y1, runs in bands(a, t, tol):
            rr = [r for r in runs if r[1] - r[0] >= 2]
            if rr:
                print(f"   y {y0}-{y1}  xruns {rr}")
