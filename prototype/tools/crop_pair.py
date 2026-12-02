#!/usr/bin/env python3
"""裁剪 ref / live 的同一区域并横向拼接，便于肉眼比对。"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw

REF = Path("/Users/zml/aiwork/easeit/figma-ref")
LIVE = REF / "e2e" / "live"
OUT = REF / "e2e" / "crop"


def norm(img):
    return img.convert("RGB").resize((393, 852), Image.LANCZOS)


def pair(ref_name, live_name, y0, y1, tag):
    rp, lp = REF / ref_name, LIVE / live_name
    if not rp.exists() or not lp.exists():
        print("SKIP", ref_name, live_name)
        return
    a = norm(Image.open(rp)).crop((0, y0, 393, y1))
    b = norm(Image.open(lp)).crop((0, y0, 393, y1))
    gap = 12
    canvas = Image.new("RGB", (393 * 2 + gap, y1 - y0), (255, 0, 255))
    canvas.paste(a, (0, 0))
    canvas.paste(b, (393 + gap, 0))
    d = ImageDraw.Draw(canvas)
    d.text((4, 4), f"FIGMA {ref_name}", fill=(255, 255, 0))
    d.text((393 + gap + 4, 4), f"LIVE {live_name}", fill=(0, 0, 0))
    p = OUT / f"{tag}.png"
    canvas.save(p)
    print(p)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    pair("home_v3_4046-12121.png", "home.png", 0, 340, "home_top")
    pair("home_v3_4046-12121.png", "home.png", 320, 700, "home_mid")
    pair("home_v3_4046-12121.png", "home.png", 650, 852, "home_bot")
    pair("records_v3_4049-16654_cached.png", "records.png", 0, 460, "records_top")
    pair("records_v3_4049-16654_cached.png", "records.png", 450, 852, "records_bot")
    pair("render_report_official.png", "report.png", 0, 320, "report_top")
    pair("render_report_official.png", "report.png", 300, 852, "report_bot")
    pair("assist_4048-14392_cached.png", "assist.png", 0, 460, "assist_top")
    pair("assist_4048-14392_cached.png", "assist.png", 440, 852, "assist_bot")
