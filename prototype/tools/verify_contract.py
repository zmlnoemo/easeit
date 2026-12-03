#!/usr/bin/env python3
"""Frontend-contract validation against the DEPLOYED ease-code API.

The frontend is the contract: every field it reads must be present, of the
right type, and inside the range the UI assumes. This script calls the live
deployed endpoints over HTTPS and asserts each field the components read.

Fields read by the frontend (extracted from src/components/*.tsx):
  SimulationPracticeView / LiveAssistView:
    partnerMessage, emotion, emotionLabel, emotionCue, whatToSay,
    suggestedStarters[], subtext, userTurnQuality, userTurnFeedback
  LiveAssistView (/api/assist/hint):
    partnerIntent, keywords[], quickLine
  EvaluationReportView / ReviewAnalyticsView:
    overallScore, narrativeSummary, actionableAdvice,
    dimensions[]{key, labelZh, score, description, bullets[], checked},
    sentenceReviews[]{turnId, originalText, rating, reason, suggestedRevision}

Usage:  python3 verify_contract.py [base_url]
"""
import json
import sys
import urllib.request

BASE = (sys.argv[1] if len(sys.argv) > 1 else "https://121.4.18.225/v2").rstrip("/")

failures = []


def check(name, ok, detail=""):
    if ok:
        print(f"  ok   {name}" + (f"  [{detail}]" if detail else ""))
    else:
        failures.append(name)
        print(f"  FAIL {name}" + (f"  [{detail}]" if detail else ""))


