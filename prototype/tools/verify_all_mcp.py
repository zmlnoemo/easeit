#!/usr/bin/env python3
"""全量保真度回归：MCP 生成图 vs Figma 官方渲染图。

输出每屏一致率 + 总分，并生成差异热力图。
"""
import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from final_verify import png_rgba, encode_png  # noqa: E402

VER = ROOT / "screens" / "verify"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"


def load_png(path):
    W, H, d = png_rgba(path)
    return W, H, d


def norm(path, tag):
    """统一到 2x 尺寸（宽=height*ratio），返回 (W,H,data)。"""
    out = pathlib.Path(f"/tmp/n_{tag}.png")
    src = subprocess.run(["sips", "-g", "pixelWidth", "-g", "pixelHeight", str(path)],
                         capture_output=True, text=True).stdout
    w = int(src.split("pixelWidth:")[1].split()[0])
    h = int(src.split("pixelHeight:")[1].split()[0])
    tw = 786
    th = int(h * tw / w)
    subprocess.run(["sips", "-z", str(th), str(tw), str(path), "--out", str(out)],
                   capture_output=True)
    return load_png(out)


def compare(ref_png, cand_png, heat_png=None):
    W1, H1, d1 = norm(ref_png, "ref")
    W2, H2, d2 = norm(cand_png, "cand")
    w, h = min(W1, W2), min(H1, H2)
    same = total = 0
    heat = bytearray(w * h * 4)
    for y in range(h):
        o1 = y * W1 * 4
        o2 = y * W2 * 4
        for x in range(w):
            i1 = o1 + x * 4
            i2 = o2 + x * 4
            dd = max(abs(d1[i1] - d2[i2]), abs(d1[i1+1] - d2[i2+1]),
                     abs(d1[i1+2] - d2[i2+2]))
            j = (y * w + x) * 4
            if dd > 32:
                heat[j], heat[j+1], heat[j+2], heat[j+3] = 255, 0, 0, 255
            else:
                same += 1
                heat[j], heat[j+1], heat[j+2], heat[j+3] = d1[i1], d1[i1+1], d1[i1+2], 255
            total += 1
    if heat_png:
        pathlib.Path(heat_png).write_bytes(encode_png(w, h, bytes(heat)))
    return same / max(total, 1)


def main():
    report_path = ROOT / "screens" / "mcp_migration_report.json"
    if not report_path.exists():
        print("缺少迁移报告")
        return
    entries = json.loads(report_path.read_text())
    rows = []
    for e in entries:
        ref = e.get("ref")
        png = e.get("png")
        if not ref or not png:
            rows.append((e["name"], None, None, e.get("error", "跳过")[:40]))
            continue
        if not (pathlib.Path(ref).exists() and pathlib.Path(png).exists()):
            rows.append((e["name"], None, None, "文件缺失"))
            continue
        heat = VER / f"heat_{e['name']}.png"
        acc = compare(ref, png, heat)

        # 对照：现有原型（screens/generated/P*.html）
        old = None
        for cand in ROOT.glob("screens/generated/*.html"):
            base = cand.stem
            if base.startswith("MCP_") or base in ("app.html", "_solo.html"):
                continue
            if base.split("_", 1)[-1].split("_")[0] in e["name"] or e["name"].split("_", 1)[-1] in base:
                old = cand
                break
        if old:
            out = pathlib.Path(f"/tmp/old_{e['name']}.png")
            subprocess.run([CHROME, "--headless", "--disable-gpu", "--no-sandbox",
                            "--hide-scrollbars", "--force-device-scale-factor=2",
                            "--window-size=393,852", "--virtual-time-budget=12000",
                            f"--screenshot={out}", f"file://{old}"],
                           capture_output=True, timeout=120)
            if out.exists():
                old_acc = compare(ref, out)
            else:
                old_acc = None
        else:
            old_acc = None
        rows.append((e["name"], acc, old_acc, ""))

    print(f"{'画板':<20} {'MCP':>8} {'现有原型':>9} {'差值':>8}")
    print("-" * 58)
    vals, ovals = [], []
    for name, acc, oacc, note in rows:
        if acc is None:
            print(f"{name:<20} {'—':>8} {'—':>9}  {note}")
        else:
            vals.append(acc)
            if oacc is not None:
                ovals.append(oacc)
            ds = f"{(acc-oacc)*100:+.1f}pp" if oacc is not None else "—"
            os_ = f"{oacc*100:8.2f}%" if oacc is not None else f"{'—':>9}"
            print(f"{name:<20} {acc*100:7.2f}% {os_} {ds:>8}")
    if vals:
        print("-" * 58)
        print(f"{'平均':<20} {sum(vals)/len(vals)*100:7.2f}%"
              + (f" {sum(ovals)/len(ovals)*100:8.2f}%" if ovals else "")
              + f"   ({len(vals)}/{len(rows)} 屏)")
        print(f"{'最高 / 最低':<20} {max(vals)*100:.2f}% / {min(vals)*100:.2f}%")
        print(f"{'≥85% 的屏数':<20} {sum(1 for v in vals if v >= 0.85)}/{len(vals)}")
        if ovals:
            print(f"{'现有原型平均':<20} {sum(ovals)/len(ovals)*100:7.2f}%")
            print(f"{'总体提升':<20} {(sum(vals)/len(vals)-sum(ovals)/len(ovals))*100:+7.2f}pp")


if __name__ == "__main__":
    main()
