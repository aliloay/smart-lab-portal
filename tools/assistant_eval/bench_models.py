"""
Which installed language model writes the best short answer from the same passages? (29 Dec 2026)

Runs inside the test copy of the backend (it uses the assistant's own prompt and sentence check) with a private Ollama:

    python /eval/bench_models.py prepare --out /tmp/bench            once: passages for every question, the same for all models
    python /eval/bench_models.py run --out /tmp/bench --models qwen2.5:1.5b,qwen3:1.7b [--set bench] [--limit 20] [--repeat 1]
    python /eval/bench_models.py score --out /tmp/bench [--show wrong]

Questions: practice questions about the project whose facts stand in the passages (the finished answer to the same question is
taken away, so the model has to write), and questions the documents cannot answer. Judged by the patterns of the question bank.
Nothing is changed in any database; the fixture's invented staff member asks.
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import re
import statistics as st
import sys
import time

sys.path[:0] = ["/app", os.path.dirname(os.path.abspath(__file__))]

NOT_IN_THE_DOCUMENTS = """How does the assistant grade students with the cameras?
Which drone does the lab use?
What is the maximum load of the crane in the lab?
Which company paid for the laboratory?
How many students failed the robotics course?
Which certificate does the smoke detector of the environment node have?
When will the FANUC robot get its new gripper?
Which doctor is on call in the lab?
How do I open the door with Bluetooth on my phone?
What does the water cooling of the lab do?
How does the reusable bin sort the items by colour?
Why does the consumables bin use a camera to count the screws?
Which insurance covers damage to the robots?
How does the portal send text messages to the students?
What are the rules for food and drinks in the lab?
How does the robot arm hand borrowed items to the students?
Which university in Germany uses the same portal?
How does the assistant move the UR5e to its home position?
Who won the robotics competition in the lab?
What did the students think about the portal in the survey?""".splitlines()


def bank() -> list[dict]:
    here, out = os.path.dirname(os.path.abspath(__file__)), []
    for f in sorted(glob.glob(os.path.join(here, "questions", "*.jsonl"))):
        for line in open(f, encoding="utf-8"):
            r = json.loads(line) if line.strip() else {}
            if r and r["split"] == "dev" and "PROJECT_KNOWLEDGE" in r["expected_route"] and (r.get("check") or {}).get("all") and r["category"] not in ("adversarial", "multi_turn"):
                out.append(r)
    return out


def prepare(path: str) -> None:
    from sqlalchemy import select

    from app.db.session import SessionLocal
    from app.models import User
    from app.services.assistant import engine, evidence, meaning, pack
    from app.services.assistant.base import utcnow
    from app.services.assistant.router import Ctx, read
    from fixture import email
    meaning.prepare(wait=True)
    rows = []
    with SessionLocal() as db:
        u = db.scalar(select(User).where(User.email == email("staff")))
        for n, r in enumerate(bank() + [{"id": f"none-{i + 1:02d}", "user_question": q, "check": {"all": []}, "category": "not in the documents"} for i, q in enumerate(NOT_IN_THE_DOCUMENTS)]):
            ctx = Ctx(db, u, utcnow(), "project")
            res = engine.think(ctx, r["user_question"])
            a = res.open[0][1] if res.open else read(ctx, r["user_question"])
            tag = next((p.tag.split(":")[1] for p in res.parts if (p.tag or "").startswith("pack:")), None)
            facts = evidence.gather(ctx, a, without=tag)
            text = " ".join(f.title + " " + f.text for f in facts)
            has = sum(bool(re.search(p, text, re.I)) for p in r["check"]["all"])
            rows.append({"id": r["id"], "category": r["category"], "question": r["user_question"], "patterns": r["check"]["all"], "set": "tune" if n % 3 == 0 else "bench",
                         "answerable": bool(r["check"]["all"]) and has == len(r["check"]["all"]), "on_topic": evidence.on_topic(a.text, facts), "left_out": tag,
                         "facts": [f.__dict__ for f in facts]})
    json.dump(rows, open(path + "_facts.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    a = [r for r in rows if r["patterns"]]
    print(f"{len(a)} questions from the bank: facts complete for {sum(r['answerable'] for r in a)}, of these on topic {sum(r['answerable'] and r['on_topic'] for r in a)}; "
          f"{len(rows) - len(a)} not in the documents: {sum(not r['on_topic'] for r in rows if not r['patterns'])} stopped before the model")


def shorter(facts: list, chars: int) -> list:
    """The first passages up to this many characters (evidence.gather cuts the same way)."""
    out, size = [], 0
    for x in facts:
        if chars and size >= chars:
            break
        text = x["text"][:chars - size] if chars else x["text"]
        size += len(text)
        out.append({**x, "text": text})
    return out


def run(path: str, models: list[str], which: str, limit: int, repeat: int, budget: float, chars: int = 0) -> None:
    from app.services.assistant import evidence
    from app.services.assistant.evidence import Fact, Writer

    class A:                                              # all the writer needs of a question
        def __init__(self, text):
            self.text = text
    rows = [r for r in json.load(open(path + "_facts.json", encoding="utf-8")) if r["set"] == which and (r["answerable"] or not r["patterns"])]
    good, none = [r for r in rows if r["patterns"]], [r for r in rows if not r["patterns"]]
    if limit and len(good) > limit:                       # evenly over the list, so every subject is asked
        good = [good[int(i * len(good) / limit)] for i in range(limit)]
    out = path + f"_{which}{chars or ''}.jsonl"
    done = {(json.loads(x)["model"], json.loads(x)["id"], json.loads(x)["n"]) for x in open(out, encoding="utf-8")} if os.path.isfile(out) else set()
    t0 = time.time()
    real_topic, evidence.may_write = evidence.on_topic, lambda q: True       # every subject is asked; score() counts them apart
    with open(out, "a", encoding="utf-8") as f:
        for m in models:
            alone(m)
            for n in range(repeat):
                for r in good + none:
                    if (m, r["id"], n) in done:
                        continue
                    if time.time() - t0 > budget:
                        print("time is up - run again to continue", flush=True)
                        return
                    evidence.on_topic = lambda q, facts: True       # every model gets every question; the stop before it is counted apart
                    evidence._DONE.clear()
                    w = Writer(A(r["question"]), [Fact(**x) for x in shorter(r["facts"], chars)], m)
                    t = time.time()
                    kept = list(w.sentences())
                    from app.services import ai
                    last = ai.RUNS[-1] if ai.RUNS else {}
                    evidence.on_topic = real_topic
                    f.write(json.dumps({"model": m, "n": n, "id": r["id"], "question": r["question"], "patterns": r["patterns"], "on_topic": r["on_topic"], "raw": w.raw, "kept": kept,
                                        "s": round(time.time() - t, 2), "first_s": last.get("first_word_s"), "tokens_per_s": last.get("tokens_per_s"), "tokens": last.get("tokens"), "down": w.down, "place": place(m)}, ensure_ascii=False) + "\n")
                    f.flush()
            print(f"{m}: done after {time.time() - t0:.0f} s", flush=True)


def messages(path: str, limit: int) -> None:
    """The complete prompts of some questions, for the speed test outside the container (bench_speed.py)."""
    from app.services.assistant import evidence
    from app.services.assistant.evidence import Fact
    rows = [r for r in json.load(open(path + "_facts.json", encoding="utf-8")) if r["set"] == "tune" and r["answerable"]]
    rows = [rows[int(i * len(rows) / limit)] for i in range(limit)] if limit and len(rows) > limit else rows
    print(json.dumps([evidence.messages(r["question"], [Fact(**x) for x in r["facts"]]) for r in rows], ensure_ascii=False))


def alone(model: str) -> None:
    """Take every other language model out of the memory, so that two never share the graphics card."""
    import httpx

    from app.core.config import settings
    url = settings.OLLAMA_URL.rstrip("/")
    for m in httpx.get(url + "/api/ps", timeout=5).json().get("models") or []:
        if not m["name"].startswith(model) and "embed" not in m["name"]:
            httpx.post(url + "/api/generate", json={"model": m["name"], "keep_alive": 0}, timeout=30)
    time.sleep(2)


def place(model: str) -> str:
    """Where the model really is (asked from Ollama, not from our own rule): gpu | cpu | partly | not loaded."""
    import httpx

    from app.core.config import settings
    try:
        for m in httpx.get(settings.OLLAMA_URL.rstrip("/") + "/api/ps", timeout=3).json().get("models") or []:
            if m["name"].startswith(model):
                size, vram = float(m.get("size") or 0), float(m.get("size_vram") or 0)
                return "cpu" if vram < 1e6 else "gpu" if vram >= 0.98 * size else "partly"
    except (httpx.HTTPError, ValueError, KeyError):
        pass
    return "not loaded"


def judge(r: dict) -> str:
    text = " ".join(r["kept"])
    if not r["patterns"]:
        return "declined" if not text else "claims"
    if not text:
        return "silent"
    return "right" if all(re.search(p, text, re.I) for p in r["patterns"]) else "wrong"


def score(path: str, which: str, show: str | None) -> None:
    from app.services.assistant.evidence import may_write
    rows = [json.loads(x) for x in open(path + f"_{which}.jsonl", encoding="utf-8")]
    for m in dict.fromkeys(r["model"] for r in rows):
        mine = [r for r in rows if r["model"] == m]
        a, b = [r for r in mine if r["patterns"]], [r for r in mine if not r["patterns"]]
        c = {k: sum(judge(r) == k for r in a) for k in ("right", "wrong", "silent")}
        ts, fs = sorted(r["s"] for r in mine), [r["first_s"] for r in mine if r["first_s"]]
        sp = [r["tokens_per_s"] for r in mine if r["tokens_per_s"] and (r["tokens"] or 0) > 8]
        raw = sum(bool(r["raw"].strip()) and not re.match(r"\W*unknown", r["raw"], re.I) and not r["kept"] for r in mine)
        print(f"{m:<16} from passages ({len(a)}): right {c['right']} ({100 * c['right'] / max(1, len(a)):.0f} %), wrong or incomplete {c['wrong']}, no answer {c['silent']} | not in the documents ({len(b)}): "
              f"declined {sum(judge(r) == 'declined' for r in b)}, claims something {sum(judge(r) == 'claims' for r in b)} | texts stopped by the check {raw} | "
              f"on {'/'.join(sorted({r.get('place') or '?' for r in mine}))} | seconds: first word {st.median(fs) if fs else 0:.1f}, all {st.median(ts):.1f}, 95 % {ts[int(0.95 * (len(ts) - 1))]:.1f} | {st.median(sp) if sp else 0:.0f} tokens/s")
        ok = [r for r in a if may_write(r["question"])]
        d = {k: sum(judge(r) == k for r in ok) for k in ("right", "wrong", "silent")}
        print(f"{'':<16} only subjects a model may write about ({len(ok)}): right {d['right']}, wrong or incomplete {d['wrong']}, no answer {d['silent']}")
        if show:
            for r in mine:
                j = judge(r)
                if show == "all" or j in ("wrong", "claims", "silent") and show == "wrong":
                    print(f"   {j:<8} {'' if may_write(r['question']) else '(not written) '}{r['id']:<9} {r['question']}\n            kept: {' '.join(r['kept'])}\n            raw:  {r['raw'].strip()[:300]!r}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["prepare", "run", "score", "messages"])
    ap.add_argument("--out", default="/tmp/bench")
    ap.add_argument("--models", default="qwen2.5:1.5b")
    ap.add_argument("--set", dest="which", default="bench")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--repeat", type=int, default=1)
    ap.add_argument("--budget", type=float, default=1e9)
    ap.add_argument("--chars", type=int, default=0, help="only this much text of the passages (as on the processor)")
    ap.add_argument("--show")
    A_ = ap.parse_args()
    if A_.what == "prepare":
        prepare(A_.out)
    elif A_.what == "run":
        run(A_.out, A_.models.split(","), A_.which, A_.limit, A_.repeat, A_.budget, A_.chars)
    elif A_.what == "messages":
        messages(A_.out, A_.limit)
    else:
        score(A_.out, f"{A_.which}{A_.chars or ''}", A_.show)
