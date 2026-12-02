#!/usr/bin/env python3
"""布局回归检查：确认叠加交互层后，Figma 原生静态节点的坐标完全未变。

做法:
  1. 从 app.html 生成两份副本 —— 一份带 ui.css/ui.js/store.js，一份剥离掉它们。
  2. 在每份中测量全部 .txt/.deco/.asset 的 left/top/width/height。
  3. 逐节点对比，输出差异。

用法: python3 tools/check_layout_regression.py
"""
import json
import os
import re
import subprocess
import sys

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
HERE = os.path.dirname(os.path.abspath(__file__))
GEN = os.path.normpath(os.path.join(HERE, "..", "screens", "generated"))
APP = os.path.join(GEN, "app.html")

PROBE = r"""
<script>
(function(){
  function snap(){
    var out=[];
    document.querySelectorAll('.page').forEach(function(p){
      var key=p.dataset.key;
      p.classList.add('on');
      p.querySelectorAll('.txt,.deco,.asset').forEach(function(e,i){
        var r=e.getBoundingClientRect();
        out.push([key,i,e.className,
          Math.round(r.x*10)/10,Math.round(r.y*10)/10,
          Math.round(r.width*10)/10,Math.round(r.height*10)/10]);
      });
      p.classList.remove('on');
    });
    return out;
  }
  var d=document.createElement('pre');d.id='__SNAP__';
  d.textContent=JSON.stringify(snap());
  document.body.appendChild(d);
})();
</script>
"""


def build(tmpdir, with_ix):
    src = open(APP, encoding="utf-8").read()
    if not with_ix:
        # 剥离交互层：去掉 link/script 标签与对应文件
        src = re.sub(r'<link rel="stylesheet" href="ui\.css">\s*', "", src)
        src = re.sub(r'<script src="(store|ui)\.js"></script>\s*', "", src)
        for name in ("store.js", "ui.js", "ui.css"):
            p = os.path.join(tmpdir, name)
            if os.path.exists(p):
                os.unlink(p)
    src = src.replace("</body>", PROBE + "\n</body>")
    path = os.path.join(tmpdir, "app.html")
    open(path, "w", encoding="utf-8").write(src)
    return path

def measure(path):
    out = subprocess.run(
        [CHROME, "--headless=new", "--disable-gpu", "--no-sandbox",
         "--virtual-time-budget=6000", "--dump-dom", "file://" + path],
        capture_output=True, text=True, timeout=120,
    ).stdout
    i = out.find('id="__SNAP__"')
    if i < 0:
        raise SystemExit("snapshot not found for " + path)
    i = out.find(">", i) + 1
    j = out.find("</pre>", i)
    return json.loads(out[i:j])


def main():
    base = os.path.join(GEN, "__regress__")
    a_dir = os.path.join(base, "base")
    b_dir = os.path.join(base, "with_ix")
    for d in (a_dir, b_dir):
        os.makedirs(d, exist_ok=True)
        for name in ("store.js", "ui.js", "ui.css"):
            s = os.path.join(GEN, name)
            if os.path.exists(s):
                open(os.path.join(d, name), "w", encoding="utf-8").write(open(s, encoding="utf-8").read())

    a_path = build(a_dir, False)
    b_path = build(b_dir, True)

    a = measure(a_path)
    b = measure(b_path)

    if len(a) != len(b):
        print("!! 节点数量不同: base=%d with_ix=%d" % (len(a), len(b)))
    diffs = []
    for x, y in zip(a, b):
        # class 列表可能因为加了交互标记而不同（如 ix-guide-ref），忽略 class 差异，
        # 只比较身份（页/序号/类型）与几何。
        # 节点身份 = (页, 序号, 类型首类)；class 可能被交互层追加标记（如 ix-guide-ref）
        def ident(v):
            return (v[0], v[1], v[2].split()[0])
        if ident(x) != ident(y):
            diffs.append(("identity", x, y))
            continue
        if x[3:] != y[3:]:
            diffs.append(("geometry", x, y))

    by_page = {}
    for kind, x, y in diffs:
        by_page.setdefault(x[0], []).append((kind, x, y))

    if not diffs:
        print("✅ 所有 %d 个 Figma 静态节点坐标完全一致，交互层未影响原有排版。" % len(a))
        return 0

    print("⚠️  %d / %d 个节点坐标发生变化：" % (len(diffs), len(a)))
    for page, items in sorted(by_page.items()):
        print("\n== %s (%d 处) ==" % (page, len(items)))
        for kind, x, y in items[:8]:
            print("  %-9s %-8s %s" % (kind, x[2], "base=%s  ix=%s" % (x[3:], y[3:])))
    return 1


if __name__ == "__main__":
    sys.exit(main())
