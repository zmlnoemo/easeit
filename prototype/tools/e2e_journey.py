#!/usr/bin/env python3
"""完整用户旅程 e2e 测试：真的走一遍「首页 → 设置 → 训练 → 报告 → 复盘 → 举一反三 → 记录」。

只测「功能是否真的能用」，不测像素还原度。

用法: python3 e2e_journey.py [base_url]
"""
import json
import os
import sys
import time

from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "https://121.4.18.225"

results = []


def check(name, ok, detail=""):
    results.append((name, bool(ok), detail))
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"  [{detail}]" if detail else ""))


def run():
    with sync_playwright() as p:
        browser = p.chromium.launch(
            # 优先用系统 Chrome：本机 playwright 的 chromium 二进制可能被清理，
            # 没有它时回退到 channel="chrome"。
            channel=os.environ.get("EASEIT_BROWSER_CHANNEL") or None,
            args=[
                "--use-fake-ui-for-media-stream",
                "--use-fake-device-for-media-stream",
                "--autoplay-policy=no-user-gesture-required",
            ]
        )
        ctx = browser.new_context(
            viewport={"width": 393, "height": 852},
            device_scale_factor=2,
            is_mobile=True,
            has_touch=True,
            permissions=["microphone"],
            ignore_https_errors=True,
        )
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)[:200]))
        page.on(
            "console",
            lambda m: errors.append(f"console.error: {m.text[:200]}") if m.type == "error" else None,
        )
        page.on(
            "response",
            lambda r: errors.append(f"HTTP {r.status} {r.url[:100]}")
            if r.status >= 400 and "/api/" in r.url
            else None,
        )

        # ================= 阶段 1：首页 =================
        page.goto(f"{BASE}/", wait_until="networkidle")
        page.wait_for_timeout(1500)
        check("首页加载", "你好" in page.content())

        # 底部 Tab 存在且可点
        tabs = page.locator("nav[aria-label='主导航'] button")
        check("底部 Tab 存在 (3 项)", tabs.count() == 3, f"count={tabs.count()}")

        # 头像菜单
        page.click("button[aria-label='用户菜单']")
        page.wait_for_timeout(400)
        menu = page.locator("[role='menu'] [role='menuitem']")
        check("头像下拉菜单可展开", menu.count() >= 3, f"items={menu.count()}")
        page.keyboard.press("Escape")
        page.wait_for_timeout(300)

        # ================= 阶段 2：设置页 → 开始训练 =================
        page.click("button[aria-label='模拟训练']")
        page.wait_for_timeout(1200)
        check("进入设置页", "/setup" in page.url)

        # 走自定义表单路径（不点预设）
        ta = page.locator("textarea")
        check("设置页有表单", ta.count() >= 2, f"textareas={ta.count()}")
        # 选关系
        rel = page.locator("button:has-text('同事')").first
        if rel.count():
            rel.click()
        # 填特点/主题
        if ta.count() >= 2:
            ta.nth(0).fill("陈明，节奏很快，说话直接，重视结果。")
            ta.nth(1).fill("想在项目排期上和对方达成共识。")
        # 选目的
        purpose = page.locator("button:has-text('寻求帮助')").first
        if purpose.count():
            purpose.click()
        page.wait_for_timeout(300)

        start = page.locator("button:has-text('开始训练')")
        check("有开始训练按钮", start.count() > 0)
        start.first.click()
        page.wait_for_timeout(2000)
        check("进入训练页", "/train" in page.url, page.url)

        # ================= 阶段 3：训练页对话 =================
        body = page.inner_text("body")
        check("训练页有对话开场白", len(body) > 40)

        # 切换两个提示开关
        sw = page.locator("button[role='switch']")
        check("训练页有提示开关 (2 个)", sw.count() >= 2, f"count={sw.count()}")
        if sw.count() >= 2:
            sw.nth(0).click()
            sw.nth(1).click()
            page.wait_for_timeout(1200)
            check("提示计时器在跑", "00:0" in page.inner_text("body"))

        # 发一条消息（真实 LLM）
        inp = page.locator("input[aria-label='输入你的回复']")
        check("训练页有输入框", inp.count() > 0)
        t0 = time.time()
        inp.fill("好的，我们周三之前把核心模块的排期确认下来。")
        page.keyboard.press("Enter")
        # 等对方回复
        try:
            page.wait_for_function(
                "() => document.body.innerText.split('对方引申意义').length > 1"
                " || document.querySelectorAll('.animate-bounce').length === 0 && "
                "document.body.innerText.length > 200",
                timeout=45000,
            )
        except Exception:
            pass
        page.wait_for_timeout(3000)
        after = page.inner_text("body")
        check("对方回复已出现", "周三" in after or "排期" in after or after != body)
        check("LLM 响应耗时可接受", time.time() - t0 < 50, f"{time.time()-t0:.1f}s")

        # 结束对话 → 报告
        page.click("button:has-text('结束对话并查看报告')")
        try:
            page.wait_for_url("**/report", timeout=90000)
        except Exception:
            pass
        page.wait_for_timeout(3000)
        check("跳转到报告页", "/report" in page.url, page.url)

        # ================= 阶段 4：报告页 =================
        rep = page.inner_text("body")
        check("报告页有五维", all(k in rep for k in ["主张", "沟通", "控制", "合作", "共情"]))
        check("报告页有总结", "总" in rep or len(rep) > 100)
        check("报告页有建议", "建议" in rep)
        # 标签云：用结构判断（黄底 chip），不依赖具体文案
        tags = page.evaluate(
            """() => [...document.querySelectorAll('span')]
                 .filter(e => getComputedStyle(e).backgroundColor === 'rgb(240, 228, 135)')
                 .map(e => e.textContent.trim()).filter(Boolean)"""
        )
        check("报告页有肯定标签云", len(tags) >= 3, f"tags={len(tags)}: {tags[:3]}")

        # ================= 阶段 5：记录已落库 =================
        recs = page.evaluate(
            "async () => { const r = await fetch('/api/records'); const d = await r.json(); return d.records; }"
        )
        check("训练记录已写入后端", len(recs) > 0, f"count={len(recs)}")
        if recs:
            last = recs[0]
            check("记录含五维明细", bool(last.get("dimensions")), json.dumps(last.get("dimensions", {}), ensure_ascii=False))
            check("记录含情绪轨迹", bool(last.get("moods")), str(last.get("moods")))
            check("记录含总分", last.get("score", 0) > 0, str(last.get("score")))

        trend = page.evaluate(
            "async () => { const r = await fetch('/api/trend'); const d = await r.json(); return d; }"
        )
        check("趋势接口有数据", trend.get("count", 0) > 0, f"count={trend.get('count')}")

        # ================= 阶段 6：复盘页 =================
        page.goto(f"{BASE}/review", wait_until="networkidle")
        page.wait_for_timeout(2500)
        rev = page.inner_text("body")
        check("复盘页有逐句消息", rev.count("\n") > 5)
        check("复盘页有标注", any(x in rev for x in ["表现良好", "有提升空间", "普通"]))
        # 展开一条看建议
        bubbles = page.locator("button[aria-expanded]")
        if bubbles.count():
            bubbles.first.click()
            page.wait_for_timeout(500)
            check("展开后有修改建议", "修改建议" in page.inner_text("body"))

        # ================= 阶段 7：举一反三 =================
        page.goto(f"{BASE}/practice", wait_until="networkidle")
        page.wait_for_timeout(2000)
        pra = page.inner_text("body")
        check("举一反三页加载", len(pra) > 30)
        has_focus = "本轮聚焦" in pra or "暂时没有需要重点练的句子" in pra
        check("举一反三显示聚焦句状态", has_focus)

        if "本轮聚焦" in pra:
            btn = page.locator("button:has-text('开始这一轮练习')")
            check("有开始这一轮按钮", btn.count() > 0)
            btn.first.click()
            page.wait_for_timeout(1500)
            check("举一反三跳到训练页", "/train" in page.url, page.url)
            check("训练页显示聚焦模式", "本轮只练" in page.inner_text("body"))

        # ================= 阶段 8：记录页 =================
        page.goto(f"{BASE}/records", wait_until="networkidle")
        page.wait_for_timeout(2500)
        rec_page = page.inner_text("body")
        check("记录页有真实记录", rec_page.count("\n") > 3)
        check("记录页显示雷达依据", "基于最近" in rec_page or "训练记录" in rec_page)
        # 展开一条记录（记录行是 <button aria-expanded>，用户菜单也是 —— 用列表容器限定）
        rows = page.locator("section button[aria-expanded]")
        if rows.count():
            rows.first.click()
            page.wait_for_timeout(600)
            det = page.inner_text("body")
            check(
                "记录展开有小结/建议",
                "这次的表现" in det or "改进建议" in det or "五维得分" in det,
                det[:80],
            )
        else:
            check("记录展开有小结/建议", False, "找不到记录行")

        # ================= 阶段 9：实战辅助 =================
        page.goto(f"{BASE}/assist", wait_until="networkidle")
        page.wait_for_timeout(1500)
        check("实战辅助页加载", len(page.inner_text("body")) > 30)
        # 打开麦克风 → 音量条
        mic = page.locator("button[role='switch'][aria-label='打开麦克风']")
        if mic.count():
            mic.click()
            page.wait_for_timeout(2500)
            check("麦克风开启后音量条出现", "正在聆听" in page.inner_text("body") or page.locator(".bg-primary-light").count() > 0)
        # 手动求助（提示现在停留 8 秒，给足时间）
        help_btn = page.locator("button:has-text('模拟卡顿')")
        if help_btn.count():
            help_btn.click()
            ok = False
            for _ in range(30):
                page.wait_for_timeout(1000)
                if "对方的意图" in page.inner_text("body"):
                    ok = True
                    break
            check("求助提示返回内容", ok)

        # ================= 阶段 10：会话持久化 =================
        page.goto(f"{BASE}/train", wait_until="networkidle")
        page.wait_for_timeout(1500)
        before = page.inner_text("body")
        page.reload(wait_until="networkidle")
        page.wait_for_timeout(2000)
        after_reload = page.inner_text("body")
        check("刷新后对话仍在", len(after_reload) > 40 and "结束对话" in after_reload)

        check("无 JS 错误 / API 5xx", not errors, "; ".join(errors[:4]))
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
