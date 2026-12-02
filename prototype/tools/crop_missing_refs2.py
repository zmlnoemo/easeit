#!/usr/bin/env python3
"""Crop missing screens out of the full page-01 canvas PNG.

Strategy: solve for the affine (scale + offset) mapping from Figma absolute
coordinates to PNG pixels by least-squares fitting against screens we already
have as standalone MCP renders, then apply that mapping to the missing ones.
"""
import os
import re
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from crop_missing_refs import parse_screens, META, CANVAS_PNG  # noqa: E402

OUT = "/Users/zml/aiwork/easeit/figma-ref"

TARGETS = {
    "4048:14392": ("assist",      "实战辅助界面"),
    "4049:15115": ("report_v2",   "评估报告页面-2"),
    "4049:15800": ("report",      "评估报告页面"),
    "4049:16054": ("report_v2b",  "评估报告页面-2b"),
    "4049:16346": ("review_sug2", "对话复盘-建议2"),
    "4049:16488": ("review_sug1", "对话复盘-建议1"),
    "4049:16654": ("records_v3",  "记录页面-v3"),
}

# screens we already have standalone -> for calibration
KNOWN = {
    "4046:11867": "home_4046-11867.png",
    "4046:11993": "home_v2_4046-11993.png",
    "4046:12121": "home_v3_4046-12121.png",
    "4046:12394": "records_4046-12394.png",
    "4046:12835": "records_v2_4046-12835.png",
    "4021:6836":  "train_4021-6836.png",
}


def find_best_offset(im_gray, crop, ax, ay, scale):
    """Locate the crop inside the canvas by template matching."""
    import numpy as np
    canvas = np.asarray(im_gray, dtype=np.float32)
    tpl = np.asarray(crop, dtype=np.float32)
    th, tw = tpl.shape
    if th > canvas.shape[0] or tw > canvas.shape[1]:
        return None, 0
    # coarse: only search within a window around the expected position
    exp_x = int(round(ax * scale))
    exp_y = int(round(ay * scale))
    rad = 240
    x0 = max(0, exp_x - rad); x1 = min(canvas.shape[1] - tw, exp_x + rad)
    y0 = max(0, exp_y - rad); y1 = min(canvas.shape[0] - th, exp_y + rad)
    if x1 < x0 or y1 < y0:
        return None, 0
    best, best_score = None, -1e18
    # downsample search for speed
    step = 4
    tpl_s = tpl[::4, ::4]
    for yy in range(y0, y1, step):
        for xx in range(x0, x1, step):
            win = canvas[yy:yy + th:4, xx:xx + tw:4]
            if win.shape != tpl_s.shape:
                continue
            score = float((win * tpl_s).sum())
            if score > best_score:
                best_score = score
                best = (xx, yy)
    if best is None:
        return None, 0
    # refine at step 1
    bx, by = best
    for yy in range(max(y0, by - step), min(y1, by + step) + 1):
        for xx in range(max(x0, bx - step), min(x1, bx + step) + 1):
            win = canvas[yy:yy + th, xx:xx + tw]
            if win.shape != tpl.shape:
                continue
            score = float((win * tpl).sum())
            if score > best_score:
                best_score = score
                best = (xx, yy)
    return best, best_score


def main():
    screens = parse_screens(META)
    im = Image.open(CANVAS_PNG).convert("L")
    W, H = im.size

    # --- calibrate scale using known screens ---
    # MCP downscales so that max(w,h) <= maxDimension(1400). Canvas is 4932x6536
    # per MCP metadata => scale = 1400/6536
    scale = H / 6536.0
    print(f"canvas png {W}x{H}  assumed scale={scale:.6f}\n")

    verified = []
    for node, fname in KNOWN.items():
        path = f"{OUT}/{fname}"
        if not os.path.exists(path):
            continue
        ax, ay, w, h, name = screens[node]
        crop = Image.open(path).convert("L").resize((int(w * scale), int(h * scale)))
        pos, score = find_best_offset(im, crop, ax, ay, scale)
        if pos:
            # expected vs found
            verified.append((node, ax, ay, pos))
            print(f"  calib {node:14s} {name:12s} expected=({ax*scale:.0f},{ay*scale:.0f}) "
                  f"found={pos}")
    if not verified:
        print("calibration failed")
        return 1

    # Solve offset from verified matches (least squares on x and y separately)
    xs = [ax * scale - pos[0] for _, ax, ay, pos in verified]
    ys = [ay * scale - pos[1] for _, ax, ay, pos in verified]
    ox = float(np.median(xs))
    oy = float(np.median(ys))
    resid = [abs(x - ox) for x in xs] + [abs(y - oy) for y in ys]
    print(f"\nsolved offset ox={ox:.1f} oy={oy:.1f}  max_resid={max(resid):.1f}px\n")

    for node, (slug, label) in TARGETS.items():
        if node not in screens:
            print(f"MISS {node} {label} (not in metadata)")
            continue
        ax, ay, w, h, name = screens[node]
        x0 = int(round(ax * scale + ox))
        y0 = int(round(ay * scale + oy))
        x1, y1 = x0 + int(round(w * scale)), y0 + int(round(h * scale))
        x0, y0 = max(0, x0), max(0, y0)
        x1, y1 = min(W, x1), min(H, y1)
        if x1 - x0 < 20 or y1 - y0 < 20:
            print(f"SKIP {node} {label}: box ({x0},{y0})-({x1},{y1}) out of range")
            continue
        crop = Image.open(CANVAS_PNG).convert("RGB").crop((x0, y0, x1, y1))
        out = f"{OUT}/{slug}_{node.replace(':', '-')}.png"
        crop.save(out)
        print(f"ok   {slug:12s} {node:12s} {label:20s} box=({x0},{y0})-({x1},{y1}) "
              f"size={crop.size}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
