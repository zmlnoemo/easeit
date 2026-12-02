#!/usr/bin/env python3
"""用 headless Chrome 截图 + 纯像素比对，量化「生成HTML」与「Figma原图」的保真度。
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


def png_size(path):
    b = Path(path).read_bytes()
    return struct.unpack(">II", b[16:24])


def decode_png(p):
    raw = Path(p).read_bytes()
    pos = 8
    w = h = ct = 0
    idat = b""
    while pos < len(raw):
        ln = struct.unpack(">I", raw[pos:pos + 4])[0]
        typ = raw[pos + 4:pos + 8]
        data = raw[pos + 8:pos + 8 + ln]
        if typ == b"IHDR":
            w, h, _bd, ct = struct.unpack(">IIBB", data[:10])
        elif typ == b"IDAT":
            idat += data
        pos += 12 + ln
    d = zlib.decompress(idat)
    nch = {0: 1, 2: 3, 4: 2, 6: 4}[ct]
    stride = w * nch
    out = bytearray(h * stride)
    prev = bytearray(stride)
    i = 0
    for y in range(h):
        ft = d[i]; i += 1
        line = bytearray(d[i:i + stride]); i += stride
        if ft == 1:
            for x in range(nch, stride):
                line[x] = (line[x] + line[x - nch]) & 255
        elif ft == 2:
            for x in range(stride):
                line[x] = (line[x] + prev[x]) & 255
        elif ft == 3:
            for x in range(stride):
                a = line[x - nch] if x >= nch else 0
                line[x] = (line[x] + ((a + prev[x]) >> 1)) & 255
        elif ft == 4:
            for x in range(stride):
                a = line[x - nch] if x >= nch else 0
                b = prev[x]
                c = prev[x - nch] if x >= nch else 0
                pp = a + b - c
                pa, pb, pc = abs(pp - a), abs(pp - b), abs(pp - c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                line[x] = (line[x] + pr) & 255
        out[y * stride:(y + 1) * stride] = line
        prev = line
    return w, h, nch, bytes(out)


def shoot(html, out_png, w=440, h=900):
    cmd = [
        CHROME, "--headless=new", "--disable-gpu", "--no-sandbox",
        "--hide-scrollbars", f"--window-size={w},{h}",
        f"--screenshot={out_png}", "--virtual-time-budget=4000",
        "file://" + str(Path(html).resolve()),
    ]
    subprocess.run(cmd, capture_output=True, timeout=90)
    return Path(out_png).exists()


def main():
    pairs = []
    for gh in sorted(GEN.glob("*.html")):
        sid = gh.stem.rsplit("_", 1)[-1]
        for cand in REF.glob(f"*_{sid}.png"):
            pairs.append((gh, cand))
            break
    if not pairs:
        print("no pairs")
        return

    rows = []
    for gh, ref in pairs:
        shot = OUT / f"{gh.stem}_shot.png"
        if not shoot(gh, shot):
            print(f"{gh.stem:34} SCREENSHOT FAIL")
            continue
        rw, rh = png_size(ref)
        a = OUT / f"_r_{gh.stem}.png"
        b = OUT / f"_s_{gh.stem}.png"
        subprocess.run(["sips", "-z", str(rh), str(rw), str(ref), "--out", str(a)], capture_output=True)
        subprocess.run(["sips", "-z", str(rh), str(rw), str(shot), "--out", str(b)], capture_output=True)
        try:
            w1, h1, c1, d1 = decode_png(a)
            w2, h2, c2, d2 = decode_png(b)
        except Exception as e:
            print(f"{gh.stem:34} DECODE FAIL {e}")
            continue
        w, h = min(w1, w2), min(h1, h2)
        same = 0
        total = w * h
        for y in range(h):
            o1, o2 = y * w1 * c1, y * w2 * c2
            for x in range(w):
                i1, i2 = o1 + x * c1, o2 + x * c2
                r = abs(d1[i1] - d2[i2])
                g = abs(d1[i1 + 1] - d2[i2 + 1]) if c1 > 1 and c2 > 1 else 0
                bl = abs(d1[i1 + 2] - d2[i2 + 2]) if c1 > 2 and c2 > 2 else 0
                if max(r, g, bl) <= 32:
                    same += 1
        ratio = same / total if total else 0
        rows.append((gh.stem, rw, rh, ratio))
        print(f"{gh.stem:36} ref={rw}x{rh}  match={ratio*100:5.1f}%")

    if rows:
        avg = sum(r[3] for r in rows) / len(rows)
        print(f"\n平均像素匹配率: {avg*100:.1f}%  ({len(rows)} 个画板)")


if __name__ == "__main__":
    main()
