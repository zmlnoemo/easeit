#!/usr/bin/env python3
"""下载 Figma 图片资源（imageRef → 实际图片 URL）。
Figma REST API 不直接给图片 URL，改为：
  1) 用 /v1/files/:key/images 导出含图片的节点为 PNG
  2) 从导出的整图里按节点坐标裁切出每个 imageRef 对应的图片
这样能精确拿到原始素材（含头像、麦克风、雷达图等）。
"""
import json
import os
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

FILE_KEY = "9z8fa1Ht7mp0IsjbuB2z5I"
TOKEN = os.environ.get("FIGMA_TOKEN")
if not TOKEN:
    sys.exit("FIGMA_TOKEN not set")
API = "https://api.figma.com/v1"
ASSETS = Path("screens/assets")
ASSETS.mkdir(parents=True, exist_ok=True)


def get(path, **params):
    url = f"{API}{path}"
    if params:
        url += "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"X-Figma-Token": TOKEN})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.loads(r.read().decode())


def download(url, path):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=120) as r:
        Path(path).write_bytes(r.read())


def export_node(node_id, scale=2, max_attempt=8):
    """导出节点为 PNG URL。对 HTTP 429（限流）使用长退避，
    其他错误快速重试；全部失败返回 None。"""
    for attempt in range(max_attempt):
        try:
            d = get("/images/" + FILE_KEY, ids=node_id, format="png", scale=scale)
            if d.get("err"):
                print(f"    api err: {d['err']} (第 {attempt+1} 次)")
                time.sleep(10 * (attempt + 1))
                continue
            u = (d.get("images") or {}).get(node_id)
            if u:
                return u
            time.sleep(5 * (attempt + 1))
        except urllib.error.HTTPError as e:
            if e.code == 429:
                # 限流：指数退避，最长 120s
                wait = min(10 * (2 ** attempt), 120)
                print(f"    429 限流，等待 {wait}s 后重试 ({attempt+1}/{max_attempt})")
                time.sleep(wait)
            else:
                print(f"    HTTP {e.code}: {e.reason}")
                time.sleep(5 * (attempt + 1))
        except Exception as e:
            print(f"    异常 {type(e).__name__}: {e}")
            time.sleep(5 * (attempt + 1))
    return None


def crop(src, dst, x, y, w, h, scale=2):
    """用 sips 从导出的整图裁切出子区域。sips 无 crop，用 ImageMagick 优先。"""
    args = ["magick", str(src), "-crop", f"{int(w*scale)}x{int(h*scale)}+{int(x*scale)}+{int(y*scale)}",
            "+repage", str(dst)]
    r = subprocess.run(args, capture_output=True)
    if r.returncode == 0 and Path(dst).exists():
        return True
    # 回退：用 python 纯实现 PNG crop（解码后重编码）
    return png_crop(src, dst, x, y, w, h, scale)


def png_crop(src, dst, x, y, w, h, scale=2):
    import struct
    import zlib
    raw = Path(src).read_bytes()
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
    nch = {0: 1, 2: 3, 4: 2, 6: 4}[ct]
    d = zlib.decompress(idat)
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

    X, Y = int(x * scale), int(y * scale)
    CW, CH = int(w * scale), int(h * scale)
    X = max(0, min(X, W - 1)); Y = max(0, min(Y, H - 1))
    CW = max(1, min(CW, W - X)); CH = max(1, min(CH, H - Y))
    out = bytearray()
    for yy in range(CH):
        out.append(0)
        row = pix[(Y + yy) * stride:(Y + yy) * stride + CW * nch]
        out += row
    comp = zlib.compress(bytes(out), 9)

    def chunk(t, data):
        c = t + data
        return struct.pack(">I", len(data)) + c + struct.pack(">I", zlib.crc32(c) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", CW, CH, 8, ct, 0, 0, 0))
    png += chunk(b"IDAT", comp)
    png += chunk(b"IEND", b"")
    Path(dst).write_bytes(png)
    return True


def main():
    meta = json.loads(Path("screens/_struct/images.json").read_text())
    images = meta["images"]
    # 按 ref 分组
    groups = {}
    for im in images:
        groups.setdefault(im["ref"], []).append(im)

    cache = Path("screens/_struct/file_full.json")
    data = json.loads(cache.read_text())
    page = data["document"]["children"][0]
    idx = {}

    def build(n):
        idx[n.get("id")] = n
        for c in n.get("children") or []:
            build(c)

    build(page)

    SCREEN_ROOT = {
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

    manifest = []
    for ref, lst in groups.items():
        # 找该 ref 出现的所有节点，按 screen 分组
        by_screen = {}
        for im in lst:
            by_screen.setdefault(im["screen"], []).append(im)
        for screen, nodes in by_screen.items():
            root = SCREEN_ROOT.get(screen)
            if not root:
                continue
            full = ASSETS / f"_full_{screen}.png"
            if not full.exists():
                url = export_node(root, scale=2)
                if not url:
                    print("export fail", screen)
                    continue
                download(url, full)
                print("exported", screen, full.stat().st_size)
                time.sleep(0.5)
            rootnode = idx.get(root)
            rbb = rootnode.get("absoluteBoundingBox") or {}
            for im in nodes:
                n = idx.get(im["id"])
                if not n:
                    continue
                bb = n.get("absoluteBoundingBox") or {}
                if not bb:
                    continue
                x = bb.get("x", 0) - rbb.get("x", 0)
                y = bb.get("y", 0) - rbb.get("y", 0)
                w, h = bb.get("width", 0), bb.get("height", 0)
                if w < 1 or h < 1:
                    continue
                fn = f"{ref[:10]}_{screen}_{im['id'].replace(':', '_')}.png"
                dst = ASSETS / fn
                if not dst.exists():
                    crop(full, dst, x, y, w, h, 2)
                manifest.append({
                    "ref": ref, "screen": screen, "node": im["id"],
                    "name": im["name"], "x": round(x, 1), "y": round(y, 1),
                    "w": round(w, 1), "h": round(h, 1), "file": fn,
                })
                print(f"  crop {fn} {w:.0f}x{h:.0f} @({x:.0f},{y:.0f})")

    Path("screens/_struct/asset_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\nmanifest:", len(manifest), "assets")
    # 导出失败时以非零退出码结束，避免调用方误判成功
    if not manifest:
        sys.exit(1)


if __name__ == "__main__":
    main()
