#!/usr/bin/env python3
"""裁切 IMAGE 填充的节点（头像、插画等），输出 img_map.json 供 build_app 使用。"""
import json
import struct
import sys
import zlib
from pathlib import Path

CACHE = Path("screens/_struct/file_full.json")
SPECS = Path("screens/_struct/specs_main.json")
ASSETS = Path("screens/assets")
OUTMAP = Path("screens/_struct/img_map.json")

EXISTING = {
    "1213:1809": "screens/主页面_1213_1809.png",
    "1041:2084": "screens/定义社交_1041_2084.png",
    "1362:2768": "screens/定义社交1_1362_2768.png",
    "1143:1469": "screens/模拟对话A_1143_1469.png",
    "1207:1095": "screens/模拟对话B_1207_1095.png",
    "1202:1090": "screens/模拟对话C_1202_1090.png",
}


def png_rgba(path):
    raw = Path(path).read_bytes()
    pos = 8
    W = H = ct = 0
    idat = b""
    while pos < len(raw):
        ln = struct.unpack(">I", raw[pos:pos+4])[0]
        typ = raw[pos+4:pos+8]
        data = raw[pos+8:pos+8+ln]
        if typ == b"IHDR":
            W, H, _bd, ct = struct.unpack(">IIBB", data[:10])
        elif typ == b"IDAT":
            idat += data
        pos += 12 + ln
    d = zlib.decompress(idat)
    nch = {0:1, 2:3, 4:2, 6:4}[ct]
    stride = W*nch
    pix = bytearray(H*stride); prev = bytearray(stride); i = 0
    for yy in range(H):
        ft = d[i]; i += 1
        line = bytearray(d[i:i+stride]); i += stride
        if ft == 1:
            for k in range(nch, stride): line[k] = (line[k]+line[k-nch]) & 255
        elif ft == 2:
            for k in range(stride): line[k] = (line[k]+prev[k]) & 255
        elif ft == 3:
            for k in range(stride):
                a = line[k-nch] if k >= nch else 0
                line[k] = (line[k]+((a+prev[k])>>1)) & 255
        elif ft == 4:
            for k in range(stride):
                a = line[k-nch] if k >= nch else 0
                b = prev[k]
                c = prev[k-nch] if k >= nch else 0
                pp = a+b-c
                pa, pb, pc = abs(pp-a), abs(pp-b), abs(pp-c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                line[k] = (line[k]+pr) & 255
        pix[yy*stride:(yy+1)*stride] = line
        prev = line
    rgba = bytearray(W*H*4)
    for y in range(H):
        o = y*stride
        for x in range(W):
            i2 = o+x*nch; j = (y*W+x)*4
            if ct == 6: rgba[j:j+4] = pix[i2:i2+4]
            elif ct == 2: rgba[j:j+3] = pix[i2:i2+3]; rgba[j+3] = 255
            elif ct == 0:
                v = pix[i2]; rgba[j]=rgba[j+1]=rgba[j+2]=v; rgba[j+3]=255
            elif ct == 4:
                v = pix[i2]; rgba[j]=rgba[j+1]=rgba[j+2]=v; rgba[j+3]=pix[i2+1]
    return W, H, bytes(rgba)


def encode_png(w, h, rgba):
    comp = zlib.compress(b"".join(b"\x00"+rgba[y*w*4:(y+1)*w*4] for y in range(h)), 9)

    def chunk(t, data):
        c = t + data
        return struct.pack(">I", len(data)) + c + struct.pack(">I", zlib.crc32(c) & 0xFFFFFFFF)

    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", comp) + chunk(b"IEND", b""))


def crop(src, dst, x, y, w, h, scale=2):
    W, H, px = src
    X, Y = int(x*scale), int(y*scale)
    CW, CH = int(w*scale), int(h*scale)
    if CW < 1 or CH < 1:
        return False
    X = max(0, min(X, W-1)); Y = max(0, min(Y, H-1))
    CW = min(CW, W-X); CH = min(CH, H-Y)
    out = bytearray(CW*CH*4)
    for yy in range(CH):
        so = ((Y+yy)*W + X)*4
        out[yy*CW*4:(yy+1)*CW*4] = px[so:so+CW*4]
    Path(dst).write_bytes(encode_png(CW, CH, bytes(out)))
    return True


def main():
    data = json.loads(CACHE.read_text())
    page = data["document"]["children"][0]
    idx = {}

    def build(n):
        idx[n.get("id")] = n
        for c in n.get("children") or []:
            build(c)

    build(page)
    specs = json.loads(SPECS.read_text())
    img_map = {}

    for sid, spec in specs.items():
        if sid not in EXISTING or not Path(EXISTING[sid]).exists():
            continue
        src = png_rgba(EXISTING[sid])
        rbb = idx[sid].get("absoluteBoundingBox") or {}
        found = []

        def scan(n):
            for f in (n.get("fills") or []):
                if f.get("type") == "IMAGE":
                    found.append(n)
                    break
            for c in (n.get("children") or []):
                scan(c)

        scan(idx[sid])
        for n in found:
            bb = n.get("absoluteBoundingBox") or {}
            if not bb or not bb.get("width") or not bb.get("height"):
                continue
            x = bb["x"] - rbb.get("x", 0)
            y = bb["y"] - rbb.get("y", 0)
            fn = f"img_{sid.replace(':', '_')}_{n['id'].replace(':', '_')}.png"
            dst = ASSETS / fn
            if not dst.exists():
                if not crop(src, dst, x, y, bb["width"], bb["height"], 2):
                    continue
            img_map[n["id"]] = fn
        print(f"{spec['key']:18} 图片节点 {len(found)}")

    OUTMAP.write_text(json.dumps(img_map, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n共 {len(img_map)} 个图片填充节点 → {OUTMAP}")


if __name__ == "__main__":
    main()
