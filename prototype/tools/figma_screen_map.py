#!/usr/bin/env python3
"""生成 Figma 画板 → 原型路由 的权威映射表。

依据：
  page01_screens.json   —— 新 page 01 的 24 个画板
  page01_vs_old.json    —— 新旧画板匹配
  specs_main.json       —— 旧 page 1 的 23 屏语义 key

每个画板归类为：
  SCREEN  独立屏幕
  STATE   某屏幕的另一种状态（首页的"实战辅助按下态"等）
  ASSET   非屏幕（图标/标注/说明板）

输出: screens/_struct/screen_map.json + screens/_struct/screen_map.md
"""
import json
from pathlib import Path

OUT = Path("screens/_struct")
P01 = json.loads((OUT / "page01_screens.json").read_text())
CMP = json.loads((OUT / "page01_vs_old.json").read_text())
OLD = json.loads((OUT / "specs_main.json").read_text())

# 旧 key → 中文名
KEY_NAME = {v["key"]: v["name"] for v in OLD.values()}

# 画板名 → 语义路由（人工依据 Figma 画板名 + 图层内容判定）
BOARD_ROUTE = {
    "主页面1":            ("home",    "首页", "SCREEN"),
    "主页面2":            ("config",  "定义社交 · 第1步（选关系）", "SCREEN"),
    "实战辅助":            ("home",    "首页 · 实战辅助按下态", "STATE"),
    "练习界面":            ("train",   "模拟训练 / 练习界面", "SCREEN"),
    "评估报告1":          ("report",  "评估报告 · 变体1", "SCREEN"),
    "评估报告2":          ("report",  "评估报告 · 变体2", "SCREEN"),
    "对话复盘-建议1":      ("review",  "对话复盘 · 建议1", "SCREEN"),
    "对话复盘-建议2":      ("review",  "对话复盘 · 建议2", "SCREEN"),
    "记录1":              ("records", "历史记录 · 变体1", "SCREEN"),
    "记录2":              ("records", "历史记录 · 变体2", "SCREEN"),
}


def classify(name, w, h):
    if name in BOARD_ROUTE:
        return BOARD_ROUTE[name]
    # 393x852 但未命名 → 按尺寸当 SCREEN
    if w and h and abs(w - 393) < 2 and abs(h - 852) < 2:
        return ("misc", name, "SCREEN")
    return ("asset", name, "ASSET")


def main():
    rows = []
    for s in P01["screens"]:
        route, label, kind = classify(s["name"], s["w"], s["h"])
        best = next((c for c in CMP if c["newId"] == s["id"]), {}).get("best") or {}
        rows.append({
            "figmaId": s["id"],
            "figmaName": s["name"],
            "w": s["w"], "h": s["h"],
            "route": route,
            "label": label,
            "kind": kind,
            "oldNodeId": best.get("oldId"),
            "oldKey": best.get("oldKey"),
            "oldName": best.get("oldName"),
            "textSim": best.get("sim"),
            "sameSize": best.get("sameSize"),
        })

    # 按路由 + 名称排序
    rows.sort(key=lambda r: (r["route"], r["figmaName"], r["figmaId"]))

    (OUT / "screen_map.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1))

    md = ["# Figma Page 01 → 原型路由 映射表", "",
          "来源：`01_高保真产品界面` (4017:11241) 共 24 个顶层画板", "",
          "| Figma ID | 画板名 | 尺寸 | 归类 | 路由 | 说明 | 旧画板 | 文本相似度 |",
          "|---|---|---|---|---|---|---|---|"]
    for r in rows:
        size = f"{r['w']:.0f}×{r['h']:.0f}" if r["w"] and r["h"] else "—"
        old = f"`{r['oldNodeId']}` {r['oldName']}" if r["oldNodeId"] else "—"
        sim = f"{r['textSim']:.3f}" if r["textSim"] is not None else "—"
        md.append(f"| `{r['figmaId']}` | {r['figmaName']} | {size} | {r['kind']} | "
                  f"`{r['route']}` | {r['label']} | {old} | {sim} |")

    md.append("")
    md.append("## 汇总")
    by_route = {}
    for r in rows:
        by_route.setdefault(r["route"], []).append(r)
    for route, rs in sorted(by_route.items()):
        screens = [x for x in rs if x["kind"] == "SCREEN"]
        states = [x for x in rs if x["kind"] == "STATE"]
        assets = [x for x in rs if x["kind"] == "ASSET"]
        md.append(f"- **`{route}`** — 屏幕 {len(screens)} / 状态 {len(states)} / 素材 {len(assets)}")
        for x in screens:
            md.append(f"    - `{x['figmaId']}` {x['figmaName']} — {x['label']}")
        for x in states:
            md.append(f"    - `{x['figmaId']}` {x['figmaName']} — {x['label']}")

    (OUT / "screen_map.md").write_text("\n".join(md))
    print("\n".join(md))


if __name__ == "__main__":
    main()
