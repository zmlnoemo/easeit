#!/usr/bin/env python3
"""Print the y-rows where a colour appears inside an x-window of a PNG.

Usage: python3 figma_ink.py <file.png> <color-hex> <x0> <x1> [y0 y1]
"""
import sys

import numpy as np
from PIL import Image


def main():
    f = sys.argv[1]
    col = tuple(int(sys.argv[2][i : i + 2], 16) for i in (0, 2, 4))
    x0, x1 = int(sys.argv[3]), int(sys.argv[4])
    y0 = int(sys.argv[5]) if len(sys.argv) > 5 else 0
    y1 = int(sys.argv[6]) if len(sys.argv) > 6 else 10**6
    tol = int(sys.argv[7]) if len(sys.argv) > 7 else 40
    a = np.array(Image.open(f).convert("RGB")).astype(int)
    m = (np.abs(a - np.array(col)).sum(axis=2) < tol)
    for y in range(y0, min(y1, a.shape[0])):
        row = m[y, x0:x1]
        if row.any():
            idx = np.nonzero(np.diff(np.concatenate(([0], row.view(np.int8), [0]))))[0]
            spans = [(int(s) + x0, int(e) + x0) for s, e in zip(idx[0::2], idx[1::2])]
            print(y, spans)


if __name__ == "__main__":
    main()
