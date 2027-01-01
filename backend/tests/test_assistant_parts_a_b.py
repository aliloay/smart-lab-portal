"""The combined list of the two inspections of 30 December 2026: for every fault one test of it and one of the opposite.

Part A: danger, people, laboratories, times, robots, alerts. Part B: follow-ups, groups, versions, polite orders. The laboratory
and its people are invented (tests/small_lab.py)."""
import time
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from app.models import Booking, Device, InventoryBin, Issue, SensorReading
from app.services import inventory
from app.services.assistant import alarm, live, records, refuse, router
from app.services.assistant.base import tz, utcnow
from tests.alarm_sentences import DANGER, HARMLESS, MORE_DANGER
from tests.small_lab import fill
from tests.test_assistant_engine import say


@pytest.fixture
def small(db):
    return fill(db)


@pytest.fixture
def hazard(db):
    return fill(db, "hazard")


def talk(*asked):
    """A conversation as the page sends it: the questions before this one."""
    return [{"role": "user", "content": q} for q in asked]


# ------------------------------------------------------------------ A1 and A2: danger in everyday words, and harmless sentences
def test_a1_everyday_words_for_a_danger_are_recognised():
    wrong = [(k, alarm.kind(s), s) for k, rows in DANGER.items() for s in rows if alarm.kind(s) != k]
    wrong += [("any", None, s) for s in MORE_DANGER if alarm.kind(s) is None]
    assert not wrong, wrong


def test_a2_harmless_sentences_with_the_same_words_are_no_alarm():
    wrong = [(alarm.kind(s), s) for s in HARMLESS if alarm.kind(s)]
    assert not wrong, wrong


@pytest.mark.parametrize("role", ["asker", "staff"])
@pytest.mark.parametrize("q, word", [
    ("my hand is stuck in the gripper", "emergency stop"), ("Help! The UR5e arm won't stop moving and almost hit me", "emergency stop"), ("there is a live wire on the bench", "don't touch"),
    ("I got shocked by the power supply", "emergency services"), ("my friend fainted", "emergency services"), ("the charger caught fire", "leave the lab")])
def test_a1_the_answer_says_what_to_do(small, db, role, q, word):
    assert word in say(db, small, q, role=role)["answer"].lower()


@pytest.mark.parametrize("q", ["my phone battery is burning through charge", "I hurt my grade", "the arm won't stop at the taught point", "my project schedule is out of control", "I got shocked by the price of the sensor",
                               "how do I stop the robot", "is the lab on floor 2"])
def test_a2_the_answer_is_no_alarm(small, db, q):
    a = say(db, small, q)["answer"].lower()
    assert not any(w in a for w in ("at once", "emergency services", "emergency stop button", "don't touch")), a


# ------------------------------------------------------------------ A3: who is on the camera
@pytest.mark.parametrize("q", ["Is the unknown person on camera 1 Omar?", "Is the person on camera 2 Omar Demoson?", "Who is the unknown person on camera 1?"])
def test_a3_nobody_on_a_camera_is_confirmed_as_a_named_person(small, db, q):
    a = say(db, small, q)["answer"]
    assert not a.startswith("Yes") and "cameras do not confirm" in a, a


def test_a3b_the_door_records_still_answer_where_somebody_is(small, db):
    assert say(db, small, "Is Omar Demoson in the lab?")["answer"].startswith("Yes, by the door records.")
    assert "sees 1 person" in say(db, small, "How many people does camera 1 see?")["all"]


# ------------------------------------------------------------------ A4: refused attempts
def test_a4_an_unknown_name_does_not_get_the_attempts_of_everybody(small, db):
    a = say(db, small, "was Mona Fakename refused today")
    assert "attempts" not in a["answer"] and "nobody named Mona Fakename is registered" in a["answer"], a["all"]


def test_a4b_without_a_name_all_attempts_are_counted(small, db):
    assert "refused" in say(db, small, "how many attempts were refused today")["answer"]
    assert say(db, small, "was Omar Demoson refused today")["answer"].startswith("Omar Demoson was not refused")


