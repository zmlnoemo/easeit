#!/usr/bin/env python3
"""用 headless Chrome 实测原型各层几何尺寸，并截图核对皮肤是否正确渲染。"""
import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
URL = "http://localhost:8912/index.html"

PROBE = """
<script>
window.addEventListener('load', () => setTimeout(() => {
  const g = (s) => { const e=document.querySelector(s); if(!e) return null;
    const r=e.getBoundingClientRect();
    return {x:Math.round(r.left), y:Math.round(r.top), w:Math.round(r.width), h:Math.round(r.height)}; };
  const out = {
    phone: g('#phone'), screen: g('.screen'), navbar: g('#navbar'),
    tabbar: g('.tabbar'), statusbar: g('.statusbar'),
    skin: g('#mcpSkin'), skinBound: (function(){
      try { return document.getElementById('mcpSkin').contentWindow.__mcpBound; } catch(e){ return 'ERR '+e.message; }
    })(),
    page: g('.page.on'), pageId: (document.querySelector('.page.on')||{}).id,
  };
  const pre=document.createElement('pre'); pre.id='probe'; pre.textContent=JSON.stringify(out);
  document.body.appendChild(pre);
}, 5000));
</script>
"""


def run(html_out=None):
    tmp = pathlib.Path("/tmp/probe_geom.html")
    src = pathlib.Path(URL)
    # 取回 index.html 注入探针
    idx = subprocess.run(["curl", "-s", URL], capture_output=True, text=True).stdout
    tmp.write_text(idx.replace("</body>", PROBE + "</body>"), encoding="utf-8")
    args = [CHROME, "--headless", "--disable-gpu", "--no-sandbox",
            "--window-size=1500,1000", "--virtual-time-budget=30000", "--dump-dom",
            f"file://{tmp}"]
    if html_out:
        args = [CHROME, "--headless", "--disable-gpu", "--no-sandbox",
                "--window-size=1500,1000", "--virtual-time-budget=30000",
                f"--screenshot={html_out}", f"file://{tmp}"]
    r = subprocess.run(args, capture_output=True, text=True, timeout=240)
    if html_out:
        return None
    m = re.search(r'<pre id="probe">(.*?)</pre>', r.stdout, re.S)
    if not m:
        print("探针未返回"); print(r.stdout[-500:]); return None
    return json.loads(m.group(1))


if __name__ == "__main__":
    d = run(sys.argv[1] if len(sys.argv) > 1 else None)
    if d:
        print(json.dumps(d, ensure_ascii=False, indent=1))
