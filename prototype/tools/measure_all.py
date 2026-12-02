#!/usr/bin/env python3
"""Measure key element geometry on all live pages (Playwright bounding boxes).

Usage: python3 measure_all.py <base_url> [route ...]
Prints JSON: {route: [{label, x, y, w, h}]}
"""
import asyncio
import json
import sys

from playwright.async_api import async_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:5180"

# route -> list of (label, selector)
PROBES = {
    "/": [
        ("greeting", "text=你好，Myeong！"),
        ("subtitle", "text=你今天过得怎么样？"),
        ("avatar", "button[aria-label='用户菜单']"),
        ("entry_assist", "button[aria-label='实战辅助']"),
        ("entry_train", "button[aria-label='模拟训练']"),
        ("review_title", "text=复盘解析"),
        ("chip_0", "button[aria-label^='选择对话对象']"),
        ("row_0", "button:has-text('张美玲')"),
        ("row_1", "button:has-text('张小丽')"),
        ("row_2", "button:has-text('王大志')"),
        ("intro_title", "text=相关介绍"),
        ("intro_card_0", "div:has-text('神经多样性指南')"),
    ],
    "/report": [
        ("title", "h1:has-text('评估报告')"),
        ("summary", "p:has-text('对话中')"),
        ("radar", "div[role='img']"),
        ("badge", "text=/10"),
        ("praise_cloud", "div:has-text('表达清晰')"),
        ("dim_list", "ul li:has-text('自我主张')"),
        ("advice", "h2:has-text('建议')"),
    ],
    "/records": [
        ("nav", "text=成长记录"),
        ("radar", "div[role='img']"),
        ("dim_0", "li:has-text('自我主张')"),
        ("score_pill", "span:has-text('72')"),
    ],
    "/train": [
        ("title", "text=训练"),
    ],
    "/assist": [
        ("title", "text=实战辅助"),
    ],
    "/review": [
        ("title", "text=复盘"),
    ],
    "/practice": [
        ("title", "text=练习"),
    ],
    "/setup": [
        ("title", "text="),
    ],
}


async def main():
    routes = sys.argv[2:] or list(PROBES.keys())
    out = {}
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(viewport={"width": 393, "height": 852},
                                  device_scale_factor=2, is_mobile=True, has_touch=True)
        page = await ctx.new_page()
        for route in routes:
            await page.goto(f"{BASE}{route}", wait_until="networkidle")
            await page.wait_for_timeout(1500)
            items = []
            for label, sel in PROBES.get(route, []):
                try:
                    el = page.locator(sel).first
                    if (await el.count()) == 0:
                        items.append({"label": label, "missing": True})
                        continue
                    box = await el.bounding_box()
                    if not box:
                        items.append({"label": label, "missing": True})
                        continue
                    items.append({
                        "label": label,
                        "x": round(box["x"], 1),
                        "y": round(box["y"], 1),
                        "w": round(box["width"], 1),
                        "h": round(box["height"], 1),
                    })
                except Exception as e:
                    items.append({"label": label, "error": str(e)[:80]})
            out[route] = items
        await b.close()
    print(json.dumps(out, ensure_ascii=False, indent=1))


asyncio.run(main())
