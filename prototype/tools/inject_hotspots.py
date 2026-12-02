#!/usr/bin/env python3
"""为 app.html 注入交互热区（基于设计稿真实按钮坐标）。
"""
import json
import re
from pathlib import Path

SPECS = Path("screens/_struct/specs_main.json")
APP = Path("screens/generated/app.html")

# 每页定制触发词：页面 key → [(关键词, 目标页), ...]
# 依据设计稿各画板真实文案整理，顺序即优先级（先匹配到的胜出）
PAGE_TRIGGERS = {
    "home": [
        ("模拟训练", "train_select"),
        ("实战辅助", "live_select"),
        ("复盘解析", "records"),
    ],
    "train_select": [
        ("前往自定义选择", "custom_select1"),
        ("自定义训练", "custom_select1"),
        ("进入实战", "live_screen"),
        ("实战", "live_select"),
    ],
    "custom_select1": [
        ("进入模拟练习", "custom_select2"),
        ("Continue", "custom_select2"),
    ],
    "custom_select2": [
        ("进入模拟练习", "practice"),
        ("Continue", "custom_select2b"),
    ],
    "custom_select2b": [
        ("进入模拟练习", "practice"),
        ("进入实战", "live_screen"),
    ],
    "live_select": [
        ("Continue", "live_screen"),
        ("进入实战", "live_screen"),
    ],
    "live_screen": [
        ("结束并评估", "settlement"),
        ("结束", "settlement"),
    ],
    "live_screen2": [
        ("结束并评估", "settlement"),
        ("结束", "settlement"),
    ],
    "practice": [
        ("结束并评估", "settlement"),
        ("结束", "settlement"),
    ],
    "settlement": [
        ("立刻复盘", "review"),
        ("评估报告", "report"),
        ("稍后提醒", "records"),
    ],
    "report": [
        ("对话复盘", "review"),
        ("立刻复盘", "review"),
        ("复盘", "review"),
    ],
    "review": [
        ("1X", "review_suggest1"),
        ("针对练习", "transfer"),
        ("举一反三", "transfer"),
    ],
    "review2": [
        ("1X", "review_suggest1"),
        ("针对练习", "transfer"),
    ],
    "review_suggest1": [
        ("深入解析", "review_suggest2"),
        ("针对练习", "transfer"),
    ],
    "review_suggest2": [
        ("针对练习", "transfer"),
        ("举一反三", "transfer"),
    ],
    "transfer": [
        ("结束并评估", "settlement"),
        ("开始练习", "practice"),
        ("再练一次", "practice"),
    ],
    "records": [
        ("对话复盘", "review"),
        ("评估报告", "report"),
    ],
    "define_social": [
        ("进入模拟练习", "practice"),
    ],
    "define_social2": [
        ("进入模拟练习", "practice"),
    ],
}

# 每页允许的跳转目标（防止误连）
ALLOWED = {
    "home": {"train_select", "live_select", "records"},
    "train_select": {"custom_select1", "live_select", "records"},
    "custom_select1": {"custom_select2", "practice"},
    "custom_select2": {"custom_select2b", "practice", "live_screen"},
    "custom_select2b": {"live_screen", "practice"},
    "live_select": {"live_screen", "practice"},
    "live_screen": {"settlement"},
    "live_screen2": {"settlement"},
    "practice": {"settlement"},
    "settlement": {"report", "review", "records"},
    "report": {"review", "records", "settlement"},
    "review": {"review_suggest1", "records", "transfer"},
    "review_suggest1": {"review_suggest2", "transfer"},
    "review_suggest2": {"transfer", "records"},
    "transfer": {"records", "practice", "settlement"},
    "records": {"review", "report", "train_select"},
    "define_social": {"practice"},
    "define_social2": {"practice"},
    "review2": {"review_suggest1", "records", "transfer"},
}


def collect_texts(node, acc):
    if node.get("t") == "TEXT" and (node.get("text") or "").strip():
        acc.append(node)
    for k in node.get("kids") or []:
        collect_texts(k, acc)


