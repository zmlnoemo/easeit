#!/usr/bin/env python3
"""为主流程画板裁切矢量/图片素材，并把 asset 引用注入 app.html。
做法：逐个导出画板 PNG（2x），再按节点坐标裁切。
"""
import json
import os
import struct
import sys
import time
import urllib.parse
import urllib.request
import zlib
from pathlib import Path

FILE_KEY = "9z8fa1Ht7mp0IsjbuB2z5I"
TOKEN = os.environ.get("FIGMA_TOKEN")
API = "https://api.figma.com/v1"
SPECS = Path("screens/_struct/specs_main.json")
ASSETS = Path("screens/assets")
BOARDS = Path("screens/boards")
ASSETS.mkdir(parents=True, exist_ok=True)
BOARDS.mkdir(parents=True, exist_ok=True)

# 已有导出可直接复用的
EXISTING = {
    "1213:1809": "screens/主页面_1213_1809.png",
    "1041:2084": "screens/定义社交_1041_2084.png",
    "1362:2768": "screens/定义社交1_1362_2768.png",
    "1143:1469": "screens/模拟对话A_1143_1469.png",
    "1207:1095": "screens/模拟对话B_1207_1095.png",
    "1202:1090": "screens/模拟对话C_1202_1090.png",
}


def get(path, **params):
    url = f"{API}{path}"
    if params:
        url += "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"X-Figma-Token": TOKEN})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.loads(r.read().decode())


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


def crop(src, dst, x, y, w, h, scale=2, transparent=False):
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
    if transparent:
        corners = [bytes(out[0:3]), bytes(out[(CW-1)*4:(CW-1)*4+3]),
                   bytes(out[(CH-1)*CW*4:(CH-1)*CW*4+3]), bytes(out[(CW*CH-1)*4:(CW*CH-1)*4+3])]
        for c in corners:
            for i in range(CW*CH):
                j = i*4
                if abs(out[j]-c[0])+abs(out[j+1]-c[1])+abs(out[j+2]-c[2]) < 32:
                    out[j+3] = 0
    Path(dst).write_bytes(encode_png(CW, CH, bytes(out)))
    return True


def ensure_board(sid):
    """确保画板 PNG 存在（优先复用已有导出）。"""
    if sid in EXISTING and Path(EXISTING[sid]).exists():
        return Path(EXISTING[sid])
    out = BOARDS / f"{sid.replace(':', '_')}.png"
    if out.exists():
        return out
    return None  # 不在线请求，避免 Figma 限流；后续可增量补


def collect_vecs(tree):
    out = []

    def rec(n):
        if n.get("t") == "VECTOR":
            out.append(n)
        for k in n.get("kids") or []:
            rec(k)

    rec(tree)
    return out


def main():
    specs = json.loads(SPECS.read_text())
    asset_map = {}   # nodeId -> filename
    manifest = []

    for sid, spec in specs.items():
        vecs = collect_vecs(spec["tree"])
        if not vecs:
            continue
        board = ensure_board(sid)
        if not board:
            print("no board for", sid)
            continue
        src = png_rgba(board)
        root = spec["tree"]
        for v in vecs:
            w, h = v.get("w", 0), v.get("h", 0)
            if w < 3 or h < 3:
                continue
            fn = f"m_{sid.replace(':', '_')}_{v['id'].replace(':', '_')}.png"
            dst = ASSETS / fn
            if not dst.exists():
                if not crop(src, dst, v["x"], v["y"], w, h, 2, transparent=True):
                    continue
            asset_map[v["id"]] = fn
            manifest.append({"node": v["id"], "page": spec["key"], "file": fn,
                             "x": v["x"], "y": v["y"], "w": w, "h": h})

    Path("screens/_struct/asset_map.json").write_text(
        json.dumps(asset_map, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n素材 {len(asset_map)} 个，覆盖 {len({m['page'] for m in manifest})} 页")


if __name__ == "__main__":
    main()
