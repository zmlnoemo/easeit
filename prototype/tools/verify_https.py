#!/usr/bin/env python3
"""Real-browser verification of https://121.4.18.225 trust + secure context.

Default mode is "strict": no ignore_https_errors, so any certificate problem
surfaces as a real interstitial / error page exactly as a user would see it.
"""
import json
import sys

from playwright.sync_api import sync_playwright

URL = "https://121.4.18.225/"

PROBE = """
async () => {
  const r = {isSecureContext: window.isSecureContext,
             hasMediaDevices: !!(navigator.mediaDevices)};
  try {
    const s = await navigator.mediaDevices.getUserMedia({audio: true});
    r.getUserMedia = 'OK tracks=' + s.getTracks().map(t => t.kind).join(',');
    s.getTracks().forEach(t => t.stop());
  } catch (e) {
    r.getUserMedia = 'FAIL: ' + e.name + ' - ' + e.message;
  }
  try {
    const d = await navigator.mediaDevices.enumerateDevices();
    r.devices = d.map(x => x.kind + ':' + (x.label || '(no label)'));
  } catch (e) {
    r.devices = 'FAIL: ' + e.name;
  }
  return r;
}
"""


def run(ignore_errors: bool):
    out = {}
    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            args=[
                "--use-fake-ui-for-media-stream",
                "--use-fake-device-for-media-stream",
                "--autoplay-policy=no-user-gesture-required",
            ],
        )
        ctx = browser.new_context(
            permissions=["microphone"],
            ignore_https_errors=ignore_errors,
        )
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        resp = None
        try:
            resp = page.goto(URL, wait_until="domcontentloaded", timeout=30000)
            out["http_status"] = resp.status if resp else None
        except Exception as e:
            out["navigation_error"] = str(e)[:400]
        out["title"] = page.title()
        out["url"] = page.url
        try:
            out["body_head"] = page.inner_text("body")[:200]
        except Exception:
            out["body_head"] = ""
        try:
            out["probe"] = page.evaluate(PROBE)
        except Exception as e:
            out["probe"] = "evaluate failed: " + str(e)[:200]
        out["page_errors"] = errors[:5]
        browser.close()
    return out


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "strict"
    res = run(ignore_errors=(mode == "ignore"))
    print(json.dumps(res, indent=2, ensure_ascii=False))
