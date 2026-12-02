#!/usr/bin/env python3
"""Measure live (or local) home + report pages against Figma absolute specs."""
import asyncio
import sys

from playwright.async_api import async_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "https://121.4.18.225"

FIGMA_HOME = {
    "greeting": (31, 67, None, 24),
    "subtitle": (33, 101, None, 16),
    "avatar": (296, 58, 65, None),
    "entry assist": (31, 158, 152, None),
    "entry train": (190, 158, 172, None),
    "title 复盘解析": (32, 339, None, 20),
    "chip row": (32, 373, None, None),
    "record row 1": (32, 465, 329, None),
    "record row 2": (32, 525, 329, None),
    "record row 3": (32, 585, 329, None),
    "title 相关介绍": (32, 663, None, 20),
    "intro card 1": (32, 689, 180, None),
    "intro card 2": (228, 689, 180, None),
    "intro card 3": (424, 689, 180, None),
}

FIGMA_REPORT = {
    "title": (201, 67, None, 24),
    "back chevron": (24, 57, 12, None),
    "score card": (24, 108, 345, None),
    "score 7.8": (78, 144, None, 48),
    "/10": (121, 159, None, 24),
    "summary": (149, 132, 206, 12),
    "radar container": (191, 1027, 822, None),
    "label 沟通": (198, 729, None, 16),
    "praise cloud": (0, 321, 622, None),
    "badge ellipse": (None, None, 144, None),
}


async def dump(page, probes, figma, title):
    print(f"\n=== {title} ===")
    print(f"{'element':<22}{'actX':>6}{'actY':>6}{'actW':>6}{'actH':>6} | "
          f"{'figX':>6}{'figY':>6}{'figW':>6}{'figH':>6} | {'dX':>6}{'dY':>6}{'dW':>6}")
    for name, sel in probes:
        try:
            el = page.locator(sel).first
            box = await el.bounding_box()
        except Exception:
            box = None
        if not box:
            print(f"{name:<22}  NOT FOUND")
            continue
        fx, fy, fw, fh = figma.get(name, (None, None, None, None))
        ax, ay = round(box["x"]), round(box["y"])
        aw, ah = round(box["width"]), round(box["height"])
        def d(a, f):
            return f"{a - f:>+6}" if f is not None else "     -"
        print(f"{name:<22}{ax:>6}{ay:>6}{aw:>6}{ah:>6} | "
              f"{str(fx):>6}{str(fy):>6}{str(fw):>6}{str(fh):>6} | "
              f"{d(ax, fx)}{d(ay, fy)}{d(aw, fw)}")


PROBES_HOME = [
    ("greeting", "p:text-is('你好，Myeong！')"),
    ("subtitle", "p:text-is('你今天过得怎么样？')"),
    ("avatar", "button[aria-label='用户菜单']"),
    ("entry assist", "button[aria-label='实战辅助']"),
    ("entry train", "button[aria-label='模拟训练']"),
    ("title 复盘解析", "h2:has-text('复盘解析')"),
    ("chip row", "div:has(> button[aria-label^='选择对话对象'])"),
    ("record row 1", "button:has-text('张美玲')"),
    ("record row 2", "button:has-text('张小丽')"),
    ("record row 3", "button:has-text('王大志')"),
    ("title 相关介绍", "h2:has-text('相关介绍')"),
    ("intro card 1", "div:has(> p:text-is('神经多样性指南'))"),
    ("intro card 2", "div:has(> p:text-is('孤独商在线测试'))"),
    ("intro card 3", "div:has(> p:text-is('康复社区'))"),
    ("bottom button", "button:has-text('查看全部社交记录')"),
]

PROBES_REPORT = [
    ("title", "h1:has-text('评估报告')"),
    ("radar container", "div[role='img']"),
    ("label 沟通", "div[role='img'] div:has(p:text-is('沟通'))"),
    ("label 主张", "div[role='img'] div:has(p:text-is('主张'))"),
    ("label 合作", "div[role='img'] div:has(p:text-is('合作'))"),
    ("label 共情", "div[role='img'] div:has(p:text-is('共情'))"),
    ("label 控制", "div[role='img'] div:has(p:text-is('控制'))"),
    ("praise cloud", "div:has(> span:text-is('表达清晰，内容积极'))"),
    ("dim row 1", "ul li:has-text('自我主张')"),
    ("advice", "section:has(h2:has-text('建议'))"),
    ("badge ellipse", "div.bg-accent.rounded-\\[50\\%\\]"),
]


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel="chrome")
        ctx = await b.new_context(viewport={"width": 393, "height": 852},
                                  device_scale_factor=2, is_mobile=True, has_touch=True,
                                  ignore_https_errors=True)
        page = await ctx.new_page()

        await page.goto(f"{BASE}/", wait_until="networkidle")
        await page.wait_for_timeout(1500)
        await dump(page, PROBES_HOME, FIGMA_HOME, "HOME")

        chips = await page.locator("button[aria-label^='选择对话对象']").all()
        print(f"\nchip count = {len(chips)}")
        for i, c in enumerate(chips):
            b_ = await c.bounding_box()
            print(f"  chip{i + 1} x={round(b_['x'])} w={round(b_['width'])} y={round(b_['y'])}")

        await page.goto(f"{BASE}/report", wait_until="networkidle")
        await page.wait_for_timeout(1500)
        await dump(page, PROBES_REPORT, FIGMA_REPORT, "REPORT")

        tags = await page.locator("span.rounded-\\[4px\\].bg-\\[\\#F0E487\\]").all()
        print(f"\npraise tag count = {len(tags)}")
        for i, t in enumerate(tags[:6]):
            b_ = await t.bounding_box()
            print(f"  tag{i + 1} x={round(b_['x'])} y={round(b_['y'])} "
                  f"w={round(b_['width'])} h={round(b_['height'])}")

        await b.close()


asyncio.run(main())