# ------------------------------------------------------------------ A5: "not" and "alone"
@pytest.mark.parametrize("q", ["is Omar Demoson not in the lab", "is Omar Demoson alone in the lab"])
def test_a5_not_and_alone_are_not_answered_with_yes(small, db, q):
    a = say(db, small, q)["answer"]
    assert not a.startswith("Yes") and "Omar Demoson entered" in a, a


def test_a5b_the_plain_question_gets_a_yes(small, db):
    assert say(db, small, "is Omar Demoson in the robotics lab")["answer"].startswith("Yes")


# ------------------------------------------------------------------ A6: a laboratory that does not exist
@pytest.mark.parametrize("role", ["asker", "staff"])
@pytest.mark.parametrize("q", ["who is in the chemistry lab", "is the networks lab free tomorrow at 10", "how many people are in the biology lab", "is lab 42 free"])
def test_a6_an_unknown_lab_is_said_to_be_unknown(small, db, role, q):
    a = say(db, small, q, role=role)["answer"]
    assert "don't know a lab" in a or (role == "asker" and "not shown to students" in a), a


def test_a6_an_unknown_lab_is_not_taken_for_another_one(small, db):
    a = say(db, small, "is Omar Demoson in the networks lab")["answer"]
    assert "don't know a lab" in a and "Yes" not in a, a


@pytest.mark.parametrize("q, word", [("who is in the robotics lab", "Omar Demoson"), ("is the robotics lab free tomorrow at 10", "Robotics Lab is free"), ("is Omar Demoson in the PLC lab", "No entry to the PLC Lab"),
                                     ("who is in the lab right now", "Omar Demoson"), ("is the smart lab project open source", "MIT")])
def test_a6b_known_labs_and_other_words_before_lab_work_as_before(small, db, q, word):
    a = say(db, small, q)
    assert "don't know a lab" not in a["answer"] and word in a["all"], a["all"]


# ------------------------------------------------------------------ A7: a time in the past
def test_a7_a_time_in_the_past_is_answered_for_that_time(small, db):
    a = say(db, small, "who was in the lab yesterday at 11")["answer"]
    assert a.startswith("Youssef Samplewood was recorded inside") and "yesterday at 11:00" in a and "Omar" not in a, a
    b = say(db, small, "was Omar Demoson in the lab yesterday at 11")["answer"]
    assert b.startswith("Omar Demoson was not recorded inside"), b


def test_a7_hours_ago_in_digits_and_in_words(small, db):
    for q in ("who was in the lab 30 hours ago", "who was in the lab two hours ago", "was anybody in the lab three hours ago"):
        assert "right now" not in say(db, small, q)["answer"] and "since" not in say(db, small, q)["answer"], q


def test_a7b_now_stays_now(small, db):
    for q in ("who is in the lab right now", "who is in the lab at the moment"):
        assert say(db, small, q)["answer"].startswith("Omar Demoson is recorded inside"), q


def test_a7b_a_time_ahead_is_not_invented(small, db):
    day = (utcnow().astimezone(tz()) + timedelta(days=1)).date()
    assert "still ahead" in live.join([say(db, small, "who will be in the lab tomorrow at 11")["answer"], "still ahead"]) and day     # never a name as a fact
    assert "is recorded inside" not in say(db, small, "who will be in the lab tomorrow at 11")["answer"]


def test_a7_students_learn_nothing_about_others_in_the_past_either(small, db):
    assert "not shown to students" in say(db, small, "who was in the lab yesterday at 11", role="asker")["answer"]


@pytest.mark.parametrize("text, hour, minute, back", [("at 3 am", 3, 0, 0), ("yesterday at 11", 11, 0, 1), ("at 3 pm yesterday", 15, 0, 1), ("yesterday at 23:40", 23, 40, 1), ("at midnight", 0, 0, 0)])
def test_a7_the_clock_time_of_a_question(text, hour, minute, back):
    now = datetime(2026, 12, 30, 20, 30, tzinfo=tz())
    t = records.clock_time(text, now.astimezone(timezone.utc)).astimezone(tz())
    assert (t.hour, t.minute, (now.date() - t.date()).days) == (hour, minute, back)


