"""Project knowledge: staff/admin only. Since 2026-12-29 the shared answer engine answers here: checked answers and the
lab's records work without the search service, and a missing service is said in one plain sentence."""
import json

from app.core.config import settings
from app.services import ai
from tests.conftest import auth_headers


def test_students_cannot_use_project_knowledge(client, alice):
    h = auth_headers(client, alice.email)
    assert client.get("/api/knowledge/status", headers=h).status_code == 403
    assert client.post("/api/knowledge/ask", headers=h, json={"question": "what is the door"}).status_code == 403


def _last(r):
    assert r.status_code == 200, r.text
    return json.loads(r.text.strip().splitlines()[-1])


def test_missing_key_still_gives_the_checked_answers(client, staff, monkeypatch):
    monkeypatch.setattr(settings, "KB_SERVICE_KEY", "")
    h = auth_headers(client, staff.email)
    r = client.get("/api/knowledge/status", headers=h)
    assert r.status_code == 503 and "not set up" in r.json()["detail"]
    out = _last(client.post("/api/knowledge/ask", headers=h, json={"question": "How does two-factor door authentication work?", "route": "lookup"}))
    assert out["type"] == "done" and out["status"] == "completed" and "fingerprint" in out["answer"]


def test_service_down_is_reported_not_crashed(client, staff, monkeypatch):
    monkeypatch.setattr(settings, "KB_SERVICE_KEY", "x")
    monkeypatch.setattr(settings, "KB_SERVICE_URL", "http://127.0.0.1:9")
    monkeypatch.setattr(ai, "provider", lambda: "ollama")
    h = auth_headers(client, staff.email)
    assert client.get("/api/knowledge/status", headers=h).json()["ok"] is False
    out = _last(client.post("/api/knowledge/ask", headers=h, json={"question": "Which colour does the zebra poster have?"}))
    assert out["type"] == "done" and "couldn't find a reliable answer" in out["answer"] and out["sources"] == []
    assert "127.0.0.1" not in json.dumps(out)


def test_no_search_steps_and_no_file_names(client, staff):
    """Owner, 29 Dec 2026: the answer and simple source names; what was searched stays inside."""
    r = client.post("/api/knowledge/ask", headers=auth_headers(client, staff.email), json={"question": "How do we calibrate the consumables bin?"})
    kinds = [json.loads(x)["type"] for x in r.text.strip().splitlines()]
    assert set(kinds) <= {"meta", "token", "done"}
    out = _last(r)
    assert out["sources"] and all(set(s) == {"title", "kind", "date"} for s in out["sources"])
    assert not any(x in r.text for x in ("docs/", "tools/", "backend/", ".md", ".py", ".ino", ".tsx"))


def test_bad_route_rejected(client, staff, monkeypatch):
    monkeypatch.setattr(settings, "KB_SERVICE_KEY", "x")
    r = client.post("/api/knowledge/ask", headers=auth_headers(client, staff.email),
                    json={"question": "door", "route": "shell"})
    assert r.status_code == 422
