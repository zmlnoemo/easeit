#!/usr/bin/env python3
"""建立 Figma styleId -> 实际颜色/渐变/阴影 值的映射。

做法：遍历 file_full.json 全部节点，收集 (styleId, paints/effects) 配对，
styleId 来自节点的 fillStyleId / strokeStyleId / effectStyleId / textStyleId。
样式定义名来自 file_full.json 的 styles 字典。

输出: screens/_struct/style_values.json
"""
import json
from collections import defaultdict
from pathlib import Path

CACHE = Path("screens/_struct/file_full.json")
OUT = Path("screens/_struct")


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


def paint_desc(p):
    t = p.get("type")
    if t == "SOLID":
        return {"type": "SOLID", "color": hexcolor(p.get("color"), p.get("opacity", 1))}
    if t and t.startswith("GRADIENT_"):
        stops = []
        for s in p.get("gradientStops") or []:
            stops.append({"pos": round(s.get("position", 0), 4),
                          "color": hexcolor(s.get("color"), s.get("color", {}).get("a"))})
        return {"type": t, "stops": stops,
                "gradientHandlePositions": p.get("gradientHandlePositions")}
    return {"type": t}


def effect_desc(e):
    if e.get("type") == "DROP_SHADOW":
        off = e.get("offset") or {}
        return {"type": "DROP_SHADOW", "x": round(off.get("x", 0), 2), "y": round(off.get("y", 0), 2),
                "blur": round(e.get("radius", 0), 2), "spread": round(e.get("spread", 0), 2),
                "color": hexcolor(e.get("color"), (e.get("color") or {}).get("a"))}
    if e.get("type") == "LAYER_BLUR":
        return {"type": "LAYER_BLUR", "radius": round(e.get("radius", 0), 2)}
    if e.get("type") == "INNER_SHADOW":
        off = e.get("offset") or {}
        return {"type": "INNER_SHADOW", "x": round(off.get("x", 0), 2), "y": round(off.get("y", 0), 2),
                "blur": round(e.get("radius", 0), 2), "spread": round(e.get("spread", 0), 2),
                "color": hexcolor(e.get("color"), (e.get("color") or {}).get("a"))}
    return {"type": e.get("type")}


def main():
    data = json.loads(CACHE.read_text())

    names = {}
    for sid, s in (data.get("styles") or {}).items():
        names[sid] = {"name": s.get("name"), "styleType": s.get("styleType"),
                      "key": s.get("key"), "description": s.get("description")}

    # styleId -> list of observed values
    fills = defaultdict(set)
    strokes = defaultdict(set)
    effects = defaultdict(set)
    texts = defaultdict(set)

    def walk(n):
        sid = n.get("fillStyleId")
        if sid:
            for p in n.get("fills") or []:
                if p.get("visible") is not False:
                    fills[sid].add(json.dumps(paint_desc(p), ensure_ascii=False, sort_keys=True))
        sid = n.get("strokeStyleId")
        if sid:
            for p in n.get("strokes") or []:
                if p.get("visible") is not False:
                    strokes[sid].add(json.dumps(paint_desc(p), ensure_ascii=False, sort_keys=True))
        sid = n.get("effectStyleId")
        if sid:
            for e in n.get("effects") or []:
                if e.get("visible") is not False:
                    effects[sid].add(json.dumps(effect_desc(e), ensure_ascii=False, sort_keys=True))
        sid = n.get("textStyleId")
        if sid:
            st = n.get("style") or {}
            texts[sid].add(json.dumps({
                "fontFamily": st.get("fontFamily"), "fontSize": st.get("fontSize"),
                "fontWeight": st.get("fontWeight"), "lineHeightPx": st.get("lineHeightPx"),
                "letterSpacing": st.get("letterSpacing"), "textAlignHorizontal": st.get("textAlignHorizontal"),
                "textCase": st.get("textCase"),
            }, ensure_ascii=False, sort_keys=True))
        for c in n.get("children") or []:
            walk(c)

    for p in data["document"].get("children") or []:
        walk(p)

    out = {}
    for sid, meta in names.items():
        rec = dict(meta)
        if sid in fills:
            rec["fill"] = [json.loads(x) for x in sorted(fills[sid])]
        if sid in strokes:
            rec["stroke"] = [json.loads(x) for x in sorted(strokes[sid])]
        if sid in effects:
            rec["effect"] = [json.loads(x) for x in sorted(effects[sid])]
        if sid in texts:
            rec["text"] = [json.loads(x) for x in sorted(texts[sid])]
        out[sid] = rec

    (OUT / "style_values.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))

    print("=== FILL ===")
    for sid, r in out.items():
        if r["styleType"] == "FILL" and "fill" in r:
            vals = []
            for f in r["fill"]:
                if f["type"] == "SOLID":
                    vals.append(f["color"])
                else:
                    vals.append(f["type"] + "[" + ",".join(s["color"] or "?" for s in f.get("stops", [])) + "]")
            print(f"  {r['name']:16} {r.get('key',''):10} {' | '.join(vals)}")
    print("\n=== EFFECT ===")
    for sid, r in out.items():
        if r["styleType"] == "EFFECT" and "effect" in r:
            print(f"  {r['name']:16} {json.dumps(r['effect'], ensure_ascii=False)}")
    print("\n=== TEXT ===")
    for sid, r in out.items():
        if r["styleType"] == "TEXT" and "text" in r:
            print(f"  {r['name']:16} {json.dumps(r['text'][0], ensure_ascii=False)}")


if __name__ == "__main__":
    main()
