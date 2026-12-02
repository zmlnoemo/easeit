#!/usr/bin/env python3
"""Build a manifest of everything salvaged into figma-ref/ for the Easeit rebuild.

Reads the local artifacts (screenshots, cached design context, design tokens) and
emits figma-ref/MANIFEST.json plus figma-ref/MANIFEST.md.
"""
import json
import os
import re
import subprocess

OUT = "/Users/zml/aiwork/easeit/figma-ref"
FILE_KEY = "9z8fa1Ht7mp0IsjbuB2z5I"

# slug, nodeId, label, screenshot basename, ctx basename (or None), notes
SCREENS = [
    ("home",        "4046:11867", "首页及主界面",       "home_4046-11867.png",          None, "MCP get_screenshot OK (fresh, 393x852)"),
    ("home_v2",     "4046:11993", "首页及主界面-变体",   "home_v2_4046-11993.png",       None, "MCP get_screenshot OK (fresh, 393x852)"),
    ("home_v3",     "4046:12121", "主页面2",            "home_v3_4046-12121.png",       None, "MCP get_screenshot OK (fresh, 393x852)"),
    ("records",     "4046:12394", "记录页面",           "records_4046-12394.png",       None, "MCP get_screenshot OK (fresh, 393x852)"),
    ("records_v2",  "4046:12835", "记录页面-变体",      "records_v2_4046-12835.png",    None, "MCP get_screenshot OK (fresh, 393x852)"),
    ("train",       "4021:6836",  "社交训练功能页面",     "train_4021-6836.png",          None, "MCP get_screenshot OK (fresh, 393x852)"),
    ("assist",      "4048:14392", "实战辅助界面",        "assist_4048-14392_cached.png", None, "MCP QUOTA EXHAUSTED; screenshot from Nov cache (4049:24015 '实战辅助')"),
    ("report_v2",   "4049:15115", "评估报告页面-2",      None,                           None, "MCP QUOTA EXHAUSTED; no screenshot recovered (评估报告2 variant)"),
    ("report",      "4049:15800", "评估报告页面",        "report_4049-15800_cached.png", None, "MCP QUOTA EXHAUSTED; screenshot from Nov cache (4049:24316 '评估报告1')"),
    ("report_v2b",  "4049:16054", "评估报告页面-2b",     None,                           None, "MCP QUOTA EXHAUSTED; no screenshot recovered (评估报告2 variant)"),
    ("review_sug2", "4049:16346", "对话复盘-建议2",      "review_sug2_4049-16346_cached.png", None, "MCP QUOTA EXHAUSTED; screenshot from Nov cache (4049:26308)"),
    ("review_sug1", "4049:16488", "对话复盘-建议1",      "review_sug1_4049-16488_cached.png", None, "MCP QUOTA EXHAUSTED; screenshot from Nov cache (4049:26452)"),
    ("records_v3",  "4049:16654", "记录页面-v3",         "records_v3_4049-16654_cached.png", None, "MCP QUOTA EXHAUSTED; screenshot from Nov cache (4049:24586 '记录1')"),
]


def dims(path):
    if not os.path.exists(path):
        return None
    out = subprocess.run(["sips", "-g", "pixelWidth", "-g", "pixelHeight", path],
                         capture_output=True, text=True).stdout
    w = re.search(r"pixelWidth:\s*(\d+)", out)
    h = re.search(r"pixelHeight:\s*(\d+)", out)
    return (int(w.group(1)), int(h.group(1))) if w and h else None


def main():
    rows = []
    for slug, node, label, shot, ctx, note in SCREENS:
        sp = os.path.join(OUT, shot) if shot else None
        d = dims(sp) if sp else None
        rows.append({
            "slug": slug, "nodeId": node, "label": label,
            "screenshot": os.path.basename(sp) if sp else None,
            "dims": f"{d[0]}x{d[1]}" if d else None,
            "oversize": bool(d and (d[0] > 393 or d[1] > 852)),
            "ctx_file": ctx,
            "ctx_present": bool(ctx and os.path.exists(os.path.join(OUT, ctx))),
            "notes": note,
        })

    ctx_files = []
    for fn in sorted(os.listdir(OUT)):
        if fn.startswith("ctx_") and fn.endswith(".txt"):
            p = os.path.join(OUT, fn)
            ctx_files.append({"file": fn, "bytes": os.path.getsize(p),
                              "lines": sum(1 for _ in open(p, errors="replace"))})

    manifest = {
        "fileKey": FILE_KEY,
        "fileName": "ASD低高保真",
        "mcp_status": "RATE LIMIT EXHAUSTED (Starter plan, team 1252255718816443852, 20 calls/month)",
        "mcp_calls_succeeded": [
            "get_screenshot x6 (home, home_v2, home_v3, records, records_v2, train)",
        ],
        "mcp_calls_failed": [
            "get_screenshot x7 (assist, report_v2, report, report_v2b, review_sug2, review_sug1, records_v3)",
            "get_design_context x0 succeeded (all blocked)",
            "get_variable_defs (blocked)",
        ],
        "screens": rows,
        "ctx_files": ctx_files,
        "tokens": ["variable_defs.json", "figma_styles.json", "style_values.json", "palette_audit.json"],
        "other_refs": ["page01_meta.txt (full page01 node tree XML, 393x852 frames w/ ids)",
                       "linked_1_4017-11241.png (page01 canvas export)",
                       "linked_2_4017-13169.png (page02 canvas export)",
                       "records2_cached.png", "train2_4021-6937_cached.png",
                       "render_report_official.png", "render_report_detail_official.png",
                       "offline_practice.png", "offline_review.png", "offline_report.png"],
    }
    with open(os.path.join(OUT, "MANIFEST.json"), "w") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    lines = ["# Easeit Figma Reference Manifest", "",
             "File: `ASD低高保真` (`%s`)" % FILE_KEY, "",
             "**MCP status:** RATE LIMIT EXHAUSTED — Starter plan, team `1252255718816443852`, 20 calls/month.", "",
             "| slug | nodeId | label | screenshot | dims | ctx | notes |",
             "|---|---|---|---|---|---|---|"]
    for r in rows:
        lines.append("| %s | `%s` | %s | %s | %s | %s | %s |" % (
            r["slug"], r["nodeId"], r["label"],
            r["screenshot"] or "— MISSING —",
            r["dims"] or "—",
            "yes" if r["ctx_present"] else ("n/a" if r["ctx_file"] else "no"),
            r["notes"]))
    lines += ["", "## Cached design context (Nov 2026, node ids differ from targets)", "",
              "| file | bytes | lines |", "|---|---|---|"]
    for c in ctx_files:
        lines.append("| %s | %d | %d |" % (c["file"], c["bytes"], c["lines"]))
    lines += ["", "## Tokens", ""]
    for t in manifest["tokens"]:
        lines.append("- `%s`" % t)
    lines += ["", "## Other references", ""]
    for o in manifest["other_refs"]:
        lines.append("- %s" % o)
    with open(os.path.join(OUT, "MANIFEST.md"), "w") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
