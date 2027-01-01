"""
Project knowledge (admins and lab staff only). Since 29 Dec 2026 the answers come from the same engine as "Lab data"
(services/assistant): checked answers first, then passages of the project's documents, and the records of the lab when the
question is about now. The knowledge service on this laptop (tools/knowledge/serve.py, 127.0.0.1:5199, reached from the
container as host.docker.internal) searches the documents. It is read-only: it never touches the database, devices or
n8n. If it is not running, the checked answers and the records still answer.
"""
from __future__ import annotations

import httpx
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import require_staff
from app.api.routes.ai import Turn, _limit, _stream
from app.core.config import settings
from app.db.session import get_db
from app.models import User
from app.services.assistant import service

router = APIRouter(prefix="/knowledge", tags=["project knowledge (staff)"])


def _headers() -> dict:
    if not settings.KB_SERVICE_KEY:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE,
                            "Project knowledge is not set up (KB_SERVICE_KEY missing in .env).")
    return {"X-KB-Key": settings.KB_SERVICE_KEY}


@router.get("/status")
def knowledge_status(_: User = Depends(require_staff)):
    try:
        r = httpx.get(settings.KB_SERVICE_URL.rstrip("/") + "/status", headers=_headers(), timeout=5)
    except httpx.HTTPError:
        return {"ok": False, "error": "The knowledge service is not running on this laptop (launch.bat starts it)."}
    if r.status_code != 200:
        return {"ok": False, "error": f"Knowledge service answered {r.status_code}."}
    return r.json()


class Ask(BaseModel):
    question: str = Field(min_length=2, max_length=600)
    history: list[Turn] = Field(default_factory=list, max_length=20)
    route: str | None = Field(default=None, pattern="^(lookup|answer|investigate)$")    # older callers send it; the engine decides itself


@router.post("/ask")
def knowledge_ask(req: Ask, db: Session = Depends(get_db), user: User = Depends(require_staff)):
    """One JSON object per line: token... while the local model writes, then done with the whole answer, its sources
    (plain titles), their age and what the answer cannot promise. No search steps and no file names."""
    events = service.stream(db, user, req.question, mode="project", history=req.history, limit=lambda: _limit(db, user))
    return _stream({**e, "type": "done", "status": "completed"} if e["type"] == "final" else e for e in events)
