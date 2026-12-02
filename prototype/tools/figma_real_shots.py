#!/usr/bin/env python3
"""Figma 真实截图抓取 —— 驱动脚本（MCP 上下文说明）。

流程（每个画板）：
  1. browser_navigate 到 figma.com/design/<KEY>/...?node-id=<ID>&p=f
  2. Runtime.evaluate：把 zoom 设为 100%，等 canvas 渲染完成
  3. Page.captureScreenshot -> 落盘（CDP 响应里带 base64）
  4. Python 端裁出画布 + 检出画板矩形 + 裁出每个 393x852 画板

关键事实（已验证）：
  * canvas.toDataURL() 在 Figma 里拿不到 WebGL 内容（空白），
    必须用 CDP Page.captureScreenshot（能拿到合成后的真实画面）。
  * Figma 页面里 fetch/XHR 被 patch，无法 POST 到本地 sink；
    截图数据通过 MCP 的 CDP 响应文件落盘。
  * zoom=100% 时：1 Figma 单位 = 1 设备像素（DPR=2 时 CSS 缩放 0.5）。
  * 画布左边界 = 298 CSS px * DPR。
"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "screens" / "figma_real"
FILE_KEY = "9z8fa1Ht7mp0IsjbuB2z5I"
BASE = f"https://www.figma.com/design/{FILE_KEY}/ASD%E4%BD%8E%E9%AB%98%E4%BF%9D%E7%9C%9F"

# Page 01 的 13 个真机画板（393x852），坐标来自 screens/_struct/page01_positions.json
BOARDS = [
    ("4021:6362", "home",        "主页面1"),
    ("4021:6440", "home-v2",     "主页面1-变体"),
    ("4021:6513", "config",      "主页面2-定义社交"),
    ("4021:9208", "config-v2",   "主页面2-变体"),
    ("4021:6704", "live",        "实战辅助"),
    ("4021:6836", "train",       "练习界面"),
    ("4021:6937", "train-v2",    "练习界面-变体"),
    ("4021:7038", "report1",     "评估报告1"),
    ("4021:7293", "report2",     "评估报告2"),
    ("4021:7548", "review1",     "对话复盘-建议1"),
    ("4021:7679", "review2",     "对话复盘-建议2"),
    ("4021:7806", "records1",    "记录1"),
    ("4021:8569", "records2",    "记录2"),
]


def url_for(node_id):
    return f"{BASE}?node-id={node_id.replace(':', '-')}&p=f"


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "list"
    if cmd == "list":
        for nid, key, label in BOARDS:
            print(f"{nid:12} {key:12} {label}")
        print(f"\nurl: {url_for(BOARDS[0][0])}")
    elif cmd == "manifest":
        OUT.mkdir(parents=True, exist_ok=True)
        man = [{"nodeId": n, "key": k, "label": l, "url": url_for(n),
                "out": str(OUT / f"{k}_{n.replace(':', '_')}.png")}
               for n, k, l in BOARDS]
        (OUT / "manifest.json").write_text(
            json.dumps(man, ensure_ascii=False, indent=1))
        print(f"-> {OUT / 'manifest.json'} ({len(man)} boards)")


if __name__ == "__main__":
    main()
