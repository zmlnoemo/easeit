#!/usr/bin/env python3
"""通用 Figma 画板裁切器：支持任意尺寸/宽高比的节点。

原理：Figma 选中节点时会在边缘画蓝色描边（主选中 (69,151,248)，
组件集描边 (71,128,229) 等）。
  1. 一次性生成蓝色像素掩膜；
  2. 统计每列 / 每行的蓝像素数 → 定位描边；
  3. 用期望宽高比或期望像素尺寸校验，避免误匹配板内蓝色元素。

用法:
  figma_crop_any.py <整屏截图.png> [输出.png] [宽高比] [--wh W H] [--union]
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from pngkit import read_png, write_png  # noqa: E402

CANVAS_X0 = 596
MIN_SPAN = 0.90       # 水平线需覆盖板宽的最小比例
ASPECT_TOL = 0.05     # 宽高比允许误差

# Figma 在不同上下文使用不同选中蓝，统一按"蓝色系"判定。
BLUE_RANGES = (
    ((55, 105), (115, 170), (195, 255)),    # (69,151,248) 主选中蓝
    ((55, 100), (100, 155), (195, 250)),    # (71,128,229) 组件集描边
    ((40, 95), (95, 150), (190, 255)),      # 偏紫蓝
)


def blue_mask(rgba, w, h):
    """生成布尔掩膜（bytearray，1=蓝色像素）。"""
    mask = bytearray(w * h)
    for i in range(0, w * h * 4, 4):
        r = rgba[i]
        g = rgba[i + 1]
        b = rgba[i + 2]
        for (r0, r1), (g0, g1), (b0, b1) in BLUE_RANGES:
            if r0 <= r <= r1 and g0 <= g <= g1 and b0 <= b <= b1:
                mask[i >> 2] = 1
                break
    return mask


def _col_profile(mask, w, h, x0):
    """每列的蓝像素数量。"""
    counts = [0] * w
    for y in range(h):
        row = y * w
        for x in range(x0, w):
            if mask[row + x]:
                counts[x] += 1
    return counts


def _row_profile(mask, w, h, x0, x1):
    """在 [x0,x1] 内每行的蓝像素数量（用切片 count 加速）。"""
    counts = [0] * h
    for y in range(h):
        counts[y] = mask[y * w + x0:y * w + x1 + 1].count(1)
    return counts


def find_selection(mask, w, h, x0=CANVAS_X0, aspect=None, span=MIN_SPAN,
                   tol=ASPECT_TOL, expected_wh=None):
    """返回 (left, top, right, bottom)。"""
    colcnt = _col_profile(mask, w, h, x0)
    top_cols = sorted(range(x0, w), key=lambda x: -colcnt[x])[:120]

    edges = []
    for x in top_cols:
        if colcnt[x] < 12:
            break
        if all(abs(x - e) > 4 for e in edges):
            edges.append(x)
        if len(edges) >= 40:
            break
    if len(edges) < 2:
        return None
    edges.sort()

    best = None
    for i, lx in enumerate(edges):
        for rx in edges[i + 1:i + 26]:
            if rx <= lx:
                continue
            width = rx - lx + 1
            if width < 40:
                continue
            rowcnt = _row_profile(mask, w, h, lx, rx)
            rows = [y for y in range(h) if rowcnt[y] >= width * span]
            if len(rows) < 2:
                continue
            top, bot = rows[0], rows[-1]
            height = bot - top + 1
            ar = width / height

            if expected_wh is not None:
                ew, eh = expected_wh
                err = (abs(width - ew) / max(ew, 1)
                       + abs(height - eh) / max(eh, 1))
                if err > 0.10:
                    continue
                score = err
            else:
                if aspect is not None:
                    if abs(ar - aspect) / aspect > tol:
                        continue
                score = abs(ar - aspect) if aspect is not None else 0.0
            if best is None or score < best[0]:
                best = (score, lx, top, rx, bot)

    if best is None:
        return None
    _, lx, top, rx, bot = best
    return lx, top, rx, bot


def find_blue_boxes(mask, w, h, x0=CANVAS_X0, min_side=40):
    """找出所有蓝色描边矩形（多个独立选中框）。"""
    colcnt = _col_profile(mask, w, h, x0)
    edges = []
    for x in sorted(range(x0, w), key=lambda x: -colcnt[x])[:200]:
        if colcnt[x] < h * 0.12:
            continue
        if all(abs(x - e) > 6 for e in edges):
            edges.append(x)
    edges.sort()

    boxes = []
    for i, lx in enumerate(edges):
        for rx in edges[i + 1:i + 12]:
            width = rx - lx + 1
            if width < min_side:
                continue
            rowcnt = _row_profile(mask, w, h, lx, rx)
            rows = [y for y in range(h) if rowcnt[y] >= width * 0.92]
            if len(rows) < 2:
                continue
            top, bot = rows[0], rows[-1]
            if bot - top + 1 < min_side:
                continue
            boxes.append((lx, top, rx, bot))
            break
    boxes.sort(key=lambda b: -(b[2] - b[0]) * (b[3] - b[1]))
    kept = []
    for b in boxes:
        if any(b[0] >= k[0] - 3 and b[1] >= k[1] - 3
               and b[2] <= k[2] + 3 and b[3] <= k[3] + 3 for k in kept):
            continue
        kept.append(b)
    return kept


def crop(rgba, w, sx, sy, sw, sh):
    out = bytearray(sw * sh * 4)
    for y in range(sh):
        s = ((y + sy) * w + sx) * 4
        out[y * sw * 4:(y + 1) * sw * 4] = rgba[s:s + sw * 4]
    return out


def crop_to(src, dst, aspect=None, span=MIN_SPAN, expected_wh=None,
            tol=ASPECT_TOL, union=False):
    """从整屏截图裁出选中画板。"""
    w, h, rgba = read_png(src)
    mask = blue_mask(rgba, w, h)
    if union:
        boxes = find_blue_boxes(mask, w, h)
        if not boxes:
            return None
        x0 = min(b[0] for b in boxes)
        y0 = min(b[1] for b in boxes)
        x1 = max(b[2] for b in boxes)
        y1 = max(b[3] for b in boxes)
    else:
        box = find_selection(mask, w, h, aspect=aspect, span=span,
                             expected_wh=expected_wh, tol=tol)
        if not box:
            return None
        x0, y0, x1, y1 = box
    sw, sh = x1 - x0 + 1, y1 - y0 + 1
    if dst:
        write_png(dst, sw, sh, crop(rgba, w, x0, y0, sw, sh))
    return (x0, y0, x1, y1, sw, sh)


def main():
    if len(sys.argv) < 2:
        print("用法: figma_crop_any.py <截图.png> [输出.png] [宽高比] [--wh W H] [--union]")
        return
    src = Path(sys.argv[1])
    dst = Path(sys.argv[2]) if len(sys.argv) > 2 else None
    aspect = float(sys.argv[3]) if len(sys.argv) > 3 and not sys.argv[3].startswith("--") else None
    expected_wh = None
    union = "--union" in sys.argv
    if "--wh" in sys.argv:
        i = sys.argv.index("--wh")
        expected_wh = (float(sys.argv[i + 1]), float(sys.argv[i + 2]))
    res = crop_to(src, dst, aspect=aspect, expected_wh=expected_wh, union=union)
    if not res:
        print("selection outline not found")
        return
    x0, y0, x1, y1, sw, sh = res
    print(f"selection bbox = ({x0},{y0})-({x1},{y1})  {sw}x{sh} aspect={sw / sh:.4f}")
    if dst:
        print(f"-> {dst} {sw}x{sh}")


if __name__ == "__main__":
    main()
