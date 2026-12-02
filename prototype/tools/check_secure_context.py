#!/usr/bin/env python3
"""检查：浏览器对自签证书的安全上下文判定。

关键问题：Chrome 在证书报错页面下，是否仍然把 origin 视为
"potentially trustworthy"（secure context）？
secure context 才允许 navigator.mediaDevices.getUserMedia。

这里分三档测试：
  A. --ignore-certificate-errors  (完全忽略证书错误)
  B. 不加任何忽略参数，但用 https:// 访问 (会弹证书告警)
  C. http:// (对照组)
"""
import asyncio
import sys

from playwright.async_api import async_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "https://121.4.18.225"

PROBE = """
async () => {
  const out = {
    isSecureContext: window.isSecureContext,
    hasMediaDevices: !!navigator.mediaDevices,
  };
  try {
    const s = await navigator.mediaDevices.getUserMedia({audio:true});
    out.mic = 'OK';
    s.getTracks().forEach(t=>t.stop());
  } catch(e) {
    out.mic = String(e);
  }
  return out;
}
"""


async def probe(p, label, launch_args, ignore_errors):
    browser = await p.chromium.launch(args=launch_args)
    ctx = await browser.new_context(
        viewport={"width": 393, "height": 852},
        permissions=["microphone"],
        ignore_https_errors=ignore_errors,
    )
    page = await ctx.new_page()
    print(f"\n--- {label} ---")
    try:
        await page.goto(f"{BASE}/", wait_until="domcontentloaded", timeout=30000)
        res = await page.evaluate(PROBE)
        print(f"  isSecureContext = {res['isSecureContext']}")
        print(f"  mediaDevices   = {res['hasMediaDevices']}")
        print(f"  getUserMedia   = {res['mic']}")
    except Exception as e:
        print(f"  导航失败: {e}")
    await browser.close()
    return res if "res" in dir() else None


async def main():
    async with async_playwright() as p:
        print("=" * 50)
        print("A. 忽略证书错误 (模拟用户点了'继续访问')")
        await probe(
            p,
            "A. ignore_https_errors=True",
            [
                "--use-fake-ui-for-media-stream",
                "--use-fake-device-for-media-stream",
            ],
            True,
        )

        print("\n" + "=" * 50)
        print("B. 不忽略证书错误 (浏览器会拦截并显示警告页)")
        await probe(
            p,
            "B. 真实浏览器默认行为",
            [
                "--use-fake-ui-for-media-stream",
                "--use-fake-device-for-media-stream",
            ],
            False,
        )

        print("\n" + "=" * 50)
        print("C. HTTP 对照组")
        await probe(
            p,
            "C. http://",
            [
                "--use-fake-ui-for-media-stream",
                "--use-fake-device-for-media-stream",
            ],
            False,
        )


asyncio.run(main())
