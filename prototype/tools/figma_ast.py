#!/usr/bin/env python3
"""Dump Figma AST (from file_full.json) for a node with ABSOLUTE coordinates."""
import json
import sys

F = "/Users/zml/aiwork/easeit/prototype/screens/_struct/file_full.json"
NODE = sys.argv[1] if len(sys.argv) > 1 else "4021:7806"
ROOT = sys.argv[2] if len(sys.argv) > 2 else F


def find(node, nid):
    if node.get("id") == nid:
        return node
    for c in node.get("children", []) or []:
        r = find(c, nid)
        if r:
            return r
    return None


def brief(fills):
    if not fills:
        return ""
    out = []
    for f in fills:
        if f.get("visible") is False:
            continue
        t = f.get("type")
        if t == "SOLID":
            out.append("#" + f["color"].get("hex", "?")[:6])
        elif t == "GRADIENT_LINEAR":
            stops = [s["color"].get("hex", "")[:6] for s in f.get("gradientStops", [])]
            out.append(f"grad({','.join(stops)})")
        elif t == "IMAGE":
            out.append("IMAGE:" + f.get("imageRef", "?")[:8])
        else:
            out.append(t)
    return "|".join(out)


def walk(n, ox=0, oy=0, depth=0):
    x = n.get("absoluteBoundingBox") or {}
    bx = x.get("x", 0) + ox
    by = x.get("y", 0) + oy
    w = x.get("width", 0)
    h = x.get("height", 0)
    nm = n.get("name", "")
    extra = []
    if n.get("cornerRadius") is not None:
        extra.append(f"r={n['cornerRadius']}")
    if n.get("rectangleCornerRadii"):
        extra.append(f"rr={n['rectangleCornerRadii']}")
    st = brief(n.get("fills"))
    if st:
        extra.append(st)
    if n.get("strokes"):
        s = brief(n["strokes"])
        if s:
            extra.append("stroke:" + s)
    if n.get("strokeWeight"):
        extra.append(f"sw={n['strokeWeight']}")
    if n.get("effects"):
        for e in n["effects"]:
            if e.get("visible") is not False:
                extra.append(f"{e.get('type')}({e.get('color',{}).get('hex','')[:6]},off={e.get('offset')},r={e.get('radius')},op={e.get('opacity')})")
    txt = ""
    if n.get("type") == "TEXT":
        s = n.get("style") or {}
        txt = (f" TEXT[font={s.get('fontFamily')} sz={s.get('fontSize')} w={s.get('fontWeight')} "
               f"lh={s.get('lineHeightPx')} ls={s.get('letterSpacing')} align={s.get('textAlignHorizontal')}] "
               f"{(n.get('characters') or '')!r}")
    print(f"{'  '*depth}{nm} ({bx:.1f},{by:.1f}) {w:.1f}x{h:.1f} {' '.join(extra)}{txt}")
    for c in n.get("children", []) or []:
        walk(c, bx, by, depth + 1)


data = json.load(open(ROOT))
node = find(data["document"], NODE)
if not node:
    print("NOT FOUND", NODE)
    sys.exit(1)
walk(node)
