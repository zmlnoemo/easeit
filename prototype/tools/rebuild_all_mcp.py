#!/usr/bin/env python3
"""从 screens/mcp_raw/*.txt 重新生成全部 MCP HTML（含 mcp_skin.js 引用）。

尺寸取自 screens/_struct/file_full.json 的 absoluteBoundingBox。
"""
import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
GEN = ROOT / "screens" / "generated"
RAW = ROOT / "screens" / "mcp_raw"
STRUCT = ROOT / "screens" / "_struct" / "file_full.json"

# 文件名 -> nodeId
NODE = {
    "P1_主页面": "1213:1809",
    "P1a_定义社交": "1041:2084",
    "P1a2_定义社交1": "1362:2768",
    "P3_报告详情": "1288:1437",
    "P2_模拟训练": "1202:1090",
    "P3_评估报告": "1273:1703",
    "P3_辐射图": "1206:1094",
    "P4_实战_无辅助": "1143:1469",
    "评估报告_1273_1703": "1273:1703",
}


def sizes():
    d = json.loads(STRUCT.read_text())
    out = {}

    def walk(n):
        if not isinstance(n, dict):
            return
        nid = str(n.get("id", ""))
        if nid in NODE.values():
            bb = n.get("absoluteBoundingBox") or {}
            out[nid] = (int(bb.get("width", 393)), int(bb.get("height", 852)))
        for c in (n.get("children") or []):
            walk(c)

    walk(d["document"])
    return out


def main():
    sz = sizes()
    made = 0
    for f in sorted(RAW.glob("*.txt")):
        name = f.stem
        nid = NODE.get(name)
        if not nid:
            print(f"  ? 未知 node: {name}")
            continue
        w, h = sz.get(nid, (393, 852))
        dst = GEN / f"MCP_{name}.html"
        r = subprocess.run([sys.executable, str(ROOT / "tools" / "mcp_to_html.py"),
                            str(f), str(dst), str(w), str(h)],
                           capture_output=True, text=True)
        if r.returncode:
            print(f"  ✗ {name}: {r.stderr.strip()[:200]}")
            continue
        # 本地化资源
        html = dst.read_text(encoding="utf-8")
        import re
        urls = sorted(set(re.findall(r'https://www\.figma\.com/api/mcp/asset/[0-9a-f-]+\.(?:svg|png)', html)))
        for u in urls:
            html = html.replace(u, f"../assets_mcp/{u.rsplit('/', 1)[-1]}")
        dst.write_text(html, encoding="utf-8")
        print(f"  ✓ {name} ({w}x{h}, {len(urls)} assets)")
        made += 1
    print(f"\n重新生成 {made} 屏")


if __name__ == "__main__":
    main()
