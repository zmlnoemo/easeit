#!/usr/bin/env python3
"""离线基准图渲染：节点树 → HTML → Chrome 截图 PNG。

完全不依赖 Figma API（限流期间可用）。
产出的 PNG 可直接作为像素比对基准。
"""
import json
import subprocess
import sys
from pathlib import Path

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
ROOT = Path(__file__).resolve().parent.parent
SPECS = ROOT / "screens" / "_struct" / "specs_main.json"
ASSETS = ROOT / "screens" / "assets"
OUT = ROOT / "screens" / "offline_ref"
OUT.mkdir(parents=True, exist_ok=True)

HTML_HEAD = """<!DOCTYPE html><html><head><meta charset="utf-8"><style>
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:393px;height:852px;overflow:hidden;background:#fff}
.frame{position:relative;width:393px;height:852px;overflow:hidden;font-family:'PingFang SC','Helvetica Neue',sans-serif}
.deco{position:absolute}
.txt{position:absolute;white-space:pre-wrap;word-break:break-word}
.asset{position:absolute;object-fit:fill;display:block}
</style></head><body><div class="frame" id="root"></div></body></html>"""


def esc(s):
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
             .replace('"', "&quot;"))


def emit(node, out, asset_map):
    nid = node.get("id")
    t = node.get("t")
    kids = node.get("kids") or []

    if nid in asset_map:
        fn = asset_map[nid]
        out.append(f'<img class="asset" style="left:{node["x"]}px;top:{node["y"]}px;'
                   f'width:{node["w"]}px;height:{node["h"]}px" src="assets/{fn}">')
        return

    if t == "TEXT":
        txt = (node.get("text") or "").strip()
        if not txt or (node.get("fs") or 0) < 7:
            return
        st = [f"left:{node['x']}px", f"top:{node['y']}px",
              f"font-size:{node.get('fs')}px",
              f"font-weight:{node.get('fw') or 400}",
              f"color:{node.get('fill') or '#000'}"]
        if node.get("lh"): st.append(f"line-height:{node['lh']}px")
        if node.get("ls"): st.append(f"letter-spacing:{node['ls']}px")
        if node.get("al"): st.append(f"text-align:{node['al']}")
        if node.get("ff"): st.append(f"font-family:'{node['ff']}'")
        if node.get("al") == "CENTER" and node.get("w"):
            st.append(f"width:{node['w']}px")
        out.append(f'<div class="txt" style="{";".join(st)}">{esc(node["text"] or "")}</div>')
        return

    fill = node.get("fill")
    stroke = node.get("stroke")
    r = node.get("r")
    sh = node.get("sh")
    if fill or stroke or sh:
        st = [f"left:{node['x']}px", f"top:{node['y']}px",
              f"width:{node['w']}px", f"height:{node['h']}px"]
        if fill: st.append(f"background:{fill}")
        if stroke:
            st.append(f"border:{node.get('sw') or 1}px solid {stroke}")
        if isinstance(r, (int, float)) and r > 0:
            st.append(f"border-radius:{r}px")
        elif isinstance(r, list) and len(r) == 4:
            st.append("border-radius:" + " ".join(f"{v}px" for v in r))
        if sh:
            st.append(f"box-shadow:{sh['x']}px {sh['y']}px {sh['b']}px {sh['c']}")
        out.append(f'<div class="deco" style="{";".join(st)}"></div>')
    for k in kids:
        emit(k, out, asset_map)


def main():
    specs = json.loads(SPECS.read_text())
    amap_path = ROOT / "screens" / "_struct" / "asset_map.json"
    asset_map = json.loads(amap_path.read_text()) if amap_path.exists() else {}

    targets = sys.argv[1:] or ["report", "practice", "review", "live_screen",
                                "live_screen2", "define_social2"]
    made = []
    for sid, spec in specs.items():
        key = spec.get("key")
        if key not in targets:
            continue
        body = []
        desc = parse_desc(spec.get("fill"))
        if desc:
            body.append(f'<div class="deco" style="left:0;top:0;width:{spec["w"]}px;'
                        f'height:{spec["h"]}px;background:{spec["fill"]}"></div>')
        for k in spec["tree"].get("kids") or []:
            emit(k, body, asset_map)
        html = HTML_HEAD.replace('<div class="frame" id="root"></div>',
                                 f'<div class="frame" id="root">{"".join(body)}</div>')
        tmp = ROOT / "screens" / f"_offline_{key}.html"
        tmp.write_text(html, encoding="utf-8")
        out = OUT / f"{key}_{sid.replace(':', '_')}.png"
        subprocess.run([
            CHROME, "--headless", "--disable-gpu", "--no-sandbox", "--hide-scrollbars",
            "--force-device-scale-factor=2", "--window-size=393,852",
            "--virtual-time-budget=6000", f"--screenshot={out}",
            f"file://{tmp}"], capture_output=True, timeout=90)
        tmp.unlink(missing_ok=True)
        if out.exists():
            made.append((key, out))
            print(f"  {key:18} -> {out.name} ({out.stat().st_size//1024}KB)")
        else:
            print(f"  {key:18} 渲染失败")
    print(f"\n生成 {len(made)} 张离线基准图 -> {OUT}")


def parse_desc(f):
    return f if f else None


if __name__ == "__main__":
    main()
