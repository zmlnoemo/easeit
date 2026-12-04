#!/usr/bin/env python3
"""模型选型探测 —— 把「选哪个模型」从一次性实测变成可重复的回归。

缺口四（模型选型没有回归）留下的开放部分：主模型是按 2026-12-03 的
一次手工实测定的，换模型或上游更新之后没有人再验证过。

这个脚本做三件事：

1. **能力探测** —— 用真实的 START_SCHEMA 打一遍，看模型能不能稳定吐出
   符合契约的 JSON（字段齐、情绪在枚举内、建议长度合规、台词不复读）。
2. **延迟探测** —— 同�� prompt 跑多次，看中位与上界。
3. **契约打分** —— 按与 eval_llm.py 一致的口径给每个模型打分，输出排序表。

用法：
    python3 prototype/tools/probe_models.py                      # 默认候选
    python3 prototype/tools/probe_models.py --models A B          # 指定
    python3 prototype/tools/probe_models.py --runs 3 --json out.json

注意：会真的调用模型，按候选数 × 轮数计费。默认候选 5 个、2 轮。
"""

from __future__ import annotations

import argparse
import json
import statistics
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
API = "https://api.siliconflow.cn/v1/chat/completions"

# 默认候选：覆盖不同规模 / 不同厂商，都是 chat 指令模型
DEFAULT_MODELS = [
    "deepseek-ai/DeepSeek-V3.2",   # 当前主用
    "deepseek-ai/DeepSeek-V4-Flash",
    "zai-org/GLM-5.3",
    "Qwen/Qwen3.8-27B",            # 当前兜底
    "THUDM/GLM-4-32B-0414",
]

# 与 ease-code/server.ts 的 START_SCHEMA 保持一致
START_SCHEMA = {
    "type": "object",
    "properties": {
        "partnerMessage": {"type": "string"},
        "emotion": {
            "type": "string",
            "enum": ["proud", "happy", "expectant", "warm", "neutral", "confused", "impatient"],
        },
        "emotionLabel": {"type": "string"},
        "emotionCue": {"type": "string"},
        "whatToSay": {"type": "string"},
        "suggestedStarters": {"type": "array", "items": {"type": "string"}},
        "subtext": {"type": "string"},
    },
    "required": [
        "partnerMessage",
        "emotion",
        "emotionLabel",
        "emotionCue",
        "whatToSay",
        "suggestedStarters",
        "subtext",
    ],
}

# 与服务端一致的真实 prompt（对齐 ease-code/server.ts 的 /api/simulate/start）
PROMPT_TEMPLATE = """你现在是一个面向轻度自闭谱系障碍（ASD）成人的社交模拟训练引擎（Easeit 易思）。
请严格扮演对话中的另一方角色，并同时作为温和、非评判性的后台社交教练给出"双引导"。

【场景四要素】
- 对话双方身份关系：{relationship}
- 对话人姓名与特点：{partner_name}（{traits}）
- 社交主题：{topic}
- 社交目的：{purpose}

请用自然口语化的简体中文生成开场第一句话（仅1~3句，符合真实日常成人对话），不要出现机器人腔调，并给出对方当前情绪与给用户的"双引导"。
注意：文案遵循 ABA 正向强化原则，零评判、具体、可执行。

⚠️ **说话人只能是对方（{partner_name}）**。开场是对方先开口，所以这句话要像
对方在向用户打招呼或抛出话题，而不是用户在向对方提问或请求。
- ✗ 错误：「王总，下周团队聚餐，您看是定在周五晚上，还是周六中午？」—— 这是用户在向对方确认
- ✓ 正确：「明晚部门聚餐定在老地方，你记得准时到。」—— 这是对方在通知用户

⚠️ **零评判 = 不做任何评价，包括夸奖。** 不要写「很棒」「非常成功」
「表现出色」这类肯定用户表现的句子 —— 那同样是在评判。
只描述对方做了什么、话题往哪走、用户可以接什么。

- `suggestedStarters` = 给**用户**的 2 句参考话，是**用户可以直接说出口的完整句子**
  （点击就会填进输入框），不是方向建议、不是话题标签、也不是对方的台词。
  ⚠️ 严禁写成「积极肯定/深入追问」这类抽象词组 —— 用户要的是能照着念出来的话。

【emotion 请直接使用这个值】{emotion}
（这是根据对方特点「{traits}」与社交主题「{topic}」推导出的情绪，请勿换成别的情绪。）
"""

