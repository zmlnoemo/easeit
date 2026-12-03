#!/usr/bin/env python3
"""Capture live /records at 393x852 (dsf=2) into figma-ref/e2e/fidelity/."""
import asyncio
import sys
from pathlib import Path

from playwright.async_api import async_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "https://121.4.18.225"
TAG = sys.argv[2] if len(sys.argv) > 2 else "live"
OUT = Path("/Users/zml/aiwork/easeit/figma-ref/e2e/fidelity")
OUT.mkdir(parents=True, exist_ok=True)


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel="chrome")
        ctx = await b.new_context(
            viewport={"width": 393, "height": 852},
            device_scale_factor=2,
            is_mobile=True,
            has_touch=True,
            ignore_https_errors=True,
        )
        page = await ctx.new_page()
        await page.goto(f"{BASE}/records", wait_until="networkidle")
        await page.wait_for_timeout(2500)
        await page.screenshot(path=str(OUT / f"records_{TAG}.png"))
        print("captured", OUT / f"records_{TAG}.png")
        await b.close()


asyncio.run(main())
