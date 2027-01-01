"""
The same question in very different words (29 Dec 2026).

When the word rules find nothing, a small local embedding model (Ollama, always on the processor) compares the question
with the wordings of the checked answers and with example questions for every kind of live answer (examples.json):
"anybody around?" is near "Who is inside the lab now?". The rule for that question then answers from the records as
always; the model only says which question it is. Words and meaning are counted together, and a weak match is no match.

The vectors of the wordings are made once in the background and kept in a file; until they are ready, and whenever
Ollama does not answer within a moment, these functions simply find nothing.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import tempfile
import threading
import time
from functools import lru_cache
from typing import Optional

import httpx
import numpy as np

from app.core.config import settings
from app.services.assistant import entities, pack
from app.services.assistant.base import Part
from app.services.assistant.entities import DATA
from app.services.assistant.matching import Matcher, literal, words

log = logging.getLogger("smartlab.assistant")

WORDS = 0.45                                   # share of the word score, the rest is the meaning
SURE = 0.70                                    # limits set on the practice questions and 40 off-topic ones (highest off-topic score: 0.68)
AGREE = 0.60
CLOSE = 0.75                                   # a checked answer found by its words alone needs this much, otherwise the assistant asks back
                                               # (set on 935 practice questions, 30 Dec 2026: about 10 right answers become a question back)
CLEAR, NEAR, AHEAD = 0.90, 0.84, 0.05                      # the meaning alone is enough when it is this close and this far ahead of the next answer
APART, DOUBT = (0.06, 0.01), 0.80              # words found one answer, the meaning is this much closer to another: ask back. The small one: the words
                                               # alone are not that sure (score below DOUBT)
LIVE_NEAR, LIVE_AHEAD = 0.76, 0.04               # a question about the present: the records answer, so the closest kind may be a little further away
LIVELY, FRESHER = 0.82, 0.04                   # words found an explanation, but the question is this close to one about the present, and closer than to the explanation
OFFER = 0.72                                   # no answer is sure: questions this close in meaning are offered
# no answer is sure, but words and meaning both put the same question first: it is answered, and the answer says which question was understood.
# (at least this close, and when it has a word that no text knows; this far ahead of the next one, and when the two ask differently, how / where)
# for an explanation and for a question about the present. Chosen on 2,768 questions that are not in the texts (30 Dec 2026): 154 were answered this
# way, 129 of them right, and for 11 more the right question stood below the answer
GUESS = {False: (0.74, 0.80, 0.02, 0.06), True: (0.80, 0.84, 0.01, 0.03)}
# football, weather, cooking: at least this close to an example of that kind and at most this much further away than the closest question about the
# lab. FOREIGN: nothing of the lab is closer than this, and most of its words are unknown here
ELSE_NEAR, ELSE_BEHIND, FOREIGN = 0.60, 0.02, 0.60
_PREFIX = {"nomic-embed-text": "search_query: ", "embeddinggemma": "task: sentence similarity | query: "}


@lru_cache(maxsize=1)
def examples() -> list:
    """Example questions of the live answers, in the form of the checked answers: id "live:inside"."""
    rows = json.loads((DATA / "examples.json").read_text(encoding="utf-8"))["live"]
    fill = lambda s: s.format(thing="the device", person="the person", item="parts")  # noqa: E731
    return [{"id": "live:" + r["id"], "q": fill(r["ask"]), "also": [fill(x) for x in r["like"]], "ask": r["ask"], "about": [], "live": True} for r in rows]


@lru_cache(maxsize=1)
def _others() -> list:
    """Example questions about something else than the lab: weather, football, cooking, famous people."""
    return json.loads((DATA / "examples.json").read_text(encoding="utf-8")).get("elsewhere", [])


@lru_cache(maxsize=2)
def _matcher(staff: bool) -> Matcher:
    return Matcher([*pack.matcher(staff).entries, *examples()], pack.real_words(), pack.english())


@lru_cache(maxsize=1)
def _live_wordings() -> dict:
    out: dict = {}
    for e in examples():
        for w in [e["q"], *e["also"]]:
            out.setdefault(literal(w), e)
    return out


def example(a) -> Optional[dict]:
    """The question about the present that has exactly this wording, its device, person or item aside. Needs no model."""
    from app.services.assistant import router
    masked = _mask(a)
    for t in a.things:
        masked = re.sub(r"(?i)(?:the |an? |our |my )?" + re.escape(t.name), "the device", masked)
    known = _live_wordings()
    for text in (a.text, masked, router._ITEM.sub("parts", masked)):
        if (e := known.get(literal(text))) is not None:
            return e
    return None


def from_example(ctx, a) -> Optional[Part]:
    e = example(a)
    ask = asked(a, e) if e is not None else None
    return _from_records(ctx, ask, e, 1.0) if ask else None


# ------------------------------------------------------------------------------------------------- vectors ---
class _Store:
    def __init__(self):
        self.lock, self.vectors, self.started, self.failed_at, self.tables = threading.Lock(), None, False, 0.0, {}


_store = _Store()


def _embed(texts: list, timeout: float) -> np.ndarray:
    name = settings.AI_EMBED_MODEL
    prefix = next((p for k, p in _PREFIX.items() if name.startswith(k)), "")
    r = httpx.post(settings.OLLAMA_URL.rstrip("/") + "/api/embed", timeout=httpx.Timeout(timeout, connect=1.0),
                   json={"model": name, "input": [prefix + t[:400] for t in texts], "keep_alive": os.environ.get("OLLAMA_KEEP_ALIVE", "30m"),
                         "options": {"num_gpu": 0, "num_thread": 2}})
    r.raise_for_status()
    v = np.asarray(r.json()["embeddings"], dtype=np.float32)
    return v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-9)


def _wordings() -> list:
    return [w for e in [*pack.matcher(True).entries, *examples()] for w in [e["q"], *e.get("also", [])]] + _others()


def _key(text: str) -> str:
    return hashlib.sha1(text.encode()).hexdigest()[:20]


def _file() -> str:
    return os.path.join(tempfile.gettempdir(), f"assistant_vectors_{re.sub(r'[^0-9A-Za-z]+', '_', settings.AI_EMBED_MODEL)}.npz")


def _load() -> dict:
    """The vectors that came with the program (made before the installation), and those this computer made since."""
    out: dict = {}
    for path in (DATA / os.path.basename(_file()), _file()):
        try:
            with np.load(path, allow_pickle=False) as z:
                out.update(zip(z["keys"].tolist(), z["vectors"]))
        except Exception:  # noqa: BLE001 - none yet, or a broken file: made again
            pass
    return out


def _save(done: dict) -> None:
    tmp = f"{_file()}.{os.getpid()}.tmp"
    with open(tmp, "wb") as f:
        np.savez(f, keys=np.array(list(done), dtype="U20"), vectors=np.stack(list(done.values())).astype(np.float32))
    os.replace(tmp, _file())


def _build() -> None:
    """Every wording once: about a minute on the processor, in small steps so that nobody has to wait for it. What is
    ready is kept, so a changed answer costs one step and a busy or restarted Ollama costs nothing."""
    texts, t0, new = list(dict.fromkeys(_wordings())), time.perf_counter(), 0
    try:
        done = _load()
        missing = [t for t in texts if _key(t) not in done]
        for i in range(0, len(missing), 8):
            part = missing[i:i + 8]
            for wait in (2, 5, 15, 30, None):
                try:
                    done.update(zip(map(_key, part), _embed(part, 60)))
                    break
                except httpx.HTTPError:
                    if wait is None:
                        raise
                    time.sleep(wait)
            new += len(part)
            if new % 160 == 0:
                _save(done)
        if new:
            _save({_key(t): done[_key(t)] for t in texts})
            log.info("assistant: %d wordings prepared in %.0f s", new, time.perf_counter() - t0)
        else:
            _embed(["ready"], 60)                                              # loads the model, so that the first question need not
        _asked["ok"] = time.monotonic()
        with _store.lock:
            _store.vectors, _store.tables = {t: done[_key(t)] for t in texts}, {}
    except Exception as exc:  # noqa: BLE001 - optional help; the rules work without it
        log.warning("assistant: comparing by meaning is off (%s)", type(exc).__name__)
        if new:
            _save(done)
        with _store.lock:
            _store.started, _store.failed_at = False, time.monotonic()


def prepare(wait: bool = False) -> None:
    """Start building the vectors (once). Called at the start of the portal and by the first question that needs them."""
    if not settings.OLLAMA_URL or not settings.AI_EMBED_MODEL:
        return
    with _store.lock:
        if _store.vectors is not None or _store.started or (_store.failed_at and time.monotonic() - _store.failed_at < 60):
            return
        _store.started = True
    t = threading.Thread(target=_build, name="assistant-meaning", daemon=True)
    t.start()
    if wait:
        t.join()


# ------------------------------------------------------------------------------------------------ matching ---
def _mask(a) -> str:
    """The question with its own names replaced, as in the examples: "status of the ur5e" -> "status of the device"."""
    text = a.text
    if a.who:
        text = re.sub(re.escape(a.who[0].label) + r"(?:['’]s)?", "the person", text, flags=re.I)
    elif a.assets:
        text = re.sub(r"(?i)(?:the |an? |our )?" + re.escape(entities.of_asset(a.assets[0]).name), "the device", text)
    return text


WAIT_S, COLD_S, PAUSE_S = 2.0, 8.0, 15.0       # a question waits this long; after a long rest the model has to load first
_asked = {"ok": 0.0, "failed": 0.0}


@lru_cache(maxsize=512)
def _one(text: str) -> np.ndarray:
    rested = not _asked["ok"] or time.monotonic() - _asked["ok"] > 1200
    v = _embed([text], COLD_S if rested else WAIT_S)[0]
    _asked["ok"] = time.monotonic()
    return v


def _vector(text: str):
    """None while Ollama is busy or stopped. Then nobody waits for it a second time: the next try is PAUSE_S later."""
    if _asked["failed"] and time.monotonic() - _asked["failed"] < PAUSE_S:
        return None
    try:
        v = _one(text)
        _asked["failed"] = 0.0
        return v
    except Exception as exc:  # noqa: BLE001 - optional help
        _asked["failed"] = time.monotonic()
        log.info("assistant: no comparison by meaning (%s)", type(exc).__name__)
        return None


_ANY_DEVICE = {"maintenance"}


def _table(staff: bool) -> tuple:
    """(all vectors as one matrix, where the wordings of each answer start, which answers have vectors), made once."""
    vs = _store.vectors
    if staff not in _store.tables:
        rows, starts, has = [], [], []
        for k, e in enumerate(_matcher(staff).entries):
            mine = [vs[w] for w in [e["q"], *e.get("also", [])] if w in vs] if e["q"] in vs else []
            if mine:
                starts.append(len(rows))
                has.append(k)
                rows += mine
        _store.tables[staff] = (np.stack(rows), np.array(starts), np.array(has)) if rows else (None, None, None)
    return _store.tables[staff]


def _closeness(v: np.ndarray, staff: bool) -> np.ndarray:
    """For every answer: how close is its closest wording to this question?"""
    out = np.zeros(len(_matcher(staff).entries), dtype=np.float32)
    all_, starts, has = _table(staff)
    if all_ is not None:
        out[has] = np.maximum.reduceat(all_ @ v, starts)
    return out


def near(a, staff: bool = True) -> list:
    """[(score 0..1, entry)] best first: checked answers and live examples together, words and meaning."""
    return [(s, e) for s, _, e in _both(a, staff)[:5]]


def by_meaning(a, staff: bool = True) -> list:
    """[(closeness 0..1, entry)] best first, by the meaning alone."""
    return [(m, e) for _, m, e in sorted(_both(a, staff), key=lambda x: -x[1])[:6]]


def _both(a, staff: bool) -> list:
    """[(score, closeness in meaning, entry)], best score first."""
    if _store.vectors is None:
        prepare()
        return []
    key = (staff, a.text, tuple(t.id for t in a.things), a.who[0].label if a.who else None, bool(a.assets))
    if a.compared is None or a.compared[0] != key:            # asked several times on the way to one answer
        rows = _compare(a, staff)
        if not rows:
            return rows                                       # Ollama is busy: the next try may work
        a.compared = (key, rows)
    return a.compared[1]


def _compare(a, staff: bool) -> list:
    m = _matcher(staff)
    about = {s for t in a.things for s in t.about} or None
    word = {e["id"]: s for s, e, _ in m.best(a.text, about, 60)}
    from app.services.assistant import router
    usual = router.canon(a)
    for s, e, _ in m.best(usual, about, 60) if usual else ():
        word[e["id"]] = max(s, word.get(e["id"], 0.0))
    text = _mask(a)
    if text != a.text or a.things:
        masked = text
        for t in a.things:
            masked = re.sub(r"(?i)(?:the |an? |our |my )?" + re.escape(t.name), "the device", masked)
        for s, e, _ in m.best(masked, None, 60):
            if e.get("live") or _ANY_DEVICE & set(e.get("about") or ()):      # reporting a fault is the same for every device
                word[e["id"]] = max(s, word.get(e["id"], 0.0))
    else:
        masked = text
    v, vm = _vector(a.text), _vector(masked) if masked != a.text else None
    vu = _vector(usual) if usual and v is not None else None
    if v is None:
        return []
    own = _closeness(v, staff)
    other = _closeness(vm, staff) if vm is not None else None
    more = _closeness(vu, staff) if vu is not None else None
    rows = []
    for k, e in enumerate(m.entries):
        live = bool(e.get("live"))
        sem = own[k] if other is None else other[k] if live else max(own[k], other[k]) if _ANY_DEVICE & set(e.get("about") or ()) else own[k]
        if more is not None and not live:
            sem = max(sem, more[k])
        rows.append((WORDS * word.get(e["id"], 0.0) + (1 - WORDS) * float(sem), float(sem), e))
    rows.sort(key=lambda x: -x[0])
    return rows


def closest(a, entry: dict) -> str:
    """The wording of this answer that comes closest to the question."""
    v, vs = _vector(a.text), _store.vectors or {}
    return entry["q"] if v is None else max((w for w in [entry["q"], *entry.get("also", [])] if w in vs), key=lambda w: float(vs[w] @ v), default=entry["q"])


def agrees(a, entry: dict, staff: bool = True) -> bool:
    """Do the words and the meaning point to the same checked answer?"""
    if _matcher(staff).strange(a.text):
        return False
    rows = near(a, staff)
    return bool(rows) and rows[0][1]["id"] == entry["id"] and rows[0][0] >= AGREE


# "where is the firmware of the door controller" is not about the place of the controller
_ABOUT_IT = re.compile(r"\b(?:firmware|codes?|source|files?|documents?|documentation|manual|guide|wiring|schematic|drawing|diagram|datasheet|price|costs?|password|key|rules?)\b")


def answer(ctx, a) -> Optional[Part]:
    """The checked answer or the live answer that means the same, when it is close enough."""
    from app.services.assistant import router
    rows = near(a, ctx.staff)
    if router._NOT_NOW.search(a.n):
        rows = [(s, e) for s, e in rows if not e.get("live")]
    top = [(m, e) for m, e in by_meaning(a, ctx.staff) if not (e.get("live") and router._NOT_NOW.search(a.n))]
    if len(top) > 1 and top[0][0] >= NEAR and top[0][0] - top[1][0] >= AHEAD and not top[0][1].get("live") \
            and rows and rows[0][0] < SURE and not _matcher(ctx.staff).strange(a.text) and pack.fits(a.kind, top[0][1], 0.0):
        return pack.part(top[0][1], SURE, kind=a.kind)        # other words, clearly the same meaning
    if len(top) > 1 and top[0][1].get("live") and top[0][0] >= LIVE_NEAR and top[0][0] - top[1][0] >= LIVE_AHEAD and rows and (rows[0][0] < SURE or rows[0][1]["id"] == top[0][1]["id"]) \
            and (a.kind not in ("how", "why", "howlong", "howoften") or router.read(ctx, top[0][1]["ask"]).kind == a.kind) \
            and ("{person}" in top[0][1]["ask"] or not _names_somebody(a, ctx.staff)) and (top[0][0] >= NEAR or not _matcher(ctx.staff).strange(a.text)) and not _other_subject(a, top[0][1]):
        ask = asked(a, top[0][1])                             # "which hardware has failed to report lately" -> "Which devices are offline?"
        if ask and (p := _from_records(ctx, ask, top[0][1], top[0][0])) is not None:
            return p
    for s, e in rows[:3]:
        if s < SURE or (s < SURE + 0.08 and _matcher(ctx.staff).strange(a.text)):
            return None
        if not e.get("live"):
            return pack.part(e, s, kind=a.kind) if pack.fits(a.kind, e, s) else None
        if s < 0.85 and (_matcher(ctx.staff).covers(a.text, e) < 0.5 or a.kind in ("how", "why", "howlong", "howoften")):
            return None                                       # "Do the computers have internet?" is not "Which PCs are free?"
        ask = asked(a, e)
        if ask is None:
            continue                                          # no device or person named: it is not that question, perhaps the next one
        return _from_records(ctx, ask, e, s) if ask else None
    return None


@lru_cache(maxsize=1)
def _live_words() -> frozenset:
    return frozenset().union(*(words(w) for e in examples() for w in [e["q"], *e["also"]]))


_ITEMS = {"live:stock", "live:low", "live:taken", "live:borrowed", "live:reusables"}
_COMPUTES = re.compile(r"\b(?:gpu|cpu|graphics?|vram|video|processor|card|chip|cuda|nvidia|comput\w+|language|model|ai|assistant|chatbot|you)\b")


def _other_subject(a, e: dict) -> bool:
    """"How many batteries are left?" means the same as "How many parts are left?", but the number of resistors is no answer to it:
    a question about items must not have a word that no question about the present knows, one about the graphics card has to name it."""
    from app.services.assistant import router
    return e["id"] in _ITEMS and bool(router.rest(a, "") - _live_words()) or e["id"].startswith("live:gpu") and not _COMPUTES.search(a.n)


def _names_somebody(a, staff: bool) -> bool:
    """"Which items did Lena Schulz borrow?": the list for everybody is no answer to a question about one person, known or not."""
    if a.who:
        return True
    m = _matcher(staff)
    for w in re.findall(r"[^\W\d_]+", a.text)[1:]:
        if len(w) > 2 and w[0].isupper() and w[1:].islower() and (ws := words(w)):
            x = m._spell(next(iter(ws)))
            if x not in m.idf and x not in m.real and not m.near.get(x):
                return True
    return False


def asked(a, e: dict) -> Optional[str]:
    """The live question of an example, about the device, person or item of this question. None: nothing of that kind is named; "": not about its state."""
    from app.services.assistant import router
    ask = e["ask"]
    if "{thing}" in ask:
        if not a.thing and not a.assets:
            return None
        return "" if _ABOUT_IT.search(a.n) else ask.format(thing=router._name(a.thing or entities.of_asset(a.assets[0])))
    if "{person}" in ask:
        return ask.format(person=a.who[0].label) if a.who else None
    if "{item}" in ask:
        m = router._ITEM.search(a.n)
        return ask.format(item=m.group(1) if m else "parts")
    return ask


_ONE_FACT = ("who", "when", "where", "howlong", "howmany", "howoften")


def guess(ctx, a) -> Optional[tuple]:
    """(closeness, entry) of the question that is most probably meant, or None. The caller has to say which one it is."""
    from app.services.assistant import router
    top, rows = by_meaning(a, ctx.staff), near(a, ctx.staff)
    if len(top) < 2 or not rows or rows[0][1]["id"] != top[0][1]["id"]:
        return None
    m, e = top[0]
    live = bool(e.get("live"))
    same = a.kind in ("none", router.read(ctx, e["ask"] if live else e["q"]).kind)
    close, closer, ahead, further = GUESS[live]
    if m - top[1][0] < (ahead if same else further) or m < (closer if _matcher(ctx.staff).strange(a.text) else close):
        return None
    if live and (router._NOT_NOW.search(a.n) or a.kind in ("how", "why", "howlong", "howoften") and not same or _other_subject(a, e)):
        return None
    if not live and not same and a.kind in _ONE_FACT:         # "Who is the examiner?" wants a name, whatever "How is the system built?" says
        return None
    if a.who or _names_somebody(a, ctx.staff):
        return (m, e) if "{person}" in e.get("ask", "") else None       # "Does Omar know the scale?" is about Omar
    return m, e


def elsewhere(a, staff: bool = True) -> bool:
    """Is this no question about the lab at all? "Who won the match?" comes closer to "when does the football match start" than to any question
    about the lab. Nothing that names a device, a room, an item or a person of the lab."""
    if a.things or a.assets or a.who or a.lab or a.labs or not (top := by_meaning(a, staff)) or (v := _vector(a.text)) is None:
        return False
    if "others" not in _store.tables:
        rows = [_store.vectors[w] for w in _others() if w in (_store.vectors or {})]
        _store.tables["others"] = np.stack(rows) if rows else None
    others, lab = _store.tables["others"], top[0][0]
    if others is not None and (s := float((others @ v).max())) >= ELSE_NEAR and s >= lab - ELSE_BEHIND:
        return True
    m = _matcher(staff)
    ws = [w for w in words(a.text) if w not in m.filler]
    return lab < FOREIGN and bool(ws) and not any(c.isdigit() for w in ws for c in w) and sum(1 for w in ws if w in m.idf or m.near.get(w)) <= len(ws) / 2


def _from_records(ctx, ask: str, e: dict, s: float) -> Optional[Part]:
    from app.services.assistant import router
    p = router.live(ctx, router.read(ctx, ask))
    if p is not None:
        p.tag = f"meaning:{e['id'][5:]}:{s:.2f}"
    return p


def present(ctx, a, entry: dict) -> Optional[Part]:
    """The words found an explanation (entry), but the question is about the present: "is the UR5e sending data" is not
    "How does the digital twin get its data?". The records answer then."""
    from app.services.assistant import router
    if a.kind in ("how", "why", "howlong", "howoften") or router._NOT_NOW.search(a.n):
        return None
    top = by_meaning(a, ctx.staff)
    ahead = 0.0 if a.now_word else FRESHER                    # "Which nodes are disconnected at the moment?" says itself that it is about the present
    if not top or not top[0][1].get("live") or top[0][0] < LIVELY or top[0][0] - next((m for _, m, x in _both(a, ctx.staff) if x["id"] == entry["id"]), 0.0) < ahead:
        return None
    ask = asked(a, top[0][1])
    return _from_records(ctx, ask, top[0][1], top[0][0]) if ask else None
