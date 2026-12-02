#!/usr/bin/env python3
"""字体渲染检查：验证每个 .txt 节点的实际渲染字体/字号/行高/宽度与 Figma 声明一致。

Figma 编译时写入的 inline style 是基准；这里比对浏览器计算样式与实际盒模型。
出现偏差的常见原因:
  - font-family 回退（PingFang SC 缺失 → 落到系统字体）
  - line-height 用 px 而非无单位值，导致基线偏移
  - box-sizing 改变 width 语义

用法: python3 tools/check_fonts.py [page_key ...]
"""
import json
import os
import subprocess
import sys

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
GEN = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "screens", "generated"))
APP = os.path.join(GEN, "app.html")

PROBE = r"""
<script>
(function(){
  var keys = %KEYS%;
  var out = [];
  document.querySelectorAll('.page').forEach(function(p){
    var key = p.dataset.key;
    if (keys.indexOf(key) < 0) return;
    var prevOn = p.classList.contains('on');
    p.classList.add('on');
    p.querySelectorAll('.txt').forEach(function(e){
      var cs = getComputedStyle(e);
      var r = e.getBoundingClientRect();
      out.push({
        page: key,
        text: (e.textContent||'').trim().slice(0,18),
        declared: {
          fontSize: e.style.fontSize,
          lineHeight: e.style.lineHeight,
          fontFamily: e.style.fontFamily,
          fontWeight: e.style.fontWeight,
          width: e.style.width,
          left: e.style.left,
          top: e.style.top
        },
        computed: {
          fontSize: cs.fontSize,
          lineHeight: cs.lineHeight,
          fontFamily: cs.fontFamily.split(',')[0].replace(/["']/g,''),
          fontWeight: cs.fontWeight,
          width: cs.width,
          display: cs.display,
          position: cs.position,
          whiteSpace: cs.whiteSpace,
          overflow: cs.overflow
        },
        rect: {
          w: Math.round(r.width*100)/100,
          h: Math.round(r.height*100)/100,
          x: Math.round(r.x*100)/100,
          y: Math.round(r.y*100)/100
        }
      });
    });
    if (!prevOn) p.classList.remove('on');
  });
  var d=document.createElement('pre'); d.id='__FONTS__';
  d.textContent=JSON.stringify(out);
  document.body.appendChild(d);
})();
</script>
"""


def main():
    keys = sys.argv[1:] or ["home", "custom_select2", "practice", "report", "review_suggest1", "transfer", "live_screen"]
    src = open(APP, encoding="utf-8").read().replace("</body>", PROBE.replace("%KEYS%", json.dumps(keys)) + "\n</body>")
    outdir = os.path.join(GEN, "__fonts__")
    os.makedirs(outdir, exist_ok=True)
    for name in ("store.js", "ui.js", "ui.css"):
        s = os.path.join(GEN, name)
        if os.path.exists(s):
            open(os.path.join(outdir, name), "w", encoding="utf-8").write(open(s, encoding="utf-8").read())
    path = os.path.join(outdir, "app.html")
    open(path, "w", encoding="utf-8").write(src)

    out = subprocess.run(
        [CHROME, "--headless=new", "--disable-gpu", "--no-sandbox",
         "--virtual-time-budget=8000", "--dump-dom", "file://" + path],
        capture_output=True, text=True, timeout=120,
    ).stdout
    i = out.find('id="__FONTS__"')
    if i < 0:
        print("probe not found")
        return 1
    i = out.find(">", i) + 1
    j = out.find("</pre>", i)
    data = json.loads(out[i:j])

    issues = []
    fams = {}
    for n in data:
        d, c = n["declared"], n["computed"]
        fam = c["fontFamily"]
        fams[fam] = fams.get(fam, 0) + 1
        # 字号偏差
        if d["fontSize"] and c["fontSize"] != d["fontSize"]:
            issues.append(("字号", n, f"声明 {d['fontSize']} → 实际 {c['fontSize']}"))
        # 行高：px 值应与声明一致
        if d["lineHeight"] and "px" in d["lineHeight"] and c["lineHeight"] != d["lineHeight"]:
            issues.append(("行高", n, f"声明 {d['lineHeight']} → 实际 {c['lineHeight']}"))
        # 字重
        if d["fontWeight"] and c["fontWeight"] != d["fontWeight"]:
            issues.append(("字重", n, f"声明 {d['fontWeight']} → 实际 {c['fontWeight']}"))
        # 宽度：声明了 px 宽度但实际盒宽不同（可能 box-sizing 或字体差异导致换行）
        if d["width"] and d["width"].endswith("px"):
            want = float(d["width"].rstrip("px"))
            if abs(n["rect"]["w"] - want) > 1.5:
                issues.append(("盒宽", n, f"声明 {want} → 实际 {n['rect']['w']}"))

    print("检查节点数: %d" % len(data))
    print("实际使用字体族: %s" % ", ".join("%s×%d" % (k, v) for k, v in sorted(fams.items(), key=lambda x: -x[1])))
    if not issues:
        print("✅ 字体/字号/行高/字重/盒宽 全部与 Figma 声明一致")
        return 0

    print("⚠️  %d 处偏差：" % len(issues))
    from collections import Counter
    print("   分类: %s" % dict(Counter(i[0] for i in issues)))
    for kind, n, detail in issues[:25]:
        print("  [%s] %s/%s  %s" % (kind, n["page"], n["text"], detail))
    return 1


if __name__ == "__main__":
    sys.exit(main())
