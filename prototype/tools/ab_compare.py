#!/usr/bin/env python3
"""A/B 保真度对比：官方基准图 vs MCP 生成图 vs 现有原型图。

输出每个候选方案的整体像素一致率 + 分带差异 + 差异热力图。
"""
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from final_verify import png_rgba, encode_png  # noqa: E402

OUT = Path("screens/verify")
REF = OUT / "figma_official_1273_1703.png"   # Figma 官方 get_screenshot 渲染


def ensure_ref():
    """官方基准图：MCP get_screenshot 的真实渲染结果。"""
    if REF.exists():
        return REF
    src = Path("screens/offline_ref/report_1273_1703.png")
    if src.exists():
        subprocess.run(["sips", "-z", "1704", "786", str(src), "--out", str(REF)],
                       capture_output=True)
        return REF
    return None


def metrics(ref_png, cand_png, label):
    subprocess.run(["sips", "-z", "1704", "786", str(ref_png), "--out", f"/tmp/_r_{label}.png"],
                   capture_output=True)
    W1, H1, d1 = png_rgba(f"/tmp/_r_{label}.png")
    W2, H2, d2 = png_rgba(cand_png)
    subprocess.run(["sips", "-z", "1704", "786", str(cand_png), "--out", f"/tmp/_c_{label}.png"],
                   capture_output=True)
    W2, H2, d2 = png_rgba(f"/tmp/_c_{label}.png")
    w, h = min(W1, W2), min(H1, H2)
    same = total = 0
    heat = bytearray(w * h * 4)
    bands = []
    for by in range(0, h, 60):
        diff = cnt = 0
        for y in range(by, min(by + 60, h)):
            o1 = y * W1 * 4
            o2 = y * W2 * 4
            for x in range(w):
                i1 = o1 + x * 4
                i2 = o2 + x * 4
                dd = max(abs(d1[i1]-d2[i2]), abs(d1[i1+1]-d2[i2+1]), abs(d1[i1+2]-d2[i2+2]))
                if dd > 32:
                    diff += 1
                    j = (y * w + x) * 4
                    heat[j] = 255
                    heat[j+1] = 0
                    heat[j+2] = 0
                    heat[j+3] = 255
                else:
                    same += 1
                    j = (y * w + x) * 4
                    heat[j] = d1[i1]
                    heat[j+1] = d1[i1+1]
                    heat[j+2] = d1[i2+2]
                    heat[j+3] = 255
                cnt += 1
        bands.append((by, diff / max(cnt, 1)))
        total += cnt
    hp = OUT / f"heat_{label}.png"
    hp.write_bytes(encode_png(w, h, bytes(heat)))
    return same / max(total, 1), bands, hp


if __name__ == "__main__":
    ref = ensure_ref()
    if not ref:
        print("缺少基准图")
        sys.exit(1)
    print(f"基准图: {ref}\n")
    results = []
    for label, path in [
        ("MCP", OUT / "MCP_评估报告_1273_1703.png"),
        ("EXIST", OUT / "EXIST_评估报告.png"),
    ]:
        if not path.exists():
            print(f"{label}: 缺文件 {path}")
            continue
        acc, bands, hp = metrics(ref, path, label)
        results.append((label, acc))
        print(f"{label:6} 整体一致率 = {acc*100:.2f}%   热力图={hp.name}")
        for by, r in bands:
            bar = "#" * int(r * 40)
            print(f"    y={by:4d}-{by+59:4d}  差异 {r*100:5.1f}%  {bar}")
        print()
    if len(results) == 2:
        (la, aa), (lb, ab) = results
        delta = (aa - ab) * 100
        print(f"结论: {la} 比 {lb} {'高' if delta>0 else '低'} {abs(delta):.2f} 个百分点")
