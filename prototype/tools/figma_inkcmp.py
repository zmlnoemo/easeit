#!/usr/bin/env python3
"""Compare ink bounding boxes between a Figma reference PNG and a live screenshot."""
import sys

import numpy as np
from PIL import Image

COLORS = {
    "blue": (48, 129, 236),
    "yellow": (240, 228, 135),
    "pale": (203, 225, 255),
    "cream": (255, 248, 211),
    "gray": (153, 194, 249),
    "dark": (4, 46, 90),
    "ink": (51, 51, 51),
    "fecca": (254, 204, 74),
    "white": (255, 255, 255),
}


def bands(a, target, tol, x0, x1, minrow=2, gap=5):
    m = np.abs(a - np.array(target)).sum(axis=2) < tol
    sub = m[:, x0:x1]
    rows = sub.sum(axis=1)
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
    return out


def main():
    f1, f2 = sys.argv[1], sys.argv[2]
    col = sys.argv[3]
    x0, x1 = int(sys.argv[4]), int(sys.argv[5])
    label = sys.argv[6] if len(sys.argv) > 6 else ""
    tol = int(sys.argv[7]) if len(sys.argv) > 7 else 40

    a1 = np.array(Image.open(f1).convert("RGB")).astype(int)
    a2 = np.array(Image.open(f2).convert("RGB")).astype(int)
    if a2.shape[0] != a1.shape[0]:
        a2 = np.array(
            Image.open(f2).convert("RGB").resize((a1.shape[1], a1.shape[0]))
        ).astype(int)

    b1 = bands(a1, COLORS[col], tol, x0, x1)
    b2 = bands(a2, COLORS[col], tol, x0, x1)

    print(f"### {label}  color={col} x=[{x0},{x1})")
    all_b = sorted(set(b1) | set(b2), key=lambda b: b[0])
    for b in all_b:
        in1 = any(abs(b[0] - s) <= 4 for s, e in b1)
        in2 = any(abs(b[0] - s) <= 4 for s, e in b2)
        mark = "  " if in1 == in2 else " <<<"
        print(f"   y {b[0]:>4}-{b[1]:<4} figma={'Y' if in1 else '.'} live={'Y' if in2 else '.'}{mark}")


if __name__ == "__main__":
    main()
