#!/usr/bin/env python3
"""ease_code (ease-code/) 端到端交互验证 —— 跑在已部署的 /v2/ 子路径上。

真走一遍：自定义场景 → 对方开场白 → 我发一句 → 对方回应 → 结束并评估 →
SSIS 报告渲染 → 记录页出现本次会话。每个关键屏截图存到 figma-ref/e2e/code/。

用法:
  EASEIT_BROWSER_CHANNEL=chrome python3 e2e_code_journey.py [base_url]
"""
import json
import os
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = (sys.argv[1] if len(sys.argv) > 1 else "https://121.4.18.225/v2/").rstrip("/")
REPO = Path(__file__).resolve().parents[2]
SHOTS = REPO / "figma-ref" / "e2e" / "code"

results = []
console_errors = []
api_errors = []

# 对方气泡的 Tailwind class（浅蓝底 = partner，深蓝底 = user）
PARTNER_BUBBLE = 'bg-[#EDF4FD]'


def check(name, ok, detail=""):
    results.append((name, bool(ok), detail))
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"  [{detail}]" if detail else ""))


def shot(page, name):
    SHOTS.mkdir(parents=True, exist_ok=True)
    path = SHOTS / f"{name}.png"
    page.screenshot(path=str(path), full_page=True)
    print(f"      screenshot -> {path}")
    return path


def partner_bubbles(page):
    return page.evaluate(
        """(cls) => Array.from(document.querySelectorAll('div'))
            .filter(d => d.className && String(d.className).includes(cls))
            .map(d => d.innerText.trim())
            .filter(t => t.length > 0)""",
        PARTNER_BUBBLE,
    )


