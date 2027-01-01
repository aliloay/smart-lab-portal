"""
Owner, 29 Dec 2026: "in lab data the answer should be simpler and straighter to the point". The questions below are the
ones that got document passages or long lists that evening. An answer starts with the answer, names no file and no
table, and has no bold marks. About a person without a door entry it says what the records show and that the place cannot
be confirmed (the owner's written wording): the door records no exits, so "is not in the labs" would be a guess.
"""
import re
from datetime import datetime, timedelta, timezone

import pytest

from app.models import (AccessSession, Alert, AlertSeverity, AuthMethod, Device, DeviceType, InventoryBin, Lab)
from app.services import agent, agent_simple
from tests.conftest import auth_headers


def now():
    return datetime.now(timezone.utc)
FILES = re.compile(r"\.(md|py|json|tsx?|ino|bat)\b|docs/|tools/|backend/|firmware/|table `", re.I)


@pytest.fixture()
def robotics(db):
    lab = Lab(code="LAB_RB", name="Robotics Lab", location="Building S, Floor 2, Room 224")
    db.add(lab)
    db.commit()
    db.add_all([
        Device(device_uid="UR5E_01", name="UR5e (physical)", device_type=DeviceType.ROBOT, lab_id=lab.id,
               last_seen_at=now() - timedelta(days=30), is_online=False, ip_address="192.168.1.102"),
        Device(device_uid="FANUC_01", name="FANUC (physical)", device_type=DeviceType.ROBOT, lab_id=lab.id,
               last_seen_at=now() - timedelta(days=31), is_online=False, ip_address="192.168.1.100"),
    ])
    db.commit()
    return lab


def _ask(client, who, q, history=None):
    r = client.post("/api/ai/ask", headers=auth_headers(client, who.email), json={"question": q, "history": history or []})
    assert r.status_code == 200, r.text
    out = r.json()
    said = " ".join([out["answer"], *out["details"], *out["limitations"], *[s["title"] for s in out["sources"]]])
    assert not FILES.search(said) and "**" not in said, said
    return out


# ------------------------------------------------------------- where is ... ---
@pytest.mark.parametrize("q", ["where is the ur5e", "Where's the UR5e robot?", "where can I find the ur5e now?"])
def test_where_is_the_robot_gives_its_place_in_the_room(client, staff, robotics, q):
    out = _ask(client, staff, q)
    a = out["answer"]
    assert out["tools_used"] == ["instant:equipment_physical_location"]
    assert a.startswith("The UR5e is in the Robotics Lab") and "Building S, Floor 2, Room 224" in a
    assert "windows" in a and "TA's desk" in a and "white-and-blue" in a and len(a) < 200
    assert "offline" not in str(out["answer"]) and not out["limitations"]          # its state is another question ...
    assert out["suggested_followup"] == "Is the UR5e online?"                      # ... and one tap away


def test_where_is_the_fanuc_and_a_pc(client, staff, robotics):
    assert "yellow" in _ask(client, staff, "where is the fanuc?")["answer"]
    assert "TA's desk" in _ask(client, staff, "where is PC-16")["answer"]
    assert "central table" in _ask(client, staff, "where is pc 7?")["answer"]


def test_where_is_the_lab_is_unchanged(client, staff, robotics):
    out = _ask(client, staff, "where is the robotics lab")
    assert out["answer"] == "The Robotics Lab (LAB_RB) is in Building S, Floor 2, Room 224."


@pytest.mark.parametrize("q", ["where is alice", "Where is {name} now?", "is {name} in the lab?", "is alice here"])
def test_a_person_without_a_record_cannot_be_placed(client, staff, alice, robotics, q):
    out = _ask(client, staff, q.format(name=alice.full_name))
    assert out["tools_used"] == ["instant:person_current_location"] and out["route"] in ("LIVE_ONLY", "CANNOT_CONFIRM")
    assert out["answer"] == f"I couldn't find an active booking or door-entry record for {alice.full_name}. Their current physical location cannot be confirmed."


def test_a_name_nobody_has_cannot_be_placed_either(client, staff, robotics):
    out = _ask(client, staff, "where is nora mockwell")
    assert out["answer"] == "I couldn't find an active booking or door-entry record for Nora Mockwell. Their current physical location cannot be confirmed."
    assert out["limitations"] == ["Nobody with this name is registered in the portal."]


