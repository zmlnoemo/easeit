#!/usr/bin/env python3
"""验证音量条对真实音频输入有反应。

headless Chromium 的 fake device 不出声，所以这里用 WebAudio 振荡器
替代麦克风输入，模拟「有人在说话」。

用法: python3 test_volume.py [base_url]
"""
import json
import sys

from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "https://121.4.18.225"

# 替换 getUserMedia，返回一段真实的振荡音（模拟说话）
AUDIO_INJECT = """
const orig = navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
navigator.mediaDevices.getUserMedia = async () => {
  const ac = new AudioContext();
  const osc = ac.createOscillator();
  const gain = ac.createGain();
  gain.gain.value = 0.5;
  const dest = ac.createMediaStreamDestination();
  osc.connect(gain); gain.connect(dest);
  osc.frequency.value = 440;
  osc.start();
  return dest.stream;
};
"""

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
        permissions=["microphone"],
        ignore_https_errors=True,
    )
    ctx.add_init_script(AUDIO_INJECT)
    pg = ctx.new_page()
    pg.goto(f"{BASE}/assist", wait_until="networkidle")
    pg.wait_for_timeout(1200)
    pg.locator("button:has-text('开始聆听')").click()
    pg.wait_for_timeout(3000)

    r = pg.evaluate(
        """async () => {
          const cont = document.querySelector('div.mt-3.flex.h-14');
          const read = () => [...(cont?.children ?? [])]
            .map(e => +e.getBoundingClientRect().height.toFixed(1));
          const frames = [];
          for (let i = 0; i < 12; i++) {
            frames.push(read());
            await new Promise(r => setTimeout(r, 200));
          }
          const flat = frames.flat();
          return {
            barCount: cont ? cont.children.length : 0,
            distinct: new Set(flat).size,
            max: Math.max(...flat),
            min: Math.min(...flat),
            sample: frames[6],
          };
        }"""
    )
    print(json.dumps(r, ensure_ascii=False, indent=1))
    print("\n结论:", "PASS 音量条有反应" if r["distinct"] > 1 and r["max"] > 12 else "FAIL 音量条仍是死的")
    b.close()
