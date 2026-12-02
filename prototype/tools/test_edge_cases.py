#!/usr/bin/env python3
"""边界情况验证：
1. 后端不可用时（拦掉 /api/chat/*），自定义场景的开场白不能是「太登对了」；
2. 开场白还在加载时刷新页面，恢复后不能对着空白训练页；
3. 用户在开场白加载完之前就发送消息 —— 顺序不能乱、消息不能丢。
"""
import sys

from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "https://121.4.18.225"

results = []


def check(name, ok, detail=""):
    results.append((name, bool(ok), detail))
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"  [{detail}]" if detail else ""))


def read_dialog(page):
    return page.evaluate(
        """() => {
        const out = [];
        for (const p of document.querySelectorAll('p.text-\\\\[15px\\\\]')) {
            const box = p.closest('div.rounded-2xl');
            if (!box) continue;
            out.push([box.className.includes('rounded-tr-md') ? 'me' : 'peer',
                      p.textContent.trim()]);
        }
        return out;
    }"""
    )


def fill_custom(page):
    page.goto(f"{BASE}/setup", wait_until="networkidle")
    page.wait_for_timeout(800)
    ta = page.locator("textarea")
    ta.nth(0).fill("赵敏，治疗师，说话温和，习惯先问对方感受。")
    ta.nth(1).fill("第一次做心理咨询，想了解自己的情绪问题。")
    pur = page.locator("button:has-text('寻求帮助')").first
    if pur.count():
        pur.click()
    page.wait_for_timeout(300)


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(
            viewport={"width": 393, "height": 852},
            is_mobile=True,
            has_touch=True,
            ignore_https_errors=True,
        )

        # ---------- 1. 后端不可用时的兜底开场白 ----------
        page = ctx.new_page()
        page.route("**/api/chat/**", lambda r: r.abort())
        page.goto(f"{BASE}/", wait_until="domcontentloaded")
        page.evaluate("() => localStorage.removeItem('easeit.session.v1')")
        fill_custom(page)
        page.locator("button:has-text('开始训练')").first.click()
        page.wait_for_timeout(3000)
        # 等兜底（后端被拦，fetch 很快失败）
        try:
            page.wait_for_function(
                "() => !document.body.innerText.includes('对方正在开口')", timeout=30000
            )
        except Exception:
            pass
        page.wait_for_timeout(1000)
        d = read_dialog(page)
        opener = d[0][1] if d else ""
        check("后端不可用时也有开场白", bool(opener), f"opener={opener!r}")
        check("后端不可用时开场白不是「太登对了」", opener != "太登对了", f"opener={opener!r}")
        check("后端不可用时开场白与场景相关", "心理咨询" in opener or "情绪" in opener, f"opener={opener!r}")
        page.close()

        # ---------- 2. 开场白加载中刷新页面 ----------
        page = ctx.new_page()
        page.goto(f"{BASE}/", wait_until="domcontentloaded")
        page.evaluate("() => localStorage.removeItem('easeit.session.v1')")
        fill_custom(page)
        page.locator("button:has-text('开始训练')").first.click()
        # 开场白还在加载时就刷新
        page.wait_for_timeout(400)
        page.reload(wait_until="networkidle")
        page.wait_for_timeout(1500)
        try:
            page.wait_for_function(
                "() => !document.body.innerText.includes('对方正在开口')", timeout=60000
            )
        except Exception:
            pass
        page.wait_for_timeout(1000)
        d2 = read_dialog(page)
        opener2 = d2[0][1] if d2 else ""
        check("刷新后仍有开场白（不是空白训练页）", bool(opener2), f"opener={opener2!r}")
        check("刷新后开场白不是「太登对了」", opener2 != "太登对了", f"opener={opener2!r}")
        page.close()

        # ---------- 3. 开场白未到就发送消息 ----------
        page = ctx.new_page()
        page.goto(f"{BASE}/", wait_until="domcontentloaded")
        page.evaluate("() => localStorage.removeItem('easeit.session.v1')")
        fill_custom(page)
        page.locator("button:has-text('开始训练')").first.click()
        page.wait_for_timeout(300)
        # 立刻输入并发送（开场白多半还没到）
        inp = page.locator("input[aria-label='输入你的回复']")
        inp.fill("你好，我是第一次来，有点紧张。")
        page.keyboard.press("Enter")
        try:
            page.wait_for_function(
                "() => document.querySelectorAll('.animate-bounce').length === 0", timeout=60000
            )
        except Exception:
            pass
        page.wait_for_timeout(2000)
        d3 = read_dialog(page)
        check("早发消息时用户那句话没丢", any(sp == "me" and "紧张" in c for sp, c in d3), f"{d3}")
        check("早发消息时顺序是对方先开口", bool(d3) and d3[0][0] == "peer", f"{d3[:2]}")
        page.close()

        browser.close()

    print("\n" + "=" * 56)
    passed = sum(1 for _, ok, _ in results if ok)
    print(f"结果: {passed}/{len(results)} 通过")
    for n, ok, d in results:
        if not ok:
            print(f"  FAIL: {n} {d}")
    return passed == len(results)


if __name__ == "__main__":
    main()
