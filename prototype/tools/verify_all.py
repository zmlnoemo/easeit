#!/usr/bin/env python3
"""批量验证所有页面的保真度（生成页 vs 设计稿原图）。"""
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from final_verify import png_rgba  # noqa: E402

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "screens" / "verify"

# 页面 key -> 设计稿 PNG
# 优先用 Figma API 导出的原图（最权威）；缺失时回退到离线渲染基准
# （tools/offline_ref.py 由缓存节点树经 Chrome 渲染，不受 API 限流影响）
REF_PNG = {
    "home": "screens/主页面_1213_1809.png",
    "define_social": "screens/定义社交_1041_2084.png",
    "define_social2": "screens/offline_ref/define_social2_1616_4868.png",
    "live_screen": "screens/offline_ref/live_screen_896_1085.png",
    "live_screen2": "screens/offline_ref/live_screen2_586_374.png",
    "practice": "screens/offline_ref/practice_1288_1438.png",
    "report": "screens/offline_ref/report_1273_1703.png",
    "review": "screens/offline_ref/review_1185_1621.png",
}


def make_solo_page(page_key):
    """生成只显示指定页面的对照页。"""
    app = (ROOT / "screens" / "generated" / "app.html").read_text(encoding="utf-8")
    css = f"""
<style id="solo-override">
html,body{{background:#fff!important;margin:0!important;padding:0!important;
 display:block!important;overflow:hidden!important;width:393px!important;height:852px!important}}
body>aside{{display:none!important}}
.device{{position:absolute!important;left:0!important;top:0!important;margin:0!important;
 width:393px!important;height:852px!important;border:none!important;border-radius:0!important;
 box-shadow:none!important;background:#fff!important}}
.device::before{{display:none!important}}
.notch{{display:none!important}}
.screen{{border-radius:0!important}}
.toast{{display:none!important}}
.page{{display:none!important}}
.page#p_{page_key}{{display:block!important}}
</style>
<script>
window.addEventListener('load',()=>{{
  document.querySelectorAll('.page').forEach(p=>p.classList.remove('on'));
  const t=document.getElementById('p_{page_key}'); if(t)t.classList.add('on');
}});
</script>
"""
    out = ROOT / "screens" / "generated" / f"_solo_{page_key}.html"
    out.write_text(app.replace("</head>", css + "</head>"), encoding="utf-8")
    return out


def main():
    results = []
    for key, ref_rel in REF_PNG.items():
        ref = ROOT / ref_rel
        if not ref.exists():
            print(f"{key:18} 缺少设计稿图")
            continue
        solo = make_solo_page(key)
        shot = OUT / f"_v_{key}.png"
        subprocess.run([
            CHROME, "--headless", "--disable-gpu", "--no-sandbox", "--hide-scrollbars",
            "--force-device-scale-factor=1", "--window-size=393,852",
            "--virtual-time-budget=5000", f"--screenshot={shot}",
            f"http://127.0.0.1:8901/screens/generated/{solo.name}"],
            capture_output=True, timeout=90)
        if not shot.exists():
            print(f"{key:18} 截图失败")
            continue
        r1 = OUT / f"_vr_{key}.png"
        subprocess.run(["sips", "-z", "852", "393", str(ref), "--out", str(r1)], capture_output=True)
        W1, H1, d1 = png_rgba(r1)
        W2, H2, d2 = png_rgba(shot)
        w, h = min(W1, W2), min(H1, H2)
        same = total = 0
        for y in range(h):
            o1 = y * W1 * 4; o2 = y * W2 * 4
            for x in range(w):
                i1 = o1 + x * 4; i2 = o2 + x * 4
                dd = max(abs(d1[i1]-d2[i2]), abs(d1[i1+1]-d2[i2+1]), abs(d1[i1+2]-d2[i2+2]))
                if dd <= 32: same += 1
                total += 1
        ratio = same / total
        results.append((key, ratio))
        print(f"{key:18} 像素匹配 {ratio*100:5.1f}%")
        solo.unlink(missing_ok=True)

    if results:
        avg = sum(r[1] for r in results) / len(results)
        print(f"\n平均 {avg*100:.1f}%  ({len(results)} 个可对比页面)")


if __name__ == "__main__":
    main()
