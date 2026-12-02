#!/usr/bin/env python3
"""离线渲染：从缓存的 Figma 节点树直接绘制 PNG 基准图。

不依赖 Figma API，用于 API 限流期间生成像素比对基准。
渲染内容：SOLID / GRADIENT 填充、描边、圆角、文本、图片占位。
"""
import json
import struct
import sys
import zlib
from pathlib import Path

CACHE = Path("screens/_struct/file_full.json")
SPECS = Path("screens/_struct/specs_main.json")
OUTDIR = Path("screens/offline_ref")
OUTDIR.mkdir(parents=True, exist_ok=True)

SCALE = 2


# ---------- PNG 编码 ----------
def encode_png(w, h, rgb):
    comp = zlib.compress(b"".join(b"\x00" + rgb[y*w*3:(y+1)*w*3] for y in range(h)), 6)

    def chunk(t, data):
        c = t + data
        return struct.pack(">I", len(data)) + c + struct.pack(">I", zlib.crc32(c) & 0xFFFFFFFF)

    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", comp) + chunk(b"IEND", b""))


# ---------- 颜色 ----------
def hexc(c, alpha=None):
    if not c:
        return None
    r = round((c.get("r") or 0) * 255)
    g = round((c.get("g") or 0) * 255)
    b = round((c.get("b") or 0) * 255)
    a = c.get("a", 1) if alpha is None else alpha
    return (r, g, b, round(a * 255))


def parse_css_fill(s):
    """把 CSS 颜色/渐变字符串解析为可绘制描述。"""
    if not s:
        return None
    s = s.strip()
    if s.startswith("#"):
        h = s[1:]
        if len(h) == 6:
            return ("solid", (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), 255))
        if len(h) == 8:
            return ("solid", (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), int(h[6:8], 16)))
    if s.startswith("linear-gradient"):
        inner = s[s.index("(") + 1:s.rindex(")")]
        parts = [p.strip() for p in inner.split(",")]
        angle = parts[0]
        stops = []
        for p in parts[1:]:
            bits = p.split()
            col = bits[0]
            pos = float(bits[1].rstrip("%")) if len(bits) > 1 else 0
            if col.startswith("#"):
                hh = col[1:]
                if len(hh) == 6:
                    stops.append((pos / 100, (int(hh[0:2],16), int(hh[2:4],16), int(hh[4:6],16), 255)))
                elif len(hh) == 8:
                    stops.append((pos / 100, (int(hh[0:2],16), int(hh[2:4],16), int(hh[4:6],16), int(hh[6:8],16))))
        return ("linear", (angle, stops))
    return None


def grad_color(angle, stops, t):
    if not stops:
        return (255, 255, 255, 255)
    if t <= stops[0][0]:
        return stops[0][1]
    if t >= stops[-1][0]:
        return stops[-1][1]
    for i in range(len(stops) - 1):
        p0, c0 = stops[i]
        p1, c1 = stops[i+1]
        if p0 <= t <= p1:
            f = (t - p0) / max(p1 - p0, 1e-6)
            return tuple(round(c0[k] + (c1[k] - c0[k]) * f) for k in range(4))
    return stops[-1][1]


# ---------- 画布 ----------
class Canvas:
    def __init__(self, w, h, bg=(255, 255, 255, 255)):
        self.w, self.h = w, h
        self.px = bytearray(w * h * 3)
        self.set_bg(bg)

    def set_bg(self, c):
        r, g, b = c[0], c[1], c[2]
        row = bytes((r, g, b)) * self.w
        for y in range(self.h):
            self.px[y*self.w*3:(y+1)*self.w*3] = row

    def blend(self, x, y, color, alpha=1.0):
        if not (0 <= x < self.w and 0 <= y < self.h):
            return
        r, g, b, a8 = color
        a = (a8 / 255.0) * alpha
        if a <= 0:
            return
        i = (y * self.w + x) * 3
        if a >= 1:
            self.px[i], self.px[i+1], self.px[i+2] = r, g, b
        else:
            self.px[i] = round(self.px[i] * (1 - a) + r * a)
            self.px[i+1] = round(self.px[i+1] * (1 - a) + g * a)
            self.px[i+2] = round(self.px[i+2] * (1 - a) + b * a)

    def fill_rect(self, x, y, w, h, desc):
        kind = desc[0]
        if kind == "solid":
            col = desc[1]
            a = col[3] / 255.0
            for yy in range(y, y + h):
                for xx in range(x, x + w):
                    self.blend(xx, yy, col, a)
        elif kind == "linear":
            angle, stops = desc[1]
            if "90deg" in angle:
                horiz = False
            elif "270deg" in angle:
                horiz = False
            else:
                horiz = True
            if horiz:
                for yy in range(y, y + h):
                    for xx in range(x, x + w):
                        t = (xx - x) / max(w - 1, 1)
                        c = grad_color(angle, stops, t)
                        self.blend(xx, yy, c, c[3]/255.0)
            else:
                for yy in range(y, y + h):
                    t = (yy - y) / max(h - 1, 1)
                    c = grad_color(angle, stops, t)
                    for xx in range(x, x + w):
                        self.blend(xx, yy, c, c[3]/255.0)

    def stroke_rect(self, x, y, w, h, col, sw):
        a = col[3] / 255.0
        for t in range(sw):
            for xx in range(x, x + w):
                self.blend(xx, y + t, col, a)
                self.blend(xx, y + h - 1 - t, col, a)
            for yy in range(y, y + h):
                self.blend(x + t, yy, col, a)
                self.blend(x + w - 1 - t, yy, col, a)

    def save(self, path):
        Path(path).write_bytes(encode_png(self.w, self.h, bytes(self.px)))