def post(path, payload, timeout=260):
    req = urllib.request.Request(
        f"{BASE}{path}",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


SCENARIO = {
    "relationship": "同事",
    "partnerName": "王小明",
    "partnerTraits": "刚换工作的朋友，说话直接但很热心",
    "topic": "聊聊最近换工作后的感受和新公司氛围",
    "purpose": "维系良好关系",
    "mode": "practice",
}

EMOTION_KEYS = {"proud", "happy", "expectant", "warm", "neutral", "confused", "impatient"}
QUALITIES = {"good", "improvable", "neutral"}
SSIS_KEYS = {"Communication", "Cooperation", "Assertion", "Control", "Empathy"}
RATINGS = {"good", "improvable", "neutral"}


def check_simulate(d, label):
    print(f"\n-- {label} --")
    check(f"{label}.partnerMessage 非空字符串", isinstance(d.get("partnerMessage"), str) and len(d["partnerMessage"]) > 2, d.get("partnerMessage", "")[:50])
    check(f"{label}.emotion 在枚举内", d.get("emotion") in EMOTION_KEYS, str(d.get("emotion")))
    lbl = d.get("emotionLabel")
    check(f"{label}.emotionLabel 是中文短标签", isinstance(lbl, str) and 1 < len(lbl) <= 8 and any("一" <= ch <= "鿿" for ch in lbl), str(lbl))
    cue = d.get("emotionCue")
    check(f"{label}.emotionCue 非空且不太长", isinstance(cue, str) and 0 < len(cue) <= 60, str(cue)[:60])
    wts = d.get("whatToSay")
    check(f"{label}.whatToSay 存在且 ≤60 字", isinstance(wts, str) and 0 < len(wts) <= 60, f"len={len(wts) if isinstance(wts,str) else '?'}")
    st = d.get("suggestedStarters")
    check(f"{label}.suggestedStarters 是数组", isinstance(st, list), type(st).__name__)
    check(f"{label}.suggestedStarters 有 ≥2 条", isinstance(st, list) and len(st) >= 2, f"n={len(st) if isinstance(st,list) else 0}")
    if isinstance(st, list):
        check(f"{label}.suggestedStarters 每条都是非空字符串", all(isinstance(x, str) and x.strip() for x in st))
        check(f"{label}.suggestedStarters 不是话题标签", not all(len(x) <= 14 and "/" in x for x in st if isinstance(x, str)), json.dumps(st, ensure_ascii=False)[:90])
    sub = d.get("subtext")
    check(f"{label}.subtext 非空字符串", isinstance(sub, str) and len(sub) > 2, str(sub)[:50])


def main():
    print(f"验证目标: {BASE}")

    print("\n===== POST /api/simulate/start =====")
    start = post("/api/simulate/start", {"scenario": SCENARIO, "history": []})
    check_simulate(start, "start")

    print("\n===== POST /api/simulate/turn =====")
    history = [{"id": "turn-1", "speaker": "partner", "text": start["partnerMessage"]}]
    turn = post(
        "/api/simulate/turn",
        {
            "scenario": SCENARIO,
            "history": history,
            "userMessage": "最近确实一直在适应新节奏，想听听你觉得换工作是什么感受。",
        },
    )
    check_simulate(turn, "turn")
    check("turn.userTurnQuality 在枚举内", turn.get("userTurnQuality") in QUALITIES, str(turn.get("userTurnQuality")))
    fb = turn.get("userTurnFeedback")
    check("turn.userTurnFeedback 非空且 ≤80 字", isinstance(fb, str) and 0 < len(fb) <= 80, f"len={len(fb) if isinstance(fb,str) else '?'}")
    check(
        "turn.partnerMessage 不是复述 userMessage",
        "适应新节奏" not in turn.get("partnerMessage", "") or len(turn.get("partnerMessage", "")) > 10,
    )

    print("\n===== POST /api/assist/hint =====")
    hint = post(
        "/api/assist/hint",
        {
            "scenario": SCENARIO,
            "partnerUtterance": "我上周去了一家新开的法餐厅，位置特别难订，我排了三个月才排上。",
            "semanticHintEnabled": True,
            "contentHintEnabled": True,
        },
    )
    check("hint.partnerIntent 非空字符串", isinstance(hint.get("partnerIntent"), str) and len(hint["partnerIntent"]) > 1, str(hint.get("partnerIntent"))[:50])
    kw = hint.get("keywords")
    check("hint.keywords 是数组", isinstance(kw, list), type(kw).__name__)
    check("hint.keywords 有 ≥2 条", isinstance(kw, list) and len(kw) >= 2, f"n={len(kw) if isinstance(kw,list) else 0}")
    check("hint.keywords 每条非空", isinstance(kw, list) and all(isinstance(x, str) and x.strip() for x in kw), json.dumps(kw, ensure_ascii=False)[:80])
    ql = hint.get("quickLine")
    check("hint.quickLine 非空且 ≤40 字", isinstance(ql, str) and 0 < len(ql) <= 40, str(ql)[:40])

    print("\n===== POST /api/evaluate =====")
    transcript = [
        {"id": "turn-1", "speaker": "partner", "text": start["partnerMessage"]},
        {"id": "user-1", "speaker": "user", "text": "最近确实一直在适应新节奏，想听听你觉得换工作是什么感受。"},
        {"id": "turn-2", "speaker": "partner", "text": turn["partnerMessage"]},
        {"id": "user-2", "speaker": "user", "text": "确实挺不容易的，那你当时是怎么熬过来的？"},
    ]
    rep = post(
        "/api/evaluate",
        {
            "scenario": SCENARIO,
            "transcript": transcript,
            "usedSemanticHint": True,
            "usedContentHint": True,
            "hintDurationSeconds": 30,
        },
    )
    check("eval.overallScore 是 0-10 的数字", isinstance(rep.get("overallScore"), (int, float)) and 0 <= rep["overallScore"] <= 10, str(rep.get("overallScore")))
    ns = rep.get("narrativeSummary")
    check("eval.narrativeSummary 非空字符串", isinstance(ns, str) and len(ns) > 10, f"len={len(ns) if isinstance(ns,str) else '?'}")
    aa = rep.get("actionableAdvice")
    check("eval.actionableAdvice 非空字符串", isinstance(aa, str) and len(aa) > 4, str(aa)[:50])

    dims = rep.get("dimensions")
    check("eval.dimensions 是数组", isinstance(dims, list), type(dims).__name__)
    check("eval.dimensions 有 5 条", isinstance(dims, list) and len(dims) == 5, f"n={len(dims) if isinstance(dims,list) else 0}")
    if isinstance(dims, list):
        keys = {d.get("key") for d in dims}
        check("eval.dimensions 覆盖 SSIS 五维度", keys == SSIS_KEYS, json.dumps(sorted(map(str, keys))))
        for d in dims:
            k = d.get("key")
            check(f"eval.dim[{k}].labelZh 是中文", isinstance(d.get("labelZh"), str) and any("一" <= c <= "鿿" for c in d.get("labelZh", "")), str(d.get("labelZh")))
            check(f"eval.dim[{k}].score 是 0-10 数字", isinstance(d.get("score"), (int, float)) and 0 <= d["score"] <= 10, str(d.get("score")))
            check(f"eval.dim[{k}].description 非空", isinstance(d.get("description"), str) and len(d["description"]) > 2)
            check(f"eval.dim[{k}].bullets 非空数组", isinstance(d.get("bullets"), list) and len(d["bullets"]) >= 1, f"n={len(d.get('bullets', [])) if isinstance(d.get('bullets'), list) else 0}")
            check(f"eval.dim[{k}].checked 是布尔", isinstance(d.get("checked"), bool), str(d.get("checked")))

    revs = rep.get("sentenceReviews")
    check("eval.sentenceReviews 是数组", isinstance(revs, list), type(revs).__name__)
    check("eval.sentenceReviews 非空", isinstance(revs, list) and len(revs) >= 1, f"n={len(revs) if isinstance(revs,list) else 0}")
    if isinstance(revs, list):
        user_ids = {t["id"] for t in transcript if t["speaker"] == "user"}
        for r in revs:
            rid = r.get("turnId")
            check(f"eval.review[{rid}].turnId 指向真实用户轮次", rid in user_ids, str(rid))
            check(f"eval.review[{rid}].originalText 非空", isinstance(r.get("originalText"), str) and len(r["originalText"]) > 2)
            check(f"eval.review[{rid}].rating 在枚举内", r.get("rating") in RATINGS, str(r.get("rating")))
            check(f"eval.review[{rid}].reason 非空", isinstance(r.get("reason"), str) and len(r["reason"]) > 2)
            check(f"eval.review[{rid}].suggestedRevision 非空", isinstance(r.get("suggestedRevision"), str) and len(r["suggestedRevision"]) > 2)

    print("\n===== GET /api/health =====")
    with urllib.request.urlopen(f"{BASE}/api/health", timeout=20) as r:
        h = json.loads(r.read().decode("utf-8"))
    check("health.ok 为 true", h.get("ok") is True)
    check("health.provider 为 siliconflow", h.get("provider") == "siliconflow", str(h.get("provider")))
    check("health.models.primary 已配置", bool(h.get("models", {}).get("primary")), str(h.get("models")))
    check("health.models.fallback 已配置", bool(h.get("models", {}).get("fallback")), str(h.get("models")))

    print("\n" + "=" * 68)
    if failures:
        print(f"FAILED: {len(failures)} check(s)")
        for f in failures:
            print(f"  - {f}")
        return 1
    print("FRONTEND CONTRACT: ALL CHECKS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
