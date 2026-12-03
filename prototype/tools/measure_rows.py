#!/usr/bin/env python3
"""Detailed landmark measurement of the records reference PNG bottom/hero areas."""
import sys
from PIL import Image

P = sys.argv[1] if len(sys.argv) > 1 else "/Users/zml/aiwork/easeit/figma-ref/records_4046-12394.png"
im = Image.open(P).convert("RGB")
W, H = im.size
px = im.load()


def rowprofile(y0, y1, label):
    print(f"\n--- {label} rows {y0}..{y1} ---")
    prev = None
    for y in range(y0, y1):
        # run-length encode the row
        runs = []
        cur = px[0, y]
        n = 1
        for x in range(1, W):
            c = px[x, y]
            if c == cur:
                n += 1
            else:
                runs.append((cur, n)); cur = c; n = 1
        runs.append((cur, n))
        sig = [(i, "#%02X%02X%02X" % c, n) for i, (c, n) in enumerate(runs) if n >= 6]
        print(f"y={y}: " + "  ".join(f"@{i}:{h}x{n}" for i, h, n in sig))


# tab bar region
rowprofile(756, 772, "tab bar top")
rowprofile(806, 822, "tab labels")
rowprofile(830, 852, "home indicator")

# hero region
rowprofile(0, 4, "hero top")
rowprofile(108, 145, "nav chevrons")
rowprofile(215, 226, "panel top edge")
rowprofile(232, 262, "rating header")
rowprofile(455, 475, "review header")
