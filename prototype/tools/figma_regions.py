#!/usr/bin/env python3
"""Locate rectangular colour regions in a PNG (bounding boxes of colour clusters)."""
import sys

import numpy as np
from PIL import Image

TARGETS = {
    "white": (255, 255, 255),
    "fec04a": (254, 204, 74),
    "f0e487": (240, 228, 135),
    "3081ec": (48, 129, 236),
    "cbe1ff": (203, 225, 255),
    "fff8d3": (255, 248, 211),
    "333333": (51, 51, 51),
}


def bbox(a, color, tol=8):
    m = (np.abs(a.astype(int) - np.array(color)).sum(axis=2) < tol)
    ys, xs = np.nonzero(m)
    if len(xs) == 0:
        return None
    return int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max()), int(m.sum())


def rowspans(a, color, tol=8):
    m = (np.abs(a.astype(int) - np.array(color)).sum(axis=2) < tol)
    out = []
    for y in range(m.shape[0]):
        row = m[y]
        if not row.any():
            continue
        idx = np.nonzero(np.diff(np.concatenate(([0], row.view(np.int8), [0]))))[0]
        for s, e in zip(idx[0::2], idx[1::2]):
            if e - s >= 4:
                out.append((y, int(s), int(e)))
    return out


if __name__ == "__main__":
    f = sys.argv[1]
    a = np.array(Image.open(f).convert("RGB"))
    names = sys.argv[2:] or list(TARGETS)
    for n in names:
        r = bbox(a, TARGETS[n])
        print(f"{n:<10} {r}")
