#!/usr/bin/env python3
"""用 Figma REST API 拉取节点完整 JSON（含实例引用的 components），
并抽取每个屏幕的：文本内容 / 位置 / 尺寸 / 填充色 / 字号 / 圆角 / 描边。
输出结构化 JSON，供高保真重建使用。
"""
import json
import os
import sys
import time
import urllib.parse
import urllib.request

FILE_KEY = "9z8fa1Ht7mp0IsjbuB2z5I"
TOKEN = os.environ.get("FIGMA_TOKEN")
if not TOKEN:
    sys.exit("FIGMA_TOKEN not set")
API = "https://api.figma.com/v1"


def get(path, **params):
    url = f"{API}{path}"
    if params:
        url += "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"X-Figma-Token": TOKEN})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.loads(r.read().decode())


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
    fills = node.get("fills") or []
    for f in fills:
        if f.get("visible") is False:
            continue
        if f.get("type") == "SOLID":
            return hexcolor(f.get("color"), f.get("opacity", 1))
    return None


def stroke_of(node):
    st = node.get("strokes") or []
    for s in st:
        if s.get("visible") is False:
            continue
        if s.get("type") == "SOLID":
            return hexcolor(s.get("color"), s.get("opacity", 1))
    return None


def radius_of(node):
    r = node.get("cornerRadius")
    if isinstance(r, (int, float)):
        return r
    rr = node.get("rectangleCornerRadii")
    if rr:
        return rr
    return None


def summarize(node, depth=0, maxdepth=12):
    t = node.get("type")
    bb = node.get("absoluteBoundingBox") or {}
    out = {
        "id": node.get("id"),
        "type": t,
        "name": node.get("name"),
        "x": bb.get("x"),
        "y": bb.get("y"),
        "w": bb.get("width"),
        "h": bb.get("height"),
    }
    if t == "TEXT":
        out["text"] = node.get("characters")
        st = node.get("style") or {}
        out["fontSize"] = st.get("fontSize")
        out["fontWeight"] = st.get("fontWeight")
        out["fontFamily"] = st.get("fontFamily")
        out["lineHeightPx"] = st.get("lineHeightPx")
        out["letterSpacing"] = st.get("letterSpacing")
        out["align"] = st.get("textAlignHorizontal")
        out["autoResize"] = st.get("textAutoResize")
    if t in ("FRAME", "COMPONENT", "INSTANCE", "GROUP", "RECTANGLE", "VECTOR", "ELLIPSE"):
        out["fill"] = solid_fill(node)
        out["stroke"] = stroke_of(node)
        out["radius"] = radius_of(node)
        out["opacity"] = node.get("opacity", 1)
        eff = node.get("effects") or []
        sh = [e for e in eff if e.get("type") == "DROP_SHADOW" and e.get("visible") is not False]
        if sh:
            e = sh[0]
            out["shadow"] = {
                "x": round((e.get("offset") or {}).get("x", 0), 2),
                "y": round((e.get("offset") or {}).get("y", 0), 2),
                "blur": round((e.get("radius") or 0), 2),
                "color": hexcolor(e.get("color"), e.get("color", {}).get("a")),
            }
        st = node.get("strokeWeight")
        if st:
            out["strokeWeight"] = st
    if node.get("componentId"):
        out["componentId"] = node["componentId"]
    kids = node.get("children") or []
    if kids and depth < maxdepth:
        out["children"] = [summarize(k, depth + 1, maxdepth) for k in kids]
    return out


def main():
    node_ids = sys.argv[1:]
    out_dir = "screens/_struct"
    os.makedirs(out_dir, exist_ok=True)

    all_nodes = {}
    # 分批请求，避免响应过大
    for i in range(0, len(node_ids), 3):
        batch = node_ids[i : i + 3]
        ids = ",".join(batch)
        for attempt in range(4):
            try:
                d = get("/files/" + FILE_KEY + "/nodes", ids=ids, depth=8)
                if d.get("err"):
                    print("  err", d["err"])
                    time.sleep(4)
                    continue
                for k, v in (d.get("nodes") or {}).items():
                    doc = (v or {}).get("document") or {}
                    all_nodes[k] = summarize(doc)
                print(f"  batch {i//3+1} ok: {batch}")
                break
            except Exception as e:
                print("  retry", attempt, e)
                time.sleep(4 * (attempt + 1))
        time.sleep(0.5)

    with open(f"{out_dir}/nodes.json", "w") as f:
        json.dump(all_nodes, f, ensure_ascii=False, indent=1)
    print("saved", f"{out_dir}/nodes.json", len(all_nodes), "nodes")


if __name__ == "__main__":
    main()
