"""Crop a reference PNG into stacked tiles and save as PNGs for visual reading."""
import sys
from pathlib import Path

from PIL import Image

src = Path(sys.argv[1])
out = Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
im = Image.open(src).convert('RGB')
w, h = im.size
ys = int(sys.argv[3]) if len(sys.argv) > 3 else 200
scale = float(sys.argv[4]) if len(sys.argv) > 4 else 2.0

for i, y in enumerate(range(0, h, ys)):
    c = im.crop((0, y, w, min(y + ys, h)))
    if scale != 1.0:
        c = c.resize((int(c.width * scale), int(c.height * scale)), Image.LANCZOS)
    p = out / f'{src.stem}_{i:02d}_{y:04d}.png'
    c.save(p)
    print(p)
