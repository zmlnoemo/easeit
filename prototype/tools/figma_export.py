#!/usr/bin/env python3
"""从环境变量 FIGMA_TOKEN 导出 Figma 节点为 PNG，避免 token 内联在命令行。"""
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


def get(path, **params):
    url = f"{API}{path}"
    if params:
        url += "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"X-Figma-Token": TOKEN})
    with urllib.request.urlopen(req, timeout=90) as r:
        return json.loads(r.read().decode())


def get_image(node_id, scale=2, fmt="png"):
    """导出节点图片 URL。HTTP 429 用长退避应对 Figma 限流。"""
    for attempt in range(8):
        try:
            d = get("/images/" + FILE_KEY, ids=node_id, format=fmt, scale=scale)
        except urllib.error.HTTPError as e:
            if e.code == 429:
                wait = min(10 * (2 ** attempt), 120)
                print(f"  429 限流，等待 {wait}s 后重试 ({attempt+1}/8)")
                time.sleep(wait)
            else:
                print(f"  HTTP {e.code}: {e.reason}")
                time.sleep(5 * (attempt + 1))
            continue
        except Exception as e:
            print(f"  异常 {type(e).__name__}: {e}")
            time.sleep(5 * (attempt + 1))
            continue
        if d.get("err"):
            print("  api err:", d["err"])
            time.sleep(10 * (attempt + 1))
            continue
        url = (d.get("images") or {}).get(node_id)
        if url:
            return url
        time.sleep(5 * (attempt + 1))
    return None


def download(url, path):
    req = urllib.request.Request(url, headers={"User-Agent": "easeit-prototype"})
    with urllib.request.urlopen(req, timeout=120) as r:
        data = r.read()
    with open(path, "wb") as f:
        f.write(data)
    return len(data)


if __name__ == "__main__":
    node_id = sys.argv[1]
    out = sys.argv[2]
    scale = float(sys.argv[3]) if len(sys.argv) > 3 else 2
    url = get_image(node_id, scale)
    if not url:
        sys.exit("failed to get image url")
    n = download(url, out)
    print(f"OK {out} {n} bytes")
