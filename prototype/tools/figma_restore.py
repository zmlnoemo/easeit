#!/usr/bin/env python3
"""从 CDP 响应文件恢复 Figma 导出 PNG。

CDP 的大响应会被存成 JSON 文件，结构为:
  {"result": {"value": "<json string>", ...}, ...}
其中 value 可能是 JSON 字符串（{"id": "<b64>"}）或纯字符串。

用法: figma_restore.py <cdp_response.json> <输出目录> [node_id ...]
"""
import base64
import json
import sys
from pathlib import Path


def collect(value):
    """把 CDP 返回值解析成 {node_id: b64}。"""
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except json.JSONDecodeError:
            return {}
    if not isinstance(value, dict):
        return {}
    if "b64" in value and isinstance(value["b64"], str):
        return {"__single__": value["b64"]}
    out = {}
    for k, v in value.items():
        if isinstance(v, str) and len(v) > 100:
            out[k] = v
        elif isinstance(v, dict) and isinstance(v.get("b64"), str):
            out[k] = v["b64"]
    return out


def main():
    src = Path(sys.argv[1])
    outdir = Path(sys.argv[2])
    only = set(sys.argv[3:])
    outdir.mkdir(parents=True, exist_ok=True)

    data = json.loads(src.read_text())
    value = data.get("result", {}).get("value", data.get("value"))
    entries = collect(value)
    if not entries:
        print("no b64 entries found")
        return

    for nid, b64 in entries.items():
        if only and nid not in only:
            continue
        raw = base64.b64decode(b64)
        safe = nid.replace(":", "_")
        path = outdir / f"{safe}.png"
        path.write_bytes(raw)
        print(f"ok {path.name} {len(raw)} bytes")


if __name__ == "__main__":
    main()
