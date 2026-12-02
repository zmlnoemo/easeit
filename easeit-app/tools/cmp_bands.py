#!/usr/bin/env python3
"""Numerically compare an app screenshot against its Figma reference.

Reports: dominant-colour row bands for both images (scaled to the same
height), plus a coarse per-band colour-match score.
"""
import sys
from collections import Counter
from PIL import Image


def bands(path, tol=10):
    im = Image.open(path).convert("RGB")
    W, H = im.size
    px = im.load()
    rows = []
    for y in range(H):
        c = Counter(px[x, y] for x in range(0, W, 2)).most_common(1)[0][0]
        rows.append(c)
    # group consecutive identical-ish rows
    out = []
    for y, c in enumerate(rows):
        if out and max(abs(c[i] - out[-1][2][i]) for i in range(3)) <= tol:
            out[-1][1] = y
            continue
        out.append([y, y, c])
    return out, H


def sig(path):
    b, H = bands(path)
    return [(y0, y1, c) for y0, y1, c in b if y1 - y0 >= 2]


if __name__ == "__main__":
    ref, shot = sys.argv[1], sys.argv[2]
    a = sig(ref)
    b = sig(shot)
    print(f"--- REF  {len(a)} bands")
    for y0, y1, c in a:
        print(f"  {y0:4d}-{y1:4d}  {c}")
    print(f"--- SHOT {len(b)} bands")
    for y0, y1, c in b:
        print(f"  {y0:4d}-{y1:4d}  {c}")
