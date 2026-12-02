#!/usr/bin/env python3
"""Detailed geometry dump for Easeit pages (absolute boxes of key nodes)."""
import asyncio
import json
import sys

from playwright.async_api import async_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:5180"


async def dump(page, name, route, js):
    await page.goto(f"{BASE}{route}", wait_until="networkidle")
    await page.wait_for_timeout(1200)
    data = await page.evaluate(js)
    print(f"\n===== {name} ({route}) =====")
    print(json.dumps(data, ensure_ascii=False, indent=1))


HOME_JS = """() => {
  const box = el => { if(!el) return null; const r = el.getBoundingClientRect();
    return {x:+r.x.toFixed(1), y:+r.y.toFixed(1), w:+r.width.toFixed(1), h:+r.height.toFixed(1)}; };
  const txt = (sel, re) => [...document.querySelectorAll(sel)].filter(e=>re.test(e.textContent||""));
  const q = s => document.querySelector(s);
  const p1 = txt('p', /你好，Myeong/)[0];
  const p2 = txt('p', /你今天过得怎么样/)[0];
  const h2a = txt('h2', /复盘解析/)[0];
  const h2b = txt('h2', /相关介绍/)[0];
  const chip = txt('button', /选择对话对象/)[0];
  const row = txt('button', /张美玲/)[0];
  const intro = [...document.querySelectorAll('div')].filter(d=>d.className.includes('rounded-[24px]') && /神经多样性/.test(d.textContent||""))[0];
  const av = q('button[aria-label="用户菜单"]');
  const avInner = av ? av.querySelector('span') : null;
  const ec = txt('button', /实战辅助|模拟训练/);
  const cs = getComputedStyle(h2a);
  return {
    statusBar: box(q('.status-bar')),
    greeting: box(p1), greetingFont: p1? getComputedStyle(p1).fontSize+'/'+getComputedStyle(p1).fontWeight+'/'+getComputedStyle(p1).lineHeight:null,
    subtitle: box(p2), subtitleFont: p2? getComputedStyle(p2).fontSize+'/'+getComputedStyle(p2).lineHeight:null,
    avatarBtn: box(av), avatarCircle: box(avInner),
    entryCards: ec.map(box),
    reviewTitle: box(h2a), reviewTitleFont: cs.fontSize+'/'+cs.lineHeight+'/'+cs.fontWeight,
    chip: box(chip),
    row: box(row),
    introTitle: box(h2b),
    introCard: box(intro),
    scrollH: q('.phone-frame').scrollHeight,
  };
}"""

REPORT_JS = """() => {
  const box = el => { if(!el) return null; const r = el.getBoundingClientRect();
    return {x:+r.x.toFixed(1), y:+r.y.toFixed(1), w:+r.width.toFixed(1), h:+r.height.toFixed(1)}; };
  const txt = (sel, re) => [...document.querySelectorAll(sel)].filter(e=>re.test(e.textContent||""));
  const h1 = document.querySelector('h1');
  const tags = txt('span', /表达清晰|对话初始|文字对话|没有明确|有倾听|表现出/);
  const cloud = tags[0] ? tags[0].parentElement : null;
  const chart = document.querySelector('[role="img"]');
  const labels = txt('p', /^(主张|沟通|控制|合作|共情)$/);
  const score = txt('span', /^\\d+\\.\\d$/);
  const badgeBg = [...document.querySelectorAll('div')].filter(d=>{const s=getComputedStyle(d); return s.borderRadius==='50%' && s.backgroundColor.includes('240, 228, 135');});
  return {
    h1: box(h1), h1Font: getComputedStyle(h1).fontSize+'/'+getComputedStyle(h1).lineHeight,
    summaryP: box(txt('p',/对话中，美玲炫耀/)[0]),
    chart: box(chart),
    radarLabels: labels.map(box),
    badgeBg: badgeBg.map(box),
    scoreSpan: score.map(box),
    cloud: box(cloud),
    tag0: box(tags[0]), tagCount: tags.length,
    tagStyle: tags[0] ? (()=>{const s=getComputedStyle(tags[0]); return {bg:s.backgroundColor, color:s.color, fs:s.fontSize, pad:s.padding, radius:s.borderRadius};})():null,
    cloudStyle: cloud ? (()=>{const s=getComputedStyle(cloud); return {gap:s.gap, colGap:s.columnGap, rowGap:s.rowGap, opacity:s.opacity, w:s.width};})():null,
  };
}"""

