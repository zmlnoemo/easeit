#!/usr/bin/env python3
"""归一化层单元测试：把 ease-code/server.ts 的几个 normalizer 抠出来跑。

重点是 normalizeGuidance / normalizeFeedback —— 它们在评测里暴露出一个
真实的顺序 bug：stripMarkdown() 会把 （） 一并删掉，所以「先删括号里的
举例、再 strip」的顺序反了，导致举例文字留在提示文案里（45–90 字，
超出 schema 要求的 15–40 字）。

用法：
    python3 prototype/tools/test_normalizers.py
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TS_SERVER = ROOT / "ease-code" / "server.ts"
TS_NODE = ROOT / "ease-code" / "node_modules" / ".bin" / "tsx"

RUNNER_TS = r"""
import { normalizeGuidance, normalizeFeedback, normalizeEmotion, normalizeEmotionLabel, normalizeStarters, capLine, deriveExpectedEmotion } from './norm_extract.ts';

const CASES = JSON.parse(process.argv[2]);
const out = CASES.map((c) => {
  try {
    switch (c.kind) {
      case 'guidance':
        return { value: normalizeGuidance(c.input, c.fallback) };
      case 'feedback':
        return { value: normalizeFeedback(c.input, c.fallback) };
      case 'emotion':
        return { value: normalizeEmotion(c.input) };
      case 'starters':
        return { value: normalizeStarters(c.input, c.fallback) };
      case 'line':
        return { value: capLine(c.input) };
      case 'label':
        return { value: normalizeEmotionLabel(c.input, c.key) };
      case 'derive':
        return { value: deriveExpectedEmotion(c.traits, c.topic, c.purpose) };
      default:
        return { value: null };
    }
  } catch (e) {
    return { error: String(e) };
  }
});
console.log(JSON.stringify(out));
"""

# 需要抠出来的函数及其依赖
FUNCTIONS = [
    "function stripMarkdown(",
    "function normalizeGuidance(",
    "function normalizeFeedback(",
    "function normalizeEmotion(",
    "function normalizeEmotionLabel(",
    "function strArray(",
    "function str(",
    "function normalizeStarters(",
    "function capLine(",
    "function deriveExpectedEmotion(",
]

# 依赖的模块级常量
CONSTANTS = [
    "const EMOTION_KEYS = [",
    "const EMOTION_ALIASES: Record<string, string> = {",
    "const EMOTION_LABEL_ZH: Record<string, string> = {",
]


def grab(src: str, sig: str) -> str:
    """抠出一个函数（按大括号配对）。

    常量用 grab_block：EMOTION_ALIASES 的值里有嵌套大括号，
    直接按首个 '}' 结束会截断成非法 TS。
    """
    start = src.index(sig)
    i = src.index("{", start)
    depth = 0
    for j in range(i, len(src)):
        if src[j] == "{":
            depth += 1
        elif src[j] == "}":
            depth -= 1
            if depth == 0:
                return src[start : j + 1]
    raise RuntimeError(f"未找到 {sig}")


def grab_block(src: str, sig: str) -> str:
    """抠出一个常量块。

    数组（EMOTION_KEYS = [...]）与对象（EMOTION_ALIASES = {...}）的结束符
    不同，分别处理。
    """
    start = src.index(sig)
    if "[" in sig:
        # 数组：找到配对的 ']'
        i = src.index("[", start)
        depth = 0
        for j in range(i, len(src)):
            if src[j] == "[":
                depth += 1
            elif src[j] == "]":
                depth -= 1
                if depth == 0:
                    end = src.index(";", j) + 1
                    return src[start:end]
        raise RuntimeError(f"未找到 {sig}")
    # 对象：按大括号配对
    i = src.index("{", start)
    depth = 0
    for j in range(i, len(src)):
        if src[j] == "{":
            depth += 1
        elif src[j] == "}":
            depth -= 1
            if depth == 0:
                end = src.index(";", j) + 1
                return src[start:end]
    raise RuntimeError(f"未找到 {sig}")


def build_module(src: str) -> str:
    parts = [
        "const GUIDANCE_MIN_CHARS = 15;",
        "const META_COMMENT_PAT = /^(这|那|她|他|对方|对方)[^，。；]{0,8}(是|打?开|开?始|说|问|回|表示|显得|很|真)[^，。；]{0,12}(信号|对话|会话|回应|消息|一个|很好|不错|成功|自然|顺利|开头|开场)/;",
        "const INTENT_ONLY_PAT = /^(试着|尝试|可以)?(回应|表达|展现|传递|释放|给予|展现|表示|保持)(对方|她|他|她(?:的)?|对方的)?[^，。；]{0,3}(信号|态度|意图|情绪|想法|需求|友好|积极)?[。！]?$/;",
        "const GUIDANCE_MAX_CHARS = 40;",
        "const FEEDBACK_MAX_CHARS = 40;",
        "const LINE_MAX_CHARS = 60;",
    ]
    for sig in CONSTANTS:
        parts.append(grab_block(src, sig))
    for sig in FUNCTIONS:
        parts.append(grab(src, sig))
    # 让它们可被外部导入
    out = "\n\n".join(parts)
    out = out.replace("function normalizeGuidance(", "export function normalizeGuidance(")
    out = out.replace("function normalizeFeedback(", "export function normalizeFeedback(")
    out = out.replace("function normalizeEmotion(", "export function normalizeEmotion(")
    out = out.replace("function normalizeStarters(", "export function normalizeStarters(")
    out = out.replace("function capLine(", "export function capLine(")
    out = out.replace("function normalizeEmotionLabel(", "export function normalizeEmotionLabel(")
    out = out.replace("function deriveExpectedEmotion(", "export function deriveExpectedEmotion(")
    return out


# ---------------------------------------------------------------------------
# 用例
# ---------------------------------------------------------------------------

GUIDANCE_CASES = [
    # (名称, 输入, 期望最大长度, 期望不含的片段)
    ("正常建议", "先肯定她的分享，再问一句具体细节", 40, []),
    (
        "带举例的括号",
        "选择一个具体细节（如五金、颜色、款式）进行称赞，并自然提出一个相关的小问题",
        40,
        ["五金", "款式"],
    ),
    (
        "中文括号带举例",
        "先肯定对方分享的内容（比如新买的包），再问一个具体细节",
        40,
        ["新买的包"],
    ),
    ("markdown 加粗", "**先肯定对方**，再问一个具体细节", 40, ["**"]),
    ("多句只留第一句", "先肯定对方。再问一个细节。最后收尾。", 40, ["最后收尾"]),
    ("方向前缀", "回应方向：先肯定对方，再问一个具体细节", 40, ["方向"]),
    ("空串走兜底", "", 40, []),
    ("超长无括号", "啊" * 100, 40, []),
    # 超长但有句号：在句号处断，不留省略号
    ("超长在句号处断", "先肯定她的分享，再问一句具体细节，最后补充一点自己的感受，让对方感到被重视和尊重。", 40, []),
    # 过短：只说了目标没说动作，走兜底
    ("过短走兜底", "试着回应她的友好信号", 40, []),
    # 只说意图不说动作（长度够但不可执行），也要走兜底
    ("只说意图走兜底", "回应对方的友好信号", 40, []),
    ("只说态度走兜底", "表达积极的态度", 40, []),
    # 评论互动本身而不是指引动作
    ("评论互动走兜底", "她开启了对话，这是一个很好的开始", 40, []),
]

FEEDBACK_CASES = [
    ("正常反馈", "这句回应很自然，接住了对方的话题。", 40, []),
    ("带举例", "回应很自然（比如先肯定再提问），可以再多一点细节。", 40, ["先肯定再提问"]),
    ("多句只留第一句", "第一句反馈。第二句不要。", 40, ["第二句不要"]),
    ("空串走兜底", "", 40, []),
]

EMOTION_CASES = [
    ("英文枚举", "proud", "proud"),
    ("中文别名", "得意", "proud"),
    ("另一个别名", "炫耀", "proud"),
    ("子串匹配", "有点期待哦", "expectant"),
    ("未知兜底", "whatever", "neutral"),
    ("空值兜底", "", "neutral"),
]

LINE_CASES = [
    # (名称, 输入, 期望最大长度)
    ("正常台词", "小林你好呀！我也很高兴认识你。", 60),
    ("超长台词截断", "小林你好，我是盛今楠，也很高兴认识你。刚才我在想，新来的同学可能对社团还不熟悉，不过没关系的，我第一次来的时候也什么都不懂，慢慢来就好。", 60),
    ("刚好在界内", "啊" * 60, 60),
]

DERIVE_CASES = [
    # (名称, traits, topic, purpose, 期望 emotion)
    ("热情同事炫耀", "热情", "处理炫耀", "维系关系", "proud"),
    ("温柔同学破冰", "温柔", "社团破冰", "交朋友", "warm"),
    ("热情朋友婚礼", "热情", "婚礼宴席", "送上真诚祝福", "warm"),
    ("严肃领导聚餐", "严肃", "公司聚餐", "融洽团队关系", "neutral"),
    ("期待语气", "好奇", "面试结果", "得到认可", "expectant"),
    ("困惑语气", "疑惑", "听不懂的地方", "搞清楚", "confused"),
    ("不满语气", "抱怨", "被占便宜", "维护边界", "impatient"),
    ("无特征兜底", "", "", "", "neutral"),
]

LABEL_CASES = [
    # (名称, 输入, emotionKey, 期望)
    ("英文 key 映射", "proud", "proud", "欣喜炫耀"),
    ("正常中文标签", "欣喜", "proud", "欣喜"),
    ("过长描述回退", "友善、放松、略带", "neutral", "平静中性"),
    ("含标点的描述回退", "开心，非常开心", "happy", "开心愉悦"),
    ("超长回退", "这是一个非常长的情绪描述说明", "warm", "温和亲切"),
]

STARTERS_CASES = [
    # (名称, 输入, 期望条数)
    ("正常句子", ["这包真好看，哪家买的呀？", "挺特别的，多少钱？"], 2),
    ("长句也算句子", ["这包真好看，我在店里看到过同款，你觉得怎么样？"], 2),
    ("抽象标签全丢", ["积极肯定", "深入追问"], 0),
    # 「深入追问」是标签（无语气词、无标点、纯动词短语），应被单独丢弃，
    # 保留同组里的真实句子 —— 这正是 per-item 过滤存在的意义。
    ("混合场景只留句子", ["这包真好看，哪家买的呀？", "深入追问"], 2),
    ("短句无语气词也保留", ["挺特别的，多少钱？"], 2),
    ("带括号举例剥掉", ["简单说明一下自己的练习经历（例如：\"是的，我平时在家会帮忙做饭。\"）"], 2),
    # 未加括号的「例如："..."」也要剥，只留引号里的那句
    ("无括号例如剥掉", ["回应问候并介绍自己，例如：\"你好，我叫小林。\""], 2),
    # 舞台指示（"点头说\"...\""）要剥掉，只留说的话
    ("剥舞台指示", ["点头说\"好的王总，我会准时参加\""], 2),
    ("剥舞台指示加回应", ["微笑回应\"收到，正好想和大家聊聊项目进展\""], 2),
    # 指令式参考句（"如果…你可以接着问'…'"）要抽出引号里的那句可说的话，
    # 否则用户一点按钮，填进输入框的是一句指导语而不是他自己要说的话。
    ("指令式抽出引号内容", ["如果他提到了具体不同，你可以接着问\"具体是哪些地方不一样？\"，把话题深入下去。"], 2),
]


def run(cases: list[dict]) -> list[dict]:
    src = TS_SERVER.read_text(encoding="utf-8")
    module = build_module(src)

    tmpdir = TS_SERVER.parent
    (tmpdir / "norm_extract.ts").write_text(module, encoding="utf-8")
    (tmpdir / "norm_runner.ts").write_text(RUNNER_TS, encoding="utf-8")
    try:
        proc = subprocess.run(
            [str(TS_NODE), str(tmpdir / "norm_runner.ts"), __import__("json").dumps(cases, ensure_ascii=False)],
            cwd=str(tmpdir),
            capture_output=True,
            text=True,
            timeout=120,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"tsx 运行失败：\n{proc.stderr[-2000:]}")
        return __import__("json").loads(proc.stdout.strip().splitlines()[-1])
    finally:
        (tmpdir / "norm_extract.ts").unlink(missing_ok=True)
        (tmpdir / "norm_runner.ts").unlink(missing_ok=True)


def main() -> int:
    failures = 0
    print("=" * 70)
    print("归一化层单元测试")
    print("=" * 70)

    # ---- guidance ----
    payload = [
        {"kind": "guidance", "input": c[1], "fallback": "兜底建议"}
        for c in GUIDANCE_CASES
    ]
    results = run(payload)
    print("\n-- normalizeGuidance --")
    for (name, src_text, max_len, forbidden), r in zip(GUIDANCE_CASES, results):
        val = r.get("value", "")
        bad = []
        if len(val) > max_len:
            bad.append(f"长度 {len(val)} > {max_len}")
        for frag in forbidden:
            if frag in val:
                bad.append(f"残留 {frag!r}")
        # 过短 / 只说意图的输入必须换成兜底，而不是原样上屏
        if name in ("过短走兜底", "只说意图走兜底", "只说态度走兜底", "评论互动走兜底") and val != "兜底建议":
            bad.append(f"未走兜底: {val!r}")
        if bad:
            failures += 1
            print(f"  FAIL {name:16} {bad}  → {val[:60]!r}")
        else:
            print(f"  ok   {name:16} ({len(val)} 字) → {val[:52]!r}")

    # ---- feedback ----
    payload = [
        {"kind": "feedback", "input": c[1], "fallback": "兜底反馈"}
        for c in FEEDBACK_CASES
    ]
    results = run(payload)
    print("\n-- normalizeFeedback --")
    for (name, src_text, max_len, forbidden), r in zip(FEEDBACK_CASES, results):
        val = r.get("value", "")
        bad = []
        if len(val) > max_len:
            bad.append(f"长度 {len(val)} > {max_len}")
        for frag in forbidden:
            if frag in val:
                bad.append(f"残留 {frag!r}")
        if bad:
            failures += 1
            print(f"  FAIL {name:16} {bad}  → {val[:60]!r}")
        else:
            print(f"  ok   {name:16} ({len(val)} 字) → {val[:52]!r}")

    # ---- emotion ----
    payload = [{"kind": "emotion", "input": c[1]} for c in EMOTION_CASES]
    results = run(payload)
    print("\n-- normalizeEmotion --")
    for (name, src_text, want), r in zip(EMOTION_CASES, results):
        val = r.get("value", "")
        if val != want:
            failures += 1
            print(f"  FAIL {name:16} want={want} got={val}")
        else:
            print(f"  ok   {name:16} → {val}")

    # ---- starters ----
    payload = [
        {"kind": "starters", "input": c[1], "fallback": ["兜底一", "兜底二"]}
        for c in STARTERS_CASES
    ]
    results = run(payload)
    print("\n-- normalizeStarters --")
    for (name, src_text, want_len), r in zip(STARTERS_CASES, results):
        val = r.get("value", [])
        # 抽象标签整组丢弃后走兜底（2 条）
        expected = want_len if want_len else 2
        if len(val) != expected:
            failures += 1
            print(f"  FAIL {name:16} 期望 {expected} 条，实得 {len(val)} → {val}")
        else:
            print(f"  ok   {name:16} ({len(val)} 条) → {val}")

    # ---- deriveExpectedEmotion ----
    payload = [
        {"kind": "derive", "traits": c[1], "topic": c[2], "purpose": c[3]}
        for c in DERIVE_CASES
    ]
    results = run(payload)
    print("\n-- deriveExpectedEmotion --")
    for (name, traits, topic, purpose, want), r in zip(DERIVE_CASES, results):
        val = r.get("value", "")
        if val != want:
            failures += 1
            print(f"  FAIL {name:16} want={want} got={val}")
        else:
            print(f"  ok   {name:16} → {val}")

    # ---- emotionLabel ----
    payload = [{"kind": "label", "input": c[1], "key": c[2]} for c in LABEL_CASES]
    results = run(payload)
    print("\n-- normalizeEmotionLabel --")
    for (name, src_text, key, want), r in zip(LABEL_CASES, results):
        val = r.get("value", "")
        if val != want:
            failures += 1
            print(f"  FAIL {name:16} want={want} got={val}")
        else:
            print(f"  ok   {name:16} → {val}")

    # ---- capLine ----
    payload = [{"kind": "line", "input": c[1]} for c in LINE_CASES]
    results = run(payload)
    print("\n-- capLine --")
    for (name, src_text, max_len), r in zip(LINE_CASES, results):
        val = r.get("value", "")
        if len(val) > max_len:
            failures += 1
            print(f"  FAIL {name:16} 长度 {len(val)} > {max_len}")
        else:
            print(f"  ok   {name:16} ({len(val)} 字) → {val[:44]!r}")

    print("\n" + "=" * 70)
    if failures:
        print(f"失败 {failures} 项")
        return 1
    print("全部通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