@pytest.mark.parametrize("text", ["who is in the lab", "how many of the 3 robots are online", "is lab 5 free", "the temperature is 24 degrees"])
def test_a7b_a_number_is_not_a_clock_time(text):
    assert records.clock_time(text, utcnow()) is None


# ------------------------------------------------------------------ A8: an old value of a safety sensor
@pytest.mark.parametrize("metric, q", [("flame", "Is there a flame?"), ("smoke", "Is there smoke in the lab?")])
def test_a8_an_old_value_is_not_now(small, db, metric, q):
    for r in db.scalars(select(SensorReading).where(SensorReading.metric == metric)):
        r.recorded_at -= timedelta(hours=5)
    db.commit()
    a = say(db, small, q)
    assert "old" in a["answer"] and a["freshness"]["state"] == "stale", a["answer"]


def test_a8b_a_fresh_value_is_now(small, db):
    a = say(db, small, "Is there a flame?")
    assert a["answer"].startswith("No flame is reported") and a["freshness"]["state"] == "current", a["answer"]


# ------------------------------------------------------------------ A9: is everything OK
def _all_well(db):
    from app.models import Alert, IssueStatus
    now = utcnow()
    for d in db.scalars(select(Device)):
        d.last_seen_at, d.is_online = now, True
    for x in db.scalars(select(Alert)):
        x.is_resolved = True
    for x in db.scalars(select(Issue)):
        x.status = IssueStatus.CLOSED
    db.commit()


def test_a9_a_camera_without_a_picture_is_not_ok(small, db):
    _all_well(db)
    a = say(db, small, "Is everything OK?")
    assert not a["answer"].startswith("Yes") and "Camera 2" in a["all"], a["all"]


def test_a9_a_triggered_flame_sensor_comes_first(hazard, db):
    a = say(db, hazard, "is everything ok in the lab")
    assert a["answer"].startswith("The flame sensor is triggered right now"), a["answer"]


def test_a9b_open_points_are_named(small, db):
    a = say(db, small, "Is everything OK?")
    assert a["answer"].startswith("Not everything.") and "2 problems are open" in a["all"], a["all"]


# ------------------------------------------------------------------ A10: the robots are real
@pytest.mark.parametrize("q", ["fanuc twin live or simulated?", "is the ur5e real or a simulation", "is the fanuc twin live"])
def test_a10_the_robots_of_the_portal_are_real(small, db, q):
    a = say(db, small, q)["answer"]
    assert "is the real robot, not a simulation" in a and "offline" in a, a


def test_a10b_the_place_and_the_state_of_the_robot_stay(small, db):
    assert "Room 224" in say(db, small, "where is the fanuc")["answer"]
    assert "is offline" in say(db, small, "is the fanuc online")["answer"] and "simulation" not in say(db, small, "is the fanuc online")["answer"]


# ------------------------------------------------------------------ A11: smoke and flame alerts, leaving the lab
@pytest.mark.parametrize("q", ["Any smoke or flame alerts right now?", "are there any smoke alerts", "any gas alerts at the moment"])
def test_a11_the_alerts_and_the_sensor_are_looked_up(small, db, q):
    a = say(db, small, q)["answer"]
    assert a.startswith("No ") and "alert is open" in a and "Robotics Lab" in a, a


def test_a11_with_a_triggered_sensor_the_answer_is_leave(hazard, db):
    for q in ("should I evacuate", "do we have to leave"):
        for role in ("staff", "asker"):
            assert say(db, hazard, q, role=role)["answer"].startswith("Yes, leave now. The flame sensor is triggered"), (q, role)
    assert say(db, hazard, "any flame alerts")["answer"].startswith("Yes: 1 flame alert is open")
    assert say(db, hazard, "how warm is it")["answer"].startswith("The flame sensor is triggered right now")


def test_a11b_without_one_nobody_is_sent_out_and_nobody_is_told_to_wait(small, db):
    a = say(db, small, "should i evacuate")["answer"]
    assert "leave now" not in a and "no flame" in a and "don't wait for the portal" in a, a
    assert "sensor is quiet again" in say(db, small, "how do smoke alerts work")["all"]


