#!/usr/bin/env python3
"""浏览器端：从 Figma canvas PNG 中裁出指定画板区域。

原理：画板是 393×852 的纯白/浅色矩形，画布背景是 Figma 的灰色。
在浏览器里扫描像素，找到最大的"非画布背景色"矩形即画板位置。

浏览器 JS：
  1. 加载 PNG 到 canvas
  2. 找出与四角像素相同（画布背景色）的区域边界
  3. 向内收缩到内容包围盒
  4. 裁剪并 POST

依赖：tools/figma_capture.py 生成的 manifest
"""
import json
import sys
from pathlib import Path

OUT = Path("screens/figma_export")
MANIFEST = OUT / "manifest.json"

JS_TEMPLATE = r"""
(async function(){
  var SRC = '__SRC__';
  var NAME = '__NAME__';
  var W = __W__, H = __H__;
  var img = new Image();
  img.src = SRC;
  await img.decode();
  var c = document.createElement('canvas');
  c.width = img.width; c.height = img.height;
  var g = c.getContext('2d');
  g.drawImage(img, 0, 0);
  var d = g.getImageData(0, 0, c.width, c.height).data;

  function px(x, y) {
    var i = (y * c.width + x) * 4;
    return [d[i], d[i+1], d[i+2]];
  }
  function isBg(p, bg) {
    return Math.abs(p[0]-bg[0]) < 6 && Math.abs(p[1]-bg[1]) < 6 && Math.abs(p[2]-bg[2]) < 6;
  }
  // 画布背景色取 (0,0)
  var bg = px(0, 0);

  // 逐行找非背景区段，合并成横向条带
  var bands = [];
  var y = 0;
  while (y < c.height) {
    var rowHas = false;
    for (var x = 0; x < c.width; x += 4) {
      if (!isBg(px(x, y), bg)) { rowHas = true; break; }
    }
    if (rowHas) {
      if (bands.length === 0 || bands[bands.length-1].y2 !== y) {
        bands.push({ y1: y, y2: y + 1 });
      } else {
        bands[bands.length-1].y2 = y + 1;
      }
    }
    y++;
  }
  // 取高度 >= H*0.8 的条带（画板高度）
  var band = null;
  for (var i = 0; i < bands.length; i++) {
    var h = bands[i].y2 - bands[i].y1;
    if (h >= H * 0.8) { band = bands[i]; break; }
  }
  if (!band) return 'no band, bands=' + JSON.stringify(bands.slice(0,10));

  // 在条带内找左右边界
  var midY = Math.floor((band.y1 + band.y2) / 2);
  var x0 = 0, x1 = c.width - 1;
  while (x0 < c.width && isBg(px(x0, midY), bg)) x0++;
  while (x1 > x0 && isBg(px(x1, midY), bg)) x1--;
  var boardW = x1 - x0 + 1;

  // 目标宽高比 393/852，从 band 中裁出居中的板
  var targetH = band.y2 - band.y1;
  var targetW = Math.round(targetH * W / H);
  if (targetW > boardW) { targetW = boardW; targetH = Math.round(boardW * H / W); }
  var sx = x0 + Math.round((boardW - targetW) / 2);
  var sy = band.y1 + Math.round(((band.y2 - band.y1) - targetH) / 2);

  var o = document.createElement('canvas');
  o.width = targetW; o.height = targetH;
  o.getContext('2d').drawImage(c, sx, sy, targetW, targetH, 0, 0, targetW, targetH);
  var u8 = await new Promise(function(res){ o.toBlob(function(b){res(new Uint8Array(b.arrayBuffer()));},'image/png'); });
  var r = await fetch('http://127.0.0.1:8925/', {method:'POST',headers:{
    'Content-Type':'application/octet-stream','X-Filename':NAME},body:u8});
  return NAME + ' ' + targetW + 'x' + targetH + ' bytes=' + u8.length + ' status=' + r.status;
})()
"""


def main():
    src = sys.argv[1]
    name = sys.argv[2]
    w = int(sys.argv[3]) if len(sys.argv) > 3 else 393
    h = int(sys.argv[4]) if len(sys.argv) > 4 else 852
    js = (JS_TEMPLATE.replace("__SRC__", src)
                    .replace("__NAME__", name)
                    .replace("__W__", str(w))
                    .replace("__H__", str(h)))
    print(js)


if __name__ == "__main__":
    main()
