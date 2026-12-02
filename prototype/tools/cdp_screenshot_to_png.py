#!/usr/bin/env python3
"""从 CDP 响应日志中提取 Page.captureScreenshot 的 base64 并写成 PNG。

用法:
    python3 tools/cdp_screenshot_to_png.py <cdp-response-*.json> <out.png>
"""
import base64
import json
import sys
from pathlib import Path


def extract(obj):
    """递归寻找 data 字段里的 base64 PNG。"""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == "data" and isinstance(v, str) and len(v) > 1000:
                return v
            r = extract(v)
            if r:
                return r
    elif isinstance(obj, list):
        for v in obj:
            r = extract(v)
            if r:
                return r
    return None


def main():
    src, dst = sys.argv[1], sys.argv[2]
    raw = Path(src).read_text()
    obj = json.loads(raw)
    data = extract(obj)
    if not data:
        raise SystemExit("no base64 data found")
    if data.startswith("data:"):
        data = data.split(",", 1)[1]
    png = base64.b64decode(data)
    Path(dst).write_bytes(png)
    print(f"{dst}  {len(png)} bytes")


if __name__ == "__main__":
    main()
