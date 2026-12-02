#!/usr/bin/env python3
"""MCP 版页面一键重建：拉取上下文 -> 转 HTML -> 本地化素材 -> 截图 -> A/B 对比。"""
import json
import pathlib
import re
import subprocess
import sys
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
FILEKEY = "9z8fa1Ht7mp0IsjbuB2z5I"


def build(node_id, name, width=393, height=852):
    sys.path.insert(0, str(ROOT / "tools"))
    from figma_mcp import Client
    c = Client()
    print(f"[1/5] get_design_context {node_id} …")
    res = c.call("get_design_context", {"fileKey": FILEKEY, "nodeId": node_id})
    txt = res["content"][0]["text"]
    (ROOT / "screens" / "mcp_raw").mkdir(parents=True, exist_ok=True)
    (ROOT / "screens" / "mcp_raw" / f"{name}.txt").write_text(txt)

    print("[2/5] JSX -> HTML …")
    subprocess.run([sys.executable, str(ROOT / "tools" / "mcp_to_html.py"),
                    str(ROOT / "screens" / "mcp_raw" / f"{name}.txt"),
                    str(ROOT / "screens" / "generated" / f"MCP_{name}.html"),
                    str(width), str(height)], check=True)

    print("[3/5] 本地化素材 …")
    html_p = ROOT / "screens" / "generated" / f"MCP_{name}.html"
    html = html_p.read_text()
    urls = sorted(set(re.findall(r'https://www\.figma\.com/api/mcp/asset/[0-9a-f-]+\.svg', html)))
    outdir = ROOT / "screens" / "assets_mcp"
    outdir.mkdir(parents=True, exist_ok=True)
    for u in urls:
        fn = u.rsplit("/", 1)[-1]
        dest = outdir / fn
        if not dest.exists():
            try:
                dest.write_bytes(urllib.request.urlopen(
                    urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}),
                    timeout=30).read())
            except Exception as e:
                print("   fail", fn, e)
        html = html.replace(u, f"../assets_mcp/{fn}")
    html_p.write_text(html)

    print("[4/5] 截图 …")
    out = ROOT / "screens" / "verify" / f"MCP_{name}.png"
    subprocess.run([CHROME, "--headless", "--disable-gpu", "--no-sandbox",
                    "--hide-scrollbars", "--force-device-scale-factor=2",
                    f"--window-size={width},{height}", "--virtual-time-budget=15000",
                    f"--screenshot={out}", f"file://{html_p}"],
                   capture_output=True, timeout=180)
    print("   ", out)
    return out


if __name__ == "__main__":
    node_id = sys.argv[1]
    name = sys.argv[2]
    build(node_id, name)
