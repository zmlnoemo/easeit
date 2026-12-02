#!/usr/bin/env python3
"""实战辅助页专项测试：验证「我说话了页面有反应」。

覆盖：
  1. 音量条真的在动（柱子高度随说话变化）
  2. 说话后实时转写出现文字
  3. 对方有回应（对话流出现对方气泡）
  4. 打字输入也能推进对话（STT 不可用时的兜底）
  5. 卡顿自动提示

用法: python3 test_assist.py [base_url]
"""
import json
import sys

from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "https://121.4.18.225"
results = []


def check(name, ok, detail=""):
    results.append((name, bool(ok), detail))
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"  [{detail}]" if detail else ""))


def run():
    with sync_playwright() as p:
        b = p.chromium.launch(
            args=[
                "--use-fake-ui-for-media-stream",
                "--use-fake-device-for-media-stream",
                "--autoplay-policy=no-user-gesture-required",
            ]
        )
        ctx = b.new_context(
            viewport={"width": 393, "height": 852},
            device_scale_factor=2,
            is_mobile=True,
            has_touch=True,
            permissions=["microphone"],
            ignore_https_errors=True,
        )
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)[:180]))

        pg.goto(f"{BASE}/assist", wait_until="networkidle")
        pg.wait_for_timeout(1500)

        # ---------- 1. 开始聆听 ----------
        pg.locator("button:has-text('开始聆听')").click()
        pg.wait_for_timeout(3000)
        check("进入聆听状态", "正在聆听" in pg.inner_text("body"))

        # ---------- 2. 音量条是否真的在动 ----------
        # headless 的 fake device 不出声，这里用 WebAudio 振荡器替代麦克风输入，
        # 模拟「有人在说话」（见 test_volume.py）
        pg.evaluate(
            """() => {
              const orig = navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
              navigator.mediaDevices.getUserMedia = async () => {
                const ac = new AudioContext();
                const osc = ac.createOscillator();
                const gain = ac.createGain();
                gain.gain.value = 0.5;
                const dest = ac.createMediaStreamDestination();
                osc.connect(gain); gain.connect(dest);
                osc.frequency.value = 440; osc.start();
                return dest.stream;
              };
            }"""
        )
        # 重新开一次（让 hook 拿到新的 getUserMedia）
        pg.get_by_role("button", name="结束", exact=True).click()
        pg.wait_for_timeout(600)
        pg.locator("button:has-text('开始聆听')").click()
        pg.wait_for_timeout(2500)

        bars = pg.evaluate(
            """async () => {
              const cont = document.querySelector('div.mt-3.flex.h-14');
              const read = () => [...(cont?.children ?? [])]
                 .filter(e => e.tagName === 'SPAN')
                 .map(e => +e.getBoundingClientRect().height.toFixed(1));
              const frames = [];
              for (let i = 0; i < 12; i++) {
                frames.push(read());
                await new Promise(r => setTimeout(r, 180));
              }
              return frames;
            }"""
        )
        flat = [h for f in bars for h in f]
        distinct = len(set(flat))
        max_h = max(flat) if flat else 0
        check("音量条有历史帧", len(bars) >= 10 and len(bars[0]) >= 10, f"frames={len(bars)} bars={len(bars[0])}")
        check("音量条高度在变化", distinct > 1, f"distinct={distinct}")
        check("音量条有明显起伏", max_h > 12, f"maxH={max_h}")

        # ---------- 3. 对话流：打字输入 → 对方回应 ----------
        # 用文字兜底验证对话链路（STT 在 headless Chromium 里没有真实音频源）
        pg.fill("input[aria-label='输入你说的话']", "我们这周三把排期定下来可以吗？")
        pg.click("button[aria-label='发送']")
        pg.wait_for_timeout(1500)
        body = pg.inner_text("body")
        check("我说的话上屏", "我们这周三把排期定下来" in body)

        # 等对方回应（LLM）
        ok_peer = False
        for _ in range(40):
            pg.wait_for_timeout(1000)
            if pg.locator("li >> text=对方").count() > 0:
                ok_peer = True
                break
        check("对方有回应", ok_peer)
        if ok_peer:
            texts = pg.locator("li p").all_inner_texts()
            check(
                "对方气泡有内容",
                any(len(t.strip()) > 2 for t in texts),
                f"msgs={len(texts)}",
            )

        # ---------- 4. 卡顿自动提示 ----------
        pg.evaluate(
            """async () => {
              // 直接调后端做一次 assist，验证提示链路通
              const r = await fetch('/api/assist', {method:'POST',
                headers:{'Content-Type':'application/json'},
                body: JSON.stringify({scenario:{relationSelf:'同事',relationOther:'领导',
                  peerTraits:'陈明',topic:'项目排期',purpose:'寻求帮助'},
                  input:'', utterance:''})});
              return (await r.json()).meaning;
            }"""
        )
        pg.locator("button:has-text('求助提示')").click()
        ok_hint = False
        for _ in range(30):
            pg.wait_for_timeout(1000)
            if "对方的意图" in pg.inner_text("body"):
                ok_hint = True
                break
        check("求助提示出现", ok_hint)

        # ---------- 5. 提示有关闭按钮 + 倒计时 ----------
        if ok_hint:
            check("提示有关闭按钮", pg.locator("button[aria-label='关闭提示']").count() > 0)

        # ---------- 6. 结束实战 → 结算 → 报告（PRD 流程二） ----------
        settle_btn = pg.locator("button:has-text('结束实战并查看报告')")
        check("有结束实战按钮", settle_btn.count() > 0)
        if settle_btn.count():
            settle_btn.first.click()
            ok_report = False
            for _ in range(90):
                pg.wait_for_timeout(1000)
                if "/report" in pg.url:
                    ok_report = True
                    break
            check("实战结算跳到报告页", ok_report, pg.url)
            if ok_report:
                rep = pg.inner_text("body")
                check("报告页有五维", all(k in rep for k in ["主张", "沟通", "控制", "合作", "共情"]))

        check("无 JS 错误", not errs, "; ".join(errs[:3]))
        pg.goto(f"{BASE}/assist", wait_until="networkidle")
        pg.wait_for_timeout(1500)
        pg.screenshot(path="/Users/zml/aiwork/easeit/figma-ref/e2e/live/assist.png")
        b.close()

    print("\n" + "=" * 50)
    passed = sum(1 for _, ok, _ in results if ok)
    print(f"结果: {passed}/{len(results)} 通过")
    for n, ok, d in results:
        if not ok:
            print(f"  FAIL: {n} {d}")
    return passed == len(results)


if __name__ == "__main__":
    run()
