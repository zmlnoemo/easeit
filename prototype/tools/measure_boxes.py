#!/usr/bin/env python3
"""测量 app.html 中关键容器（.device/.screen/.page）与内容元素的实际盒子。
用法: python3 tools/measure_boxes.py
"""
import json
import os
import subprocess
import sys

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
APP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "screens", "generated", "app.html")

PROBE = r"""
<script>
window.__ERRS__=[];
window.__LOG__=[];
window.addEventListener('error',function(e){window.__ERRS__.push(String(e.message)+' @ '+e.filename+':'+e.lineno);});
var _ce=console.error; console.error=function(){window.__LOG__.push('ERR '+Array.prototype.join.call(arguments,' ')); _ce.apply(console,arguments);};
var _cl=console.log; console.log=function(){window.__LOG__.push('LOG '+Array.prototype.join.call(arguments,' ')); _cl.apply(console,arguments);};
</script>
<script>
(function(){
  function box(e){
    if(!e) return null;
    var r=e.getBoundingClientRect();
    var cs=getComputedStyle(e);
    return {tag:e.tagName, cls:String(e.className).slice(0,40),
            x:Math.round(r.x),y:Math.round(r.y),
            w:Math.round(r.width),h:Math.round(r.height),
            pos:cs.position, disp:cs.display,
            ovf:cs.overflow, inset:[cs.top,cs.right,cs.bottom,cs.left].join(',')};
  }
  var out={
    errors: window.__ERRS__,
    logs: window.__LOG__.slice(-30),
    hasStore: typeof window.EaseitStore,
    hasUI: typeof window.EaseitUI,
    device: box(document.querySelector('.device')),
    screen: box(document.getElementById('screen')),
    page_home: box(document.getElementById('p_home')),
    body: box(document.body),
    firstDeco: box(document.querySelector('#p_home .deco')),
    ixHome: box(document.querySelector('#p_home .ix')),
    ixCount: document.querySelectorAll('.ix').length,
    scrollH: document.documentElement.scrollHeight,
    bodyH: document.body.scrollHeight
  };
  var d=document.createElement('pre');d.id='__PROBE__';
  d.textContent=JSON.stringify(out);
  document.body.appendChild(d);
})();
</script>
"""


def main():
    src = open(APP, encoding="utf-8").read()
    src = src.replace("</body>", PROBE + "\n</body>")
    tmpdir = os.path.join(os.path.dirname(APP), "__probe__")
    os.makedirs(tmpdir, exist_ok=True)
    tmp_path = os.path.join(tmpdir, "app_probe.html")
    for name in ("store.js", "ui.js", "ui.css"):
        s = os.path.join(os.path.dirname(APP), name)
        if os.path.exists(s):
            open(os.path.join(tmpdir, name), "w", encoding="utf-8").write(open(s, encoding="utf-8").read())
    open(tmp_path, "w", encoding="utf-8").write(src)

    out = subprocess.run(
        [CHROME, "--headless=new", "--disable-gpu", "--no-sandbox",
         "--virtual-time-budget=6000", "--dump-dom", "file://" + tmp_path],
        capture_output=True, text=True, timeout=90,
    ).stdout

    start = out.find('id="__PROBE__"')
    if start < 0:
        print("probe not found", file=sys.stderr)
        return 1
    start = out.find(">", start) + 1
    end = out.find("</pre>", start)
    print(json.dumps(json.loads(out[start:end]), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
