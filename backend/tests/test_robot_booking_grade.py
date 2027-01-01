"""
Grade of a robot movement in the four situations of the thesis: with and without a booking in force, with and without
somebody recorded inside. The case with a booking never occurred on the real robots and had no automated test
(noted 27 Dec 2026). Software only: telemetry and events come from the test client, no robot is involved.
"""
from datetime import datetime, timedelta, timezone

import pytest

from app.models import AccessSession, Booking, RobotEvent
from app.models.enums import AuthMethod, BookingStatus
from tests.test_robots import tele


def _booking(db, user, lab, start_h, end_h, status=BookingStatus.CONFIRMED):
    now = datetime.now(timezone.utc)
    b = Booking(user_id=user.id, lab_id=lab.id, status=status,
                start_time=now + timedelta(hours=start_h), end_time=now + timedelta(hours=end_h))
    db.add(b); db.commit(); db.refresh(b)
    return b


def _enter(db, user, lab):
    db.add(AccessSession(lab_id=lab.id, user_id=user.id, entry_method=AuthMethod.RFID,
                         started_at=datetime.now(timezone.utc) - timedelta(minutes=5)))
    db.commit()


def _move(client, db, device_headers):
    tele(client, device_headers)
    r = client.post("/api/robots/events", headers=device_headers, json={"device_uid": "UR5E_TEST", "events": [
        {"kind": "MOVEMENT_STARTED", "t": datetime.now(timezone.utc).timestamp(), "detail": {"joints": ["J4"]}}]})
    assert r.status_code == 200
    return db.query(RobotEvent).filter_by(kind="MOVEMENT_STARTED").one()


@pytest.mark.parametrize("booked, inside, grade", [
    (True, True, "NOTICE"), (True, False, "NOTICE"), (False, True, "WARNING"), (False, False, "CRITICAL")])
def test_grade_of_a_movement(client, db, lab, alice, device_headers, booked, inside, grade):
    b = _booking(db, alice, lab, -1, 1) if booked else None
    if inside:
        _enter(db, alice, lab)
    ev = _move(client, db, device_headers)
    assert ev.severity == grade
    assert ev.booking_id == (b.id if b else None)
    assert bool(ev.context["inside_per_door"]) is inside


@pytest.mark.parametrize("start_h, end_h, status", [
    (1, 2, BookingStatus.CONFIRMED), (-2, -1, BookingStatus.CONFIRMED), (-1, 1, BookingStatus.CANCELLED)])
def test_a_booking_that_is_not_in_force_does_not_count(client, db, lab, alice, device_headers, start_h, end_h, status):
    _booking(db, alice, lab, start_h, end_h, status)
    ev = _move(client, db, device_headers)
    assert ev.severity == "CRITICAL" and ev.booking_id is None


def test_a_booking_of_another_laboratory_does_not_count(client, db, lab, other_lab, alice, device_headers):
    _booking(db, alice, other_lab, -1, 1)
    ev = _move(client, db, device_headers)
    assert ev.severity == "CRITICAL" and ev.booking_id is None