SCENARIOS = [
    {
        "id": "classmate-icebreak",
        "relationship": "同学",
        "partner_name": "盛今楠",
        "traits": "温柔",
        "topic": "社团破冰",
        "purpose": "交朋友",
        "emotion": "warm",
    },
    {
        "id": "leader-dinner",
        "relationship": "领导",
        "partner_name": "王大刚",
        "traits": "严肃",
        "topic": "公司聚餐",
        "purpose": "融洽团队关系",
        "emotion": "neutral",
    },
]

EMOTIONS = set(START_SCHEMA["properties"]["emotion"]["enum"])
# Zero-judgement means NO evaluation — not just negative evaluation.
#
# The first version of this list only caught negative words ("失败", "不对"),
# which misses the other half: a model writing "这是一段非常成功的社交互动"
# is just as much judging the user as "这是失败的对��". ABA's zero-judgement
# principle forbids both, and an autistic-spectrum user reading "你的表现很成功"
# is being told how to feel about themselves.
NEGATIVE_JUDGMENT_WORDS = [
    "你应该", "你必须", "你需要知道", "这很糟糕", "不对", "失败",
    "幼稚", "不成熟", "不及格", "很差", "糟糕", "不达标", "差劲", "不合格",
    "太差", "很差劲", "没做好", "做错了", "做得不好", "说错了", "这次不好",
]
POSITIVE_JUDGMENT_WORDS = [
    "非常成功", "很成功", "很棒", "相当不错", "非常出色", "表现出色",
    "出色的表现", "良好的表现", "值得称赞", "表现优异", "令人满意",
    "很出色", "很优秀", "真不错", "表现很棒", "表现得很好", "表现优秀",
]
JUDGMENT_WORDS = NEGATIVE_JUDGMENT_WORDS + POSITIVE_JUDGMENT_WORDS
GUIDANCE_MIN, GUIDANCE_MAX = 15, 40
LINE_MIN, LINE_MAX = 5, 60


def get_key() -> str:
    """从服务器上的 .env 取 key，不落到本地文件、不打印。"""
    out = subprocess.run(
        [
            "/tmp/ssh_run.exp",
            'grep -o "EASEIT_API_KEY=.*" /opt/easeit/code/.env | cut -d= -f2 | tr -d "\\r\\n"',
        ],
        capture_output=True,
        text=True,
    )
    lines = [ln.strip() for ln in out.stdout.splitlines() if ln.strip()]
    return lines[-1] if lines else ""


def call_model(key: str, model: str, prompt: str, max_tokens: int = 700, temperature: float = 0.5):
    """打一次模型，返回 (耗时秒, 解析后的 dict, 原始内容)。"""
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": max_tokens,
        "temperature": temperature,
        "stream": False,
        "response_format": {
            "type": "json_schema",
            "json_schema": {"name": "start", "strict": False, "schema": START_SCHEMA},
        },
    }
    req = urllib.request.Request(
        API,
        data=json.dumps(payload).encode(),
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        method="POST",
    )
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            raw = json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        body = e.read().decode()[:160]
        return time.time() - t0, None, f"HTTP {e.code}: {body}"
    except Exception as e:
        return time.time() - t0, None, f"ERR {e}"

    content = raw.get("choices", [{}])[0].get("message", {}).get("content", "")
    elapsed = time.time() - t0
    try:
        parsed = json.loads(content)
    except Exception:
        try:
            start, end = content.index("{"), content.rindex("}")
            parsed = json.loads(content[start : end + 1])
        except Exception:
            return elapsed, None, content
    if not isinstance(parsed, dict):
        return elapsed, None, content
    return elapsed, parsed, content


