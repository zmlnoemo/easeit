#!/usr/bin/env python3
"""把指定 Figma 画板导出为「布局摘要」：每个直接子层的 x/y/w/h + 文本 + 样式。

这比完整图层树更紧凑，适合直接翻译成 CSS。

用法:
    python3 tools/figma_layout.py 4021:6362
"""
import json
import sys
from pathlib import Path

OUT = Path("screens/_struct")
P01 = json.loads((OUT / "page01_screens.json").read_text())
BY_ID = {s["id"]: s for s in P01["screens"]}


def rel(node, ox, oy):
    """返回相对画板原点的坐标；Figma 的 absoluteBoundingBox 是画布绝对坐标。"""
    x = node.get("x")
    y = node.get("y")
    return (None if x is None else x - ox, None if y is None else y - oy)


def find_texts(node, depth=0, out=None):
    out = out if out is not None else []
    if node.get("type") == "TEXT":
        out.append((depth, node))
    for c in node.get("children") or []:
        find_texts(c, depth + 1, out)
    return out


def main():
    nid = sys.argv[1]
    s = BY_ID.get(nid)
    if not s:
        print("not found:", nid)
        print("available:", list(BY_ID))
        return
    root = s["node"]
    # 画板原点在 Figma 坐标里通常非 0；用最外层子节点推断
    kids = root.get("children") or []
    ox = min((k["x"] for k in kids if k.get("x") is not None), default=0)
    oy = min((k["y"] for k in kids if k.get("y") is not None), default=0)

    print(f"=== {s['name']}  ({nid})  {s['w']}x{s['h']}  origin=({ox:.0f},{oy:.0f}) ===\n")

    # 文本按 y 排序，输出相对坐标
    texts = find_texts(root)
    texts.sort(key=lambda t: ((t[1].get("y") or 0), (t[1].get("x") or 0)))
    print("--- 文本（按视觉顺序） ---")
    for depth, t in texts:
        rx, ry = rel(t, ox, oy)
        fill = ""
        for f in t.get("fills") or []:
            if f.get("type") == "SOLID":
                fill = f.get("color") or ""
        print(f"  ({rx:7.1f},{ry:7.1f}) {t.get('fontSize') or '-':>5}px/"
              f"{t.get('fontWeight') or '-':>3} {t.get('fontFamily') or '-':<12} "
              f"{fill:<9} {(t.get('text') or '').replace(chr(10), ' / ')}")

    print("\n--- 顶层图层 ---")
    for k in kids:
        rx, ry = rel(k, ox, oy)
        print(f"  ({rx:7.1f},{ry:7.1f}) {k['w'] or 0:6.1f}×{k['h'] or 0:<6.1f} "
              f"{k['type']:<10} {k.get('name')}")


if __name__ == "__main__":
    main()
