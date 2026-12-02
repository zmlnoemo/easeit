#!/usr/bin/env python3
"""修正版保真度验证：
- 生成页固定 393x852（1x）
- 设计稿 PNG 是 2x (786x1704)，统一缩到 1x 后逐像素比对
- 输出逐带差异 + 热力图
"""
import struct
import subprocess
import zlib
from pathlib import Path

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
GEN = Path("screens/generated")
REF = Path("screens")
OUT = Path("screens/verify")
OUT.mkdir(parents=True, exist_ok=True)

PNG_MAP = {
    "P1_主页面": "主页面_1213_1809.png",
    "P1a_定义社交": "定义社交_1041_2084.png",
    "P1a2_定义社交1": "定义社交1_1362_2768.png",
    "P4_实战_无辅助": "模拟对话A_1143_1469.png",
    "P4_实战_有辅助": "模拟对话B_1207_1095.png",
    "P2_模拟训练": "模拟对话C_1202_1090.png",
}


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


def main():
    for gh in sorted(GEN.glob("*.html")):
        sid = gh.stem.rsplit("_", 1)[-1]
        ref_name = None
        for nm, fn in PNG_MAP.items():
            if fn.endswith(f"_{sid}.png"):
                ref_name = fn
                break
        if not ref_name:
            continue
        name = ref_name.rsplit("_", 1)[0]
        ref = REF / ref_name
        if not ref.exists():
            continue
        shot = OUT / f"_s_{gh.stem}.png"
        # 精确 393x852 视口 + deviceScaleFactor=1
        subprocess.run([
            CHROME, "--headless=new", "--disable-gpu", "--no-sandbox",
            "--hide-scrollbars", "--force-device-scale-factor=1",
            "--window-size=393,852", "--default-background-color=FFFFFFFF",
            f"--screenshot={shot}", "--virtual-time-budget=4000",
            "file://" + str(gh.resolve())], capture_output=True, timeout=90)
        if not shot.exists():
            print(f"{name}: shot fail")
            continue
        # 设计稿 2x → 1x
        r1 = OUT / f"_r1_{gh.stem}.png"
        subprocess.run(["sips", "-z", "852", "393", str(ref), "--out", str(r1)], capture_output=True)
        W1, H1, d1 = png_rgba(r1)
        W2, H2, d2 = png_rgba(shot)
        w, h = min(W1, W2), min(H1, H2)
        same = 0
        total = w * h
        heat = bytearray(w * h * 4)
        band = 50
        bands = []
        for by in range(0, h, band):
            diff = cnt = 0
            for y in range(by, min(by + band, h)):
                o1 = y * W1 * 4
                o2 = y * W2 * 4
                for x in range(w):
                    i1, i2 = o1 + x * 4, o2 + x * 4
                    dd = max(abs(d1[i1]-d2[i2]), abs(d1[i1+1]-d2[i2+1]), abs(d1[i1+2]-d2[i2+2]))
                    if dd > 32:
                        diff += 1
                    else:
                        same += 1
                    cnt += 1
            bands.append((by, diff / max(cnt, 1)))
        for y in range(h):
            o1 = y * W1 * 4
            o2 = y * W2 * 4
            for x in range(w):
                i1, i2 = o1 + x * 4, o2 + x * 4
                dd = max(abs(d1[i1]-d2[i2]), abs(d1[i1+1]-d2[i2+1]), abs(d1[i1+2]-d2[i2+2]))
                j = (y * w + x) * 4
                if dd > 32:
                    heat[j]=255; heat[j+1]=0; heat[j+2]=0; heat[j+3]=255
                else:
                    g = int(255*(1-dd/32))
                    heat[j]=g; heat[j+1]=g; heat[j+2]=g; heat[j+3]=255
        Path(OUT / f"{gh.stem}_heat.png").write_bytes(encode_png(w, h, bytes(heat)))
        ratio = same/total
        print(f"\n=== {name} === match={ratio*100:.1f}%  ({w}x{h})")
        for by, r in bands:
            if r > 0.05:
                print(f"   y={by:4}px {r*100:5.1f}% {'#'*int(r*40)}")


if __name__ == "__main__":
    main()
