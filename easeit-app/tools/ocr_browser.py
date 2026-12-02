#!/usr/bin/env python3
"""OCR reference PNGs offline using the vendored tesseract.js inside Chromium.

Prints line-level bounding boxes in PNG pixel coordinates (top-left origin).
"""
import asyncio
import functools
import http.server
import shutil
import socketserver
import sys
import threading
from pathlib import Path

from playwright.async_api import async_playwright

TOOLS = Path('/Users/zml/aiwork/easeit/prototype/tools')
TMP = Path('/tmp/ocrpage')
PORT = 8931

HTML = """<!DOCTYPE html><html><head><meta charset="utf-8"></head>
<body><div id="log"></div><canvas id="c"></canvas>
<script src="vendor/tesseract.min.js"></script>
<script>
window.__OCR__ = async function (url) {
  const base = new URL('/vendor/', location.href).href;
  const lang = new URL('/tessdata', location.href).href;
  const worker = await Tesseract.createWorker('chi_sim+eng', 1, {
    workerPath: base + 'worker.min.js', corePath: base, langPath: lang,
    gzip: true, cacheMethod: 'none', logger: () => {},
  });
  const img = new Image();
  img.src = url;
  await img.decode();
  const c = document.getElementById('c');
  c.width = img.width; c.height = img.height;
  const g = c.getContext('2d');
  g.drawImage(img, 0, 0);
  const { data } = await worker.recognize(c);
  await worker.terminate();
  const lines = [];
  for (const b of (data.blocks || []))
    for (const p of (b.paragraphs || []))
      for (const l of (p.lines || []))
        lines.push({ bbox: l.bbox, text: l.text.trim(), conf: l.confidence });
  return { text: data.text, w: img.width, h: img.height, lines };
};
</script></body></html>"""


def serve():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(TMP))
    socketserver.TCPServer.allow_reuse_address = True
    with socketserver.TCPServer(('127.0.0.1', PORT), handler) as httpd:
        httpd.serve_forever()


async def main():
    targets = [Path(t) for t in sys.argv[1:]]
    if TMP.exists():
        shutil.rmtree(TMP)
    (TMP / 'files').mkdir(parents=True)
    (TMP / 'index.html').write_text(HTML)
    for name in ('vendor', 'tessdata'):
        shutil.copytree(TOOLS / name, TMP / name)
    for t in targets:
        shutil.copy(t, TMP / 'files' / t.name)

    threading.Thread(target=serve, daemon=True).start()
    await asyncio.sleep(1)

    async with async_playwright() as p:
        browser = await p.chromium.launch()
        page = await browser.new_page()
        await page.goto(f'http://127.0.0.1:{PORT}/index.html')
        for t in targets:
            try:
                data = await page.evaluate(
                    "async (u) => await window.__OCR__(u)",
                    f'http://127.0.0.1:{PORT}/files/{t.name}',
                )
            except Exception as e:  # noqa: BLE001
                print(f'===== {t.name} ===== ERROR {e}')
                continue
            print(f'===== {t.name} =====')
            for l in data.get('lines', []):
                bb = l['bbox']
                print(f"x={bb['x0']:>4.0f} y={bb['y0']:>4.0f} w={bb['x1']-bb['x0']:>4.0f} "
                      f"h={bb['y1']-bb['y0']:>3.0f} c={l['conf']:>3.0f}  {l['text']}")
        await browser.close()


if __name__ == '__main__':
    asyncio.run(main())
