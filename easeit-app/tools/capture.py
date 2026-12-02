#!/usr/bin/env python3
"""Capture live screens (chrome channel) for visual diff against Figma refs."""
import asyncio, sys
from pathlib import Path
from playwright.async_api import async_playwright

BASE = sys.argv[1]
OUT = Path(sys.argv[2] if len(sys.argv) > 2 else "/Users/zml/aiwork/easeit/figma-ref/e2e/live")
ROUTES = sys.argv[3].split(",") if len(sys.argv) > 3 else ["", "setup", "train", "report", "review", "practice", "records", "assist"]
OUT.mkdir(parents=True, exist_ok=True)

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel="chrome")
        ctx = await b.new_context(viewport={"width":393,"height":852}, device_scale_factor=2, is_mobile=True, has_touch=True)
        page = await ctx.new_page()
        for r in ROUTES:
            name = r or "home"
            await page.goto(f"{BASE}/{r}", wait_until="networkidle")
            await page.wait_for_timeout(1500)
            await page.screenshot(path=str(OUT / f"{name}.png"))
            print("captured", name)
        await b.close()

asyncio.run(main())