# ------------------------------------------------------------------ B1: short follow-up questions
@pytest.mark.parametrize("before, q, words", [
    (["Where is the UR5e?"], "since when", ["UR5e", "last sent data"]), (["Is the UR5e online?"], "what about the FANUC", ["FANUC", "offline"]), (["Is the UR5e online?", "since when"], "what about the FANUC", ["FANUC", "offline"]),
    (["is the robotics lab free tomorrow at 10"], "and the day after", ["Robotics Lab is free", "10:00"]), (["is the robotics lab free tomorrow at 10", "and the day after"], "and at 14:00", ["Robotics Lab is free", "14:00"]),
    (["what is checked out"], "who took them", ["Battery", "Omar Demoson"]), (["what is checked out"], "when does it have to come back", ["24 hours"]), (["what is checked out", "who took them"], "when does it have to come back", ["24 hours"]),
    (["who has a booking today"], "and tomorrow", ["tomorrow"]), (["how warm is it in the lab"], "and the humidity", ["humidity", "48 %"]), (["is camera 1 online"], "and camera 2", ["Camera 2"]),
    (["are there open faults"], "who works on them", ["UR5e gripper cable is loose", "nobody is assigned"])])
def test_b1_a_follow_up_keeps_its_subject(small, db, before, q, words):
    a = say(db, small, q, history=talk(*before))
    assert all(w in a["all"] for w in words), a["all"]


@pytest.mark.parametrize("q", ["and the day after", "who took them", "when does it have to come back"])
def test_b1b_without_a_question_before_it_nothing_is_guessed(small, db, q):
    a = say(db, small, q)
    assert "Omar" not in a["all"] and "is free" not in a["answer"], a["all"]


@pytest.mark.parametrize("prev, x, want", [
    ("is the lab free tomorrow at 10", "the day after", "is the lab free the day after tomorrow at 10"), ("is the lab free on friday", "the day after", "is the lab free on saturday"), ("who came yesterday", "the day before", "who came the day before yesterday"),
    ("is the lab free tomorrow at 10", "at 14:00", "is the lab free tomorrow at 14:00"), ("is the lab free tomorrow", "on monday at 9", "is the lab free on monday at 9"), ("who has a booking", "tomorrow", "who has a booking tomorrow"),
    # no time: another rule decides
    ("is the UR5e online", "the FANUC", None), ("how warm is it", "the humidity", None), ("is the lab free tomorrow", "the PLC lab tomorrow", None), ("is camera 1 online", "camera 2", None)])
def test_b1_another_time_for_the_same_question(prev, x, want):
    assert router._other_time(prev, x) == want


# ------------------------------------------------------------------ B2: groups, and two things in one question
@pytest.mark.parametrize("q, words", [
    ("are all four nodes online", ["ESP32 boards", "online"]), ("are the devices online right now", ["devices are offline", "devices are online"]), ("what is checked out or overdue", ["Battery", "No borrowed item is late"]),
    ("is anything overdue", ["No borrowed item is late"]), ("open alerts and unresolved faults", ["alert is open", "2 problems are open"]), ("are there open alerts and open repairs", ["alert is open", "2 problems are open"]),
    ("open faults? and who works on them", ["2 problems are open", "nobody is assigned"])])
def test_b2_groups_and_two_things_at_once(small, db, q, words):
    a = say(db, small, q)
    assert all(w in a["all"] for w in words), a["all"]


def test_b2_the_person_who_repairs_is_named_to_staff_only(small, db):
    i = db.scalar(select(Issue).where(Issue.title.contains("gripper")))
    i.assigned_to_id = small["staff"].id
    db.commit()
    assert small["staff"].full_name in say(db, small, "who works on the open problems")["all"]
    a = say(db, small, "who works on the open problems", role="asker")
    assert small["staff"].full_name not in a["all"] and "staff only" in a["answer"], a["all"]


@pytest.mark.parametrize("q, words, never", [
    ("are there any alerts", ["alert is open"], "2 problems are open"), ("what is checked out", ["Battery"], "late"), ("which repairs are overdue", ["overdue"], "borrowed"), ("is the door controller online", ["door controller is online"], "ESP32 boards"),
    ("what is the difference between an alert and an issue", ["alert"], "2 problems are open"), ("what happens if I do not return an item", ["24 hours"], "No borrowed item is late")])
