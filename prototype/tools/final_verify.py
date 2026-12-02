#!/usr/bin/env python3
"""最终保真度验证：原型首屏（手机内）vs 设计稿原图。
用 CSS 精确定位 .device 内的首个 .page，按 1x 渲染后与设计稿 2x 图缩放版逐像素比对。
"""
import re
import struct
import subprocess
import zlib
from pathlib import Path

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
OUT = Path("screens/verify")
OUT.mkdir(parents=True, exist_ok=True)
URL = "http://127.0.0.1:8901/screens/generated/app.html"


def png_rgba(path):
    raw = Path(path).read_bytes()
    pos = 8
    W = H = ct = 0
    idat = b""
    while pos < len(raw):
        ln = struct.unpack(">I", raw[pos:pos+4])[0]
        typ = raw[pos+4:pos+8]
        data = raw[pos+8:pos+8+ln]
        if typ == b"IHDR":
            W, H, _bd, ct = struct.unpack(">IIBB", data[:10])
        elif typ == b"IDAT":
            idat += data
        pos += 12 + ln
    d = zlib.decompress(idat)
    nch = {0:1, 2:3, 4:2, 6:4}[ct]
    stride = W*nch
    pix = bytearray(H*stride); prev = bytearray(stride); i = 0
    for yy in range(H):
        ft = d[i]; i += 1
        line = bytearray(d[i:i+stride]); i += stride
        if ft == 1:
            for k in range(nch, stride): line[k] = (line[k]+line[k-nch]) & 255
        elif ft == 2:
            for k in range(stride): line[k] = (line[k]+prev[k]) & 255
        elif ft == 3:
            for k in range(stride):
                a = line[k-nch] if k >= nch else 0
                line[k] = (line[k]+((a+prev[k])>>1)) & 255
        elif ft == 4:
            for k in range(stride):
                a = line[k-nch] if k >= nch else 0
                b = prev[k]
                c = prev[k-nch] if k >= nch else 0
                pp = a+b-c
                pa, pb, pc = abs(pp-a), abs(pp-b), abs(pp-c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                line[k] = (line[k]+pr) & 255
        pix[yy*stride:(yy+1)*stride] = line
        prev = line
    rgba = bytearray(W*H*4)
    for y in range(H):
        o = y*stride
        for x in range(W):
            i2 = o+x*nch; j = (y*W+x)*4
            if ct == 6: rgba[j:j+4] = pix[i2:i2+4]
            elif ct == 2: rgba[j:j+3] = pix[i2:i2+3]; rgba[j+3] = 255
            elif ct == 0:
                v = pix[i2]; rgba[j]=rgba[j+1]=rgba[j+2]=v; rgba[j+3]=255
            elif ct == 4:
                v = pix[i2]; rgba[j]=rgba[j+1]=rgba[j+2]=v; rgba[j+3]=pix[i2+1]
    return W, H, bytes(rgba)


def encode_png(w, h, rgba):
    comp = zlib.compress(b"".join(b"\x00"+rgba[y*w*4:(y+1)*w*4] for y in range(h)), 9)

    def chunk(t, data):
        c = t + data
        return struct.pack(">I", len(data)) + c + struct.pack(">I", zlib.crc32(c) & 0xFFFFFFFF)

    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", comp) + chunk(b"IEND", b""))


def main():
    # 生成一个只渲染手机屏幕的对照页
    cmp_html = """<!DOCTYPE html><html><head><meta charset="utf-8"><style>
*{box-sizing:border-box;margin:0;padding:0}
body{background:#fff}
.dev{position:relative;width:393px;height:852px;overflow:hidden;background:#fff}
</style></head><body>
<div class="dev" id="dev"></div>
<script>
fetch('/screens/generated/app.html').then(r=>r.text()).then(t=>{
  const d=document.createElement('div'); d.innerHTML=t;
  const src=d.querySelector('#p_home');
  document.getElementById('dev').appendChild(src);
  const st=d.querySelector('style'); document.head.appendChild(st.cloneNode(true));
  document.title='READY';
});
</script></body></html>"""
    (OUT / "_cmp_home.html").write_text(cmp_html, encoding="utf-8")

    # 直接用 headless 截图整页（手机在 body 中），再裁出手机区域
    shot = OUT / "_apphome.png"
    subprocess.run([
        CHROME, "--headless", "--disable-gpu", "--no-sandbox", "--hide-scrollbars",
        "--window-size=1200,1000", "--virtual-time-budget=5000",
        f"--screenshot={shot}", URL], capture_output=True, timeout=90)

    if not shot.exists():
        print("screenshot failed")
        return
    W, H, px = png_rgba(shot)
    print(f"app screenshot: {W}x{H}")

    # 手机在 body flex 里：aside 320 + gap 30 + padding 26 => 手机左边 x = 26+320+30 = 376
    # 但 body 会换行；改用直接裁切左上角原点判断。简单起见用色块定位：找手机边框
    # 改为：另生成一个只含手机、居中的页面
    solo = """<!DOCTYPE html><html><head><meta charset="utf-8"><style>
*{box-sizing:border-box;margin:0;padding:0}
html,body{background:#fff;width:393px;height:852px;overflow:hidden}
</style></head><body>
<div id="host" style="position:relative;width:393px;height:852px"></div>
<script>
const raw = `__RAW__`;
</script>
</body></html>"""
    # 更简单：复制 app.html 到临时文件并加 CSS 让 .device 充满视口
    app = Path("screens/generated/app.html").read_text(encoding="utf-8")
    solo_app = app.replace(
        "body{background:#e9edf3;display:flex;gap:30px;align-items:flex-start;",
        "body{background:#fff;display:block;").replace(
        ".device{position:relative;width:393px;height:852px;",
        ".device{position:relative;margin:0;width:393px;height:852px;")
    solo_path = Path("screens/generated/_solo.html")
    solo_path.write_text(solo_app, encoding="utf-8")

    shot2 = OUT / "_solo.png"
    subprocess.run([
        CHROME, "--headless", "--disable-gpu", "--no-sandbox", "--hide-scrollbars",
        "--force-device-scale-factor=1", "--window-size=393,852",
        "--virtual-time-budget=5000", f"--screenshot={shot2}",
        "http://127.0.0.1:8901/screens/generated/_solo.html"], capture_output=True, timeout=90)
    if not shot2.exists():
        print("solo screenshot failed")
        return

    ref = Path("screens/主页面_1213_1809.png")
    r1 = OUT / "_ref1x.png"
    subprocess.run(["sips", "-z", "852", "393", str(ref), "--out", str(r1)], capture_output=True)

    W1, H1, d1 = png_rgba(r1)
    W2, H2, d2 = png_rgba(shot2)
    w, h = min(W1, W2), min(H1, H2)
    same = total = 0
    bands = []
    for by in range(0, h, 50):
        diff = cnt = 0
        for y in range(by, min(by+50, h)):
            o1 = y*W1*4; o2 = y*W2*4
            for x in range(w):
                i1 = o1+x*4; i2 = o2+x*4
                dd = max(abs(d1[i1]-d2[i2]), abs(d1[i1+1]-d2[i2+1]), abs(d1[i1+2]-d2[i2+2]))
                if dd > 32: diff += 1
                else: same += 1
                cnt += 1
        bands.append((by, diff/max(cnt,1)))
        total += cnt
    print(f"\n主页面 1x 像素匹配: {same/total*100:.1f}%  ({w}x{h})")
    for by, r in bands:
        if r > 0.05:
            print(f"  y={by:4}px {r*100:5.1f}% {'#'*int(r*40)}")
    solo_path.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
