#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
交互层与 Figma 静态节点的视觉碰撞检查。

背景：
  原型采用「原地增强（in-place enhancement）」策略——在 Figma 编译出的静态
  DOM 之上叠加透明热区与轻量控件，任何新增控件都不得遮挡既有文本。

检查项：
  1. 交互层新增控件的包围盒不得与 .txt 文本节点发生有效碰撞（面积阈值）。
  2. 交互层不得整体改变任何 .txt 节点的坐标（由 check_layout_regression.py 覆盖）。

碰撞判定：
  只统计「文字墨迹区域」而非 CSS 盒高 —— Figma 文本节点常带较大的 line-height
  留白，盒相交不代表视觉上真的盖住了字。因此对每个文本节点，用 canvas
  measureText 量出真实 ascent/descent，缩小到墨迹带再计算交叠面积。

用法：
  python3 tools/check_overlap.py
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
GEN = os.path.normpath(os.path.join(HERE, "..", "screens", "generated"))
APP = os.path.join(GEN, "app.html")
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

# 参与碰撞检测的交互层控件（按选择器）
OVERLAY_SELECTORS = [
    ".ix-scene-btn", ".ix-gear-btn", ".ix-sidefx", ".ix-composer",
    ".ix-toggle", ".ix-pause", ".ix-mood", ".ix-mood-inline", ".ix-mood-track",
    ".ix-utag", ".ix-relhit", ".ix-chiphit", ".ix-scene-pop", ".ix-rel-filter",
    ".ix-curve", ".ix-legend", ".ix-advice", ".ix-mood-step",
]

# 允许与交互控件重叠的节点（本身是装饰/背景或被刻意升级的节点）
ALLOW_OVERLAP_TEXT = {
    "暂停",  # 被 .ix-pause 原地升级
    "继续",
}

# 透明热区：本身不可见，包裹 Figma 文本是设计意图，不算碰撞
TRANSPARENT_SELECTORS = {
    ".ix-chiphit", ".ix-relhit", ".ix-toggle-hit", ".ix-utag",
}

# 原地升级类控件：其定位与被替换的 Figma 节点重合是设计意图
UPGRADE_SELECTORS = {
    ".ix-pause": ["暂停", "继续"],
    ".ix-rel-filter": ["朋友", "同学", "同事", "亲友", "领导", "上司", "更多"],
}

# 有效碰撞面积阈值（px²）
AREA_THRESHOLD = 12.0

HARNESS = r"""
<script>
document.addEventListener('DOMContentLoaded', function () {
  // 等待交互层注入完成（ui.js 在 DOMContentLoaded 时才 boot）
  var tries = 0;
  (function wait() {
    var ready = document.querySelector('.ix-p2') && document.querySelector('.ix-records');
    if (!ready && tries++ < 300) { setTimeout(wait, 20); return; }
    setTimeout(check, 120);
  })();

  var TRANSPARENT = %s;
  var UPGRADE = %s;

  function check() {
  var SELECTORS = %s;
  function rectIn(el, box) {
    var r = el.getBoundingClientRect();
    return { x: r.x - box.x, y: r.y - box.y, w: r.width, h: r.height };
  }
  // 用 canvas 量出文本真实墨迹高度，忽略 line-height 留白
  function inkRect(el, box) {
    var r = el.getBoundingClientRect();
    var cs = getComputedStyle(el);
    var text = (el.textContent || '').trim();
    if (!text) return null;
    var cvs = document.createElement('canvas');
    var cx = cvs.getContext('2d');
    cx.font = (cs.fontWeight || '400') + ' ' + cs.fontSize + ' ' + cs.fontFamily;
    var m = cx.measureText(text);
    var lh = parseFloat(cs.lineHeight);
    if (!isFinite(lh)) lh = parseFloat(cs.fontSize) * 1.4;
    var ink = m.actualBoundingBoxAscent + m.actualBoundingBoxDescent;
    var top = r.y - box.y + (lh - ink) / 2;
    var h = Math.max(1, ink);
    return { x: r.x - box.x, y: top, w: r.width, h: h };
  }
  function overlap(a, b) {
    var w = Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x);
    var h = Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y);
    if (w <= 0 || h <= 0) return 0;
    return w * h;
  }

  var pages = ['home', 'custom_select2', 'practice', 'report',
               'review_suggest1', 'transfer', 'live_screen', 'records'];
  var report = [];

  pages.forEach(function (pk) {
    var host = document.getElementById('p_' + pk);
    if (!host) return;
    // 激活该页（否则隐藏页的 getBoundingClientRect 全为 0）
    var prev = host.className;
    host.classList.add('on');
    var box = host.getBoundingClientRect();

    var overlays = [];
    SELECTORS.forEach(function (sel) {
      Array.prototype.forEach.call(host.querySelectorAll(sel), function (e) {
        var r = rectIn(e, box);
        if (r.w <= 0 || r.h <= 0) return;
        overlays.push({
          sel: sel,
          text: (e.textContent || '').trim().slice(0, 18),
          x: +r.x.toFixed(1), y: +r.y.toFixed(1),
          w: +r.w.toFixed(1), h: +r.h.toFixed(1)
        });
      });
    });

    var texts = [];
    Array.prototype.forEach.call(host.querySelectorAll('.txt'), function (e) {
      var ink = inkRect(e, box);
      if (!ink) return;
      texts.push({
        text: (e.textContent || '').trim().slice(0, 18),
        x: +ink.x.toFixed(1), y: +ink.y.toFixed(1),
        w: +ink.w.toFixed(1), h: +ink.h.toFixed(1)
      });
    });

    var hits = [];
    overlays.forEach(function (o) {
      // 透明热区包裹 Figma 文本是设计意图，跳过
      if (TRANSPARENT.indexOf(o.sel) >= 0) return;
      texts.forEach(function (t) {
        // 原地升级：控件与它所替换的节点重合属于设计意图
        var up = UPGRADE[o.sel];
        if (up && up.indexOf(t.text) >= 0) return;
        var A = overlap(o, t);
        if (A > 12) {
          hits.push({ overlay: o.sel, ot: o.text, ox: o.x, oy: o.y,
                      text: t.text, tx: t.x, ty: t.y, area: Math.round(A) });
        }
      });
    });
    report.push({ page: pk, overlays: overlays.length, texts: texts.length, hits: hits });
    host.className = prev;
  });

  var d = document.createElement('pre');
  d.id = '__OVERLAP__';
  d.textContent = JSON.stringify(report);
  document.body.appendChild(d);
  }
})();
</script>
"""