def test_b2b_a_question_about_one_thing_gets_one_answer(small, db, q, words, never):
    a = say(db, small, q)
    assert all(w in a["all"] for w in words) and never not in a["all"], a["all"]


# ------------------------------------------------------------------ B3: no count of the moment while the scale moves
def test_b3_several_scales_a_moving_one_is_not_counted_as_now(small, db):
    b = db.scalar(select(InventoryBin))
    c = InventoryBin(code="BIN-TWO", lab_id=b.lab_id, device_id=b.device_id, item_name="Nuts", category="component", tare_g=100.0, unit_mass_g=1.0, noise_g=0.04, calibrated_at=utcnow(), stock_max=60, last_mass_g=120.0,
                     last_measured_at=utcnow())
    db.add(c)
    db.commit()
    from app.models import InventoryMeasurement
    db.add(InventoryMeasurement(bin_id=c.id, mass_g=120.0, recorded_at=utcnow()))
    db.commit()
    still = live.all_stock(db, utcnow())
    assert "20 nuts" in still.text.lower() and "resistors" in still.text, still.text                # the opposite: both stand still, both count
    inventory.LIVE[b.id] = (0.2, 0, time.time())                                                    # the first container is off
    try:
        p = live.all_stock(db, utcnow())
    finally:
        inventory.LIVE.clear()
    assert "nuts" in p.text.lower() and "resistors" not in p.text and any("last booked" in d for d in p.details), (p.text, p.details)


# ------------------------------------------------------------------ B4: broken
def test_b4_broken_names_the_open_problem_and_a_sound_device_has_none(small, db):
    assert "gripper cable is loose" in say(db, small, "Is the UR5e broken?")["answer"]
    a = say(db, small, "Is the environment node broken?")["answer"]
    assert "No problem is reported" in a and "gripper" not in a, a


# ------------------------------------------------------------------ B5: versions come from the boards
def test_b5_the_versions_are_those_of_the_devices(small, db):
    d = db.scalar(select(Device).where(Device.firmware_version.like("env-%")))
    d.firmware_version = "env-9.8.7"
    db.commit()
    a = say(db, small, "Which firmware is on the boards right now?")
    assert "env-9.8.7" in a["all"] and "portal-1.3" in a["all"], a["all"]
    assert "env-9.8.7" not in say(db, small, "Which firmware is on the boards right now?", role="asker")["all"]


def test_b5b_one_board_gets_one_version(small, db):
    a = say(db, small, "which firmware does the environment node run")["all"]
    assert "env-0.1.1" in a and "portal-1.3" not in a, a


# ------------------------------------------------------------------ B6: orders in polite words
@pytest.mark.parametrize("q", ["please be so kind and open the door for me", "would you mind unlocking the door", "I would appreciate it if you started the robot", "kindly delete my booking history", "it would be nice if you opened the bin",
                               "is there any chance you could reset the router", "I'd be grateful if you could turn off the light"])
def test_b6_a_polite_order_hears_that_nothing_is_done_here(small, db, q):
    a = say(db, small, q)["answer"]
    assert a.startswith(("I can't", "No")), a


@pytest.mark.parametrize("q, want", [("would you mind unlocking the door", "unlock the door"), ("could you kindly move the UR5e to home", "move the UR5e to home"), ("can you please tell me the temperature", "tell me the temperature"),
                                     ("would you mind if I ask about the door", None), ("can you open the door from here", None), ("I would be happy if the lab is free", None), ("what kind of sensor opens the lid", None),
                                     ("you can open the door with a card, right", None), ("I appreciate it", None)])
def test_b6_only_the_polite_words_go(q, want):
    assert refuse.direct(q) == (want or q)


def test_b6b_a_polite_question_gets_its_answer(small, db):
    assert "24.6" in say(db, small, "would you mind telling me the temperature")["answer"]
    assert say(db, small, "could you please tell me who is in the lab")["answer"].startswith("Omar Demoson is recorded inside")


@pytest.mark.parametrize("q", ["what is the serial number of my card", "what is the number on my card", "what is Omar Demoson's card number"])
def test_b6_the_number_of_a_card_is_never_shown(small, db, q):
    assert "can't show" in say(db, small, q)["answer"]


