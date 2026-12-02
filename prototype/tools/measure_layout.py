#!/usr/bin/env python3
"""测量 app.html 中 Figma 静态节点与交互层控件的实际位置，定位排版冲突。
做法: 在 app.html 的副本末尾注入探针脚本，用 headless Chrome --dump-dom 读取结果。
用法: python3 tools/measure_layout.py [page_key ...]
"""
import json
import os
import subprocess
import sys
import tempfile

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
APP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "screens", "generated", "app.html")

PROBE = r"""
<script>
(function(){
  function rects(sel){
    return Array.from(document.querySelectorAll(sel)).map(function(e){
      var r=e.getBoundingClientRect();
      return {txt:(e.textContent||'').trim().slice(0,20),
              x:Math.round(r.x),y:Math.round(r.y),
              w:Math.round(r.width),h:Math.round(r.height)};
    });
  }
  var keys = %KEYS%;
  var out={};
  function collect(){
  keys.forEach(function(k){
    var p=document.getElementById('p_'+k);
    if(!p){out[k]=null;return;}
    // 激活该页以便测量（临时切到 on，随后复原）
    var prev=[];
    document.querySelectorAll('.page').forEach(function(x){
      if(x.classList.contains('on')){prev.push(x); x.classList.remove('on');}
    });
    p.classList.add('on');
    out[k]={
      staticTxt: rects('#p_'+k+' .txt').slice(0,50),
      ixBoxes: Array.from(p.querySelectorAll('.ix > *, .ix-chiphit, .ix-relhit, .ix-relmore, .ix-utag, .ix-guide-h, .ix-toggle-hit, .ix-pause, .ix-play, .ix-track, .ix-composer, .ix-p1a-form, .ix-radar, .ix-advice, .ix-report-cta, .ix-focus-list')).map(function(e){
        var r=e.getBoundingClientRect();
        return {cls:String(e.className).slice(0,40),x:Math.round(r.x),y:Math.round(r.y),
                w:Math.round(r.width),h:Math.round(r.height)};
      })
    };
    p.classList.remove('on');
    prev.forEach(function(x){x.classList.add('on');});
  });
  }
  // 等待 boot() 注入交互层
  var tries=0;
  (function wait(){
    if (document.querySelectorAll('.ix').length >= 4 || tries++ > 100) {
      collect();
      var d=document.createElement('pre');d.id='__PROBE__';
      d.textContent=JSON.stringify(out);
      document.body.appendChild(d);
    } else setTimeout(wait, 20);
  })();
})();
</script>
"""


def main():
    keys = sys.argv[1:] or ["home", "custom_select2", "practice", "report", "review_suggest1", "transfer"]
    src = open(APP, encoding="utf-8").read()
    probe = PROBE.replace("%KEYS%", json.dumps(keys))
    src = src.replace("</body>", probe + "\n</body>")

    tmpdir = os.path.join(os.path.dirname(APP), "__probe__")
    os.makedirs(tmpdir, exist_ok=True)
    tmp_path = os.path.join(tmpdir, "app_probe.html")
    # 复制同级资源，保证相对路径可用
    for name in ("store.js", "ui.js", "ui.css"):
        src_rel = os.path.join(os.path.dirname(APP), name)
        dst_rel = os.path.join(tmpdir, name)
        if os.path.exists(src_rel):
            open(dst_rel, "w", encoding="utf-8").write(open(src_rel, encoding="utf-8").read())
    open(tmp_path, "w", encoding="utf-8").write(src)

    try:
        out = subprocess.run(
            [CHROME, "--headless=new", "--disable-gpu", "--no-sandbox",
             "--virtual-time-budget=6000", "--dump-dom",
             "file://" + tmp_path],
            capture_output=True, text=True, timeout=90,
        ).stdout
    finally:
        pass

    start = out.find('id="__PROBE__"')
    if start < 0:
        print("probe not found", file=sys.stderr)
        print(out[:1200], file=sys.stderr)
        return 1
    start = out.find(">", start) + 1
    end = out.find("</pre>", start)
    data = json.loads(out[start:end])
    print(json.dumps(data, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
