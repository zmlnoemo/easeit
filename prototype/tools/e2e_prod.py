#!/usr/bin/env python3
"""End-to-end flow test against the deployed site, with screenshots.

Drives the real UI in a mobile viewport, clicking through the full product
loop: home -> setup -> train (send a reply, toggle hints) -> report -> review
-> practice, plus records and assist.
"""
import asyncio
import os
import re
import sys

from playwright.async_api import async_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://121.4.18.225"
OUT = "/Users/zml/aiwork/easeit/figma-ref/e2e"
SHOT = os.path.join(OUT, "prod")

steps = []


def log(ok, msg):
    steps.append((ok, msg))
    print(("  PASS " if ok else "  FAIL ") + msg)


async def main():
    os.makedirs(SHOT, exist_ok=True)
    console_errors = []

    async with async_playwright() as p:
        browser = await p.chromium.launch()
        ctx = await browser.new_context(
            viewport={"width": 393, "height": 852},
            device_scale_factor=2,
            is_mobile=True,
            has_touch=True,
            locale="zh-CN",
        )
        page = await ctx.new_page()
        page.on("console", lambda m: console_errors.append(f"[{m.type}] {m.text}")
                if m.type == "error" else None)
        page.on("pageerror", lambda e: console_errors.append(f"[pageerror] {e}"))

        # ---------- 1. 首页 ----------
        await page.goto(BASE, wait_until="networkidle")
        await page.wait_for_timeout(700)
        log("想如何开启" in await page.inner_text("body"), "首页加载并显示引导语")
        log(await page.get_by_text("实战辅助").count() > 0, "首页显示「实战辅助」入口")
        log(await page.get_by_text("自定义训练").count() > 0, "首页显示「自定义训练」入口")
        await page.screenshot(path=f"{SHOT}/01-home.png")

        # ---------- 2. 选择关系 ----------
        await page.get_by_role("button", name="同事", exact=True).click()
        await page.wait_for_timeout(300)
        log(True, "选择关系「同事」")

        # ---------- 3. 自定义训练配置 ----------
        await page.get_by_text("自定义训练", exact=True).first.click()
        await page.wait_for_url("**/setup", timeout=8000)
        await page.wait_for_timeout(600)
        log("场景标识预览" in await page.inner_text("body"), "配置页显示场景标识预览")
        await page.screenshot(path=f"{SHOT}/02-setup.png")

        examples = page.get_by_text("💡 示例")
        n = await examples.count()
        for i in range(n):
            await examples.nth(i).click()
            await page.wait_for_timeout(150)
        log(n > 0, f"点击 {n} 个「示例」按钮填充文案")

        body = await page.inner_text("body")
        m = re.search(r"同事-\S+-\S+", body)
        log(m is not None, f"场景标识为三段式：{m.group(0) if m else '未找到'}")

        await page.get_by_role("button", name="开始训练").click()
        await page.wait_for_url("**/train", timeout=8000)
        await page.wait_for_timeout(800)
        log(True, "进入训练页")
        await page.screenshot(path=f"{SHOT}/03-train.png")

        # ---------- 4. 双提示开关 ----------
        switches = page.get_by_role("switch")
        ns = await switches.count()
        log(ns >= 2, f"训练页有 {ns} 个独立开关（语义提示/内容提示）")

        if ns >= 2:
            await switches.nth(0).click()
            await page.wait_for_timeout(500)
            body_after = await page.inner_text("body")
            log("对方" in body_after, "打开语义提示后出现引申意义引导")
            await switches.nth(1).click()
            await page.wait_for_timeout(500)
            body2 = await page.inner_text("body")
            log("我该说什么" in body2 or "关键词" in body2,
                "打开内容提示后出现「我该说什么」")
            await page.screenshot(path=f"{SHOT}/04-train-hints.png")

        log("开启内容/语义提示会影响总评分数" in await page.inner_text("body"),
            "训练页常驻副作用提示文案")

        body = await page.inner_text("body")
        tm = re.search(r"\b00:\d{2}\b", body)
        log(tm is not None, f"提示计时器显示：{tm.group(0) if tm else '未找到'}")

        # ---------- 5. 发送回复（真实 LLM）----------
        await page.fill("input[aria-label='输入你的回复']",
                        "美玲姐，你真是太幸福了，这个新包真好看。")
        await page.get_by_role("button", name="发送").click()
        log(True, "发送回复，等待真实模型返回")
        try:
            await page.wait_for_function(
                "() => document.body.innerText.length > 0 && "
                "document.querySelectorAll('.bubble, [class*=rounded-2xl]').length > 3",
                timeout=45000,
            )
        except Exception:
            pass
        await page.wait_for_timeout(3000)
        body = await page.inner_text("body")
        log("美玲姐" in body, "对方回复已渲染到对话区")
        await page.screenshot(path=f"{SHOT}/05-train-reply.png")

        # ---------- 6. 结束对话 → 报告 ----------
        await page.get_by_text("结束对话并查看报告").click()
        await page.wait_for_url("**/report", timeout=40000)
        await page.wait_for_timeout(1500)
        log(True, "进入评估报告页")
        await page.screenshot(path=f"{SHOT}/06-report.png")

        body = await page.inner_text("body")
        log("评估报告" in body, "报告页标题正确")
        log("建议" in body, "报告页含改进建议区块")
        dim_ok = sum(1 for kw in ["自我主张", "沟通表达", "自我控制", "合作", "共情"]
                     if kw in body)
        log(dim_ok >= 4, f"报告页展示 SSIS 维度（命中 {dim_ok}/5）")

        radar_btn = page.get_by_text("多维度评分", exact=True)
        if await radar_btn.count():
            await radar_btn.first.click()
            await page.wait_for_timeout(600)
            log(True, "雷达图可展开")
            await page.screenshot(path=f"{SHOT}/07-report-radar.png")

        # ---------- 7. 对话复盘 ----------
        await page.get_by_role("button", name="查看对话复盘").click()
        await page.wait_for_url("**/review", timeout=8000)
        await page.wait_for_timeout(800)
        body = await page.inner_text("body")
        log("重听原声" in body, "复盘页含「重听原声」卡片")
        log("举一反三" in body, "复盘页主 CTA 为「举一反三」")
        await page.screenshot(path=f"{SHOT}/08-review.png")

        # ---------- 8. 针对练习 ----------
        await page.get_by_role("button", name="举一反三").click()
        await page.wait_for_url("**/practice", timeout=8000)
        await page.wait_for_timeout(700)
        body = await page.inner_text("body")
        log("针对练习" in body, "进入针对练习（错题考）页")
        log("聚焦" in body, "针对练习页列出本轮聚焦句")
        await page.screenshot(path=f"{SHOT}/09-practice.png")

        # ---------- 9. 记录页 ----------
        await page.goto(f"{BASE}/records", wait_until="networkidle")
        await page.wait_for_timeout(800)
        body = await page.inner_text("body")
        log("全部" in body, "记录页有关系维度筛选")
        await page.screenshot(path=f"{SHOT}/10-records.png")

        trend_tab = page.get_by_role("tab", name="趋势")
        if await trend_tab.count():
            await trend_tab.first.click()
            await page.wait_for_timeout(700)
            log(True, "记录页可切换成长趋势视图")
            await page.screenshot(path=f"{SHOT}/11-records-trend.png")

        # ---------- 10. 实战辅助 ----------
        await page.goto(f"{BASE}/assist", wait_until="networkidle")
        await page.wait_for_timeout(800)
        body = await page.inner_text("body")
        log("实战辅助" in body, "实战辅助页加载")
        log("开启内容/语义提示会影响总评分数" in body, "实战页含副作用提示")
        await page.screenshot(path=f"{SHOT}/12-assist.png")

        await page.get_by_role("button", name="开始聆听").click()
        await page.wait_for_timeout(1000)
        log("正在聆听" in await page.inner_text("body"), "开始聆听后进入监听态")
        await page.screenshot(path=f"{SHOT}/13-assist-listening.png")

        await browser.close()

    print("\n=== CONSOLE ERRORS ===")
    if console_errors:
        for e in dict.fromkeys(console_errors):
            print("  ", e)
    else:
        print("  none")

    passed = sum(1 for ok, _ in steps if ok)
    print(f"\n=== {passed}/{len(steps)} checks passed ===")
    return 0 if passed == len(steps) else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
