from PIL import Image
import sys

path = sys.argv[1]
y0 = int(sys.argv[2]) if len(sys.argv) > 2 else 0
y1 = int(sys.argv[3]) if len(sys.argv) > 3 else None
step = int(sys.argv[4]) if len(sys.argv) > 4 else 8
xstep = int(sys.argv[5]) if len(sys.argv) > 5 else 8

im = Image.open(path).convert('RGB')
w, h = im.size
if y1 is None:
    y1 = h


def cls(c):
    r, g, b = c
    if abs(r - 240) < 16 and abs(g - 228) < 16 and abs(b - 135) < 26:
        return 'Y'
    if abs(r - 133) < 14 and abs(g - 126) < 14 and abs(b - 68) < 18:
        return 'T'
    if r > 248 and g > 248 and b > 248:
        return '.'
    if r > 245 and g > 238 and 195 < b < 225:
        return 'p'
    if b > 225 and r < 230:
        return 'B'
    if r < 150 and g < 150 and b < 150:
        return '#'
    return '+'


for y in range(y0, h, step):
    print('%4d' % y + ' ' + ''.join(cls(im.getpixel((x, y))) for x in range(0, w, xstep)))
