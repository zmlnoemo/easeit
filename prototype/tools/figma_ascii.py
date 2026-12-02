#!/usr/bin/env python3
"""ASCII structure map: compare a Figma reference PNG with a live screenshot."""
import sys

import numpy as np
from PIL import Image

BUCKETS = [
    ("BLUE", (48, 129, 236), 60),
    ("YEL", (240, 228, 135), 60),
    ("PALE", (203, 225, 255), 40),
    ("DARK", (4, 46, 90), 60),
    ("CREAM", (255, 248, 211), 14),
    ("GRAY", (153, 194, 249), 40),
]


def classify(path, w=393, h=852):
    im = Image.open(path).convert("RGB").resize((w, h))
    a = np.array(im).astype(int)
    lab = np.zeros((h, w), dtype=int)
    for i, (name, c, tol) in enumerate(BUCKETS):
        m = np.abs(a - np.array(c)).sum(axis=2) < tol
        lab[m] = i + 1
    dark = a.sum(axis=2) < 330
    lab[dark & (lab == 0)] = 6
    lab[(a.sum(axis=2) > 745) & (lab == 0)] = 7
    return lab


def render(lab, label, step=8):
    h, w = lab.shape
    rows = []
    for y in range(h):
        rows.append(np.bincount(lab[y], minlength=8)[:8])
    prof = np.array(rows)
    chars = " .BYPCdI W"
    out = [f"--- {label} ---"]
    for y in range(0, h, step):
        seg = prof[y : y + step].sum(axis=0)
        tot = seg.sum() or 1
        best = int(np.argmax(seg[1:7]) + 1) if seg[1:7].sum() else 0
        frac = seg[best] / tot
        out.append(f"y{y:>4} {chars[best]} {frac:4.0%} " + " ".join(f"{c}" for c in seg[:7]))
    return out


if __name__ == "__main__":
    f1, f2 = sys.argv[1], sys.argv[2]
    step = int(sys.argv[3]) if len(sys.argv) > 3 else 12
    a = classify(f1)
    b = classify(f2)
    for line in render(a, f1, step=step):
        print(line)
    print()
    for line in render(b, f2, step=step):
        print(line)
