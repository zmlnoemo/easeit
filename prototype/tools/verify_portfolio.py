"""Render the portfolio page and verify the revised sections.

Checks:
  - no console errors / failed requests at desktop and mobile widths
  - the flow section lists 8 page-by-page steps with images
  - the fidelity section is gone
  - the year reads 2025, not 2026
  - every "online experience" link points at /v2/
"""
import os
import re
import sys

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PAGE = "file://" + os.path.join(ROOT, "portfolio", "index.html")
OUT = os.path.join(ROOT, "portfolio", "preview")

os.makedirs(OUT, exist_ok=True)

fails = []


def check(label, cond, detail=""):
    print(("  OK   " if cond else "  FAIL ") + label + (("  " + detail) if detail else ""))
    if not cond:
        fails.append(label)


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome")

        for label, w, h in [("desktop", 1440, 1000), ("mobile", 390, 844)]:
            print(f"== {label} ==")
            errors, failed = [], []
            ctx = browser.new_context(viewport={"width": w, "height": h})
            pg = ctx.new_page()
            pg.on("pageerror", lambda e: errors.append(str(e)))
            pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
            pg.on("requestfailed", lambda r: failed.append(f"{r.url} {r.failure}"))

            pg.goto(PAGE, wait_until="load", timeout=60000)
            pg.wait_for_timeout(2500)

            check(f"{label}: no console errors", not errors, str(errors[:3]))
            check(f"{label}: no failed requests", not failed, str(failed[:3]))

            sections = pg.evaluate("Array.from(document.querySelectorAll('section[id]')).map(s=>s.id)")
            print("   sections:", sections)

            if label == "desktop":
                check("fidelity section removed", "fidelity" not in sections)
                check("flow section exists", "flow" in sections)
                check("feedback section exists", "feedback" in sections)

                kickers = pg.evaluate(
                    "Array.from(document.querySelectorAll('.kicker')).map(k=>k.textContent.trim())"
                )
                print("   kickers:", kickers)
                check(
                    "9 sections numbered 01-09 without gaps",
                    len(kickers) == 9
                    and [k.split(" / ")[0] for k in kickers]
                    == ["01", "02", "03", "04", "05", "06", "07", "08", "09"],
                    str(kickers),
                )

                ppt_refs = pg.evaluate(
                    "document.documentElement.outerHTML.match(/assets\\/ppt|ppt-grid|答辩/g)"
                )
                check("no PPT section or assets", not ppt_refs, str(ppt_refs))

                steps = pg.evaluate(
                    "Array.from(document.querySelectorAll('#flow .step')).map(s=>{"
                    "const i=s.querySelector('img');"
                    "return {no:s.querySelector('.step-no')?.textContent.trim(),"
                    "title:s.querySelector('h3')?.textContent.trim(),"
                    "img:i?i.getAttribute('src'):null,"
                    "natural:i?i.naturalWidth:0};})"
                )
                # lazy-loaded images have no naturalWidth until scrolled into view
                pg.evaluate(
                    "document.querySelectorAll('#flow .step img').forEach(i=>i.loading='eager')"
                )
                pg.wait_for_timeout(2500)
                steps = pg.evaluate(
                    "Array.from(document.querySelectorAll('#flow .step')).map(s=>{"
                    "const i=s.querySelector('img');"
                    "return {no:s.querySelector('.step-no')?.textContent.trim(),"
                    "title:s.querySelector('h3')?.textContent.trim(),"
                    "img:i?i.getAttribute('src'):null,"
                    "natural:i?i.naturalWidth:0};})"
                )
                print("   steps:", len(steps))
                for s in steps:
                    print("    ", s["no"], s["title"][:26], s["img"], "loaded" if s["natural"] else "BROKEN")
                check("8 flow steps present", len(steps) == 8, f"got {len(steps)}")
                check(
                    "all step images loaded",
                    all(s["natural"] > 0 for s in steps),
                    str([s["img"] for s in steps if not s["natural"]]),
                )

                fb = pg.evaluate(
                    "Array.from(document.querySelectorAll('#feedback .fbitem')).map(s=>({"
                    "who:s.querySelector('.fbwho strong')?.textContent.trim(),"
                    "kind:s.querySelector('.fbkind')?.textContent.trim(),"
                    "quote:s.querySelector('blockquote')?.textContent.trim().slice(0,40)}))"
                )
                print("   feedback items:", len(fb))
                for f in fb:
                    print("    ", f["kind"], "|", f["who"], "|", f["quote"])
                check("8 feedback items", len(fb) == 8, f"got {len(fb)}")
                check(
                    "feedback items quote users",
                    all(f["quote"] and f["quote"].startswith("「") for f in fb),
                )

                body = pg.inner_text("body")
                check("year is 2025", "2025" in body and "2026" not in body)
                check("no '2026' anywhere", "2026" not in body)

                links = pg.evaluate(
                    "Array.from(document.querySelectorAll('a[href*=\"121.4.18.225\"]')).map(a=>a.getAttribute('href'))"
                )
                print("   online links:", links)
                check("all online links use /v2/", all(l.endswith("/v2/") for l in links), str(links))

            # full-page screenshot
            pg.screenshot(path=f"{OUT}/{label}-full.jpg", full_page=True, type="jpeg", quality=82)

            if label == "desktop":
                for sec in ("flow", "feedback"):
                    pg.evaluate(f"document.getElementById('{sec}').scrollIntoView()")
                    pg.wait_for_timeout(1200)
                    pg.screenshot(path=f"{OUT}/desktop-{sec}.jpg", type="jpeg", quality=85)

            ctx.close()

        browser.close()

    print("\n=== %d failure(s) ===" % len(fails))
    for f in fails:
        print("  -", f)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
