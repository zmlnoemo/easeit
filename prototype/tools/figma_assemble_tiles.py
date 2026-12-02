#!/usr/bin/env python3
"""从 Figma 编辑器导出的 canvas tile 重组为整屏截图。

Figma WebGL canvas 按 1024x1024 (或 2048) 网格切 tile，
每个 tile 对应画布上一块矩形区域。我们通过 CDP 拿到 tile 的
网络 URL（含 /img/<hash>），并同时记录其在画布上的像素位置。

本脚本读取 tiles.json（由浏览器侧脚本生成），用 Pillow 拼成整屏图。

依赖: Pillow
"""
import json
import sys
from pathlib import Path

try:
    from PIL import Image
except ImportError:
    sys.exit("需要 Pillow: pip3 install Pillow")


def assemble(meta_file, out_png):
    meta = json.loads(Path(meta_file).read_text())
    tiles = meta.get("tiles") or []
    if not tiles:
        raise SystemExit("no tiles in meta")

    imgs = []
    for t in tiles:
        p = Path(t["file"])
        if not p.exists():
            print("  missing", p)
            continue
        im = Image.open(p).convert("RGB")
        imgs.append((t["x"], t["y"], im))

    if not imgs:
        raise SystemExit("no images")

    minx = min(x for x, _, _ in imgs)
    miny = min(y for x, y, _ in imgs)
    maxx = max(x + im.width for x, _, im in imgs)
    maxy = max(y + im.height for _, y, im in imgs)

    canvas = Image.new("RGB", (maxx - minx, maxy - miny), (255, 255, 255))
    for x, y, im in imgs:
        canvas.paste(im, (x - minx, y - miny))
    canvas.save(out_png)
    print(f"  -> {out_png}  {canvas.width}x{canvas.height}")
    return canvas


if __name__ == "__main__":
    assemble(sys.argv[1], sys.argv[2])