def test_a_person_with_an_open_session_is_named_with_lab_and_time(client, db, staff, alice, robotics):
    db.add(AccessSession(lab_id=robotics.id, user_id=alice.id, entry_method=AuthMethod.RFID, started_at=now() - timedelta(minutes=20)))
    db.commit()
    out = _ask(client, staff, "where is alice?")
    assert out["answer"].startswith(f"{alice.full_name} entered the Robotics Lab ") and out["answer"].endswith("and no exit is recorded.")
    assert "may have left since" in out["limitations"][0]


def test_an_old_open_session_is_not_sold_as_certain(client, db, staff, alice, robotics):
    db.add(AccessSession(lab_id=robotics.id, user_id=alice.id, entry_method=AuthMethod.RFID, started_at=now() - timedelta(hours=30)))
    db.commit()
    a = _ask(client, staff, "where is alice?")["answer"]
    assert a.startswith(f"The current location of {alice.full_name} cannot be confirmed.") and "no exit was recorded" in a and "30 hours ago" in a


def test_students_do_not_learn_where_people_are(db, alice, bob, robotics):
    assert agent_simple.answer(db, f"where is {bob.full_name}", staff=False) is None
    assert agent_simple.answer(db, "where is the ur5e", staff=False)["tools_used"] == ["instant:where_device"]


@pytest.mark.parametrize("q", [
    "where is the door controller firmware", "where is the backup folder", "where is obsidian", "where is the UR5e IP documented",
    "where is my booking", "where are the lab rules", "where is the ur5e collector code", "is the door open", "is the lab free",
    "is anyone inside the lab now?", "is anybody here", "is the UR5e online?", "is LAB_01 ready?"])
def test_other_where_and_is_questions_are_left_alone(db, robotics, q):
    assert agent_simple.answer(db, q, staff=True) is None, q


# ------------------------------------------------------- how the count works ---
@pytest.mark.parametrize("q", ["how did we actually count screws really", "How do we count the screws?",
                               "how does the consumables bin count stock", "how are resistors counted?",
                               "how does the scale know how many parts are left"])
def test_how_the_count_works_is_said_plainly_with_the_real_figures(client, db, staff, robotics, q):
    db.add(InventoryBin(code="BIN-X", lab_id=robotics.id, item_name="M3 screws", category="PART", tare_g=50.0,
                        unit_mass_g=2.0, last_mass_g=150.0, last_measured_at=now(), calibrated_at=now()))
    db.commit()
    out = _ask(client, staff, q)
    a = out["answer"]
    assert out["tools_used"] == ["instant:inventory_count_method"], q
    assert "weigh" in a.lower() and "empty container" in a and "divided by the weight of one" in a
    shown = "Latest weighing of M3 screws: (150 g − 50 g) ÷ 2 g ≈ 50." in out["details"]
    assert shown == (not re.search("resistors|stock", q)), out["details"]         # never the screws' figures for resistors


@pytest.mark.parametrize("q", ["how many screws are left", "how do you count people", "how do I calibrate the bin",
                               "how many people do the cameras count"])
def test_other_counting_questions_are_left_alone(db, robotics, q):
    out = agent_simple.answer(db, q, staff=True)
    assert out is None, q


# ---------------------------------------------------------------- follow-ups ---
def test_what_about_repeats_the_last_question_for_the_other_thing():
    h = [{"role": "user", "content": "send the ur5e state"}, {"role": "assistant", "content": "UR5e: offline."}]
    assert agent_simple.follow_up("what about fanuc?", h) == "send the fanuc state"
    assert agent_simple.follow_up("and the fanuc", h) == "send the fanuc state"
    h = [{"role": "user", "content": "is PC-05 online"}]
    assert agent_simple.follow_up("how about PC-06?", h) == "is PC-06 online"
    h = [{"role": "user", "content": "where is alice"}]
    assert agent_simple.follow_up("what about bob?", h) == "where is bob"


def test_what_about_without_a_usable_question_asks_for_the_state():
    assert agent_simple.follow_up("what about fanuc?", []) == "status of fanuc"
    assert agent_simple.follow_up("what about the PLC lab", []) == "what about the PLC lab"      # lab_info answers it
    assert agent_simple.follow_up("which labs are free now?", [{"role": "user", "content": "is PC-05 online"}]) \
        == "which labs are free now?"


def test_the_follow_up_is_answered_from_the_records(client, staff, robotics):
    out = _ask(client, staff, "what about fanuc?", [{"role": "user", "content": "send the ur5e state"},
                                                    {"role": "assistant", "content": "UR5e: offline."}])
    assert out["instant"] and out["answer"].startswith("The FANUC robot is offline.")


