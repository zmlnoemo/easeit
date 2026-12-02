#!/usr/bin/env python3
"""生成 Figma 真实截图画廊页（Page 01 高保真界面 + Page 02 组件与资源）。

用法: python3 tools/figma_build_gallery.py
输出: screens/figma_real/gallery.html
"""
import html
import json
import sys
from pathlib import Path

BASE = Path(__file__).parent.parent
ROOT = BASE / "screens" / "figma_real"
TOKENS = BASE / "screens" / "_struct" / "page02_tokens.json"

P01 = [
    ("4049_22543_主页面1.png", "主页面1", "4049:22543", 320, 66),
    ("4049_24586_记录1.png", "记录1", "4049:24586", 1133, 66),
    ("4049_23238_主页面1.png", "主页面1", "4049:23238", 91, 988),
    ("4049_23368_主页面1.png", "主页面1", "4049:23368", 584, 986),
    ("4049_25869_记录2.png", "记录2", "4049:25869", 1626, 984),
    ("4049_22968_主页面2.png", "主页面2", "4049:22968", 102, 1909),
    ("4049_23496_主页面2.png", "主页面2", "4049:23496", 576, 1909),
    ("4049_23754_主页面2.png", "主页面2", "4049:23754", 1022, 1909),
    ("4049_26308_对话复盘-建议2.png", "对话复盘-建议2", "4049:26308", 1622, 1909),
    ("4049_24015_实战辅助.png", "实战辅助", "4049:24015", 107, 2891),
    ("4049_24199_练习界面.png", "练习界面", "4049:24199", 1022, 2901),
    ("4049_26452_对话复盘-建议1.png", "对话复盘-建议1", "4049:26452", 1635, 2910),
    ("4049_24316_评估报告1.png", "评估报告1", "4049:24316", 1022, 3876),
]

P02_PANELS = [
    ("4017_13172_01颜色.png", "01颜色", "4017:13172", "主题色 / 辅助色 / 渐变体系"),
    ("4017_13196_02文本.png", "02文本", "4017:13196", "字号层级 36→14 / 字重 / 对比度"),
    ("4017_13239_03图标.png", "03图标", "4017:13239", "图标库 40×40 / 24×24"),
    ("4017_13884_04布局.png", "04布局", "4017:13884", "间距 2×4 / 2×8 / 2×12"),
    ("4017_13887_05圆角.png", "05圆角", "4017:13887", "圆角阶梯"),
    ("4017_13890_06按钮.png", "06按钮", "4017:13890", "主 / 次 / 文本 / 图标 / 加载 / 禁用"),
]

P02_COMPS = [
    ("4017_14007_Component 3.png", "Component 3", "4017:14007", "导航胶囊变体"),
    ("4017_14080_Frame 289.png", "Frame 289", "4017:14080", "进度条 5 态"),
    ("4017_14662_Frame 268.png", "Frame 268", "4017:14662", "训练卡片"),
    ("4017_14111_Component 6.png", "Component 6", "4017:14111", "横向变体条 ×23"),
    ("4017_14708_Component 7.png", "Component 7", "4017:14708", "横向变体条"),
    ("4017_13901_Frame 59.png", "Frame 59", "4017:13901", "图标组件"),
    ("4017_13911_Frame 286.png", "Frame 286", "4017:13911", "纵向变体栈 ×12"),
    ("4017_15392_Frame 85.png", "Frame 85", "4017:15385", "按钮 200×40"),
    ("4017_15394_Frame 90.png", "Frame 90", "4017:15394", "按钮 200×40"),
    ("4049_26617_Group 25.png", "Group 25", "4049:26617", "小图标组"),
    ("4049_26622_Frame 233.png", "Frame 233", "4049:26622", "训练模式卡片"),
    ("4049_26629_Component 4.png", "Component 4", "4049:26629", "App 图标"),
    ("4049_26649_Frame 290.png", "Frame 290", "4049:26649", "训练模式卡片"),
]


def esc(s):
    return html.escape(str(s))


