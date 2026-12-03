"""End-to-end check of the deployed ease_code app at https://121.4.18.225/v2/.

Walks: home -> 新建训练 -> start simulation -> send a reply -> evaluate.
The key assertion is that the partner bubble shows a NEW line rather than an
echo of the user's own message (the bug fixed in server.ts).
"""
import os
import re

from playwright.sync_api import sync_playwright

BASE = "https://121.4.18.225"
OUT = "/Users/zml/aiwork/easeit/figma-ref/e2e/code"
os.makedirs(OUT, exist_ok=True)

USER_LINE = "听起来很棒，具体是哪家呢？"
PUNCT = re.compile(r"[\s!-/:-@\[-`{-~，。、；：？！（）【】《》“”‘’…—～·]+")


def norm(text):
    return PUNCT.sub("", text).lower()


def bigram(a, b):
    na, nb = norm(a), norm(b)
    if not na or not nb:
        return 0.0
    ga = {na[i:i + 2] for i in range(len(na) - 1)}
    gb = {nb[i:i + 2] for i in range(len(nb) - 1)}
    if not ga or not gb:
        return 0.0
    return 2 * len(ga & gb) / (len(ga) + len(gb))


def main():
    errors = []
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome")
        ctx = browser.new_context(
            viewport={"width": 393, "height": 852},
            device_scale_factor=2,
            ignore_https_errors=True,
        )
        page = ctx.new_page()
        page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
        page.on(
            "console",
            lambda m: errors.append(f"console: {m.text}") if m.type == "error" else None,
        )

        page.goto(f"{BASE}/v2/", wait_until="networkidle", timeout=60000)
        page.wait_for_timeout(2000)

        # ---- 1. open the scenario builder ----
        page.get_by_role("button", name="新建训练").first.click()
        page.wait_for_timeout(1200)
        page.screenshot(path=f"{OUT}/v2-setup.png")

        # ---- 2. start the simulation ----
        start = page.locator("button").filter(has_text="进入").first
        label = start.inner_text().strip()
        print("start button:", label)
        start.click()

        print("waiting for partner opening (LLM ~10-40s)...")
        page.wait_for_timeout(15000)
        page.screenshot(path=f"{OUT}/v2-training.png")
        body = page.inner_text("body")
        print("--- training screen (900 chars) ---")
        print(body[:900])

        # ---- 3. send a reply ----
        boxes = page.locator("input[type=text], textarea")
        print("text boxes:", boxes.count())
        if boxes.count():
            box = boxes.first
            box.fill(USER_LINE)
            page.wait_for_timeout(400)
            page.screenshot(path=f"{OUT}/v2-before-send.png")

            sent = False
            for name in ["发送", "发送消息", "提交"]:
                btn = page.get_by_role("button", name=name)
                if btn.count():
                    btn.first.click()
                    sent = True
                    print("clicked send button:", name)
                    break
            if not sent:
                box.press("Enter")
                print("pressed Enter")

            print("waiting for partner reply...")
            page.wait_for_timeout(16000)
            page.screenshot(path=f"{OUT}/v2-after-reply.png")
            body2 = page.inner_text("body")

            print("\n=== ECHO CHECK ===")
            print(f"occurrences of the user line in page text: {body2.count(USER_LINE)}")

            # Pull the visible bubble texts and compare each against the user line.
            bubbles = page.locator("[data-speaker], .bubble, .chat-msg, [class*=msg]")
            texts = []
            for i in range(min(bubbles.count(), 40)):
                t = bubbles.nth(i).inner_text().strip()
                if t:
                    texts.append(t)
            print("bubble texts found:", len(texts))
            for t in texts[:12]:
                sim = bigram(t, USER_LINE)
                flag = "  <-- ECHO!" if sim >= 0.6 else ""
                print(f"  sim={sim:.2f} | {t[:70]}{flag}")

        # ---- 4. evaluate ----
        for name in ["结束对话", "结束训练", "结束并评估", "完成训练", "生成报告"]:
            btn = page.get_by_role("button", name=name)
            if btn.count():
                print("clicking:", name)
                btn.first.click()
                break
        else:
            print("no evaluate button found; buttons:",
                  [b.strip()[:20] for b in page.locator("button").all_inner_texts() if b.strip()][:20])

        print("waiting for report (LLM up to 150s)...")
        got = False
        for _ in range(30):
            page.wait_for_timeout(5000)
            t = page.inner_text("body")
            if any(k in t for k in ["沟通", "合作", "主张", "同理心"]):
                got = True
                print("report detected")
                break
        page.screenshot(path=f"{OUT}/v2-report.png", full_page=True)
        print("report found:", got)
        print("--- final text (1200) ---")
        print(page.inner_text("body")[:1200])

        browser.close()

    print("\n--- errors ---")
    for e in errors[:10]:
        print(" ", e)
    if not errors:
        print("  (none)")


if __name__ == "__main__":
    main()
