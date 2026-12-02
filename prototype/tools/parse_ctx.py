#!/usr/bin/env python3
"""从 ctx_cached_*.txt 抽取所有绝对定位盒（按 Tailwind class token 解析，不依赖顺序）。"""
import re
import sys
from pathlib import Path

NUM = r'(-?[\d.]+)px'


def tokens(block):
    return set(re.findall(r'(?:^|\s)([a-z0-9:\[\]%_.\-]+)', block))


def parse(path):
    text = Path(path).read_text(encoding="utf-8")
    out = []
    # 按 id="node-..." 切块（每个带 id 的 div 起始）
    parts = re.split(r'(?=<div className=)', text)
    for blk in parts:
        mid = re.search(r'id="(?:node-)?([\w:]+)"', blk)
        if not mid:
            continue
        node = mid.group(1)
        m = re.search(r'className=\{?["`]([^"`]*)["`]', blk)
        cls = m.group(1) if m else ""
        if "absolute" not in cls:
            continue
        left = re.search(r'left-\[' + NUM + r'\]', cls)
        top = re.search(r'top-\[' + NUM + r'\]', cls)
        w = re.search(r'w-\[' + NUM + r'\]', cls)
        h = re.search(r'h-\[' + NUM + r'\]', cls)
        size = re.search(r'size-\[' + NUM + r'\]', cls)
        def num(mm):
            return float(mm.group(1)) if mm else None
        out.append({
            "node": node,
            "left": num(left), "top": num(top),
            "w": num(w) or (num(size) if size else None),
            "h": num(h) or (num(size) if size else None),
            "text": (re.search(r'>([^<>{}]{1,40})<', blk) or [None, ""])[1] if re.search(r'>([^<>{}]{1,40})<', blk) else "",
            "cls": cls[:120],
        })
    return out


if __name__ == "__main__":
    for p in sys.argv[1:]:
        print(f"########## {p}")
        boxes = parse(p)
        for b in sorted(boxes, key=lambda x: (x["top"] or 0, x["left"] or 0)):
            if b["top"] is None:
                continue
            print(f"{b['node']:<16} L={b['left']} T={b['top']} W={b['w']} H={b['h']}  {b['text']}")
