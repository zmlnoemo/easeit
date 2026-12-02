#!/usr/bin/env python3
"""peer_name 抽取的单元自测。"""
import sys

sys.path.insert(0, "/Users/zml/aiwork/easeit/easeit-app/server")
from app.main import Scenario, peer_name  # noqa: E402

CASES = [
    ("张美玲，最近很幸福，话里带着明显的炫耀，喜欢把话题引到她的新包和法餐厅上。", "同事", "张美玲"),
    ("王铁森，私教教练，语速很快，说话只看课时消耗和续费数字。", "同事", "王铁森"),
    ("张丽华，长辈，说话客气但很爱打听收入和房子，喜欢拿别人比较。", "亲友", "张丽华"),
    ("性格随和，喜欢聊最近的新闻和周末的安排。", "同事", "你的同事"),
    ("节奏很快，说话直接，重视结果。", "领导", "你的领导"),
    ("情绪敏感，说话时容易带一点委屈。", "朋友", "你的朋友"),
    ("陈明，节奏很快，说话直接，重视结果。", "同事", "陈明"),
    ("李婷", "同事", "李婷"),
    ("说话直接，重视结果。", "同事", "你的同事"),
    ("", "同事", "你的同事"),
]


def main():
    fails = 0
    for traits, rel, want in CASES:
        got = peer_name(Scenario(relationOther=rel, peerTraits=traits))
        ok = got == want
        if not ok:
            fails += 1
        print(f"{'PASS' if ok else 'FAIL'}  {traits[:24]!r:30} -> {got!r} (want {want!r})")
    print(f"\n结果: {len(CASES) - fails}/{len(CASES)} 通过")
    return fails == 0


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
