#!/usr/bin/env python3
"""为 OCR 页面生成文件清单（含图片的绝对 URL），供浏览器批量识别。"""
import json
from pathlib import Path

SCREENS = Path("screens")
files = []
for p in sorted(SCREENS.glob("*.png")):
    files.append({"name": p.name, "url": "/screens/" + p.name})

out = Path("tools/files.json")
out.write_text(json.dumps(files, ensure_ascii=False), encoding="utf-8")
print("wrote", out, len(files), "files")
for f in files:
    print(" ", f["name"])
