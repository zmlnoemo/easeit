#!/usr/bin/env python3
"""Measure key element positions on live pages and compare to Figma spec."""
import asyncio
import sys

from playwright.async_api import async_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://121.4.18.225"

# Figma 参考坐标（来自 ctx_cached_home.txt）
FIGMA_HOME = {
    "greeting": 67,       # 你好，Myeong！
    "subtitle": 101,      # 你今天过得怎么样？
    "review_title": 339,  # 复盘解析
    "intro_title": 663,   # 相关介绍
}


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(viewport={"width": 393, "height": 852},
                                  device_scale_factor=2, is_mobile=True, has_touch=True)
        page = await ctx.new_page()
        await page.goto(f"{BASE}/", wait_until="networkidle")
        await page.wait_for_timeout(1200)

        probes = {
            "greeting": "text=你好，Myeong！",
            "subtitle": "text=你今天过得怎么样？",
            "review_title": "text=复盘解析",
            "intro_title": "text=相关介绍",
        }
        print("=== HOME 纵向位置对比（视口 852）===")
        print(f"{'element':<16}{'actual':>8}{'figma':>8}{'diff':>8}")
        for key, sel in probes.items():
            try:
                el = page.locator(sel).first
                box = await el.bounding_box()
                actual = round(box["y"]) if box else -1
            except Exception:
                actual = -1
            want = FIGMA_HOME[key]
            print(f"{key:<16}{actual:>8}{want:>8}{actual - want:>+8}")

        h = await page.evaluate(
            "document.querySelector('.phone-frame')?.scrollHeight ?? document.body.scrollHeight"
        )
        print(f"\ncontent height: {h}px (figma viewport 852px)")

        for name, sel in [
            ("entry card", "button[aria-label='实战辅助']"),
            ("relation chip", "button[aria-label^='选择对话对象']"),
            ("record row", "button:has-text('张美玲')"),
            ("intro card", "div:has-text('神经多样性指南')"),
        ]:
            try:
                el = page.locator(sel).first
                box = await el.bounding_box()
                y = round(box["y"]) if box else -1
            except Exception:
                y = -1
            print(f"  {name:<16} top={y}")

        await b.close()


asyncio.run(main())
