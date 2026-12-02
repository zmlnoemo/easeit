#!/usr/bin/env python3
"""像素级对比：线上截图 vs Figma 参考 PNG，输出逐行/逐块差异热力图与量化指标。"""
import sys
from pathlib import Path

from PIL import Image, ImageChops

REF = Path("/Users/zml/aiwork/easeit/figma-ref")
LIVE = REF / "e2e" / "live"


def norm(img, size=(393, 852)):
    return img.convert("RGB").resize(size, Image.LANCZOS)


def diff(ref_path, live_path, out_path):
    ref = norm(Image.open(ref_path))
    live = norm(Image.open(live_path))
    d = ImageChops.difference(ref, live).convert("L")
    bbox = d.getbbox()
    px = list(d.getdata())
    n = len(px)
    changed = sum(1 for v in px if v > 24)
    # 按行统计
    w, h = d.size
    rows = []
    for y in range(h):
        row = sum(1 for v in px[y * w:(y + 1) * w] if v > 24)
        if row > 0:
            rows.append((y, row))
    # 连续区间
    bands = []
    for y, c in rows:
        if bands and y == bands[-1][1] + 1:
            bands[-1][1] = y
            bands[-1][2] += c
        else:
            bands.append([y, y, c])
    bands.sort(key=lambda b: -b[2])
    # 叠加图
    ov = Image.blend(ref, live, 0.5)
    ov.save(out_path)
    return {
        "ref": ref_path.name, "live": live_path.name,
        "changed_pct": round(changed * 100.0 / n, 2),
        "bbox": bbox,
        "top_bands": [(b[0], b[1], b[2]) for b in bands[:12]],
    }


PAIRS = [
    ("home_v3_4046-12121.png", "home.png"),
    ("home_v2_4046-11993.png", "home.png"),
    ("home_4046-11867.png", "home.png"),
    ("records_v3_4049-16654_cached.png", "records.png"),
    ("records_4046-12394.png", "records.png"),
    ("render_report_official.png", "report.png"),
    ("render_report_detail_official.png", "report.png"),
    ("assist_4048-14392_cached.png", "assist.png"),
]

if __name__ == "__main__":
    outdir = REF / "e2e" / "diff"
    outdir.mkdir(parents=True, exist_ok=True)
    for ref, live in PAIRS:
        rp, lp = REF / ref, LIVE / live
        if not rp.exists() or not lp.exists():
            print(f"SKIP {ref} / {live}")
            continue
        r = diff(rp, lp, outdir / f"ov_{live}")
        print(f"{ref:<42} vs {live:<12} changed={r['changed_pct']:>5}%  bbox={r['bbox']}")
        for b in r["top_bands"]:
            print(f"      band y={b[0]:>4}-{b[1]:<4} px={b[2]}")
