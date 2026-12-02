#!/usr/bin/env python3
"""功能冒烟测试：逐页走通 6 段流程，检查关键交互是否真的可用。

用法: python3 smoke_flow.py [base_url]
"""
import sys
import time

from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "https://121.4.18.225"

results = []


def check(name, ok, detail=""):
    results.append((name, ok, detail))
    print(f"{'PASS' if ok else 'FAIL'}  {name}  {detail}")


def run():
    with sync_playwright() as p:
        browser = p.chromium.launch(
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
        page.on("pageerror", lambda e: errors.append(str(e)[:160]))
        page.on("console", lambda m: errors.append(f"console.{m.type}: {m.text[:160]}")
                if m.type == "error" else None)

        # ---------- P0 首页 ----------
        page.goto(f"{BASE}/", wait_until="networkidle")
        page.wait_for_timeout(1500)
        check("首页加载", "你好" in page.content())
        check("状态栏存在", page.locator(".status-bar").count() > 0)
        check("入口卡-实战辅助", page.locator("button[aria-label='实战辅助']").count() > 0)
        check("入口卡-模拟训练", page.locator("button[aria-label='模拟训练']").count() > 0)
        check("关系chip", page.locator("button[aria-label^='选择对话对象']").count() >= 4)

        # ---------- P1 设置页 ----------
        page.click("button[aria-label='模拟训练']")
        page.wait_for_timeout(1200)
        check("进入设置页", "/setup" in page.url, page.url)
        setup_text = page.inner_text("body")
        check("设置页有场景选择", len(setup_text) > 50)
        # 找到一个可点击的"开始"按钮
        start = page.locator("button:has-text('开始'), button:has-text('进入'), button:has-text('确认')")
        check("设置页有开始按钮", start.count() > 0, f"count={start.count()}")

        # ---------- P2 训练页 ----------
        if start.count() > 0:
            start.first.click()
            page.wait_for_timeout(2000)
            check("进入训练页", "/train" in page.url, page.url)
            train_text = page.inner_text("body")
            check("训练页有对话内容", len(train_text) > 40)
            # 输入框
            ta = page.locator("textarea")
            inp = page.locator("input[type=text]")
            check("训练页有输入框", ta.count() > 0 or inp.count() > 0)

        # ---------- P3 报告页 ----------
        page.goto(f"{BASE}/report", wait_until="networkidle")
        page.wait_for_timeout(2500)
        rep = page.inner_text("body")
        check("报告页加载", "评估报告" in rep or "报告" in rep)
        check("报告页有五维", all(k in rep for k in ["主张", "沟通", "控制", "合作", "共情"]),
              "维度缺失")

        # ---------- P4 复盘页 ----------
        page.goto(f"{BASE}/review", wait_until="networkidle")
        page.wait_for_timeout(2000)
        rev = page.inner_text("body")
        check("复盘页加载", len(rev) > 30)
        check("复盘页有建议", "建议" in rev or "分析" in rev or "总结" in rev)

        # ---------- P5 举一反三 ----------
        page.goto(f"{BASE}/practice", wait_until="networkidle")
        page.wait_for_timeout(2000)
        pra = page.inner_text("body")
        check("举一反三页加载", len(pra) > 30)

        # ---------- P6 记录页 ----------
        page.goto(f"{BASE}/records", wait_until="networkidle")
        page.wait_for_timeout(2000)
        rec = page.inner_text("body")
        check("记录页加载", len(rec) > 30)
        check("记录页有记录条目", rec.count("\n") > 3)

        # ---------- 实战辅助 ----------
        page.goto(f"{BASE}/assist", wait_until="networkidle")
        page.wait_for_timeout(2000)
        ass = page.inner_text("body")
        check("实战辅助页加载", len(ass) > 30)

        # ---------- 语音能力探测 ----------
        page.goto(f"{BASE}/", wait_until="networkidle")
        page.wait_for_timeout(800)
        voice = page.evaluate("""async () => {
          const r = {secure: window.isSecureContext,
                     tts: 'speechSynthesis' in window,
                     stt: !!(window.SpeechRecognition||window.webkitSpeechRecognition),
                     media: !!(navigator.mediaDevices&&navigator.mediaDevices.getUserMedia)};
          try { const s = await navigator.mediaDevices.getUserMedia({audio:true});
                r.rec = 'OK'; s.getTracks().forEach(t=>t.stop());
          } catch(e){ r.rec = 'FAIL:'+e.message; }
          try { const u = new SpeechSynthesisUtterance('测试'); u.volume=0;
                speechSynthesis.speak(u); r.ttsSpeak='OK';
          } catch(e){ r.ttsSpeak='FAIL:'+e.message; }
          return r; }""")
        check("安全上下文", voice["secure"])
        check("TTS 可用", voice["tts"] and voice.get("ttsSpeak") == "OK")
        check("麦克风可用", voice.get("rec", "").startswith("OK"), voice.get("rec", ""))
        check("STT API 存在", voice["stt"], "语音识别需 Chrome/Edge")

        check("无 JS 运行时错误", not errors, "; ".join(errors[:3]))
        browser.close()

    print("\n" + "=" * 50)
    passed = sum(1 for _, ok, _ in results if ok)
    print(f"结果: {passed}/{len(results)} 通过")
    for n, ok, d in results:
        if not ok:
            print(f"  FAIL: {n} {d}")
    return passed == len(results)


if __name__ == "__main__":
    run()
