#!/usr/bin/env python3
"""批量抓取 Figma 节点截图（配合浏览器手动导航使用）。

用法:
  python3 tools/figma_capture_batch.py <spec.json>

spec.json: [{"id":"4017:13196","name":"02文本","w":852,"h":732,"out":"p02/4017_13196_02文本.png"}, ...]
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from figma_crop_any import crop_to  # noqa: E402


def main():
    spec_path = Path(sys.argv[1])
    spec = json.loads(spec_path.read_text())
    base = spec_path.parent
    for item in spec:
        src = Path(item["src"])
        out = base / item["out"]
        aspect = item["w"] / item["h"]
        res = crop_to(src, out, aspect=aspect)
        if not res:
            print(f"!! {item.get('id','?')} {item.get('name','')} NOT FOUND")
            continue
        x0, y0, x1, y1, sw, sh = res
        ok = "ok " if abs((sw / sh) - aspect) / aspect < 0.03 else "?? "
        print(f"{ok}{item.get('id','?'):16s} {item.get('name',''):20s} "
              f"{sw}x{sh} aspect={sw/sh:.4f} (want {aspect:.4f}) -> {item['out']}")


if __name__ == "__main__":
    main()
