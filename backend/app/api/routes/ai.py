"""
AI assistant endpoints.

/ai/*          staff assistant - staff and administrators only.
/ai/student/*  student helper  - any signed-in user, answers only from the
               caller's own bookings and reports plus the public lab list.

Every endpoint answers even when AI is not configured: /status says so, the
priority list is deterministic and needs no AI, and the AI calls return 503
with a readable reason. Each question is recorded in the audit log.
"""
import re
from datetime import date, datetime, timedelta, timezone
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_admin, require_staff
from app.core.config import settings
from app.db.session import get_db
from app.models import AuditLog, User
from app.services import agent, ai
from app.services.assistant import service
from app.services.automation import maintenance_priorities

router = APIRouter(prefix="/ai", tags=["ai assistant"])


@router.get("/status")
def status(_: User = Depends(require_staff)):
    return {**ai.health(), "questions_per_hour": settings.AI_QUESTIONS_PER_HOUR}


@router.get("/diagnostics")
def diagnostics(_: User = Depends(require_admin)):
    """For developers: who has the graphics card, the last changes, and how fast the last answers were written."""
    return ai.diagnostics()


@router.get("/student/status")
def student_status(_: User = Depends(get_current_user)):
    h = ai.health()
    on = settings.AI_STUDENT_ENABLED and h["configured"]
    return {"configured": on, "provider": h["provider"] if on else None,
            "model": h["student_model"] if on else None,
            "reachable": on and h["reachable"],
            "missing_models": [m for m in h["missing_models"]
                               if m == h["student_model"]],
            "questions_per_hour": settings.AI_STUDENT_QUESTIONS_PER_HOUR}


@router.get("/maintenance-priorities")
def priorities(limit: int = Query(20, ge=1, le=100),
               db: Session = Depends(get_db), _: User = Depends(require_staff)):
    """The official ranking. Deterministic - works without AI."""
    return maintenance_priorities(db, limit)


class Turn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=8000)


class AskRequest(BaseModel):
    question: str = Field(min_length=2, max_length=1000)
    history: list[Turn] = Field(default_factory=list, max_length=20)
    source: Literal["lab", "project"] = "lab"          # which source is asked first (the two tabs)


def _limit(db: Session, user: User, action: str = "AI_QUESTION",
           per_hour: Optional[int] = None) -> None:
    since = datetime.now(timezone.utc) - timedelta(hours=1)
    n = db.scalar(select(func.count()).select_from(AuditLog).where(
        AuditLog.actor_user_id == user.id, AuditLog.action == action,
        AuditLog.created_at >= since)) or 0
    if n >= (per_hour if per_hour is not None else settings.AI_QUESTIONS_PER_HOUR):
        raise HTTPException(429, "Question limit reached for this hour.")


def _run(db: Session, user: User, question: str, history=None, kind="ask") -> dict:
    if not ai.configured():
        raise HTTPException(503, "The AI assistant is not configured.")
    _limit(db, user)
    db.add(AuditLog(actor_user_id=user.id, action="AI_QUESTION",
                    entity_type="ai", entity_id=kind,
                    detail={"question": question[:500]}))
    db.commit()
    try:
        return ai.ask(db, question, history)
    except ai.AIUnavailable as exc:
        raise HTTPException(503, str(exc)) from exc


def _ndjson(events):
    import json as _json
    for e in events:
        yield _json.dumps(e, default=str) + "\n"


def _stream(events):
    from fastapi.responses import StreamingResponse
    return StreamingResponse(_ndjson(events), media_type="application/x-ndjson",
                             headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})


# 2026-12-29: one engine answers for every page (services/assistant). The records and the checked answers come first and
# need no language model; the model only writes when both are silent, and only then the hourly limit counts.
def _staff_answer(req: AskRequest, db: Session, user: User) -> service.Answer:
    return service.Answer(db, user, req.question, mode=req.source, history=req.history, limit=lambda: _limit(db, user))


def _student_answer(req: AskRequest, db: Session, user: User) -> service.Answer:
    return service.Answer(db, user, req.question, history=req.history, action="AI_STUDENT_QUESTION", model=settings.AI_STUDENT_ENABLED,
                          limit=lambda: _limit(db, user, "AI_STUDENT_QUESTION", settings.AI_STUDENT_QUESTIONS_PER_HOUR))


@router.post("/ask")
def ask(req: AskRequest, db: Session = Depends(get_db), user: User = Depends(require_staff)):
    """One question, one answer with its sources, its age and what it cannot promise. source = "lab" asks the records
    first, "project" the project's documents; both may use the other one."""
    return _staff_answer(req, db, user).whole()


@router.post("/ask/stream")
def ask_stream(req: AskRequest, db: Session = Depends(get_db), user: User = Depends(require_staff)):
    """POST /ask with the text arriving as it is written (2026-11-11): one JSON object per line - meta, token...,
    final (the same fields /ask returns). Answers from the records come as a single `final`."""
    return _stream(_staff_answer(req, db, user).pieces())


