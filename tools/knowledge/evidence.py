"""
Passages for the portal's assistant (29 Dec 2026): what the project documents say about a question, in plain text.

    py tools/knowledge/evidence.py "how does the relay work"      what the portal would get (for the developer)

The portal asks here only when neither its records nor the checked answers know. It gets the text of the passages, a
plain source name, the kind of proof and the date - no path, no address, no card number. What the assistant may use is
decided before the search: the assistant's own program and the checked answers (the portal has them) are not
searched, plans and old diaries count less than what the documents and the program say today - unless somebody asks for
the history.

How a passage is found: words (BM25 over word stems, the name of the document counts too) and meaning (embeddings) each make
a list, and the two lists are merged by rank. Measured with 155 practice questions (tools/assistant_eval/passage_bench.py):
the passages held every expected fact for 70 % of them before, for 80 % now.
"""
from __future__ import annotations

import math
import os
import re
import sys
import threading
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import friendly  # noqa: E402
import kb  # noqa: E402

NEVER = {"test-code"}
SKIP = re.compile(r"^docs/(?:faq|reviews|thesis|defense|release)/|^docs/(?:HANDOFF|SECURITY_FINDINGS)|DEVICE_KEY_MIGRATION|^docs/knowledge-platform/(?:RESEARCH|GRAPHIFY)"
                  r"|^backend/app/services/(?:assistant/|agent|ai\.|ai_guide)|^backend/app/assistant_data/|^tools/(?:knowledge|assistant_eval|llm_bench|benchmarks|smartlab_cli)/|^docs/reports/evidence_")
WEIGHT = {"DOCUMENTED": 1.0, "CURRENT_CONFIG": 0.9, "TESTED": 0.9, "CURRENT_CODE": 0.7, "HISTORICAL": 0.55, "PROPOSAL": 0.35}
ASKS_HISTORY = re.compile(r"(?i)\b(when|history|changed?|before|earlier|used to|first|originally|incident|happened|in (?:october|november|december)|decid\w*|decision|why did)\b|\b20\d\d\b")
ASKS_RESULT = re.compile(r"(?i)\b(test\w*|measur\w*|result\w*|accura\w*|how (?:fast|long|many|often|good|well|much)|benchmark\w*|rate|percent|speed|latency)\b")


def window(text: str, question: str, width: int) -> str:
    """The part of a passage with most words of the question, cut at the ends of sentences where possible."""
    if len(text) <= width:
        return text
    terms = [t for t in kb.tokens(question) if len(t) > 2]
    low, best, at = text.lower(), -1, 0
    for i in range(0, len(text) - width + 1, 40):
        s = sum(low[i:i + width].count(t) for t in terms)
        if s > best:
            best, at = s, i
    if at:
        m = re.search(r"[.!?;]\s+", text[max(0, at - 120):at + 40])
        at = max(0, at - 120) + m.end() if m else at
    out = text[at:at + width]
    end = max(out.rfind(x) for x in (". ", "! ", "? ", " ; "))
    return out[:end + 1] if end > width * 0.6 else out


_STEM = re.compile(r"(?:'s|ies|ing|ed|es|s)$")
_PARTS = re.compile(r"(?<=[a-z])(?=[A-Z])|[_\-/.]+")
_COMMON = set("a an and are as at be been but by can could did do does for from had has have how i if in into is it its me my no not of on or our please so tell than that the their then "
              "there these they this to was we were what when where which who why will with would you your about explain any some all more most over during after before between smart lab "
              "project system".split())


def stem(w: str) -> str:
    if len(w) < 5 or any(c.isdigit() for c in w):
        return w[:-1] if len(w) == 4 and w.endswith("s") and not w.endswith("ss") else w
    x = _STEM.sub(lambda m: "y" if m.group() == "ies" else "", w)
    return x if len(x) >= 3 else w


def terms(text: str) -> list:
    return [stem(t) for t in kb.tokens(text) if t not in _COMMON and len(t) > 1]


class Shelf:
    """The passages the portal may use, ready for searching. Made once per index (about 2 s), then a search takes milliseconds."""
    K1, B = 1.2, 0.6

    def __init__(self, idx: dict):
        self.rows = [i for i, d in enumerate(idx["docs"]) if d["kind"] not in NEVER and not SKIP.search(d["source"])]
        self.kinds, self.post, size, named = [], {}, [], {}
        for j, i in enumerate(self.rows):
            d = idx["docs"][i]
            self.kinds.append(friendly.kind(d["source"], d["kind"]))
            c: Counter = Counter()
            for t, n in d["tf"].items():
                if t not in _COMMON and len(t) > 1:
                    c[stem(t)] += n
            src = d["source"]
            if src not in named:
                named[src] = terms(" ".join(_PARTS.sub(" ", x) for x in re.sub(r"\.\w+$", "", src).split("/")[-2:]))
            for t in named[src] + terms(friendly.title(src, d["heading"]) + " " + d["heading"]):
                c[t] += 1
            size.append(sum(c.values()))
            for t, n in c.items():
                self.post.setdefault(t, []).append((j, n))
        self.n, avg = len(self.rows), sum(size) / max(1, len(size))
        self.norm = [self.K1 * (1 - self.B + self.B * s / avg) for s in size]

    def words(self, question: str) -> tuple[dict, dict]:
        """({passage: keyword score}, {passage: share of the question's words it has})"""
        out, have, total = {}, {}, 0.0
        for t in set(terms(question)):
            rows = self.post.get(t)
            w = math.log(1 + (self.n - len(rows) + 0.5) / (len(rows) + 0.5)) if rows else math.log(1 + 2 * self.n)
            total += w
            for j, f in rows or ():
                out[j] = out.get(j, 0.0) + w * f * (self.K1 + 1) / (f + self.norm[j])
                have[j] = have.get(j, 0.0) + w
        return out, {j: v / total for j, v in have.items()}