# ------------------------------------------------------------- short answers ---
def test_a_device_state_is_one_line_and_details_come_only_when_asked(client, staff, robotics):
    a = _ask(client, staff, "send the ur5e state")["answer"]
    assert a.startswith("The UR5e is offline. It last reported on") and "192.168" not in a and "\n" not in a
    assert "192.168.1.102" in _ask(client, staff, "what is the ip address of the ur5e, is it online?")["answer"]     # asked for, by staff


def test_a_student_gets_no_network_address(client, alice, robotics):
    r = client.post("/api/ai/student/ask", headers=auth_headers(client, alice.email), json={"question": "what is the ip address of the ur5e?"})
    assert r.status_code == 200 and "192.168" not in r.text and "staff only" in r.json()["answer"]


def test_what_keeps_repeating_is_a_short_list(client, db, staff, lab):
    for i, title in enumerate(["Door held open", "Flame indication", "Camera offline", "PC-01 offline", "Smoke detected"]):
        for k in range(4 + i):
            db.add(Alert(lab_id=lab.id, severity=AlertSeverity.WARNING, title=title, detail="x",
                         created_at=now() - timedelta(hours=1 + k)))
    db.commit()
    out = _ask(client, staff, "What keeps repeating, and how do we fix it?")
    a = out["answer"]
    assert a == "5 problems keep coming back." and re.match(r"Smoke detected \(8 times, last (?:today|yesterday) ", out["details"][0])
    assert len(out["details"]) == 4 and out["details"][3].startswith("First step:")
    assert not any(x in str(out) for x in ("Likely cause", "Done when", "Evidence quality"))
    assert out["link"]["to"] == "/report?period=monthly"                      # the full plan stays one tap away


def test_who_is_inside_names_person_lab_and_time(client, db, staff, alice, lab):
    a = _ask(client, staff, "Who is inside the labs?")["answer"]
    assert a == "Nobody is recorded inside a lab right now."
    db.add(AccessSession(lab_id=lab.id, user_id=alice.id, entry_method=AuthMethod.RFID, started_at=now() - timedelta(minutes=5)))
    db.commit()
    a = _ask(client, staff, "Who is inside the labs?")["answer"]
    assert a.startswith(f"{alice.full_name} is recorded inside the {lab.name}, since ")


def test_no_passages_from_the_documents_in_lab_data(client, monkeypatch, staff):
    """A question about the project is answered in words - never with quoted passages, and sources have simple names."""
    from app.services import ai
    from app.services.assistant import evidence
    out = _ask(client, staff, "how does the esp32 camera talk to the door controller")
    assert out["route"] == "PROJECT_ONLY" and out["instant"] and out["sources"] and out["sources"][0]["kind"] != "live_record"
    seen = {}

    def found(q, k=5):
        seen["q"] = q
        return [evidence.Fact("Door guide", "documented", "2026-11-30", "The zebra lamp of the door blinks twice when the camera has seen a code.", 0.9)]

    def said(model, messages, num_predict=None):
        yield "The zebra lamp of the door blinks twice when the camera has seen a code."
    evidence._DONE.clear()
    monkeypatch.setattr(evidence, "passages", found)
    monkeypatch.setattr(ai, "provider", lambda: "ollama")
    monkeypatch.setattr(ai, "_ollama_stream", said)
    monkeypatch.setattr(ai.settings, "AI_WRITER_MODEL", "qwen3.5:2b")          # off by default
    out = _ask(client, staff, "What does the zebra lamp do when it blinks twice?")
    assert seen["q"] and out["answer"] == "The zebra lamp of the door blinks twice when the camera has seen a code."
    assert {"title": "Door guide", "kind": "documented", "date": "2026-11-30"} in out["sources"] and out["instant"] is False


def test_a_failing_document_search_gives_an_honest_answer(client, monkeypatch, staff):
    from app.services import ai
    from app.services.assistant import evidence
    monkeypatch.setattr(evidence, "passages", lambda q, k=5: [])
    monkeypatch.setattr(ai, "provider", lambda: "ollama")
    monkeypatch.setattr(ai, "_ollama_stream", lambda *a, **k: pytest.fail("the model was asked without facts"))
    out = _ask(client, staff, "What does the zebra lamp do when it blinks twice?")
    assert out["route"] == "CANNOT_CONFIRM" and "couldn't find a reliable answer" in out["answer"]


def test_plan_text_keeps_the_full_plan_for_the_report(db):
    assert "Done when" in agent.plan_text([{"title": "t", "count": 3, "ongoing": True, "steps": ["s"], "done_when": "d",
                                            "cause": "c", "severity": "warn"}], 30)