def run():
    with sync_playwright() as p:
        browser = p.chromium.launch(
            # 本机 playwright 的 chromium 二进制已被删除，必须用系统 Chrome。
            channel=os.environ.get("EASEIT_BROWSER_CHANNEL") or "chrome",
            args=[
                "--use-fake-ui-for-media-stream",
                "--use-fake-device-for-media-stream",
                "--autoplay-policy=no-user-gesture-required",
            ],
        )
        ctx = browser.new_context(
            viewport={"width": 1440, "height": 900},
            device_scale_factor=2,
            permissions=["microphone"],
            ignore_https_errors=True,
        )
        page = ctx.new_page()
        page.on("pageerror", lambda e: console_errors.append(str(e)[:300]))
        page.on(
            "console",
            lambda m: console_errors.append(f"console.error: {m.text[:300]}")
            if m.type == "error"
            else None,
        )
        page.on(
            "response",
            lambda r: api_errors.append(f"HTTP {r.status} {r.url[:120]}")
            if r.status >= 400 and "/api/" in r.url
            else None,
        )

        # ============ 阶段 1：加载首页 ============
        page.goto(f"{BASE}/", wait_until="networkidle")
        check("首页加载", "Easeit" in page.content(), page.title())
        check(
            "HTTPS / secure context",
            page.evaluate("() => window.isSecureContext"),
            page.evaluate("() => location.protocol"),
        )
        shot(page, "01_home")

        # ============ 阶段 2：选模式 + 关系 → 展开四要素表单 ============
        main = page.locator("main")
        main.get_by_role("button", name="自定义训练").first.click()
        page.wait_for_timeout(600)
        main.get_by_role("button", name="同事", exact=True).first.click()
        page.wait_for_timeout(800)
        body = page.inner_text("body")
        check("四要素表单已展开", "社交主题" in body and "社交目的" in body)

        # 填写：对话人 / 社交主题 / 社交目的（用 placeholder 精确定位）
        page.get_by_placeholder("张美玲").fill("王小明")
        topic = "聊聊最近换工作后的感受和新公司氛围"
        page.get_by_placeholder("社团破冰 / 处理炫耀").fill(topic)
        page.get_by_placeholder("交朋友 / 维系关系").fill("维系良好关系")
        # 对方性格：点「自定义」展开输入框
        main.get_by_role("button", name="自定义", exact=True).first.click()
        page.wait_for_timeout(400)
        trait_input = page.get_by_placeholder("输入对方性格特点，例如：爱面子、说话直接但心善")
        if trait_input.count():
            trait_input.fill("刚换工作的朋友，说话直接但很热心")
        page.wait_for_timeout(400)
        shot(page, "02_scenario_filled")

        # 点击进入模拟练习
        launch = main.locator("button").filter(has_text="模拟练习").first
        check("找到进入按钮", launch.count() > 0, launch.inner_text() if launch.count() else "")
        launch.click()

        # ============ 阶段 3：对方开场白 ============
        print("      等待对方生成开场白（模型约 15-25s）...")
        page.wait_for_function(
            """(cls) => {
                const n = Array.from(document.querySelectorAll('div'))
                    .filter(d => d.className && String(d.className).includes(cls))
                    .filter(d => (d.innerText || '').trim().length > 4).length;
                return n >= 1;
            }""",
            arg=PARTNER_BUBBLE,
            timeout=240000,
        )
        page.wait_for_timeout(1500)
        bubbles = partner_bubbles(page)
        check("开场白已渲染", len(bubbles) >= 1, f"bubbles={len(bubbles)}")
        opening = bubbles[0] if bubbles else ""
        print(f"      开场白: {opening[:140]}")
        check("开场白非空", len(opening) > 5, opening[:60])
        check(
            "开场白与自定义主题相关",
            any(k in opening for k in ["工作", "公司", "同事", "换", "加班", "新"]),
            opening[:80],
        )
        shot(page, "03_opening")

        # ============ 阶段 4：我发一句 → 对方回应 ============
        reply = "最近确实一直在适应新节奏，想听听你觉得换工作是什么感受。"
        box = page.locator('input[type="text"]').last
        box.fill(reply)
        page.wait_for_timeout(300)
        shot(page, "04_reply_typed")
        page.get_by_role("button", name="发送").first.click()

        print("      等待对方回应（模型约 15-25s）...")
        page.wait_for_function(
            """(cls) => {
                const n = Array.from(document.querySelectorAll('div'))
                    .filter(d => d.className && String(d.className).includes(cls))
                    .filter(d => (d.innerText || '').trim().length > 4).length;
                return n >= 2;
            }""",
            arg=PARTNER_BUBBLE,
            timeout=240000,
        )
        page.wait_for_timeout(1500)
        bubbles = partner_bubbles(page)
        check("对方已回应（第二条气泡）", len(bubbles) >= 2, f"bubbles={len(bubbles)}")
        if len(bubbles) >= 2:
            print(f"      对方回应: {bubbles[1][:140]}")
        shot(page, "05_partner_reply")

        # ============ 阶段 5：结束并评估 ============
        page.locator("main").get_by_role("button", name="结束并评估").first.click()
        print("      等待评估报告（模型约 40-60s）...")
        # 注意：加载中的按钮文字是「正在生成评估报告...」，同样包含「评估报告」，
        # 所以不能用它判断报告已渲染 —— 等真正的维度按钮出现才算完成。
        page.wait_for_function(
            """() => {
                const btns = Array.from(document.querySelectorAll('main button'));
                return btns.some(b => /Communication|Cooperation|Assertion|Control|Empathy/.test(b.innerText || ''));
            }""",
            timeout=300000,
        )
        page.wait_for_timeout(2500)
        body = page.inner_text("body")
        check("评估报告页已渲染", "评估报告" in body and "正在生成" not in body)

        dims = page.evaluate(
            """() => {
                const out = [];
                document.querySelectorAll('main button').forEach(b => {
                    const t = (b.innerText || '').trim();
                    if (/Communication|Cooperation|Assertion|Control|Empathy/.test(t)) {
                        out.push(t.replace(/\\s+/g, ' '));
                    }
                });
                return out;
            }"""
        )
        check("SSIS 五维度渲染", len(dims) >= 5, json.dumps(dims, ensure_ascii=False)[:240])
        score = page.evaluate(
            """() => {
                const m = (document.body.innerText || '').match(/(\\d+\\.\\d)/);
                return m ? m[1] : null;
            }"""
        )
        check("报告含十分制分数", score is not None, str(score))
        shot(page, "06_report")

        # ============ 阶段 6：逐句复盘（从报告页进入） ============
        detail = page.locator("main").get_by_role("button", name="查看逐句对话复盘")
        check("找到逐句复盘按钮", detail.count() > 0)
        if detail.count():
            detail.first.click()
            page.wait_for_timeout(2500)
            detail_body = page.inner_text("body")
            check("逐句复盘页已渲染", "逐句" in detail_body or "复盘" in detail_body)
            shot(page, "08_review_detail")

        # ============ 阶段 7：记录页 ============
        page.locator("header").get_by_role("button", name="记录与复盘").first.click()
        page.wait_for_timeout(2500)
        body = page.inner_text("body")
        check("记录页已渲染", "记录" in body)
        has_score = page.evaluate("() => /\\d+\\.\\d/.test(document.body.innerText || '')")
        check("记录页含分数", has_score)
        # 本次会话必须在记录列表里出现（用场景关键词确认）
        in_records = page.evaluate(
            """() => {
                const t = document.body.innerText || '';
                return t.includes('换工作') || t.includes('新公司');
            }"""
        )
        check("本次会话出现在记录页", in_records)
        shot(page, "07_records")

        browser.close()

    print("")
    print("=" * 68)
    failed = [r for r in results if not r[1]]
    print(f"结果: {len(results) - len(failed)}/{len(results)} 通过")
    if console_errors:
        print(f"console/page errors ({len(console_errors)}):")
        for e in console_errors[:10]:
            print(f"  - {e}")
    else:
        print("console/page errors: none")
    if api_errors:
        print(f"API errors ({len(api_errors)}):")
        for e in api_errors[:10]:
            print(f"  - {e}")
    else:
        print("API errors: none")
    if failed:
        print("FAILED:")
        for name, _, detail in failed:
            print(f"  - {name} {detail}")
        return 1
    print("ALL E2E CHECKS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(run())
