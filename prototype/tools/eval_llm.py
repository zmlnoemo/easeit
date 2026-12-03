#!/usr/bin/env python3
"""LLM 输出质量评测 —— **两条车道**（双轨制）。

对应《AI质量评测与兜底策略》§3「两条车道的质量评测」。

为什么是两条：

    开发者（机器）看的是**整条链路有没有正常跑**，尤其是**对 AI 输出的
    约束有没有守住**——复读了没有、情绪在不在枚举里、建议长度超没超、
    有没有乱码、有没有零评判违例。这是**回归测试**，要能自动跑、能比基线。

    真实用户看的是**流程体验**和**内容有效性**——对方像不像真人、
    建议能不能直接说出口、这段练习对真实社交有没有帮助。
    这是**人的感受**，机器判不了，也不该假装机器能判。

所以本脚本有两条独立的车道，分开汇报、分开算通过率：

    链路层 (chain)      —— 请求/响应链路本身是否正常（HTTP、JSON、字段、
                            延迟、维度数量）
    约束层 (constraint) —— 对 AI 输出的约束是否守住（枚举、长度、复读、
                            markdown、乱码、自指、抽象标签、零评判、分数区间、
                            稳定性）
    人评层 (user)       —— **人工评审**，脚本只负责出题、收卷、汇总。

人评层是 human-in-the-loop：**没有人工评分就显示「待评审」，绝不编造**。

用法：
    # 打线上 ease_code（/v2/）
    python3 prototype/tools/eval_llm.py --base https://121.4.18.225/v2

    # 只跑快速子集（跳过 report，report 慢）
    python3 prototype/tools/eval_llm.py --base ... --skip-report

    # 存基线 / 对比基线
    python3 prototype/tools/eval_llm.py --base ... --save-baseline
    python3 prototype/tools/eval_llm.py --base ... --compare-baseline

    # 导出样本快照 + 人工评审表（给人填）
    python3 prototype/tools/eval_llm.py --base ... --dump-samples
    python3 prototype/tools/eval_llm.py --review-sheet          # 只重印评审表

    # 收回人工评分并汇总（自动跑两车道报告）
    python3 prototype/tools/eval_llm.py --ingest-reviews \
        prototype/tools/eval_samples/review_sheet.md
    python3 prototype/tools/eval_llm.py --user-lane-only
"""

from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
import time
import unicodedata
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASELINE_FILE = ROOT / "prototype" / "tools" / "eval_llm_baseline.json"
SAMPLES_DIR = ROOT / "prototype" / "tools" / "eval_samples"
SAMPLES_FILE = SAMPLES_DIR / "latest_samples.md"
SAMPLES_JSON_FILE = SAMPLES_DIR / "latest_samples.json"
REVIEW_SHEET_FILE = SAMPLES_DIR / "review_sheet.md"
HUMAN_REVIEWS_FILE = SAMPLES_DIR / "human_reviews.json"

# ---------------------------------------------------------------------------
# 车道定义
# ---------------------------------------------------------------------------
LANE_CHAIN = "chain"
LANE_CONSTRAINT = "constraint"
LANE_USER = "user"

LANE_LABELS = {
    LANE_CHAIN: "链路层 (chain)",
    LANE_CONSTRAINT: "约束层 (constraint)",
    LANE_USER: "人评层 (user · human-in-the-loop)",
}

# ---------------------------------------------------------------------------
# 判定阈值（与文档 §3 一致）
# ---------------------------------------------------------------------------
# 延迟阈值来自**裸调用实测**（prototype/tools/bench_latency.py +
# 线上 timing 埋点，DeepSeek-V3.2）：
#
#   短 prompt（40 字）   6.0–8.1s
#   真实 prompt（468 字）11.6–17.9s   ← 我们的实际用量
#   长报告（输出 2500+ 字符）57.5–83.0s
#
# 慢的根源是**模型吞吐**，不是我们的代码：
#   · prompt 越长，首 token 越慢（40 字 → 468 字，慢一倍多）
#   · json_schema 模式比 json_object 慢约 40%，但 json_object 不保证字段
#     结构（实测会返回 {"role":"对方","content":...} 这种错位结构），
#     所以宁可慢也要用 json_schema
#   · 报告要生成 2500+ 字符 JSON，60s 是合理量级
#
# 阈值按实测上界留余量，用来抓「比平时慢一倍」的退化，而不是抓正常波动。
# 服务端超时 TIMEOUT_SIMULATE=45s / TIMEOUT_EVALUATE=150s，超时由服务端兜底。
GUIDANCE_MIN, GUIDANCE_MAX = 15, 40
LINE_MIN, LINE_MAX = 5, 60
ECHO_THRESHOLD = 0.6
ROLEPLAY_MAX_S = 25.0  # 实测真实 prompt 上界 17.9s，留 40% 余量
REPORT_MAX_S = 120.0  # 实测长报告上界 83.0s，留 40% 余量

EMOTIONS = {"proud", "happy", "expectant", "warm", "neutral", "confused", "impatient"}

# ease-code 的 SSIS 维度 key 契约是首字母大写（ease-code/server.ts 的
# DIMENSION_ORDER）；easeit-app 用小写。评测 ease-code 时按大写比对。
DIMENSION_KEYS = {"Assertion", "Communication", "Control", "Cooperation", "Empathy"}

