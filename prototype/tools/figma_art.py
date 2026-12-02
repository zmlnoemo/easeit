#!/usr/bin/env python3
"""Coarse ASCII art of a PNG so layout structure can be read without images.

Usage: python3 figma_art.py <file.png> [cols] [rows]
"""
import sys

import numpy as np
from PIL import Image

PALETTE = [
    (" ", (255, 255, 255), 12),
    (".", (255, 248, 211), 12),
    (",", (255, 252, 237), 8),
    ("B", (48, 129, 236), 45),
    ("b", (48, 129, 236), 110),
    ("Y", (240, 228, 135), 45),
    ("y", (255, 247, 183), 16),
    ("P", (203, 225, 255), 22),
    ("D", (4, 46, 90), 70),
    ("d", (51, 51, 51), 60),
    ("g", (153, 194, 249), 30),
    ("c", (254, 204, 74), 30),
    ("#", (0, 0, 0), 30),
]


def render(path, cols=49, rows=106):
    im = Image.open(path).convert("RGB")
    w, h = im.size
    a = np.array(im).astype(int)
    bh, bw = h // rows, w // cols
    out = []
    for r in range(rows):
        line = ""
        for c in range(cols):
            block = a[r * bh : (r + 1) * bh, c * bw : (c + 1) * bw]
            px = block.reshape(-1, 3)
            best, bestscore = " ", 0
            for ch, col, tol in PALETTE:
                d = np.abs(px - np.array(col)).sum(axis=1)
                score = (d < tol).sum()
                if score > bestscore:
                    bestscore, best = score, ch
            line += best
        out.append(line)
    return out


if __name__ == "__main__":
    f = sys.argv[1]
    cols = int(sys.argv[2]) if len(sys.argv) > 2 else 49
    rows = int(sys.argv[3]) if len(sys.argv) > 3 else 106
    lines = render(f, cols, rows)
    print("    " + "".join(str((i // 10) % 10) for i in range(cols)))
    for i, l in enumerate(lines):
        print(f"{i*8:>4} {l}")
