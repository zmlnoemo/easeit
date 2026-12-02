#!/usr/bin/env python3
"""分析 Figma 截图中 Figma 选中框（#0D99FF）的位置，推导 Figma 坐标 -> 截图像素 的变换。

用法:
    python3 tools/figma_find_selection.py <screenshot.png>

依赖: 仅标准库（PNG 解码用 zlib）。
"""
import json
import struct
import sys
import zlib
from pathlib import Path


def read_png(path):
    """返回 (width, height, rgba_bytes)，支持 8bit RGB/RGBA 非隔行 PNG。"""
    data = Path(path).read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n", "not a png"
    pos = 8
    idat = bytearray()
    w = h = bitd = ctype = None
    plte = None
    while pos < len(data):
        (ln,) = struct.unpack(">I", data[pos:pos + 4])
        typ = data[pos + 4:pos + 8]
        chunk = data[pos + 8:pos + 8 + ln]
        pos += 12 + ln
        if typ == b"IHDR":
            w, h, bitd, ctype = struct.unpack(">IIBB", chunk[:10])
        elif typ == b"PLTE":
            plte = chunk
        elif typ == b"IDAT":
            idat += chunk
        elif typ == b"IEND":
            break
    assert bitd == 8, f"unsupported bit depth {bitd}"
    nch = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[ctype]
    raw = zlib.decompress(bytes(idat))
    stride = w * nch
    out = bytearray(h * stride)
    prev = bytearray(stride)
    p = 0
    for y in range(h):
        ft = raw[p]
        p += 1
        line = bytearray(raw[p:p + stride])
        p += stride
        if ft == 1:
            for i in range(nch, stride):
                line[i] = (line[i] + line[i - nch]) & 0xFF
        elif ft == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 0xFF
        elif ft == 3:
            for i in range(stride):
                a = line[i - nch] if i >= nch else 0
                line[i] = (line[i] + ((a + prev[i]) >> 1)) & 0xFF
        elif ft == 4:
            for i in range(stride):
                a = line[i - nch] if i >= nch else 0
                b = prev[i]
                c = prev[i - nch] if i >= nch else 0
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                line[i] = (line[i] + pr) & 0xFF
        out[y * stride:(y + 1) * stride] = line
        prev = line

    # 转 RGBA
    rgba = bytearray(w * h * 4)
    for i in range(w * h):
        if ctype == 6:
            rgba[i * 4:i * 4 + 4] = out[i * 4:i * 4 + 4]
        elif ctype == 2:
            rgba[i * 4:i * 4 + 3] = out[i * 3:i * 3 + 3]
            rgba[i * 4 + 3] = 255
        elif ctype == 0:
            v = out[i]
            rgba[i * 4:i * 4 + 4] = bytes((v, v, v, 255))
        elif ctype == 4:
            v = out[i * 2]
            rgba[i * 4:i * 4 + 4] = bytes((v, v, v, out[i * 2 + 1]))
        elif ctype == 3:
            idx = out[i]
            rgba[i * 4:i * 4 + 3] = plte[idx * 3:idx * 3 + 3]
            rgba[i * 4 + 3] = 255
    return w, h, rgba


def find_selection(w, h, rgba, target=(13, 153, 255), tol=40):
    """返回命中 #0D99FF 选中框的像素包围盒列表。"""
    tr, tg, tb = target
    xs, ys = [], []
    step = 1
    for y in range(0, h, step):
        base = y * w * 4
        for x in range(0, w, step):
            i = base + x * 4
            if (abs(rgba[i] - tr) <= tol and abs(rgba[i + 1] - tg) <= tol
                    and abs(rgba[i + 2] - tb) <= tol):
                xs.append(x)
                ys.append(y)
    if not xs:
        return None
    return {"minx": min(xs), "maxx": max(xs), "miny": min(ys), "maxy": max(ys),
            "count": len(xs)}


def main():
    path = sys.argv[1]
    w, h, rgba = read_png(path)
    print(f"size {w}x{h}")
    sel = find_selection(w, h, rgba)
    print("selection:", json.dumps(sel))


if __name__ == "__main__":
    main()
