#!/usr/bin/env python3
"""从缓存的 Figma file_full.json 提取 styles（颜色/效果/文本样式）与 components。

输出:
    screens/_struct/figma_styles.json
    screens/_struct/figma_components.json
"""
import json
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


def paint_hex(p):
    if p.get("type") != "SOLID":
        return None
    return hexcolor(p.get("color"), p.get("opacity", 1))


def paint_desc(p):
    t = p.get("type")
    if t == "SOLID":
        return {"type": "SOLID", "color": paint_hex(p), "opacity": p.get("opacity", 1)}
    if t and t.startswith("GRADIENT_"):
        stops = []
        for s in p.get("gradientStops") or []:
            stops.append({"pos": round(s.get("position", 0), 4), "color": paint_hex(s)})
        return {
            "type": t,
            "stops": stops,
            "gradientTransform": p.get("gradientTransform"),
            "gradientHandlePositions": p.get("gradientHandlePositions"),
        }
    if t == "IMAGE":
        return {"type": "IMAGE", "imageRef": p.get("imageRef"), "scaleMode": p.get("scaleMode")}
    return {"type": t}


def main():
    data = json.loads(CACHE.read_text())

    # ---- styles ----
    styles = {}
    for key, sid in (data.get("styles") or {}).items():
        s = (data.get("style") or {}).get(key, {}) if isinstance(data.get("style"), dict) else {}
        styles[key] = {"id": sid, "name": s.get("name"), "styleType": s.get("styleType"),
                        "description": s.get("description")}
    # Figma file style metadata
    raw_styles = data.get("styles") or {}
    out_styles = {}
    for sid, s in raw_styles.items():
        out_styles[sid] = {
            "key": s.get("key"),
            "name": s.get("name"),
            "styleType": s.get("styleType"),
            "description": s.get("description"),
            "remote": s.get("remote"),
        }
    (OUT / "figma_styles.json").write_text(json.dumps(out_styles, ensure_ascii=False, indent=1))

    # ---- components ----
    comps = {}
    for cid, c in (data.get("components") or {}).items():
        comps[cid] = {
            "key": c.get("key"),
            "name": c.get("name"),
            "description": c.get("description"),
            "componentSetId": c.get("componentSetId"),
        }
    (OUT / "figma_components.json").write_text(json.dumps(comps, ensure_ascii=False, indent=1))

    # ---- components in file_full nodes (full node bodies) ----
    full = {}

    def walk(n):
        if n.get("type") in ("COMPONENT", "COMPONENT_SET"):
            full[n["id"]] = {
                "id": n["id"], "name": n.get("name"), "type": n.get("type"),
                "description": n.get("description"),
                "children": [walk_ref(c) for c in (n.get("children") or [])],
            }
        for c in (n.get("children") or []):
            walk(c)

    def walk_ref(n):
        t = n.get("type")
        bb = n.get("absoluteBoundingBox") or {}
        d = {"id": n.get("id"), "type": t, "name": n.get("name"),
             "w": round(bb["width"], 1) if bb.get("width") else None,
             "h": round(bb["height"], 1) if bb.get("height") else None}
        if t == "TEXT":
            d["text"] = n.get("characters")
            st = n.get("style") or {}
            d["fontSize"] = st.get("fontSize")
            d["fontWeight"] = st.get("fontWeight")
            d["fontFamily"] = st.get("fontFamily")
            d["lineHeightPx"] = st.get("lineHeightPx")
            d["letterSpacing"] = st.get("letterSpacing")
        f = (n.get("fills") or [None])[0]
        if f:
            d["fill"] = paint_desc(f)
        for eff in (n.get("effects") or []):
            if eff.get("type") == "DROP_SHADOW" and eff.get("visible") is not False:
                off = eff.get("offset") or {}
                d["shadow"] = {
                    "x": round(off.get("x", 0), 2), "y": round(off.get("y", 0), 2),
                    "blur": round(eff.get("radius", 0), 2), "spread": round(eff.get("spread", 0), 2),
                    "color": hexcolor(eff.get("color"), (eff.get("color") or {}).get("a")),
                }
        if n.get("strokeWeight"):
            d["strokeWeight"] = n["strokeWeight"]
            sf = (n.get("strokes") or [None])[0]
            if sf:
                d["stroke"] = paint_desc(sf)
        if isinstance(n.get("cornerRadius"), (int, float)):
            d["radius"] = n["cornerRadius"]
        d["children"] = [walk_ref(c) for c in (n.get("children") or [])] if n.get("children") else None
        return d

    for p in data["document"].get("children") or []:
        walk(p)
    (OUT / "figma_components_full.json").write_text(json.dumps(full, ensure_ascii=False, indent=1))

    print(f"styles: {len(out_styles)}")
    by_type = {}
    for s in out_styles.values():
        by_type.setdefault(s["styleType"], []).append(s["name"])
    for t, names in by_type.items():
        print(f"  {t}: {len(names)}")
        for n in names:
            print(f"     - {n}")
    print(f"\ncomponents: {len(comps)} (full: {len(full)})")


if __name__ == "__main__":
    main()
