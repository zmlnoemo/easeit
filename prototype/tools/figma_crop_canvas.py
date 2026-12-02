#!/usr/bin/env python3
"""裁出 Figma 编辑器截图中的画布区域。

用法:
    python3 tools/figma_crop_canvas.py <tab.png> <out.png>

画布区域 = 整个窗口减去左侧工具栏/图层面板（CSS 298px）与顶部工具条。
背景色判定为 (15,15,15)（Figma 深色画布）或 (30,30,30)。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from pngkit import read_png, write_png  # noqa: E402

CANVAS_BG = [(15, 15, 15), (30, 30, 30)]


def is_bg(r, g, b):
    return any(abs(r - br) <= 4 and abs(g - bg) <= 4 and abs(b - bb) <= 4
               for br, bg, bb in CANVAS_BG)


def find_canvas_box(w, h, rgba):
    """返回画布区域 (x0, y0, x1, y1)：从左上角起第一片大面积背景。"""
    def px(x, y):
        i = (y * w + x) * 4
        return rgba[i], rgba[i + 1], rgba[i + 2]

    # 水平：从 x=0 起找背景起始
    x0 = None
    for x in range(w):
        r, g, b = px(x, h // 2)
        if is_bg(r, g, b):
            x0 = x
            break
    if x0 is None:
        raise SystemExit("no canvas bg found horizontally")

    # 垂直：从顶部往下（跳过顶部工具条 ~100px）找背景起始
    y0 = None
    for y in range(0, h):
        r, g, b = px(x0 + 20, y)
        if is_bg(r, g, b):
            y0 = y
            break
    if y0 is None:
        raise SystemExit("no canvas bg found vertically")

    # 右/下边界：从 x0 横向找背景结束
    x1 = w
    for x in range(x0, w):
        r, g, b = px(x, y0 + 40)
        if not is_bg(r, g, b):
            x1 = x
            break
    else:
        x1 = w

    y1 = h
    for y in range(y0, h):
        r, g, b = px(x0 + 20, y)
        if not is_bg(r, g, b):
            y1 = y
            break
    else:
        y1 = h

    return x0, y0, x1, y1


def main():
    src, dst = sys.argv[1], sys.argv[2]
    w, h, rgba = read_png(src)
    x0, y0, x1, y1 = find_canvas_box(w, h, rgba)
    print(f"tab {w}x{h} -> canvas ({x0},{y0})-({x1},{y1}) = {x1-x0}x{y1-y0}")

    cw, ch = x1 - x0, y1 - y0
    out = bytearray(cw * ch * 4)
    for y in range(ch):
        s = ((y + y0) * w + x0) * 4
        out[y * cw * 4:(y + 1) * cw * 4] = rgba[s:s + cw * 4]
    write_png(dst, cw, ch, out)
    print(f"-> {dst}")


if __name__ == "__main__":
    main()
