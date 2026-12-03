#!/usr/bin/env python3
"""Precise measurement of the Figma records reference PNG (and a live shot).

Emits: colour runs along rows/columns, band boundaries, and text bboxes
detected via Vision OCR (passed in as a text file) or via dark-pixel runs.
"""
import sys
from collections import Counter
from pathlib import Path

from PIL import Image

REF = Path("/Users/zml/aiwork/easeit/figma-ref")


def norm(p):
    im = Image.open(p).convert("RGB")
    if im.size != (393, 852):
        im = im.resize((393, 852), Image.LANCZOS)
    return im


def close(a, b, tol):
    return all(abs(x - y) <= tol for x, y in zip(a, b))


def runs(seq, pred):
    """seq: list of (index, value). Return list of (start, end) where pred(value)."""
    out = []
    s = None
    for i, v in enumerate(seq):
        if pred(v):
            if s is None:
                s = i
        else:
            if s is not None:
                out.append((s, i - 1))
                s = None
    if s is not None:
        out.append((s, len(seq) - 1))
    return out


def analyse(path, label):
    im = norm(path)
    px = im.load()
    print(f"\n############ {label}: {Path(path).name}")

    # --- record list rows: yellow #F0E487 vs cream #FFF8D3 ---
    print("\n-- #F0E487 row runs (whole width) --")
    cnt = Counter()
    for y in range(852):
        c = sum(1 for x in range(393) if close(px[x, y], (240, 228, 135), 10))
        cnt[y] = c
    for a, b in runs([cnt[y] for y in range(852)], lambda v: v > 100):
        print(f"   y {a}..{b}  (h={b-a+1})")

    # --- horizontal split of one row (y=470) ---
    for y in (470, 505, 520):
        row = [px[x, y] for x in range(393)]
        print(f"\n-- row y={y} colour runs --")
        prev = None
        start = 0
        for x in range(393):
            key = row[x]
            if prev is None:
                prev, start = key, x
                continue
            if sum(abs(a - b) for a, b in zip(key, prev)) > 10:
                if x - start > 3:
                    print(f"   x {start}..{x-1} ({x-start}px) {prev}")
                start, prev = x, key
        print(f"   x {start}..392 ({393-start}px) {prev}")

    # --- vertical profile at a few x to find band boundaries ---
    print("\n-- vertical runs at x=196 (chart centre) --")
    col = [(y, px[196, y]) for y in range(852)]
    prev = None
    start = 0
    for y in range(852):
        key = col[y][1]
        if prev is None:
            prev, start = key, y
            continue
        if sum(abs(a - b) for a, b in zip(key, prev)) > 14:
            if y - start > 4:
                print(f"   y {start}..{y-1} ({y-start}px) {prev}")
            start, prev = y, key
    print(f"   y {start}..851 ({852-start}px) {prev}")

    # --- bar chart: find the 7 vertical bars at row y=380 ---
    print("\n-- yellow columns at y=380 (bar row) --")
    row = [1 if close(px[x, 380], (240, 228, 135), 26) else 0 for x in range(393)]
    for a, b in runs(row, lambda v: v == 1):
        if b - a >= 2:
            print(f"   x {a}..{b} (w={b-a+1})")

    # --- bar tops: for each bar column, first y where yellow starts (from bottom axis) ---
    print("\n-- bar tops (from y=430 upward, first yellow row) --")
    cols = [47, 94, 141, 188, 235, 282, 329]
    for c in cols:
        top = None
        for y in range(270, 436):
            if close(px[c, y], (240, 228, 135), 40) and not close(px[c, y], (246, 243, 224), 8):
                top = y
                break
        print(f"   col {c}: top={top} bottom=434")


if __name__ == "__main__":
    analyse(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "FIGMA")
