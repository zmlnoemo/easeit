#!/usr/bin/env python3
"""对比 Figma 两个高保真来源：
  A) Page 1 (0:1) 里的旧画板  —— specs_main.json 中记录的 23 个 node id
  B) Page '01_高保真产品界面' (4017:11241) 里的 24 个新画板

按 (宽,高) + 文本内容做相似度匹配，找出"新版画板 ↔ 旧版画板"的对应关系，
从而知道哪些屏幕是新设计的、哪些是重复的。

输出: screens/_struct/page01_vs_old.json
"""
import json
from pathlib import Path

OUT = Path("screens/_struct")
P01 = json.loads((OUT / "page01_screens.json").read_text())
OLD = json.loads((OUT / "specs_main.json").read_text())
FF = json.loads((OUT / "file_full.json").read_text())

# 旧画板节点（Page 1）文本指纹
texts_by_id = {}


def collect(node, acc):
    if node.get("type") == "TEXT":
        t = node.get("text") or node.get("characters")
        if t:
            acc.append(t.strip())
    for c in node.get("children") or []:
        collect(c, acc)


page1 = None
for p in FF["document"]["children"]:
    if p["id"] == "0:1":
        page1 = p
idx = {}


def index(n):
    idx[n.get("id")] = n
    for c in n.get("children") or []:
        index(c)


index(page1)


def fp_for(node_id):
    n = idx.get(node_id)
    if not n:
        return set()
    acc = []
    collect(n, acc)
    return set(t for t in acc if t)


def new_fp(screen):
    acc = []
    collect(screen["node"], acc)
    return set(t for t in acc if t)


old_boards = []
for sid, meta in OLD.items():
    n = idx.get(sid)
    if not n:
        continue
    bb = n.get("absoluteBoundingBox") or {}
    old_boards.append({
        "id": sid, "key": meta.get("key"), "name": meta.get("name"),
        "w": bb.get("width"), "h": bb.get("height"),
        "fp": fp_for(sid),
    })

new_boards = []
for s in P01["screens"]:
    new_boards.append({
        "id": s["id"], "name": s["name"], "w": s["w"], "h": s["h"],
        "fp": new_fp(s),
    })


def sim(a, b):
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


results = []
for nb in new_boards:
    cands = []
    for ob in old_boards:
        s = sim(nb["fp"], ob["fp"])
        same_size = abs((nb["w"] or 0) - (ob["w"] or 0)) < 2 and abs((nb["h"] or 0) - (ob["h"] or 0)) < 2
        if s > 0.02 or same_size:
            cands.append({"oldId": ob["id"], "oldKey": ob["key"], "oldName": ob["name"],
                          "sim": round(s, 3), "sameSize": same_size})
    cands.sort(key=lambda c: (-c["sim"], not c["sameSize"]))
    results.append({
        "newId": nb["id"], "newName": nb["name"], "w": nb["w"], "h": nb["h"],
        "textCount": len(nb["fp"]),
        "best": cands[0] if cands else None,
        "candidates": cands[:3],
    })

(OUT / "page01_vs_old.json").write_text(json.dumps(results, ensure_ascii=False, indent=1))

print(f"{'新画板':14} {'名称':28} {'尺寸':12} 匹配")
for r in results:
    b = r["best"]
    ms = f"{b['oldId']:12} {str(b['oldName'])[:16]:18} sim={b['sim']:.3f}{' [尺寸同]' if b['sameSize'] else ''}" if b else "—"
    print(f"{r['newId']:14} {str(r['newName'])[:26]:28} {str(r['w'])+'x'+str(r['h']):12} {ms}")
