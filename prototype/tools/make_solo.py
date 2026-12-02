#!/usr/bin/env python3
"""生成纯手机屏幕的对照页（用于像素比对），避免设备边框/侧栏干扰。"""
import re
import subprocess
import sys
from pathlib import Path

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "screens" / "generated" / "app.html"
SOLO = ROOT / "screens" / "generated" / "_solo.html"
SHOT = ROOT / "screens" / "verify" / "_solo.png"

EXTRA_CSS = """
<style id="solo-override">
html,body{background:#fff!important;margin:0!important;padding:0!important;
 display:block!important;overflow:hidden!important;width:393px!important;height:852px!important}
body>aside{display:none!important}
.device{position:absolute!important;left:0!important;top:0!important;margin:0!important;
 width:393px!important;height:852px!important;border:none!important;border-radius:0!important;
 box-shadow:none!important;background:#fff!important}
.device::before{display:none!important}
.notch{display:none!important}
.screen{border-radius:0!important}
.toast{display:none!important}
</style>
"""


def main():
    app = APP.read_text(encoding="utf-8")
    # 只注入覆盖样式，不改 DOM
    app = app.replace("</head>", EXTRA_CSS + "</head>")
    SOLO.write_text(app, encoding="utf-8")

    subprocess.run([
        CHROME, "--headless", "--disable-gpu", "--no-sandbox", "--hide-scrollbars",
        "--force-device-scale-factor=1", "--window-size=393,852",
        "--virtual-time-budget=5000", f"--screenshot={SHOT}",
        "http://127.0.0.1:8901/screens/generated/_solo.html"],
        capture_output=True, timeout=90)
    print("shot:", SHOT.exists(), SHOT.stat().st_size if SHOT.exists() else 0)


if __name__ == "__main__":
    main()