def board_card(fname, name, nid, meta, kind="board"):
    src = f"p01/{fname}" if kind == "board" else f"p02/{fname}"
    return f"""
      <figure class="card" data-src="{esc(src)}">
        <div class="shot"><img loading="lazy" src="{esc(src)}" alt="{esc(name)}"></div>
        <figcaption>
          <span class="nm">{esc(name)}</span>
          <code>{esc(nid)}</code>
          <span class="meta">{esc(meta)}</span>
        </figcaption>
      </figure>"""


def token_table(tokens):
    rows = []
    for p in tokens["paintStyles"]:
        if p["type"] == "SOLID":
            swatch = (f'<span class="sw" style="background:{p["color"]}"></span>'
                      f'<code>{p["color"]}</code>')
            label = "纯色"
        elif p["type"].startswith("GRADIENT"):
            stops = p.get("stops", [])
            css = "linear-gradient(90deg," + ",".join(
                f'{s["color"]} {round(s["pos"]*100)}%' for s in stops) + ")"
            swatch = f'<span class="sw grad" style="background:{css}"></span>'
            label = " ".join(s["color"] for s in stops)
        else:
            swatch = '<span class="sw img">IMG</span>'
            label = "图片填充"
        rows.append(
            f'<tr><td class="nm">{esc(p["name"])}</td><td>{swatch}</td>'
            f'<td class="mono">{esc(label)}</td><td class="tag">{esc(label and p["type"])}</td></tr>')

    fx = []
    for e in tokens["effectStyles"]:
        if "effects" in e:
            detail = " + ".join(
                f'{x.get("type","EFFECT")} {x.get("color","")} '
                f'({x.get("offset",{}).get("x",0)},{x.get("offset",{}).get("y",0)}) '
                f'r{x.get("radius",0)}'
                for x in e["effects"])
        else:
            detail = (f'{e["type"]} {e["color"]} '
                      f'({e["offset"]["x"]},{e["offset"]["y"]}) blur {e["radius"]}')
        fx.append(f'<tr><td class="nm">{esc(e["name"])}</td>'
                  f'<td class="mono">{esc(detail)}</td></tr>')
    return ("<table class='tok'><thead><tr><th>名称</th><th>预览</th>"
            "<th>值</th><th>类型</th></tr></thead><tbody>"
            + "".join(rows) + "</tbody></table>"), \
           ("<table class='tok'><thead><tr><th>名称</th><th>参数</th></tr></thead>"
            "<tbody>" + "".join(fx) + "</tbody></table>")


def main():
    tokens = json.loads(TOKENS.read_text())
    paint_tbl, effect_tbl = token_table(tokens)

    p01_cards = "\n".join(
        board_card(f, n, i, f"Figma @ ({x}, {y}) · 393×852", "board")
        for f, n, i, x, y in P01)
    p02_panel_cards = "\n".join(
        board_card(f, n, i, d, "p02") for f, n, i, d in P02_PANELS)
    p02_comp_cards = "\n".join(
        board_card(f, n, i, d, "p02") for f, n, i, d in P02_COMPS)

    doc = f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Easeit · Figma 真实截图 · 双页画廊</title>
