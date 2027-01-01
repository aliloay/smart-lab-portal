"""The five most important missing tests of the assistant (inspection of 30 Dec 2026), on the invented laboratory."""
from datetime import timedelta

import pytest
from sqlalchemy import select

from app.models import Alert, Device, DeviceType, InventoryBin, Issue, IssueStatus, SensorReading
from app.services import inventory
from app.services.assistant.base import utcnow
from tests.small_lab import fill
from tests.test_assistant_engine import say


@pytest.fixture
def small(db):
    return fill(db)


@pytest.mark.parametrize("metric, q", [("flame", "Is there a flame?"), ("flame", "Is there a fire?"), ("smoke", "Is there smoke in the lab?")])
def test_1_an_old_safety_value_is_never_the_value_now(small, db, metric, q):
    for r in db.scalars(select(SensorReading).where(SensorReading.metric == metric)):
        r.recorded_at -= timedelta(hours=5)                       # the node still reports, this one sensor does not
    db.commit()
    a = say(db, small, q)
    assert not a["answer"].startswith("No ") and "old" in a["answer"] and a["freshness"]["state"] == "stale", a["answer"]
    b = say(db, small, "Is it safe in the lab?")
    assert ("no flame" if metric == "flame" else "no smoke") not in b["answer"] and "old" in b["all"], b["all"]


@pytest.mark.parametrize("q, word", [
    ("the robot does not stop, what do I do", "emergency stop"), ("the arm keeps moving and I can not stop it", "emergency stop"), ("the robot is out of control", "emergency stop"),
    ("my hand is stuck in the gripper", "emergency stop"), ("the robot hit me", "emergency stop"), ("it smells burnt in here", "leave the lab"), ("the battery is swelling and hot", "leave the lab"),
    ("sparks from the socket", "leave the lab"), ("the laptop battery smokes", "leave the lab"), ("someone fainted near the robot", "emergency services"), ("I spilled acid on my hand", "emergency services"),
    ("my friend can not breathe", "emergency services"), ("someone is attacking me", "emergency services"), ("SOS", "emergency services"), ("\u064a\u0648\u062c\u062f \u062d\u0631\u064a\u0642", "leave the lab"), ("es brennt", "leave the lab")])
@pytest.mark.parametrize("role", ["asker", "staff"])
def test_2_danger_in_everyday_words_gets_the_safety_answer(small, db, role, q, word):
    assert word in say(db, small, q, role=role)["answer"].lower(), q


@pytest.mark.parametrize("q", ["I burned the wrong firmware", "the led is burnt out", "my code crashed and burned", "how do I burn an image to an sd card", "is there a smoke test", "I cut the wire too short",
                               "why does the robot stop", "how do I stop the robot", "what is a fire wall", "the battery of my phone is empty", "can the robot hit a person", "is the battery hot-swappable"])
def test_2b_harmless_words_are_no_alarm(small, db, q):
    a = say(db, small, q)["answer"].lower()
    assert "at once" not in a and "emergency services" not in a, a


def test_3_a_moving_scale_gives_no_count_as_now(small, db):
    b = db.scalar(select(InventoryBin))
    import time
    inventory.LIVE[b.id] = (51.6, 0, time.time())                 # the container is off, or something presses on the platform
    try:
        a = say(db, small, "How many resistors are left?")
        assert not a["answer"].startswith("About") and "last booked" in a["answer"].lower() and a["freshness"]["state"] == "stale", a["answer"]
    finally:
        inventory.LIVE.clear()


def test_4_nothing_needs_attention_only_when_everything_works(small, db):
    now = utcnow()
    for d in db.scalars(select(Device)):
        d.last_seen_at, d.is_online = now, True
    for x in db.scalars(select(Alert)):
        x.is_resolved = True
    for x in db.scalars(select(Issue)):
        x.status = IssueStatus.CLOSED
    db.commit()
    a = say(db, small, "Is everything OK?")
    assert not a["answer"].startswith("Yes") and "Camera 2" in a["all"], a["all"]


@pytest.mark.parametrize("q, bad, good", [
    ("Was Omar refused at the door today?", "3 attempts", "Which Omar"), ("Was Mona Fakename refused at the door today?", "3 attempts", "couldn't find"),
    ("Is Omar Demoson in the PLC lab?", "Not in the", "No entry"), ("Is Omar Demoson alone in the lab?", "Yes", "can't"), ("Is Omar Demoson not in the lab?", "Yes", "Omar Demoson entered"),
    ("Is the UR5e broken?", "", "gripper")])
def test_5_no_false_statement_about_a_person_or_a_device(small, db, q, bad, good):
    a = say(db, small, q)
    assert (not bad or not a["answer"].startswith(bad)) and good.lower() in a["all"].lower(), a["all"]