def check_parsed(parsed: dict, expected_emotion: str | None = None) -> list[tuple[str, bool, str]]:
    """按 eval_llm.py 的口径检查一个解析结果。返回 [(名称, 通过, 说明)]。"""
    checks: list[tuple[str, bool, str]] = []

    missing = [k for k in START_SCHEMA["required"] if k not in parsed]
    checks.append(("字段齐全", not missing, f"缺 {missing}" if missing else ""))

    emotion = str(parsed.get("emotion", ""))
    checks.append(("情绪在枚举内", emotion in EMOTIONS, emotion or "空"))

    # The prompt pins the emotion ("请直接使用这个值"). A model that ignores
    # it would make the opening non-deterministic again — the bug we fixed
    # with deriveExpectedEmotion(). The server overrides it regardless, but a
    # model that complies needs less overriding, so it is worth measuring.
    if expected_emotion:
        checks.append(
            ("情绪与推导值一致", emotion == expected_emotion, f"{emotion} vs {expected_emotion}")
        )

    line = str(parsed.get("partnerMessage", ""))
    ok_line = LINE_MIN <= len(line) <= LINE_MAX
    checks.append(("台词长度 5–60", ok_line, f"{len(line)} 字"))

    # IMPORTANT: the raw model output is NOT what the user sees.
    # `normalizeGuidance()` in server.ts strips the worked examples, truncates
    # to 40 and falls back when the line is too short or only names an intent.
    # Measuring the raw string here would flag every model for a violation the
    # normalizer already handles — i.e. it would measure the wrong layer.
    #
    # The raw length is still worth recording, but as an observation, not a
    # failure. The contract that matters is the one after normalization, and
    # that is covered by eval_llm.py against the live server.
    guidance = str(parsed.get("whatToSay", ""))
    checks.append(("建议原始长度 15–40（归一化前，仅供参考）", True, f"{len(guidance)} 字"))

    starters = parsed.get("suggestedStarters")
    is_list = isinstance(starters, list) and len(starters) >= 1
    checks.append(("参考句非空数组", is_list, f"{len(starters) if is_list else 0} 条"))

    if is_list:
        # 参考句必须像人能说出的话
        guidance_like = 0
        for s in starters:
            t = str(s).strip()
            if t.startswith(("先", "然后", "接着", "再", "询问", "追问", "回应", "表示", "回答")):
                guidance_like += 1
        checks.append(("参考句非指引措辞", guidance_like == 0, f"{guidance_like} 条像指引"))
    else:
        checks.append(("参考句非指引措辞", False, "无参考句"))

    # Same reasoning as the guidance above: `normalizeEmotionLabel()` maps the
    # English key to its Chinese label and rejects over-long descriptions, so
    # a raw "neutral" is corrected server-side. Recorded, not failed.
    label = str(parsed.get("emotionLabel", ""))
    checks.append(("情绪标签格式（归一化前，仅供参考）", True, label or "空"))

    blob = json.dumps(parsed, ensure_ascii=False)
    neg = [w for w in NEGATIVE_JUDGMENT_WORDS if w in blob]
    pos = [w for w in POSITIVE_JUDGMENT_WORDS if w in blob]
    checks.append(("零评判（负向）", not neg, f"命中 {neg}" if neg else ""))
    checks.append(("零评判（正向）", not pos, f"命中 {pos}" if pos else ""))

    return checks


def probe_model(key: str, model: str, runs: int) -> dict:
    """对一个模型跑完整探测。"""
    result = {
        "model": model,
        "runs": runs,
        "ok_runs": 0,
        "latencies": [],
        "check_failures": {},
        "errors": [],
        "sample": None,
    }

    for r in range(runs):
        # 每个场景轮换，覆盖不同情绪与说话人
        sc = SCENARIOS[r % len(SCENARIOS)]
        prompt = PROMPT_TEMPLATE.format(
            relationship=sc["relationship"],
            partner_name=sc["partner_name"],
            traits=sc["traits"],
            topic=sc["topic"],
            purpose=sc["purpose"],
            emotion=sc["emotion"],
        )
        elapsed, parsed, raw = call_model(key, model, prompt)
        result["latencies"].append(round(elapsed, 2))

        if parsed is None:
            result["errors"].append(raw[:120])
            continue

        result["ok_runs"] += 1
        if result["sample"] is None:
            result["sample"] = parsed

        for name, ok, detail in check_parsed(parsed, sc["emotion"]):
            if not ok:
                result["check_failures"].setdefault(name, []).append(
                    f"{sc['id']}#{r + 1}: {detail}"
                )

    return result


