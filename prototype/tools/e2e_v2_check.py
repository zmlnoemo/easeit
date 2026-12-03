import os
import sys
from playwright.sync_api import sync_playwright

OUT = "/Users/zml/aiwork/easeit/figma-ref/e2e/code"
os.makedirs(OUT, exist_ok=True)
BASE = "https://121.4.18.225"

errors = []
requests_failed = []


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome")
        ctx = browser.new_context(
            viewport={"width": 393, "height": 852},
            device_scale_factor=2,
            ignore_https_errors=True,
        )
        page = ctx.new_page()
        page.on(
            "console",
            lambda m: errors.append(f"{m.type}: {m.text}") if m.type == "error" else None,
        )
        page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
        page.on("requestfailed", lambda r: requests_failed.append(f"{r.url} {r.failure}"))

        # ---------- 1. /v2/ ease_code app ----------
        print("== /v2/ ==")
        page.goto(f"{BASE}/v2/", wait_until="networkidle", timeout=60000)
        page.wait_for_timeout(2500)
        page.screenshot(path=f"{OUT}/v2-home.png")
        print("title:", page.title())

        # dump visible buttons to understand the flow
        btns = page.locator("button").all_inner_texts()
        print("buttons:", [b.strip()[:24] for b in btns if b.strip()][:18])

        # ---------- 2. portfolio ----------
        print("== /portfolio/ ==")
        page.goto(f"{BASE}/portfolio/", wait_until="networkidle", timeout=60000)
        page.wait_for_timeout(1500)
        page.screenshot(path=f"{OUT}/portfolio-top.png")
        print("portfolio title:", page.title())
        h = page.evaluate("document.body.scrollHeight")
        print("portfolio height:", h)

        # section anchors present?
        ids = page.evaluate(
            "Array.from(document.querySelectorAll('section[id]')).map(s=>s.id)"
        )
        print("sections:", ids)

        # ---------- 3. main site still fine ----------
        print("== / ==")
        page.goto(f"{BASE}/", wait_until="networkidle", timeout=60000)
        page.wait_for_timeout(1500)
        page.screenshot(path=f"{OUT}/main-home.png")
        print("main title:", page.title())

        browser.close()

    print("\n--- console errors ---")
    for e in errors[:15]:
        print(" ", e)
    print("--- failed requests ---")
    for r in requests_failed[:15]:
        print(" ", r)
    if not errors and not requests_failed:
        print("  (none)")


if __name__ == "__main__":
    main()
