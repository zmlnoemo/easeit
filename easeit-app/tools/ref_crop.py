"""Crop a region of a PNG and upscale it for OCR."""
import sys
from pathlib import Path

from PIL import Image

src = Path(sys.argv[1])
x0, y0, x1, y1 = (int(v) for v in sys.argv[2:6])
scale = float(sys.argv[6]) if len(sys.argv) > 6 else 3.0
out = Path(sys.argv[7]) if len(sys.argv) > 7 else Path('/tmp/ocr_crop.png')

im = Image.open(src).convert('RGB')
c = im.crop((x0, y0, x1, y1))
c = c.resize((int(c.width * scale), int(c.height * scale)), Image.LANCZOS)
c.save(out)
print(out)
