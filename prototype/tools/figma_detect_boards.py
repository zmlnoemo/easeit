#!/usr/bin/env python3
"""在 Figma 画布截图中检测「画板」（FRAME）矩形区域。

用法:
    python3 tools/figma_detect_boards.py <screenshot.png> [--x0 N] [--json out.json]

思路：
    Figma 画板（393×852 手机稿）在截图里是一块浅色矩形，尺寸固定为
    393:852 = 0.4613 的宽高比。用投影法找出所有满足该比例的矩形。
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from pngkit import read_png  # noqa: E402

BG_CANDIDATES = [(15, 15, 15), (30, 30, 30), (245, 245, 245)]
BOARD_CANDIDATES = [(255, 255, 255)]
TARGET_ASPECT = 393 / 852


def main():
    args = sys.argv[1:]
    src = args[0]
    x0_override = None
    json_out = None
    for i, a in enumerate(args):
        if a == "--x0":
            x0_override = int(args[i + 1])
        if a == "--json":
            json_out = args[i + 1]

    w, h, rgba = read_png(src)

    def px(x, y):
        i = (y * w + x) * 4
        return rgba[i], rgba[i + 1], rgba[i + 2]

    def is_bg(r, g, b):
        return any(abs(r - br) <= 8 and abs(g - bg) <= 8 and abs(b - bb) <= 8
                   for br, bg, bb in BG_CANDIDATES)

    # 画布左边界
    if x0_override is not None:
        cx0 = x0_override
    else:
        cx0 = w
        for y in range(200, h - 200, 53):
            x = 0
            while x < w and not is_bg(*px(x, y)):
                x += 1
            if x < cx0:
                cx0 = x
    print(f"image {w}x{h}, canvas x0={cx0}")

    # 前景判定：与画布底色明显不同的像素
    def is_fg(x, y):
        r, g, b = px(x, y)
        return not is_bg(r, g, b)

    # 画板判定：纯白或接近纯白（画板背景是 #FFFFFF，画布是 #F5F5F5）
    def is_board(x, y):
        r, g, b = px(x, y)
        return r >= 252 and g >= 252 and b >= 252

    # 行投影（统计画板白像素）
    rowcnt = []
    for y in range(h):
        c = 0
        for x in range(cx0, w, 2):
            if is_board(x, y):
                c += 1
        rowcnt.append(c)

    # 找内容行区间（允许 <=8px 的间隙）
    bands = []
    y = 0
    gap = 0
    start = None
    while y < h:
        if rowcnt[y] > 2:
            if start is None:
                start = y
            gap = 0
        else:
            if start is not None:
                gap += 1
                if gap > 10:
                    bands.append((start, y - gap))
                    start = None
                    gap = 0
        y += 1
    if start is not None:
        bands.append((start, h))
    print(f"row bands: {bands}")

    boards = []
    for by0, by1 in bands:
        if by1 - by0 < 80:
            continue
        mid = (by0 + by1) // 2
        # 列投影（限制在此行带内）
        colcnt = []
        for x in range(cx0, w):
            c = 0
            for yy in range(by0, by1, 3):
                if is_board(x, yy):
                    c += 1
            colcnt.append((x, c))
        # 找连续前景列段
        segs = []
        s = None
        gapc = 0
        for x, c in colcnt:
            if c > 3:
                if s is None:
                    s = x
                gapc = 0
            else:
                if s is not None:
                    gapc += 1
                    if gapc > 6:
                        segs.append((s, x - gapc))
                        s = None
                        gapc = 0
        if s is not None:
            segs.append((s, w))

        for sx0, sx1 in segs:
            cw = sx1 - sx0
            if cw < 100:
                continue
            # 垂直方向精确边界
            top = bot = None
            for yy in range(by0, by1):
                if is_board((sx0 + sx1) // 2, yy):
                    if top is None:
                        top = yy
                    bot = yy
            if top is None:
                continue
            ch = bot - top + 1
            boards.append({
                "px": sx0, "py": top, "pw": cw, "ph": ch,
                "aspect": round(cw / ch, 4) if ch else 0,
            })

    boards.sort(key=lambda b: (b["py"], b["px"]))
    print(f"-> {len(boards)} regions")
    for b in boards:
        mark = "  <== phone?" if abs(b["aspect"] - TARGET_ASPECT) < 0.03 else ""
        print(f"  x={b['px']:5d} y={b['py']:5d} {b['pw']:5d}x{b['ph']:5d} "
              f"aspect={b['aspect']:.3f}{mark}")

    if json_out:
        Path(json_out).write_text(json.dumps(
            {"w": w, "h": h, "cx0": cx0, "boards": boards},
            ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
