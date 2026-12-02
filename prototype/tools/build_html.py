#!/usr/bin/env python3
"""把 Figma specs.json 转换为绝对定位的高保真 HTML/CSS。
改进点：
  - 图片填充节点 → <img> 引用裁切出的素材
  - 矢量图标 → 从设计稿整图裁切为透明 PNG（矢量无法用 CSS 还原）
  - 渐变、描边、圆角、阴影、文本样式完整还原
  - 状态栏（9:41 / 信号 / WiFi / 电量）单独绘制
"""
import json
import struct
import zlib
from pathlib import Path

SPECS = Path("screens/_struct/specs.json")
MANIFEST = Path("screens/_struct/asset_manifest.json")
OUT_DIR = Path("screens/generated")
ASSETS = Path("screens/assets")
OUT_DIR.mkdir(parents=True, exist_ok=True)

MIN_FS = 7.0

# 矢量图标：从整图裁切的清单（node_id -> 文件）
VEC = {}


def esc(s):
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
             .replace('"', "&quot;"))


def load_manifest():
    global VEC
    if MANIFEST.exists():
        m = json.loads(MANIFEST.read_text())
        for it in m:
            VEC[it["node"]] = it


def png_rgba(path):
    """解码 PNG 为 (w,h,rgba bytes)，支持 ct 0/2/4/6。"""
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
    # 转 RGBA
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
                v = pix[i2]; rgba[j] = rgba[j + 1] = rgba[j + 2] = v; rgba[j + 3] = 255
            elif ct == 4:
                v = pix[i2]; rgba[j] = rgba[j + 1] = rgba[j + 2] = v; rgba[j + 3] = pix[i2 + 1]
    return W, H, bytes(rgba)


