"""
AI assistant, maintenance priorities, trends and CSV export.

No model is called here: the tests check what the portal controls - that tools
only read, access control, limits, and that everything works with AI switched
off. The tool loop itself: test_ai_local.py.
"""
from datetime import datetime, timedelta, timezone

import pytest

from app.core.config import settings
from app.models import (AuditLog, Booking, BookingStatus, Issue, IssueCategory,
                        IssueSeverity, IssueStatus)
from app.services import ai
from tests.conftest import auth_headers


def _issue(db, user, lab, sev, hours_old=1, category=IssueCategory.MALFUNCTION,
           title="x"):
    i = Issue(reporter_id=user.id, lab_id=lab.id, title=title, description="d",
              category=category, severity=sev, status=IssueStatus.OPEN,
              ticket_number=f"ISS-{title}",
              created_at=datetime.now(timezone.utc) - timedelta(hours=hours_old))
    db.add(i)
    db.commit()
    return i


# ------------------------------------------------------------- priorities --
def test_priorities_rank_is_explainable(client, db, staff, alice, lab, now):
    _issue(db, alice, lab, IssueSeverity.LOW, title="low")
    _issue(db, alice, lab, IssueSeverity.HIGH, hours_old=100, title="high-overdue")
    _issue(db, alice, lab, IssueSeverity.MEDIUM, category=IssueCategory.SAFETY,
           title="safety")
    db.add(Booking(user_id=alice.id, lab_id=lab.id, status=BookingStatus.CONFIRMED,
                   start_time=now + timedelta(hours=3),
                   end_time=now + timedelta(hours=4)))
    db.commit()
    r = client.get("/api/ai/maintenance-priorities",
                   headers=auth_headers(client, staff.email)).json()
    order = [p["ticket"] for p in r["priorities"]]
    assert order[0] == "ISS-high-overdue"          # 60 + overdue 40+ + 10 + 5
    assert order[-1] == "ISS-low"
    top = r["priorities"][0]
    assert top["overdue"] and any("overdue" in x for x in top["reasons"])
    assert any("booking" in x for x in top["reasons"])


def test_priorities_work_without_ai(client, staff, monkeypatch):
    monkeypatch.setattr(settings, "OLLAMA_URL", "")   # no AI at all
    h = auth_headers(client, staff.email)
    assert client.get("/api/ai/status", headers=h).json()["configured"] is False
    assert client.get("/api/ai/maintenance-priorities", headers=h).status_code == 200
    r = client.post("/api/ai/ask", headers=h, json={"question": "how busy?"})      # from the records, no model needed
    assert r.status_code == 200 and r.json()["instant"] and "Nothing was recorded in the last 7 days" in r.json()["answer"]
    r = client.post("/api/ai/ask", headers=h, json={"question": "write me a poem about robots"})
    assert r.status_code == 200 and r.json()["route"] == "CANNOT_CONFIRM"
    assert client.post("/api/ai/summaries/weekly", headers=h).status_code == 503   # this one is written by the model


def test_students_cannot_use_ai(client, alice):
    h = auth_headers(client, alice.email)
    assert client.get("/api/ai/status", headers=h).status_code == 403
    assert client.post("/api/ai/ask", headers=h,
                       json={"question": "hi there"}).status_code == 403


# ------------------------------------------------------------------ tools --
def test_only_read_only_tools_exist():
    assert ai.HANDLERS and all(not n.startswith(("set_", "update_", "delete_", "create_", "open_"))
                               for n in ai.HANDLERS)


def test_unknown_tool_and_bad_args_are_errors_not_crashes(db):
    assert ai.run_tool(db, "open_door", {})[1] is True
    assert ai.run_tool(db, "get_trends", {"weeks": "lots"})[1] is False      # "lots" clamped to the default


def test_ask_endpoint_limits_and_audits(client, db, staff, monkeypatch):
    # The endpoint first asks which provider is configured; the answer itself is replaced, no model is called.
    monkeypatch.setattr(settings, "OLLAMA_URL", "http://ollama:11434")
    monkeypatch.setattr(settings, "AI_PROVIDER", "auto")
    monkeypatch.setattr(settings, "AI_QUESTIONS_PER_HOUR", 2)
    monkeypatch.setattr(ai, "_ask_ollama", lambda *a: {"answer": "a", "tools_used": [], "model": "m"})
    h = auth_headers(client, staff.email)
    for _ in range(2):
        assert client.post("/api/ai/summaries/weekly", headers=h).status_code == 200
    assert client.post("/api/ai/summaries/weekly", headers=h).status_code == 429
    assert db.query(AuditLog).filter_by(action="AI_QUESTION").count() == 2
    # 2026-12-29: answers from the records cost no model time, so they do not count and are never refused
    assert client.post("/api/ai/ask", headers=h, json={"question": "how busy?"}).status_code == 200
    assert db.query(AuditLog).filter_by(action="AI_QUESTION").count() == 2


def test_automation_weekly_summary_optional(client, monkeypatch):
    monkeypatch.setattr(settings, "AUTOMATION_API_KEY", "k")
    monkeypatch.setattr(settings, "OLLAMA_URL", "")   # no AI at all
    r = client.get("/api/automation/ai/weekly-summary",
                   headers={"X-Automation-Key": "k"}).json()
    assert r["available"] is False and r["summary"] is None


# --------------------------------------------------------- trends / export --
def test_trends_no_shows_and_late(client, db, staff, alice, lab, now):
    start = now - timedelta(hours=5)
    db.add_all([
        Booking(user_id=alice.id, lab_id=lab.id, status=BookingStatus.CONFIRMED,
                start_time=start, end_time=start + timedelta(hours=1)),          # no-show
        Booking(user_id=alice.id, lab_id=lab.id, status=BookingStatus.CONFIRMED,
                start_time=start, end_time=start + timedelta(hours=1),
                first_entry_at=start + timedelta(minutes=30)),                  # late
        Booking(user_id=alice.id, lab_id=lab.id, status=BookingStatus.CONFIRMED,
                start_time=start, end_time=start + timedelta(hours=1),
                first_entry_at=start + timedelta(minutes=2)),                   # on time
    ])
    db.commit()
    r = client.get("/api/analytics/trends?weeks=2",
                   headers=auth_headers(client, staff.email)).json()
    week = [w for w in r["series"] if w["finished"]][0]
    assert week["no_shows"] == 1 and week["late"] == 1
    assert week["no_show_rate"] == pytest.approx(1 / 3, abs=1e-3)
    assert week["late_rate"] == 0.5
    assert r["by_lab"][0]["lab_code"] == lab.code


def test_csv_export(client, db, staff, alice, lab, now):
    db.add(Booking(user_id=alice.id, lab_id=lab.id, status=BookingStatus.CONFIRMED,
                   start_time=now - timedelta(hours=3),
                   end_time=now - timedelta(hours=2)))
    db.commit()
    h = auth_headers(client, staff.email)
    r = client.get("/api/analytics/export.csv?kind=bookings&days=7", headers=h)
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv")
    lines = r.text.strip().splitlines()
    assert lines[0].startswith("booking_id,lab,")
    assert lines[1].endswith(",yes,")               # finished, no entry: no-show
    assert client.get("/api/analytics/export.csv?kind=weekly",
                      headers=h).status_code == 200
    assert client.get("/api/analytics/export.csv?kind=users",
                      headers=h).status_code == 422
