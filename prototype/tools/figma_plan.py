#!/usr/bin/env python3
"""规划抓取路径：算出每个画板需要的画布 origin 快照位置。"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from figma_grab import SCALE, WHEEL_PX, load_doc, find_page, collect_boards  # noqa: E402

CANVAS_X0 = 596
VIEW_W = 3328
VIEW_H = 2082


def plan(boards, page_filter=None):
    """贪心覆盖：从左上开始，每次右移/下移一屏。"""
    bw = max(b["w"] for b in boards)
    bh = max(b["h"] for b in boards)
    px_w = bw * SCALE
    px_h = bh * SCALE
    step_x = VIEW_W - CANVAS_X0 - px_w - 20
    step_y = VIEW_H - px_h - 20

    xs = sorted(b["x"] for b in boards)
    ys = sorted(b["y"] for b in boards)

    cols = []
    cur = xs[0]
    while True:
        cols.append(cur)
        nxt = cur + step_x / SCALE
        if nxt > xs[-1]:
            break
        cur = nxt
    rows = []
    cur = ys[0]
    while True:
        rows.append(cur)
        nxt = cur + step_y / SCALE
        if nxt > ys[-1]:
            break
        cur = nxt

    print(f"board {bw}x{bh} -> {px_w:.0f}x{px_h:.0f}px  step=({step_x/SCALE:.0f},{step_y/SCALE:.0f}) units")
    print(f"cols={len(cols)} rows={len(rows)} total={len(cols)*len(rows)}")
    shots = []
    for r in rows:
        for c in cols:
            # origin 让 (c, r) 落在画布左上角内
            ox = CANVAS_X0 + 10 - c * SCALE
            oy = 10 - r * SCALE
            shots.append((ox, oy, c, r))
            print(f"  origin=({ox:9.1f},{oy:9.1f})  topleft=({c:.0f},{r:.0f})")
    return shots


def main():
    doc = load_doc()
    page_name = sys.argv[1] if len(sys.argv) > 1 else "01_高保真产品界面"
    container = sys.argv[2] if len(sys.argv) > 2 and sys.argv[2] != "-" else None
    page = find_page(doc, page_name)
    boards = collect_boards(page, container)
    # 过滤不可见
    boards = [b for b in boards if b.get("visible", True)]
    print("boards:")
    for b in boards:
        print(f"  {b['id']:<14} {b['name']:<14} ({b['x']:.0f},{b['y']:.0f})")
    plan(boards)


if __name__ == "__main__":
    main()
