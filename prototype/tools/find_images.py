#!/usr/bin/env python3
"""直接从 Figma 原始缓存统计 imageRef 与矢量节点，定位缺失资源。"""
import json
from collections import Counter
from pathlib import Path

CACHE = Path("screens/_struct/file_full.json")
SCREENS = {
    "1213:1809": "P1_主页面",
    "1041:2084": "P1a_定义社交",
    "1362:2768": "P1a2_定义社交1",
    "1143:1469": "P4_实战_无辅助",
    "1207:1095": "P4_实战_有辅助",
    "1202:1090": "P2_模拟训练",
    "1273:1703": "P3_评估报告",
    "1288:1437": "P3_报告详情",
    "1193:1877": "P5_复盘A",
    "1198:2273": "P5_复盘B",
}

d = json.loads(CACHE.read_text())
page = d["document"]["children"][0]
idx = {}


def build(n):
    idx[n.get("id")] = n
    for c in n.get("children") or []:
        build(c)


build(page)

images = []
vectors = []
texts = 0
inst_with_img = 0


def scan(node, screen):
    global texts, inst_with_img
    t = node.get("type")
    if t == "TEXT":
        texts += 1
    for f in node.get("fills") or []:
        if f.get("type") == "IMAGE":
            images.append({
                "ref": f.get("imageRef"), "id": node.get("id"),
                "name": node.get("name"), "screen": screen,
                "scaleMode": f.get("scaleMode"),
            })
            inst_with_img += 1
    if t == "VECTOR":
        bb = node.get("absoluteBoundingBox") or {}
        vectors.append({"id": node.get("id"), "name": node.get("name"),
                        "screen": screen,
                        "w": bb.get("width"), "h": bb.get("height")})
    for c in node.get("children") or []:
        scan(c, screen)


for nid, nm in SCREENS.items():
    n = idx.get(nid)
    if n:
        scan(n, nm)

print(f"扫描 10 个关键画板")
print(f"  文本节点: {texts}")
print(f"  矢量节点: {len(vectors)}")
print(f"  图片填充: {len(images)}  (唯一 ref: {len({i['ref'] for i in images})})")

print("\n=== 图片 ref 分布 ===")
cnt = Counter(i["ref"] for i in images)
for ref, c in cnt.most_common(25):
    ex = next(i for i in images if i["ref"] == ref)
    print(f"  {ref} x{c:3}  {ex['screen']}/{ex['name']}")

print("\n=== 矢量节点（图标类）TOP ===")
vc = Counter((v["screen"], v["name"]) for v in vectors)
for (s, n), c in vc.most_common(20):
    print(f"  {c:3} {s} / {n}")

Path("screens/_struct/images.json").write_text(
    json.dumps({"images": images, "vectors": vectors}, ensure_ascii=False, indent=1),
    encoding="utf-8")
print("\nsaved screens/_struct/images.json")
