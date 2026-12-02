#!/usr/bin/env python3
"""校验：从 Figma node JSON 抽取的颜色/坐标，是否与画布渲染像素一致。

方法：在浏览器里加载 canvas PNG，按 Figma 绝对坐标换算到画布像素坐标，
采样若干点的主色并与规格里的 fill 对比。

浏览器 JS：
  var img = new Image(); img.src='/screens/figma_tiles/figma_canvas_zoom100.png';
  await img.decode();
  var c=document.createElement('canvas'); c.width=img.width; c.height=img.height;
  c.getContext('2d').drawImage(img,0,0);
  var g=c.getContext('2d');
  g.getImageData(x,y,1,1).data
"""
import json
import sys
from pathlib import Path

OUT = Path("screens/_struct")
P01 = json.loads((OUT / "page01_screens.json").read_text())


def collect_points(node, acc):
    """收集有实色填充的非 TEXT 节点中心点 + 其颜色。"""
    if node.get("type") in ("FRAME", "RECTANGLE", "VECTOR", "ELLIPSE", "INSTANCE", "GROUP"):
        solid = None
        for f in node.get("fills") or []:
            if f.get("type") == "SOLID":
                solid = f.get("color")
                break
        x, y, w, h = node.get("x"), node.get("y"), node.get("w"), node.get("h")
        if solid and x is not None and w and h and w >= 8 and h >= 8:
            acc.append({
                "x": int(x + w / 2),
                "y": int(y + h / 2),
                "color": solid,
                "name": node.get("name"),
                "w": w, "h": h,
            })
    for c in node.get("children") or []:
        collect_points(c, acc)


def main():
    nid = sys.argv[1] if len(sys.argv) > 1 else "4021:6362"
    s = next((x for x in P01["screens"] if x["id"] == nid), None)
    if not s:
        print("not found")
        return
    pts = []
    collect_points(s["node"], pts)
    # 限制到画板范围内
    bb = s["node"]
    ox, oy = bb.get("x"), bb.get("y")
    pts = [p for p in pts if ox <= p["x"] <= ox + s["w"] and oy <= p["y"] <= oy + s["h"]]
    print(f"{s['name']} ({nid}) origin=({ox},{oy}) → {len(pts)} sample points")
    payload = {"origin": [ox, oy], "points": pts}
    (OUT / f"sample_points_{nid.replace(':', '_')}.json").write_text(
        json.dumps(payload, ensure_ascii=False))
    for p in pts[:10]:
        print(f"  ({p['x']},{p['y']}) {p['color']} {p['name']} {p['w']:.0f}x{p['h']:.0f}")


if __name__ == "__main__":
    main()
