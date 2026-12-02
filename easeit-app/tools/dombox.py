#!/usr/bin/env python3
"""Dump DOM boxes for a route, to diagnose layout vs Figma absolute spec."""
import asyncio
import sys

from playwright.async_api import async_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:5180"
ROUTE = sys.argv[2] if len(sys.argv) > 2 else "/"
FOCUS = sys.argv[3] if len(sys.argv) > 3 else ""

JS = """
(sel) => {
  const out = [];
  document.querySelectorAll(sel || '*').forEach((el) => {
    const r = el.getBoundingClientRect();
    if (r.width < 1 && r.height < 1) return;
    const t = (el.textContent || '').trim().slice(0, 24);
    out.push({
      tag: el.tagName.toLowerCase(),
      cls: (el.className && el.className.baseVal !== undefined ? el.className.baseVal : String(el.className || '')).slice(0, 90),
      text: t,
      x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height),
    });
  });
  return out;
}
"""


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel="chrome")
        ctx = await b.new_context(viewport={"width": 393, "height": 852},
                                  device_scale_factor=2, is_mobile=True, has_touch=True)
        page = await ctx.new_page()
        await page.goto(f"{BASE}{ROUTE}", wait_until="networkidle")
        await page.wait_for_timeout(1500)
        rows = await page.evaluate(JS, FOCUS)
        for r in rows:
            print(f"{r['tag']:<8}{r['x']:>5}{r['y']:>5}{r['w']:>5}{r['h']:>5}  {r['cls'][:70]:<72}| {r['text'][:24]}")
        await b.close()


asyncio.run(main())
