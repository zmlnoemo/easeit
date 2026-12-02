#!/usr/bin/env python3
"""在 Figma 截图中检测白色画板矩形，并解出 Figma 坐标 <-> 像素 的变换。

用法:
    python3 tools/figma_solve_transform.py <tab.png> [--json out.json]

原理：
    1. 在画布区域（去掉左侧面板）里做 2D 投影，找出连续的白色矩形块（画板）。
    2. 画板在 Figma 里是 393x852；截图里大小 = 393*scale。scale 未知，
       所以先用检测到的矩形尺寸反推 scale。
    3. 用 page01_positions.json 里的 Figma 坐标与检测到的矩形中心做最小二乘
       / 暴力匹配，解出平移 origin。
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from pngkit import read_png  # noqa: E402

STRUCT = Path(__file__).resolve().parent.parent / "screens" / "_struct"
PANEL_CSS = 298  # 左侧面板宽度（CSS px）


def detect_rects(w, h, rgba, x0):
    def px(x, y):
        i = (y * w + x) * 4
        return rgba[i], rgba[i + 1], rgba[i + 2]

    def is_white(x, y):
        r, g, b = px(x, y)
        return r >= 250 and g >= 250 and b >= 250

    # 行投影
    rows = []
    for y in range(h):
        c = 0
        for x in range(x0, w, 2):
            if is_white(x, y):
                c += 1
        rows.append(c)

    bands = []
    y = 0
    gap = 0
    start = None
    while y < h:
        if rows[y] > 3:
            if start is None:
                start = y
            gap = 0
        else:
            if start is not None:
                gap += 1
                if gap > 6:
                    bands.append((start, y - gap))
                    start = None
                    gap = 0
        y += 1
    if start is not None:
        bands.append((start, h))

    rects = []
    for by0, by1 in bands:
        if by1 - by0 < 40:
            continue
        # 列投影（在此行带内）
        cols = []
        for x in range(x0, w):
            c = 0
            for yy in range(by0, by1, 2):
                if is_white(x, yy):
                    c += 1
            cols.append((x, c))
        segs = []
        s = None
        gapc = 0
        for x, c in cols:
            if c > 3:
                if s is None:
                    s = x
                gapc = 0
            else:
                if s is not None:
                    gapc += 1
                    if gapc > 4:
                        segs.append((s, x - gapc))
                        s = None
                        gapc = 0
        if s is not None:
            segs.append((s, w))
        for sx0, sx1 in segs:
            if sx1 - sx0 < 40:
                continue
            # 精确上下边界（取中间列）
            mid = (sx0 + sx1) // 2
            top = bot = None
            for yy in range(by0, by1):
                if is_white(mid, yy):
                    if top is None:
                        top = yy
                    bot = yy
            if top is None:
                continue
            rects.append({"x": sx0, "y": top, "w": sx1 - sx0, "h": bot - top + 1})
    return rects


def main():
    args = sys.argv[1:]
    src = Path(args[0])
    json_out = None
    for i, a in enumerate(args):
        if a == "--json":
            json_out = args[i + 1]

    w, h, rgba = read_png(src)
    x0 = PANEL_CSS * 2
    rects = detect_rects(w, h, rgba, x0)
    print(f"image {w}x{h}, canvas x0={x0}")
    print(f"detected {len(rects)} white rects:")
    for r in sorted(rects, key=lambda d: (d["y"], d["x"])):
        ar = r["w"] / r["h"] if r["h"] else 0
        print(f"  x={r['x']:5d} y={r['y']:5d} {r['w']:5d}x{r['h']:5d} "
              f"aspect={ar:.4f} (393/852={393/852:.4f})")

    if json_out:
        Path(json_out).write_text(json.dumps(
            {"w": w, "h": h, "x0": x0, "rects": rects}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
