"""Orders and nouns, the item of the sentence before, and records before explanations (30 Dec 2026)."""
import pytest

from tests.test_assistant_offers_by_meaning import ask, near_to, small  # noqa: F401


@pytest.mark.parametrize("q", ["open problems for the UR5e", "Open issues of the door", "open alerts of the cameras", "open faults on the PCs", "Power supply of the door", "power consumption of the router",
                               "home position of the UR5e", "start time of the cameras", "lock status of the door", "reset button on the ESP32", "run time of the servo motor", "flash memory of the ESP32",
                               "please power supply of the door", "trigger distance of the door"])
def test_a_noun_is_no_order(db, small, q):
    out = ask(db, small, q)
    assert not out["answer"].startswith(("I can't open", "I can't move", "I can't switch")), out["answer"]


@pytest.mark.parametrize("q,start", [("open the door", "I can't open"), ("Open door now", "I can't open"), ("please lock the door", "I can't open"), ("power off the PCs", "I can't switch"), ("power cycle the router", "I can't switch"),
                                     ("home the UR5e", "I can't move"), ("start the FANUC", "I can't move"), ("run the robot", "I can't move"), ("reset the ESP32", "I can't switch"), ("flash the ESP32", "I can't switch"),
                                     ("stop the robot now", "I can't stop"), ("trigger the alarm", "I can't"), ("release the lock of the door", "I can't open")])
def test_and_an_order_is_still_refused(db, small, q, start):
    assert ask(db, small, q)["answer"].startswith(start)


@pytest.mark.parametrize("q", ["I need ten screws so are there enough", "I need 20 screws. Are there enough left?", "We want some screws, is that enough?"])
def test_enough_is_about_the_item_of_the_sentence_before(db, small, near_to, q):  # noqa: F811
    for x in ("are there enough", "Are there enough left?", "is that enough?"):
        near_to(x, "How many parts are left?", 0.97)
    out = ask(db, small, q)
    assert "resistors (10 kOhm) are left" not in out["answer"] and "screw" in out["answer"].lower(), out["answer"]


def test_and_enough_resistors_gives_their_number(db, small):
    out = ask(db, small, "I need ten resistors. Are there enough left?")
    assert "resistors" in out["answer"] and "About" in out["answer"], out["answer"]


NOW = "is the UR5e sending data"
GUIDE = "How does the digital twin get its data?"


def test_the_records_answer_a_question_about_now(db, small, near_to):  # noqa: F811
    near_to("is the device sending data", "Is the device online?", 0.90)
    near_to(NOW, GUIDE, 0.70)
    out = ask(db, small, NOW)
    assert out["answer"].startswith("The UR5e is "), out["answer"]


def test_but_an_explanation_stays_when_it_is_as_close(db, small, near_to):  # noqa: F811
    q = "is the UR5e delivering its data to the twin"
    near_to("is the device delivering its data to the twin", "Is the device online?", 0.84)
    near_to(q, GUIDE, 0.83)
    assert not ask(db, small, q)["answer"].startswith("The UR5e is ")


def test_and_how_is_never_answered_with_a_state(db, small, near_to):  # noqa: F811
    q = "how does the UR5e send its data"
    near_to("how does the device send its data", "Is the device online?", 0.95)
    assert not ask(db, small, q)["answer"].startswith("The UR5e is ")


# --- word for word ---------------------------------------------------------------------------------------------------
def _pack_with(monkeypatch, entry_id, *wordings):
    """The checked answer also has these wordings."""
    from app.services.assistant import pack
    m = pack.matcher(True)
    i = next(k for k, e in enumerate(m.entries) if e["id"] == entry_id)
    from app.services.assistant.matching import literal
    for w in wordings:
        monkeypatch.setitem(m.same, literal(w), i)


@pytest.mark.parametrize("q", ["book a device", "Book a device!", "hey, book a device please"])
def test_an_exact_wording_wins_over_a_rule(db, small, monkeypatch, q):
    _pack_with(monkeypatch, "how-far-ahead-can-i-book", "book a device")
    out = ask(db, small, q)
    assert "how-far-ahead-can-i-book" in str(out.get("tools_used")) + str(out) or "still need" not in out["answer"], out["answer"]


