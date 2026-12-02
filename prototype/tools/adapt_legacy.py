#!/usr/bin/env python3
"""为降级使用的旧版 Figma 离线渲染 HTML 注入 iframe 内自适应样式。

旧版结构：body(居中+padding) > .device(393x852) > .screen
在 iframe 中需要：
  - 去掉 body 的居中与外边距
  - 让 .device 贴左上角
  - 补一个 mcp_skin.js 兼容入口（无映射时自然不绑定）
"""
import pathlib
import re
import sys

STYLE = """
<style id="mcp-adapt">
  html, body { margin:0 !important; padding:0 !important; background:#fff !important;
                display:block !important; }
  .device { margin:0 !important; box-shadow:none !important; border-radius:0 !important;
            position:absolute !important; left:0 !important; top:0 !important; }
</style>
"""


def adapt(src: pathlib.Path, dst: pathlib.Path):
    h = src.read_text(encoding="utf-8")
    if "mcp-adapt" in h:
        dst.write_text(h, encoding="utf-8")
        return
    if "</head>" in h:
        h = h.replace("</head>", STYLE + "</head>", 1)
    else:
        h = STYLE + h
    # 引入交互脚本（相对路径不同，用绝对相对写法）
    h = h.replace("</body>", '<script src="../../mcp_skin.js"></script></body>')
    dst.write_text(h, encoding="utf-8")


if __name__ == "__main__":
    src = pathlib.Path(sys.argv[1])
    dst = pathlib.Path(sys.argv[2])
    adapt(src, dst)
    print(f"{dst} written")
