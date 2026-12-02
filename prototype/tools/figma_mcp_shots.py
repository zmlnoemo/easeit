#!/usr/bin/env python3
"""Figma MCP 截图抓取器：批量导出 page 01 的画板 PNG。

    python3 tools/figma_mcp_shots.py 4021:6362 4021:6513 ...

输出: screens/figma_export/<nodeId>.png
依赖 Figma MCP Starter 配额（每画板 1 次 get_screenshot 调用）。
"""
import base64
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from figma_mcp import Client, rpc  # noqa: E402

FILE_KEY = "9z8fa1Ht7mp0IsjbuB2z5I"
OUT = Path("screens/figma_export")


def save_image(result, dst):
    """MCP 返回可能是 {imageUrl: ...} 或 content 里带 image 数据。"""
    sc = result.get("structuredContent") or {}
    if "imageUrl" in sc:
        url = sc["imageUrl"]
    else:
        for c in result.get("content") or []:
            if c.get("type") == "image":
                dst.write_bytes(base64.b64decode(c["data"]))
                return dst.stat().st_size
            if c.get("type") == "text":
                try:
                    d = json.loads(c["text"])
                except json.JSONDecodeError:
                    continue
                if isinstance(d, dict):
                    if "imageUrl" in d:
                        url = d["imageUrl"]
                        break
                    if "image" in d and isinstance(d["image"], str):
                        dst.write_bytes(base64.b64decode(d["image"]))
                        return dst.stat().st_size
        raise SystemExit(f"no image in result: {json.dumps(result)[:400]}")
    import urllib.request
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=120) as r:
        dst.write_bytes(r.read())
    return dst.stat().st_size


def main():
    ids = sys.argv[1:]
    if not ids:
        print(__doc__)
        return
    OUT.mkdir(parents=True, exist_ok=True)
    c = Client()
    for i, nid in enumerate(ids):
        dst = OUT / f"{nid.replace(':', '_')}.png"
        if dst.exists() and dst.stat().st_size > 1000:
            print(f"  skip {dst.name} ({dst.stat().st_size})")
            continue
        res = c.call("get_screenshot", {"fileKey": FILE_KEY, "nodeId": nid})
        if res is None or res.get("error"):
            print(f"  ERR {nid}: {json.dumps(res, ensure_ascii=False)[:300]}")
            break
        try:
            n = save_image(res, dst)
            print(f"  ok {dst.name} ({n} bytes)")
        except SystemExit as e:
            print(f"  ERR {nid}: {e}")
            break
        time.sleep(1)


if __name__ == "__main__":
    main()
