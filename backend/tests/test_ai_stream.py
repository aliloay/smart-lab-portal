"""Streamed assistant answers (2026-11-11): POST /api/ai/ask/stream and /api/ai/student/ask/stream.
The model is faked - these tests are about the protocol, the checks and the fall-backs, not about Ollama.
2026-12-29: the text arrives sentence by sentence, because every sentence is compared with the passages first."""
import json

import pytest

from app.core.config import settings
from app.models import AuditLog
from app.services import ai
from tests.conftest import auth_headers


def events(r):
    assert r.status_code == 200, r.text
    assert r.headers["content-type"].startswith("application/x-ndjson")
    return [json.loads(x) for x in r.text.splitlines() if x.strip()]


FACT = "The zebra poster hangs next to the window. It was put up in October."


@pytest.fixture
def local_model(monkeypatch):
    """A configured local model whose answer the test chooses, and one passage of the documents it may write from."""
    from app.services.assistant import evidence
    said = {"pieces": ["The zebra poster ", "hangs next to ", "the window."], "calls": []}
    monkeypatch.setattr(settings, "OLLAMA_URL", "http://ollama:11434")
    monkeypatch.setattr(settings, "AI_WRITER_MODEL", "qwen3.5:2b")          # off by default
    monkeypatch.setattr(ai, "provider", lambda: "ollama")
    monkeypatch.setattr(ai, "configured", lambda: True)
    monkeypatch.setattr(evidence, "gather", lambda ctx, a, without=None: [evidence.Fact("Poster guide", "documented", "2026-11-30", FACT)])
    evidence._DONE.clear()

    def fake(model, messages, num_predict=None):
        said["calls"].append({"model": model, "messages": messages})
        yield from said["pieces"]
    monkeypatch.setattr(ai, "_ollama_stream", fake)
    return said


Q = {"question": "Which poster shows a zebra?"}


def test_staff_answer_arrives_in_pieces_and_ends_with_the_whole_answer(client, db, staff, lab, local_model):
    local_model["pieces"] = ["The zebra poster ", "hangs next to ", "the window. It was put ", "up in October."]
    ev = events(client.post("/api/ai/ask/stream", json=Q, headers=auth_headers(client, staff.email)))
    assert ev[0] == {"type": "meta", "writing": True, "busy": None} and ev[-1]["type"] == "final"
    assert [e["text"] for e in ev if e["type"] == "token"] == ["The zebra poster hangs next to the window.", " It was put up in October."]      # checked sentences
    assert ev[-1]["answer"] == "The zebra poster hangs next to the window. It was put up in October." and ev[-1]["model"] == settings.AI_WRITER_MODEL
    assert ev[-1]["instant"] is False and ev[-1]["sources"][0]["title"] == "Poster guide" and "Written by the local AI" in ev[-1]["limitations"][0]
    assert db.query(AuditLog).filter_by(action="AI_QUESTION").count() == 1       # audited like /ask


@pytest.mark.parametrize("said", [["The zebra poster hangs in room 900."], ["Based on tools/poster.py the zebra poster hangs next to the window."],
                                  ["NEED", "_TOOLS"], ["I have opened the door for you."], ["UNKNOWN"]])
def test_a_sentence_without_support_is_never_shown(client, staff, lab, local_model, said):
    """A number the passage does not have, a file path, an inner marker, a promised action, "unknown": none reaches the page."""
    local_model["pieces"] = said
    ev = events(client.post("/api/ai/ask/stream", json=Q, headers=auth_headers(client, staff.email)))
    shown = " ".join(e.get("text", "") for e in ev) + ev[-1]["answer"]
    assert not any(x in shown for x in ("900", "tools/", "NEED", "opened", "UNKNOWN"))
    assert ev[-1]["route"] == "CANNOT_CONFIRM" and "couldn't find a reliable answer" in ev[-1]["answer"]


def test_a_model_failure_is_said_plainly_not_a_broken_stream(client, staff, lab, local_model, monkeypatch):
    def down(model, messages, num_predict=None):
        raise ai.AIUnavailable("Ollama is not running.")
        yield ""                                                                 # pragma: no cover
    monkeypatch.setattr(ai, "_ollama_stream", down)
    ev = events(client.post("/api/ai/ask/stream", json=Q, headers=auth_headers(client, staff.email)))
    assert ev[-1]["type"] == "final" and "couldn't find a reliable answer" in ev[-1]["answer"]
    assert any("local language model does not answer" in x for x in ev[-1]["limitations"]) and "Ollama" not in str(ev)


def test_instant_answers_come_as_one_final_event_without_a_model(client, staff, lab, monkeypatch):
    monkeypatch.setattr(ai, "configured", lambda: False)                         # no model at all
    ev = events(client.post("/api/ai/ask/stream", json={"question": "which devices are offline?"},
                            headers=auth_headers(client, staff.email)))
    assert len(ev) == 1 and ev[0]["type"] == "final" and ev[0]["instant"] is True


def test_same_door_as_the_plain_endpoint(client, alice, staff, lab, local_model, monkeypatch):
    assert client.post("/api/ai/ask/stream", json=Q).status_code == 401
    assert client.post("/api/ai/ask/stream", json=Q, headers=auth_headers(client, alice.email)).status_code == 403
    monkeypatch.setattr(settings, "AI_QUESTIONS_PER_HOUR", 1)
    h = auth_headers(client, staff.email)
    assert client.post("/api/ai/ask/stream", json=Q, headers=h).status_code == 200
    assert client.post("/api/ai/ask/stream", json=Q, headers=h).status_code == 429
    assert client.post("/api/ai/ask/stream", json={"question": "which devices are offline?"}, headers=h).status_code == 200   # no model, no limit


def test_student_stream_uses_only_that_students_data(client, db, alice, bob, lab, local_model):
    h = auth_headers(client, alice.email)
    ev = events(client.post("/api/ai/student/ask/stream", json={"question": "Please explain what my next steps are"}, headers=h))
    assert ev[-1]["type"] == "final" and ev[-1]["answer"].startswith("Book a lab first") and not local_model["calls"]     # from Alice's bookings
    ev = events(client.post("/api/ai/student/ask/stream", json=Q, headers=h))
    assert ev[-1]["answer"] == "The zebra poster hangs next to the window."
    prompt = str(local_model["calls"][0]["messages"])
    assert local_model["calls"][0]["model"] == settings.AI_WRITER_MODEL
    assert bob.email not in prompt and (bob.full_name or "?") not in prompt and alice.email not in prompt
    assert db.query(AuditLog).filter_by(action="AI_STUDENT_QUESTION").count() == 1
