#!/usr/bin/env python3
"""验证 5 个预设场景的开场白：必须是策划好的文案、立即可见、不依赖网络。"""
import sys

from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "https://121.4.18.225"

EXPECT = {
    "打招呼搭讪": "欸，你也住这层？",
    "闲聊": "今天那场聚会上你人呢？",
    "分享近况": "太登对了",
    "表达情绪": "你最近是不是在躲着我？",
    "合作请求": "这个需求你评估得怎么样了？",
}

results = []


def check(name, ok, detail=""):
    results.append((name, bool(ok), detail))
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"  [{detail}]" if detail else ""))


def run():
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(
            viewport={"width": 393, "height": 852},
            is_mobile=True,
            has_touch=True,
            ignore_https_errors=True,
        )
        page = ctx.new_page()
        for label, expect_head in EXPECT.items():
            page.goto(f"{BASE}/", wait_until="domcontentloaded")
            page.evaluate("() => localStorage.removeItem('easeit.session.v1')")
            page.goto(f"{BASE}/setup", wait_until="networkidle")
            page.wait_for_timeout(800)
            # 点预设 chip → 直接开始训练
            page.locator(f"button:has-text('{label}')").first.click()
            page.wait_for_timeout(1200)
            ok_url = "/train" in page.url
            body = page.inner_text("body")
            # 开场白 = 对话区第一条气泡文本
            opener = page.evaluate(
                """() => {
                const ps = [...document.querySelectorAll('p.text-\\\\[15px\\\\]')];
                return ps.length ? ps[0].textContent.trim() : '';
            }"""
            )
            check(f"预设「{label}」进入训练页", ok_url, page.url)
            check(
                f"预设「{label}」开场白是策划文案",
                opener.startswith(expect_head),
                f"got={opener!r}",
            )
            check(
                f"预设「{label}」开场白立即可见（无加载气泡）",
                "对方正在开口" not in body,
            )
        browser.close()

    print("\n" + "=" * 56)
    passed = sum(1 for _, ok, _ in results if ok)
    print(f"结果: {passed}/{len(results)} 通过")
    for n, ok, d in results:
        if not ok:
            print(f"  FAIL: {n} {d}")
    return passed == len(results)


if __name__ == "__main__":
    run()
