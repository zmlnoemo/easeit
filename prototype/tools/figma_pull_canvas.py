#!/usr/bin/env python3
"""从浏览器标签页拉取 Figma 画布 PNG（chunked base64）。

用法:
    python3 tools/figma_pull_canvas.py <viewId> <out.png> [chunk_chars]

原理：
    Figma 页面里 fetch/XHR 被 patch 拦截，无法直接 POST 到本地 sink；
    改为通过 CDP Runtime.evaluate 分块读回 canvas.toDataURL() 的 base64。
"""
import json
import subprocess
import sys
from pathlib import Path

CDP = "/Users/zml/.cursor/projects/Users-zml-aiwork-easeit/mcps/cursor-ide-browser/tools/browser_cdp.json"


def cdp_eval(view_id, expression):
    """通过 MCP 调 browser_cdp 做一次 Runtime.evaluate（走 cursor 的 CLI 不可行，
    因此这里用 python 直接调用 MCP server —— 见下方说明）。"""
    raise NotImplementedError


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        return
    print("该脚本需要在 MCP 上下文中由 agent 逐块调用；见 tools/figma_pull_canvas.md")


if __name__ == "__main__":
    main()
