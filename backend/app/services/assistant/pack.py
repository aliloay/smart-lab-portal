"""The checked answers (docs/faq, built into assistant_data/pack.json): the first choice for every "how" and "why"."""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from functools import lru_cache
from typing import Optional

from app.services.assistant import base
from app.services.assistant.base import Part
from app.services.assistant.entities import DATA, Thing, catalogue
from app.services.assistant.matching import Matcher

SURE = 0.72                                    # the same question in other words
MAYBE = 0.55                                   # probably; only when nothing better answers

_STATE = {"TESTED": "historical", "HISTORICAL": "historical", "PROPOSAL": "unknown"}


@lru_cache(maxsize=1)
def real_words() -> frozenset:
    """The words of the project's documents (tools/knowledge/build_pack.py --words): none of them is a typing mistake."""
    try:
        return frozenset((DATA / "words.txt").read_text(encoding="utf-8").split())
    except OSError:
        return frozenset()


@lru_cache(maxsize=1)
def english() -> frozenset:
    """Correct English words. Only for the spelling: names of people are among them."""
    try:
        return frozenset(w for w in (DATA / "english.txt").read_text(encoding="utf-8").splitlines() if not w.startswith("#"))
    except OSError:
        return frozenset()


@lru_cache(maxsize=2)
def matcher(staff: bool = True) -> Matcher:
    """The checked answers this person may get: filtered before anything is compared, not afterwards."""
    rows = json.loads((DATA / "pack.json").read_text(encoding="utf-8"))["entries"]
    return Matcher([e for e in rows if staff or e.get("role") != "staff"], real_words(), english())


def best(question: str, subjects: Optional[set] = None, staff: bool = True) -> tuple[float, Optional[dict]]:
    rows = matcher(staff).best(question, subjects, 1)
    return (rows[0][0], rows[0][1]) if rows else (0.0, None)


def by_id(id_: str) -> Optional[dict]:
    return next((e for e in matcher(True).entries if e["id"] == id_), None)


def _date(s: Optional[str]) -> Optional[datetime]:
    try:
        return datetime.fromisoformat(s).replace(tzinfo=timezone.utc) if s else None
    except ValueError:
        return None


_STEP = re.compile(r"\s*(?:^|[:,;.]?\s)(\d)\. ")


def steps(text: str) -> tuple[str, list]:
    """'Do this: 1. first, 2. second. Then ...' -> the sentence, and the numbered steps as a list."""
    marks = [m for m in _STEP.finditer(text)]
    if len(marks) < 2 or [int(m.group(1)) for m in marks] != list(range(1, len(marks) + 1)):
        return text, []
    lead = (text[:marks[0].start()].rstrip(" :,;.") or "Do this step by step") + ":"
    rows = [text[m.end():(marks[k + 1].start() if k + 1 < len(marks) else len(text))].strip(" ,;") for k, m in enumerate(marks)]
    last, _, rest = rows[-1].partition(". ")
    rows = [f"{k + 1}. {base.cap(r.rstrip('.'))}" for k, r in enumerate([*rows[:-1], last])]
    return lead, rows + ([rest] if rest else [])


_YES_NO = re.compile(r"^(?:Yes|No)[.,:] ")
_AMOUNT = re.compile(r"\d|\b(?:one|two|three|four|five|six|seven|eight|nine|ten|both|none|no|every|once|twice|always|never|second|minute|hour|day|week|month|year|until|as long as|only when|at once)s?\b", re.I)


def fits(kind: str, e: dict, score: float) -> bool:
    """Can this answer be an answer to that kind of question? "Yes. The restore was tested" does not say how to restore,
    and a list of fields does not say how long they are kept. A nearly identical question is always accepted."""
    if score >= 0.85:
        return True
    if kind in ("how", "where", "who", "why", "howlong", "howmany", "howoften", "when") and _YES_NO.match(e["a"]):
        return False
    return not (kind in ("howlong", "howmany", "howoften", "howfast") and not _AMOUNT.search(e["a"]))


def part(e: dict, score: float = 1.0, more: bool = False, kind: str = "yesno") -> Part:
    text = e["a"]
    if kind not in ("yesno", "none", "happens") and _YES_NO.match(text):          # "What is the ppm value?" - "No. The sensor only ..."
        text = base.cap(_YES_NO.sub("", text))
    lead, rows = steps(text)
    return Part(lead, (e.get("intent") or ["unknown_or_ambiguous"])[0], domain="project",
                details=rows + (list(e.get("more") or []) if more else []),
                sources=[{"title": e["title"], "kind": e["kind"].lower(), "date": e.get("date")}],
                state=_STATE.get(e["kind"], "current"), as_of=_date(e.get("date")),
                confidence=base.HIGH if score >= SURE else base.MEDIUM, tag=f"pack:{e['id']}:{score:.2f}",
                subject=next((s for s in e.get("about") or [] if s in catalogue()), None))


def describe(t: Thing, what: str = "all") -> Optional[Part]:
    """What a thing is, does, how it works, how to use it - from the device list. what: all | what | how | use"""
    i = t.info
    if not i.get("what"):
        return None
    n = t.the
    text = {"all": f"{n} {t.be('is', 'are')} {i['what']}. {i.get('does') or ''}",
            "what": f"{n} {t.be('is', 'are')} {i['what']}. {i.get('does') or ''}",
            "how": " ".join(x for x in (i.get("does"), i.get("how")) if x),
            "use": i.get("use") or i.get("does") or ""}[what].strip()
    if not text:
        return None
    if what == "how" and text.startswith(("It ", "They ")):
        text = n + text[2:] if text.startswith("It ") else n + text[4:]
    det = [i["safety"]] if i.get("safety") and what in ("use", "all") else []
    return Part(text, "system_architecture" if t.type != "robot" else "robot_monitoring", domain="project", details=det,
                sources=[{"title": "Smart Lab device guide", "kind": "documented", "date": i.get("date")}], as_of=_date(i.get("date")),
                subject=t.id, tag=f"describe:{t.id}")
