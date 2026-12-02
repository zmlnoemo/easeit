#!/usr/bin/env python3
"""采样参考 PNG 与线上截图的关键像素列，定位背景/色块差异。"""
from pathlib import Path

from PIL import Image

REF = Path("/Users/zml/aiwork/easeit/figma-ref")
LIVE = REF / "e2e" / "live"


def norm(p):
    return Image.open(p).convert("RGB").resize((393, 852), Image.LANCZOS)


def col(img, x, ys):
    return [(y, img.getpixel((x, y))) for y in ys]


def cmp(ref, live, xs, ys, label):
    a, b = norm(REF / ref), norm(LIVE / live)
    print(f"\n### {label}  ref={ref} live={live}")
    print(f"{'y':>5} {'x':>4}  REF                LIVE")
    for y in ys:
        for x in xs:
            pa, pb = a.getpixel((x, y)), b.getpixel((x, y))
            flag = "  <<<" if sum(abs(i - j) for i, j in zip(pa, pb)) > 60 else ""
            print(f"{y:>5} {x:>4}  {str(pa):<18} {str(pb):<18}{flag}")
        print()


if __name__ == "__main__":
    cmp("home_v3_4046-12121.png", "home.png", [196], range(0, 360, 20), "HOME 背景纵向")
    cmp("home_v3_4046-12121.png", "home.png", [196], range(460, 800, 20), "HOME 下半背景")
