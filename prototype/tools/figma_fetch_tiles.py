#!/usr/bin/env python3
"""从浏览器拿到的 Figma tile URL 列表下载图片。

用法:
    python3 tools/figma_fetch_tiles.py <urls.txt> <outdir>
"""
import sys
import urllib.request
from pathlib import Path


def main():
    urls_file = Path(sys.argv[1])
    outdir = Path(sys.argv[2])
    outdir.mkdir(parents=True, exist_ok=True)
    urls = [l.strip() for l in urls_file.read_text().splitlines() if l.strip()]
    for i, u in enumerate(urls):
        ext = ".webp"
        for e in (".png", ".jpg", ".jpeg", ".webp"):
            if u.split("?")[0].endswith(e):
                ext = e
        dst = outdir / f"tile_{i:03d}{ext}"
        if dst.exists() and dst.stat().st_size > 0:
            print(f"  skip {dst.name} ({dst.stat().st_size})")
            continue
        try:
            req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                data = r.read()
            dst.write_bytes(data)
            print(f"  ok {dst.name} ({len(data)} bytes)")
        except Exception as e:
            print(f"  FAIL {i}: {e}")
    print("done ->", outdir)


if __name__ == "__main__":
    main()
