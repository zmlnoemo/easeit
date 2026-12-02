"""Coarse colour-class map of a reference PNG, for layout reading."""
import sys
from collections import Counter

from PIL import Image

path = sys.argv[1]
ys = int(sys.argv[2]) if len(sys.argv) > 2 else 8
xs = int(sys.argv[3]) if len(sys.argv) > 3 else 6

im = Image.open(path).convert('RGB')
w, h = im.size
px = im.load()


def cls(c):
    r, g, b = c
    if abs(r - 240) < 12 and abs(g - 228) < 12 and abs(b - 135) < 18:
        return 'Y'  # strong yellow
    if abs(r - 133) < 16 and abs(g - 126) < 16 and abs(b - 68) < 20:
        return 'T'  # olive text
    if r > 246 and g > 246 and b > 246:
        return '.'  # white
    if r > 248 and g > 240 and 190 < b < 235:
        return 'p'  # pale yellow
    if b > 230 and r < 235:
        return 'B'  # blue
    if r > 240 and g > 235 and b > 225 and b < 245:
        return 'f'  # off-white / faint yellow
    if r < 150 and g < 150 and b < 150:
        return '#'  # dark grey
    return '+'


print('    ' + ''.join(str((x * xs) // 100 % 10) for x in range(w // xs)))
for y in range(0, h, ys):
    row = ''.join(cls(px[x, y]) for x in range(0, w, xs))
    print(f'{y:>4} {row}')
