#!/usr/bin/env python3
"""Pixel-level fidelity diff: Figma reference vs live page.

Produces:
  * per-band difference percentage
  * a side-by-side PNG + a heat-map PNG
  * a machine-readable summary of structural landmarks in both images
"""
import sys
from pathlib import Path

from PIL import Image, ImageChops

OUT = Path("/Users/zml/aiwork/easeit/figma-ref/e2e/fidelity")


def load(p):
    im = Image.open(p).convert("RGB")
    if im.size != (393, 852):
        im = im.resize((393, 852), Image.LANCZOS)
    return im


def main(ref_p, live_p, tag):
    ref = load(ref_p)
    live = load(live_p)
    OUT.mkdir(parents=True, exist_ok=True)

    d = ImageChops.difference(ref, live)
    bbox = d.getbbox()

    # band diff
    rp, lp = ref.load(), live.load()
    print(f"\n===== {tag} =====")
    print(f"diff bbox: {bbox}")
    bands = []
    for y0 in range(0, 852, 25):
        n = tot = 0
        for y in range(y0, min(y0 + 25, 852)):
            for x in range(393):
                a, b = rp[x, y], lp[x, y]
                tot += 1
                if max(abs(a[0] - b[0]), abs(a[1] - b[1]), abs(a[2] - b[2])) > 32:
                    n += 1
        bands.append((y0, n / tot))
    worst = sorted(bands, key=lambda t: -t[1])[:12]
    print("worst bands (y0, diff%):")
    for y0, pct in worst:
        print(f"   y={y0:>3}..{y0+24:>3}  {pct*100:5.1f}%")
    overall = sum(p for _, p in bands) / len(bands)
    print(f"overall band-mean diff: {overall*100:.1f}%")

    # heat map
    heat = Image.new("RGB", (393, 852))
    hp = heat.load()
    for y in range(852):
        for x in range(393):
            a, b = rp[x, y], lp[x, y]
            dd = max(abs(a[0] - b[0]), abs(a[1] - b[1]), abs(a[2] - b[2]))
            if dd > 32:
                hp[x, y] = (255, 0, 0)
            else:
                g = int(255 * (1 - dd / 32))
                hp[x, y] = (g, g, g)
    heat.save(OUT / f"{tag}_heat.png")

    # side by side
    sbs = Image.new("RGB", (393 * 2 + 12, 852), (24, 24, 24))
    sbs.paste(ref, (0, 0))
    sbs.paste(live, (393 + 12, 0))
    sbs.save(OUT / f"{tag}_side.png")
    print(f"wrote {OUT}/{tag}_heat.png and {OUT}/{tag}_side.png")


if __name__ == "__main__":
    main(
        sys.argv[1] if len(sys.argv) > 1 else "/Users/zml/aiwork/easeit/figma-ref/records_4046-12394.png",
        sys.argv[2] if len(sys.argv) > 2 else "/Users/zml/aiwork/easeit/figma-ref/e2e/fidelity/live_records.png",
        sys.argv[3] if len(sys.argv) > 3 else "records",
    )
