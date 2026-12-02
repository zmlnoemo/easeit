#!/usr/bin/env python3
"""按颜色带在参考 PNG 与线上截图中定位元素的纵向位置，做精确对齐。

对每张图计算每行的「特征色像素数」：
  BLUE   #3081EC  蓝色标题/强调
  DARK   #333333  深色正文
  PALEY  #CBE1FF  浅蓝卡片底
  YELLOW #F0E487  雷达/标签黄
然后输出各色带的 [y0, y1] 区间，便于逐元素对比。
"""
import sys
from pathlib import Path

from PIL import Image

REF = Path("/Users/zml/aiwork/easeit/figma-ref")
LIVE = REF / "e2e" / "live"

COLORS = {
    "BLUE": (48, 129, 236),
    "PALEY": (203, 225, 255),
    "YELLOW": (240, 228, 135),
}


def bands(path, color, tol=26, min_px=3):
    img = Image.open(path).convert("RGB").resize((393, 852), Image.LANCZOS)
    px = img.load()
    r, g, b = color
    rows = []
    for y in range(852):
        c = 0
        for x in range(393):
            R, G, B = px[x, y]
            if abs(R - r) <= tol and abs(G - g) <= tol and abs(B - b) <= tol:
                c += 1
        rows.append(c)
    out = []
    inb = False
    for y, c in enumerate(rows):
        if c >= min_px and not inb:
            start, peak, tot = y, c, c
            inb = True
        elif c >= min_px:
            peak = max(peak, c)
            tot += c
        elif inb:
            out.append((start, y - 1, peak))
            inb = False
    if inb:
        out.append((start, 851, peak))
    return out


def report(ref, live, tags):
    print(f"\n===== REF {ref}  vs  LIVE {live}")
    for name, col in COLORS.items():
        rb = bands(REF / ref, col)
        lb = bands(LIVE / live, col)
        print(f"  -- {name}")
        print(f"     REF : {rb}")
        print(f"     LIVE: {lb}")
    if tags:
        print("  -- custom")
        for fn in tags:
            rb = bands(REF / ref, fn, tol=40, min_px=4)
            lb = bands(LIVE / live, fn, tol=40, min_px=4)
            print(f"     {fn} REF : {rb}")
            print(f"     {fn} LIVE: {lb}")


if __name__ == "__main__":
    report("home_v3_4046-12121.png", "home.png", None)
    report("records_v3_4049-16654_cached.png", "records.png", None)
    report("render_report_official.png", "report.png", None)
