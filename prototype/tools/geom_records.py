#!/usr/bin/env python3
"""Rigorously extract the layout geometry of the Figma records reference.

Detects, by pixel classification:
  * the cream #FFF8D3 / yellow #F0E487 record-row split
  * the bar-chart columns and their tops/bottoms
  * the value-badge positions
  * the bottom tab bar band
  * the header/title band
"""
import sys
from pathlib import Path

from PIL import Image

CREAM = (255, 248, 211)
YELLOW = (240, 228, 135)
PAGEBG = (249, 248, 235)


def close(a, b, tol):
    return all(abs(x - y) <= tol for x, y in zip(a, b))


def load(p):
    im = Image.open(p).convert("RGB")
    if im.size != (393, 852):
        im = im.resize((393, 852), Image.LANCZOS)
    return im


def runs(seq, pred, minlen=1):
    out, s = [], None
    for i, v in enumerate(seq):
        if pred(v):
            if s is None:
                s = i
        else:
            if s is not None:
                if i - s >= minlen:
                    out.append((s, i - 1))
                s = None
    if s is not None and len(seq) - s >= minlen:
        out.append((s, len(seq) - 1))
    return out


def main(path, label):
    im = load(path)
    px = im.load()
    W, H = im.size
    print(f"===== {label} : {Path(path).name} =====")

    # ---------- RECORD ROWS ----------
    # a record row = wide band of CREAM then YELLOW side by side
    print("\n-- record rows (cream/yellow horizontal split) --")
    for y in range(440, 800):
        cream = [x for x in range(W) if close(px[x, y], CREAM, 6)]
        yellow = [x for x in range(W) if close(px[x, y], YELLOW, 12)]
        if len(cream) > 30 and len(yellow) > 60:
            print(
                f"   y={y}: cream {min(cream)}..{max(cream)} ({len(cream)}px)  "
                f"yellow {min(yellow)}..{max(yellow)} ({len(yellow)}px)"
            )

    print("\n-- record rows: split boundaries (scan) --")
    for band in [(495, 520), (527, 550), (555, 578), (587, 610), (615, 638),
                 (647, 670), (676, 700), (708, 730), (738, 760)]:
        y = band[0]
        row = [px[x, y] for x in range(W)]
        cr = runs(row, lambda c: close(c, CREAM, 10), 5)
        ye = runs(row, lambda c: close(c, YELLOW, 18), 10)
        if cr or ye:
            print(f"   y={y}: cream={cr} yellow={ye}")

    # ---------- BAR CHART ----------
    print("\n-- chart bars: columns whose pixels are yellow/gradient over a tall run --")
    # chart area roughly y 280..445 in the reference
    for x in range(W):
        col = [px[x, y] for y in range(280, 446)]
        n = sum(1 for c in col if close(c, YELLOW, 45) or close(c, (254, 209, 102), 45)
                or close(c, (230, 211, 112), 45))
        if n > 60:
            # find top / bottom
            ys = [280 + i for i, c in enumerate(col)
                  if close(c, YELLOW, 45) or close(c, (254, 209, 102), 45)
                  or close(c, (230, 211, 112), 45)]
            print(f"   x={x}: n={n} top={min(ys)} bottom={max(ys)}")

    # ---------- VALUE BADGES (38x25 yellow pills) ----------
    print("\n-- badge pills: rows with a run of strong-yellow 25px-tall blocks --")
    for y in range(270, 340):
        row = [px[x, y] for x in range(W)]
        strong = runs(row, lambda c: close(c, (254, 209, 102), 40)
                      or close(c, (240, 228, 135), 12)
                      or close(c, (236, 224, 136), 20), 12)
        if strong:
            print(f"   y={y}: {strong}")

    # ---------- AXIS BASELINE ----------
    print("\n-- baseline: rows with a long wide horizontal yellow span --")
    for y in range(300, 460):
        row = [px[x, y] for x in range(W)]
        long = [r for r in runs(row, lambda c: close(c, YELLOW, 55), 60)]
        if long:
            print(f"   y={y}: {long}")

    # ---------- BOTTOM TAB ----------
    print("\n-- bottom band (y 740..852) row summary --")
    for y in range(740, 852, 4):
        row = [px[x, y] for x in range(W)]
        white = sum(1 for c in row if c[0] > 250 and c[1] > 250 and c[2] > 250)
        blue = sum(1 for c in row if c[2] > 180 and c[0] < 130)
        yellow = sum(1 for c in row if close(c, YELLOW, 50))
        print(f"   y={y}: white={white} blue={blue} yellow={yellow} px[10]={px[10,y]} px[196]={px[196,y]}")

    # ---------- HEADER ----------
    print("\n-- header band (y 0..240) --")
    for y in range(0, 240, 6):
        row = [px[x, y] for x in range(W)]
        print(f"   y={y}: px[5]={px[5,y]} px[100]={px[100,y]} px[196]={px[196,y]} px[300]={px[300,y]} px[388]={px[388,y]}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "FIGMA")
