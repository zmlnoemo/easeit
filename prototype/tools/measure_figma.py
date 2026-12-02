#!/usr/bin/env python3
"""量化比对线上实现 vs Figma ctx_cached 规格。

从 ctx_cached_home.txt / ctx_cached_report.txt 里抽出关键元素的绝对坐标，
再用 Playwright 量线上真实 bounding box，输出「Figma 值 vs 实际值 vs 差值」。
"""
import json
import re
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "https://121.4.18.225"
FIGMA = Path("/Users/zml/aiwork/easeit/figma-ref")

# ---------- 1. 解析 ctx_cached 里的绝对坐标 ----------
# 形如: absolute ... left-[32px] top-[373px] ... w-[329px] h-[48px]
COORD_RE = re.compile(
    r'left-\[(-?[\d.]+)px\]\s+top-\[(-?[\d.]+)px\].*?w-\[([\d.]+)px\]\s+h-\[([\d.]+)px\]'
)
# 形如: top-[373px] ... w-[329px] h-[48px] (无 left)
TOP_RE = re.compile(r'top-\[(-?[\d.]+)px\].*?w-\[([\d.]+)px\]\s+h-\[([\d.]+)px\]')


def parse_ctx(path):
    """抽出所有带 top 的绝对定位盒子。"""
    out = []
    text = path.read_text(encoding="utf-8")
    for m in re.finditer(r'id="node-([\d_]+)"', text):
        pass
    # 逐个 div 块解析
    for block in re.split(r'(?=<div )', text):
        m = re.search(r'id="node-([\d_]+)"', block)
        if not m:
            continue
        node = m.group(1)
        cm = COORD_RE.search(block)
        if cm:
            left, top, w, h = (float(x) for x in cm.groups())
            out.append({"node": node, "left": left, "top": top, "w": w, "h": h})
            continue
        tm = TOP_RE.search(block)
        if tm:
            top, w, h = (float(x) for x in tm.groups())
            out.append({"node": node, "left": None, "top": top, "w": w, "h": h})
    return out


