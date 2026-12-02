#!/usr/bin/env python3
"""保真度比对：sips 统一尺寸后逐像素比较 + 输出差异带。"""
import struct
import subprocess
import sys
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from final_verify import png_rgba, encode_png  # noqa: E402

OUT = Path("screens/verify")


def compare(ref_png, gen_png, label, out_heat=None):
    r1 = OUT / f"_r_{label}.png"
    subprocess.run(["sips", "-z", "852", "393", str(ref_png), "--out", str(r1)],
                   capture_output=True)
    W1, H1, d1 = png_rgba(r1)
    W2, H2, d2 = png_rgba(gen_png)
    w, h = min(W1, W2), min(H1, H2)
    same = total = 0
    heat = bytearray(w * h * 4)
    bands = []
    for by in range(0, h, 50):
        diff = cnt = 0
        for y in range(by, min(by + 50, h)):
            o1 = y * W1 * 4
            o2 = y * W2 * 4
            for x in range(w):
                i1 = o1 + x * 4
                i2 = o2 + x * 4
                dd = max(abs(d1[i1]-d2[i2]), abs(d1[i1+1]-d2[i2+1]), abs(d1[i1+2]-d2[i2+2]))
                if dd > 32:
                    diff += 1
                else:
                    same += 1
                cnt += 1
        bands.append((by, diff / max(cnt, 1)))
        total += cnt
    if out_heat:
        for y in range(h):
            o1 = y * W1 * 4
            o2 = y * W2 * 4
            for x in range(w):
                i1 = o2 + x * 4
                i2 = o1 + x * 4
                dd = max(abs(d1[i1]-d2[i2]), abs(d1[i1+1]-d2[i2+1]), abs(d1[i1+2]-d2[i2+2]))
                j = (y * w + x) * 4
                if dd > 32:
                    heat[j] = 255; heat[j+1] = 0; heat[j+2] = 0
                else:
                    g = int(255 * (1 - dd / 32))
                    heat[j] = g; heat[j+1] = g; heat[j+2] = g
                heat[j+3] = 255
        Path(out_heat).write_bytes(encode_png(w, h, bytes(heat)))
    return same / total, bands


def main():
    ref = Path("screens/主页面_1213_1809.png")
    gen = OUT / "_solo.png"
    ratio, bands = compare(ref, gen, "home", OUT / "home_heat.png")
    print(f"主页面 像素匹配: {ratio*100:.1f}%")
    for by, r in bands:
        flag = "OK" if r < 0.10 else ("~" if r < 0.25 else "!!")
        print(f"  y={by:4}px 差异{r*100:5.1f}% {flag}")


if __name__ == "__main__":
    main()