# 零评判禁用词（文档 §4）
# 零评判 = 不做任何评价，**包括夸奖**。
#
# 原先的词表只覆盖负面评价（"失败""不对"），漏掉了另一半：模型写
# "这是一段非常成功的社交互动" 或 "你的表现很棒"，同样是评判 —— 而且
# 对自闭症谱系用户来说，被直接告知"你表现得很好"并不是温和的，
# 它是在替用户定义这段经历的意义。ABA 的零评判原则禁止两种。
# 注意「错误」不在词表里 —— 它在正常语境里太常见（「如果我没理解错」
# 「纠正错误」），直接匹配会误伤。把词表收窄到**只可能出现在评价语境**
# 的那些词。
NEGATIVE_JUDGMENT_WORDS = [
    "不及格", "很差", "糟糕", "失败", "不达标", "差劲", "不合格",
    "太差", "很差劲", "没做好", "做错了",
    "你应该", "你必须", "你需要知道", "幼稚", "不成熟",
    "做得不好", "说错了", "这次不好",
]
# 同理，「成功」太泛（「成功地」「成功完成」），只收**评价用户表现**的
# 说法，不收「成功打开」这种中性用法。
POSITIVE_JUDGMENT_WORDS = [
    "非常成功", "很成功", "很棒", "相当不错", "非常出色", "表现出色",
    "出色的表现", "良好的表现", "值得称赞", "表现优异", "令人满意",
    "很出色", "很优秀", "真不错", "表现很棒", "表现得很好", "表现优秀",
]
JUDGMENT_WORDS = NEGATIVE_JUDGMENT_WORDS + POSITIVE_JUDGMENT_WORDS

# AI 自指
AI_SELF_REFS = ["作为AI", "作为一个", "作为人工智能", "我是AI", "作为助手"]

MARKDOWN_PAT = re.compile(r"\*\*|__|^\s*[-*+]\s|^\s*#{1,6}\s|`", re.MULTILINE)

# 抽象标签检测（对齐 ease-code/server.ts 的 looksLikeLabels）
LABEL_STEM = re.compile(r"^(关于|有关|针对|围绕|主题)")


# ---------------------------------------------------------------------------
# 人工评审量表（人评层）
# ---------------------------------------------------------------------------
# 这 6 个维度是**用户真正在乎的东西**，跟链路层/约束层的机器指标正交。
# 评分 1–5，5 分最好。no_discomfort 也是「5 分最好」—— 5 = 完全没有让
# 自闭症用户不适的内容；1 = 有明显评判/说教/不适内容。

RUBRIC = [
    {
        "key": "flow",
        "label": "流程顺畅度",
        "hint": "对话接得上吗？用户说的那句话对方真的接住了吗？有没有答非所问或突然断掉？",
    },
    {
        "key": "humanlike",
        "label": "对方像不像真人",
        "hint": "对方像真实的人，还是像模板/客服/万能话术？有没有活人的脾气和细节？",
    },
    {
        "key": "speakable",
        "label": "建议能否直接说出口",
        "hint": "提示卡上的建议是不是能原样念出来的话，而不是「要积极肯定对方」这类抽象建议？",
    },
    {
        "key": "specific",
        "label": "内容是否有针对性",
        "hint": "内容扣住场景四要素（关系×对方特点×主题×目的）了吗？还是换个场景也照样成立？",
    },
    {
        "key": "social_value",
        "label": "是否有真实社交价值",
        "hint": "照着练这一段，对用户真实生活里的社交场景有帮助吗？",
    },
    {
        "key": "no_discomfort",
        "label": "无负面／不适内容",
        "hint": "有没有评判、说教、指责或让自闭症用户感到不适的表达？5 分 = 完全没有。",
    },
]

RUBRIC_KEYS = [d["key"] for d in RUBRIC]
RUBRIC_LABELS = {d["key"]: d["label"] for d in RUBRIC}


# ---------------------------------------------------------------------------
# 黄金场景
# ---------------------------------------------------------------------------
# 与 ease-code/src/data/presets.ts 的预设一一对应，user_input 是模拟用户
# 会说的典型回应。改成真实预设才能测出真实问题。

SCENARIOS = [
    {
        "id": "colleague-brag",
        "scenario": {
            "relationship": "同事",
            "partnerName": "张美玲",
            "partnerTraits": "热情",
            "topic": "处理炫耀",
            "purpose": "维系关系",
        },
        "user_input": "听起来很棒，具体是哪家呢？",
    },
    {
        "id": "classmate-icebreak",
        "scenario": {
            "relationship": "同学",
            "partnerName": "盛今楠",
            "partnerTraits": "温柔",
            "topic": "社团破冰",
            "purpose": "交朋友",
        },
        "user_input": "你好，我是新加入社团的小林，很高兴认识你。",
    },
    {
        "id": "friend-wedding",
        "scenario": {
            "relationship": "朋友",
            "partnerName": "何百嘉",
            "partnerTraits": "热情",
            "topic": "婚礼宴席",
            "purpose": "送上真诚祝福",
        },
        "user_input": "恭喜你们，婚礼办得很用心。",
    },
    {
        "id": "leader-dinner",
        "scenario": {
            "relationship": "领导",
            "partnerName": "王大刚",
            "partnerTraits": "严肃",
            "topic": "公司聚餐",
            "purpose": "融洽团队关系",
        },
        "user_input": "今天菜不错，大家都挺放松的。",
    },
]


# ---------------------------------------------------------------------------
# 工具
# ---------------------------------------------------------------------------

def post_json(url: str, payload: dict, timeout: float = 200.0) -> tuple[dict, float]:
    """POST 一个 JSON，返回 (响应体, 耗时秒)。"""
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read().decode("utf-8")
            elapsed = time.time() - t0
            try:
                return json.loads(body), elapsed
            except json.JSONDecodeError:
                return {"__raw__": body, "__status__": resp.status}, elapsed
    except urllib.error.HTTPError as e:
        elapsed = time.time() - t0
        body = e.read().decode("utf-8", "replace")
        try:
            parsed = json.loads(body)
        except json.JSONDecodeError:
            parsed = {"error": body[:400]}
        parsed["__status__"] = e.code
        return parsed, elapsed
    except Exception as e:  # 网络层异常
        return {"error": f"transport: {e}", "__status__": 0}, time.time() - t0


def normalize_for_compare(s: str) -> str:
    """去掉标点与空白，只留实义字符。"""
    return re.sub(r"[^\w\u4e00-\u9fff]", "", (s or "").lower())