def main():
    if not os.path.exists(CHROME):
        print("⚠️  未找到 Chrome，跳过碰撞检查")
        return 0

    src = open(APP, encoding="utf-8").read()
    harness = HARNESS % (
        json.dumps(sorted(TRANSPARENT_SELECTORS)),
        json.dumps(UPGRADE_SELECTORS, ensure_ascii=False),
        json.dumps(OVERLAY_SELECTORS),
    )
    src = src.replace("</body>", harness + "\n</body>")

    with tempfile.TemporaryDirectory() as tmp:
        outdir = os.path.join(tmp, "gen")
        os.makedirs(outdir)
        for name in ("store.js", "ui.js", "ui.css"):
            s = os.path.join(GEN, name)
            if os.path.exists(s):
                shutil.copy(s, os.path.join(outdir, name))
        path = os.path.join(outdir, "app.html")
        open(path, "w", encoding="utf-8").write(src)

        try:
            out = subprocess.run(
                [CHROME, "--headless=new", "--disable-gpu", "--no-sandbox",
                 "--virtual-time-budget=25000", "--dump-dom", "file://" + path],
                capture_output=True, text=True, timeout=200).stdout
        except subprocess.TimeoutExpired:
            print("❌ Chrome 执行超时")
            return 1

    i = out.find('id="__OVERLAP__"')
    if i < 0:
        print("❌ 碰撞检查脚本未产出结果")
        return 1
    i = out.find(">", i) + 1
    j = out.find("</pre>", i)
    report = json.loads(out[i:j])

    total_hits = 0
    print("交互层 ↔ Figma 文本墨迹 碰撞检查")
    print("=" * 58)
    for r in report:
        mark = "✅" if not r["hits"] else "❌"
        print(f"{mark} {r['page']:<16} 交互控件 {r['overlays']:>3} 个 / 文本 {r['texts']:>3} 个"
              f"  碰撞 {len(r['hits'])}")
        for h in r["hits"]:
            total_hits += 1
            print(f"    · {h['overlay']} 「{h['ot']}」({h['ox']},{h['oy']}) "
                  f"× 文本「{h['text']}」({h['tx']},{h['ty']}) 面积 {h['area']}px²")

    print("=" * 58)
    if total_hits:
        print(f"❌ 发现 {total_hits} 处视觉碰撞")
        return 1
    print("✅ 未发现交互控件遮挡 Figma 文本")
    return 0


if __name__ == "__main__":
    sys.exit(main())
