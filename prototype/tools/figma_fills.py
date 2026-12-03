#!/usr/bin/env python3
"""Print raw fills/strokes/effects for named nodes inside the records frame."""
import json

F = "/Users/zml/aiwork/easeit/prototype/screens/_struct/file_full.json"
data = json.load(open(F))


def find(node, nid):
    if node.get("id") == nid:
        return node
    for c in node.get("children", []) or []:
        r = find(c, nid)
        if r:
            return r
    return None


def walk(n, path=""):
    p = path + "/" + n.get("name", "?")
    if n.get("type") in ("FRAME", "RECTANGLE", "VECTOR", "LINE", "ELLIPSE", "COMPONENT", "INSTANCE", "GROUP"):
        print(f"\n### {p}  id={n.get('id')}")
        for k in ("fills", "strokes", "backgroundColor", "effects", "opacity", "cornerRadius", "rectangleCornerRadii", "strokeWeight"):
            if n.get(k) not in (None, [], {}):
                print(f"   {k}: {json.dumps(n[k], ensure_ascii=False)}")
    for c in n.get("children", []) or []:
        walk(c, p)


root = find(data["document"], "4021:7806")
walk(root)
