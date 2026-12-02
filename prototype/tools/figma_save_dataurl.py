#!/usr/bin/env python3
"""从浏览器接收 base64 dataURL 并解码为图片文件。

用法:
    python3 tools/figma_save_dataurl.py <outfile>
"""
import base64
import sys
from pathlib import Path


def main():
    out = Path(sys.argv[1])
    out.parent.mkdir(parents=True, exist_ok=True)
    raw = sys.stdin.read().strip()
    if raw.startswith("data:"):
        raw = raw.split(",", 1)[1]
    data = base64.b64decode(raw)
    out.write_bytes(data)
    print(f"saved {out} ({len(data)} bytes)")


if __name__ == "__main__":
    main()
