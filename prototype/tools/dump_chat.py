#!/usr/bin/env python3
"""Dump the chat area's DOM + text to see what actually rendered."""
import asyncio
import sys

from playwright.async_api import async_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://121.4.18.225"

JS = """
() => {
  const frames = document.querySelectorAll('.phone-frame > *');
  const chat = frames[1];
  const r = chat ? chat.getBoundingClientRect() : null;
  return {
    chatRect: r ? {top: Math.round(r.top), h: Math.round(r.height), w: Math.round(r.width)} : null,
    chatChildren: chat ? chat.children.length : -1,
    chatHTML: chat ? chat.innerHTML.slice(0, 1500) : '',
    chatText: chat ? chat.innerText.slice(0, 700) : '',
    bodyText: document.body.innerText.slice(0, 1400),
    bodyScrollH: document.body.scrollHeight,
  };
}
"""


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(viewport={"width": 393, "height": 852}, device_scale_factor=2)
        page = await ctx.new_page()
        msgs = []
        page.on("console", lambda m: msgs.append(f"[{m.type}] {m.text}"))
        page.on("pageerror", lambda e: msgs.append(f"[pageerror] {e}"))
        await page.goto(f"{BASE}/train", wait_until="networkidle")
        await page.wait_for_timeout(1000)
        d = await page.evaluate(JS)
        for k, v in d.items():
            print(f"--- {k}:")
            print(v)
            print()
        print("=== console ===")
        for m in msgs[:10]:
            print(" ", m)
        await page.screenshot(path="/Users/zml/aiwork/easeit/figma-ref/e2e/train_debug.png")
        await b.close()


asyncio.run(main())
