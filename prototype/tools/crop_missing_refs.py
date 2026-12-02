#!/usr/bin/env python3
"""Crop missing screens out of the full-page-01 canvas PNG using Figma absolute coords.

The canvas PNG is the whole "01_高保真产品界面" page rendered by the MCP
get_screenshot. We know each screen's absoluteBoundingBox from the metadata
XML we already pulled, so we can crop precisely without spending MCP quota.
"""
import os
import re
import sys

from PIL import Image

META = "/Users/zml/aiwork/easeit/figma-ref/page01_meta.txt"
CANVAS_PNG = "/Users/zml/aiwork/easeit/figma-ref/linked_1_4017-11241.png"
OUT = "/Users/zml/aiwork/easeit/figma-ref"

# node -> (slug, label)
TARGETS = {
    "4048:14392": ("assist",      "实战辅助界面"),
    "4049:15115": ("report_v2",   "评估报告页面-2"),
    "4049:15800": ("report",      "评估报告页面"),
    "4049:16054": ("report_v2b",  "评估报告页面-2b"),
    "4049:16346": ("review_sug2", "对话复盘-建议2"),
    "4049:16488": ("review_sug1", "对话复盘-建议1"),
    "4049:16654": ("records_v3",  "记录页面-v3"),
}


def parse_screens(path):
    """Return {nodeId: (abs_x, abs_y, w, h, name)} for every 393x852 frame."""
    stack = []
    out = {}
    for ln in open(path):
        m = re.match(
            r'^(\s*)<frame id="([\d:]+)" name="([^"]*)" x="([-\d.]+)" y="([-\d.]+)" '
            r'width="([\d.]+)" height="([\d.]+)"', ln)
        if not m:
            continue
        ind = len(m.group(1))
        fid, name = m.group(2), m.group(3)
        x, y, w, h = (float(m.group(i)) for i in (4, 5, 6, 7))
        while stack and stack[-1][0] >= ind:
            stack.pop()
        ax = x + sum(s[2] for s in stack)
        ay = y + sum(s[3] for s in stack)
        if w == 393 and h == 852:
            out.setdefault(fid, (ax, ay, w, h, name))
        stack.append((ind, fid, x, y))
    return out


def main():
    screens = parse_screens(META)
    im = Image.open(CANVAS_PNG)
    W, H = im.size

    # The PNG is the whole page-01 canvas. Its natural size is reported by MCP
    # as original_width/original_height for the CANVAS node. We need that to
    # derive the scale from Figma units to PNG pixels.
    # canvas node 4017:11241 -> original 4932 x 6536 (from the MCP screenshot meta)
    CANVAS_FIGMA_W = 4932
    CANVAS_FIGMA_H = 6536
    scale = W / CANVAS_FIGMA_W

    print(f"canvas png {W}x{H}  scale={scale:.5f}")
    print(f"{len(screens)} screens found in metadata\n")

    for node, (slug, label) in TARGETS.items():
        if node not in screens:
            print(f"MISS {node} {label}")
            continue
        ax, ay, w, h, name = screens[node]
        # Figma canvas coords -> PNG px. The PNG is a render of the canvas node,
        # so canvas-space origin maps to PNG origin.
        x0 = int(round(ax * scale))
        y0 = int(round(ay * scale))
        x1 = int(round((ax + w) * scale))
        y1 = int(round((ay + h) * scale))
        x0, y0 = max(0, x0), max(0, y0)
        x1, y1 = min(W, x1), min(H, y1)
        if x1 <= x0 or y1 <= y0:
            print(f"SKIP {node} {label}: crop box out of range "
                  f"({x0},{y0})-({x1},{y1})")
            continue
        crop = im.crop((x0, y0, x1, y1))
        out = f"{OUT}/{slug}_{node.replace(':', '-')}.png"
        crop.save(out)
        print(f"ok   {slug:12s} {node:12s} {label:20s} "
              f"box=({x0},{y0})-({x1},{y1}) size={crop.size}")


if __name__ == "__main__":
    main()
