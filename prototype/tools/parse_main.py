#!/usr/bin/env python3
"""从 Figma 缓存提取「高保真」主流程所需画板的完整结构，输出到 specs_main.json。
画板（真实页面名）：
  主页面 / 训练选择界面 / 自定义训练选择界面1 / 实战选择界面 / 实战界面
  练习界面 / 结算界面 / 评估报告 / 复盘页面 / 记录 / 对话复盘-建议1
  定义社交 / 举一反三-亲友
"""
import json
import struct
import zlib
from pathlib import Path

CACHE = Path("screens/_struct/file_full.json")
OUT = Path("screens/_struct/specs_main.json")
ASSETS = Path("screens/assets")

# 选择最完整的一组（同一套设计稿内）
SCREENS = {
    # (节点ID, 页面标识)
    "1213:1809": "home",              # 主页面
    "896:1297": "train_select",       # 训练选择界面
    "798:734": "custom_select1",      # 自定义训练选择界面1
    "878:754": "custom_select2",      # 自定义训练选择界面2
    "592:779": "live_select",         # 实战选择界面
    "896:1085": "live_screen",        # 实战界面
    "1288:1438": "practice",          # 练习界面
    "798:536": "settlement",          # 结算界面
    "1273:1703": "report",             # 评估报告
    "1185:1621": "review",             # 复盘页面
    "1678:7150": "records",            # 记录
    "1987:5970": "review_suggest1",    # 对话复盘-建议1
    "1987:6101": "review_suggest2",    # 对话复盘-建议2
    "1347:2534": "transfer",           # 举一反三-亲友
    "1041:2084": "define_social",     # 定义社交
    "1516:2625": "transfer_friend",
    "1516:2742": "transfer_boss",
    "1516:2857": "transfer_classmate",
    "1516:2972": "transfer_colleague",
    "1616:4868": "define_social2",
    "798:579": "review2",
    "592:1072": "custom_select2b",
    "586:374": "live_screen2",
}


def hexc(c, opacity=None):
    if not c:
        return None
    h = "#%02X%02X%02X" % (
        round(c.get("r", 0) * 255), round(c.get("g", 0) * 255), round(c.get("b", 0) * 255))
    if opacity is not None and opacity < 1:
        h += f"{round(opacity * 255):02X}"
    return h


def fill_of(n):
    for f in n.get("fills") or []:
        if f.get("visible") is False:
            continue
        ft = f.get("type")
        if ft == "SOLID":
            return hexc(f.get("color"), f.get("opacity", 1))
        if ft == "GRADIENT_LINEAR":
            st = f.get("gradientStops") or []
            if not st:
                continue
            # 渐变方向由 handle 决定（p0→p1）
            h = f.get("gradientHandlePositions") or []
            if len(h) >= 2:
                dx, dy = h[1]["x"] - h[0]["x"], h[1]["y"] - h[0]["y"]
                if abs(dx) >= abs(dy):
                    angle = "90deg" if dx > 0 else "270deg"
                else:
                    angle = "180deg" if dy > 0 else "0deg"
            else:
                angle = "180deg"
            stops = ", ".join(f"{hexc(s.get('color'), (s.get('color') or {}).get('a'))} "
                              f"{round(s.get('position',0)*100)}%" for s in st)
            return f"linear-gradient({angle}, {stops})"
        if ft == "GRADIENT_RADIAL":
            st = f.get("gradientStops") or []
            if st:
                stops = ", ".join(f"{hexc(s.get('color'), (s.get('color') or {}).get('a'))} "
                                  f"{round(s.get('position',0)*100)}%" for s in st)
                return f"radial-gradient(circle, {stops})"
    return None


def stroke_of(n):
    for s in n.get("strokes") or []:
        if s.get("visible") is False:
            continue
        if s.get("type") == "SOLID":
            return hexc(s.get("color"), s.get("opacity", 1))
    return None


def radius_of(n):
    r = n.get("cornerRadius")
    if isinstance(r, (int, float)):
        return r
    rr = n.get("rectangleCornerRadii")
    return rr if rr else None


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
    comp = zlib.compress(b"".join(b"\x00" + rgba[y*w*4:(y+1)*w*4] for y in range(h)), 9)

    def chunk(t, data):
        c = t + data
        return struct.pack(">I", len(data)) + c + struct.pack(">I", zlib.crc32(c) & 0xFFFFFFFF)

    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", comp) + chunk(b"IEND", b""))


