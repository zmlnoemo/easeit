#!/usr/bin/env python3
"""Measure the Figma records-page bar chart precisely from the rendered PNG.

Strategy: the chart area (rel y 276..441 of the 393x852 frame) contains 7
rounded bars filled with a yellow gradient (#E6D370 -> #F0E487 -> #F8F0B5) and
value badges (#F0E487 pills) sitting on top of them.  We classify pixels as
'chart-yellow' (any of those hues) and find, per column, the vertical extent.
"""
import sys
from pathlib import Path

from PIL import Image

BAR_HUES = [
    (230, 211, 112),  # E6D370
    (240, 228, 135),  # F0E487
    (248, 240, 181),  # F8F0B5
    (254, 204, 74),   # FECC4A
]


def close(a, b, tol):
    return all(abs(x - y) <= tol for x, y in zip(a, b))


def is_bar(c, tol=26):
    return any(close(c, h, tol) for h in BAR_HUES)


def main(path):
    im = Image.open(path).convert("RGB")
    if im.size != (393, 852):
        im = im.resize((393, 852), Image.LANCZOS)
    px = im.load()
    print(f"### {Path(path).name}")

    # 1. columns that contain bar pixels in the chart band
    print("\n-- per-column bar extents in y 265..450 --")
    cols = {}
    for x in range(393):
        ys = [y for y in range(265, 450) if is_bar(px[x, y])]
        if ys:
            cols[x] = (min(ys), max(ys), len(ys))

    # group contiguous columns
    groups = []
    cur = []
    prev = None
    for x in sorted(cols):
        if prev is not None and x != prev + 1:
            groups.append(cur)
            cur = []
        cur.append(x)
        prev = x
    if cur:
        groups.append(cur)

    for g in groups:
        tops = [cols[x][0] for x in g]
        bots = [cols[x][1] for x in g]
        cnts = [cols[x][2] for x in g]
        print(
            f"   x {g[0]}..{g[-1]} (w={g[-1]-g[0]+1})  top={min(tops)}..{max(tops)} "
            f"bot={min(bots)}..{max(bots)} maxfill={max(cnts)}"
        )

    # 2. horizontal baseline: rows with a very wide span of bar colour
    print("\n-- rows with wide bar-colour spans --")
    for y in range(265, 455):
        xs = [x for x in range(393) if is_bar(px[x, y])]
        if len(xs) > 120:
            # check contiguity
            span = xs[-1] - xs[0] + 1
            print(f"   y={y}: n={len(xs)} x {xs[0]}..{xs[-1]} span={span}")

    # 3. label row (dark text) just under the baseline
    print("\n-- dark-text rows in y 415..450 --")
    for y in range(415, 452):
        dark = [x for x in range(393) if sum(px[x, y]) < 480]
        if dark:
            # group
            groups2 = []
            cur2 = [dark[0]]
            for x in dark[1:]:
                if x == cur2[-1] + 1:
                    cur2.append(x)
                else:
                    groups2.append((cur2[0], cur2[-1]))
                    cur2 = [x]
            groups2.append((cur2[0], cur2[-1]))
            print(f"   y={y}: {groups2}")

    # 4. the "Avg" label on the left of the baseline
    print("\n-- dark text in y 300..350, x 0..40 (Avg) --")
    for y in range(300, 350):
        dark = [x for x in range(0, 45) if sum(px[x, y]) < 500]
        if dark:
            print(f"   y={y}: x {min(dark)}..{max(dark)}")

    # 5. header text rows
    print("\n-- title band y 228..275: dark text x-ranges --")
    for y in range(228, 276):
        dark = [x for x in range(393) if sum(px[x, y]) < 500]
        if dark:
            groups3 = []
            cur3 = [dark[0]]
            for x in dark[1:]:
                if x == cur3[-1] + 1:
                    cur3.append(x)
                else:
                    groups3.append((cur3[0], cur3[-1]))
                    cur3 = [x]
            groups3.append((cur3[0], cur3[-1]))
            print(f"   y={y}: {groups3}")

    # 6. record-row geometry: rows with big cream/yellow blocks
    print("\n-- record rows: cream #FFF8D3 runs --")
    for y in range(480, 760):
        cream = [x for x in range(393) if close(px[x, y], (255, 248, 211), 5)]
        if len(cream) > 100:
            print(f"   y={y}: x {min(cream)}..{max(cream)} n={len(cream)}")

    # 7. tab bar band
    print("\n-- tab bar: white band start --")
    prev_white = None
    for y in range(740, 852):
        row = [px[x, y] for x in range(393)]
        w = sum(1 for c in row if c[0] > 250 and c[1] > 250 and c[2] > 250)
        if prev_white is not None and w - prev_white > 100:
            print(f"   y={y}: white {prev_white} -> {w}")
        prev_white = w


main(sys.argv[1] if len(sys.argv) > 1 else "/Users/zml/aiwork/easeit/figma-ref/records_4046-12394.png")
