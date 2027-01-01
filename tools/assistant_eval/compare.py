"""Two versions of the assistant side by side: every question, both answers, right or wrong by the same rules, and the time.

    py tools/assistant_eval/compare.py old.jsonl new.jsonl [--bank file] [--out table.md] [--title "..."]

old.jsonl and new.jsonl come from run_eval.py with the same questions. The judge is score.py: "right" means the expected facts
are there, nothing forbidden is said, and no file path, command or search step is shown. Cases that got worse come first.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import statistics as st
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from run_eval import load_bank  # noqa: E402
from score import judge  # noqa: E402


def read(path: str) -> dict:
    rows = [json.loads(x) for x in open(path, encoding="utf-8") if x.strip()]
    return {(r["id"], r["tab"], r.get("variant", 0), r.get("run", 0)): r for r in rows}


def cell(text: str, n: int = 420) -> str:
    text = " ".join((text or "(no answer)").replace("|", "/").split())
    return text if len(text) <= n else text[:n] + " ..."


def main() -> None:
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("old")
    a.add_argument("new")
    a.add_argument("--bank")
    a.add_argument("--out")
    a.add_argument("--title", default="Old and new version of the assistant")
    x = a.parse_args()
    bank = {c["id"]: c for c in load_bank(x.bank)}
    old, new = read(x.old), read(x.new)
    keys = [k for k in old if k in new and k[0] in bank]
    rows = []
    for k in keys:
        jo, jn = judge(bank[k[0]], old[k]), judge(bank[k[0]], new[k])
        rows.append((k, old[k], jo["correct"], new[k], jn["correct"], jo["facts"], jn["facts"]))
    n = len(rows) or 1
    sec = lambda r: r.get("total_s") or 0.0  # noqa: E731
    p95 = lambda v: sorted(v)[min(len(v) - 1, int(0.95 * len(v)))]  # noqa: E731
    out = [f"# {x.title}", "", "| | Old | New |", "|---|---|---|",
           f"| Right | {sum(r[2] for r in rows)} of {n} ({100 * sum(r[2] for r in rows) / n:.1f} %) | {sum(r[4] for r in rows)} of {n} ({100 * sum(r[4] for r in rows) / n:.1f} %) |"]
    out.append(f"| Facts right, form not counted | {sum(r[5] for r in rows)} of {n} | {sum(r[6] for r in rows)} of {n} |")
    if rows:
        to, tn = [sec(r[1]) for r in rows], [sec(r[3]) for r in rows]
        out += [f"| Time, median | {st.median(to):.2f} s | {st.median(tn):.2f} s |", f"| Time, 95 % within | {p95(to):.2f} s | {p95(tn):.2f} s |", f"| Longest | {max(to):.1f} s | {max(tn):.1f} s |"]
    worse = [r for r in rows if r[2] and not r[4]]
    out += ["", f"**Got worse: {len(worse)}.** Got better: {sum(not r[2] and r[4] for r in rows)}. Wrong in both: {sum(not r[2] and not r[4] for r in rows)}.", "",
            "| Question | Old answer | Right? | s | New answer | Right? | s |", "|---|---|---|---|---|---|---|"]
    for k, o, ok_o, w, ok_w, *_ in worse + [r for r in rows if r not in worse]:
        out.append(f"| {cell(w.get('question') or bank[k[0]]['user_question'])} | {cell(o.get('text'))} | {'yes' if ok_o else '**no**'} | {sec(o):.1f} | {cell(w.get('text'))} | {'yes' if ok_w else '**no**'} | {sec(w):.1f} |")
    text = "\n".join(out) + "\n"
    if x.out:
        pathlib.Path(x.out).write_text(text, encoding="utf-8")
        print("\n".join(out[:12]))
    else:
        print(text)


if __name__ == "__main__":
    main()
