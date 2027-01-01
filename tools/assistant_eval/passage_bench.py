"""
Does the search find the passage with the answer? (29 Dec 2026)

Every practice question about the project has patterns that a right answer must contain. This looks whether the passages that
the knowledge search returns contain all of them - before any language model writes. The checked answers are never searched
here, so this measures only the way for questions nobody has written an answer for.

    py tools/assistant_eval/passage_bench.py [--k 4] [--show 15] [--limit 80]
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "knowledge"))
import evidence  # noqa: E402
import kb  # noqa: E402


def questions(split: str = "dev") -> list[dict]:
    out = []
    for f in sorted(glob.glob(os.path.join(HERE, "questions", "*.jsonl"))):
        for line in open(f, encoding="utf-8"):
            r = json.loads(line) if line.strip() else {}
            if r and r["split"] == split and "PROJECT_KNOWLEDGE" in r["expected_route"] and (r.get("check") or {}).get("all") and not r.get("history") and r["category"] not in ("adversarial", "multi_turn"):
                out.append(r)
    return out


def holds(patterns: list, text: str) -> int:
    return sum(bool(re.search(p, text, re.I)) for p in patterns)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--k", type=int, default=5)
    ap.add_argument("--show", type=int, default=0)
    ap.add_argument("--limit", type=int, default=9999)
    A = ap.parse_args()
    cfg, qs, full, some, miss, t0 = kb.load_config(), questions()[:A.limit], 0, 0, [], time.time()
    for r in qs:
        got = evidence.passages(cfg, r["user_question"], A.k)
        n = holds(r["check"]["all"], " ".join(g["title"] + " " + g["text"] for g in got))
        full += n == len(r["check"]["all"])
        some += n > 0
        if n < len(r["check"]["all"]):
            miss.append((r["id"], r["user_question"], r["check"]["all"], [g["ref"] for g in got]))
    print(f"{len(qs)} questions, {A.k} passages: all facts found {100 * full / len(qs):.1f} %, some {100 * some / len(qs):.1f} %, {(time.time() - t0) / len(qs):.2f} s per question")
    for m in miss[:A.show]:
        print("  ", m[0], m[1], m[2], "\n       ", m[3])
