#!/usr/bin/env python3
"""在 Figma 编辑器中按 node-id 定位画板并抓取画布 PNG。

流程（需要 cursor-ide-browser MCP）：
  1. browser_navigate 到 figma 编辑器 URL（带 node-id）
  2. 等待渲染
  3. Runtime.evaluate 执行 canvas.toDataURL() → POST 到本地 sink
  4. 从 sink 取回 PNG

sink: tools/sink_server.py <outdir> <port>

本脚本只负责：生成 URL 列表 + 拼装最终保存路径。
实际抓取由 MCP 调用完成（见 tools/figma_capture.py 的 JS 片段）。
"""
import json
import sys
from pathlib import Path

FILE_KEY = "9z8fa1Ht7mp0IsjbuB2z5I"
OUT = Path("screens/figma_export")

# page 01 的 15 个真实 393×852 画板
BOARDS = [
    ("4021:6362", "home",        "主页面1"),
    ("4021:6513", "config",      "主页面2-定义社交"),
    ("4021:6704", "home-live",   "实战辅助(按下态)"),
    ("4021:6836", "train",       "练习界面"),
    ("4021:6937", "train2",      "练习界面-变体"),
    ("4021:7038", "report",      "评估报告1"),
    ("4021:7293", "report2",     "评估报告2"),
    ("4021:7548", "review1",     "对话复盘-建议1"),
    ("4021:7679", "review2",     "对话复盘-建议2"),
    ("4021:7806", "records1",    "记录1"),
    ("4021:8569", "records2",    "记录2"),
    ("4021:6440", "home2",       "主页面1-变体"),
    ("4021:9208", "config2",     "主页面2-变体"),
]


def url_for(node_id):
    return (f"https://www.figma.com/design/{FILE_KEY}/ASD%E4%BD%8E%E9%AB%98%E4%BF%9D%E7%9C%9F"
            f"?node-id={node_id.replace(':', '-')}&p=f")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    manifest = []
    for nid, key, label in BOARDS:
        manifest.append({
            "nodeId": nid, "key": key, "label": label,
            "url": url_for(nid),
            "out": str(OUT / f"{key}_{nid.replace(':', '_')}.png"),
        })
    (OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1))
    for m in manifest:
        print(f"{m['nodeId']:12} {m['key']:12} {m['label']}")
        print(f"             {m['url']}")


if __name__ == "__main__":
    main()
