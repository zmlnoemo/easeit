#!/usr/bin/env python3
"""Report bounding boxes of colour clusters within a y-range of a PNG."""
import sys

import numpy as np
from PIL import Image

COLORS = {
    "BLUE": (48, 129, 236),
    "PALE": (203, 225, 255),
    "YELLOW": (240, 228, 135),
    "INK": (51, 51, 51),
    "MIDBLUE": (153, 194, 249),
    "WHITE": (255, 255, 255),
    "STRONG": (254, 204, 74),
}


def clusters(mask, min_px=8):
    """Connected components (4-neighbour) of a boolean mask."""
    h, w = mask.shape
    seen = np.zeros_like(mask, dtype=bool)
    out = []
    ys, xs = np.nonzero(mask)
    for y0, x0 in zip(ys, xs):
        if seen[y0, x0]:
            continue
        stack = [(y0, x0)]
        seen[y0, x0] = True
        pts = []
        while stack:
            y, x = stack.pop()
            pts.append((y, x))
            for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                ny, nx = y + dy, x + dx
                if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and not seen[ny, nx]:
                    seen[ny, nx] = True
                    stack.append((ny, nx))
        if len(pts) >= min_px:
            py = [p[0] for p in pts]
            px = [p[1] for p in pts]
            out.append((min(px), min(py), max(px), max(py), len(pts)))
    return sorted(out, key=lambda t: (t[1], t[0]))


def main():
    f = sys.argv[1]
    tol = int(sys.argv[2]) if len(sys.argv) > 2 else 30
    minpx = int(sys.argv[3]) if len(sys.argv) > 3 else 8
    a = np.array(Image.open(f).convert("RGB")).astype(int)
    for name, col in COLORS.items():
        m = (np.abs(a - np.array(col)).sum(axis=2) < tol)
        if not m.any():
            continue
        print(f"--- {name} #{''.join(f'{c:02X}' for c in col)}")
        for b in clusters(m, minpx):
            print(f"    x{b[0]}..{b[2]} y{b[1]}..{b[3]}  n={b[4]}")


if __name__ == "__main__":
    main()