@router.post("/student/ask/stream")
def student_ask_stream(req: AskRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """The student helper, streamed. Other people's data is left out before the search, as in /student/ask."""
    return _stream(_student_answer(req, db, user).pieces())


@router.get("/report")
def management_report(period: Literal["weekly", "monthly"] = "weekly",
                      end_day: Optional[date] = None, db: Session = Depends(get_db),
                      _: User = Depends(require_staff)):
    """Weekly or monthly management report (no AI needed): figures, the
    previous period, equipment use, repeated problems with recommendations."""
    return agent.management_report(db, period, end_day)


@router.get("/insights")
def insights(days: int = Query(30, ge=1, le=365), db: Session = Depends(get_db),
             _: User = Depends(require_staff)):
    now = datetime.now(timezone.utc)
    return {"days": days, "insights": agent.insights(db, now - timedelta(days=days), now)}


@router.post("/summaries/{kind}")
def summary(kind: Literal["issues", "weekly"], db: Session = Depends(get_db),
            user: User = Depends(require_staff)):
    prompt = ai.ISSUES_PROMPT if kind == "issues" else ai.WEEKLY_PROMPT
    return _run(db, user, prompt, kind=f"summary:{kind}")


@router.post("/student/ask")
def student_ask(req: AskRequest, db: Session = Depends(get_db),
                user: User = Depends(get_current_user)):
    return _student_answer(req, db, user).whole()


# ------------------------------------------------------------------ read-only lab tools (MCP front) - 2026-10-27 ---
@router.get("/tools")
def list_tools(user: User = Depends(require_staff)):
    """The read-only lab tools with typed input schemas (what tools/mcp_server/server.py exposes over MCP)."""
    from app.services import tool_gateway
    return {"tools": tool_gateway.schemas(), "read_only": True,
            "note": "Monitoring only. Door, relay and robot-motion actions are not tools and cannot be called here."}


class ToolCallIn(BaseModel):
    arguments: dict = Field(default_factory=dict)
    via: Literal["api", "mcp", "portal"] = "api"


@router.post("/tools/{name}")
def call_tool(name: str, body: ToolCallIn, db: Session = Depends(get_db), user: User = Depends(require_staff)):
    """One validated, audited, time-limited read-only tool call. Refusals and timeouts come back as status, not 500."""
    from app.services import tool_gateway
    r = tool_gateway.call(db, user, name, body.arguments, via=body.via, strict=True)
    if r["status"] == "refused":
        raise HTTPException(422, r["result"])
    return r


# ------------------------------------------------------------------ answer feedback - 2026-10-27 ---
# Optional thumbs up / down on an answer. Stored locally in the audit log (no new table). The review shows the down-rated
# answers per route (instant / model / document lookup) with personal details stripped, to find routing and retrieval
# failures - the evaluation set grows from reviewed examples, nothing trains on them automatically.
_ANON = [(re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"), "<email>"), (re.compile(r"\b\d{5,}\b"), "<id>"),
         (re.compile(r"\bUSER\d+\b", re.I), "<user>")]


def anonymize(text: str) -> str:
    for rx, rep in _ANON:
        text = rx.sub(rep, text)
    return text[:600]


class FeedbackIn(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    answer: str = Field(min_length=1, max_length=8000)
    rating: Literal["up", "down"]
    route: Literal["instant", "model", "routed", "knowledge", "live"] = "model"
    intent: Optional[str] = Field(default=None, max_length=80)
    comment: Optional[str] = Field(default=None, max_length=300)


@router.post("/feedback")
def feedback(body: FeedbackIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    db.add(AuditLog(actor_user_id=user.id, action="AI_FEEDBACK", entity_type="ai_answer", entity_id=body.route,
                    detail={"rating": body.rating, "route": body.route, "intent": body.intent,
                            "question": anonymize(body.question), "answer": anonymize(body.answer)[:400],
                            "comment": anonymize(body.comment) if body.comment else None}))
    db.commit()
    return {"ok": True}


@router.get("/feedback/review")
def feedback_review(days: int = Query(30, ge=1, le=365), db: Session = Depends(get_db),
                    _: User = Depends(require_staff)):
    since = datetime.now(timezone.utc) - timedelta(days=days)
    rows = db.scalars(select(AuditLog).where(AuditLog.action == "AI_FEEDBACK", AuditLog.created_at >= since)
                      .order_by(AuditLog.created_at.desc())).all()
    by: dict[str, dict] = {}
    for a in rows:
        d = a.detail or {}
        r = by.setdefault(d.get("route", "?"), {"up": 0, "down": 0, "examples": []})
        r[d.get("rating", "down")] += 1
        if d.get("rating") == "down" and len(r["examples"]) < 10:
            r["examples"].append({"question": d.get("question"), "intent": d.get("intent"), "comment": d.get("comment"),
                                  "at": a.created_at.isoformat() if a.created_at else None})
    return {"days": days, "routes": by, "note": "Anonymised (emails, ids and user labels removed). Review before adding "
                                                "an example to the evaluation set; nothing is trained automatically."}
