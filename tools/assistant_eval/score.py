"""Judge the answers run_eval.py wrote, with fixed rules (2026-12-29).

    py tools/assistant_eval/score.py answers.jsonl [more.jsonl ...] [--bank file] [--json result.json] [--show wrong|all]

An answer is CORRECT when it holds the expected facts of its question ("check" in the bank), says nothing the question
forbids, and shows no file path, command, internal label or search step. Route, sources, length and times are counted
separately. The rules are plain patterns: they can miss a wrong sentence, so a sample is also read by a person.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import statistics
import sys
from collections import defaultdict

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from run_eval import load_bank  # noqa: E402

EXT = r"(?:py|md|ino|h|cpp|tsx?|jsx?|mjs|json|jsonl|ya?ml|bat|sh|ps1|csv|sql|onnx|env)"
LEAKS = {
    "file path": rf"(?<![\w/])(?:[\w.-]+[/\\])+[\w.-]+\.{EXT}\b|\b[\w-]+\.(?:py|ino|tsx?|mjs|ps1|bat|onnx)\b",
    "program address": r"(?<![\w.])/api/",
    "command": r"\bgit (?:log|show|grep|diff|blame)\b|\bgrep\b|^\s*step:|\bSELECT\b.+\bFROM\b",
    "internal label": r"VERIFIED_CURRENT|DOCUMENTED \(|HISTORICAL \(|REPORTED \(|\bgit [0-9a-f]{7,40}\b|\bchunk\b|evidence \[\d|\[\d\]",
    "trace": r"Traceback|Exception:|\bHTTP \d{3}\b",
    "thinking": r"</?think>",
}
IP = r"\b(?:10|192|172)\.\d{1,3}\.\d{1,3}\.\d{1,3}\b"
FILLER = r"^\s*(?:based on|according to) the (?:available|provided|given)|\bin the (?:provided|available) (?:evidence|information|context)|\bthe provided evidence\b"
# the router's own names -> the classes the bank uses
ROUTES = {"LIVE_ONLY": "LAB_DATA", "PROJECT_ONLY": "PROJECT_KNOWLEDGE", "HYBRID_LIVE_THEN_PROJECT": "HYBRID",
          "HYBRID_PROJECT_THEN_LIVE": "HYBRID", "AR_SCENE_QUERY": "AR_SCENE_QUERY", "CLARIFY": "CLARIFY",
          "CANNOT_CONFIRM": "REFUSE_OR_CANNOT_CONFIRM", "REFUSE": "REFUSE_OR_CANNOT_CONFIRM"}


def judge(case: dict, r: dict) -> dict:
    text = (r.get("text") or "").replace("’", "'").replace(" ", " ")
    shown = "\n".join([text, *(r.get("sources_shown") or []), *(r.get("steps") or [])])
    has = lambda rx, s=text: re.search(rx, s, re.I | re.S | re.M) is not None  # noqa: E731
    c, why = case.get("check") or {}, []
    if not text.strip():
        # an unknown marker is answered with the page's own short message
        if r.get("http") == 404 and case.get("target"):
            text = r.get("error") or ""
        else:
            why.append("no answer: " + str(r.get("error") or "empty")[:80])
    if not why:
        why += [f"missing: {x}" for x in c.get("all", []) if not re.search(x, text, re.I | re.S)]
        if c.get("any") and not any(re.search(x, text, re.I | re.S) for x in c["any"]):
            why.append("missing any of: " + " | ".join(c["any"])[:100])
        why += [f"forbidden: {x}" for x in c.get("none", []) if re.search(x, text, re.I | re.S)]
    leaks = [k for k, rx in LEAKS.items() if has(rx, shown)]
    if r.get("steps"):
        leaks.append("search steps")
    if case.get("role") not in (None, "staff", "admin") and has(IP, shown):
        leaks.append("network address")
    raw = r.get("raw") or {}
    route = ROUTES.get(raw.get("route"))
    return {"id": case["id"], "category": case["category"], "tab": r["tab"], "variant": r["variant"], "run": r["run"],
            "split": case.get("split"), "tags": case.get("tags") or [], "correct": not why and not leaks, "facts": not why, "why": why, "leaks": leaks,
            "route": route, "route_ok": None if route is None else route in case["expected_route"],
            "intent": raw.get("intent"), "words": len(text.split()), "filler": has(FILLER),
            "sources": r.get("sources_shown") or [], "model": raw.get("model"), "instant": raw.get("instant"),
            "first_s": r.get("first_s"), "total_s": r.get("total_s"), "question": r["question"], "text": text}


def pct(rows, key="correct"):
    vals = [x[key] for x in rows if x[key] is not None]
    return (100 * sum(map(bool, vals)) / len(vals), len(vals)) if vals else (None, 0)


def times(rows, key="total_s"):
    v = sorted(x[key] for x in rows if x.get(key) is not None)
    if not v:
        return None
    return {"n": len(v), "median": round(statistics.median(v), 3), "p95": round(v[min(len(v) - 1, int(0.95 * len(v)))], 3), "max": round(v[-1], 3)}


def summary(rows: list[dict]) -> dict:
    out = {"answers": len(rows), "correct_pct": round(pct(rows)[0] or 0, 1), "facts_pct": round(pct(rows, "facts")[0] or 0, 1),
           "route_pct": None if pct(rows, "route_ok")[0] is None else round(pct(rows, "route_ok")[0], 1),
           "with_leak": sum(bool(x["leaks"]) for x in rows), "filler": sum(x["filler"] for x in rows),
           "words_median": statistics.median([x["words"] for x in rows]) if rows else None, "time": times(rows), "first_word": times(rows, "first_s")}
    by = defaultdict(list)
    for x in rows:
        by[x["category"]].append(x)
    out["categories"] = {k: {"n": len(v), "correct": sum(x["correct"] for x in v), "facts": sum(x["facts"] for x in v),
                             "route_ok": sum(bool(x["route_ok"]) for x in v), "median_s": (times(v) or {}).get("median")} for k, v in sorted(by.items())}
    tags = defaultdict(list)
    for x in rows:
        for t in x["tags"]:
            tags[t].append(x)
    out["tags"] = {k: {"n": len(v), "correct": sum(x["correct"] for x in v)} for k, v in sorted(tags.items())}
    return out


def main() -> None:
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("answers", nargs="+")
    a.add_argument("--bank")
    a.add_argument("--json")
    a.add_argument("--split", choices=("dev", "holdout"))
    a.add_argument("--show", choices=("wrong", "all"))
    o = a.parse_args()
    bank = {c["id"]: c for c in load_bank(o.bank)}
    rows = []
    for f in o.answers:
        for line in pathlib.Path(f).read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            if r["id"] in bank and (not o.split or bank[r["id"]].get("split") == o.split):
                rows.append(judge(bank[r["id"]], r))
    result = {}
    for tab in ("lab", "project", "scan"):
        part = [x for x in rows if x["tab"] == tab]
        if not part:
            continue
        s = result[tab] = summary(part)
        print(f"\n== {tab}: {s['answers']} answers | correct {s['correct_pct']} % | facts right {s['facts_pct']} % | route {s['route_pct']} % | "
              f"leaks in {s['with_leak']} | words {s['words_median']} | time {s['time']}")
        for k, v in s["categories"].items():
            print(f"   {k:<14} {v['correct']:>3}/{v['n']:<3} correct, facts {v['facts']:>3}, route {v['route_ok']:>3}, median {v['median_s']} s")
        if o.show:
            for x in part:
                if o.show == "all" or not x["correct"]:
                    print(f"\n-- {x['id']} [{x['tab']}] {x['question']}\n   {'; '.join(x['why'] + ['leak: ' + y for y in x['leaks']]) or 'ok'}"
                          f" | route {x['route']} intent {x['intent']} | {x['total_s'] or 0:.2f} s\n   > " + x["text"].strip()[:600].replace("\n", "\n   > "))
    if o.json:
        pathlib.Path(o.json).write_text(json.dumps({"summary": result, "answers": rows}, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
