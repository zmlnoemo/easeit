#!/usr/bin/env python3
"""检查作品集 08 节（用户反馈驱动的改进）的新版渲染。"""

import functools
import http.server
import pathlib
import socketserver
import threading

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[2]
PORT = 8899

Handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(ROOT / "portfolio"))


class Q(socketserver.TCPServer):
    allow_reuse_address = True


def main() -> None:
    srv = Q(("127.0.0.1", PORT), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    errs: list[str] = []
    failed: list[str] = []
    try:
        with sync_playwright() as p:
            b = p.chromium.launch(channel="chrome")
            pg = b.new_context(viewport={"width": 1440, "height": 1000}).new_page()
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            pg.on("requestfailed", lambda r: failed.append(r.url))
            pg.goto(f"http://127.0.0.1:{PORT}/", wait_until="networkidle")
            pg.wait_for_timeout(1200)

            pg.evaluate("document.querySelector('#feedback').scrollIntoView()")
            pg.wait_for_timeout(1200)

            print("kickers:", pg.evaluate("Array.from(document.querySelectorAll('.kicker')).map(k=>k.textContent.trim())"))
            print("fb items:", pg.evaluate("document.querySelectorAll('#feedback .fbitem').length"))
            print("lanes:", pg.evaluate("document.querySelectorAll('#feedback .lane').length"))
            print("sub heads:", pg.evaluate("Array.from(document.querySelectorAll('#feedback .sub')).map(s=>s.textContent.trim())"))
            print("mojibake in body:", pg.evaluate("document.body.innerText.includes('\\uFFFD')"))
            print("sub heights:", pg.evaluate("Array.from(document.querySelectorAll('#feedback .sub')).map(s=>Math.round(s.getBoundingClientRect().height))"))
            print("lane heights:", pg.evaluate("Array.from(document.querySelectorAll('#feedback .lane')).map(s=>Math.round(s.getBoundingClientRect().height))"))
            print("fb heights:", pg.evaluate("Array.from(document.querySelectorAll('#feedback .fbitem')).map(s=>Math.round(s.getBoundingClientRect().height))"))

            out = ROOT / "figma-ref" / "e2e" / "portfolio-08-new.png"
            out.parent.mkdir(parents=True, exist_ok=True)
            pg.screenshot(path=str(out))
            print("screenshot:", out)
            b.close()
    finally:
        srv.shutdown()

    print("console errors:", errs[:5] or "NONE")
    print("failed requests:", failed[:5] or "NONE")


if __name__ == "__main__":
    main()
