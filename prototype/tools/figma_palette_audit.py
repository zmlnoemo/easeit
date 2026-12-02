#!/usr/bin/env python3
"""统计两个 Figma page 中实际出现的所有颜色 / 渐变 / 阴影 / 圆角 / 字号，
并做 WCAG 对比度审计。输出可作为 tokens.css 的事实依据。
"""
import json
from collections import Counter, defaultdict
from pathlib import Path

OUT = Path("screens/_struct")


def lum(h):
    h = h.lstrip("#")
    if len(h) == 8:
        h = h[:6]
    if len(h) != 6:
        return None
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))

    def ch(c):
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def contrast(a, b):
    la, lb = lum(a), lum(b)
    if la is None or lb is None:
        return None
    hi, lo = max(la, lb), min(la, lb)
    return round((hi + 0.05) / (lo + 0.05), 2)


def walk(node, sink):
    t = node.get("type")
    for f in node.get("fills") or []:
        if f.get("type") == "SOLID":
            hx = f.get("color")
            if hx:
                sink["colors"][hx] += 1
        elif f.get("type") and str(f.get("type")).startswith("GRADIENT_"):
            stops = tuple(s.get("color") or "?" for s in f.get("stops", []))
            sink["gradients"][(f["type"], stops)] += 1
    for e in node.get("effects") or []:
        if e.get("type") == "DROP_SHADOW":
            sink["shadows"][(e.get("color") or "?", e.get("spread", 0),
                             e.get("x", 0), e.get("y", 0), e.get("blur", 0))] += 1
    if isinstance(node.get("cornerRadius"), (int, float)):
        sink["radius"][node["cornerRadius"]] += 1
    if t == "TEXT":
        key = (node.get("fontFamily"), node.get("fontSize"), node.get("fontWeight"),
               round(node.get("lineHeightPx") or 0))
        sink["fonts"][key] += 1
        for f in node.get("fills") or []:
            if f.get("type") == "SOLID" and f.get("color"):
                sink["text_colors"][f["color"]] += 1
    if isinstance(node.get("radius"), (int, float)):
        sink["radius"][node["radius"]] += 1
    for ch in node.get("children") or []:
        walk(ch, sink)


def main():
    sink = {"colors": Counter(), "gradients": Counter(), "shadows": Counter(),
            "radius": Counter(), "fonts": Counter(), "text_colors": Counter()}

    for f in ["page01_screens.json", "page02_tokens.json"]:
        p = OUT / f
        if not p.exists():
            continue
        d = json.loads(p.read_text())
        if f.startswith("page01"):
            for s in d["screens"]:
                walk(s["node"], sink)
        else:
            for sec in d["sections"]:
                for c in sec["children"]:
                    walk(c, sink)

    print("=== 颜色 (按使用次数) ===")
    for c, n in sink["colors"].most_common():
        print(f"  {c}  x{n}   vs白: {contrast(c, '#FFFFFF')}   vs黑: {contrast(c, '#000000')}")

    print("\n=== 文字颜色 ===")
    for c, n in sink["text_colors"].most_common():
        print(f"  {c}  x{n}   vs白: {contrast(c, '#FFFFFF')}")

    print("\n=== 渐变 ===")
    for (t, stops), n in sink["gradients"].most_common():
        print(f"  {t} {' → '.join(stops)}   x{n}")

    print("\n=== 阴影 (色/spread/dx/dy/blur) ===")
    for (c, sp, dx, dy, bl), n in sink["shadows"].most_common(15):
        print(f"  {c} spread={sp} {dx},{dy} blur={bl}   x{n}")

    print("\n=== 圆角 ===")
    for r, n in sink["radius"].most_common():
        print(f"  {r}px  x{n}")

    print("\n=== 字体 (family, size, weight, lineHeight) ===")
    for (fam, fs, fw, lh), n in sink["fonts"].most_common(25):
        print(f"  {fam} {fs}px /{fw} lh={lh}   x{n}")

    (OUT / "palette_audit.json").write_text(json.dumps({
        "colors": sink["colors"].most_common(),
        "text_colors": sink["text_colors"].most_common(),
        "gradients": [[k[0], list(k[1]), n] for k, n in sink["gradients"].most_common()],
        "shadows": [[list(k), n] for k, n in sink["shadows"].most_common()],
        "radius": sink["radius"].most_common(),
        "fonts": [[list(k), n] for k, n in sink["fonts"].most_common()],
    }, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