@pytest.mark.parametrize("q,start", [("open the door", "I can't open"), ("start the UR5e", "I can't move"), ("turn off the lights", "I can't switch"), ("Stop the robot now", "I can't stop")])
def test_but_never_over_a_real_order(db, small, monkeypatch, q, start):
    _pack_with(monkeypatch, "how-far-ahead-can-i-book", q)
    assert ask(db, small, q)["answer"].startswith(start)


def test_nor_over_a_danger(db, small, monkeypatch):
    _pack_with(monkeypatch, "how-far-ahead-can-i-book", "there is a fire in the lab")
    assert "Leave the lab" in ask(db, small, "There is a fire in the lab!")["answer"]


def test_nor_over_the_proposal_of_a_booking(db, small, monkeypatch):
    _pack_with(monkeypatch, "how-do-i-book-a-lab", "book the lab")
    assert "To book" in ask(db, small, "Book the lab")["answer"]


def test_nor_over_a_person_of_the_records(db, small, monkeypatch):
    _pack_with(monkeypatch, "how-far-ahead-can-i-book", "is Omar Demoson inside")
    assert "Omar Demoson" in ask(db, small, "Is Omar Demoson inside?")["answer"]


@pytest.mark.parametrize("q", ["the camera feed is missing", "does the door unlock when the power is gone", "are the cameras running when everyone has gone home", "can a stolen QR code open the door"])
def test_gone_is_not_always_the_device(db, small, q):
    assert not ask(db, small, q)["answer"].startswith("I can't confirm that from the records. Offline only")


@pytest.mark.parametrize("q", ["Is the UR5e still there?", "Was the FANUC stolen?", "Is camera 2 physically there?"])
def test_and_sometimes_it_is(db, small, q):
    assert ask(db, small, q)["answer"].startswith("I can't confirm that from the records. Offline only")


@pytest.mark.parametrize("q", ["who is there for questions", "Who helps students in the robotics lab?"])
def test_who_helps_is_not_who_is_inside(db, small, q):
    assert "Omar" not in ask(db, small, q)["answer"]


@pytest.mark.parametrize("q", ["Who is there?", "Who is in the lab?"])
def test_and_who_is_there_is(db, small, q):
    assert "Omar Demoson" in ask(db, small, q)["answer"]


def test_a_known_live_wording_needs_no_model(db, small):
    out = ask(db, small, "stock of resistors")
    assert out["answer"].startswith("About ") and "resistors" in out["answer"], out["answer"]
    assert "UR5e" in ask(db, small, "any sign of life from the UR5e")["answer"]


def test_and_a_student_gets_no_names_that_way(db, small):
    assert "Omar" not in ask(db, small, "who is there right now", role="asker")["answer"]


def test_the_number_of_a_pc_in_every_spelling(db, small):
    want = ask(db, small, "Where is PC-03?")["answer"]
    assert all(ask(db, small, q)["answer"] == want for q in ("where is lab PC 3", "Where is computer 3?", "where is pc number 3"))


def test_robots_in_the_lab_are_no_people(db, small):
    assert "Omar" not in ask(db, small, "how many robots are in the lab")["answer"]


@pytest.mark.parametrize("metric,word", [("flame", "a flame"), ("smoke", "smoke or gas")])
def test_smoke_or_flame_says_when_one_of_them_is_old(db, small, metric, word):
    from datetime import timedelta

    from sqlalchemy import select

    from app.models import SensorReading
    for r in db.scalars(select(SensorReading).where(SensorReading.metric == metric)):
        r.recorded_at -= timedelta(hours=5)
    db.commit()
    assert f"I can't say anything about {word} now" in ask(db, small, "Is there smoke or a flame now?")["answer"]


def test_and_says_nothing_about_age_when_both_are_new(db, small):
    assert "old" not in ask(db, small, "Is there smoke or a flame now?")["answer"]


@pytest.mark.parametrize("q", ["where is the robotics lab", "which room is the lab", "address of the robotics lab"])
def test_the_room_of_the_lab_comes_from_the_records(db, small, q):
    from app.services.assistant import live as L
    lab = L._robotics(db)
    lab.location = "Building Z, Floor 9, Room 999"
    db.flush()
    assert "Room 999" in ask(db, small, q)["answer"]
    lab.location = ""
    db.flush()
    assert "Room 224" in ask(db, small, q)["answer"]              # no room in the records: the checked text answers
