#!/usr/bin/env python3
"""Dump the report-page radar axes + records tab-bar text styles + Avg text."""
import json
from pathlib import Path

S = Path("/Users/zml/aiwork/easeit/prototype/screens/_struct")
d = json.loads((S / "file_full.json").read_text())
doc = d["document"]


def find(node, tid):
    if node.get("id") == tid:
        return node
    for c in node.get("children", []) or []:
        r = find(c, tid)
        if r:
            return r
    return None


def text_of(n):
    ab = n.get("absoluteBoundingBox") or {}
    st = n.get("style") or {}
    fills = []
    for f in n.get("fills") or []:
        if f.get("color"):
            c = f["color"]
            fills.append(
                "#%02X%02X%02X" % (round(c["r"] * 255), round(c["g"] * 255), round(c["b"] * 255))
            )
    return (
        f"{n.get('characters','')!r:16} x={ab.get('x',0):.0f} y={ab.get('y',0):.0f} "
        f"w={ab.get('width',0):.1f} h={ab.get('height',0):.1f} "
        f"{st.get('fontFamily')} {st.get('fontSize')} w{st.get('fontWeight')} "
        f"lh{st.get('lineHeightPx')} {fills} op={n.get('opacity')}"
    )


print("=== REPORT PAGE 4021:7038 :: all TEXT (radar axes etc) ===")
rep = find(doc, "4021:7038")


def walk_txt(n, depth=0):
    if n.get("type") == "TEXT":
        ab = n.get("absoluteBoundingBox") or {}
        print("  " * depth + text_of(n))
        return
    for c in n.get("children", []) or []:
        walk_txt(c, depth + 1)


walk_txt(rep)

print("\n=== RECORDS 4021:7806 :: tab bar + Avg + Frame 433 ===")
rec = find(doc, "4021:7806")


def walk2(n, depth=0):
    nm = n.get("name", "")
    if n.get("type") == "TEXT":
        print("  " * depth + text_of(n))
        return
    if nm in ("Frame 433", "编组", "Frame 390", "Frame 392", "Group 25"):
        ab = n.get("absoluteBoundingBox") or {}
        print(
            "  " * depth
            + f"{n.get('type')} {nm} x={ab.get('x',0):.0f} y={ab.get('y',0):.0f} "
            f"w={ab.get('width',0):.1f} h={ab.get('height',0):.1f}"
        )
    for c in n.get("children", []) or []:
        walk2(c, depth + 1)


walk2(rec)
