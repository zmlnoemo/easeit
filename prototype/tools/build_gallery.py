#!/usr/bin/env python3
"""生成 MCP vs 官方基准 vs 现有原型 的三栏对照画廊页。"""
import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
VER = ROOT / "screens" / "verify"
OUT = ROOT / "screens" / "compare_gallery.html"

BOARDS = [
    ("P1_主页面", "P1_主页面_1213_1809"),
    ("P1a_定义社交", "P1a_定义社交_1041_2084"),
    ("P1a2_定义社交1", "P1a2_定义社交1_1362_2768"),
    ("P2_模拟训练", "P2_模拟训练_1202_1090"),
    ("P3_评估报告", "P3_评估报告_1273_1703"),
    ("P3_报告详情", "P3_报告详情_1288_1437"),
    ("P3_辐射图", "P3_辐射图_1206_1094"),
    ("P4_实战_无辅助", "P4_实战_无辅助_1143_1469"),
]

report = json.loads((ROOT / "screens" / "mcp_migration_report.json").read_text())
acc = {}
for e in report:
    if e.get("ref") and e.get("png"):
        ref = pathlib.Path(e["ref"])
        cand = pathlib.Path(e["png"])
        old_html = ROOT / "screens" / "generated" / f"{e['name']}.html"
        for cand_html, tag in [(cand, "mcp")]:
            pass
        acc[e["name"]] = {"ref": ref, "mcp": cand, "old_html": old_html}

cards = []
for name, old_stem in BOARDS:
    info = acc.get(name)
    if not info:
        continue
    ref = info["ref"]
    mcp = info["mcp"]
    old_png = VER / f"OLD_{name}.png"
    if not old_png.exists() and info["old_html"].exists():
        subprocess.run([CHROME, "--headless", "--disable-gpu", "--no-sandbox",
                        "--hide-scrollbars", "--force-device-scale-factor=2",
                        "--window-size=393,852", "--virtual-time-budget=12000",
                        f"--screenshot={old_png}", f"file://{info['old_html']}"],
                       capture_output=True, timeout=120)
    cards.append({
        "name": name,
        "ref": f"verify/{ref.name}",
        "mcp": f"verify/{mcp.name}",
        "old": f"verify/{old_png.name}" if old_png.exists() else None,
        "heat": f"verify/heat_{name}.png",
    })

html = ["<!DOCTYPE html><html><head><meta charset='utf-8'>",
        "<style>",
        "*{box-sizing:border-box;margin:0;padding:0}",
        "body{background:#0f1115;color:#e6e8eb;font:14px/1.5 -apple-system,'PingFang SC',sans-serif;padding:32px}",
        "h1{font-size:20px;margin-bottom:4px}",
        ".sub{color:#8b9199;margin-bottom:28px;font-size:13px}",
        ".grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(1080px,1fr));gap:28px}",
        ".card{background:#171a21;border-radius:14px;padding:18px}",
        ".title{font-weight:600;font-size:15px;margin-bottom:14px;display:flex;align-items:center;gap:10px}",
        ".dot{width:8px;height:8px;border-radius:50%;background:#4ade80}",
        ".cols{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}",
        ".col>div:first-child{color:#8b9199;font-size:11px;margin-bottom:6px;letter-spacing:.04em}",
        "img{width:100%;display:block;border-radius:8px;background:#fff}",
        ".heat{width:100%;display:block;border-radius:8px;margin-top:12px}",
        ".pill{font-size:11px;padding:2px 8px;border-radius:20px;background:#233;letter-spacing:.03em}",
        "</style></head><body>",
        "<h1>Figma MCP 还原质量对照</h1>",
        "<div class='sub'>左：Figma 官方服务端渲染（基准） ｜ 中：MCP 生成 ｜ 右：现有原型 ｜ 下：差异热力图（红=不一致）</div>",
        "<div class='grid'>"]

for c in cards:
    old = (f"<img src='{c['old']}'>" if c["old"] else
           "<div style='color:#555;font-size:12px;padding:20px 0'>（无对照）</div>")
    html.append(
        f"<div class='card'>"
        f"<div class='title'><span class='dot'></span>{c['name']}"
        f"<span class='pill'>MCP 管线</span></div>"
        f"<div class='cols'>"
        f"<div><div>FIGMA 官方</div><img src='{c['ref']}'></div>"
        f"<div><div>MCP 生成</div><img src='{c['mcp']}'></div>"
        f"<div><div>现有原型</div>{old}</div>"
        f"</div>"
        f"<img class='heat' src='{c['heat']}'>"
        f"</div>")

html.append("</div></body></html>")
OUT.write_text("\n".join(html))
print("生成", OUT)
