#!/usr/bin/env python3
"""Dump Figma text styles (font size/weight/color) + image fills for a screen."""
import json
import sys
from pathlib import Path

S = Path("/Users/zml/aiwork/easeit/prototype/screens/_struct")
TARGET = sys.argv[1] if len(sys.argv) > 1 else "4021:7806"


def find(node, out):
    if node.get("id") == TARGET:
        out.append(node)
    for c in node.get("children", []) or []:
        find(c, out)


def style_of(n):
    st = n.get("style") or {}
    if not st:
        return ""
    return (
        f"font={st.get('fontFamily')} size={st.get('fontSize')} "
        f"weight={st.get('fontWeight')} lh={st.get('lineHeightPx')} "
        f"align={st.get('textAlignHorizontal')}"
    )


def fill_of(n):
    out = []
    for f in n.get("fills") or []:
        if f.get("type") == "SOLID" and f.get("color"):
            out.append(f"{f['color']}@{f.get('opacity', 1)}")
        elif f.get("type") == "GRADIENT_LINEAR":
            out.append("grad:" + ",".join(str(s.get("color")) for s in f.get("stops") or []))
        elif f.get("type") == "IMAGE":
            out.append(f"IMG ref={f.get('imageRef')} mode={f.get('scaleMode')}")
    return " ".join(out)


def walk(n, depth=0, ox=0, oy=0):
    ab = n.get("absoluteBoundingBox") or {}
    x = ab.get("x", 0)
    y = ab.get("y", 0)
    w = ab.get("width", 0)
    h = ab.get("height", 0)
    t = n.get("type")
    if t == "TEXT":
        chars = n.get("characters", "")
        print(
            f"  TEXT {chars!r:24} x={x:.0f} y={y:.0f} w={w:.1f} h={h:.1f} "
            f"| {style_of(n)} | {fill_of(n)}"
        )
        return
    if t in ("RECTANGLE", "VECTOR", "ELLIPSE", "FRAME", "INSTANCE", "GROUP", "BOOLEAN_OPERATION", "LINE"):
        extra = ""
        if n.get("cornerRadius"):
            extra += f" r={n['cornerRadius']}"
        if t in ("VECTOR", "LINE", "RECTANGLE") and n.get("cornerRadius") is not None:
            pass
        print(
            f"  {t:19} {n.get('name','')[:30]:32} x={x:.0f} y={y:.0f} w={w:.1f} h={h:.1f}"
            f"{extra} | {fill_of(n)}"
        )
    for c in n.get("children", []) or []:
        walk(c, depth + 1)


d = json.loads((S / "file_full.json").read_text())
out = []
find(d["document"], out)
if not out:
    print("not found")
else:
    walk(out[0])