# ---------- 2. 在线元素测量 ----------
def measure():
    res = {}

    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--use-fake-ui-for-media-stream"])
        ctx = browser.new_context(
            viewport={"width": 393, "height": 852},
            device_scale_factor=2,
            is_mobile=True,
            has_touch=True,
            ignore_https_errors=True,
        )
        page = ctx.new_page()

        def box(sel, key, idx=0):
            try:
                el = page.locator(sel)
                if el.count() == 0:
                    res[key] = None
                    return
                b = el.nth(idx).bounding_box()
                res[key] = b
            except Exception as e:
                res[key] = {"error": str(e)[:120]}

        # ---------- 首页 ----------
        page.goto(f"{BASE}/", wait_until="networkidle")
        page.wait_for_timeout(1200)

        res["_home_h1"] = page.evaluate(
            """() => {
            const els = [...document.querySelectorAll('h1,h2,p,span,div')]
              .filter(e => /你好，Myeong|你今天过得怎么样/.test(e.textContent||'') && e.children.length===0);
            return els.map(e => { const b = e.getBoundingClientRect();
              const s = getComputedStyle(e);
              return {text: e.textContent.trim(), top: b.top, left: b.left,
                      fontSize: s.fontSize, fontWeight: s.fontWeight, lineHeight: s.lineHeight}; });
          }"""
        )
        box("button[aria-label='实战辅助']", "entry_assist")
        box("button[aria-label='模拟训练']", "entry_train")
        box("button[aria-label^='选择对话对象']", "chip", 0)
        box("button[aria-label^='选择对话对象']", "chip_last", 4)
        box("button[aria-label^='选择对话对象']", "chip2", 1)
        res["_chips_all"] = page.evaluate(
            """() => [...document.querySelectorAll("button[aria-label^='选择对话对象']")]
              .map(e => { const b = e.getBoundingClientRect();
                return {label: e.getAttribute('aria-label'), left: +b.left.toFixed(1),
                        top: +b.top.toFixed(1), w: +b.width.toFixed(1), h: +b.height.toFixed(1)}; })"""
        )
        # 三个区块标题
        res["_sections"] = page.evaluate(
            """() => {
            const out = {};
            for (const t of ['复盘解析','相关介绍']) {
              const el = [...document.querySelectorAll('h2,h3')].find(e => e.textContent.trim() === t);
              if (el) { const b = el.getBoundingClientRect();
                const s = getComputedStyle(el);
                out[t] = {top: +b.top.toFixed(1), left: +b.left.toFixed(1),
                          fontSize: s.fontSize, fontWeight: s.fontWeight}; }
            }
            return out; }"""
        )
        # 记录行 / 介绍卡
        res["_record_rows"] = page.evaluate(
            """() => [...document.querySelectorAll("button[aria-label*='处理炫耀'],button[aria-label*='婚礼宴席'],button[aria-label*='社团破冰']")]
              .map(e => { const b = e.getBoundingClientRect();
                return {label: e.getAttribute('aria-label'), top: +b.top.toFixed(1),
                        left: +b.left.toFixed(1), w: +b.width.toFixed(1), h: +b.height.toFixed(1)}; })"""
        )
        res["_intro_cards"] = page.evaluate(
            """() => {
            const out = [];
            for (const t of ['神经多样性指南','孤独商在线测试','康复社区']) {
              const el = [...document.querySelectorAll('*')].find(e =>
                e.textContent.trim().startsWith(t) && e.children.length <= 2);
              if (el) { const b = el.getBoundingClientRect();
                out.push({t, top:+b.top.toFixed(1), left:+b.left.toFixed(1),
                          w:+b.width.toFixed(1), h:+b.height.toFixed(1)}); }
            }
            return out; }"""
        )

        # ---------- 报告页 ----------
        page.goto(f"{BASE}/report", wait_until="networkidle")
        page.wait_for_timeout(1500)
        res["_report"] = page.evaluate(
            """() => {
            const out = {};
            const svg = document.querySelector('svg');
            if (svg) { const b = svg.getBoundingClientRect();
              out.svg = {top:+b.top.toFixed(1), left:+b.left.toFixed(1),
                          w:+b.width.toFixed(1), h:+b.height.toFixed(1)}; }
            // 维度标签
            const dims = ['主张','沟通','控制','合作','共情'];
            out.dim_labels = dims.map(d => {
              const el = [...document.querySelectorAll('*')].find(e =>
                e.children.length===0 && e.textContent.trim()===d);
              if (!el) return {d, missing:true};
              const b = el.getBoundingClientRect();
              const s = getComputedStyle(el);
              return {d, top:+b.top.toFixed(1), left:+b.left.toFixed(1),
                      w:+b.width.toFixed(1), fontSize:s.fontSize};
            });
            // 徽章
            const badge = [...document.querySelectorAll('*')].find(e =>
              /沟通/.test(e.textContent||'') && /Communication/.test(e.textContent||'') &&
              e.children.length <= 3 && e.getBoundingClientRect().width < 200);
            if (badge) { const b = badge.getBoundingClientRect();
              out.badge = {top:+b.top.toFixed(1), left:+b.left.toFixed(1),
                           w:+b.width.toFixed(1), h:+b.height.toFixed(1)}; }
            // 标签云
            const tags = [...document.querySelectorAll('span')].filter(e => {
              const s = getComputedStyle(e);
              return s.backgroundColor === 'rgb(240, 228, 135)';
            });
            out.tag_count = tags.length;
            out.tag_sample = tags.slice(0,3).map(e => { const b=e.getBoundingClientRect();
              const s=getComputedStyle(e);
              return {t:e.textContent.trim(), top:+b.top.toFixed(1), left:+b.left.toFixed(1),
                      fontSize:s.fontSize, color:s.color, opacity:s.opacity,
                      bg:s.backgroundColor, radius:s.borderRadius}; });
            out.tag_container = (() => { if(!tags.length) return null;
              const b = tags[0].parentElement.getBoundingClientRect();
              return {top:+b.top.toFixed(1), left:+b.left.toFixed(1),
                      w:+b.width.toFixed(1), h:+b.height.toFixed(1)}; })();
            // 五维解读行
            out.dim_rows = [...document.querySelectorAll('li')].map(e => {
              const b = e.getBoundingClientRect();
              return {t:e.textContent.trim().slice(0,14), top:+b.top.toFixed(1),
                      left:+b.left.toFixed(1), w:+b.width.toFixed(1)}; });
            return out; }"""
        )
        browser.close()
    return res


if __name__ == "__main__":
    home_ctx = parse_ctx(FIGMA / "ctx_cached_home.txt")
    report_ctx = parse_ctx(FIGMA / "ctx_cached_report.txt")
    out = {"figma_home_boxes": home_ctx[:40], "figma_report_boxes": report_ctx[:40],
           "live": measure()}
    Path("/tmp/measure_out.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out["live"], ensure_ascii=False, indent=1))
