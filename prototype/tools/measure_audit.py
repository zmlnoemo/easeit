#!/usr/bin/env python3
"""Measure live Easeit pages and compare against Figma absolute coordinates.

Usage: python3 measure_audit.py <base_url>
"""
import asyncio
import json
import sys

from playwright.async_api import async_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:5180"

ROWS = []


def add(page, label, figma, actual, unit="px"):
    try:
        d = round(actual - figma, 1)
    except Exception:
        d = None
    ROWS.append((page, label, figma, actual, d, unit))


async def measure(page, name, route, probes, wait=1400):
    await page.goto(f"{BASE}{route}", wait_until="networkidle")
    await page.wait_for_timeout(wait)
    for label, sel, figma in probes:
        actual = None
        try:
            el = page.locator(sel).first
            box = await el.bounding_box()
            if box:
                actual = round(box["y"] + box["height"] / 2, 1)  # center y
        except Exception as e:
            actual = None
        add(name, label, figma, actual)


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(viewport={"width": 393, "height": 852},
                                  device_scale_factor=2, is_mobile=True, has_touch=True)
        page = await ctx.new_page()

        # ---------------- HOME ----------------
        await measure(page, "HOME", "/", [
            ("greeting 你好Myeong (top67)", "p:has-text('你好，Myeong！')", 67),
            ("subtitle 你今天过得怎么样 (top101)", "p:has-text('你今天过得怎么样？')", 101),
            ("entry 实战辅助 (top158)", "button[aria-label='实战辅助']", 158),
            ("entry 模拟训练 (top158)", "button[aria-label='模拟训练']", 158),
            ("复盘解析 title (top339)", "h2:has-text('复盘解析')", 339),
            ("relation chip row (top373)", "button[aria-label^='选择对话对象']", 373),
            ("record row 1 (top465)", "button:has-text('张美玲')", 465),
            ("record row 2 (top525)", "button:has-text('张小丽')", 525),
            ("record row 3 (top585)", "button:has-text('王大志')", 585),
            ("相关介绍 title (top663)", "h2:has-text('相关介绍')", 663),
            ("intro card 1 (top689)", "div:has-text('神经多样性指南')", 689),
        ])

        # home geometry details
        home_details = await page.evaluate("""() => {
          const q = s => document.querySelector(s);
          const box = el => { if(!el) return null; const r = el.getBoundingClientRect();
            return {x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height)}; };
          const chip = q("button[aria-label^='选择对话对象']");
          const chips = [...document.querySelectorAll("button[aria-label^='选择对话对象']")].map(box);
          const rows = [...document.querySelectorAll("button")].filter(b=>/张美玲|张小丽|王大志/.test(b.textContent||"")).map(box);
          const intro = [...document.querySelectorAll("div")].filter(d=>/神经多样性指南/.test(d.textContent||"") && d.className.includes('rounded-[24px]')).map(box);
          const ec = [...document.querySelectorAll("button")].filter(b=>/实战辅助|模拟训练/.test(b.getAttribute('aria-label')||"")).map(box);
          return {chips, rows, intro, ec,
            scrollH: document.querySelector('.phone-frame')?.scrollHeight,
            clientH: document.querySelector('.phone-frame')?.clientHeight};
        }""")
        ROWS.append(("HOME", "--- detail chips", json.dumps(home_details["chips"], ensure_ascii=False), "", "", ""))
        ROWS.append(("HOME", "--- detail rows", json.dumps(home_details["rows"], ensure_ascii=False), "", "", ""))
        ROWS.append(("HOME", "--- detail intro", json.dumps(home_details["intro"], ensure_ascii=False), "", "", ""))
        ROWS.append(("HOME", "--- detail entrycards", json.dumps(home_details["ec"], ensure_ascii=False), "", "", ""))
        ROWS.append(("HOME", "--- scrollH/clientH", str(home_details["scrollH"]), str(home_details["clientH"]), "", ""))

        # ---------------- REPORT ----------------
        await measure(page, "REPORT", "/report", [
            ("title 评估报告 (top67)", "h1:has-text('评估报告')", 67),
            ("summary card (top108)", "p:has-text('对话中，美玲炫耀')", 108),
        ])
        rep = await page.evaluate("""() => {
          const box = el => { if(!el) return null; const r = el.getBoundingClientRect();
            return {x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height)}; };
          const svg = document.querySelector('svg[role="img"], div[role="img"] svg');
          const chart = document.querySelector('[role="img"]');
          const tags = [...document.querySelectorAll('span')].filter(s=>/表达清晰|对话初始|文字对话|没有明确请求/.test(s.textContent||"")).map(box);
          const badge = [...document.querySelectorAll('div')].filter(d=>/^\\d+\\.\\d$/.test((d.textContent||"").trim())).map(box);
          return {chart: box(chart), tags: tags.slice(0,4), badge: badge.slice(0,4),
            labelTexts: [...document.querySelectorAll('p')].filter(p=>/^(主张|沟通|控制|合作|共情)$/.test(p.textContent||"")).map(box)};
        }""")
        ROWS.append(("REPORT", "--- radar box", json.dumps(rep["chart"], ensure_ascii=False), "", "", ""))
        ROWS.append(("REPORT", "--- praise tags", json.dumps(rep["tags"], ensure_ascii=False), "", "", ""))
        ROWS.append(("REPORT", "--- badge", json.dumps(rep["badge"], ensure_ascii=False), "", "", ""))
        ROWS.append(("REPORT", "--- dim labels", json.dumps(rep["labelTexts"], ensure_ascii=False), "", "", ""))

        # ---------------- RECORDS ----------------
        await measure(page, "RECORDS", "/records", [
            ("nav 成长记录", "h1:has-text('成长记录')", 96),
        ])
        rec = await page.evaluate("""() => {
          const box = el => { if(!el) return null; const r = el.getBoundingClientRect();
            return {x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height)}; };
          const chart = document.querySelector('[role="img"]');
          const pill = [...document.querySelectorAll('span')].filter(s=>/^(72|81|65|88)$/.test((s.textContent||"").trim())).map(box);
          const nums = [...document.querySelectorAll('span')].filter(s=>/^[1-5]$/.test((s.textContent||"").trim())).map(box);
          return {chart: box(chart), pill, nums};
        }""")
        ROWS.append(("RECORDS", "--- radar box", json.dumps(rec["chart"], ensure_ascii=False), "", "", ""))
        ROWS.append(("RECORDS", "--- score pills", json.dumps(rec["pill"], ensure_ascii=False), "", "", ""))
        ROWS.append(("RECORDS", "--- dim numbers", json.dumps(rec["nums"], ensure_ascii=False), "", "", ""))

        # ---------------- TRAIN / ASSIST / REVIEW / PRACTICE ----------------
        for nm, route, probes in [
            ("TRAIN", "/train", [
                ("header 场景标题", "h1", 139),
                ("first bubble", "div.max-w-\\[85\\%\\]", 292),
            ]),
            ("ASSIST", "/assist", [
                ("nav", "h1", 96),
                ("dialog card", "section", 210),
            ]),
            ("REVIEW", "/review", [
                ("nav", "h1", 96),
            ]),
            ("PRACTICE", "/practice", [
                ("nav", "h1", 96),
            ]),
        ]:
            await measure(page, nm, route, probes)
            d = await page.evaluate("""() => {
              const box = el => { if(!el) return null; const r = el.getBoundingClientRect();
                return {x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height)}; };
              const f = document.querySelector('.phone-frame');
              return {scrollH: f?.scrollHeight, clientH: f?.clientHeight,
                h1: box(document.querySelector('h1')),
                kids: [...(f?.firstElementChild?.children||[])].map(box)};
            }""")
            ROWS.append((nm, "--- layout", json.dumps(d, ensure_ascii=False), "", "", ""))

        await b.close()

    hdr = f"{'PAGE':<8}{'ELEMENT':<34}{'FIGMA':>8}{'ACTUAL':>9}{'DIFF':>8}"
    print(hdr)
    print("-" * len(hdr))
    for page, label, figma, actual, diff, unit in ROWS:
        if diff == "" and isinstance(actual, str):
            print(f"{page:<8}{label:<34}{figma:>8}{actual:>9}")
        else:
            print(f"{page:<8}{label:<34}{str(figma):>8}{str(actual):>9}{str(diff):>8}")


asyncio.run(main())
