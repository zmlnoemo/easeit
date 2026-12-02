#!/usr/bin/env python3
"""Measure a fixed set of Playwright selectors on a route (JSON list of [label, sel])."""
import asyncio
import json
import sys

from playwright.async_api import async_playwright

BASE = sys.argv[1]
ROUTE = sys.argv[2]
SELECTORS = json.loads(sys.argv[3])


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(viewport={"width": 393, "height": 852},
                                  device_scale_factor=2, is_mobile=True, has_touch=True)
        page = await ctx.new_page()
        await page.goto(f"{BASE}{ROUTE}", wait_until="networkidle")
        await page.wait_for_timeout(1500)
        out = {}
        for label, sel in SELECTORS:
            items = []
            for i, el in enumerate(await page.locator(sel).all()):
                if i > 8:
                    break
                box = await el.bounding_box()
                if not box:
                    continue
                items.append({k: round(v, 1) for k, v in box.items()})
            out[label] = items
        print(json.dumps(out, ensure_ascii=False, indent=1))
        await b.close()


asyncio.run(main())
