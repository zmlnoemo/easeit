#!/usr/bin/env python3
"""Measure layout box geometry on a page to find overflow/overlap issues."""
import asyncio
import sys

from playwright.async_api import async_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://121.4.18.225"
ROUTE = sys.argv[2] if len(sys.argv) > 2 else "/train"

JS = """
() => {
  const out = [];
  const frame = document.querySelector('.phone-frame');
  out.push(['viewport', window.innerWidth, window.innerHeight]);
  if (frame) {
    const r = frame.getBoundingClientRect();
    out.push(['phone-frame', Math.round(r.top), Math.round(r.height),
              getComputedStyle(frame).display]);
  }
  document.querySelectorAll('.phone-frame > *').forEach((el, i) => {
    const r = el.getBoundingClientRect();
    const cls = (el.className || '').toString().slice(0, 46);
    out.push([`child${i}`, el.tagName, cls, Math.round(r.top),
              Math.round(r.bottom), Math.round(r.height)]);
  });
  return out;
}
"""


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(viewport={"width": 393, "height": 852})
        page = await ctx.new_page()
        await page.goto(f"{BASE}{ROUTE}", wait_until="networkidle")
        await page.wait_for_timeout(800)
        for row in await page.evaluate(JS):
            print("  ".join(str(x) for x in row))
        await b.close()


asyncio.run(main())
