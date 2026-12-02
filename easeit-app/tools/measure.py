#!/usr/bin/env python3
"""Measure element positions on live pages vs Figma absolute specs."""
import asyncio
import sys

from playwright.async_api import async_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:5180"

FIGMA_HOME = {
    "greeting 你好，Myeong！": (31, 67, 24),
    "subtitle 你今天过得怎么样？": (33, 101, 16),
    "avatar": (296, 58, 65),
    "entry 实战辅助": (31, 158, 152),
    "entry 模拟训练": (190, 158, 172),
    "title 复盘解析": (32, 339, 20),
    "chip row": (32, 373, 100),
    "record row 1": (32, 465, 329),
    "record row 2": (32, 525, 329),
    "record row 3": (32, 585, 329),
    "title 相关介绍": (32, 663, 20),
    "intro card 1": (32, 689, 180),
    "intro card 2": (228, 689, 180),
}

PROBES_HOME = [
    ("greeting 你好，Myeong！", "p:has-text('你好，Myeong！')"),
    ("subtitle 你今天过得怎么样？", "p:has-text('你今天过得怎么样？')"),
    ("avatar", "button[aria-label='用户菜单']"),
    ("entry 实战辅助", "button[aria-label='实战辅助']"),
    ("entry 模拟训练", "button[aria-label='模拟训练']"),
    ("title 复盘解析", "h2:has-text('复盘解析')"),
    ("chip row", "button[aria-label^='选择对话对象']"),
    ("record row 1", "button:has-text('张美玲')"),
    ("record row 2", "button:has-text('张小丽')"),
    ("record row 3", "button:has-text('王大志')"),
    ("title 相关介绍", "h2:has-text('相关介绍')"),
    ("intro card 1", "div:has(> p:text-is('神经多样性指南'))"),
    ("intro card 2", "div:has(> p:text-is('孤独商在线测试'))"),
]

FIGMA_REPORT = {
    "title 评估报告": (201, 67, 24),
    "score card": (24, 108, 345),
    "radar": (33, 616, 822),
    "praise cloud": (0, 0, 0),
}
PROBES_REPORT = [
    ("title 评估报告", "h1:has-text('评估报告')"),
    ("radar svg", "div[role='img'] svg"),
    ("radar label 沟通", "div[role='img'] div:has(p:text-is('沟通'))"),
    ("radar label 主张", "div[role='img'] div:has(p:text-is('主张'))"),
    ("radar label 合作", "div[role='img'] div:has(p:text-is('合作'))"),
    ("radar label 共情", "div[role='img'] div:has(p:text-is('共情'))"),
    ("radar label 控制", "div[role='img'] div:has(p:text-is('控制'))"),
    ("praise tag 1", "span:has-text('表达清晰')"),
    ("praise cloud", "div:has(> span:text-is('表达清晰，内容积极'))"),
    ("dim row 1", "ul li:has-text('自我主张')"),
    ("advice", "section:has(h2:has-text('建议'))"),
]

FIGMA_RECORDS = {
    "title 成长记录": (24, 60, 0),
}
PROBES_RECORDS = [
    ("nav title", "h1"),
    ("radar", "div[role='img'] svg"),
    ("dim list li 1", "ul li:has-text('自我主张')"),
    ("record row 1", "li:has-text('张美玲')"),
]


async def measure(page, probes, figma, title):
    print(f"\n=== {title} ===")
    print(f"{'element':<26}{'actX':>6}{'actY':>6}{'actW':>6} | {'figX':>6}{'figY':>6}{'figW':>6} | {'dX':>6}{'dY':>6}")
    for name, sel in probes:
        try:
            el = page.locator(sel).first
            box = await el.bounding_box()
        except Exception:
            box = None
        if not box:
            print(f"{name:<26}  NOT FOUND")
            continue
        fx, fy, fw = figma.get(name, (None, None, None))
        ax, ay, aw = round(box["x"]), round(box["y"]), round(box["width"])
        dxf = f"{ax - fx:>+6}" if fx is not None else "     -"
        dyf = f"{ay - fy:>+6}" if fy is not None else "     -"
        print(f"{name:<26}{ax:>6}{ay:>6}{aw:>6} | {str(fx):>6}{str(fy):>6}{str(fw):>6} | {dxf}{dyf}")


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel="chrome")
        ctx = await b.new_context(viewport={"width": 393, "height": 852},
                                  device_scale_factor=2, is_mobile=True, has_touch=True)
        page = await ctx.new_page()

        await page.goto(f"{BASE}/", wait_until="networkidle")
        await page.wait_for_timeout(1200)
        await measure(page, PROBES_HOME, FIGMA_HOME, "HOME")

        await page.goto(f"{BASE}/report", wait_until="networkidle")
        await page.wait_for_timeout(1200)
        await measure(page, PROBES_REPORT, FIGMA_REPORT, "REPORT")

        await page.goto(f"{BASE}/records", wait_until="networkidle")
        await page.wait_for_timeout(1200)
        await measure(page, PROBES_RECORDS, FIGMA_RECORDS, "RECORDS")

        await b.close()


asyncio.run(main())
