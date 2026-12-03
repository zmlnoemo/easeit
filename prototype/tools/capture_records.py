#!/usr/bin/env python3
"""Capture the live /records page at 393x852@2x for fidelity diffing."""
import asyncio
import sys
from pathlib import Path

from playwright.async_api import async_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "https://121.4.18.225"
OUT = Path(sys.argv[2] if len(sys.argv) > 2 else "/Users/zml/aiwork/easeit/figma-ref/e2e/fidelity")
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
        await page.wait_for_timeout(1500)
        await page.screenshot(path=str(OUT / "live_records.png"))
        print("captured", OUT / "live_records.png")
        # dump geometry of key elements
        info = await page.evaluate(
            """() => {
      const sel = ['.status-bar', '.nav-bar', '.chip', '.phone-frame > * > *', 'section', 'svg', 'ul', 'li', 'h1','h2','nav'];
      const out = [];
      document.querySelectorAll('.phone-frame *').forEach(el => {
        const r = el.getBoundingClientRect();
        if (r.width < 2 || r.height < 2) return;
        const cls = (el.className && el.className.baseVal !== undefined ? el.className.baseVal : el.className || '').toString();
        out.push([el.tagName, cls.slice(0,60), Math.round(r.x), Math.round(r.y), Math.round(r.width), Math.round(r.height)]);
      });
      return out;
    }"""
        )
        for row in info:
            print(" | ".join(str(x) for x in row))
        await b.close()


asyncio.run(main())
