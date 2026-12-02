#!/usr/bin/env python3
"""Screenshot the built app without a dev server.

The sandbox forbids binding local ports, so we let Playwright intercept every
request to http://127.0.0.1:5180/** and fulfil it from easeit-app/dist.
"""
import asyncio
import mimetypes
import os
import sys
from pathlib import Path

from playwright.async_api import async_playwright

DIST = Path("/Users/zml/aiwork/easeit/easeit-app/dist")
OUT = Path("/Users/zml/aiwork/easeit/figma-ref/app_shots")
BASE = "http://127.0.0.1:5180"

ROUTES = [
    ("home", "/"),
    ("setup", "/setup"),
    ("train", "/train"),
    ("report", "/report"),
    ("review", "/review"),
    ("practice", "/practice"),
    ("records", "/records"),
    ("assist", "/assist"),
]


async def main():
    OUT.mkdir(parents=True, exist_ok=True)
    errors = []
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        ctx = await browser.new_context(
            viewport={"width": 393, "height": 852},
            device_scale_factor=2,
        )
        page = await ctx.new_page()
        page.on("console", lambda m: errors.append(f"[{m.type}] {m.text}")
                if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(f"[pageerror] {e}"))

        async def handler(route):
            url = route.request.url
            path = url.split(BASE, 1)[-1]
            if path.startswith("/api/"):
                await route.fulfill(status=503, body="{}",
                                    headers={"content-type": "application/json"})
                return
            fs = DIST / path.lstrip("/")
            if path == "/" or not fs.exists() or fs.is_dir():
                fs = DIST / "index.html"
            ctype = mimetypes.guess_type(str(fs))[0] or "application/octet-stream"
            await route.fulfill(status=200, body=fs.read_bytes(),
                                headers={"content-type": ctype})

        await page.route("**/*", handler)

        for slug, route in ROUTES:
            await page.goto(f"{BASE}{route}", wait_until="load")
            await page.wait_for_timeout(600)
            path = OUT / f"{slug}.png"
            await page.screenshot(path=str(path))
            print(f"shot {slug:10s} {route:12s} -> {path}")

        await browser.close()

    if errors:
        print("\nCONSOLE ERRORS:")
        for e in dict.fromkeys(errors):
            print("  ", e)
    else:
        print("\nno console errors")


if __name__ == "__main__":
    asyncio.run(main())