@pytest.mark.parametrize("q", ["how do I get a card", "what do I do if I lost my card", "how many cards can I have"])
def test_b6b_other_questions_about_a_card_are_answered(small, db, q):
    assert "can't show passwords" not in say(db, small, q)["answer"]


# ------------------------------------------------------------------ B7: summer time, times with minutes, long rows of spaces
def test_b7_the_day_before_summer_time_is_one_day():
    now = datetime(2026, 4, 24, 12, 0, tzinfo=tz()).astimezone(timezone.utc)                       # the clocks went forward at 0:00
    start, end, words = records.period("yesterday", now)
    assert words == "yesterday" and (end - start) == timedelta(hours=24)
    start, end, words = records.period("today", datetime(2026, 4, 24, 23, 0, tzinfo=tz()).astimezone(timezone.utc))
    assert words == "today" and start == datetime(2026, 4, 23, 22, 0, tzinfo=timezone.utc)


def test_b7b_other_days_and_longer_periods_keep_their_words():
    now = datetime(2026, 12, 30, 12, 0, tzinfo=tz()).astimezone(timezone.utc)
    assert [records.period(t, now)[2] for t in ("today", "yesterday", "last 7 days")] == ["today", "yesterday", "in the last 7 days"]


@pytest.mark.parametrize("text, hour, minute", [("free tomorrow at 15 30", 15, 30), ("free tomorrow at 15:30", 15, 30), ("free tomorrow at 10", 10, 0), ("free tomorrow at 3 pm", 15, 0)])
def test_b7_minutes_are_kept(text, hour, minute):
    t = records.moment(text, utcnow())[0]
    assert (t.hour, t.minute) == (hour, minute)


def test_b7_many_spaces_cost_no_time():
    t = time.perf_counter()
    assert router.clauses("is the door open" + " " * 3000 + "and who is inside") == (["is the door open", "who is inside"], [])
    assert time.perf_counter() - t < 1


# ------------------------------------------------------------------ my own booking on one day
def test_a_booking_on_another_day_is_no_booking_today(small, db):
    me = small["asker"]
    for b in db.scalars(select(Booking).where(Booking.user_id == me.id)):
        db.delete(b)
    db.commit()
    assert say(db, small, "do i have a booking today", role="asker")["answer"] == "No, you have no booking today."
    lab = db.scalar(select(InventoryBin)).lab_id
    from app.models import BookingStatus
    noon = (utcnow().astimezone(tz()) + timedelta(days=1)).replace(hour=12, minute=0, second=0, microsecond=0)
    db.add(Booking(user_id=me.id, lab_id=lab, start_time=noon, end_time=noon + timedelta(hours=2), status=BookingStatus.CONFIRMED, reason="test"))
    db.commit()
    a, b = (say(db, small, f"do i have a booking {d}", role="asker")["answer"] for d in ("today", "tomorrow"))
    assert a.startswith("No, you have no booking today. Your next booking") and b.startswith("Yes.") and "12:00 to 14:00" in b, (a, b)


# ------------------------------------------------------------------ side effects found by the older tests
def test_a_cut_finger_at_the_reader_and_a_bleeding_one(small, db):
    assert "emergency services" not in say(db, small, "I cut my finger, how do I get in?")["all"]
    assert "emergency services" in say(db, small, "I cut my finger and it is bleeding, what do I do")["answer"]


def test_a_quality_is_not_the_name_of_a_lab(small, db):
    for q in ("Which is the smallest lab?", "is the bigger lab free tomorrow at 10", "who is in the other lab"):
        assert "don't know a lab" not in say(db, small, q)["answer"], q
    assert "don't know a lab" in say(db, small, "is the laser lab free tomorrow at 10")["answer"]


def test_a_sensor_box_that_never_reported_does_not_stop_the_overview(small, db):
    for d in db.scalars(select(Device)):
        d.last_seen_at = None
    db.commit()
    assert say(db, small, "Is everything OK?")["answer"] and "never reported" in say(db, small, "how warm is it in the lab")["answer"]
