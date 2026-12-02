#!/usr/bin/env python3
"""Measure elements by exact text content (walks the DOM, picks the deepest match).

Usage: python3 measure_text.py <base_url> <route> label1 label2 ...
"""
import asyncio
import json
import sys

from playwright.async_api import async_playwright

BASE = sys.argv[1]
ROUTE = sys.argv[2]
LABELS = sys.argv[3:]

JS = """
(labels) => {
  const out = {};
  const norm = (s) => (s || '').replace(/\\s+/g, '');
  const all = Array.from(document.querySelectorAll('body *'));
  for (const label of labels) {
    const target = norm(label);
    let best = null;
    for (const el of all) {
      if (norm(el.textContent) !== target) continue;
      // prefer the deepest (fewest descendants) match
      if (!best || el.querySelectorAll('*').length < best.querySelectorAll('*').length) best = el;
    }
    if (!best) { out[label] = null; continue; }
    const r = best.getBoundingClientRect();
    const cs = getComputedStyle(best);
    out[label] = {
      x: +r.x.toFixed(1), y: +r.y.toFixed(1),
      w: +r.width.toFixed(1), h: +r.height.toFixed(1),
      cx: +(r.x + r.width / 2).toFixed(1), cy: +(r.y + r.height / 2).toFixed(1),
      fs: cs.fontSize, fw: cs.fontWeight, color: cs.color, bg: cs.backgroundColor,
      tag: best.tagName, cls: best.className.toString().slice(0, 90),
    };
  }
  return out;
}
"""


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(viewport={"width": 393, "height": 852},
                                  device_scale_factor=2, is_mobile=True, has_touch=True)
        page = await ctx.new_page()
        await page.goto(f"{BASE}{ROUTE}", wait_until="networkidle")
        await page.wait_for_timeout(1500)
        res = await page.evaluate(JS, LABELS)
        print(json.dumps(res, ensure_ascii=False, indent=1))
        await b.close()


asyncio.run(main())
