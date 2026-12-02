#!/usr/bin/env python3
"""通过 Figma 内部 API (node.exportAsync) 导出节点 PNG。

浏览器端脚本负责 exportAsync + base64 分片；本脚本拼接并落盘。
用法：见 tools/figma_export_batch.md
"""
import base64
import json
import os
import sys
from pathlib import Path

CHUNK = 20000


def main():
    # 输入：CDP 响应 JSON 列表，每个元素含 {"chunk": "...", "done": bool}
    src = Path(sys.argv[1])
    dst = Path(sys.argv[2])
    data = json.loads(src.read_text())
    b64 = "".join(d["chunk"] for d in data)
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(base64.b64decode(b64))
    print(f"-> {dst} {dst.stat().st_size} bytes")


if __name__ == "__main__":
    main()
