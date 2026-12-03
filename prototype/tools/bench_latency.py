#!/usr/bin/env python3
"""测量 SiliconFlow 上 DeepSeek-V3.2 的真实延迟分布。

用途：评测里的「延迟超标」到底是模型本身慢，还是我们的调用方式有问题
（多轮重试 / max_tokens 太大 / prompt 太长）？这个脚本直接打模型，
把每次调用的耗时记录下来，判断慢在哪一段。
"""

from __future__ import annotations

import json
import statistics
import subprocess
import sys
import time
import urllib.error
import urllib.request

API = "https://api.siliconflow.cn/v1/chat/completions"
MODEL = "deepseek-ai/DeepSeek-V3.2"

# 模拟三种负载：短开场 / 短回应 / 长报告
CASES = [
    ("短开场", 300, "用一句话开场：你是社团里的新社员，向新来的同学打招呼。只输出 JSON {\"partnerMessage\":\"...\",\"emotion\":\"neutral\"}"),
    ("短回应", 500, "对方说：嗨，你也是新来的吗？用一句话回应。只输出 JSON {\"partnerMessage\":\"...\",\"emotion\":\"warm\",\"emotionLabel\":\"温和亲切\",\"emotionCue\":\"微笑\",\"whatToSay\":\"...\",\"suggestedStarters\":[\"...\"],\"subtext\":\"...\"}"),
    ("长报告", 1400, "分析这段对话并给出 SSIS 五维评分与逐句复盘。只输出 JSON {\"overallScore\":7,\"narrativeSummary\":\"...\",\"actionableAdvice\":\"...\",\"dimensions\":[{\"key\":\"Communication\",\"labelZh\":\"沟通\",\"score\":7,\"description\":\"...\",\"bullets\":[\"...\"]}],\"sentenceReviews\":[{\"text\":\"...\",\"assessment\":\"good\",\"comment\":\"...\"}]}"),
]


def get_key() -> str:
    out = subprocess.run(
        ["/tmp/ssh_run.exp", 'grep -o "EASEIT_API_KEY=.*" /opt/easeit/code/.env | cut -d= -f2 | tr -d "\\r\\n"'],
        capture_output=True,
        text=True,
    )
    lines = [ln.strip() for ln in out.stdout.splitlines() if ln.strip()]
    return lines[-1] if lines else ""


def call(key: str, prompt: str, max_tokens: int) -> tuple[float, str]:
    payload = {
        "model": MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": max_tokens,
        "temperature": 0.75,
        "stream": False,
        "response_format": {"type": "json_object"},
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
            d = json.loads(r.read().decode())
            return time.time() - t0, d["choices"][0]["message"].get("content", "")
    except urllib.error.HTTPError as e:
        return time.time() - t0, f"HTTP {e.code}: {e.read().decode()[:150]}"
    except Exception as e:
        return time.time() - t0, f"ERR {e}"


def main() -> int:
    key = get_key()
    if not key:
        print("拿不到 API key")
        return 2

    runs = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    print("=" * 62)
    print(f"延迟测量 · {MODEL} · 每种负载 {runs} 次")
    print("=" * 62)

    for name, max_tokens, prompt in CASES:
        times: list[float] = []
        lens: list[int] = []
        for i in range(runs):
            dt, content = call(key, prompt, max_tokens)
            times.append(dt)
            lens.append(len(content))
            flag = ""
            if content.startswith(("HTTP", "ERR")):
                flag = "  ← " + content[:80]
            print(f"  {name} #{i + 1}: {dt:6.1f}s  输出 {len(content):5d} 字符{flag}")
        print(
            f"  → {name}: 中位 {statistics.median(times):.1f}s  "
            f"最小 {min(times):.1f}s  最大 {max(times):.1f}s\n"
        )

    print("=" * 62)
    print("说明：以上是模型裸调用耗时。我们的服务端还要加：")
    print("  · describeSchema() 把 schema 转成 prompt 文本 → prompt 更长")
    print("  · 重试链最多 3 次（主模型 → 主模型 → 兜底模型）")
    print("  · 兜底模型 Qwen/Qwen3.8-27B 首次调用要加载")
    print("=" * 62)
    return 0


if __name__ == "__main__":
    sys.exit(main())
