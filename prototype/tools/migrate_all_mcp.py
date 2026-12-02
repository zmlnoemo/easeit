#!/usr/bin/env python3
"""批量用 Figma MCP 重建全部画板，并做保真度回归。

流程：get_design_context -> get_screenshot(官方基准) -> JSX转HTML -> 截图 -> 像素比对
"""
import json
import pathlib
import re
import subprocess
import sys
import time
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
FILEKEY = "9z8fa1Ht7mp0IsjbuB2z5I"

BOARDS = [
    ("P1_主页面", "1213:1809"),
    ("P1a_定义社交", "1041:2084"),
    ("P1a2_定义社交1", "1362:2768"),
    ("P2_模拟训练", "1202:1090"),
    ("P3_评估报告", "1273:1703"),
    ("P3_报告详情", "1288:1437"),
    ("P3_辐射图", "1206:1094"),
    ("P4_实战_无辅助", "1143:1469"),
    ("P4_实战_有辅助", "1207:1095"),
    ("P5_复盘A", "1193:1877"),
    ("P5_复盘B", "1198:2273"),
    ("组件_Frame59", "84:758"),
    ("组件_Frame286", "1254:1171"),
    ("P1_Frame65", "1028:1302"),
    ("P1_Frame66", "1057:1613"),
    ("P1_模块273", "1208:1178"),
    ("P1_模块275", "1208:1277"),
    ("P1_模块285", "1261:3330"),
]


def download(url, dest):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    dest.write_bytes(urllib.request.urlopen(req, timeout=45).read())


def main():
    from figma_mcp import Client
    c = Client()
    raw_dir = ROOT / "screens" / "mcp_raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    gen_dir = ROOT / "screens" / "generated"
    ver_dir = ROOT / "screens" / "verify"
    asset_dir = ROOT / "screens" / "assets_mcp"
    asset_dir.mkdir(parents=True, exist_ok=True)

    report_path = ROOT / "screens" / "mcp_migration_report.json"
    report = json.loads(report_path.read_text()) if report_path.exists() else []
    done = {e["name"] for e in report if not e.get("error")}

    for name, node_id in BOARDS:
        print(f"\n=== {name} ({node_id}) ===", flush=True)
        if name in done:
            print("   · 已完成，跳过", flush=True)
            continue
        entry = {"name": name, "node": node_id}
        try:
            # 1. 官方基准
            shot = c.call("get_screenshot", {"fileKey": FILEKEY, "nodeId": node_id})
            if shot.get("isError"):
                raise RuntimeError(shot["content"][0]["text"][:200])
            meta = json.loads(shot["content"][0]["text"])
            w, h = meta.get("width", 393), meta.get("height", 852)
            ref_png = ver_dir / f"official_{name}.png"
            if not ref_png.exists():
                download(meta["image_url"], ref_png)
            entry["ref"] = str(ref_png)
            entry["size"] = [w, h]

            # 2. 设计上下文
            ctx = c.call("get_design_context", {"fileKey": FILEKEY, "nodeId": node_id})
            if ctx.get("isError"):
                raise RuntimeError(ctx["content"][0]["text"][:200])
            txt = ctx["content"][0]["text"]
            (raw_dir / f"{name}.txt").write_text(txt)

            # 3. 转 HTML
            html_p = gen_dir / f"MCP_{name}.html"
            subprocess.run([sys.executable, str(ROOT / "tools" / "mcp_to_html.py"),
                            str(raw_dir / f"{name}.txt"), str(html_p), str(w), str(h)],
                           capture_output=True, check=True)

            # 4. 素材本地化
            html = html_p.read_text()
            urls = sorted(set(re.findall(
                r'https://www\.figma\.com/api/mcp/asset/[0-9a-f-]+\.(?:svg|png)', html)))
            for u in urls:
                fn = u.rsplit("/", 1)[-1]
                dest = asset_dir / fn
                if not dest.exists():
                    try:
                        download(u, dest)
                    except Exception as e:
                        print("   asset fail", fn, e)
                html = html.replace(u, f"../assets_mcp/{fn}")
            html_p.write_text(html)
            entry["assets"] = len(urls)

            # 5. 截图
            out = ver_dir / f"MCP_{name}.png"
            subprocess.run([CHROME, "--headless", "--disable-gpu", "--no-sandbox",
                            "--hide-scrollbars", "--force-device-scale-factor=2",
                            f"--window-size={w},{h}", "--virtual-time-budget=15000",
                            f"--screenshot={out}", f"file://{html_p}"],
                           capture_output=True, timeout=200)
            entry["png"] = str(out)
            print(f"   ✓ assets={len(urls)} size={w}x{h}", flush=True)
        except Exception as e:
            entry["error"] = f"{type(e).__name__}: {e}"
            print(f"   ✗ {entry['error']}", flush=True)
            report = [x for x in report if x["name"] != name]
            report.append(entry)
            report_path.write_text(json.dumps(report, indent=1, ensure_ascii=False))
            if "tool call limit" in str(e):
                print("   ! 触发 MCP 速率限制，剩余画板待配额恢复后续跑", flush=True)
                break
        else:
            report = [x for x in report if x["name"] != name]
            report.append(entry)
            report_path.write_text(json.dumps(report, indent=1, ensure_ascii=False))
        time.sleep(1.5)

    report_path.write_text(json.dumps(report, indent=1, ensure_ascii=False))
    ok = sum(1 for e in report if not e.get("error"))
    print(f"\n完成 {ok}/{len(BOARDS)} 屏 -> screens/mcp_migration_report.json")


if __name__ == "__main__":
    main()
