#!/usr/bin/env python3
"""把 MCP 生成的高保真画板接入可交互原型。

架构：
  - 每张 MCP 画板是一份独立 HTML，被原型的 <iframe id="mcpSkin"> 加载
  - iframe 内部由 mcp_skin.js 按「文本内容」定位可交互元素并绑定点击
  - 点击通过 postMessage 上报给父页面 app.js，由原型状态机执行导航

  为什么在 iframe 内部定位而不是外部算坐标：
  MCP 画板用 Figma 绝对定位，不同节点的坐标系原点不一致（GROUP 节点
  尤其明显，同一元素在不同屏会差 3000+ px），外部测量极易错位。
"""
import base64
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
GEN = ROOT / "screens" / "generated"

# nodeId -> (文件名词, 原型 page id, 导航标题)
# 内容依据 screens/_struct/file_full.json 的节点树核对
BOARDS = [
    ("1213:1809", "P1_主页面",      "home",   "易思"),
    ("1041:2084", "P1a_定义社交",    "config", "自定义训练"),
    ("1362:2768", "P1a2_定义社交1",  "config", "自定义训练"),
    ("1288:1437", "P3_报告详情",     "train",  "模拟练习"),
    ("1202:1090", "P2_模拟训练",     "report", "评估报告"),
    ("1273:1703", "P3_评估报告",     "report", "评估报告"),
    ("1193:1877", "P5_复盘A",        "review", "对话复盘"),
    ("1143:1469", "P4_实战_无辅助",  "live",   "实战辅助"),
    ("1207:1095", "P4_实战_有辅助",  "live",   "实战辅助"),
]
# 页面 -> 皮肤（按顺序，第一个为默认）
PAGE_SKINS = {
    "home":   ["P1_主页面"],
    "config": ["P1a_定义社交", "P1a2_定义社交1"],
    "train":  ["P3_报告详情"],
    "report": ["P3_评估报告", "P2_模拟训练"],
    "review": ["P5_复盘A"],
    "live":   ["P4_实战_有辅助", "P4_实战_无辅助"],
}

# 交互映射：皮肤 -> [(界面文字, 动作, 参数)]
# 动作由 app.js 的 handleSkinAction 消费
ACTIONS = {
    "P1_主页面": [
        ("模拟训练", "goto", "config"),
        ("实战辅助", "goto", "live"),
        ("复盘解析", "goto", "review"),
        ("张美玲", "goto", "report"),
        ("处理炫耀", "goto", "report"),
    ],
    "P1a_定义社交": [
        ("进入模拟练习", "startTrain", ""),
        ("温柔", "set", "性格|温柔"),
        ("热情", "set", "性格|热情"),
        ("严肃", "set", "性格|严肃"),
        ("朋友", "setRel", "朋友"),
        ("同学", "setRel", "同学"),
        ("同事", "setRel", "同事"),
        ("社团破冰", "set", "主题|社团破冰"),
        ("交朋友", "set", "目的|交朋友"),
    ],
    "P1a2_定义社交1": [
        ("进入实战", "goto", "live"),
        ("进入模拟练习", "startTrain", ""),
    ],
    "P3_报告详情": [
        ("结束并评估", "goto", "report"),
        ("语义提示", "toggleSem", ""),
        ("内容提示", "toggleCon", ""),
        ("模拟练习进行中", "noop", ""),
    ],
    "P3_评估报告": [
        ("评估报告", "goto", "review"),
    ],
    "P2_模拟训练": [
        ("评估报告", "goto", "review"),
    ],
    "P5_复盘A": [
        ("张美玲", "goto", "drill"),
        ("给你介绍一下", "sentence", "1"),
    ],
    "P4_实战_有辅助": [
        ("实战进行中", "liveEnd", ""),
    ],
    "P4_实战_无辅助": [
        ("实战进行中", "liveEnd", ""),
    ],
}


def b64url(obj):
    raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def main():
    skins = {}
    for node_id, name, page, title in BOARDS:
        p = GEN / f"MCP_{name}.html"
        if not p.exists():
            # 降级：MCP 配额未恢复时，回退到此前已导出的 Figma 离线渲染版
            alt = None
            for cand in GEN.glob(f"{name}_*.html"):
                alt = cand
                break
            if alt:
                print(f"  ~ {name:16} -> {page}  (降级：{alt.name})")
                # 生成 iframe 适配版
                legacy = GEN / f"MCPlegacy_{name}.html"
                import subprocess, sys as _sys
                subprocess.run([_sys.executable,
                                str(ROOT / "tools" / "adapt_legacy.py"),
                                str(alt), str(legacy)],
                               capture_output=True, text=True)
                skins[name] = {
                    "node": node_id, "page": page, "title": title,
                    "src": f"./screens/generated/MCPlegacy_{name}.html",
                    "map": b64url([{"text": t, "action": a, "arg": g}
                                   for (t, a, g) in ACTIONS.get(name, [])]),
                    "degraded": True,
                }
                continue
            print(f"  skip {name} (未迁移)")
            continue
        skins[name] = {
            "node": node_id,
            "page": page,
            "title": title,
            "src": f"./screens/generated/MCP_{name}.html",
            "map": b64url([{"text": t, "action": a, "arg": g}
                           for (t, a, g) in ACTIONS.get(name, [])]),
        }
        print(f"  ✓ {name:16} -> {page}")

    out = {"skins": skins, "pageSkins": PAGE_SKINS}
    target = ROOT / "screens" / "mcp_skins.json"
    target.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n{len(skins)} 张皮肤 -> {target}")


if __name__ == "__main__":
    main()
