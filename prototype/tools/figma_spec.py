#!/usr/bin/env python3
"""Emit a precise, human-readable spec of the Figma 记录页面 frame.

absoluteBoundingBox in file_full.json is in canvas coordinates, so every
coordinate is shifted by the frame's own origin (601, 2903).
"""
import json

F = "/Users/zml/aiwork/easeit/prototype/screens/_struct/file_full.json"
NODE = "4021:7806"

data = json.load(open(F))


def find(n, nid):
    if n.get("id") == nid:
        return n
    for c in n.get("children", []) or []:
        r = find(c, nid)
        if r:
            return r
    return None


def hexc(c):
    return "#%02X%02X%02X" % (round(c["r"] * 255), round(c["g"] * 255), round(c["b"] * 255))


root = find(data["document"], NODE)
OX = root["absoluteBoundingBox"]["x"]
OY = root["absoluteBoundingBox"]["y"]
print(f"frame origin=({OX},{OY})  size={root['absoluteBoundingBox']['width']}x{root['absoluteBoundingBox']['height']}\n")

SKIP = {"Frame 397", "Frame 293", "Frame 390", "Frame 392", "记录1"}


def paint(n):
    out = []
    for f in n.get("fills", []) or []:
        if f.get("visible") is False:
            continue
        if f["type"] == "SOLID":
            out.append(hexc(f["color"]))
        elif f["type"] == "GRADIENT_LINEAR":
            gs = " ".join(f"{hexc(s['color'])}@{round(s['position']*100)}" for s in f["gradientStops"])
            out.append("grad(" + gs + ")")
        elif f["type"] == "IMAGE":
            out.append("IMG")
    return ",".join(out)


def walk(n, depth=0):
    b = n.get("absoluteBoundingBox") or {}
    x = b.get("x", 0) - OX
    y = b.get("y", 0) - OY
    w = b.get("width", 0)
    h = b.get("height", 0)
    nm = n.get("name", "")
    bits = []
    if n.get("cornerRadius") is not None:
        bits.append(f"r={n['cornerRadius']}")
    if n.get("rectangleCornerRadii"):
        bits.append(f"rr={n['rectangleCornerRadii']}")
    p = paint(n)
    if p:
        bits.append(p)
    if n.get("strokes"):
        sp = paint({"fills": n["strokes"]})
        if sp:
            bits.append("stroke:" + sp + f"/{n.get('strokeWeight')}")
    if n.get("opacity") not in (None, 1):
        bits.append(f"op={round(n['opacity'],2)}")
    txt = ""
    if n.get("type") == "TEXT":
        s = n.get("style") or {}
        txt = (f" TEXT[{s.get('fontFamily')} {s.get('fontSize')}/{s.get('fontWeight')} "
               f"lh={round(s.get('lineHeightPx') or 0,1)} ls={s.get('letterSpacing')} "
               f"al={s.get('textAlignHorizontal')}] {n.get('characters')!r}")
    head = f"{'  '*depth}{nm} ({x:.1f},{y:.1f}) {w:.1f}x{h:.1f}"
    if bits or txt:
        print(head + "  " + " ".join(bits) + txt)
    else:
        print(head)
    for c in n.get("children", []) or []:
        walk(c, depth + 1)


walk(root)
