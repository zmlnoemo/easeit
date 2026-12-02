#!/usr/bin/env python3
"""在浏览器端切图（无需 Pillow）。

浏览器 JS（通过 browser_cdp Runtime.evaluate 执行）：
  await (async()=>{
    var img = new Image();
    img.src = '/screens/figma_tiles/figma_canvas_zoom100.png';
    await img.decode();
    var band = 1300, i = 0, out = [];
    for (var y = 0; y < img.height; y += band) {
      var c = document.createElement('canvas');
      c.width = img.width; c.height = Math.min(band, img.height - y);
      var g = c.getContext('2d');
      g.drawImage(img, 0, -y);
      var u8 = await new Promise(function(res){ c.toBlob(function(b){res(new Uint8Array(b.arrayBuffer()));},'image/png'); });
      var r = await fetch('http://127.0.0.1:8925/', {method:'POST',headers:{
        'Content-Type':'application/octet-stream','X-Filename':'canvas_band_'+i+'.png'},body:u8});
      out.push(i+':'+u8.length); i++;
    }
    return out.join(',');
  })()
"""
import sys

JS = r"""
(async function(){
  var img = new Image();
  img.src = '/screens/figma_tiles/figma_canvas_zoom100.png';
  await img.decode();
  var band = 1300, i = 0, out = [];
  for (var y = 0; y < img.height; y += band) {
    var c = document.createElement('canvas');
    c.width = img.width; c.height = Math.min(band, img.height - y);
    var g = c.getContext('2d');
    g.drawImage(img, 0, -y);
    var u8 = await new Promise(function(res){
      c.toBlob(function(b){res(new Uint8Array(b.arrayBuffer()));},'image/png');
    });
    var r = await fetch('http://127.0.0.1:8925/', {method:'POST',headers:{
      'Content-Type':'application/octet-stream','X-Filename':'canvas_band_'+i+'.png'},body:u8});
    out.push(i+':'+u8.length); i++;
  }
  return out.join(',');
})()
"""

if __name__ == "__main__":
    print(JS)
