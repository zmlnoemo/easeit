#!/usr/bin/env python3
"""一次性拉取整个 Figma 文件的节点树（含 depth），落盘缓存，之后离线分析。
Figma REST 深度接口有较严格的限流，因此只请求一次并长期复用缓存。
"""
import json
import os
import sys
import time
import urllib.parse
import urllib.request

FILE_KEY = "9z8fa1Ht7mp0IsjbuB2z5I"
TOKEN = os.environ.get("FIGMA_TOKEN")
if not TOKEN:
    sys.exit("FIGMA_TOKEN not set")
API = "https://api.figma.com/v1"
CACHE = "screens/_struct/file_full.json"


def fetch(depth):
    url = f"{API}/files/{FILE_KEY}?depth={depth}"
    req = urllib.request.Request(url, headers={"X-Figma-Token": TOKEN})
    with urllib.request.urlopen(req, timeout=180) as r:
        return json.loads(r.read().decode())


def main():
    if os.path.exists(CACHE):
        print("cache exists:", CACHE, os.path.getsize(CACHE))
        return
    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
    for attempt in range(8):
        try:
            print(f"attempt {attempt + 1} depth=8 ...")
            d = fetch(8)
            if d.get("err"):
                print("  err:", d["err"])
                time.sleep(10 * (attempt + 1))
                continue
            with open(CACHE, "w") as f:
                json.dump(d, f, ensure_ascii=False)
            print("saved", CACHE, os.path.getsize(CACHE))
            return
        except Exception as e:
            print("  retry", attempt + 1, e)
            time.sleep(15 * (attempt + 1))
    sys.exit("all attempts failed")


if __name__ == "__main__":
    main()
