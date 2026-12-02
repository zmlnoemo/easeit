#!/usr/bin/env python3
"""端到端验证语音功能：TTS 朗读、语音输入、录音回放、实时音量。

用 Playwright + fake media stream 注入，模拟麦克风输入。
"""
import asyncio
import sys

from playwright.async_api import async_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://121.4.18.225"

RESULTS = []


def check(name, ok, detail=""):
    RESULTS.append((name, ok, detail))
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f" — {detail}" if detail else ""))


async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(
            args=[
                "--use-fake-ui-for-media-stream",
                "--use-fake-device-for-media-stream",
                "--autoplay-policy=no-user-gesture-required",
            ]
        )
        ctx = await browser.new_context(
            viewport={"width": 393, "height": 852},
            device_scale_factor=2,
            is_mobile=True,
            has_touch=True,
            permissions=["microphone"],
            ignore_https_errors=True,
        )
        page = await ctx.new_page()
        page.on(
            "console",
            lambda m: print(f"    [console:{m.type}] {m.text}") if m.type == "error" else None,
        )
        page.on("pageerror", lambda e: print(f"    [pageerror] {e}"))

        # ---------- 1. TTS 能力检测 ----------
        print("\n=== 1. TTS 朗读 ===")
        await page.goto(f"{BASE}/train", wait_until="networkidle")
        await page.wait_for_timeout(1500)

        tts_supported = await page.evaluate("'speechSynthesis' in window")
        check("浏览器支持 speechSynthesis", tts_supported)

        read_btns = await page.locator("button[aria-label='朗读这条消息']").count()
        check("训练页有朗读按钮", read_btns > 0, f"count={read_btns}")

        if read_btns:
            # 在构造点拦截，比替换 speak 更可靠
            await page.evaluate(
                """
                window.__spoken = [];
                const Orig = window.SpeechSynthesisUtterance;
                window.SpeechSynthesisUtterance = function(text, ...rest) {
                  const u = new Orig(text, ...rest);
                  window.__spoken.push(text);
                  return u;
                };
                window.SpeechSynthesisUtterance.prototype = Orig.prototype;
                """
            )
            await page.locator("button[aria-label='朗读这条消息']").first.click()
            await page.wait_for_timeout(800)
            spoken = await page.evaluate("window.__spoken")
            check(
                "点击后创建 SpeechSynthesisUtterance",
                len(spoken) > 0,
                f"spoken={spoken[:1]}",
            )

        # ---------- 2. 语音输入按钮 ----------
        print("\n=== 2. 语音输入 (STT) ===")
        mic = await page.locator("button[aria-label='语音输入']").count()
        check("训练页有语音输入按钮", mic > 0, f"count={mic}")

        sr_supported = await page.evaluate(
            "!!(window.SpeechRecognition || window.webkitSpeechRecognition)"
        )
        check("浏览器支持 SpeechRecognition", sr_supported)

        # ---------- 3. 录音回放 ----------
        print("\n=== 3. 录音 + 回放 ===")
        rec_err = await page.evaluate(
            """
            async () => {
              try {
                const s = await navigator.mediaDevices.getUserMedia({audio:true});
                const mr = new MediaRecorder(s);
                const chunks = [];
                mr.ondataavailable = e => chunks.push(e.data);
                await new Promise(r => { mr.onstop = r; mr.start(); setTimeout(()=>mr.stop(), 600); });
                const blob = new Blob(chunks, {type: mr.mimeType});
                s.getTracks().forEach(t=>t.stop());
                return {ok: true, size: blob.size};
              } catch(e) { return {ok:false, err: String(e)}; }
            }
            """
        )
        check(
            "MediaRecorder 可录音",
            rec_err.get("ok"),
            f"size={rec_err.get('size')} err={rec_err.get('err','')}",
        )

        # ---------- 4. 实时音量 ----------
        print("\n=== 4. 实时音量 (getUserMedia + Analyser) ===")
        mic_test = await page.evaluate(
            """
            async () => {
              try {
                const s = await navigator.mediaDevices.getUserMedia({audio:true});
                const ctx = new AudioContext();
                const src = ctx.createMediaStreamSource(s);
                const an = ctx.createAnalyser();
                an.fftSize = 512;
                src.connect(an);
                const buf = new Uint8Array(an.frequencyBinCount);
                an.getByteFrequencyData(buf);
                let sum=0; for(let i=0;i<buf.length;i++) sum+=buf[i]*buf[i];
                const rms = Math.sqrt(sum/buf.length)/255;
                s.getTracks().forEach(t=>t.stop());
                await ctx.close();
                return {ok:true, rms};
              } catch(e) { return {ok:false, err:String(e)}; }
            }
            """
        )
        check(
            "麦克风音量可读取",
            mic_test.get("ok"),
            f"rms={mic_test.get('rms',0):.4f} err={mic_test.get('err','')}",
        )

        # ---------- 5. 辅助页音量条 ----------
        print("\n=== 5. 辅助页实时音量条 ===")
        await page.goto(f"{BASE}/assist", wait_until="networkidle")
        await page.wait_for_timeout(1000)
        sw = await page.locator("button[role='switch'][aria-label='打开麦克风']").count()
        check("辅助页有麦克风开关", sw > 0, f"count={sw}")
        if sw:
            await page.locator("button[role='switch'][aria-label='打开麦克风']").first.click()
            await page.wait_for_timeout(2500)
            bars = await page.locator("section .bg-primary-light").count()
            check("音量条已渲染", bars > 0, f"bars={bars}")

        # ---------- 6. 复盘页回放 UI ----------
        print("\n=== 6. 复盘页回放 ===")
        await page.goto(f"{BASE}/review", wait_until="networkidle")
        await page.wait_for_timeout(1000)
        has_replay = await page.locator("text=重听原声").count()
        check("复盘页有重听原声区块", has_replay > 0)
        play_btns = await page.locator("button[aria-label^='播放第']").count()
        check("有可播放的录音片段", play_btns > 0, f"count={play_btns}")

        # ---------- 7. Figma 结构校验 ----------
        print("\n=== 7. Figma 结构校验 ===")
        await page.goto(f"{BASE}/", wait_until="networkidle")
        await page.wait_for_timeout(1000)
        for label, sel in [
            ("复盘解析区块", "text=复盘解析"),
            ("相关介绍区块", "text=相关介绍"),
            ("实战辅助入口", "button[aria-label='实战辅助']"),
            ("模拟训练入口", "button[aria-label='模拟训练']"),
            ("关系 chip", "button[aria-label^='选择对话对象']"),
            ("介绍卡", "text=神经多样性指南"),
        ]:
            n = await page.locator(sel).count()
            check(f"首页含 {label}", n > 0, f"count={n}")

        await browser.close()

    print("\n" + "=" * 52)
    passed = sum(1 for _, ok, _ in RESULTS if ok)
    print(f"结果：{passed}/{len(RESULTS)} 通过")
    for name, ok, detail in RESULTS:
        if not ok:
            print(f"  FAIL: {name} {detail}")
    return 0 if passed == len(RESULTS) else 1


sys.exit(asyncio.run(main()))
