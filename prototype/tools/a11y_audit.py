#!/usr/bin/env python3
"""Accessibility audit for the deployed app.

Checks, per WCAG 2.1 AA:
  1. Text contrast ratio >= 4.5:1 (>= 3:1 for >=24px bold / >=18.66px)
  2. Touch targets >= 44x44 CSS px (WCAG 2.5.5 / Apple HIG)
  3. Every interactive element has an accessible name
  4. Images / emoji-only icons carry a text alternative
  5. Form controls have a label
  6. Heading order is not skipped
"""
import asyncio
import json
import sys

from playwright.async_api import async_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://121.4.18.225"
ROUTES = ["/", "/setup", "/train", "/report", "/review", "/practice", "/records", "/assist"]

JS = r"""
() => {
  const srgb = (c) => { c /= 255; return c <= 0.03928 ? c/12.92 : Math.pow((c+0.055)/1.055, 2.4); };
  const lum = (rgb) => 0.2126*srgb(rgb[0]) + 0.7152*srgb(rgb[1]) + 0.0722*srgb(rgb[2]);
  const parse = (s) => {
    const m = s.match(/rgba?\(([^)]+)\)/); if (!m) return null;
    const p = m[1].split(',').map(x => parseFloat(x));
    return {rgb: [p[0],p[1],p[2]], a: p.length > 3 ? p[3] : 1};
  };
  const effBg = (el) => {
    // 先看元素自身：渐变(background-image) 或 不透明背景色
    const own = getComputedStyle(el);
    if (own.backgroundImage && own.backgroundImage.includes('gradient')) {
      const cols = (own.backgroundImage.match(/rgba?\([^)]+\)/g) || []).map(parse).filter(Boolean);
      if (cols.length) {
        const darkest = cols.reduce((a, c) => {
          const L = (x) => 0.2126*x.rgb[0] + 0.7152*x.rgb[1] + 0.0722*x.rgb[2];
          return L(c) < L(a) ? c : a;
        });
        return darkest.rgb;
      }
    }
    const oc = parse(own.backgroundColor);
    if (oc && oc.a > 0.85) return oc.rgb;

    let n = el.parentElement;
    while (n && n !== document.documentElement) {
      const cs = getComputedStyle(n);
      if (cs.backgroundImage && cs.backgroundImage.includes('gradient')) {
        const cols = (cs.backgroundImage.match(/rgba?\([^)]+\)/g) || []).map(parse).filter(Boolean);
        if (cols.length) {
          const darkest = cols.reduce((a, c) => {
            const L = (x) => 0.2126*x.rgb[0] + 0.7152*x.rgb[1] + 0.0722*x.rgb[2];
            return L(c) < L(a) ? c : a;
          });
          return darkest.rgb;
        }
      }
      const c = parse(cs.backgroundColor);
      if (c && c.a > 0.85) return c.rgb;
      n = n.parentElement;
    }
    return [255,255,255];
  };
  const ratio = (a, b) => { const l1 = lum(a), l2 = lum(b);
    return (Math.max(l1,l2)+0.05)/(Math.min(l1,l2)+0.05); };

  const issues = [];
  const seen = new Set();

  // ---- 1. contrast ----
  // 以「元素自身背景 + 祖先背景」为准；渐变取最深挡位（对浅色字最不利）
  document.querySelectorAll('*').forEach(el => {
    if (!el.childNodes.length) return;
    let hasText = false;
    el.childNodes.forEach(n => { if (n.nodeType === 3 && n.textContent.trim()) hasText = true; });
    if (!hasText) return;
    const cs = getComputedStyle(el);
    if (cs.visibility === 'hidden' || cs.display === 'none' || parseFloat(cs.opacity) < 0.5) return;
    const r = el.getBoundingClientRect();
    if (r.width < 1 || r.height < 1) return;
    const fg = parse(cs.color); if (!fg || fg.a < 0.5) return;
    const bg = effBg(el);
    const cr = ratio(fg.rgb, bg);
    const size = parseFloat(cs.fontSize);
    const weight = parseInt(cs.fontWeight, 10) || 400;
    const large = size >= 24 || (size >= 18.66 && weight >= 700);
    const need = large ? 3.0 : 4.5;
    if (cr < need) {
      const key = cs.color + '|' + cs.fontSize + '|' + Math.round(cr*100);
      if (seen.has(key)) return; seen.add(key);
      issues.push({kind:'contrast', text:(el.textContent||'').trim().slice(0,28),
        fg: cs.color, bg: 'rgb('+bg.join(',')+')', size: cs.fontSize,
        ratio: Math.round(cr*100)/100, need, weight});
    }
  });

  // ---- 2. touch targets ----
  document.querySelectorAll('button, a, [role="button"], [role="switch"], input, select, textarea').forEach(el => {
    const r = el.getBoundingClientRect();
    if (r.width < 1 || r.height < 1) return;
    const cs = getComputedStyle(el);
    if (cs.visibility === 'hidden' || cs.display === 'none') return;
    const small = r.width < 44 || r.height < 44;
    // inline text links inside paragraphs are exempt from 2.5.5
    const inline = el.tagName === 'A' && cs.display.startsWith('inline') && el.closest('p');
    if (small && !inline) {
      const key = el.tagName + Math.round(r.width) + 'x' + Math.round(r.height) + (el.textContent||'').slice(0,10);
      if (seen.has(key)) return; seen.add(key);
      issues.push({kind:'touch', text:(el.textContent||el.getAttribute('aria-label')||'').trim().slice(0,28),
        size: Math.round(r.width)+'x'+Math.round(r.height), tag: el.tagName,
        cls: (el.className||'').toString().slice(0,50)});
    }
  });

  // ---- 3. accessible name for interactive elements ----
  document.querySelectorAll('button, a, [role="button"], [role="switch"]').forEach(el => {
    const r = el.getBoundingClientRect();
    if (r.width < 1 || r.height < 1) return;
    const name = (el.textContent||'').trim() || el.getAttribute('aria-label') || el.getAttribute('title');
    if (!name) {
      issues.push({kind:'name', text:'', tag: el.tagName,
        cls:(el.className||'').toString().slice(0,60)});
    }
  });

  // ---- 4. form labels ----
  document.querySelectorAll('input:not([type=hidden]), textarea, select').forEach(el => {
    const id = el.id;
    const labelled = (id && document.querySelector(`label[for="${id}"]`))
      || el.getAttribute('aria-label') || el.getAttribute('aria-labelledby')
      || el.closest('label');
    if (!labelled) {
      issues.push({kind:'label', text: el.getAttribute('placeholder')||'', tag: el.tagName});
    }
  });

  // ---- 5. emoji / icon-only spans need alt text ----
  document.querySelectorAll('span[role="img"]').forEach(el => {
    if (!el.getAttribute('aria-label')) {
      issues.push({kind:'alt', text:(el.textContent||'').slice(0,10), tag:'span[role=img]'});
    }
  });

  // ---- 6. heading order ----
  let prev = 0;
  document.querySelectorAll('h1,h2,h3,h4,h5,h6').forEach(el => {
    const lvl = parseInt(el.tagName[1], 10);
    if (prev && lvl > prev + 1) {
      issues.push({kind:'heading', text:(el.textContent||'').trim().slice(0,28),
        jump: prev + '->' + lvl});
    }
    prev = lvl;
  });

  // ---- 7. lang + viewport ----
  if (!document.documentElement.getAttribute('lang')) issues.push({kind:'lang', text:'<html> missing lang'});
  const vp = document.querySelector('meta[name=viewport]');
  if (!vp) issues.push({kind:'viewport', text:'missing viewport meta'});
  else if (!/width=device-width/.test(vp.content)) issues.push({kind:'viewport', text: vp.content});

  return issues;
}
"""


async def main():
    total = 0
    per_route = {}
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(viewport={"width": 393, "height": 852},
                                  device_scale_factor=2, is_mobile=True, has_touch=True)
        page = await ctx.new_page()
        for route in ROUTES:
            await page.goto(f"{BASE}{route}", wait_until="networkidle")
            await page.wait_for_timeout(700)
            issues = await page.evaluate(JS)
            per_route[route] = issues
            total += len(issues)
        await b.close()

    print(f"=== A11Y AUDIT {BASE} ===\n")
    by_kind = {}
    for route, issues in per_route.items():
        if not issues:
            print(f"{route:12s} clean")
            continue
        print(f"{route:12s} {len(issues)} issue(s)")
        for it in issues:
            print(f"    [{it['kind']}] {json.dumps(it, ensure_ascii=False)}")
            by_kind.setdefault(it["kind"], 0)
            by_kind[it["kind"]] += 1
    print(f"\n=== TOTAL {total} issues ===")
    for k, v in sorted(by_kind.items(), key=lambda x: -x[1]):
        print(f"  {k}: {v}")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
