#!/usr/bin/env python3
"""Figma Page 01 真实截图抓取 —— 编排说明

完整流程（每个画板一次）：
  1. 浏览器里 location.replace('...&node-id=<node>')  → 整页加载，
     Figma 自动切到 01_高保真产品界面 页并选中该画板；
  2. 按 Shift+2（zoom to selection）→ 画板充满视口；
  3. CDP Page.captureScreenshot 抓整屏；
  4. tools/figma_selection_crop.py 用蓝色选中描边定位画板边界并裁出 PNG。

调用方式：
    python3 tools/figma_grab.py --list
    python3 tools/figma_grab.py --crop <src.png> <outdir> <node>
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from figma_selection_crop import find_selection, crop  # noqa: E402
from pngkit import read_png, write_png  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
STRUCT = ROOT / "screens" / "_struct"
LIVE = STRUCT / "page01_nodes_live.json"


def load_boards():
    data = json.loads(LIVE.read_text())
    return data["boards"]


def main():
    args = sys.argv[1:]
    if not args or args[0] == "--list":
        for b in load_boards():
            print(f"{b['node']:<14} {b['name']:<16} ({b['x']}, {b['y']})")
        return

    if args[0] == "--crop":
        src, outdir, node = Path(args[1]), Path(args[2]), args[3]
        board = next((b for b in load_boards() if b["node"] == node), None)
        if not board:
            print(f"unknown node {node}")
            return
        w, h, rgba = read_png(src)
        box = find_selection(rgba, w, h)
        if not box:
            print(f"  !! {board['name']} ({node}) selection not found")
            return
        x0, y0, x1, y1 = box
        sw, sh = x1 - x0 + 1, y1 - y0 + 1
        outdir = Path(outdir)
        outdir.mkdir(parents=True, exist_ok=True)
        dst = outdir / f"{node.replace(':', '_')}_{board['name']}.png"
        write_png(dst, sw, sh, crop(rgba, w, x0, y0, sw, sh))
        print(f"  ok {dst.name:<28} {sw}x{sh} aspect={sw / sh:.4f}  {board['name']}")


if __name__ == "__main__":
    main()
