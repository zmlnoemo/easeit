#!/usr/bin/env python3
"""测量 MCP 画板中可交互文本/按钮的坐标，用于在原型上叠加透明热区。

在 headless Chrome 里注入脚本，收集所有文本节点的边界盒，
再按文本内容匹配到原型交互（如「进入模拟练习」-> startTrain）。
"""
import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
GEN = ROOT / "screens" / "generated"

PROBE = """
<script>
window.addEventListener('load', () => setTimeout(() => {
  const out=[];
  const root=document.querySelector('#frame');
  if(root){
    // 以根元素左上角为原点归一化（Figma GROUP 节点在画布里带绝对偏移）
    const rb = root.getBoundingClientRect();
    root.querySelectorAll('*').forEach(e=>{
      // 只取叶子文本节点
      const hasText = Array.from(e.childNodes).some(n=>n.nodeType===3 && n.textContent.trim());
      if(!hasText) return;
      const t=e.textContent.trim();
      if(!t) return;
      const r=e.getBoundingClientRect();
      if(r.width<2||r.height<2) return;
      out.push({t:t.slice(0,40), x:Math.round(r.left-rb.left), y:Math.round(r.top-rb.top),
                w:Math.round(r.width), h:Math.round(r.height)});
    });
  }
  const pre=document.createElement('pre'); pre.id='probe'; pre.textContent=JSON.stringify(out);
  document.body.appendChild(pre);
}, 3000));
</script>
"""


def probe(name):
    src = GEN / f"MCP_{name}.html"
    tmp = pathlib.Path(f"/tmp/probe_{name}.html")
    h = src.read_text(encoding="utf-8")
    tmp.write_text(h.replace("</body>", PROBE + "</body>"), encoding="utf-8")
    out = subprocess.run([CHROME, "--headless", "--disable-gpu", "--no-sandbox",
                          "--window-size=393,852", "--virtual-time-budget=25000",
                          "--dump-dom", f"file://{tmp}"],
                         capture_output=True, text=True, timeout=180).stdout
    m = re.search(r'<pre id="probe">(.*?)</pre>', out, re.S)
    if not m:
        return []
    return json.loads(m.group(1))


if __name__ == "__main__":
    names = sys.argv[1:]
    result = {}
    for n in names:
        items = probe(n)
        result[n] = items
        print(f"{n}: {len(items)} 个文本节点")
    (ROOT / "screens" / "mcp_hotspots.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=1))
    print("-> screens/mcp_hotspots.json")