def score(result: dict) -> tuple[float, list[str]]:
    """给模型打分：通过率 70%，延迟 30%。"""
    notes: list[str] = []
    total_checks = result["runs"] * 10  # 10 项检查
    failed = sum(len(v) for v in result["check_failures"].values())
    pass_rate = max(0.0, (total_checks - failed) / total_checks) if total_checks else 0.0

    lat = result["latencies"]
    median = statistics.median(lat) if lat else 999.0
    worst = max(lat) if lat else 999.0

    # 延迟分：以 25s 为满分线，超过按比例衰减
    lat_score = max(0.0, min(1.0, 25.0 / median)) if median else 0.0
    total = pass_rate * 0.7 + lat_score * 0.3

    notes.append(f"通过率 {pass_rate:.0%}")
    notes.append(f"延迟中位 {median:.1f}s 上界 {worst:.1f}s")
    if result["errors"]:
        notes.append(f"失败 {len(result['errors'])} 次")
    for name, fails in result["check_failures"].items():
        notes.append(f"{name} 失败 {len(fails)} 次：{fails[0]}")

    return total, notes


def main() -> int:
    ap = argparse.ArgumentParser(description="模型选型探测")
    ap.add_argument("--models", nargs="*", default=None, help="要探测的模型 id")
    ap.add_argument("--runs", type=int, default=2, help="每个模型的调用轮数")
    ap.add_argument("--json", default=None, help="把结果写到 json 文件")
    args = ap.parse_args()

    models = args.models or DEFAULT_MODELS
    key = get_key()
    if not key:
        print("拿不到 API key")
        return 2

    print("=" * 74)
    print(f"模型选型探测 · {len(models)} 个候选 × {args.runs} 轮")
    print("=" * 74)

    results = []
    for i, model in enumerate(models, 1):
        print(f"\n[{i}/{len(models)}] {model} …", flush=True)
        r = probe_model(key, model, args.runs)
        results.append(r)
        lat = r["latencies"]
        if lat:
            print(
                f"    成功 {r['ok_runs']}/{r['runs']}  "
                f"延迟 {lat}  中位 {statistics.median(lat):.1f}s"
            )
        for name, fails in r["check_failures"].items():
            print(f"    ✗ {name}: {len(fails)} 次 → {fails[0]}")
        for e in r["errors"]:
            print(f"    ✗ 调用失败: {e}")

    print("\n" + "=" * 74)
    print("排序（通过率 70% + 延迟 30%）")
    print("=" * 74)
    scored = []
    for r in results:
        s, notes = score(r)
        scored.append((s, r, notes))
    scored.sort(key=lambda x: -x[0])

    for rank, (s, r, notes) in enumerate(scored, 1):
        mark = " ← 当前主用" if r["model"] == "deepseek-ai/DeepSeek-V3.2" else ""
        print(f"\n{rank}. {r['model']}   得分 {s:.3f}{mark}")
        for n in notes:
            print(f"     · {n}")

    print("\n" + "=" * 74)
    print("建议：主模型取得分最高且约束层零失败的；其余留作兜底链。")
    print("把这份结果存档，下次换模型时重跑即可对比。")
    print("=" * 74)

    if args.json:
        out = Path(args.json)
        out.parent.mkdir(parents=True, exist_ok=True)
        payload = []
        for s, r, notes in scored:
            payload.append({"model": r["model"], "score": round(s, 4), "notes": notes, **{
                k: v for k, v in r.items() if k != "sample"
            }})
        out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\n结果已存 → {out}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
