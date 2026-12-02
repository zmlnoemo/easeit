#!/usr/bin/env python3
"""生成 OCR 任务清单并等待结果。"""
import json
import sys
import time
from pathlib import Path

FILES = [
    {"name": "APP_原型首屏", "url": "/screens/shots/app_home.png"},
    {"name": "REF_设计稿主页面", "url": "/screens/主页面_1213_1809.png"},
]
Path("tools/files3.json").write_text(json.dumps(FILES, ensure_ascii=False), encoding="utf-8")
print("wrote tools/files3.json")

res = Path("screens/_struct/ocr_results.json")
res.unlink(missing_ok=True)

# 等待 OCR 服务回调
for _ in range(90):
    time.sleep(2)
    if res.exists():
        data = json.loads(res.read_text())
        if len(data) >= len(FILES):
            break
if res.exists():
    for r in json.loads(res.read_text()):
        print("\n########", r["name"], "########")
        print(r["text"][:2000])
else:
    print("timeout: no ocr results")
