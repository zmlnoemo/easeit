#!/usr/bin/env python3
"""从已缓存的 Figma 节点树 + 已导出的画板 PNG 列表，按 sid 生成比对映射报告。"""
import json
from pathlib import Path

SPECS = Path("screens/_struct/specs_main.json")
CACHE = Path("screens/_struct/file_full.json")


def main():
    specs = json.loads(SPECS.read_text())
    data = json.loads(CACHE.read_text())
    page = data["document"]["children"][0]
    idx = {}

    def build(n):
        idx[n.get("id")] = n
        for c in n.get("children") or []:
            build(c)

    build(page)

    # 收集所有 393x852 的画板（含子画板），找出可能的额外比对目标
    boards = []
    for n in idx.values():
        bb = n.get("absoluteBoundingBox") or {}
        if n.get("type") == "FRAME" and round(bb.get("width", 0)) == 393 and round(bb.get("height", 0)) == 852:
            boards.append((n["id"], n.get("name"), bb))
    boards.sort(key=lambda b: b[2].get("x", 0))
    print(f"共 {len(boards)} 个 App 尺寸画板 (393x852)\n")
    for sid, name, bb in boards:
        in_specs = sid in specs
        key = specs.get(sid, {}).get("key", "")
        print(f"  {sid:12} {str(name)[:30]:32} x={bb.get('x',0):.0f} "
              f"{'✓ ' + key if in_specs else '— 未纳入'}")


if __name__ == "__main__":
    main()
