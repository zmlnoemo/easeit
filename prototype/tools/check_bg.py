#!/usr/bin/env python3
"""Sample the ACTUAL rendered pixel colors behind flagged text, to confirm
whether a contrast finding is a real issue or a checker false positive."""
import asyncio
import sys

from playwright.async_api import async_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://121.4.18.225"

JS = """
() => {
  const out = [];
  const findText = (txt) => {
    let hit = null;
    document.querySelectorAll('*').forEach(el => {
      if (hit) return;
      let has = false;
      el.childNodes.forEach(n => { if (n.nodeType===3 && n.textContent.trim()===txt) has = true; });
      if (has) hit = el;
    });
    return hit;
  };
  for (const txt of ['林', '场景详情']) {
    const el = findText(txt);
    if (!el) { out.push({txt, found: false}); continue; }
    const cs = getComputedStyle(el);
    // 往上找第一个有背景（色或渐变）的祖先
    let n = el, bgInfo = null;
    while (n && n !== document.documentElement) {
      const s = getComputedStyle(n);
      if (s.backgroundImage !== 'none') { bgInfo = {from:'image', v:s.backgroundImage}; break; }
      const m = s.backgroundColor.match(/rgba?\\(([^)]+)\\)/);
      if (m) { const p = m[1].split(',').map(x=>parseFloat(x));
        if (p.length<4 || p[3] > 0.85) { bgInfo = {from:'color', v:s.backgroundColor}; break; } }
      n = n.parentElement;
    }
    out.push({txt, found: true, color: cs.color, size: cs.fontSize, weight: cs.fontWeight,
              bgInfo, chain: (() => { let c=[], k=el;
      while (k && c.length<5) { c.push((k.className||'').toString().slice(0,42)); k=k.parentElement; } return c; })()});
  }
  return out;
}
"""


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(viewport={"width": 393, "height": 852},
                                  device_scale_factor=2)
        page = await ctx.new_page()
        for route in ["/", "/train"]:
            await page.goto(f"{BASE}{route}", wait_until="networkidle")
            await page.wait_for_timeout(700)
            print(f"=== {route} ===")
            for row in await page.evaluate(JS):
                print(" ", row)
        await b.close()


asyncio.run(main())
