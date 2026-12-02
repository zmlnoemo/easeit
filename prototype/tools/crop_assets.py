#!/usr/bin/env python3
"""从已导出的画板 PNG 中裁切图片素材与矢量图标（不再请求 Figma，避免限流）。
输出 screens/_struct/asset_manifest.json 供 build_html.py 使用。
"""
import json
import struct
import zlib
from pathlib import Path

CACHE = Path("screens/_struct/file_full.json")
OUT = Path("screens/assets")
OUT.mkdir(parents=True, exist_ok=True)

# 已有导出 PNG（画板ID -> 文件名）
PNG_MAP = {
    "1213:1809": "主页面_1213_1809.png",
    "1041:2084": "定义社交_1041_2084.png",
    "1362:2768": "定义社交1_1362_2768.png",
    "1143:1469": "模拟对话A_1143_1469.png",
    "1207:1095": "模拟对话B_1207_1095.png",
    "1202:1090": "模拟对话C_1202_1090.png",
}
SCREEN_OF = {
    "P1_主页面": "1213:1809",
    "P1a_定义社交": "1041:2084",
    "P1a2_定义社交1": "1362:2768",
    "P4_实战_无辅助": "1143:1469",
    "P4_实战_有辅助": "1207:1095",
    "P2_模拟训练": "1202:1090",
    "P3_评估报告": "1273:1703",
    "P3_报告详情": "1288:1437",
    "P5_复盘A": "1193:1877",
    "P5_复盘B": "1198:2273",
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
                rgba[j:j + 4] = pix[i2:i2 + 4]
            elif ct == 2:
                rgba[j:j + 3] = pix[i2:i2 + 3]; rgba[j + 3] = 255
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


def crop(src, dst, x, y, w, h, scale=2, make_transparent=False):
    W, H, px = src
    X, Y = int(round(x * scale)), int(round(y * scale))
    CW, CH = int(round(w * scale)), int(round(h * scale))
    if CW < 1 or CH < 1 or W < 1 or H < 1:
        return False
    X = max(0, min(X, W - 1)); Y = max(0, min(Y, H - 1))
    CW = min(CW, W - X); CH = min(CH, H - Y)
    out = bytearray(CW * CH * 4)
    for yy in range(CH):
        so = ((Y + yy) * W + X) * 4
        out[yy * CW * 4:(yy + 1) * CW * 4] = px[so:so + CW * 4]
    if make_transparent:
        # 收集四角背景色，把接近背景色的像素设为透明
        corners = [out[0:3], out[(CW - 1) * 4:(CW - 1) * 4 + 3],
                   out[(CH - 1) * CW * 4:(CH - 1) * CW * 4 + 3],
                   out[(CW * CH - 1) * 4:(CW * CH - 1) * 4 + 3]]
        for c in corners:
            for i in range(CW * CH):
                j = i * 4
                if (abs(out[j] - c[0]) + abs(out[j+1] - c[1]) + abs(out[j+2] - c[2])) < 26:
                    out[j+3] = 0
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

    # 缓存已解码的画板图
    boards = {}
    for sid, fn in PNG_MAP.items():
        p = Path("screens") / fn
        if p.exists():
            boards[sid] = png_rgba(p)
            print("loaded", fn, boards[sid][0], "x", boards[sid][1])

    manifest = []
    for screen, root_sid in SCREEN_OF.items():
        if root_sid not in boards:
            continue
        root = idx.get(root_sid)
        if not root:
            continue
        rbb = root.get("absoluteBoundingBox") or {}
        src = boards[root_sid]

        # 收集该画板内所有图片填充 + 矢量节点
        targets = []

        def scan(n):
            t = n.get("type")
            bb = n.get("absoluteBoundingBox") or {}
            has_img = any(f.get("type") == "IMAGE" for f in (n.get("fills") or []))
            if has_img or t == "VECTOR":
                targets.append((n, has_img))
            for c in n.get("children") or []:
                scan(c)

        scan(root)

        for n, has_img in targets:
            bb = n.get("absoluteBoundingBox") or {}
            if not bb or not bb.get("width") or not bb.get("height"):
                continue
            w, h = bb["width"], bb["height"]
            if w < 3 or h < 3:
                continue
            x = bb["x"] - rbb["x"]
            y = bb["y"] - rbb["y"]
            tag = "img" if has_img else "vec"
            fn = f"{tag}_{n['id'].replace(':', '_')}.png"
            dst = OUT / fn
            if not dst.exists():
                if not crop(src, dst, x, y, w, h, 2, make_transparent=(not has_img)):
                    continue
            manifest.append({
                "node": n["id"], "screen": screen, "name": n.get("name"),
                "x": round(x, 1), "y": round(y, 1), "w": round(w, 1), "h": round(h, 1),
                "file": fn, "kind": tag,
            })

    Path("screens/_struct/asset_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    imgs = sum(1 for m in manifest if m["kind"] == "img")
    print(f"\n素材: 共 {len(manifest)} (图片 {imgs}, 矢量 {len(manifest)-imgs})")
    print("saved screens/_struct/asset_manifest.json")


if __name__ == "__main__":
    main()
