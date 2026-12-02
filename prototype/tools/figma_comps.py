#!/usr/bin/env python3
"""Connected-component box extraction for a Figma PNG, per design colour."""
import sys

import numpy as np
from PIL import Image

COLORS = {
    "blue": (48, 129, 236),
    "yellow": (240, 228, 135),
    "pale": (203, 225, 255),
    "cream": (255, 248, 211),
    "gray": (153, 194, 249),
    "fecca": (254, 204, 74),
    "dark": (4, 46, 90),
    "white": (255, 255, 255),
}


def components(mask, min_area=200):
    from scipy import ndimage

    lab, n = ndimage.label(mask)
    out = []
    for i in range(1, n + 1):
        ys, xs = np.nonzero(lab == i)
        if len(ys) < min_area:
            continue
        out.append((xs.min(), ys.min(), xs.max() - xs.min() + 1, ys.max() - ys.min() + 1, len(ys)))
    return sorted(out, key=lambda t: (t[1], t[0]))


def main():
    f = sys.argv[1]
    cols = sys.argv[2].split(",") if len(sys.argv) > 2 else list(COLORS)
    a = np.array(Image.open(f).convert("RGB")).astype(int)
    print(f"== {f} {a.shape}")
    for c in cols:
        m = np.abs(a - np.array(COLORS[c])).sum(axis=2) < 30
        if m.sum() < 100:
            print(f"  {c}: none")
            continue
        comps = components(m)
        comps = [t for t in comps if t[2] > 6 and t[3] > 6]
        print(f"  {c}: {len(comps)} comps")
        for t in comps[:40]:
            print(f"     x{t[0]:>4} y{t[1]:>4} w{t[2]:>4} h{t[3]:>4} area{t[4]}")


if __name__ == "__main__":
    main()
