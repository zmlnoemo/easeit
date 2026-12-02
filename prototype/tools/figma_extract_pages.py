#!/usr/bin/env python3
"""从缓存的 Figma file_full.json 精确提取两个 page 的规格：

PAGE 4017:11241  01_高保真产品界面  → 逐屏结构化规格（文本/颜色/尺寸/层级）
PAGE 4017:13169  02_组件与资源归档  → 设计令牌（颜色/字体/图标/组件清单）

输出:
    screens/_struct/page01_screens.json
    screens/_struct/page02_tokens.json
"""
import json
import re
from pathlib import Path

CACHE = Path("screens/_struct/file_full.json")
OUT = Path("screens/_struct")
PAGE_UI = "4017:11241"
PAGE_ARCHIVE = "4017:13169"


def hexcolor(c, opacity=None):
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


def solid_fill(node):
    for f in node.get("fills") or []:
        if f.get("visible") is False:
            continue
        if f.get("type") == "SOLID":
            return hexcolor(f.get("color"), f.get("opacity", 1))
    return None


def stroke_of(node):
    for s in node.get("strokes") or []:
        if s.get("visible") is False:
            continue
        if s.get("type") == "SOLID":
            return hexcolor(s.get("color"), s.get("opacity", 1))
    return None


def radius_of(node):
    r = node.get("cornerRadius")
    if isinstance(r, (int, float)):
        return r
    return node.get("rectangleCornerRadii")


def shadow_of(node):
    for e in node.get("effects") or []:
        if e.get("type") == "DROP_SHADOW" and e.get("visible") is not False:
            off = e.get("offset") or {}
            return {
                "x": round(off.get("x", 0), 2),
                "y": round(off.get("y", 0), 2),
                "blur": round(e.get("radius", 0), 2),
                "spread": round(e.get("spread", 0), 2),
                "color": hexcolor(e.get("color"), (e.get("color") or {}).get("a")),
            }
    return None