RECORDS_JS = """() => {
  const box = el => { if(!el) return null; const r = el.getBoundingClientRect();
    return {x:+r.x.toFixed(1), y:+r.y.toFixed(1), w:+r.width.toFixed(1), h:+r.height.toFixed(1)}; };
  const txt = (sel, re) => [...document.querySelectorAll(sel)].filter(e=>re.test(e.textContent||""));
  const chart = document.querySelector('[role="img"]');
  const card = chart ? chart.closest('section') : null;
  const pills = txt('span', /^(72|81|65|88)$/);
  const rowBtns = txt('button', /张美玲|张小丽|王大志|领导/);
  const nums = txt('span', /^[1-5]$/);
  return {
    nav: box(document.querySelector('h1')),
    navFont: (()=>{const h=document.querySelector('h1'); return getComputedStyle(h).fontSize+'/'+getComputedStyle(h).lineHeight;})(),
    card: box(card), chart: box(chart),
    dimNumbers: nums.map(box),
    dimNames: txt('span', /自我主张|沟通表达|自我控制|合作|共情/).map(box),
    rowBtns: rowBtns.map(box),
    pills: pills.map(box),
    pillStyle: pills[0] ? (()=>{const s=getComputedStyle(pills[0]); return {bg:s.backgroundColor, radius:s.borderRadius, fs:s.fontSize};})():null,
  };
}"""

ASSIST_JS = """() => {
  const box = el => { if(!el) return null; const r = el.getBoundingClientRect();
    return {x:+r.x.toFixed(1), y:+r.y.toFixed(1), w:+r.width.toFixed(1), h:+r.height.toFixed(1)}; };
  const sec = document.querySelectorAll('section');
  return {
    nav: box(document.querySelector('h1')),
    sections: [...sec].map(box),
    mic: box(document.querySelector('button[aria-label*="请求辅助"]')),
    frame: box(document.querySelector('.phone-frame')),
    frameBg: getComputedStyle(document.querySelector('.phone-frame')).backgroundColor,
  };
}"""

TRAIN_JS = """() => {
  const box = el => { if(!el) return null; const r = el.getBoundingClientRect();
    return {x:+r.x.toFixed(1), y:+r.y.toFixed(1), w:+r.width.toFixed(1), h:+r.height.toFixed(1)}; };
  const bubbles = [...document.querySelectorAll('div.max-w-\\[85\\%\\]')];
  return {
    header: box(document.querySelector('header')),
    h1: box(document.querySelector('h1')),
    bubbles: bubbles.map(box),
    headerBg: getComputedStyle(document.querySelector('header')).backgroundColor,
    peerBubbleBg: bubbles[0]? getComputedStyle(bubbles[0]).backgroundColor : null,
    meBubbleBg: bubbles[1]? getComputedStyle(bubbles[1]).backgroundColor : null,
  };
}"""


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(viewport={"width": 393, "height": 852},
                                  device_scale_factor=2, is_mobile=True, has_touch=True)
        page = await ctx.new_page()
        await dump(page, "HOME", "/", HOME_JS)
        await dump(page, "REPORT", "/report", REPORT_JS)
        await dump(page, "RECORDS", "/records", RECORDS_JS)
        await dump(page, "ASSIST", "/assist", ASSIST_JS)
        await dump(page, "TRAIN", "/train", TRAIN_JS)
        await b.close()


asyncio.run(main())
