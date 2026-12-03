import sys, os
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "_shots")
os.makedirs(OUT, exist_ok=True)
URL = "file://" + os.path.join(ROOT, "index.html")

errors = []
failed = []

with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome")
    for name, w, h in [("desktop", 1440, 1000), ("mobile", 390, 844)]:
        ctx = b.new_context(viewport={"width": w, "height": h},
                            device_scale_factor=2 if name == "mobile" else 1,
                            is_mobile=(name == "mobile"), has_touch=(name == "mobile"))
        page = ctx.new_page()
        page.on("console", lambda m: errors.append("[%s][%s] %s" % (name, m.type, m.text))
                if m.type in ("error", "warning") else None)
        page.on("pageerror", lambda e: errors.append("[%s][pageerror] %s" % (name, e)))
        page.on("requestfailed", lambda r: failed.append("[%s] FAILED %s :: %s" % (name, r.url, r.failure)))
        page.on("response", lambda r: failed.append("[%s] %s %s" % (name, r.status, r.url))
                if r.status >= 400 else None)

        page.goto(URL, wait_until="networkidle")
        page.wait_for_timeout(600)
        page.evaluate("""() => {
            document.querySelectorAll('.reveal').forEach(e => e.classList.add('in'));
            window.scrollTo(0, document.body.scrollHeight);
        }""")
        page.wait_for_timeout(1500)
        page.evaluate("() => window.scrollTo(0,0)")
        page.wait_for_timeout(500)
        page.screenshot(path=os.path.join(OUT, name + "_full.png"), full_page=True)
        page.screenshot(path=os.path.join(OUT, name + "_fold.png"))

        sels = ["#why", "#product", "#features", "#fidelity", "#tech", "#mine", "#ai", "#feedback", "#links"]
        for i, sel in enumerate(sels):
            try:
                el = page.query_selector(sel)
                if el:
                    el.screenshot(path=os.path.join(OUT, "%s_s%d_%s.png" % (name, i, sel.strip("#"))))
            except Exception as ex:
                print("sect err", sel, ex)

        # element shots
        for sel, fn in [(".hero", "hero"), (".flowstrip", "flowstrip"), (".fidelity-compare", "fidcompare")]:
            try:
                el = page.query_selector(sel)
                if el:
                    el.screenshot(path=os.path.join(OUT, name + "_x_" + fn + ".png"))
            except Exception as ex:
                print("el err", sel, ex)
        ctx.close()
    b.close()

print("=== CONSOLE ===")
for e in errors[:40]:
    print(e)
print("=== FAILED REQUESTS ===")
for f in failed[:40]:
    print(f)
print("done")