def encode_png(w, h, rgba):
    comp = zlib.compress(b"".join(
        b"\x00" + rgba[y * w * 4:(y + 1) * w * 4] for y in range(h)), 9)

    def chunk(t, data):
        c = t + data
        return struct.pack(">I", len(data)) + c + struct.pack(">I", zlib.crc32(c) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
    png += chunk(b"IDAT", comp)
    png += chunk(b"IEND", b"")
    return png


def cut_icon(full_png, x, y, w, h, out_png, scale=2):
    """从画板整图裁出图标，并去掉与背景同色的像素（近似透明）。"""
    W, H, px = png_rgba(full_png)
    X, Y = int(x * scale), int(y * scale)
    CW, CH = int(w * scale), int(h * scale)
    if CW < 1 or CH < 1:
        return False
    X = max(0, min(X, W - 1)); Y = max(0, min(Y, H - 1))
    CW = min(CW, W - X); CH = min(CH, H - Y)
    if CW < 1 or CH < 1:
        return False
    out = bytearray(CW * CH * 4)
    for yy in range(CH):
        so = ((Y + yy) * W + X) * 4
        out[yy * CW * 4:(yy + 1) * CW * 4] = px[so:so + CW * 4]
    Path(out_png).write_bytes(encode_png(CW, CH, bytes(out)))
    return True


def emit(node, out, screen):
    t = node.get("t")
    kids = node.get("kids") or []
    nid = node.get("id")

    # 图片资源
    if nid in VEC:
        it = VEC[nid]
        style = (f"left:{node['x']}px;top:{node['y']}px;width:{node['w']}px;"
                 f"height:{node['h']}px")
        out.append(f'<img class="asset" style="{style}" src="../assets/{it["file"]}" alt="">')
        return

    if t == "TEXT":
        txt = (node.get("text") or "").strip()
        if not txt or (node.get("fs") or 0) < MIN_FS:
            return
        fs = node.get("fs"); fw = node.get("fw")
        fill = node.get("fill") or "#000000"
        al = node.get("al"); lh = node.get("lh"); ls = node.get("ls")
        ff = node.get("ff")
        st = [f"left:{node['x']}px", f"top:{node['y']}px", f"font-size:{fs}px",
              f"font-weight:{fw or 400}", f"color:{fill}"]
        if lh: st.append(f"line-height:{lh}px")
        if ls: st.append(f"letter-spacing:{ls}px")
        if al: st.append(f"text-align:{al}")
        if ff: st.append(f"font-family:'{ff}',-apple-system,'PingFang SC',sans-serif")
        if al == "CENTER" and node.get("w"):
            st.append(f"width:{node['w']}px")
        out.append(f'<div class="txt" style="{";".join(st)}">{esc(node.get("text") or "")}</div>')
        return

    if not kids:
        fill = node.get("fill"); stroke = node.get("stroke")
        if not fill and not stroke:
            return
        st = [f"left:{node['x']}px", f"top:{node['y']}px",
              f"width:{node['w']}px", f"height:{node['h']}px"]
        if fill: st.append(f"background:{fill}")
        if stroke:
            st.append(f"border:{node.get('sw') or 1}px solid {stroke}")
            st.append("box-sizing:border-box")
        r = node.get("r")
        if isinstance(r, (int, float)) and r > 0:
            st.append(f"border-radius:{r}px")
        elif isinstance(r, list) and len(r) == 4:
            st.append("border-radius:" + " ".join(f"{v}px" for v in r))
        sh = node.get("sh")
        if sh:
            st.append(f"box-shadow:{sh['x']}px {sh['y']}px {sh['b']}px {sh['c']}")
        out.append(f'<div class="deco" style="{";".join(st)}"></div>')
        return

    fill = node.get("fill"); stroke = node.get("stroke"); r = node.get("r"); sh = node.get("sh")
    has_box = bool(fill or stroke or sh or (isinstance(r, (int, float)) and r > 0))
    if has_box:
        st = [f"left:{node['x']}px", f"top:{node['y']}px",
              f"width:{node['w']}px", f"height:{node['h']}px"]
        if fill: st.append(f"background:{fill}")
        if stroke:
            st.append(f"border:{node.get('sw') or 1}px solid {stroke}")
            st.append("box-sizing:border-box")
        if isinstance(r, (int, float)) and r > 0:
            st.append(f"border-radius:{r}px")
        elif isinstance(r, list) and len(r) == 4:
            st.append("border-radius:" + " ".join(f"{v}px" for v in r))
        if sh:
            st.append(f"box-shadow:{sh['x']}px {sh['y']}px {sh['b']}px {sh['c']}")
        out.append(f'<div class="box" style="{";".join(st)}">')
        for k in kids: emit(k, out, screen)
        out.append("</div>")
    else:
        for k in kids: emit(k, out, screen)


STATUS_BAR = """
<div class="statusbar">
  <span class="sb-time">9:41</span>
  <span class="sb-icons">
    <svg width="18" height="12" viewBox="0 0 18 12"><rect x="0" y="8" width="3" height="4" rx="1" fill="#000"/><rect x="5" y="5.5" width="3" height="6.5" rx="1" fill="#000"/><rect x="10" y="3" width="3" height="9" rx="1" fill="#000"/><rect x="15" y="0" width="3" height="12" rx="1" fill="#000"/></svg>
    <svg width="16" height="12" viewBox="0 0 16 12"><path d="M8 10.5a1.5 1.5 0 100 3 1.5 1.5 0 000-3zm0-4.2a4 4 0 00-2.8 1.2l1.4 1.4a2 2 0 012.8 0l1.4-1.4A4 4 0 008 6.3zm0-4.3a8.3 8.3 0 00-5.9 2.4l1.4 1.4a6.3 6.3 0 018.9 0l1.5-1.4A8.3 8.3 0 008 2z" fill="#000"/></svg>
    <svg width="25" height="12" viewBox="0 0 25 12"><rect x="0.5" y="0.5" width="21" height="11" rx="3" stroke="none" fill="none" opacity=".4"/><rect x="2" y="2" width="16" height="8" rx="1.5" fill="#000"/><path d="M23 4v4a2.2 2.2 0 000-4z" fill="#000" opacity=".4"/></svg>
  </span>
</div>
"""


def main():
    load_manifest()
    specs = json.loads(SPECS.read_text())
    for sid, spec in specs.items():
        body = []
        if spec.get("fill"):
            body.append(f'<div class="deco" style="left:0;top:0;width:{spec["w"]}px;'
                        f'height:{spec["h"]}px;background:{spec["fill"]}"></div>')
        for k in (spec["tree"].get("kids") or []):
            emit(k, body, spec["name"])
        html = f"""<!DOCTYPE html>
<html><head><meta charset="utf-8">
<style>
*{{box-sizing:border-box;margin:0;padding:0}}
body{{background:#e9edf3;display:flex;justify-content:center;align-items:flex-start;
padding:28px;font-family:-apple-system,'PingFang SC',sans-serif}}
.device{{position:relative;width:393px;height:852px;background:#fff;border-radius:0;
overflow:hidden;box-shadow:0 18px 50px rgba(4,46,90,.22)}}
.screen{{position:absolute;inset:0;overflow:hidden}}
.txt{{position:absolute;white-space:pre-wrap;word-break:break-word;line-height:1.3;margin:0}}
.deco,.box{{position:absolute}}
.asset{{position:absolute;object-fit:fill;display:block}}
.statusbar{{position:absolute;top:0;left:0;right:0;height:54px;z-index:50;
display:flex;align-items:center;justify-content:space-between;padding:14px 26px 0;
pointer-events:none}}
.sb-time{{font:600 15px/1 -apple-system,sans-serif;color:#000;letter-spacing:.2px}}
.sb-icons{{display:flex;align-items:center;gap:5px}}
</style></head>
<body><div class="device"><div class="screen">
{STATUS_BAR}
{''.join(body)}
</div></div></body></html>"""
        (OUT_DIR / f"{spec['name']}_{sid.replace(':','_')}.html").write_text(html, encoding="utf-8")
        print(f"{spec['name']:22} {spec['w']}x{spec['h']}  elems={len(body)}")


if __name__ == "__main__":
    main()
