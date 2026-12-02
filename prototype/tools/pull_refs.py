#!/usr/bin/env python3
"""Pull reference screenshots + design context for the core Easeit screens via Figma MCP.

Usage: python3 pull_refs.py [--shots] [--ctx] [--only ID,ID]
"""
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from figma_mcp_client import call  # noqa: E402

FILE = "9z8fa1Ht7mp0IsjbuB2z5I"
SESSION = "5624a106-dd01-412a-9630-3b3b4f159305"
OUT = "/Users/zml/aiwork/easeit/figma-ref"

# Canonical screens: (nodeId, slug, label)
SCREENS = [
    ("4046:11867", "home",        "首页及主界面"),
    ("4046:11993", "home_v2",     "首页及主界面-变体"),
    ("4046:12121", "home_v3",     "主页面2"),
    ("4046:12394", "records",     "记录页面"),
    ("4046:12835", "records_v2",  "记录页面-变体"),
    ("4021:6836",  "train",       "社交训练功能页面"),
    ("4048:14392", "assist",      "实战辅助界面"),
    ("4049:15115", "report_v2",   "评估报告页面-2"),
    ("4049:15800", "report",      "评估报告页面"),
    ("4049:16054", "report_v2b",  "评估报告页面-2b"),
    ("4049:16346", "review_sug2", "对话复盘-建议2"),
    ("4049:16488", "review_sug1", "对话复盘-建议1"),
    ("4049:16654", "records_v3",  "记录页面-v3"),
]


def pull_shot(node, slug, label):
    out_png = f"{OUT}/{slug}_{node.replace(':', '-')}.png"
    if os.path.exists(out_png) and os.path.getsize(out_png) > 1000:
        print(f"  skip {slug} (exists)")
        return out_png
    res = call("get_screenshot", {
        "fileKey": FILE, "nodeId": node,
        "maxDimension": 1600, "sessionId": SESSION,
    })
    if res.get("result", {}).get("isError"):
        print(f"  ERR {slug}: {res['result']['content'][0]['text'][:200]}")
        return None
    try:
        payload = json.loads(res["result"]["content"][0]["text"])
    except Exception:
        print(f"  ERR {slug}: bad payload")
        return None
    r = subprocess.run(["curl", "-f", "-L", "-s", "-o", out_png, payload["image_url"]])
    size = os.path.getsize(out_png) if os.path.exists(out_png) else 0
    print(f"  ok {slug:12s} {node:14s} {label:22s} {size//1024}KB "
          f"({payload.get('original_width')}x{payload.get('original_height')})")
    return out_png


def pull_ctx(node, slug):
    out_json = f"{OUT}/ctx_{slug}.txt"
    if os.path.exists(out_json):
        print(f"  skip ctx {slug} (exists)")
        return out_json
    res = call("get_design_context", {
        "fileKey": FILE, "nodeId": node, "sessionId": SESSION,
        "clientFrameworks": "react", "clientLanguages": "typescript",
    })
    if res.get("result", {}).get("isError"):
        msg = res["result"]["content"][0]["text"][:300]
        print(f"  ERR ctx {slug}: {msg}")
        return None
    texts = [c["text"] for c in res["result"]["content"] if c.get("type") == "text"]
    body = "\n\n===== NEXT =====\n\n".join(texts)
    with open(out_json, "w") as f:
        f.write(body)
    print(f"  ok ctx {slug:12s} {len(body)//1024}KB")
    return out_json


if __name__ == "__main__":
    args = sys.argv[1:]
    only = None
    for i, a in enumerate(args):
        if a == "--only" and i + 1 < len(args):
            only = set(args[i + 1].split(","))
    os.makedirs(OUT, exist_ok=True)
    do_shots = "--shots" in args or not any(a.startswith("--ctx") for a in args)
    do_ctx = "--ctx" in args or not any(a.startswith("--shots") for a in args)

    targets = [s for s in SCREENS if not only or s[0] in only or s[1] in only]
    print(f"Pulling {len(targets)} screens (shots={do_shots} ctx={do_ctx})")
    for node, slug, label in targets:
        print(f"[{slug}] {node} {label}")
        if do_shots:
            pull_shot(node, slug, label)
        if do_ctx:
            pull_ctx(node, slug)
        time.sleep(0.5)
    print("done")
