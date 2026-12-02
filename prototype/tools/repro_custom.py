#!/usr/bin/env python3
"""复现「自定义训练进去永远是那几句」的 bug。

走真实 UI：/setup 填自定义场景 → 开始训练 → 看开场白 → 发几条消息 → dump 对话。
跑两套完全不同的自定义配置，对比输出。

用法: python3 repro_custom.py [base_url]
"""
import json
import sys
import time

from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "https://121.4.18.225"

CASES = [
    {
        "name": "A-健身教练续约",
        "relation": "同事",
        "traits": "王铁森，私教教练，语速很快，说话只看课时消耗和续费数字。",
        "topic": "想跟私教教练争取续约下一年的课时包。",
        "purpose": "寻求帮助",
        "msgs": ["教练，我最近工作比较忙，能先谈谈续约的事吗？",
                 "我最近三个月只上了四节课，主要是被项目占住了。"],
    },
    {
        "name": "B-亲戚相亲",
        "relation": "亲友",
        "traits": "张丽华，长辈，说话客气但很爱打听收入和房子，喜欢拿别人比较。",
        "topic": "过年回家被追问工资和买房的事，想体面地岔开话题。",
        "purpose": "解决冲突",
        "msgs": ["姑姑，今年我手头项目多，房子的事还早着呢。",
                 "公司最近在裁员，我也在看新机会。"],
    },
]

# 训练页消息气泡：对方在左侧（primary-light 底），我在右侧（accent-pale 底）
BUBBLE_SEL = (
    "div.rounded-2xl.rounded-tl-md p.text-\\[15px\\], "
    "div.rounded-2xl.rounded-tr-md p.text-\\[15px\\]"
)


def read_dialog(page):
    """读出当前对话：[(speaker, content)]"""
    return page.evaluate(
        """() => {
        const out = [];
        for (const p of document.querySelectorAll('p.text-\\\\[15px\\\\]')) {
            const box = p.closest('div.rounded-2xl');
            if (!box) continue;
            const mine = box.className.includes('rounded-tr-md');
            out.push([mine ? 'me' : 'peer', p.textContent.trim()]);
        }
        return out;
    }"""
    )


def run_case(ctx, case):
    page = ctx.new_page()
    api_log = []
    page.on(
        "response",
        lambda r: api_log.append((r.status, r.url))
        if "/api/" in r.url
        else None,
    )

    # 干净起点：不带任何历史 session
    page.goto(f"{BASE}/", wait_until="domcontentloaded")
    page.evaluate("() => localStorage.removeItem('easeit.session.v1')")
    page.goto(f"{BASE}/setup", wait_until="networkidle")
    page.wait_for_timeout(1200)

    ta = page.locator("textarea")
    assert ta.count() >= 2, "setup 页没有表单"

    # 选身份关系（点对应的 chip）
    rel = page.locator(f"button:has-text('{case['relation']}')").first
    if rel.count():
        rel.click()
    # 对话人特点 / 社交主题
    ta.nth(0).fill(case["traits"])
    ta.nth(1).fill(case["topic"])
    # 社交目的
    pur = page.locator(f"button:has-text('{case['purpose']}')").first
    if pur.count():
        pur.click()
    page.wait_for_timeout(400)

    # 记下设置页预览的「场景标识」
    preview = page.locator("p.text-\\[17px\\].font-semibold").first
    preview_text = preview.inner_text() if preview.count() else ""

    page.locator("button:has-text('开始训练')").first.click()
    page.wait_for_timeout(2500)
    assert "/train" in page.url, f"没有进入训练页: {page.url}"

    # 自定义场景的开场白要等后端生成 —— 等「对方正在开口…」气泡消失
    try:
        page.wait_for_function(
            "() => !document.body.innerText.includes('对方正在开口')",
            timeout=60000,
        )
    except Exception:
        pass
    page.wait_for_timeout(500)

    opener = read_dialog(page)
    title = page.locator("header h1").first
    header_text = title.inner_text() if title.count() else ""

    # 打开「场景详情」看看后端拿到的四要素
    detail = ""
    dbtn = page.locator("button:has-text('场景详情')").first
    if dbtn.count():
        dbtn.click()
        page.wait_for_timeout(500)
        detail = page.inner_text("body")
        dbtn.click()

    # 发几条消息
    replies = []
    for m in case["msgs"]:
        inp = page.locator("input[aria-label='输入你的回复']")
        inp.fill(m)
        page.keyboard.press("Enter")
        page.wait_for_timeout(1000)
        # 等对方回复（打字动画消失且多了一条 peer）
        try:
            page.wait_for_function(
                "() => document.querySelectorAll('.animate-bounce').length === 0",
                timeout=45000,
            )
        except Exception:
            pass
        page.wait_for_timeout(1500)
        replies.append(m)

    dialog = read_dialog(page)
    page.screenshot(path=f"/tmp/repro_{case['name']}.png", full_page=False)
    page.close()
    return {
        "name": case["name"],
        "preview_label": preview_text,
        "header_title": header_text,
        "opener": opener,
        "detail_has_topic": case["topic"][:8] in detail,
        "detail_has_traits": case["traits"][:8] in detail,
        "dialog": dialog,
        "api": api_log,
    }


def main():
    out = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(
            viewport={"width": 393, "height": 852},
            is_mobile=True,
            has_touch=True,
            ignore_https_errors=True,
        )
        for case in CASES:
            print(f"=== 用例 {case['name']} ===")
            r = run_case(ctx, case)
            out.append(r)
            print(f"  设置页场景标识预览 : {r['preview_label']}")
            print(f"  训练页标题         : {r['header_title']}")
            print(f"  开场白             : {r['opener']}")
            print(f"  场景详情含自定义主题: {r['detail_has_topic']}")
            print(f"  场景详情含自定义特点: {r['detail_has_traits']}")
            print("  完整对话:")
            for sp, c in r["dialog"]:
                print(f"    [{sp:4}] {c}")
            print(f"  API 调用: {r['api']}")
        browser.close()

    print("\n" + "=" * 60)
    a, b = out[0], out[1]
    same_opener = a["opener"] == b["opener"]
    print(f"两个自定义配置的开场白是否相同: {same_opener}  ({a['opener']} vs {b['opener']})")
    print(f"两个自定义配置的完整对话是否相同: {a['dialog'] == b['dialog']}")
    with open("/tmp/repro_custom.json", "w") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
