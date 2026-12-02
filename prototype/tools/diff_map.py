#!/usr/bin/env python3
"""生成逐行差异报告：哪些区域偏差最大，帮助定位布局问题。
同时输出一张「差异热力图」PNG（红=差异大）。
"""
import json
import struct
import subprocess
import sys
import zlib
from pathlib import Path

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
GEN = Path("screens/generated")
REF = Path("screens")
OUT = Path("screens/verify")
OUT.mkdir(parents=True, exist_ok=True)


def png_rgba(path):
    raw = Path(path).read_bytes()
    pos = 8
    W = H = ct = 0
    idat = b""
    while pos < len(raw):
        ln = struct.unpack(">I", raw[pos:pos + 4])[0]
        typ = raw[pos + 4:pos + 8]
        data = raw[pos + 8:pos + 8 + ln]
        if typ == b"IHDR":
            W, H, _bd, ct = struct.unpack(">IIBB", data[:10])
        elif typ == b"IDAT":
            idat += data
        pos += 12 + ln
    d = zlib.decompress(idat)
    nch = {0: 1, 2: 3, 4: 2, 6: 4}[ct]
    stride = W * nch
    pix = bytearray(H * stride)
    prev = bytearray(stride)
    i = 0
    for yy in range(H):
        ft = d[i]; i += 1
        line = bytearray(d[i:i + stride]); i += stride
        if ft == 1:
            for k in range(nch, stride):
                line[k] = (line[k] + line[k - nch]) & 255
        elif ft == 2:
            for k in range(stride):
                line[k] = (line[k] + prev[k]) & 255
        elif ft == 3:
            for k in range(stride):
                a = line[k - nch] if k >= nch else 0
                line[k] = (line[k] + ((a + prev[k]) >> 1)) & 255
        elif ft == 4:
            for k in range(stride):
                a = line[k - nch] if k >= nch else 0
                b = prev[k]
                c = prev[k - nch] if k >= nch else 0
                pp = a + b - c
                pa, pb, pc = abs(pp - a), abs(pp - b), abs(pp - c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                line[k] = (line[k] + pr) & 255
        pix[yy * stride:(yy + 1) * stride] = line
        prev = line
    rgba = bytearray(W * H * 4)
    for y in range(H):
        o = y * stride
        for x in range(W):
            i2 = o + x * nch
            j = (y * W + x) * 4
            if ct == 6:
                rgba[j:j+4] = pix[i2:i2+4]
            elif ct == 2:
                rgba[j:j+3] = pix[i2:i2+3]; rgba[j+3] = 255
            elif ct == 0:
                v = pix[i2]; rgba[j] = rgba[j+1] = rgba[j+2] = v; rgba[j+3] = 255
            elif ct == 4:
                v = pix[i2]; rgba[j] = rgba[j+1] = rgba[j+2] = v; rgba[j+3] = pix[i2+1]
    return W, H, bytes(rgba)


def encode_png(w, h, rgba):
    comp = zlib.compress(b"".join(
        b"\x00" + rgba[y*w*4:(y+1)*w*4] for y in range(h)), 9)

    def chunk(t, data):
        c = t + data
        return struct.pack(">I", len(data)) + c + struct.pack(">I", zlib.crc32(c) & 0xFFFFFFFF)

    p = b"\x89PNG\r\n\x1a\n"
    p += chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
    p += chunk(b"IDAT", comp)
    p += chunk(b"IEND", b"")
    return p


def analyze(gh, ref):
    shot = OUT / f"_s_{gh.stem}.png"
    subprocess.run([
        CHROME, "--headless=new", "--disable-gpu", "--no-sandbox",
        "--hide-scrollbars", "--window-size=393,852",
        f"--screenshot={shot}", "--virtual-time-budget=4000",
        "file://" + str(gh.resolve())], capture_output=True, timeout=90)
    if not shot.exists():
        return
    rw, rh = png_size = struct.unpack(">II", Path(ref).read_bytes()[16:24])
    a = OUT / f"_r_{gh.stem}.png"
    b = OUT / f"_b_{gh.stem}.png"
    subprocess.run(["sips", "-z", str(rh), str(rw), str(ref), "--out", str(a)], capture_output=True)
    subprocess.run(["sips", "-z", str(rh), str(rw), str(shot), "--out", str(b)], capture_output=True)
    W1, H1, d1 = png_rgba(a)
    W2, H2, d2 = png_rgba(b)
    w, h = min(W1, W2), min(H1, H2)
    heat = bytearray(w * h * 4)
    bands = []
    BAND = 40  # 每 20px(逻辑) 一带
    for by in range(0, h, BAND):
        diff = 0
        cnt = 0
        for y in range(by, min(by + BAND, h)):
            o1 = y * W1 * 4
            o2 = y * W2 * 4
            for x in range(w):
                i1, i2 = o1 + x * 4, o2 + x * 4
                dd = max(abs(d1[i1]-d2[i2]), abs(d1[i1+1]-d2[i2+1]), abs(d1[i1+2]-d2[i2+2]))
                if dd > 32:
                    diff += 1
                cnt += 1
        bands.append((by / 2, diff / max(cnt, 1)))
    for y in range(h):
        o1 = y * W1 * 4
        o2 = y * W2 * 4
        for x in range(w):
            i1, i2 = o1 + x * 4, o2 + x * 4
            dd = max(abs(d1[i1]-d2[i2]), abs(d1[i1+1]-d2[i2+1]), abs(d1[i1+2]-d2[i2+2]))
            j = (y * w + x) * 4
            if dd > 32:
                heat[j] = 255; heat[j+1] = 0; heat[j+2] = 0; heat[j+3] = 255
            else:
                g = int(255 * (1 - dd / 32))
                heat[j] = g; heat[j+1] = g; heat[j+2] = g; heat[j+3] = 255
    Path(OUT / f"{gh.stem}_heat.png").write_bytes(encode_png(w, h, bytes(heat)))
    print(f"\n=== {gh.stem} ===")
    for ly, ratio in bands:
        if ratio > 0.03:
            bar = "#" * int(ratio * 50)
            print(f"  y={ly:6.0f}px  {ratio*100:5.1f}% {bar}")


def main():
    for gh in sorted(GEN.glob("*.html")):
        sid = gh.stem.rsplit("_", 1)[-1]
        for cand in REF.glob(f"*_{sid}.png"):
            analyze(gh, cand)
            break


if __name__ == "__main__":
    main()
