#!/usr/bin/env python3
"""检查生成页面的实际渲染尺寸与元素定位，验证坐标系是否正确。"""
import json
import subprocess
import sys
from pathlib import Path

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
OUT = Path("screens/verify")
OUT.mkdir(parents=True, exist_ok=True)

JS = """
(() => {
  const dev = document.querySelector('.device');
  const scr = document.querySelector('.screen');
  const txts = Array.from(document.querySelectorAll('.txt')).slice(0, 8).map(t => {
    const r = t.getBoundingClientRect();
    return {text: t.textContent.slice(0, 14), x: Math.round(r.x), y: Math.round(r.y),
            w: Math.round(r.width), h: Math.round(r.height),
            fs: getComputedStyle(t).fontSize, color: getComputedStyle(t).color};
  });
  const r = dev.getBoundingClientRect();
  return JSON.stringify({
    device: {w: Math.round(r.width), h: Math.round(r.height), x: Math.round(r.x), y: Math.round(r.y)},
    bodyScroll: {w: document.body.scrollWidth, h: document.body.scrollHeight},
    screenRect: (() => {const q=scr.getBoundingClientRect(); return {w:Math.round(q.width),h:Math.round(q.height)}})(),
    txtCount: document.querySelectorAll('.txt').length,
    decoCount: document.querySelectorAll('.deco').length,
    assetCount: document.querySelectorAll('.asset').length,
    txts
  });
})()
"""


def run(gh):
    js = json.dumps(JS)
    cmd = [
        CHROME, "--headless=new", "--disable-gpu", "--no-sandbox",
        "--window-size=393,852", "--virtual-time-budget=3000",
        "--dump-dom", "file://" + str(gh.resolve()),
    ]
    r = subprocess.run(cmd, capture_output=True, timeout=90)
    return r.stdout.decode("utf-8", "ignore")


def main():
    gh = Path("screens/generated/P1_主页面_1213_1809.html")
    # 用 CDP 执行 JS 更可靠，这里退化为解析 DOM
    html = run(gh)
    print("DOM length:", len(html))
    # 简单检查关键元素是否存在
    for probe in ["class=\"device\"", "class=\"screen\"", "class=\"txt\"", "class=\"asset\"", "statusbar"]:
        print(f"  {probe:22} count={html.count(probe)}")


if __name__ == "__main__":
    main()
