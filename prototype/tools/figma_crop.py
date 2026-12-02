#!/usr/bin/env python3
"""按像素框裁切 PNG（纯标准库）。

用法:
    python3 tools/figma_crop.py <src.png> <dst.png> <x0> <y0> <x1> <y1>
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from pngkit import read_png, write_png  # noqa: E402


def crop_box(src, dst, x0, y0, x1, y1):
    w, h, rgba = read_png(src)
    x0 = max(0, min(x0, w)); x1 = max(0, min(x1, w))
    y0 = max(0, min(y0, h)); y1 = max(0, min(y1, h))
    cw, ch = x1 - x0, y1 - y0
    out = bytearray(cw * ch * 4)
    for y in range(ch):
        s = ((y + y0) * w + x0) * 4
        out[y * cw * 4:(y + 1) * cw * 4] = rgba[s:s + cw * 4]
    write_png(dst, cw, ch, out)
    return cw, ch


if __name__ == "__main__":
    src, dst = sys.argv[1], sys.argv[2]
    x0, y0, x1, y1 = (int(v) for v in sys.argv[3:7])
    cw, ch = crop_box(src, dst, x0, y0, x1, y1)
    print(f"-> {dst} {cw}x{ch}")
