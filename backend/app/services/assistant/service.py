"""
The one way from a page to the assistant (29 Dec 2026): Lab data, Project knowledge, the student helper, voice and the
phone scan all come through here. The page only says which source it asks first (mode) and what the camera shows (target).

    ask(...)       the finished answer
    stream(...)    the same answer in pieces: token, token, final

Every question is written to the audit log with the rule or the checked answer behind it. The page never sees those
names: it gets the answer, its sources with plain titles, how old the data is and what the answer cannot promise.
"""
from __future__ import annotations

import logging
import re
from typing import Callable, Iterator, Optional

from sqlalchemy.orm import Session

from app.models import AuditLog, User
from app.services.assistant import engine, evidence
from app.services.assistant.base import utcnow
from app.services.assistant.entities import Thing
from app.services.assistant.router import Ctx

log = logging.getLogger("smartlab.assistant")


def _history(rows) -> list:
    out = []
    for h in rows or []:
        h = h if isinstance(h, dict) else h.model_dump()
        if h.get("role") in ("user", "assistant") and isinstance(h.get("content"), str):
            out.append({"role": h["role"], "content": h["content"][:2000]})
    return out[-8:]


def _audit(db: Session, user: User, action: str, entity: str, question: str, r: engine.Result, kind: str = "ai", **more) -> None:
    db.add(AuditLog(actor_user_id=user.id, action=action, entity_type=kind, entity_id=entity[:48],
                    detail={"question": question[:500], "route": r.route, "tab": r.mode, "by": r.trace()[:6], **more}))
    db.commit()


class Answer:
    """One question on its way. `limit` is asked only when the language model has to write (HTTPException 429).
    `scanned` is what the phone shows (a marker's code, "person" or "none"): such answers are logged as SCAN_ASK."""

    def __init__(self, db: Session, user: User, question: str, mode: str = "lab", history=None, target: Optional[Thing] = None,
                 limit: Optional[Callable[[], None]] = None, model: bool = True, action: str = "AI_QUESTION", extra: Optional[dict] = None,
                 scanned: Optional[str] = None):
        self.ctx = Ctx(db, user, utcnow(), mode, _history(history), target)
        self.r = engine.think(self.ctx, question)
        self.extra = extra or {}
        self.todo: list = []
        if self.r.open:
            self.todo = evidence.plan(self.ctx, self.r) if model else [(i, evidence.Writer(a, [])) for i, a, _ in self.r.open]
        self.writes = any(w.ready() for _, w in self.todo)
        if self.writes and limit is not None:
            limit()
        first = (self.r.trace() or ["nothing"])[0]
        if self.writes:
            _audit(db, user, action, "answer", question, self.r)
        elif scanned:
            _audit(db, user, "SCAN_ASK", scanned, question, self.r, kind="scan", intent=self.r.out()["intent"])
        else:
            _audit(db, user, "AI_INSTANT", f"instant:{first}", question, self.r)

    def final(self) -> dict:
        return clean({**self.r.out(), **self.extra})

    def whole(self) -> dict:
        if self.r.open:
            for _ in evidence.write(self.ctx, self.r, self.todo):
                pass
        return self.final()

    def pieces(self) -> Iterator[dict]:
        """No database work happens in here: the answer may still be written when the request's session is closed."""
        if self.r.open:
            from app.services import ai
            yield {"type": "meta", "writing": self.writes, "busy": ai.busy_with() if self.writes else None}
            for text in evidence.write(self.ctx, self.r, self.todo):
                yield {"type": "token", "text": text}
        yield {"type": "final", **self.final()}


def ask(db: Session, user: User, question: str, **kw) -> dict:
    return Answer(db, user, question, **kw).whole()


def stream(db: Session, user: User, question: str, **kw) -> Iterator[dict]:
    return Answer(db, user, question, **kw).pieces()


_TITLE = re.compile(r"[\w./\\-]+\.(?:py|md|tsx?|ino|json|ya?ml)\b")


def clean(out: dict) -> dict:
    """Last look before an answer leaves the server: a source title never is a file name."""
    for s in out.get("sources") or []:
        if _TITLE.search(s["title"]):
            log.error("assistant: a file name as a source title was replaced")
            s["title"] = "Project documents"
    return out

