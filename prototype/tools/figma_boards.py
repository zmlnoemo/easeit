#!/usr/bin/env python3
"""从缓存的 file_full.json 列出指定 page 下的画板树。

用法:
    python3 tools/figma_boards.py 4017:11241
    python3 tools/figma_boards.py 4017:13169
"""
import json
import sys
from pathlib import Path

CACHE = Path("screens/_struct/file_full.json")


def load_pages(data):
    pages = {}
    for p in data["document"].get("children") or []:
        pages[p["id"]] = p
    return pages


def main():
    data = json.loads(CACHE.read_text())
    pages = load_pages(data)
    if len(sys.argv) < 2:
        for pid, p in pages.items():
            print(f"PAGE {pid}  {p['name']}  ({len(p.get('children') or [])} direct children)")
        return
    pid = sys.argv[1]
    page = pages.get(pid)
    if not page:
        print("page not found:", list(pages))
        return
    print(f"PAGE {pid}  {page['name']}\n")

    def show(node, depth=0):
        bb = node.get("absoluteBoundingBox") or {}
        w, h = bb.get("width"), bb.get("height")
        geo = f"{w:.0f}x{h:.0f}" if w and h else "-"
        t = node.get("type")
        print("  " * depth + f"- [{node.get('id')}] {t:9} {node.get('name')!r:44} {geo}")
        for ch in node.get("children") or []:
            show(ch, depth + 1)

    for ch in page.get("children") or []:
        show(ch)


if __name__ == "__main__":
    main()
