#!/usr/bin/env python3
"""从整屏 Figma 截图里定位真机画板（393x852），并解出 origin。

原理
----
画布背景是纯 #F5F5F5，画板是 #FFFFFF 的圆角矩形（带 1px 描边）。
因此沿扫描线把"非背景"像素段找出来就是画板的水平范围；
画板宽度固定 = round(393*scale)，据此配对左右边界得到完整画板。
再用已知 Figma 绝对坐标做投票，解出 origin。
"""
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from pngkit import read_png  # noqa: E402
from figma_grab import load_doc, find_page, collect_boards  # noqa: E402

CANVAS_X0 = 596
SCALE = 1.748
BG_TOL = 3


def is_bg(c):
    return abs(c[0] - 245) <= BG_TOL and abs(c[1] - 245) <= BG_TOL and abs(c[2] - 245) <= BG_TOL


def scan_row(rgba, w, y, x0=596):
    """返回该行上"非背景"区间的 [(x0, x1), ...]。"""
    segs = []
    s = None
    for x in range(x0, w):
        i = (y * w + x) * 4
        c = (rgba[i], rgba[i + 1], rgba[i + 2])
        if not is_bg(c):
            if s is None:
                s = x
        else:
            if s is not None:
                segs.append((s, x - 1))
                s = None
    if s is not None:
        segs.append((s, w - 1))
    return segs


def detect_boards(rgba, w, h, scale=SCALE, x0=CANVAS_X0):
    bw = int(round(393 * scale))
    bh = int(round(852 * scale))
    # 1) 用多行扫描收集竖直边：一条画板的左/右边界在所有行都一致
    left_edges = Counter()
    right_edges = Counter()
    for y in range(0, h, 7):
        for s, e in scan_row(rgba, w, y, x0):
            if e - s < 20:
                continue
            left_edges[s] += 1
            right_edges[e] += 1
    # 2) 配对：右边界 - 左边界 ≈ bw
    lefts = sorted(left_edges)
    rights = sorted(right_edges)
    boards = []
    used = set()
    for l in lefts:
        for r in rights:
            if r - l == bw or r - l == bw - 1:
                if l not in used and right_edges[r] >= 3 and left_edges[l] >= 3:
                    boards.append((l, r))
                    used.add(l)
                break
    # 3) 垂直范围
    out = []
    for l, r in boards:
        mid = (l + r) // 2
        ys = []
        prev_bg = True
        for y in range(h):
            i = (y * w + mid) * 4
            bg = is_bg((rgba[i], rgba[i + 1], rgba[i + 2]))
            if not bg:
                ys.append(y)
        if ys:
            out.append({"x": l, "y": ys[0], "w": r - l + 1, "h": ys[-1] - ys[0] + 1})
    return out


def solve_origin(detected, boards, scale=SCALE):
    vx = Counter()
    vy = Counter()
    for d in detected:
        for b in boards:
            vx[round((d["x"] - b["x"] * scale) / 10) * 10] += 1
            vy[round((d["y"] - b["y"] * scale) / 10) * 10] += 1
    if not vx:
        return None
    ox = vx.most_common(1)[0][0]
    oy = vy.most_common(1)[0][0]
    return ox, oy, vx.most_common(3), vy.most_common(3)


def match_boards(detected, boards, ox, oy, scale=SCALE):
    """把检测到的画板和已知 Figma 画板对应起来。"""
    out = []
    for d in detected:
        fx = (d["x"] - ox) / scale
        fy = (d["y"] - oy) / scale
        best = min(boards, key=lambda b: (b["x"] - fx) ** 2 + (b["y"] - fy) ** 2)
        dist = ((best["x"] - fx) ** 2 + (best["y"] - fy) ** 2) ** 0.5
        out.append({**best, "px": d["x"], "py": d["y"], "dist": round(dist, 1),
                    "pw": d["w"], "ph": d["h"]})
    return out


def main():
    src = Path(sys.argv[1])
    page_name = sys.argv[2] if len(sys.argv) > 2 else "01_高保真产品界面"
    container = sys.argv[3] if len(sys.argv) > 3 and sys.argv[3] != "-" else None
    w, h, rgba = read_png(src)
    doc = load_doc()
    page = find_page(doc, page_name)
    boards = [b for b in collect_boards(page, container) if b.get("visible", True)]
    det = detect_boards(rgba, w, h)
    print(f"{src} {w}x{h}")
    res = solve_origin(det, boards)
    if not res:
        print(f"detected {len(det)} boards but could not solve origin")
        for d in det:
            print(f"  x={d['x']:5d} y={d['y']:5d} {d['w']:5d}x{d['h']:5d}")
        return
    ox, oy, vx, vy = res
    print(f"solved origin=({ox}, {oy}) scale={SCALE}")
    print("  x votes:", vx, "\n  y votes:", vy)
    matched = match_boards(det, boards, ox, oy)
    print(f"matched {len(matched)} boards:")
    for m in sorted(matched, key=lambda d: (d["py"], d["px"])):
        ok = "OK " if m["dist"] < 8 else "?? "
        print(f"  {ok}{m['id']:<14} {m['name']:<14} figma=({m['x']:.0f},{m['y']:.0f}) "
              f"px=({m['px']},{m['py']}) {m['pw']}x{m['ph']} d={m['dist']}")


if __name__ == "__main__":
    main()
