#!/usr/bin/env python3
"""从 page01_screens.json 生成每个屏幕的「可读规格」文本。

每屏输出：
  - 画板尺寸
  - 图层树（名称 / 类型 / 绝对坐标 / 尺寸）
  - 所有文本（内容 / 字号 / 字重 / 行高 / 颜色）
  - 所有填充色 / 渐变 / 阴影 / 圆角
  - 交互热区（可点击元素的推断）

输出: screens/_struct/page01_specs.md
"""
import json
from pathlib import Path

OUT = Path("screens/_struct")
P01 = json.loads((OUT / "page01_screens.json").read_text())


def hexcolor(c):
    return c if isinstance(c, str) else None


def fmt_paints(paints):
    parts = []
    for f in paints or []:
        if isinstance(f, str):
            # 已经是格式化好的 hex（可能是带 alpha 的 8 位），直接用
            parts.append(f)
        elif f.get("type") == "SOLID":
            parts.append(f.get("color") or "?")
        elif f.get("type"):
            stops = " → ".join(s.get("color") or "?" for s in f.get("stops", []))
            parts.append(f"{f['type']}({stops})")
    return ", ".join(parts)


def fmt_fill(n):
    return fmt_paints(n.get("fills"))


def fmt_shadow(n):
    parts = []
    for e in n.get("effects") or []:
        if e.get("type") == "DROP_SHADOW":
            parts.append(f"{e.get('color')} {e.get('x')},{e.get('y')} blur{e.get('blur')}")
    return "; ".join(parts)


def render(n, depth, out):
    t = n.get("type")
    name = n.get("name") or ""
    x, y, w, h = n.get("x"), n.get("y"), n.get("w"), n.get("h")
    geo = ""
    if w and h:
        geo = f"{w:.0f}×{h:.0f}"
    elif x is not None:
        geo = f"@({x:.0f},{y:.0f})"

    if t == "TEXT":
        col = fmt_fill(n) or ""
        fs = n.get("fontSize")
        fw = n.get("fontWeight")
        lh = n.get("lineHeightPx")
        ff = n.get("fontFamily")
        txt = (n.get("text") or "").replace("\n", " ⏎ ")
        out.append(f"{'  ' * depth}- **TEXT** “{txt}”"
                   + (f" [{fs}px/{fw}/lh{lh}/{ff}]" if fs else "")
                   + (f" color={col}" if col else "")
                   + (f" @({x:.0f},{y:.0f})" if x is not None else ""))
        return

    extra = []
    fl = fmt_fill(n)
    if fl:
        extra.append(f"fill={fl}")
    if n.get("stroke"):
        sv = n["stroke"]
        extra.append(f"stroke={sv if isinstance(sv, str) else fmt_paints(sv)}")
    sh = fmt_shadow(n)
    if sh:
        extra.append(f"shadow={sh}")
    if n.get("radius") is not None:
        extra.append(f"r={n['radius']}")
    if n.get("opacity", 1) != 1:
        extra.append(f"op={n['opacity']}")

    out.append(f"{'  ' * depth}- {t} “{name}”"
               + (f" {geo}" if geo else "")
               + ("  " + " ".join(extra) if extra else ""))
    for c in n.get("children") or []:
        render(c, depth + 1, out)


def main():
    lines = [f"# Figma Page 01 · 高保真产品界面 · 逐屏规格",
             f"", f"来源: {P01['pageName']} ({P01['pageId']})，根画板 `{P01['rootName']}` ({P01['rootId']})", ""]

    for s in P01["screens"]:
        lines.append("=" * 70)
        lines.append(f"## {s['name']}  —  `{s['id']}`  {s['w']:.0f}×{s['h']:.0f}")
        lines.append("=" * 70)
        lines.append("")
        out = []
        render(s["node"], 0, out)
        lines.extend(out)
        lines.append("")

    (OUT / "page01_specs.md").write_text("\n".join(lines))
    print("wrote page01_specs.md", len("\n".join(lines)), "chars")

    # 同时输出精简的「屏幕清单」
    screens = [{"id": s["id"], "name": s["name"], "w": s["w"], "h": s["h"],
                "texts": sum(1 for _ in texts_of(s["node"]))} for s in P01["screens"]]
    (OUT / "page01_screen_list.json").write_text(json.dumps(screens, ensure_ascii=False, indent=1))
    for x in screens:
        print(f"  {x['id']:12} {str(x['name'])[:28]:30} {x['w']}x{x['h']}  texts={x['texts']}")


def texts_of(n):
    if n.get("type") == "TEXT":
        yield n
    for c in n.get("children") or []:
        yield from texts_of(c)


if __name__ == "__main__":
    main()
