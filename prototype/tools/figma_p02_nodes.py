#!/usr/bin/env python3
"""列出待抓取的 Page 02 节点及其 Figma 坐标（通过浏览器 API 导出）。"""
import json
import sys

NODES = [
    ("4049:26622", "Frame 233", 152, 151),
    ("4049:26649", "Frame 290", 152, 151),
    ("4017:15392", "Frame 85", 200, 40),
    ("4017:15394", "Frame 90", 200, 40),
    ("4049:26617", "Group 25", 42, 46),
    ("4017:14007", "Component 3", 353, 113),
    ("4017:14080", "Frame 289", 588, 460),
    ("4017:14662", "Frame 268", 361, 215),
    ("4017:13901", "Frame 59", 136, 170),
    ("4017:13911", "Frame 286", 140, 1219),
]


def main():
    print(json.dumps([
        {"id": i, "name": n, "w": w, "h": h,
         "aspect": round(w / h, 6)}
        for i, n, w, h in NODES
    ], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