class P:
    def __init__(self, data):
        self.comp = data.get("components", {})
        self.idx = {}
        self._b(data.get("document", {}))

    def _b(self, n):
        self.idx[n.get("id")] = n
        for c in n.get("children") or []:
            self._b(c)

    def walk(self, n, ox, oy, d=0):
        if d > 18:
            return None
        bb = n.get("absoluteBoundingBox") or {}
        t = n.get("type")
        # Figma 的 relativeTransform[x/y] 已是画布绝对坐标，直接使用；
        # 缺失时回退到 absoluteBoundingBox。
    def walk(self, n, ox, oy, d=0):
        if d > 18:
            return None
        bb = n.get("absoluteBoundingBox") or {}
        t = n.get("type")
        # absoluteBoundingBox 是权威的画布绝对坐标；
        # relativeTransform 在含变换的父容器下不可靠，仅作兜底。
        if bb.get("x") is not None:
            nx, ny = bb.get("x") or 0, bb.get("y") or 0
        else:
            rt = n.get("relativeTransform") or {}
            nx = (rt.get("x") or 0) + ox
            ny = (rt.get("y") or 0) + oy
        it = {"id": n.get("id"), "t": t, "n": n.get("name"),
              "x": round(nx - ox, 1), "y": round(ny - oy, 1),
              "w": round(bb.get("width") or 0, 1), "h": round(bb.get("height") or 0, 1)}
        if t == "TEXT":
            it["text"] = n.get("characters")
            st = n.get("style") or {}
            for k, v in (("fs", "fontSize"), ("fw", "fontWeight"), ("ff", "fontFamily"),
                         ("lh", "lineHeightPx"), ("ls", "letterSpacing"),
                         ("al", "textAlignHorizontal"), ("va", "textAlignVertical")):
                it[k] = st.get(v)
        if t in ("FRAME", "COMPONENT", "INSTANCE", "GROUP", "RECTANGLE", "VECTOR",
                 "ELLIPSE", "LINE", "STAR", "POLYGON"):
            it["fill"] = fill_of(n)
            it["stroke"] = stroke_of(n)
            if n.get("strokeWeight"):
                it["sw"] = n["strokeWeight"]
            it["r"] = radius_of(n)
            if n.get("opacity", 1) != 1:
                it["op"] = n["opacity"]
            for e in n.get("effects") or []:
                if e.get("visible") is False:
                    continue
                if e.get("type") == "DROP_SHADOW":
                    it["sh"] = {"x": round((e.get("offset") or {}).get("x", 0), 1),
                                "y": round((e.get("offset") or {}).get("y", 0), 1),
                                "b": round(e.get("radius") or 0, 1),
                                "c": hexc(e.get("color"), (e.get("color") or {}).get("a"))}
                elif e.get("type") == "LAYER_BLUR":
                    it["blur"] = round(e.get("radius") or 0, 1)
        kids = n.get("children") or []
        if kids:
            it["kids"] = []
            for k in kids:
                kk = self.walk(k, ox, oy, d + 1)
                if kk:
                    it["kids"].append(kk)
        return it


def crop_icon(src, dst, x, y, w, h, scale=2):
    W, H, px = src
    X, Y = int(x * scale), int(y * scale)
    CW, CH = int(w * scale), int(h * scale)
    if CW < 1 or CH < 1:
        return False
    X = max(0, min(X, W - 1)); Y = max(0, min(Y, H - 1))
    CW = min(CW, W - X); CH = min(CH, H - Y)
    out = bytearray(CW * CH * 4)
    for yy in range(CH):
        so = ((Y + yy) * W + X) * 4
        out[yy*CW*4:(yy+1)*CW*4] = px[so:so + CW*4]
    # 近似透明：四角背景色
    corners = [bytes(out[0:3]), bytes(out[(CW-1)*4:(CW-1)*4+3]),
               bytes(out[(CH-1)*CW*4:(CH-1)*CW*4+3]), bytes(out[(CW*CH-1)*4:(CW*CH-1)*4+3])]
    for c in corners:
        for i in range(CW * CH):
            j = i * 4
            if abs(out[j]-c[0]) + abs(out[j+1]-c[1]) + abs(out[j+2]-c[2]) < 30:
                out[j+3] = 0
    Path(dst).write_bytes(encode_png(CW, CH, bytes(out)))
    return True


def main():
    data = json.loads(CACHE.read_text())
    p = P(data)
    specs = {}
    assets = []

    for sid, key in SCREENS.items():
        n = p.idx.get(sid)
        if not n:
            print("missing", sid)
            continue
        bb = n.get("absoluteBoundingBox") or {}
        tree = p.walk(n, bb.get("x") or 0, bb.get("y") or 0)
        specs[sid] = {"key": key, "name": n.get("name"),
                      "w": bb.get("width"), "h": bb.get("height"),
                      "fill": fill_of(n), "tree": tree}
        print(f"{key:18} {sid:12} {n.get('name'):22} {bb.get('width')}x{bb.get('height')}")

    OUT.write_text(json.dumps(specs, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\nsaved", OUT, OUT.stat().st_size)


if __name__ == "__main__":
    main()
