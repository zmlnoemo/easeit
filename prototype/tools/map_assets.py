#!/usr/bin/env python3
"""把 ctx_cached_*.txt 里的 Figma asset URL 映射到本地缓存的 prototype/screens/assets_mcp 文件。

用法: python3 map_assets.py ctx_cached_home.txt [...]
输出: 每行 "assetName  uuid  ->  local_path (存在与否)"
"""
import re
import sys
from pathlib import Path

ROOT = Path("/Users/zml/aiwork/easeit")
CACHE = ROOT / "prototype" / "screens" / "assets_mcp"
ASSETS = ROOT / "prototype" / "screens" / "assets"


def load_map():
    m = {}
    for d in (CACHE, ASSETS):
        if not d.exists():
            continue
        for f in d.iterdir():
            m[f.stem] = f
    return m


def main():
    amap = load_map()
    used = {}
    for path in sys.argv[1:]:
        text = Path(path).read_text(encoding="utf-8")
        for name, url in re.findall(r'const (\w+) = "(https://[^"]+/asset/([^"]+)"', text):
            used.setdefault(url.split("/")[-1], set()).add(name)

    missing = []
    for uuid, names in sorted(used.items()):
        f = amap.get(uuid)
        status = str(f) if f else "MISSING"
        if not f:
            missing.append((uuid, names))
        print(f"{uuid}  {sorted(names)}  ->  {status}")
    print(f"\n总计 {len(used)} 个资源，缺失 {len(missing)}")
    for uuid, names in missing:
        print("  MISSING", uuid, sorted(names))


if __name__ == "__main__":
    main()