<style>
  :root{{--bg:#0d1117;--panel:#161b22;--line:#242c37;--tx:#e6edf3;
         --tx2:#8b98a5;--acc:#4597f8;--ok:#3fb950;--warn:#d29922}}
  *{{box-sizing:border-box}}
  body{{margin:0;background:var(--bg);color:var(--tx);
    font:14px/1.6 -apple-system,BlinkMacSystemFont,"PingFang SC","Helvetica Neue",sans-serif}}
  a{{color:var(--acc)}}
  header{{position:sticky;top:0;z-index:20;padding:16px 28px;
    background:rgba(13,17,23,.94);backdrop-filter:blur(12px);
    border-bottom:1px solid var(--line)}}
  h1{{margin:0 0 5px;font-size:18px;font-weight:650;letter-spacing:.2px}}
  .sub{{color:var(--tx2);font-size:12.5px}}
  .bar{{display:flex;gap:8px;flex-wrap:wrap;margin-top:10px}}
  .pill{{padding:3px 10px;border-radius:999px;font-size:11.5px;
    border:1px solid var(--line);background:var(--panel);color:var(--tx2)}}
  .pill.ok{{border-color:#1f6f35;color:var(--ok)}}
  .pill.acc{{border-color:#1f4b7a;color:var(--acc)}}
  nav{{position:sticky;top:0;z-index:15;display:flex;gap:4px;padding:9px 28px;
    background:rgba(13,17,23,.92);backdrop-filter:blur(10px);
    border-bottom:1px solid var(--line);overflow-x:auto}}
  nav a{{padding:5px 12px;border-radius:7px;color:var(--tx2);text-decoration:none;
    font-size:13px;white-space:nowrap}}
  nav a:hover{{background:var(--panel);color:var(--tx)}}
  main{{padding:26px 28px 70px;max-width:1680px;margin:0 auto}}
  section{{margin-bottom:48px}}
  h2{{font-size:16px;margin:0 0 4px;font-weight:640;
    display:flex;align-items:center;gap:9px}}
  h2::before{{content:"";width:3px;height:15px;background:var(--acc);border-radius:2px}}
  h3{{font-size:13.5px;margin:26px 0 10px;color:var(--tx2);font-weight:600}}
  .desc{{color:var(--tx2);font-size:12.5px;margin-bottom:16px}}
  .grid{{display:grid;gap:18px;grid-template-columns:repeat(auto-fill,minmax(215px,1fr))}}
  .grid.wide{{grid-template-columns:repeat(auto-fill,minmax(340px,1fr))}}
  .card{{margin:0;background:var(--panel);border:1px solid var(--line);
    border-radius:11px;overflow:hidden;display:flex;flex-direction:column;
    transition:border-color .15s,transform .15s}}
  .card:hover{{border-color:#3d4c5e;transform:translateY(-2px)}}
  .shot{{background:
    linear-gradient(45deg,#1b2129 25%,transparent 25%,transparent 75%,#1b2129 75%),
    linear-gradient(45deg,#1b2129 25%,#151a21 25%,#151a21 75%,#1b2129 75%);
    background-size:14px 14px;background-position:0 0,7px 7px;
    display:flex;align-items:flex-start;justify-content:center;
    height:420px;overflow:hidden;cursor:zoom-in}}
  .grid.wide .shot{{height:330px}}
  .shot img{{width:100%;height:auto;display:block}}
  figcaption{{padding:9px 12px;border-top:1px solid var(--line);font-size:12px}}
  .nm{{font-weight:600;margin-right:7px;font-size:12.5px}}
  code{{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;
    color:var(--tx2);font-size:11px}}
  .meta{{display:block;color:var(--tx2);font-size:11px;margin-top:2px}}
  .tok{{width:100%;border-collapse:collapse;background:var(--panel);
    border:1px solid var(--line);border-radius:10px;overflow:hidden;font-size:12.5px}}
  .tok th{{text-align:left;padding:9px 13px;color:var(--tx2);font-weight:600;
    background:#1b222b;border-bottom:1px solid var(--line);font-size:12px}}
  .tok td{{padding:8px 13px;border-bottom:1px solid #1d242e;vertical-align:middle}}
  .tok tr:last-child td{{border-bottom:none}}
  .tok .nm{{font-weight:600}}
  .tok .mono{{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;
    font-size:11.5px;color:var(--tx2)}}
  .tok .tag{{color:var(--tx2);font-size:11px}}
  .sw{{display:inline-block;width:30px;height:18px;border-radius:5px;
    vertical-align:middle;margin-right:9px;border:1px solid #ffffff22}}
  .sw.grad{{width:64px}}
  .sw.img{{background:#2a323d;color:var(--tx2);font-size:9px;text-align:center;
    line-height:16px;font-weight:700}}
  .cols{{display:grid;gap:20px;grid-template-columns:1fr 1fr}}
  @media(max-width:1100px){{.cols{{grid-template-columns:1fr}}}}
  .lightbox{{position:fixed;inset:0;background:rgba(0,0,0,.93);z-index:100;
    display:none;align-items:center;justify-content:center;padding:20px;cursor:zoom-out}}
  .lightbox.on{{display:flex}}
  .lightbox img{{max-width:100%;max-height:100%;object-fit:contain;border-radius:5px}}
  .lightbox .cap{{position:absolute;bottom:14px;color:var(--tx2);font-size:12px}}
</style>
</head>
<body>
<header>
  <h1>Easeit · Figma 真实截图 — 双页画廊</h1>
  <div class="sub">文件 <code>9z8fa1Ht7mp0IsjbuB2z5I</code> · ASD低高保真 ·
    全部经 Figma 原生 <code>exportAsync</code> 渲染导出（@2x），非画布截图</div>
  <div class="bar">
    <span class="pill ok">Page 01 · 13 块界面 393×852</span>
    <span class="pill ok">Page 02 · 19 个组件 / 规范板</span>
    <span class="pill acc">{len(tokens["paintStyles"])} 个颜色 / 渐变 token</span>
    <span class="pill">{len(tokens["effectStyles"])} 个阴影 token</span>
    <span class="pill">点击图片可放大</span>
  </div>
</header>
<nav>
  <a href="#p01">Page 01 · 高保真产品界面</a>
  <a href="#p02">Page 02 · 组件与资源归档</a>
  <a href="#tok">设计 Token</a>
</nav>
<main>
  <section id="p01">
    <h2>Page 01「高保真产品界面」</h2>
    <div class="desc">13 块移动端画板，统一 393×852 Figma 单位，导出 786×1704 px。</div>
    <div class="grid">{p01_cards}
    </div>
  </section>

  <section id="p02">
    <h2>Page 02「组件与资源归档」</h2>
    <div class="desc">Section「组件与UI参考」(4017:13170) · 9517×3200 Figma 单位</div>

    <h3>UI Kit 设计规范板</h3>
    <div class="grid wide">{p02_panel_cards}
    </div>

    <h3>组件与变体集</h3>
    <div class="grid wide">{p02_comp_cards}
    </div>

    <h3>整页全景（14% 缩略）</h3>
    <div class="grid wide">
      <figure class="card">
        <div class="shot" style="height:420px">
          <img src="p02/overview_section.png" alt="组件与UI参考 全景">
        </div>
        <figcaption>
          <span class="nm">组件与UI参考</span><code>4017:13170</code>
          <span class="meta">Section 9517×3200 · 整页缩略</span>
        </figcaption>
      </figure>
    </div>
  </section>

  <section id="tok">
    <h2>设计 Token（从 Figma 样式库读取）</h2>
    <div class="desc">fileKey 9z8fa1Ht7mp0IsjbuB2z5I · Page 02 · Local paint / effect styles</div>
    <div class="cols">
      <div>
        <h3 style="margin-top:0">颜色与渐变（{len(tokens["paintStyles"])}）</h3>
        {paint_tbl}
      </div>
      <div>
        <h3 style="margin-top:0">阴影 / 效果（{len(tokens["effectStyles"])}）</h3>
        {effect_tbl}
      </div>
    </div>
  </section>
</main>

<div class="lightbox" id="lb">
  <img id="lbimg" alt="">
  <div class="cap" id="lbcap"></div>
</div>
<script>
const lb=document.getElementById('lb'),lbimg=document.getElementById('lbimg'),
      lbcap=document.getElementById('lbcap');
document.addEventListener('click',e=>{{
  const img=e.target.closest('.card img');
  if(img){{lbimg.src=img.src;lbcap.textContent=img.alt;lb.classList.add('on');return;}}
  if(e.target.closest('#lb')||e.target.id==='lb')lb.classList.remove('on');
}});
document.addEventListener('keydown',e=>{{if(e.key==='Escape')lb.classList.remove('on');}});
</script>
</body>
</html>
"""
    out = ROOT / "gallery.html"
    out.write_text(doc, encoding="utf-8")
    print(f"-> {out} ({len(doc)} bytes)")


if __name__ == "__main__":
    main()