# 几何热区：设计稿中没有明确文案按钮、但交互上可点击的区域
# (x, y, w, h, 目标页, 标签)
GEO_HOTS = {
    "live_screen": [
        (296, 772, 72, 30, "settlement", "结束实战 → 结算"),
    ],
    "report": [
        (24, 780, 345, 46, "review", "查看复盘"),
    ],
    "review": [
        (150, 812, 220, 36, "transfer", "针对练习"),
    ],
    "review_suggest1": [
        (40, 180, 313, 140, "review_suggest2", "深入解析建议"),
    ],
    "transfer": [
        (40, 742, 150, 44, "practice", "暂停 / 再练"),
    ],
    "live_screen2": [
        (296, 772, 72, 30, "settlement", "结束实战 → 结算"),
    ],
}


def main():
    specs = json.loads(SPECS.read_text())
    hot_by_page = {}
    for spec in specs.values():
        key = spec["key"]
        triggers = PAGE_TRIGGERS.get(key)
        allowed = ALLOWED.get(key)
        if not triggers or not allowed:
            continue
        texts = []
        collect_texts(spec["tree"], texts)
        hits, used = [], set()
        for kw, tgt in triggers:
            if tgt not in allowed:
                continue
            for t in texts:
                if t["id"] in used:
                    continue
                raw = t.get("text") or ""
                if kw in raw:
                    used.add(t["id"])
                    w = max(t.get("w") or 60, 24)
                    h = max(t.get("h") or 20, 18)
                    hits.append({
                        "x": round(max(0, (t.get("x") or 0) - 16), 1),
                        "y": round(max(0, (t.get("y") or 0) - 13), 1),
                        "w": round(w + 32, 1), "h": round(h + 26, 1),
                        "go": tgt, "label": f"{raw.strip()[:18]} → {tgt}",
                    })
                    break
        if hits:
            hot_by_page[key] = hits
        # 叠加几何热区（避免与文案热区重叠）
        for (gx, gy, gw, gh, tgt, label) in GEO_HOTS.get(key, []):
            if tgt not in allowed:
                continue
            overlap = False
            for h in hits:
                # 矩形相交即视为重叠
                if (h["x"] < gx + gw and h["x"] + h["w"] > gx and
                        h["y"] < gy + gh and h["y"] + h["h"] > gy):
                    overlap = True
                    break
            if overlap:
                continue
            hits.append({"x": gx, "y": gy, "w": gw, "h": gh,
                         "go": tgt, "label": label})
        hot_by_page[key] = hits

    html = APP.read_text(encoding="utf-8")
    # 幂等：先移除此前注入的所有热区
    html = re.sub(r'<div class="hot"[^>]*></div>', "", html)

    # 逐页精确注入：定位每个 <section ... id="p_xxx"> 的真实结束位置，
    # 用 rfind 找到最后一个 </section>，避免正文内出现同名字符串时错位。
    for key, hits in hot_by_page.items():
        marker = f'id="p_{key}"'
        idx = html.find(marker)
        if idx < 0:
            print(f"  跳过 {key}: 未找到 section")
            continue
        start = html.rfind("<section", 0, idx)
        end = html.find("</section>", idx)
        if start < 0 or end < 0:
            print(f"  跳过 {key}: section 结构异常")
            continue
        divs = "".join(
            f'<div class="hot" data-go="{h["go"]}" data-label="{h["label"]}" '
            f'style="left:{h["x"]}px;top:{h["y"]}px;width:{h["w"]}px;height:{h["h"]}px"></div>'
            for h in hits)
        html = html[:end] + divs + html[end:]
    APP.write_text(html, encoding="utf-8")
    total = sum(len(v) for v in hot_by_page.values())
    print(f"注入热区 {total} 个，覆盖 {len(hot_by_page)} 页")
    for k, v in hot_by_page.items():
        print(f"  {k:16} -> " + ", ".join(h["go"] for h in v))


if __name__ == "__main__":
    main()