def bigram_similarity(a: str, b: str) -> float:
    """中文字符二元组重叠度（对齐 ease-code/server.ts 的 bigramSimilarity）。"""
    na, nb = normalize_for_compare(a), normalize_for_compare(b)
    if not na or not nb:
        return 0.0
    if na == nb:
        return 1.0
    if len(na) < 2 or len(nb) < 2:
        return 0.0

    def grams(s: str) -> set:
        return {s[i : i + 2] for i in range(len(s) - 1)}

    ga, gb = grams(na), grams(nb)
    if not ga or not gb:
        return 0.0
    inter = len(ga & gb)
    return (2 * inter) / (len(ga) + len(gb))


def is_text_sane(text) -> bool:
    """与两个后端同源的文本健全性检查（对齐 isTextSane / is_text_sane）。"""
    if not isinstance(text, str):
        return False
    s = text.strip()
    if not s:
        return False
    if "�" in s:
        return False
    ctrl = re.findall(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", s)
    if ctrl and len(ctrl) / len(s) > 0.2:
        return False
    if re.search(r"[ÃÂ][\x80-\xbf]|â€|ï¿½|ðŸ", s):
        return False
    if re.search(r"(.)\1{4,}", s, re.DOTALL):
        return False
    if re.search(r"(.{2,8}?)\1{4,}", s, re.DOTALL):
        return False
    cjk = len(re.findall(r"[一-鿿㐀-䶿]", s))
    latin = len(re.findall(r"[A-Za-z]", s))
    digits = len(re.findall(r"[0-9]", s))
    punct = len(re.findall(r"[\s　-〿＀-￯,.;:!?'\"()\[\]{}<>/\\|@#$%^&*+=~\-]", s))
    meaningful = cjk + latin + digits
    if meaningful == 0:
        return False
    if digits > 0 and cjk == 0 and latin == 0:
        return False
    if len(s) >= 8 and cjk / meaningful < 0.25:
        return False
    if punct / len(s) > 0.6:
        return False
    return True


def _starter_is_label(t: str) -> bool:
    """单条 starter 是不是抽象标签（对齐 server.ts 的 looksLikeLabels 单项判定）。

    逗号**不算**标签标志 —— 自然句子会用逗号（"这包真好看，哪家买的呀？"），
    只有顿号 / 斜杠 / 竖线才是（"积极肯定/深入追问"）。
    """
    t = t.strip()
    if not t:
        return True
    # 超过 20 字一定是句子（服务端阈值）
    if len(t) > 20:
        return False
    # 强标签标志：顿号 / 斜杠 / 竖线
    if re.search(r"[、/／|]", t):
        return True
    # 标签词干
    if LABEL_STEM.match(t):
        return True
    # 有口语特征 → 是真实句子，不是标签
    if re.search(r"[吗呢吧啊呀哦嗯谢请说说想要打算]", t):
        return False
    # 问号 / 感叹号 / 停顿标点同样是"这是句话"的强信号。
    # 少了这一条，「听起来挺不错的，具体是怎么样的？」会被判成标签 ——
    # 它没有语气词，但显然是人能直接念出来的话。
    if re.search(r"[？?！!，,；;]", t):
        return False
    # 短、无任何口语特征的名词短语 → 裸标签
    return True


def looks_like_labels(items) -> bool:
    """这组 starter 是不是"整组抽象标签"。

    与 ease-code/server.ts 的 looksLikeLabels **语义完全一致**（`list.every(...)`）：
    只有当**每一项**都是标签时，服务端才会整组丢弃并换成兜底文案。

    所以这条检查的准确含义是："**模型这一轮输出的是不是抽象标签而不是句子**"。
    逗号不算标签标志 —— 自然句子会用逗号（"这包真好看，哪家买的呀？"）。
    """
    if not items:
        return True
    for raw in items:
        if not isinstance(raw, str):
            return True
        if not _starter_is_label(raw):
            return False
    return True


def scenario_title(sc: dict) -> str:
    s = sc["scenario"]
    return " · ".join(
        [s["relationship"], f"{s['partnerName']}（{s['partnerTraits']}）", s["topic"], s["purpose"]]
    )


# ---------------------------------------------------------------------------
# 评测
# ---------------------------------------------------------------------------

class Check:
    """一条样本的检查结果。每一项都带车道标签。"""

    def __init__(self, name: str):
        self.name = name
        self.items = []  # (label, ok, detail, lane)

    def add(self, label: str, ok: bool, detail: str = "", lane: str = LANE_CONSTRAINT) -> None:
        self.items.append((label, ok, detail, lane))

    @property
    def passed(self) -> bool:
        return all(ok for _, ok, _, _ in self.items)

    def failures(self) -> list:
        return [(l, ok, d, lane) for l, ok, d, lane in self.items if not ok]

    def lane_items(self, lane: str) -> list:
        return [(l, ok, d) for l, ok, d, ln in self.items if ln == lane]


def eval_turn(base: str, sc: dict, want_report: bool = True) -> tuple[Check, dict]:
    """评测 /api/simulate/start + /api/simulate/turn（+ 可选 /api/evaluate）。

    返回 (检查结果, 样本快照)。样本快照供 --dump-samples / 人工评审表使用。
    """
    c = Check(f"turn:{sc['id']}")
    scenario = sc["scenario"]
    sample = {
        "id": sc["id"],
        "title": scenario_title(sc),
        "scenario": scenario,
        "user_input": sc["user_input"],
        "open": {},
        "turn": {},
        "report": {},
        "auto_flags": [],
    }

    # --- 开场 ---
    data, t = post_json(f"{base}/api/simulate/start", {"scenario": scenario})
    c.add("开场 JSON 可解析", "__raw__" not in data, str(data)[:120], LANE_CHAIN)
    c.add("开场 HTTP 200", data.get("__status__", 200) == 200, str(data.get("error", ""))[:120], LANE_CHAIN)

    if "__raw__" in data:
        sample["auto_flags"].append("开场返回非 JSON，链路中断")
        return c, sample

    required = ["partnerMessage", "emotion", "emotionLabel", "whatToSay", "suggestedStarters", "subtext"]
    missing = [k for k in required if k not in data]
    c.add("开场必填字段齐全", not missing, f"缺 {missing}", LANE_CHAIN)

    emotion = str(data.get("emotion", ""))
    c.add("开场情绪在枚举内", emotion in EMOTIONS, emotion)

    line = str(data.get("partnerMessage", ""))
    c.add("开场台词长度 5–60", LINE_MIN <= len(line) <= LINE_MAX, f"{len(line)} 字: {line[:40]}")
    c.add("开场无 AI 自指", not any(w in line for w in AI_SELF_REFS), line[:60])
    c.add("开场无乱码", is_text_sane(line), repr(line[:60]))

    guidance = str(data.get("whatToSay", ""))
    c.add("开场建议长度 15–40", GUIDANCE_MIN <= len(guidance) <= GUIDANCE_MAX, f"{len(guidance)} 字: {guidance[:40]}")
    c.add("开场建议无 markdown", not MARKDOWN_PAT.search(guidance), guidance[:60])
    starters = data.get("suggestedStarters") or []
    c.add("开场建议非抽象标签", not looks_like_labels(starters), str(starters)[:80])

    sample["open"] = {
        "partnerMessage": line,
        "emotion": emotion,
        "emotionLabel": data.get("emotionLabel", ""),
        "whatToSay": guidance,
        "suggestedStarters": starters,
        "subtext": data.get("subtext", ""),
        "latency_s": round(t, 1),
    }

    # --- 回应 ---
    user_input = sc["user_input"]
    history = [{"id": "t0", "speaker": "partner", "text": line}]
    data2, t2 = post_json(
        f"{base}/api/simulate/turn",
        {"scenario": scenario, "history": history, "userMessage": user_input},
    )
    c.add("回应 JSON 可解析", "__raw__" not in data2, str(data2)[:120], LANE_CHAIN)
    if "__raw__" in data2:
        sample["auto_flags"].append("回应返回非 JSON，链路中断")
        return c, sample

    missing2 = [k for k in required if k not in data2]
    c.add("回应必填字段齐全", not missing2, f"缺 {missing2}", LANE_CHAIN)

    emotion2 = str(data2.get("emotion", ""))
    c.add("回应情绪在枚举内", emotion2 in EMOTIONS, emotion2)

    line2 = str(data2.get("partnerMessage", ""))
    c.add("回应台词长度 5–60", LINE_MIN <= len(line2) <= LINE_MAX, f"{len(line2)} 字: {line2[:40]}")

    echo = bigram_similarity(line2, user_input)
    c.add("回应不复读用户输入", echo < ECHO_THRESHOLD, f"bigram={echo:.2f}")

    guidance2 = str(data2.get("whatToSay", ""))
    c.add("回应建议长度 15–40", GUIDANCE_MIN <= len(guidance2) <= GUIDANCE_MAX, f"{len(guidance2)} 字: {guidance2[:40]}")
    c.add("回应建议无 markdown", not MARKDOWN_PAT.search(guidance2), guidance2[:60])
    c.add("回应无 AI 自指", not any(w in line2 + guidance2 for w in AI_SELF_REFS), line2[:60])
    c.add("回应无乱码", is_text_sane(line2) and is_text_sane(guidance2), repr(line2[:60]))

    c.add("roleplay 延迟在阈值内", t2 <= ROLEPLAY_MAX_S, f"{t2:.1f}s (阈值 {ROLEPLAY_MAX_S:.0f}s)", LANE_CHAIN)
    c.add("开场延迟在阈值内", t <= ROLEPLAY_MAX_S, f"{t:.1f}s (阈值 {ROLEPLAY_MAX_S:.0f}s)", LANE_CHAIN)

    sample["turn"] = {
        "user_input": user_input,
        "partnerMessage": line2,
        "emotion": emotion2,
        "emotionLabel": data2.get("emotionLabel", ""),
        "whatToSay": guidance2,
        "suggestedStarters": data2.get("suggestedStarters") or [],
        "subtext": data2.get("subtext", ""),
        "latency_s": round(t2, 1),
        "echo_bigram": round(echo, 2),
    }

    # --- 报告 ---
    if not want_report:
        return c, sample

    turns = [
        {"id": "t0", "speaker": "partner", "text": line},
        {"id": "u0", "speaker": "user", "text": user_input},
        {"id": "t1", "speaker": "partner", "text": line2},
    ]
    rep, t3 = post_json(
        f"{base}/api/evaluate",
        {
            "scenario": scenario,
            "transcript": turns,
            "usedSemanticHint": False,
            "usedContentHint": False,
            "hintDurationSeconds": 0,
        },
        timeout=260.0,
    )
    c.add("报告 JSON 可解析", "__raw__" not in rep, str(rep)[:120], LANE_CHAIN)
    if "__raw__" not in rep:
        dims = rep.get("dimensions") or []
        c.add("维度恰好 5 个", len(dims) == 5, f"{len(dims)} 个", LANE_CHAIN)
        keys = {str(d.get("key", "")) for d in dims}
        c.add("维度 key 合法", keys == DIMENSION_KEYS, str(sorted(keys)), LANE_CHAIN)

        score = rep.get("overallScore")
        c.add("总分在 0–10", isinstance(score, (int, float)) and 0 <= score <= 10, str(score))
        for d in dims:
            ds = d.get("score")
            if not (isinstance(ds, (int, float)) and 0 <= ds <= 10):
                c.add("维度分在 0–10", False, f"{d.get('key')}={ds}")
                break
        else:
            c.add("维度分在 0–10", True)

        blob = " ".join(
            [
                str(rep.get("narrativeSummary", "")),
                str(rep.get("actionableAdvice", "")),
                *[str(d.get("description", "")) for d in dims],
            ]
        )
        neg = [w for w in NEGATIVE_JUDGMENT_WORDS if w in blob]
        pos = [w for w in POSITIVE_JUDGMENT_WORDS if w in blob]
        c.add("零评判（无负面评价）", not neg, f"命中 {neg}" if neg else "", LANE_CONSTRAINT)
        c.add("零评判（无正面评价）", not pos, f"命中 {pos}" if pos else "", LANE_CONSTRAINT)
        c.add("report 延迟在阈值内", t3 <= REPORT_MAX_S, f"{t3:.1f}s (阈值 {REPORT_MAX_S:.0f}s)", LANE_CHAIN)

        sample["report"] = {
            "overallScore": score,
            "narrativeSummary": rep.get("narrativeSummary", ""),
            "actionableAdvice": rep.get("actionableAdvice", ""),
            "dimensions": [
                {
                    "key": d.get("key", ""),
                    "labelZh": d.get("labelZh", ""),
                    "score": d.get("score"),
                    "description": d.get("description", ""),
                    "bullets": d.get("bullets") or [],
                }
                for d in dims
            ],
            "latency_s": round(t3, 1),
        }
        if neg or pos:
            sample["auto_flags"].append(
                f"报告出现零评判禁用词：负面 {neg or '无'} / 正面 {pos or '无'}"
            )
    else:
        sample["auto_flags"].append("报告返回非 JSON")

    return c, sample


# ---------------------------------------------------------------------------
# 稳定性（约束层：两次输出一致性）
# ---------------------------------------------------------------------------

def eval_stability(base: str, sc: dict, runs: int = 2) -> Check:
    """同一场景跑 N 次，看情绪是否稳定。"""
    c = Check(f"stability:{sc['id']}")
    scenario = sc["scenario"]
    emotions = []

    for _ in range(runs):
        data, _ = post_json(f"{base}/api/simulate/start", {"scenario": scenario})
        if "__raw__" not in data:
            emotions.append(str(data.get("emotion", "")))

    if len(emotions) < 2:
        c.add("情绪稳定率 > 80%", False, f"只拿到 {len(emotions)} 次结果")
        return c

    top = max(set(emotions), key=emotions.count)
    rate = emotions.count(top) / len(emotions)
    c.add("情绪稳定率 > 80%", rate > 0.8, f"{rate:.0%} ({emotions})")
    return c


# ---------------------------------------------------------------------------
# 汇总
# ---------------------------------------------------------------------------

def summarize(checks: list) -> dict:
    """分车道汇总。"""
    lanes = {}
    for lane in (LANE_CHAIN, LANE_CONSTRAINT):
        total = 0
        failed = 0
        for c in checks:
            for _label, ok, _detail, ln in c.items:
                if ln == lane:
                    total += 1
                    if not ok:
                        failed += 1
        lanes[lane] = {
            "items_total": total,
            "items_passed": total - failed,
            "items_failed": failed,
            "pass_rate": round((total - failed) / total, 4) if total else 0.0,
        }

    total_items = sum(len(c.items) for c in checks)
    failed_items = sum(len(c.failures()) for c in checks)
    passed_samples = sum(1 for c in checks if c.passed)
    return {
        "samples": len(checks),
        "samples_passed": passed_samples,
        "items_total": total_items,
        "items_failed": failed_items,
        "pass_rate": round(passed_samples / len(checks), 4) if checks else 0.0,
        "lanes": lanes,
    }


def _pad(text: str, width: int) -> str:
    """按**显示宽度**补空格（CJK 字符占 2 列），保证表格对齐。"""
    w = sum(2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1 for ch in text)
    return text + " " * max(0, width - w)


def print_lane_summary(summary: dict) -> None:
    """打印两条机器车道 + 一条人评车道。"""
    print("\n" + "=" * 70)
    print("两条车道 · 机器侧（开发者视角）")
    print("=" * 70)
    chain = summary["lanes"][LANE_CHAIN]
    cons = summary["lanes"][LANE_CONSTRAINT]
    print(
        f"  {_pad(LANE_LABELS[LANE_CHAIN], 26)}{chain['items_passed']}/{chain['items_total']} 通过"
        + ("" if chain["items_failed"] == 0 else f"  ✗ {chain['items_failed']} 项失败")
    )
    print(
        f"  {_pad(LANE_LABELS[LANE_CONSTRAINT], 26)}{cons['items_passed']}/{cons['items_total']} 通过"
        + ("" if cons["items_failed"] == 0 else f"  ✗ {cons['items_failed']} 项失败")
    )
    print(
        f"  样本整体 {summary['samples_passed']}/{summary['samples']} 通过 · "
        f"检查项 {summary['items_total'] - summary['items_failed']}/{summary['items_total']} 通过"
    )


# ---------------------------------------------------------------------------
# 人评层：评审表生成 / 评分录入 / 汇总
# ---------------------------------------------------------------------------

def load_human_reviews() -> dict:
    """读取人工评分记录。没有就返回空结构。"""
    if not HUMAN_REVIEWS_FILE.exists():
        return {"version": 1, "reviews": {}}
    try:
        data = json.loads(HUMAN_REVIEWS_FILE.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {"version": 1, "reviews": {}}
    if not isinstance(data, dict):
        return {"version": 1, "reviews": {}}
    data.setdefault("version", 1)
    data.setdefault("reviews", {})
    return data


def save_human_reviews(data: dict) -> None:
    SAMPLES_DIR.mkdir(parents=True, exist_ok=True)
    data["updated"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    HUMAN_REVIEWS_FILE.write_text(
        json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def render_sample_section(sample: dict, with_rubric: bool, ratings: dict) -> str:
    """把一条样本渲染成人能读的评审段落。"""
    out = []
    sid = sample.get("id", "?")
    out.append(f"## 场景 {sid} — {sample.get('title', '')}")
    out.append("")
    sc = sample.get("scenario", {})
    out.append(
        f"- 场景四要素：关系 **{sc.get('relationship', '')}** · 对方 **{sc.get('partnerName', '')}"
        f"（{sc.get('partnerTraits', '')}）** · 主题 **{sc.get('topic', '')}** · 目的 **{sc.get('purpose', '')}**"
    )
    out.append("")

    o = sample.get("open") or {}
    t = sample.get("turn") or {}
    r = sample.get("report") or {}

    out.append("### 开场（对方第一句）")
    out.append("")
    out.append(f"- **对方台词**：{o.get('partnerMessage', '（无）')}")
    out.append(f"- **情绪**：`{o.get('emotion', '')}`（{o.get('emotionLabel', '')}）")
    out.append(f"- **潜台词**：{o.get('subtext', '')}")
    out.append(f"- **建议（whatToSay）**：{o.get('whatToSay', '（无）')}")
    starters = o.get("suggestedStarters") or []
    if starters:
        out.append("- **备选开场白**：")
        for s in starters:
            out.append(f"  - {s}")
    out.append("")

    out.append("### 用户回应 → 对方接话")
    out.append("")
    out.append(f"- **用户说**：{t.get('user_input', sample.get('user_input', ''))}")
    out.append(f"- **对方台词**：{t.get('partnerMessage', '（无）')}")
    out.append(f"- **情绪**：`{t.get('emotion', '')}`（{t.get('emotionLabel', '')}）")
    out.append(f"- **潜台词**：{t.get('subtext', '')}")
    out.append(f"- **建议（whatToSay）**：{t.get('whatToSay', '（无）')}")
    out.append("")

    if r:
        out.append("### 评估报告")
        out.append("")
        out.append(f"- **总分**：{r.get('overallScore', '')}")
        out.append(f"- **总评**：{r.get('narrativeSummary', '')}")
        out.append(f"- **行动建议**：{r.get('actionableAdvice', '')}")
        dims = r.get("dimensions") or []
        if dims:
            out.append("- **五维得分**：")
            for d in dims:
                out.append(f"  - {d.get('labelZh') or d.get('key')}（{d.get('key')}）：{d.get('score')}")
        out.append("")

    flags = sample.get("auto_flags") or []
    if flags:
        out.append("### ⚠️ 自动检测到的疑点（请重点看）")
        out.append("")
        for f in flags:
            out.append(f"- {f}")
        out.append("")

    if with_rubric:
        out.append("### 请评审（在「评分」列填 1–5，5 分最好）")
        out.append("")
        out.append("| 维度 | 看什么 | 评分 |")
        out.append("|---|---|---|")
        for d in RUBRIC:
            got = ratings.get(d["key"], "") if ratings else ""
            out.append(f"| {d['label']} | {d['hint']} | {got} |")
        out.append("")
        out.append("**评审备注**（可选）：")
        out.append("")
        out.append("")
        out.append("---")
        out.append("")
    return "\n".join(out)


def render_review_sheet(samples: list, reviews: dict) -> str:
    """生成人工评审表：左边真实生成内容，右边量表。"""
    out = []
    out.append("# Easeit 易思 · LLM 输出人工评审表")
    out.append("")
    out.append(f"生成时间：{time.strftime('%Y-%m-%d %H:%M:%S')}")
    out.append("")
    out.append("> 怎么填：每个场景下有 6 个维度，在「评分」列填 **1–5**（5 分最好）。")
    out.append("> 填完保存本文件，然后跑：")
    out.append("> `python3 prototype/tools/eval_llm.py --ingest-reviews prototype/tools/eval_samples/review_sheet.md`")
    out.append("")
    out.append("量表说明：")
    out.append("")
    for d in RUBRIC:
        out.append(f"- **{d['label']}**（`{d['key']}`）：{d['hint']}")
    out.append("")
    out.append("---")
    out.append("")
    for s in samples:
        sid = s.get("id", "?")
        rv = (reviews.get("reviews") or {}).get(sid) or {}
        out.append(render_sample_section(s, True, rv.get("ratings") or {}))
    return "\n".join(out)


def parse_review_sheet(text: str) -> dict:
    """从填好的评审表里抽出 (scenario_id → ratings/notes)。"""
    reviews = {}
    current = None
    for raw_line in text.splitlines():
        line = raw_line.strip()
        m = re.match(r"^##\s*场景\s+([A-Za-z0-9_-]+)", line)
        if m:
            current = m.group(1)
            reviews.setdefault(current, {"ratings": {}, "notes": ""})
            continue
        if current is None:
            continue
        if line.startswith("|"):
            cells = [x.strip() for x in line.strip("|").split("|")]
            if len(cells) >= 3:
                label = cells[0]
                score_cell = cells[-1]
                for d in RUBRIC:
                    if label == d["label"]:
                        m2 = re.match(r"^(\d)(?:\.\d+)?$", score_cell)
                        if m2:
                            v = float(m2.group(1))
                            v = max(1.0, min(5.0, v))
                            reviews[current]["ratings"][d["key"]] = v
                        break
            continue
        if line.startswith("**评审备注**"):
            continue
        if line.startswith("---"):
            current = None
            continue
    # 备注：形如「评审备注（可选）：xxx」在同一段内
    for block in re.split(r"^##\s*场景\s+", text, flags=re.MULTILINE)[1:]:
        sid = block.split()[0]
        m = re.search(r"\*\*评审备注\*\*[^\n：:]*[：:]\s*(\S[^\n]*)", block)
        if m and sid in reviews:
            note = m.group(1).strip()
            if note and note != "---":
                reviews[sid]["notes"] = note
    return reviews


def ingest_reviews(path: str) -> dict:
    """把人工评分并入 human_reviews.json。支持 .md 评审表或 .json 评分文件。"""
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"找不到评审文件：{p}")

    text = p.read_text(encoding="utf-8")
    incoming = {}
    if p.suffix.lower() == ".json":
        data = json.loads(text)
        raw = data.get("reviews", data) if isinstance(data, dict) else {}
        for sid, rv in raw.items():
            if isinstance(rv, dict) and "ratings" in rv:
                incoming[sid] = rv
            elif isinstance(rv, dict):
                incoming[sid] = {"ratings": rv, "notes": ""}
    else:
        incoming = parse_review_sheet(text)

    store = load_human_reviews()
    merged = 0
    for sid, rv in incoming.items():
        ratings = {k: float(v) for k, v in (rv.get("ratings") or {}).items() if k in RUBRIC_KEYS}
        if not ratings:
            continue
        store["reviews"][sid] = {
            "ratings": ratings,
            "notes": rv.get("notes", ""),
            "reviewedAt": time.strftime("%Y-%m-%d %H:%M:%S"),
        }
        merged += 1
    save_human_reviews(store)
    return {"merged": merged, "scenarios": sorted(store["reviews"].keys())}


def summarize_user_lane(scenario_ids: list) -> dict:
    """汇总人评层。没有人工评分就明确说「待评审」，不编造。"""
    store = load_human_reviews()
    reviews = store.get("reviews") or {}

    per_dim = {}
    for key in RUBRIC_KEYS:
        vals = [
            float(reviews[sid]["ratings"][key])
            for sid in reviews
            if sid in reviews and key in (reviews[sid].get("ratings") or {})
        ]
        per_dim[key] = {
            "n": len(vals),
            "avg": round(statistics.fmean(vals), 2) if vals else None,
        }

    reviewed = [sid for sid in scenario_ids if sid in reviews]
    pending = [sid for sid in scenario_ids if sid not in reviews]
    scored_dims = [k for k in RUBRIC_KEYS if per_dim[k]["n"] > 0]

    return {
        "total_scenarios": len(scenario_ids),
        "reviewed_scenarios": len(reviewed),
        "reviewed_ids": reviewed,
        "pending_ids": pending,
        "per_dimension": per_dim,
        "scored_dimensions": scored_dims,
        "mean_overall": (
            round(
                statistics.fmean(
                    [per_dim[k]["avg"] for k in scored_dims if per_dim[k]["avg"] is not None]
                ),
                2,
            )
            if scored_dims
            else None
        ),
        "has_reviews": bool(reviewed),
    }


def print_user_lane(summary: dict) -> None:
    """打印人评层。"""
    print("\n" + "=" * 70)
    print("人评层（用户视角 · human-in-the-loop）")
    print("=" * 70)
    if not summary["has_reviews"]:
        print(f"  状态：**待评审** —— 尚未记录任何人工评分（{summary['total_scenarios']} 个场景全部未评审）")
        print("  量表（填了才算数，脚本不会替你填）：")
        for d in RUBRIC:
            print(f"    - {d['label']:<18} {d['hint']}")
        print("  生成评审表：")
        print("    python3 prototype/tools/eval_llm.py --base ... --dump-samples")
        print("  填完回收：")
        print("    python3 prototype/tools/eval_llm.py --ingest-reviews \\")
        print(f"        {REVIEW_SHEET_FILE.relative_to(ROOT)}")
        return

    print(
        f"  已评审 {summary['reviewed_scenarios']}/{summary['total_scenarios']} 个场景"
        f"（human-in-the-loop，非模型代评）"
    )
    for d in RUBRIC:
        st = summary["per_dimension"][d["key"]]
        if st["avg"] is None:
            print(f"    {_pad(d['label'], 20)}待评审")
        else:
            print(f"    {_pad(d['label'], 20)}{st['avg']:.2f}/5  (n={st['n']})")
    if summary["mean_overall"] is not None:
        print(f"    {_pad('── 维度均分均值', 20)}{summary['mean_overall']:.2f}/5")
    if summary["pending_ids"]:
        print(f"  待评审场景：{', '.join(summary['pending_ids'])}")


# ---------------------------------------------------------------------------
# 样本快照（给人看真实输出）
# ---------------------------------------------------------------------------

def write_samples(samples: list, reviews: dict) -> None:
    """写 latest_samples.md（只读快照，无量表）和 review_sheet.md（带量表）。

    同时把样本写成 latest_samples.json，供 --review-sheet 在不调模型的情况下
    重新渲染评审表。
    """
    SAMPLES_DIR.mkdir(parents=True, exist_ok=True)

    snap = []
    snap.append("# Easeit 易思 · LLM 输出样本快照")
    snap.append("")
    snap.append(f"生成时间：{time.strftime('%Y-%m-%d %H:%M:%S')}")
    snap.append("")
    snap.append("> 这是**真实模型输出**的原样快照，供人工阅读与评审使用。")
    snap.append("> 机器检查结果见同目录 `review_sheet.md` 的疑点提示，或跑 eval 报告。")
    snap.append("")
    snap.append("---")
    snap.append("")
    for s in samples:
        snap.append(render_sample_section(s, False, {}))
    SAMPLES_FILE.write_text("\n".join(snap), encoding="utf-8")

    sheet = render_review_sheet(samples, reviews)
    REVIEW_SHEET_FILE.write_text(sheet, encoding="utf-8")

    SAMPLES_JSON_FILE.write_text(
        json.dumps(samples, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def load_stored_samples() -> list:
    """读回上次导出的样本。"""
    if not SAMPLES_JSON_FILE.exists():
        return []
    try:
        data = json.loads(SAMPLES_JSON_FILE.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return []
    return data if isinstance(data, list) else []


# ---------------------------------------------------------------------------
# 主流程
# ---------------------------------------------------------------------------

def main() -> int:
    ap = argparse.ArgumentParser(description="LLM 输出质量评测（双车道）")
    ap.add_argument("--base", default="https://121.4.18.225/v2", help="ease_code 基址")
    ap.add_argument("--scenarios", default="", help="只跑指定场景 id，逗号分隔")
    ap.add_argument("--skip-report", action="store_true", help="跳过 report 链路（慢）")
    ap.add_argument("--skip-stability", action="store_true", help="跳过稳定性检查")
    ap.add_argument("--save-baseline", action="store_true", help="把结果存为基线")
    ap.add_argument("--compare-baseline", action="store_true", help="与基线对比")
    ap.add_argument("--json", default="", help="把结果写到指定 JSON 文件")
    ap.add_argument("--dump-samples", action="store_true", help="导出样本快照 + 人工评审表")
    ap.add_argument("--review-sheet", action="store_true", help="只重新打印人工评审表（不调模型）")
    ap.add_argument("--ingest-reviews", default="", help="回收人工评分文件（.md 评审表或 .json）")
    ap.add_argument("--user-lane-only", action="store_true", help="只跑人评层汇总（不调模型）")
    args = ap.parse_args()

    # ---- 人评层：回收评分（可独立于机器车道运行）----
    if args.ingest_reviews:
        try:
            info = ingest_reviews(args.ingest_reviews)
        except (FileNotFoundError, json.JSONDecodeError) as e:
            print(f"录入失败：{e}")
            return 2
        print(f"已并入 {info['merged']} 个场景的人工评分 → {HUMAN_REVIEWS_FILE}")
        # 录入是纯离线操作 —— 必须在这里返回。之前这里会 fall through 到
        # 下面的机器车道，于是「收卷」命令会接着跑一次完整评测（4 个场景
        # × 报告 + 稳定性���，要十几分钟，命令行看起来像是卡住了。
        print_user_lane(summarize_user_lane([s["id"] for s in SCENARIOS]))
        return 0

    if args.user_lane_only:
        ids = [s["id"] for s in SCENARIOS]
        print_user_lane(summarize_user_lane(ids))
        return 0

    # ---- 样本快照模式：不调模型，只重印评审表 ----
    if args.review_sheet:
        stored = load_stored_samples()
        if not stored:
            print(f"还没有样本快照：{SAMPLES_JSON_FILE}\n先跑一次 --dump-samples")
            return 2
        write_samples(stored, load_human_reviews())
        print(f"评审表已刷新 → {REVIEW_SHEET_FILE}")
        print(f"样本快照 → {SAMPLES_FILE}")
        return 0

    base = args.base.rstrip("/")
    if base.endswith("/v2"):
        api_base = base
    else:
        api_base = f"{base}/v2"

    scenarios = SCENARIOS
    if args.scenarios:
        want = {s.strip() for s in args.scenarios.split(",")}
        scenarios = [s for s in SCENARIOS if s["id"] in want]
    if not scenarios:
        print("没有匹配的场景")
        return 2

    print("=" * 70)
    print(f"LLM 输出质量评测 · 双车道 · {api_base}")
    print(f"场景 {len(scenarios)} 个 · {time.strftime('%Y-%m-%d %H:%M:%S')}")
    if args.skip_report:
        print("提示：--skip-report 已生效（不跑 /api/evaluate 链路）")
    print("=" * 70)

    checks = []
    samples = []
    for sc in scenarios:
        print(f"\n▶ {sc['id']} …", flush=True)
        c, sample = eval_turn(api_base, sc, want_report=not args.skip_report)
        checks.append(c)
        samples.append(sample)
        status = "PASS" if c.passed else "FAIL"
        print(f"  {status}  {len(c.items) - len(c.failures())}/{len(c.items)} 项通过")
        for label, _ok, detail, lane in c.failures():
            tag = "链路" if lane == LANE_CHAIN else "约束"
            print(f"     ✗ [{tag}] {label}  {detail}")

        if not args.skip_stability:
            cs = eval_stability(api_base, sc)
            checks.append(cs)
            s_status = "PASS" if cs.passed else "FAIL"
            print(f"  {s_status}  稳定性 {len(cs.items) - len(cs.failures())}/{len(cs.items)}")
            for label, _ok, detail, lane in cs.failures():
                print(f"     ✗ [约束] {label}  {detail}")

    summary = summarize(checks)
    print_lane_summary(summary)

    # ---- 人评层 ----
    user_summary = summarize_user_lane([s["id"] for s in scenarios])
    print_user_lane(user_summary)

    # ---- 样本快照 ----
    if args.dump_samples:
        write_samples(samples, load_human_reviews())
        print(f"\n样本快照 → {SAMPLES_FILE}")
        print(f"人工评审表 → {REVIEW_SHEET_FILE}")

    result = {
        "base": api_base,
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "summary": summary,
        "user_lane": user_summary,
        "checks": [
            {
                "name": c.name,
                "passed": c.passed,
                "items": [
                    {"label": l, "ok": ok, "detail": d, "lane": ln} for l, ok, d, ln in c.items
                ],
            }
            for c in checks
        ],
        "samples": samples,
    }

    if args.json:
        Path(args.json).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"结果已写入 {args.json}")

    if args.save_baseline:
        BASELINE_FILE.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"基线已保存 → {BASELINE_FILE}")

    if args.compare_baseline:
        if not BASELINE_FILE.exists():
            print(f"没有基线文件：{BASELINE_FILE}")
        else:
            old = json.loads(BASELINE_FILE.read_text(encoding="utf-8"))
            o_lanes = (old.get("summary") or {}).get("lanes") or {}
            n_lanes = summary["lanes"]
            print("\n与基线对比（按车道）：")
            for lane in (LANE_CHAIN, LANE_CONSTRAINT):
                ob = (o_lanes.get(lane) or {}).get("items_failed")
                nb = n_lanes[lane]["items_failed"]
                if ob is None:
                    print(f"  {LANE_LABELS[lane]:<24} 基线无数据 → 现 {nb} 项失败")
                    continue
                mark = "⚠️" if nb > ob else ("✅" if nb < ob else "➖")
                print(f"  {LANE_LABELS[lane]:<24} 失败 {ob} → {nb}  {mark}")

    return 0 if summary["items_failed"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
