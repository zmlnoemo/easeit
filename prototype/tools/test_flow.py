#!/usr/bin/env python3
"""端到端交互链路验证：模拟点击热区，确认页面正确切换。"""
import json
import subprocess
from pathlib import Path

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "screens" / "generated" / "app.html"

# 完整业务链路
FLOWS = [
    [("home", "train_select"), ("train_select", "custom_select1"),
     ("custom_select1", "custom_select2"), ("custom_select2", "practice"),
     ("practice", "settlement"), ("settlement", "report"),
     ("report", "review"), ("review", "review_suggest1"),
     ("review_suggest1", "review_suggest2"), ("review_suggest2", "transfer")],
    [("home", "live_select"), ("live_select", "live_screen"),
     ("live_screen", "settlement"), ("settlement", "review"),
     ("review", "transfer"), ("transfer", "practice")],
]

PROBE = """
<script>
window.__log = [];
window.addEventListener('load', () => {
  setTimeout(() => {
    const res = {steps: [], errors: []};
    try {
      const seq = __SEQ__;
      for (const [from, to] of seq) {
        const page = document.getElementById('p_' + from);
        const hot = page ? page.querySelector('.hot[data-go="' + to + '"]') : null;
        if (!hot) { res.errors.push(from + '->' + to + ': 无热区'); res.steps.push([from,to,'NO_HOT']); continue; }
        hot.click();
        const on = document.querySelector('.page.on');
        const ok = on && on.dataset.key === to;
        res.steps.push([from, to, ok ? 'OK' : 'FAIL(' + (on?on.dataset.key:'null') + ')']);
      }
    } catch (e) { res.errors.push(String(e)); }
    document.title = 'RESULT:' + JSON.stringify(res);
  }, 400);
});
</script>
"""


def run_flow(seq):
    app = APP.read_text(encoding="utf-8")
    script = PROBE.replace("__SEQ__", json.dumps(seq))
    tmp = ROOT / "screens" / "generated" / "_flow.html"
    tmp.write_text(app.replace("</body>", script + "</body>"), encoding="utf-8")
    r = subprocess.run([
        CHROME, "--headless", "--disable-gpu", "--no-sandbox",
        "--window-size=1200,1000", "--virtual-time-budget=8000", "--dump-dom",
        "http://127.0.0.1:8901/screens/generated/_flow.html"],
        capture_output=True, timeout=90)
    import re
    m = re.search(r"<title>RESULT:(.*?)</title>", r.stdout.decode("utf-8", "ignore"), re.S)
    tmp.unlink(missing_ok=True)
    if not m:
        return None
    return json.loads(m.group(1).replace("&quot;", '"').replace("&amp;", "&"))


def main():
    all_ok = True
    for i, flow in enumerate(FLOWS, 1):
        print(f"\n=== 流程 {i} ===")
        res = run_flow(flow)
        if not res:
            print("  无结果")
            all_ok = False
            continue
        for src, dst, st in res["steps"]:
            flag = "OK" if st == "OK" else "!!"
            print(f"  {src:18} → {dst:18} {st} {flag}")
            if st != "OK":
                all_ok = False
        for e in res["errors"]:
            print(f"  错误: {e}")
    print("\n" + ("全部通过" if all_ok else "存在失败"))


if __name__ == "__main__":
    main()
