#!/usr/bin/env python3
"""列出 page01 中所有 393x852 屏幕的绝对 Figma 坐标。"""
import json
from pathlib import Path

F = Path("/Users/zml/aiwork/easeit/prototype/screens/_struct/file_full.json")
data = json.loads(F.read_text())
doc = data.get("document", data)


def walk(node, ox=0.0, oy=0.0, parent=""):
    """产出 (node, absolute_x, absolute_y, parent_name)。"""
    bb = node.get("absoluteBoundingBox") or {}
    x = bb.get("x")
    y = bb.get("y")
    if x is None or y is None:
        ab = node.get("absoluteRenderBounds") or {}
        x, y = ab.get("x"), ab.get("y")
    if x is None or y is None:
        x, y = ox, oy
    yield node, x, y, parent
    for c in node.get("children", []) or []:
        yield from walk(c, x, y, node.get("name", parent))


TARGET_PAGE = "4017:11241"
hits = []
for page in doc.get("children", []):
    if page.get("id") != TARGET_PAGE:
        continue
    for node, x, y, parent in walk(page):
        bb = node.get("absoluteBoundingBox") or {}
        w, h = bb.get("width", 0), bb.get("height", 0)
        if abs(w - 393) < 1 and abs(h - 852) < 1:
            hits.append(
                {
                    "id": node.get("id"),
                    "name": node.get("name"),
                    "x": round(x, 1),
                    "y": round(y, 1),
                    "w": w,
                    "h": h,
                    "parent": parent,
                    "visible": node.get("visible", True),
                }
            )

hits.sort(key=lambda d: (d["y"], d["x"]))
for hh in hits:
    print(f"{hh['id']:>12}  {hh['x']:>9.1f} {hh['y']:>9.1f}  {hh['w']:.0f}x{hh['h']:.0f}  {hh['name']!r}  parent={hh['parent']!r}")
print(f"\ntotal={len(hits)}")
Path("/Users/zml/aiwork/easeit/prototype/screens/_struct/page01_positions.json").write_text(
    json.dumps(hits, ensure_ascii=False, indent=1)
)
