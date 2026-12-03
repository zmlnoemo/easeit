#!/usr/bin/env python3
"""Measure geometry/colors of a Figma records screenshot programmatically.

Detects:
  - horizontal band boundaries (page bg gradient -> cards)
  - card bounding boxes (uniform color regions)
  - the radar grid ring (#F0E487) bbox + pentagon center/radius
  - data polygon (#3081EC) bbox
  - text rows (dark pixel row bands)
"""
import sys
from collections import Counter
from pathlib import Path

from PIL import Image

REF = Path("/Users/zml/aiwork/easeit/figma-ref")


def load(p):
    im = Image.open(p).convert("RGB")
    if im.size != (393, 852):
        im = im.resize((393, 852), Image.LANCZOS)
    return im


def close(a, b, tol=12):
    return all(abs(x - y) <= tol for x, y in zip(a, b))


def bbox_of(im, target, tol=18, minpx=30):
    W, H = im.size
    px = im.load()
    xs, ys, n = [], [], 0
    for y in range(H):
        for x in range(W):
            if close(px[x, y], target, tol):
                xs.append(x)
                ys.append(y)
                n += 1
    if n < minpx:
        return None, n
    return (min(xs), min(ys), max(xs), max(ys)), n


def rowprofile(im, x_from, x_to, y0=0, y1=852, target=None, tol=18):
    """For each row, count pixels matching target (or non-bg if target None)."""
    px = im.load()
    out = []
    for y in range(y0, y1):
        c = 0
        for x in range(x_from, x_to):
            p = px[x, y]
            if target is None:
                c += 1
            elif close(p, target, tol):
                c += 1
        out.append((y, c))
    return out


def main():
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else REF / "records_4046-12394.png"
    im = load(path)
    W, H = im.size
    px = im.load()
    print(f"### {path.name}  size={im.size}")

    # 1. global palette of the left column strip (x=2..6) to see bg gradient
    print("\n-- left edge strip colors (bg gradient) --")
    for y in range(0, H, 20):
        print(f"  y={y:>3} {px[2, y]} {px[196, y]} {px[390, y]}")

    # 2. row "content signature": most common color in row, plus count of distinct
    print("\n-- row dominant color --")
    prev = None
    for y in range(H):
        row = Counter(px[x, y] for x in range(W))
        dom = row.most_common(1)[0]
        key = dom[0]
        if key != prev:
            print(f"  y={y:>3} dominant={key} count={dom[1]}")
            prev = key


if __name__ == "__main__":
    main()
