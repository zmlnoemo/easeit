#!/usr/bin/env python3
"""缩放拼图：ref 上半 / live 上半，2x 放大并排。"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw

REF = Path("/Users/zml/aiwork/easeit/figma-ref")
LIVE = REF / "e2e" / "live"
OUT = REF / "e2e" / "zoom"


def norm(img):
    return img.convert("RGB").resize((393, 852), Image.LANCZOS)


def zoom(ref_name, live_name, box, tag, scale=2):
    rp, lp = REF / ref_name, LIVE / live_name
    if not rp.exists() or not lp.exists():
        print("SKIP", ref_name)
        return
    a = norm(Image.open(rp)).crop(box)
    b = norm(Image.open(lp)).crop(box)
    w, h = a.size
    a = a.resize((w * scale, h * scale), Image.LANCZOS)
    b = b.resize((w * scale, h * scale), Image.LANCZOS)
    gap = 16
    canvas = Image.new("RGB", (w * scale * 2 + gap, h * scale), (255, 0, 255))
    canvas.paste(a, (0, 0))
    canvas.paste(b, (w * scale + gap, 0))
    d = ImageDraw.Draw(canvas)
    d.rectangle([0, 0, 60, 14], fill=(255, 255, 0))
    d.rectangle([w * scale + gap, 0, w * scale + gap + 60, 14], fill=(0, 0, 0))
    d.text((4, 3), "FIGMA", fill=(0, 0, 0))
    d.text((w * scale + gap + 4, 3), "LIVE", fill=(255, 255, 255))
    p = OUT / f"{tag}.png"
    canvas.save(p)
    print(p)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    zoom("home_v3_4046-12121.png", "home.png", (0, 0, 393, 200), "h1")
    zoom("home_v3_4046-12121.png", "home.png", (0, 200, 393, 460), "h2")
    zoom("home_v3_4046-12121.png", "home.png", (0, 440, 393, 700), "h3")
    zoom("home_v3_4046-12121.png", "home.png", (0, 660, 393, 852), "h4")
