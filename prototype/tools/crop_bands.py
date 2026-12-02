#!/usr/bin/env python3
"""把大图切成横向条带，便于 OCR（Tesseract 对超大图会内存溢出）。

用法:
    python3 tools/crop_bands.py <src> <outdir> [band_height]
"""
import sys
from pathlib import Path

try:
    from PIL import Image
except ImportError:
    sys.exit("需要 Pillow: pip3 install Pillow")


def main():
    src = Path(sys.argv[1])
    outdir = Path(sys.argv[2])
    band = int(sys.argv[3]) if len(sys.argv) > 3 else 1300
    outdir.mkdir(parents=True, exist_ok=True)

    im = Image.open(src).convert("RGB")
    w, h = im.size
    print(f"src {src}  {w}x{h}  -> bands of {band}px")

    i = 0
    y = 0
    while y < h:
        y2 = min(y + band, h)
        crop = im.crop((0, y, w, y2))
        dst = outdir / f"band_{i:03d}.png"
        crop.save(dst)
        print(f"  band_{i:03d}.png  {crop.size[0]}x{crop.size[1]}  @y={y}")
        y = y2
        i += 1
    print(f"{i} bands -> {outdir}")


if __name__ == "__main__":
    main()
