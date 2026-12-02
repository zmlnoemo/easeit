#!/usr/bin/env python3
"""把浏览器内 __expResults 的 base64 导出结果落盘。

用法：
  python3 tools/figma_dump_exports.py <输出目录> <node_id> <node_id> ...
浏览器端需先执行 exportAsync 批量脚本，填充 window.__expResults。
"""
import base64
import json
import sys
from pathlib import Path

OUT = Path(sys.argv[1])
IDS = sys.argv[2:]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        nid = rec["id"]
        if IDS and nid not in IDS:
            continue
        b64 = rec.get("b64")
        if not b64:
            print(f"!! {nid} {rec.get('err', 'no b64')}")
            continue
        raw = base64.b64decode(b64)
        name = rec.get("name", nid).replace("/", "_")
        path = OUT / f"{nid.replace(':', '_')}_{name}.png"
        path.write_bytes(raw)
        print(f"ok {path.name} {len(raw)} bytes")


if __name__ == "__main__":
    main()
