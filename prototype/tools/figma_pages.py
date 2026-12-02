#!/usr/bin/env python3
"""读取 Figma 文件完整结构：列出所有 page 及其下的画板/frame。

用法:
    python3 tools/figma_pages.py                  # 只列 page
    python3 tools/figma_pages.py <pageId>         # 列该 page 下的子节点
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from figma_mcp import Client, rpc  # noqa: E402

FILE_KEY = "9z8fa1Ht7mp0IsjbuB2z5I"
PROTO = "2025-06-18"


def call(c, tool, args):
    res, _ = rpc("tools/call", {"name": tool, "arguments": args}, _sid=c.sid, _id=3)
    if res is None:
        return {"error": "no result"}
    if "error" in res:
        return {"error": res["error"]}
    txt = res["content"][0]["text"]
    try:
        return json.loads(txt)
    except json.JSONDecodeError:
        return {"raw": txt}


def walk(node, depth=0, maxdepth=3, out=None):
    out = out if out is not None else []
    out.append((depth, node))
    if depth < maxdepth:
        for ch in node.get("children") or []:
            walk(ch, depth + 1, maxdepth, out)
    return out


def main():
    c = Client()
    # get_code / get_metadata with nodeId = page
    meta = call(c, "get_metadata", {"fileKey": FILE_KEY, "nodeId": "0:0"})
    Path("screens/_struct").mkdir(parents=True, exist_ok=True)
    Path("screens/_struct/mcp_metadata_root.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1))

    # tools list to see what's available
    res, _ = rpc("tools/list", {}, _sid=c.sid)
    names = [t["name"] for t in res.get("tools", [])]
    print("AVAILABLE TOOLS:", ", ".join(names))
    print()

    # metadata root: find pages
    if "document" in meta:
        doc = meta["document"]
        for page in doc.get("children") or []:
            print(f"PAGE id={page.get('id')} name={page.get('name')}")
    else:
        print(json.dumps(meta, ensure_ascii=False)[:2000])
        return

    if len(sys.argv) > 1:
        target = sys.argv[1]
        m2 = call(c, "get_metadata", {"fileKey": FILE_KEY, "nodeId": target})
        Path(f"screens/_struct/mcp_metadata_{target.replace(':','_')}.json").write_text(
            json.dumps(m2, ensure_ascii=False, indent=1))
        print(f"\n=== node {target} ===")
        print(json.dumps(m2, ensure_ascii=False)[:4000])


if __name__ == "__main__":
    main()
