#!/usr/bin/env python3
"""用 headless Chrome + --dump-dom 检查元素的实际计算位置（通过注入 JS 标记）。"""
import subprocess
from pathlib import Path

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "screens" / "generated" / "app.html"

PROBE = """
<script>
window.addEventListener('load', () => {
  setTimeout(() => {
    const p = document.getElementById('p_home');
    const out = [];
    p.querySelectorAll('.deco,.box,.asset,.txt').forEach(el => {
      const r = el.getBoundingClientRect();
      const st = getComputedStyle(el);
      if (r.top > 440 && r.top < 500) {
        out.push([el.className, Math.round(r.left), Math.round(r.top),
                  Math.round(r.width), Math.round(r.height),
                  st.backgroundColor, st.backgroundImage.slice(0,30),
                  el.textContent.slice(0,10)].join('|'));
      }
    });
    document.title = 'PROBE:' + out.length + ':' + out.slice(0,12).join(' ;; ');
  }, 300);
});
</script>
"""

app = APP.read_text(encoding="utf-8").replace("</body>", PROBE + "</body>")
tmp = ROOT / "screens" / "generated" / "_probe.html"
tmp.write_text(app, encoding="utf-8")

r = subprocess.run([
    CHROME, "--headless", "--disable-gpu", "--no-sandbox",
    "--window-size=1200,1000", "--virtual-time-budget=5000", "--dump-dom",
    "http://127.0.0.1:8901/screens/generated/_probe.html"],
    capture_output=True, timeout=90)
dom = r.stdout.decode("utf-8", "ignore")
import re
m = re.search(r"<title>(.*?)</title>", dom, re.S)
print(m.group(1) if m else "no title")
tmp.unlink(missing_ok=True)
