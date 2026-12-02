#!/usr/bin/env python3
"""在参考 PNG 与线上截图中定位「左对齐蓝色大标题」「浅蓝圆角块」「卡片」等元素的纵向位置。

用于在没有 Figma MCP 的情况下，从 393x852 参考图反推元素坐标，
再与线上截图的元素 bbox 做数值比对。
"""
import sys
from pathlib import Path

from PIL import Image

REF = Path("/Users/zml/aiwork/easeit/figma-ref")
LIVE = REF / "e2e" / "live"

BLUE = (48, 129, 236)
PALEY = (203, 225, 255)


def norm(p):
    return Image.open(p).convert("RGB").resize((393, 852), Image.LANCZOS)


def near(px, c, tol):
    return abs(px[0] - c[0]) <= tol and abs(px[1] - c[1]) <= tol and abs(px[2] - c[2]) <= tol


def rows(img, color, x0, x1, tol, min_px):
    out = []
    for y in range(852):
        c = 0
        for x in range(x0, x1):
            if near(img.getpixel((x, y)), color, tol):
                c += 1
        out.append(c)
    return out


def bands(counts, min_px):
    out, inb = [], False
    for y, c in enumerate(counts):
        if c >= min_px and not inb:
            s = y; inb = True
        elif c < min_px and inb:
            out.append((s, y - 1)); inb = False
    if inb:
        out.append((s, 851))
    return out


def blue_titles(img):
    """左对齐（x 32-130）的蓝色文字块 → 章节标题"""
    return bands(rows(img, BLUE, 30, 132, 30, 4), 4)


def all_blue_rows(img):
    return bands(rows(img, BLUE, 0, 393, 30, 6), 6)


def pale_blocks(img, min_w=40):
    """找出浅蓝实心圆角块的纵向区间（连续行中蓝像素占比高）"""
    out = []
    for y in range(852):
        c = sum(1 for x in range(393) if near(img.getpixel((x, y)), PALEY, 18))
        out.append(c)
    # 连续区域，宽度>=40 的连续像素块
    res, inb = [], False
    for y, c in enumerate(out):
        if c >= min_w and not inb:
            s = y; inb = True
        elif c < min_w and inb:
            res.append((s, y - 1)); inb = False
    if inb:
        res.append((s, 851))
    # 合并相邻
    merged = []
    for r in res:
        if merged and r[0] - merged[-1][1] <= 4:
            merged[-1] = (merged[-1][0], r[1])
        else:
            merged.append(r)
    return merged


def profile(label, path):
    img = norm(path)
    print(f"\n===== {label}  ({path.name})")
    print(f"  蓝色章节标题(左对齐 x32-132): {blue_titles(img)}")
    print(f"  全部蓝色行区间            : {all_blue_rows(img)}")
    print(f"  浅蓝实心块区间            : {pale_blocks(img)}")


if __name__ == "__main__":
    pairs = [
        ("home_v3_4046-12121.png", "home.png"),
        ("home_4046-11867.png", "home.png"),
        ("home_v2_4046-11993.png", "home.png"),
        ("records_v3_4049-16654_cached.png", "records.png"),
        ("report_4049-15800_cached.png", "report.png"),
        ("render_report_official.png", "report.png"),
        ("assist_4048-14392_cached.png", "assist.png"),
    ]
    for ref, live in pairs:
        if (REF / ref).exists():
            profile("REF ", REF / ref)
        if (LIVE / live).exists():
            profile("LIVE", LIVE / live)