def summarize(node, depth=0, maxdepth=14):
    t = node.get("type")
    bb = node.get("absoluteBoundingBox") or {}
    out = {
        "id": node.get("id"),
        "type": t,
        "name": node.get("name"),
        "x": round(bb["x"], 1) if bb.get("x") is not None else None,
        "y": round(bb["y"], 1) if bb.get("y") is not None else None,
        "w": round(bb["width"], 1) if bb.get("width") is not None else None,
        "h": round(bb["height"], 1) if bb.get("height") is not None else None,
        "opacity": node.get("opacity", 1),
    }
    if t == "TEXT":
        out["text"] = node.get("characters")
        st = node.get("style") or {}
        out.update({
            "fontSize": st.get("fontSize"),
            "fontWeight": st.get("fontWeight"),
            "fontFamily": st.get("fontFamily"),
            "lineHeightPx": st.get("lineHeightPx"),
            "letterSpacing": st.get("letterSpacing"),
            "align": st.get("textAlignHorizontal"),
            "vAlign": st.get("textAlignVertical"),
            "autoResize": st.get("textAutoResize"),
        })
        out["fill"] = solid_fill(node)
        for f in node.get("fills") or []:
            if f.get("type") == "GRADIENT_LINEAR":
                stops = []
                for s in f.get("gradientStops") or []:
                    stops.append({
                        "pos": round(s.get("position", 0), 4),
                        "color": hexcolor(s.get("color"), s.get("color", {}).get("a")),
                    })
                out["gradient"] = stops
    if t in ("FRAME", "COMPONENT", "COMPONENT_SET", "INSTANCE", "GROUP",
             "RECTANGLE", "VECTOR", "ELLIPSE", "LINE", "STAR", "POLYGON"):
        out["fill"] = solid_fill(node)
        out["stroke"] = stroke_of(node)
        if node.get("strokeWeight"):
            out["strokeWeight"] = node["strokeWeight"]
        r = radius_of(node)
        if r is not None:
            out["radius"] = r
        sh = shadow_of(node)
        if sh:
            out["shadow"] = sh
        for f in node.get("fills") or []:
            if f.get("type") == "GRADIENT_LINEAR":
                stops = []
                for s in f.get("gradientStops") or []:
                    stops.append({
                        "pos": round(s.get("position", 0), 4),
                        "color": hexcolor(s.get("color"), s.get("color", {}).get("a")),
                    })
                out["gradient"] = stops
        if node.get("clipContent") is not None:
            out["clip"] = node["clipContent"]
        # 保留原始 paints / effects，供调色板审计使用
        raw_fills = []
        for p in node.get("fills") or []:
            if p.get("visible") is False:
                continue
            raw_fills.append({
                "type": p.get("type"),
                "color": hexcolor(p.get("color"), p.get("opacity", 1)),
                "opacity": p.get("opacity", 1),
                "stops": [{"pos": round(s.get("position", 0), 4),
                           "color": hexcolor(s.get("color"), s.get("color", {}).get("a"))}
                          for s in (p.get("gradientStops") or [])],
                "gradientHandlePositions": p.get("gradientHandlePositions"),
            })
        if raw_fills:
            out["fills"] = raw_fills
        raw_strokes = []
        for p in node.get("strokes") or []:
            if p.get("visible") is False:
                continue
            raw_strokes.append({
                "type": p.get("type"),
                "color": hexcolor(p.get("color"), p.get("opacity", 1)),
                "opacity": p.get("opacity", 1),
                "stops": [{"pos": round(s.get("position", 0), 4),
                           "color": hexcolor(s.get("color"), s.get("color", {}).get("a"))}
                          for s in (p.get("gradientStops") or [])],
            })
        if raw_strokes:
            out["strokes"] = raw_strokes
        raw_effects = []
        for e in node.get("effects") or []:
            if e.get("visible") is False:
                continue
            raw_effects.append({
                "type": e.get("type"),
                "x": round((e.get("offset") or {}).get("x", 0), 2),
                "y": round((e.get("offset") or {}).get("y", 0), 2),
                "blur": round(e.get("radius", 0), 2),
                "spread": round(e.get("spread", 0), 2),
                "color": hexcolor(e.get("color"), (e.get("color") or {}).get("a")),
            })
        if raw_effects:
            out["effects"] = raw_effects
        if node.get("layoutMode"):
            out["layout"] = {
                "mode": node.get("layoutMode"),
                "gap": node.get("itemSpacing"),
                "padT": node.get("paddingTop"),
                "padR": node.get("paddingRight"),
                "padB": node.get("paddingBottom"),
                "padL": node.get("paddingLeft"),
                "align": node.get("primaryAxisAlignItems"),
                "cross": node.get("counterAxisAlignItems"),
            }
        if node.get("componentId"):
            out["componentId"] = node["componentId"]
        if node.get("characterStyleOverrides") or node.get("styleOverrideTable"):
            out["hasStyleOverride"] = True
    kids = node.get("children") or []
    if kids and depth < maxdepth:
        out["children"] = [summarize(k, depth + 1, maxdepth) for k in kids]
    return out


def find_page(data, pid):
    for p in data["document"].get("children") or []:
        if p["id"] == pid:
            return p
    return None


def main():
    data = json.loads(CACHE.read_text())

    # ---------- PAGE 01 ----------
    page = find_page(data, PAGE_UI)
    root = (page.get("children") or [])[0]
    screens = []
    for board in root.get("children") or []:
        bb = board.get("absoluteBoundingBox") or {}
        screens.append({
            "id": board.get("id"),
            "name": board.get("name"),
            "w": bb.get("width"),
            "h": bb.get("height"),
            "node": summarize(board),
        })
    p01 = {"pageId": PAGE_UI, "pageName": page.get("name"), "rootId": root.get("id"),
           "rootName": root.get("name"), "screens": screens}
    (OUT / "page01_screens.json").write_text(json.dumps(p01, ensure_ascii=False, indent=1))
    print(f"page01: {len(screens)} boards -> page01_screens.json")
    for s in screens:
        print(f"   {s['id']:12} {str(s['name']):40} {s['w']}x{s['h']}")

    # ---------- PAGE 02 ----------
    page2 = find_page(data, PAGE_ARCHIVE)
    p02 = {"pageId": PAGE_ARCHIVE, "pageName": page2.get("name"), "sections": []}
    for sec in page2.get("children") or []:
        entry = {"id": sec.get("id"), "name": sec.get("name"), "type": sec.get("type"), "children": []}
        for c in sec.get("children") or []:
            entry["children"].append(summarize(c))
        p02["sections"].append(entry)
    (OUT / "page02_tokens.json").write_text(json.dumps(p02, ensure_ascii=False, indent=1))
    print(f"\npage02: {len(p02['sections'])} sections -> page02_tokens.json")
    for s in p02["sections"]:
        print(f"   {s['id']:12} {s['name']} ({len(s['children'])} items)")


if __name__ == "__main__":
    main()
