#!/usr/bin/env python3
"""纯标准库 PNG 裁切 / 缩放工具（无 PIL 依赖）。

支持：
  crop   按像素框裁切
  scale  最近邻缩放
  join   横向拼接多张
"""
import struct
import sys
import zlib
from pathlib import Path


# ---------------------------------------------------------------- PNG I/O
def read_png(path):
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


def write_png(path, w, h, rgba):
    raw = bytearray()
    stride = w * 4
    for y in range(h):
        raw.append(0)
        raw += rgba[y * stride:(y + 1) * stride]
    comp = zlib.compress(bytes(raw), 6)

    def chunk(typ, data):
        c = struct.pack(">I", len(data)) + typ + data
        return c + struct.pack(">I", zlib.crc32(typ + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
    png += chunk(b"IDAT", comp)
    png += chunk(b"IEND", b"")
    Path(path).write_bytes(png)


# ---------------------------------------------------------------- ops
def crop(w, h, rgba, x0, y0, x1, y1):
    x0 = max(0, min(x0, w)); x1 = max(0, min(x1, w))
    y0 = max(0, min(y0, h)); y1 = max(0, min(y1, h))
    cw, ch = x1 - x0, y1 - y0
    out = bytearray(cw * ch * 4)
    for y in range(ch):
        src = ((y + y0) * w + x0) * 4
        out[y * cw * 4:(y + 1) * cw * 4] = rgba[src:src + cw * 4]
    return cw, ch, out


def scale(w, h, rgba, nw, nh):
    out = bytearray(nw * nh * 4)
    for y in range(nh):
        sy = min(h - 1, y * h // nh)
        rowbase = sy * w * 4
        for x in range(nw):
            sx = min(w - 1, x * w // nw)
            s = rowbase + sx * 4
            d = (y * nw + x) * 4
            out[d:d + 4] = rgba[s:s + 4]
    return nw, nh, out


def hjoin(imgs, gap=0, bg=(255, 255, 255, 255)):
    if not imgs:
        return None
    tw = sum(i[0] for i in imgs) + gap * (len(imgs) - 1)
    th = max(i[1] for i in imgs)
    out = bytearray(tw * th * 4)
    for i in range(tw * th):
        out[i * 4:i * 4 + 4] = bytes(bg)
    x = 0
    for (iw, ih, irgba) in imgs:
        for y in range(ih):
            d = (y * tw + x) * 4
            s = y * iw * 4
            out[d:d + iw * 4] = irgba[s:s + iw * 4]
        x += iw + gap
    return tw, th, out


def vjoin(imgs, gap=0, bg=(255, 255, 255, 255)):
    if not imgs:
        return None
    tw = max(i[0] for i in imgs)
    th = sum(i[1] for i in imgs) + gap * (len(imgs) - 1)
    out = bytearray(tw * th * 4)
    for i in range(tw * th):
        out[i * 4:i * 4 + 4] = bytes(bg)
    y = 0
    for (iw, ih, irgba) in imgs:
        for yy in range(ih):
            d = ((y + yy) * tw) * 4
            s = yy * iw * 4
            out[d:d + iw * 4] = irgba[s:s + iw * 4]
        y += ih + gap
    return tw, th, out