_SHELF: dict = {"key": None, "shelf": None}
_SHELF_LOCK = threading.Lock()


def shelf(cfg: dict) -> tuple[Shelf, dict]:
    idx = kb.load_index(cfg)
    with _SHELF_LOCK:
        key = (id(idx), idx.get("built"), idx.get("n"))
        if _SHELF["key"] != key:
            _SHELF.update(key=key, shelf=Shelf(idx))
        return _SHELF["shelf"], idx


MIX, SOFT, LOOK = 0.6, 20, 40        # share of the word list, how fast a rank loses weight, how many are looked at


def ranked(cfg: dict, question: str) -> list:
    """[(place in the index, order value, fit 0..1)] best first."""
    sh, idx = shelf(cfg)
    bm, have = sh.words(question)
    sem: dict = {}
    if cfg.get("semantic", True):
        mat = kb.load_embeddings(cfg, idx)
        if mat is not None:
            try:
                v = mat[sh.rows] @ kb.embed(cfg, [question], "search_query: ", timeout=float(cfg.get("query_embed_timeout_s", 4.0)))[0]
                sem = {j: float(x) for j, x in enumerate(v) if x == x}               # a passage without a vector: words only
            except Exception:                                                          # no model server or busy: words only
                sem = {}
    by_word = {j: r for r, j in enumerate(sorted(bm, key=lambda j: -bm[j]))}
    by_mean = {j: r for r, j in enumerate(sorted(sem, key=lambda j: -sem[j])[:400])}
    history, result = bool(ASKS_HISTORY.search(question)), bool(ASKS_RESULT.search(question))
    out = []
    for j in by_word.keys() | by_mean.keys():
        kind = sh.kinds[j]
        w = 1.0 if (kind == "HISTORICAL" and history) or (kind == "TESTED" and result) else WEIGHT.get(kind, 0.6)
        order = (MIX / (SOFT + by_word[j]) if j in by_word else 0.0) + ((1 - MIX) / (SOFT + by_mean[j]) if j in by_mean else 0.0)
        mean = max(0.0, min(1.0, (sem[j] - 0.35) / 0.45)) if j in sem else have.get(j, 0.0)
        out.append((sh.rows[j], order * w, round((0.5 * have.get(j, 0.0) + 0.5 * mean) * w, 3)))
    out.sort(key=lambda x: -x[1])
    return [(i, o, f) for i, o, f in out[:LOOK]]


def passages(cfg: dict, question: str, k: int = 5, width: int = 520) -> list:
    """[{title, kind, date, text, score}] best first; score = 0..1, how well the passage fits the question."""
    rows, seen, docs = [], set(), kb.load_index(cfg)["docs"]
    for i, _, fit in ranked(cfg, question):
        h = docs[i]
        code = h["kind"] in ("source-code", "test-code") and not h["source"].endswith(".md")
        text = friendly.plain(friendly.prose(h["text"]) if code else h["text"])
        sig = re.sub(r"\W+", " ", text.lower())[:300]
        if len(text) < 40 or sig in seen:                    # copies of the same passage in several files count once
            continue
        seen.add(sig)
        rows.append({"title": friendly.title(h["source"], h["heading"]), "kind": friendly.kind(h["source"], h["kind"]), "score": fit,
                     "date": friendly.date(cfg["repo"], h["source"], h["heading"]), "text": window(text, question, width),
                     "head": friendly.plain(h["heading"])[:90], "ref": h["source"]})
        if len(rows) >= k:
            break
    return rows


def answer(cfg: dict, body: dict) -> dict:
    """What the service returns: everything but the path."""
    q = str(body.get("question", "")).strip()[:600]
    k = min(8, max(1, int(body.get("k") or 5)))
    return {"passages": [{x: v for x, v in r.items() if x != "ref"} for r in passages(cfg, q, k)]}


if __name__ == "__main__":
    cfg = kb.load_config()
    for r in passages(cfg, " ".join(sys.argv[1:]) or "how does the relay work"):
        print(f"{r['score']:.2f} {r['title']} ({r['kind'].lower()}, {r['date']}) <- {r['ref']} # {r['head']}\n     {r['text'][:300]}")
