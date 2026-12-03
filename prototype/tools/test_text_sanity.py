#!/usr/bin/env python3
"""文本健全性检查（乱码 / 截断 / 复读）的双后端一致性测试。

两个后端各有一份实现，必须行为一致：
  - ease-code/server.ts           isTextSane() / strSane()
  - easeit-app/server/app/main.py is_text_sane() / sane_str()

做法：
  - Python 侧：从 main.py 用 AST 抽出函数直接跑。
  - TypeScript 侧：用 node 加载 server.ts 导出的 isTextSane 跑（走真实实现，
    不做正则转写，避免"转写本身有 bug"掩盖真实差异）。

用法：
    python3 prototype/tools/test_text_sanity.py
"""

from __future__ import annotations

import ast
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PY_MAIN = ROOT / "easeit-app" / "server" / "app" / "main.py"
TS_SERVER = ROOT / "ease-code" / "server.ts"
TS_NODE = ROOT / "ease-code" / "node_modules" / ".bin" / "tsx"


# ---------------------------------------------------------------------------
# Python 侧抽取
# ---------------------------------------------------------------------------

def extract_python() -> tuple[object, object]:
    tree = ast.parse(PY_MAIN.read_text(encoding="utf-8"))
    ns: dict = {"re": re, "Any": object, "Optional": object}
    wanted = {"is_text_sane", "sane_str"}
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name) and t.id.startswith("_") and t.id.endswith("_RE"):
                    exec(compile(ast.Module(body=[node], type_ignores=[]), "m", "exec"), ns)
        if isinstance(node, ast.FunctionDef) and node.name in wanted:
            exec(compile(ast.Module(body=[node], type_ignores=[]), "m", "exec"), ns)
    missing = wanted - set(ns)
    if missing:
        raise RuntimeError(f"main.py 缺少函数：{missing}")
    return ns["is_text_sane"], ns["sane_str"]


# ---------------------------------------------------------------------------
# TypeScript 侧：真跑 node
# ---------------------------------------------------------------------------

RUNNER_TS = r"""
import { isTextSane } from './sanity_extract.ts';

const CASES = JSON.parse(process.argv[2]);
const out = CASES.map((c) => {
  try {
    return { ok: isTextSane(c.value) };
  } catch (e) {
    return { ok: null, err: String(e) };
  }
});
console.log(JSON.stringify(out));
"""


def extract_typescript(cases: list[dict]) -> list[dict]:
    """用 tsx 跑真实的 isTextSane 实现。

    不能直接 import server.ts —— 它 import express 并在模块顶层 listen()，
    进程会挂住。这里从 server.ts 里**原样抠出** isTextSane / strSane 两个函数
    写进一个临时模块再跑，跑的是真实源码，不是转写版本。
    """
    if not TS_NODE.exists():
        raise RuntimeError(f"找不到 tsx：{TS_NODE}（先在 ease-code 跑 npm install）")

    src = TS_SERVER.read_text(encoding="utf-8")

    def grab(sig: str) -> str:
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

    extracted = grab("export function isTextSane(") + "\n\n" + grab("function strSane(") + "\n"

    tmpdir = TS_SERVER.parent
    extract_path = tmpdir / "sanity_extract.ts"
    runner_path = tmpdir / "sanity_runner.ts"
    extract_path.write_text(extracted, encoding="utf-8")
    runner_path.write_text(RUNNER_TS, encoding="utf-8")
    try:
        proc = subprocess.run(
            [str(TS_NODE), str(runner_path), json.dumps(cases, ensure_ascii=False)],
            cwd=str(tmpdir),
            capture_output=True,
            text=True,
            timeout=120,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"tsx 运行失败：\n{proc.stderr[-1500:]}")
        return json.loads(proc.stdout.strip().splitlines()[-1])
    finally:
        extract_path.unlink(missing_ok=True)
        runner_path.unlink(missing_ok=True)


# ---------------------------------------------------------------------------
# 用例
# ---------------------------------------------------------------------------

# (名称, 输入, 期望是否健康)
CASES: list[tuple[str, object, bool]] = [
    ("正常中文句子", "你这家店味道不错，下次还来。", True),
    ("正常含英文", "这个 SKU 的价格太高了", True),
    ("正常含数字", "我们约在 3 点见面", True),
    ("短词豁免", "好的", True),
    ("短句豁免", "嗯嗯", True),
    ("U+FFFD 替换符", "这是���乱码", False),
    ("Latin-1 乱码", "ä½ å¥½ è¿äº¬", False),
    ("Â 前缀乱码", "Âä½ ", False),
    ("控制字符", "abc\x00\x01\x02\x03\x04\x05def", False),
    ("单字符复读", "啊" * 30, False),
    ("子串复读", "我很好我很好我很好我很好我很好", False),
    ("纯标点", "。。。！！！???", False),
    ("纯英文长句", "This is an entirely english sentence with no chinese", False),
    ("纯数字", "12345", False),
    ("空串", "", False),
    ("None", None, False),
    ("字典", {"a": 1}, False),
]

FALLBACK = "FALLBACK"


def main() -> int:
    py_sane, py_str = extract_python()

    payload = [{"value": v} for _, v, _ in CASES]
    ts_results = extract_typescript(payload)

    failures = 0
    print("=" * 70)
    print("文本健全性检查 · 双后端一致性测试")
    print("=" * 70)

    for i, (name, value, expect) in enumerate(CASES):
        py_got = py_sane(value)
        ts_got = ts_results[i]["ok"]

        bad = []
        if py_got != expect:
            bad.append("py")
        if ts_got != expect:
            bad.append("ts")
        if py_got != ts_got:
            bad.append("sync")

        if bad:
            failures += 1
            print(
                f"  FAIL {name:16} expect={expect!s:5} py={py_got!s:5} ts={ts_got!s:5}  ({','.join(bad)})"
            )
        else:
            print(f"  ok   {name:16} expect={expect!s:5} py={py_got!s:5} ts={ts_got!s:5}")

    # sane_str 兜底行为（Python 侧；TS 侧等价逻辑已由上面的 sync 覆盖）
    print("-" * 70)
    for name, value, want in [
        ("乱码→兜底", "ä½ å¥½", FALLBACK),
        ("正常→原样", "正常文本", "正常文本"),
        ("None→兜底", None, FALLBACK),
        ("空串→兜底", "", FALLBACK),
        ("纯数字→兜底", "12345", FALLBACK),
    ]:
        got = py_str(value, FALLBACK)
        if got != want:
            failures += 1
            print(f"  FAIL sane_str {name:14} want={want!r} got={got!r}")
        else:
            print(f"  ok   sane_str {name:14} → {got!r}")

    print("=" * 70)
    if failures:
        print(f"失败 {failures} 项")
        return 1
    print(
        f"全部通过（{len(CASES)} 个用例 × 2 个后端 + 5 个兜底用例）"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
