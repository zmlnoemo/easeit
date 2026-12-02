#!/usr/bin/env python3
"""从整屏 Figma 截图中定位被选中的画板（蓝色选中描边）并裁出。

Figma 选中画板时会在边缘画 2px 蓝色描边 (69,151,248)。
策略：
  1. 找出所有长度 >= MIN_RUN 的蓝色竖直连续段；
  2. 取"成对"的两条竖直段作为左/右边界（板左右描边最长且互相平行）；
  3. 在左右边界之间找出横跨全宽的蓝色水平线，取最上面与最下面的一对，
     且要求长宽比 ≈ 393:852；
  4. 裁出该矩形。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from pngkit import read_png, write_png  # noqa: E402

SEL_RGB = (69, 151, 248)
TOL = 45
CANVAS_X0 = 596
MIN_RUN = 100         # 描边直线段最小长度
MIN_SPAN = 0.90       # 水平线需覆盖板宽的最小比例
ASPECT = 393 / 852


def is_sel(rgba, w, x, y):
    i = (y * w + x) * 4
    return (abs(rgba[i] - SEL_RGB[0]) <= TOL
            and abs(rgba[i + 1] - SEL_RGB[1]) <= TOL
            and abs(rgba[i + 2] - SEL_RGB[2]) <= TOL)


def h_runs(rgba, w, h, x0, min_run=MIN_RUN):
    """返回 [(y, x_start, x_end), ...] 水平连续段（完整段）。"""
    out = []
    for y in range(h):
        x = x0
        while x < w:
            if is_sel(rgba, w, x, y):
                s = x
                while x < w and is_sel(rgba, w, x, y):
                    x += 1
                if x - s >= min_run:
                    out.append((y, s, x - 1))
            else:
                x += 1
    return out


def v_runs(rgba, w, h, x0, min_run=MIN_RUN):
    """返回 [(x, y_start, y_end), ...] 竖直连续段（完整段）。"""
    out = []
    for x in range(x0, w):
        y = 0
        while y < h:
            if is_sel(rgba, w, x, y):
                s = y
                while y < h and is_sel(rgba, w, x, y):
                    y += 1
                if y - s >= min_run:
                    out.append((x, s, y - 1))
            else:
                y += 1
    return out


def _merge_runs(runs, gap=4):
    """把相邻/重叠的同向连续段合并成条带 [(x0, x1, y0, y1), ...]。

    只合并列距 <= gap 的段，避免把板的左右两条描边并成一条。
    """
    if not runs:
        return []
    runs = sorted(runs)
    bands = []
    for x, y0, y1 in runs:
        placed = False
        for b in bands:
            if x <= b[1] + gap and not (y1 < b[2] - 2 or y0 > b[3] + 2):
                b[0] = min(b[0], x)
                b[1] = max(b[1], x)
                b[2] = min(b[2], y0)
                b[3] = max(b[3], y1)
                placed = True
                break
        if not placed:
            bands.append([x, x, y0, y1])
    return [tuple(b) for b in bands]


def _row_span(rgba, w, y, x0, x1, min_run=MIN_RUN):
    """在第 y 行返回 [(start, end), ...] 蓝色连续段。"""
    out = []
    x = x0
    while x <= x1:
        if is_sel(rgba, w, x, y):
            s = x
            while x <= x1 and is_sel(rgba, w, x, y):
                x += 1
            if x - s >= min_run:
                out.append((s, x - 1))
        else:
            x += 1
    return out


def _column_profile(rgba, w, h, x0=CANVAS_X0):
    """每列的蓝色像素数量（用于定位板左右描边）。"""
    counts = [0] * w
    for x in range(x0, w):
        c = 0
        for y in range(h):
            if is_sel(rgba, w, x, y):
                c += 1
        counts[x] = c
    return counts


def _row_profile(rgba, w, h, x0, x1):
    """在 [x0,x1] 内每行的蓝色像素数量。"""
    counts = [0] * h
    for y in range(h):
        c = 0
        for x in range(x0, x1 + 1):
            if is_sel(rgba, w, x, y):
                c += 1
        counts[y] = c
    return counts


def find_selection(rgba, w, h, x0=CANVAS_X0, aspect=ASPECT):
    """返回 (left, top, right, bottom)，即选中画板描边的外沿。

    1. 统计每列蓝像素数，取最多的一批列作为板的左右描边；
    2. 在左右边界之间统计每行蓝像素数，取贯穿全宽的上下描边行；
    3. 用 393:852 的长宽比校验。
    """
    colcnt = _column_profile(rgba, w, h, x0)
    top_cols = sorted(range(x0, w), key=lambda x: -colcnt[x])[:60]

    edges = []
    for x in top_cols:
        if colcnt[x] < h * 0.5:
            break
        if all(abs(x - e) > 50 for e in edges):
            edges.append(x)
        if len(edges) >= 6:
            break
    if len(edges) < 2:
        return None

    best = None
    for i, lx in enumerate(edges):
        for rx in edges[i + 1:]:
            if rx - lx < 200:
                continue
            width = rx - lx + 1
            rowcnt = _row_profile(rgba, w, h, lx, rx)
            rows = [y for y in range(h) if rowcnt[y] >= width * MIN_SPAN]
            if len(rows) < 2:
                continue
            top, bot = rows[0], rows[-1]
            height = bot - top + 1
            ar = width / height
            if abs(ar - aspect) / aspect > 0.06:
                continue
            score = abs(ar - aspect)
            if best is None or score < best[0]:
                best = (score, lx, top, rx, bot)

    if best is None:
        return None
    _, lx, top, rx, bot = best
    return lx, top, rx, bot


def crop(rgba, w, sx, sy, sw, sh):
    out = bytearray(sw * sh * 4)
    for y in range(sh):
        s = ((y + sy) * w + sx) * 4
        out[y * sw * 4:(y + 1) * sw * 4] = rgba[s:s + sw * 4]
    return out


def main():
    src = Path(sys.argv[1])
    dst = Path(sys.argv[2]) if len(sys.argv) > 2 else None
    w, h, rgba = read_png(src)
    box = find_selection(rgba, w, h)
    if not box:
        print("selection outline not found")
        return
    x0, y0, x1, y1 = box
    sw, sh = x1 - x0 + 1, y1 - y0 + 1
    print(f"selection bbox = ({x0},{y0})-({x1},{y1})  {sw}x{sh} "
          f"aspect={sw / sh:.4f} (393/852={ASPECT:.4f})")
    if dst:
        write_png(dst, sw, sh, crop(rgba, w, x0, y0, sw, sh))
        print(f"-> {dst} {sw}x{sh}")


if __name__ == "__main__":
    main()