# ---------- 文本 ----------
def text_width(txt, fs):
    """粗略估算：CJK 全宽、ASCII 半宽。"""
    w = 0
    for ch in txt:
        w += fs if ord(ch) > 0x2E80 else fs * 0.52
    return w


def draw_text(cv, node):
    txt = (node.get("text") or "").strip()
    if not txt:
        return
    fs = node.get("fs") or 14
    fill = parse_css_fill(node.get("fill")) or ("solid", (0, 0, 0, 255))
    col = fill[1] if fill[0] == "solid" else (0, 0, 0, 255)
    x = int(node["x"] * SCALE)
    y = int(node["y"] * SCALE)
    fs_px = max(int(fs * SCALE), 6)
    lh = int((node.get("lh") or fs * 1.3) * SCALE)
    align = node.get("al") or "LEFT"
    lines = txt.split("\n")
    for li, line in enumerate(lines):
        w = int(text_width(line, fs_px))
        if align == "CENTER" and node.get("w"):
            x = int((node["x"] + (node["w"] - w / SCALE) / 2) * SCALE)
        elif align == "RIGHT" and node.get("w"):
            x = int((node["x"] + node["w"] - w / SCALE) * SCALE)
        # 用实心小方块模拟字形（仅用于布局占位比对，不用于视觉判定）
        step = max(int(fs_px * 0.9), 2)
        for ci, ch in enumerate(line):
            if ch == " ":
                continue
            cw = fs_px if ord(ch) > 0x2E80 else int(fs_px * 0.55)
            bx = x + int(ci * step)
            by = y + li * lh + int(fs_px * 0.15)
            for yy in range(by, min(by + int(fs_px * 0.72), cv.h)):
                for xx in range(bx, min(bx + cw, cv.w)):
                    cv.blend(xx, yy, col, col[3]/255.0)


def render_node(cv, node):
    t = node.get("t")
    x = int(node["x"] * SCALE)
    y = int(node["y"] * SCALE)
    w = int(node["w"] * SCALE)
    h = int(node["h"] * SCALE)
    if t == "TEXT":
        draw_text(cv, node)
        return
    if t in ("FRAME", "COMPONENT", "INSTANCE", "GROUP", "RECTANGLE", "VECTOR",
             "ELLIPSE", "LINE", "STAR", "POLYGON"):
        desc = parse_css_fill(node.get("fill"))
        if desc and w > 0 and h > 0:
            cv.fill_rect(x, y, w, h, desc)
        stroke = parse_css_fill(node.get("stroke"))
        if stroke and stroke[0] == "solid":
            cv.stroke_rect(x, y, w, h, stroke[1], max(int((node.get("sw") or 1) * SCALE), 1))
    for k in node.get("kids") or []:
        render_node(cv, k)


def main():
    specs = json.loads(SPECS.read_text())
    targets = sys.argv[1:] or ["report", "practice", "review", "live_screen",
                                "live_screen2", "define_social2"]
    made = []
    for sid, spec in specs.items():
        key = spec.get("key")
        if key not in targets:
            continue
        w = int(spec["w"] * SCALE)
        h = int(spec["h"] * SCALE)
        bg = (255, 255, 255, 255)
        desc = parse_css_fill(spec.get("fill"))
        if desc and desc[0] == "solid":
            bg = desc[1]
        cv = Canvas(w, h, bg)
        render_node(cv, spec["tree"])
        out = OUTDIR / f"{key}_{sid.replace(':', '_')}.png"
        cv.save(out)
        made.append((key, out))
        print(f"  {key:18} -> {out.name} ({w}x{h})")
    print(f"\n生成 {len(made)} 张离线基准图 -> {OUTDIR}")


if __name__ == "__main__":
    main()
