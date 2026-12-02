#!/usr/bin/env python3
"""贪心集合覆盖：挑选最少的截图位置，把所有画板都装进视野。"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from figma_grab import SCALE, load_doc, find_page, collect_boards  # noqa: E402

CANVAS_X0 = 596
VIEW_W = 3328
VIEW_H = 2082
MARGIN = 8


def visible(boards, ox, oy):
    """给定 origin，返回完全在视野内的画板列表。"""
    out = []
    for b in boards:
        sx = ox + b["x"] * SCALE
        sy = oy + b["y"] * SCALE
        if (sx >= CANVAS_X0 + MARGIN and sy >= MARGIN
                and sx + b["w"] * SCALE <= VIEW_W - MARGIN
                and sy + b["h"] * SCALE <= VIEW_H - MARGIN):
            out.append(b)
    return out


def greedy(boards):
    remaining = list(boards)
    shots = []
    while remaining:
        best = None
        # 候选：让每个未覆盖画板的左上角尽量靠近画布左上角
        cands = set()
        for b in remaining:
            cands.add((CANVAS_X0 + MARGIN - b["x"] * SCALE,
                       MARGIN - b["y"] * SCALE))
            # 也可以让画板右下角贴住画布右下角
            cands.add((VIEW_W - MARGIN - (b["x"] + b["w"]) * SCALE,
                       VIEW_H - MARGIN - (b["y"] + b["h"]) * SCALE))
        for ox, oy in cands:
            vis = visible(remaining, ox, oy)
            if best is None or len(vis) > len(best[2]):
                best = (ox, oy, vis)
        ox, oy, vis = best
        if not vis:
            print("!! 无法覆盖剩余画板:", [b["name"] for b in remaining])
            break
        shots.append({"origin": [round(ox, 1), round(oy, 1)],
                      "boards": [b["id"] for b in vis],
                      "names": [b["name"] for b in vis]})
        got = {b["id"] for b in vis}
        remaining = [b for b in remaining if b["id"] not in got]
    return shots


def main():
    doc = load_doc()
    page_name = sys.argv[1] if len(sys.argv) > 1 else "01_高保真产品界面"
    container = sys.argv[2] if len(sys.argv) > 2 and sys.argv[2] != "-" else None
    page = find_page(doc, page_name)
    boards = [b for b in collect_boards(page, container) if b.get("visible", True)]
    shots = greedy(boards)
    print(f"共 {len(boards)} 个画板，需要 {len(shots)} 张截图")
    for i, s in enumerate(shots):
        print(f"[{i}] origin={s['origin']}  ->  {', '.join(s['names'])}")
    Path("/tmp/figma_shots.json").write_text(json.dumps(
        {"page": page_name, "container": container, "scale": SCALE, "shots": shots},
        ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
