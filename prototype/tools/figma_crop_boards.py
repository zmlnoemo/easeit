#!/usr/bin/env python3
"""浏览器端：从 Figma canvas 中裁出所有 393:852 的画板，逐个 POST。

通过 browser_cdp Runtime.evaluate 注入执行：
  window.__cropBoards('/screens/xxx.png', 'prefix')
返回 JSON 字符串（Promise）。
"""
JS = r"""
window.__cropBoards = function(SRC, PREFIX) {
  return new Promise(function(resolve) {
    var d = new Image(); d.crossOrigin = 'anonymous';
    d.onload = function() {
      try {
        var c = document.createElement('canvas');
        c.width = d.width; c.height = d.height;
        var g = c.getContext('2d');
        g.drawImage(d, 0, 0);
        var dat = g.getImageData(0, 0, c.width, c.height).data;
        var bg = [30, 30, 30];
        function nb(i) {
          return Math.abs(dat[i]-bg[0])>8 || Math.abs(dat[i+1]-bg[1])>8 || Math.abs(dat[i+2]-bg[2])>8;
        }
        var rowHas = [];
        for (var y = 0; y < c.height; y++) {
          var has = false;
          for (var x = 0; x < c.width; x += 3) {
            if (nb((y*c.width+x)*4)) { has = true; break; }
          }
          rowHas.push(has);
        }
        var rowBands = [], y = 0;
        while (y < c.height) {
          if (rowHas[y]) { var s = y; while (y < c.height && rowHas[y]) y++; rowBands.push([s, y]); }
          else y++;
        }
        var found = [];
        for (var b = 0; b < rowBands.length; b++) {
          var y1 = rowBands[b][0], y2 = rowBands[b][1];
          var midY = Math.floor((y1+y2)/2);
          var inC = false, cs = 0, segs = [];
          for (var x = 0; x < c.width; x += 2) {
            var has2 = nb((midY*c.width+x)*4);
            if (has2 && !inC) { cs = x; inC = true; }
            else if (!has2 && inC) { segs.push([cs, x]); inC = false; }
          }
          if (inC) segs.push([cs, c.width]);
          for (var s2 = 0; s2 < segs.length; s2++) {
            var cw = segs[s2][1]-segs[s2][0];
            var ch = y2-y1;
            if (cw > 200 && ch > 400 && Math.abs(cw/ch - 393/852) < 0.06) {
              found.push({x: segs[s2][0], y: y1, w: cw, h: ch});
            }
          }
        }
        var idx = 0;
        function next() {
          if (idx >= found.length) { resolve(JSON.stringify(found)); return; }
          var f = found[idx]; idx++;
          var o = document.createElement('canvas');
          o.width = f.w; o.height = f.h;
          o.getContext('2d').drawImage(c, f.x, f.y, f.w, f.h, 0, 0, f.w, f.h);
          o.toBlob(function(blob) {
            blob.arrayBuffer().then(function(ab) {
              fetch('http://127.0.0.1:8925/', {method:'POST',headers:{
                'Content-Type':'application/octet-stream',
                'X-Filename':PREFIX+'_'+idx+'.png'},
                body:new Uint8Array(ab)}).then(next);
            });
          }, 'image/png');
        }
        next();
      } catch (e) { resolve('ERR ' + e); }
    };
    d.onerror = function() { resolve('LOAD_ERR'); };
    d.src = SRC;
  });
};
'ready'
"""

if __name__ == "__main__":
    print(JS)
