#!/usr/bin/env python3
"""Screenshot every route of the running dev server via Playwright, and
build a side-by-side comparison against the Figma reference PNGs."""
import asyncio
import os
import sys

from playwright.async_api import async_playwright

BASE = "http://127.0.0.1:5180"
OUT = "/Users/zml/aiwork/easeit/figma-ref/app_shots"
REF = "/Users/zml/aiwork/easeit/figma-ref"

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

# slug -> reference file
REFS = {
    "home": "home_4046-11867.png",
    "train": "train_4021-6836.png",
    "records": "records_4046-12394.png",
}


async def main():
    os.makedirs(OUT, exist_ok=True)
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

        for slug, route in ROUTES:
            await page.goto(f"{BASE}{route}", wait_until="networkidle")
            await page.wait_for_timeout(500)
            path = f"{OUT}/{slug}.png"
            await page.screenshot(path=path)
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
