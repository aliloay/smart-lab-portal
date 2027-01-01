"""Which installed embedding model finds the right checked answer? (2026-12-29)

    py tools/assistant_eval/embed_compare.py --ollama http://127.0.0.1:11435 --models nomic-embed-text,embeddinggemma
        [--split dev] [--out result.json]

Every project question of the bank (with its paraphrases) is compared with all wordings of the checked answers. "Right" =
the found answer holds the facts the bank expects. The word rules of the assistant are measured on the same questions.
Runs on the processor only. Needs numpy.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import statistics
import sys
import time
import urllib.request

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path[:0] = [str(HERE), str(REPO / "backend" / "app" / "services" / "assistant")]
import matching  # noqa: E402
from run_eval import load_bank  # noqa: E402

# the way each model wants its texts (model cards)
PREFIX = {"nomic-embed-text": ("search_query: ", "search_query: "), "embeddinggemma": ("task: sentence similarity | query: ",) * 2,
          "qwen3-embedding": ("Instruct: Find the question that asks the same thing\nQuery: ", "")}


def embed(url: str, model: str, texts: list, prefix: str) -> np.ndarray:
    out = []
    for i in range(0, len(texts), 32):
        body = {"model": model, "input": [prefix + t for t in texts[i:i + 32]], "options": {"num_gpu": 0, "num_thread": 4}, "keep_alive": "2m"}
        req = urllib.request.Request(url + "/api/embed", json.dumps(body).encode(), {"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=300) as r:
            out += json.load(r)["embeddings"]
    v = np.asarray(out, dtype=np.float32)
    return v / np.linalg.norm(v, axis=1, keepdims=True)


def ok(check: dict, text: str) -> bool:
    return all(re.search(x, text, re.I | re.S) for x in check.get("all", [])) and (not check.get("any") or any(re.search(x, text, re.I | re.S) for x in check["any"])) \
        and not any(re.search(x, text, re.I | re.S) for x in check.get("none", []))


def main() -> None:
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--ollama", default="http://127.0.0.1:11435")
    a.add_argument("--models", default="nomic-embed-text,embeddinggemma,qwen3-embedding:0.6b")
    a.add_argument("--split", default="dev")
    a.add_argument("--out")
    o = a.parse_args()
    entries = json.loads((REPO / "backend/app/assistant_data/pack.json").read_text(encoding="utf-8"))["entries"]
    text_of = lambda e: " ".join([e["a"], *e.get("more", [])])  # noqa: E731
    # only questions one of the checked answers can answer at all
    qs = [(q, c) for c in load_bank() if c["split"] == o.split and set(c["expected_route"]) & {"PROJECT_KNOWLEDGE"} and not c.get("earlier") and not c.get("target")
          for q in [c["user_question"], *(c.get("paraphrases") or [])] if any(ok(c["check"], text_of(e)) for e in entries)]
    rows = [(i, w) for i, e in enumerate(entries) for w in [e["q"], *e.get("also", [])]]
    owner = np.array([i for i, _ in rows])
    print(len(qs), "questions,", len(rows), "wordings of", len(entries), "answers")
    m = matching.Matcher(entries)
    word = np.zeros((len(qs), len(entries)), dtype=np.float32)
    ids = {e["id"]: i for i, e in enumerate(entries)}
    for k, (q, _) in enumerate(qs):
        for s, e, _w in m.best(q, None, 20):
            word[k, ids[e["id"]]] = s
    report = {}

    def measure(name, sim, extra=None):
        best = sim.argmax(1)
        good = np.array([ok(c["check"], text_of(entries[b])) for (_, c), b in zip(qs, best)])
        top = sim.max(1)
        line = {"right_pct": round(100 * float(good.mean()), 1), **(extra or {})}
        for t in np.arange(0.95, 0.45, -0.01):                       # the lowest limit that keeps 98 % of the given answers right
            given = top >= t
            if given.sum() and good[given].mean() < 0.98:
                break
            line["limit_98"], line["answered_at_98_pct"] = round(float(t), 2), round(100 * float(given.mean()), 1)
        report[name] = line
        print(f"{name:<34} {line}")
        return best, good, top
    measure("word rules", word)
    for model in [x.strip() for x in o.models.split(",") if x.strip()]:
        pq, pd = next((p for k, p in PREFIX.items() if model.startswith(k)), ("", ""))
        t0 = time.perf_counter()
        docs = embed(o.ollama, model, [w for _, w in rows], pd)
        t_docs = time.perf_counter() - t0
        qv = embed(o.ollama, model, [q for q, _ in qs], pq)
        single = []
        for q, _ in qs[:12]:
            t0 = time.perf_counter()
            embed(o.ollama, model, [q], pq)
            single.append(1000 * (time.perf_counter() - t0))
        sims = qv @ docs.T
        sem = np.full((len(qs), len(entries)), -1.0, dtype=np.float32)
        for i in range(len(entries)):
            sem[:, i] = sims[:, owner == i].max(1)
        extra = {"build_s": round(t_docs, 1), "query_ms_median": round(statistics.median(single), 1), "dim": int(docs.shape[1])}
        best, good, top = measure(model, sem, extra)
        for w in (0.35, 0.5, 0.65):
            measure(f"{model} + words ({w})", w * word + (1 - w) * sem)
        for (q, c), b, g, t in list(zip(qs, best, good, top))[:400]:
            if not g and "-v" in sys.argv:
                print(f"     {t:.2f} {q} -> {entries[b]['q']}")
    if o.out:
        pathlib.Path(o.out).write_text(json.dumps({"questions": len(qs), "split": o.split, "models": report}, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
