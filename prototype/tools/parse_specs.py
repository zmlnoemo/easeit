#!/usr/bin/env python3
"""离线解析 Figma 缓存 → 生成可直接用于重建的 specs。
支持：
  - 递归展开 INSTANCE（合并 component 定义的样式，instance 自身的 overrides 优先）
  - 按「画板」组织，输出相对坐标
  - 提取文本 / 填充 / 描边 / 圆角 / 阴影 / 字号 / 字重 / 字间距 / 对齐
"""
import json
from pathlib import Path

CACHE = Path("screens/_struct/file_full.json")
OUT = Path("screens/_struct/specs.json")

SCREENS = {
    "1213:1809": "P1_主页面",
    "1041:2084": "P1a_定义社交",
    "1362:2768": "P1a2_定义社交1",
    "1143:1469": "P4_实战_无辅助",
    "1207:1095": "P4_实战_有辅助",
    "1202:1090": "P2_模拟训练",
    "1273:1703": "P3_评估报告",
    "1206:1094": "P3_辐射图",
    "1288:1437": "P3_报告详情",
    "1193:1877": "P5_复盘A",
    "1198:2273": "P5_复盘B",
    "1208:1178": "P1_模块273",
    "1261:3330": "P1_模块285",
    "1208:1277": "P1_模块275",
    "1057:1613": "P1_Frame66",
    "1028:1302": "P1_Frame65",
    "84:758": "组件_Frame59",
    "1254:1171": "组件_Frame286",
}


def hexc(c, opacity=None):
    if not c:
        return None
    h = "#%02X%02X%02X" % (
        round(c.get("r", 0) * 255),
        round(c.get("g", 0) * 255),
        round(c.get("b", 0) * 255),
    )
    if opacity is not None and opacity < 1:
        h += f"{round(opacity * 255):02X}"
    return h


def fill_of(n):
    for f in n.get("fills") or []:
        if f.get("visible") is False:
            continue
        if f.get("type") == "SOLID":
            return hexc(f.get("color"), f.get("opacity", 1))
        if f.get("type") == "GRADIENT_LINEAR":
            st = f.get("gradientStops") or []
            if st:
                return "linear-gradient(" + ", ".join(
                    f"{hexc(s.get('color'))} {round(s.get('position',0)*100)}%" for s in st) + ")"
    return None


def stroke_of(n):
    for s in n.get("strokes") or []:
        if s.get("visible") is False:
            continue
        if s.get("type") == "SOLID":
            return hexc(s.get("color"), s.get("opacity", 1))
    return None


def radius_of(n):
    r = n.get("cornerRadius")
    if isinstance(r, (int, float)):
        return r
    rr = n.get("rectangleCornerRadii")
    if rr:
        return rr
    return None


class Parser:
    def __init__(self, data):
        self.data = data
        self.components = data.get("components", {})
        self.index = {}
        self._build(data.get("document", {}))

    def _build(self, n):
        self.index[n.get("id")] = n
        for c in n.get("children") or []:
            self._build(c)

    def component(self, cid):
        return self.components.get(cid)

    def walk(self, n, ox, oy, depth=0):
        if depth > 16:
            return None
        bb = n.get("absoluteBoundingBox") or {}
        t = n.get("type")
        x = (bb.get("x") or 0) - ox
        y = (bb.get("y") or 0) - oy
        item = {
            "id": n.get("id"), "t": t, "n": n.get("name"),
            "x": round(x, 1), "y": round(y, 1),
            "w": round(bb.get("width") or 0, 1), "h": round(bb.get("height") or 0, 1),
        }

        # 实例展开：合并 component 的样式
        cid = n.get("componentId")
        if cid:
            comp = self.component(cid)
            if comp:
                item["cid"] = cid
                # component 里的子节点覆盖 instance 的 overrides
                comp_children = comp.get("children") or []
                inst_children = n.get("children") or []
                inst_by_id = {c.get("id"): c for c in inst_children}
                # instance 子节点的 componentId 与 component 子节点对应
                merged_kids = []
                comp_map = {c.get("id"): c for c in comp_children}
                for c in inst_children:
                    cc = comp_map.get(c.get("componentId"))
                    merged_kids.append(self.walk(c, ox, oy, depth + 1))
                for c in comp_children:
                    if c.get("id") not in {k.get("id") for k in inst_children}:
                        merged_kids.append(self.walk(c, ox, oy, depth + 1))
                if merged_kids:
                    item["kids"] = [k for k in merged_kids if k]

        if t == "TEXT":
            item["text"] = n.get("characters")
            st = n.get("style") or {}
            item["fs"] = st.get("fontSize")
            item["fw"] = st.get("fontWeight")
            item["ff"] = st.get("fontFamily")
            item["lh"] = st.get("lineHeightPx")
            item["ls"] = st.get("letterSpacing")
            item["al"] = st.get("textAlignHorizontal")
            item["va"] = st.get("textAlignVertical")
            item["auto"] = st.get("textAutoResize")
        if t in ("FRAME", "COMPONENT", "INSTANCE", "GROUP", "RECTANGLE", "VECTOR",
                 "ELLIPSE", "LINE", "STAR", "POLYGON"):
            item["fill"] = fill_of(n)
            item["stroke"] = stroke_of(n)
            if n.get("strokeWeight"):
                item["sw"] = n["strokeWeight"]
            item["r"] = radius_of(n)
            if n.get("opacity", 1) != 1:
                item["op"] = n["opacity"]
            for e in n.get("effects") or []:
                if e.get("type") == "DROP_SHADOW" and e.get("visible") is not False:
                    item["sh"] = {
                        "x": round((e.get("offset") or {}).get("x", 0), 1),
                        "y": round((e.get("offset") or {}).get("y", 0), 1),
                        "b": round(e.get("radius") or 0, 1),
                        "c": hexc(e.get("color"), (e.get("color") or {}).get("a")),
                    }
                elif e.get("type") == "LAYER_BLUR" and e.get("visible") is not False:
                    item["blur"] = round(e.get("radius") or 0, 1)

        kids = n.get("children") or []
        if kids and "kids" not in item:
            item["kids"] = []
            for k in kids:
                kk = self.walk(k, ox, oy, depth + 1)
                if kk:
                    item["kids"].append(kk)
        return item


def collect_text(node, acc):
    if node.get("t") == "TEXT" and (node.get("text") or "").strip():
        acc.append(node)
    for k in node.get("kids") or []:
        collect_text(k, acc)


def main():
    data = json.loads(CACHE.read_text())
    p = Parser(data)
    specs = {}
    for nid, name in SCREENS.items():
        n = p.index.get(nid)
        if not n:
            continue
        bb = n.get("absoluteBoundingBox") or {}
        tree = p.walk(n, bb.get("x") or 0, bb.get("y") or 0)
        specs[nid] = {
            "name": name,
            "w": bb.get("width"), "h": bb.get("height"),
            "fill": fill_of(n),
            "tree": tree,
        }
        texts = []
        collect_text(tree, texts)
        texts.sort(key=lambda z: (z["y"], z["x"]))
        print(f"\n===== {name} ({nid}) {bb.get('width')}x{bb.get('height')} fill={fill_of(n)} =====")
        for t in texts[:60]:
            print(f"  ({t['x']:>6},{t['y']:>6}) fs={t.get('fs')} fw={t.get('fw')} {t.get('fill')} | {t['text'][:70]}")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(specs, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\nsaved", OUT, OUT.stat().st_size)


if __name__ == "__main__":
    main()
