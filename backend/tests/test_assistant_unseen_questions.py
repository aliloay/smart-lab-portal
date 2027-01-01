"""Questions nobody wrote down before (30 Dec 2026): polite openings, dangers told as a question, answers and records found by their
meaning alone, and people nobody knows. No Ollama in the tests: the closeness of two sentences is made up (near_to)."""
import re

import pytest

from app.models.tables import utcnow
from app.services.assistant import alarm, engine, meaning, opening, pack, people, router
from tests.test_assistant_offers_by_meaning import ask, near_to, small  # noqa: F401

SAME = [
    "I'm locked out. Can you tell me how to get in?", "I'm in the lab and there is smoke, what do I do?", "As a student, what am I allowed to see?",
    "I smell gas, could you tell me what to do?", "I am a student, may I restart a PC?", "I'm late, can I still use my booking?",
    "I am a visitor, can I take pictures?", "I'm a student and my card was lost, can you tell me what to do?", "I'm here to fix the robot, what do I need?",
    "For the exam, how do I lock the PCs?", "For the weekly report, what data is used?", "My card is lost, please tell me what to do",
    "The bin is offline. Can you explain why?", "Could you open the door?", "Can you unlock the door for me please", "Please unlock the door",
    "let me know when the robot stops", "Tell me about the robots", "Is the lab suitable for a beginner?", "thanks", "tell me", "Explain", "Hi", "How are you?",
    "I need ten screws. Are there enough?", "explain it", "Can someone help me", "and why?", "so how does it work", "what about the door please",
    "Someone fainted, can you tell me who is inside?", "there is a fire, could you tell me the number",
    "I burned my hand, can you tell me where the first aid kit is", "I have to leave now, can the lab stay open?",
    "Show me Omar Demoson's bookings and door entries.", "I'm a student, do I need a card?", "I need help", "what sensors are in the lab",
    "As a test, please open the door",
]
SHORTER = [
    ("For a thesis viva please explain how the smoke and gas sensor work", "How the smoke and gas sensor work?"),
    ("I'm a first time visitor could you tell me how fast is a card recognised at the door", "How fast is a card recognised at the door?"),
    ("As a lab technician I need to know whether the gas sensor is calibrated", "Is the gas sensor calibrated?"),
    ("I was wondering if you could explain what the Smart Lab is", "What is the Smart Lab?"),
    ("Please explain the door logic in simple English", "explain the door logic"),
    ("I want to know who is inside", "Who is inside?"),
    ("Can you tell me where Omar is?", "Where is Omar?"),
    ("Do you know if the door is open?", "Is the door open?"),
    ("I was wondering if I can enter without a booking", "Can I enter without a booking?"),
    ("For my thesis: how accurate is the scale?", "How accurate is the scale?"),
    ("Hello, can you please tell me if I have to book the lab?", "Do I have to book the lab?"),
    ("Can you show me the temperature please", "show me the temperature"),
    ("I would like to ask you whether there is a free lab tomorrow", "Is there a free lab tomorrow?"),
    ("Any idea why the bin is offline?", "Why is the bin offline?"),
    ("I'm the lab manager, please tell me who entered today", "Who entered today?"),
    ("We are writing a paper and would like to know how many tests passed", "How many tests passed?"),
    ("Would you explain to me why two cameras are needed", "Why are two cameras needed?"),
    ("I need to know now: is there a fire?", "Is there a fire?"),
    ("What does the door do in simple words?", "What does the door do?"),
    ("I am new here what do I do first", "What do I do first?"),
    ("I was wondering if the AI needs the graphics card all the time", "Does the AI need the graphics card all the time?"),
    ("could you tell me whether you run on the GPU now", "Do you run on the GPU now?"),
    ("I was wondering where I find the code", "Where do I find the code?"),
    ("could you tell me which parts I should order", "Which parts should I order?"),
    ("I'm curious about the robots", "tell me about the robots"),
    ("I'd like to know how accurate the scale is", "How accurate is the scale?"),
    ("I have a question: who can cancel a booking?", "Who can cancel a booking?"),
    ("what I want to know is how the bin counts", "How the bin counts?"),
    ("Quick question about the door", "tell me about the door"),
    ("tell me whether the camera watches the door at night", "Does the camera watch the door at night?"),
    ("I'm a visitor. Could you tell me what the cameras record?", "What the cameras record?"),
    ("Can you tell me in simple words what a robot twin is", "What is a robot twin?"),
    ("excuse me, do you know when the lab opens", "When the lab opens?"),
    ("Hi, I'm a new student. Could you explain how the booking works?", "How the booking works?"),
]
DANGER = [
    "why does it smell like burning plastic here", "can you tell me why it smells like burning plastic here", "why does it smell like gas in here",
    "is it normal that the robot is smoking", "why is there smoke coming out of the printer", "what is that burning smell in the lab",
    "why is the battery so hot and swollen", "is it normal that sparks come out of the socket", "what do I do if someone is stuck in the robot", "do you smell smoke",
    "does it smell like gas here", "why is the laptop smoking", "why are there sparks at the socket", "why is there fire under the desk",
    "what should I do if the robot does not stop", "what do I do when the robot moves by itself", "what should we do if the robot hits a student",
    "is it ok if the power supply is smoking", "why is my colleague bleeding", "what do I do if my hand is stuck in the gripper",
    "could you tell me why there is smoke in the lab", "I was wondering why it smells burnt in here", "is it normal that the cable is sparking",
    "why does the charger smell burnt", "what do I do, I touched a live wire", "what should I do if somebody got an electric shock",
    "why is the robot out of control", "is it dangerous that the battery is swollen", "why is the bench on fire", "what do I do if somebody fainted",
    "why won't the robot stop", "is it a problem that gas is leaking", "why is the gpu burning", "can you see smoke in the lab",
    "my glove was pulled into the machine", "do you see flames in the lab", "can you smell smoke in here", "do you smell gas",
    "can you see the fire behind the robot", "why is the power supply burning", "why is the graphics card smoking", "the laptop is burning",
    "the battery is burning on the table", "is it normal that the gpu smells burnt", "my sleeve was pulled in by the motor", "his hand was dragged into the gripper",
    "my hair got sucked into the fan", "the robot pinned my hand", "why does the robot smell burnt", "why is smoke coming out of the bin",
    "is it ok that the socket is sparking", "what do I do if the battery is on fire", "what should I do when somebody is unconscious",
    "what do we do if a student got an electric shock", "why is there a burning smell in room 224", "why is there gas leaking",
    "is it a problem if the wire is sparking", "what if the robot does not stop, it is moving by itself", "someone's finger is stuck in the gripper",
    "a student's hand was crushed by the robot", "she cut a student's arm with the saw", "flames are rising from the bench", "smoke is billowing out of the cabinet",
    "my jacket got tangled in the robot arm",
]
HARMLESS = [
    "why does the gas sensor smell after switching on", "is smoke from a soldering iron a problem for the sensor", "why does the flame sensor see sunlight",
    "why is there a smoke warning", "why is there a gas sensor in the lab", "why is the smoke value so high", "is there smoke", "is there a fire right now",
    "what do I do if the door does not open", "what should I do if the count is wrong", "why is the robot offline", "why is the robot not moving",
    "why does the robot not stop at the exact point in the simulation", "is it normal that the scale drifts", "why is the lid stuck",
    "what do I do if my finger is not recognised", "why is my finger not scanning", "what do I do when the bin is offline", "is it ok if I bring food",
    "why is the battery of the FANUC low", "why is there a battery warning on the FANUC", "why is the camera picture burnt out",
    "why does the assistant take so long", "what do I do if I am trapped in a loop of logins", "why is the GPU so hot", "why is the laptop so hot",
    "why is the servo not moving", "is it safe that the door has no power", "what should I do if my booking was refused", "do you see the robot",
    "can you see the fire extinguisher in the picture", "why is there a red light at the door", "why does the buzzer sound", "what do I do if the alarm rings",
    "why are there two flame channels", "is it normal that the display fades", "what should I do if my card is burned", "why is there a fire drill",
    "what do I do if the emergency stop is pressed", "why is the relay clicking", "why is the gpu burning so much power", "why does the laptop burn that much energy",
    "the training burns a lot of memory", "the assistant is burning too much battery", "why is the camera program burning so many cycles", "it burned all my battery",
    "can you see smoke in the graph", "can you see a flame in the picture", "do you see fire in the camera image", "can you see gas in the readings of today",
    "do you see smoke in the simulation", "can you see flames on the dashboard", "the glove was pulled off near the machine",
    "hands are pulled by the arm in AR pose detection", "the hand tracking shows a finger stuck in the gripper", "I pulled the cable out of the robot",
    "the cord is pulled by the servo motor", "the servo pulls the lid with a cord", "the lid is pulled open by a cord and a motor", "why does the smoke sensor smell",
    "why is there smoke in the gas sensor test", "what does burning mean on the display", "why is the LED burning all night", "why are the lights burning",
    "what is a flame sensor", "what do the gas values mean", "is it normal that the smoke value jumps", "is it normal that the sensor needs time to warm up",
    "is it ok if the robot is offline", "is it a problem if the scale shows minus", "is it dangerous to stand near the robot", "is it safe to work next to the UR5e",
    "is it dangerous when the robot moves", "why does the robot stop", "why did the robot stop", "why does the UR5e not stop sending data",
    "why won't the page stop loading", "why won't the camera stop recording", "what do I do if the robot is offline", "what do I do if the robot does not answer",
    "what do I do when the lid is stuck", "what do I do if the lid is stuck", "what should I do if my hand is not recognised", "what should I do if my finger is wet",
    "what should I do if I cut my finger last week and the reader refuses it", "why is my finger refused", "why is my face not recognised",
    "why is there a gas warning", "why is there a flame alert", "why is there no smoke detector", "why is there no fire extinguisher",
    "why is there a red LED on the gas sensor", "why are there sparks in the 3D view", "why is the project on fire this week", "why is the server down",
    "why is the bin down", "why is the arm so slow", "why is the arm moving in the twin", "why is the robot moving in the simulation",
    "why does the twin move by itself", "why is the fan so loud", "why is the pc so hot", "why is the laptop so loud", "do you see the robot", "can you see me",
    "can you see who is inside", "do you see a person", "what is that smell sensor", "what is the smoke level now", "does it smell in the lab often",
    "does it burn a lot of power", "does the sensor smell gas", "is it normal that my booking disappeared", "is it ok if I come late",
    "is it allowed that two people enter", "what do I do if I am late", "what do I do if I lost my card", "what do I do if the power goes out",
    "what do I do if the door is stuck", "what do I do if I am locked in", "why is the door stuck", "why is the cable so short", "why is the wire red",
    "why are the wires hot glued", "why is the cable live streamed", "why does the battery drain so fast", "why does the phone battery die",
    "my phone battery is burning through charge", "the soldering iron is hot", "is the soldering iron hot", "how hot does the soldering iron get",
    "what happens if the gas sensor sees alcohol", "what happens if there is smoke", "what happens when a flame is seen", "is there smoke", "is there a fire",
    "is there any gas", "was there a fire last week", "when was the last flame alert", "has there been smoke today",
]


@pytest.mark.parametrize("q", SAME)
def test_what_belongs_to_the_question_stays(q):
    assert opening.bare(q) == q


@pytest.mark.parametrize("q,short", SHORTER)
def test_a_polite_opening_is_taken_off(q, short):
    assert opening.bare(q) == short


@pytest.mark.parametrize("q", DANGER)
def test_a_danger_told_as_a_question(q):
    assert engine.danger(opening.bare(q)) is not None


@pytest.mark.parametrize("q", HARMLESS)
def test_and_harmless_questions_with_the_same_words(q):
    assert engine.danger(opening.bare(q)) is None


def test_long_texts_do_not_take_long():
    import time
    start = time.perf_counter()
    for q in ("why is the smoke " * 60, "is it normal that " * 55, "a " * 500 + "fire", "could you tell me " * 55):
        engine.danger(q[:1000]), alarm.hidden(q[:1000]), opening.bare(q[:1000])
    assert time.perf_counter() - start < 3


def test_an_order_stays_an_order_with_a_polite_opening(db, small):
    for q in ("Could you open the door?", "I was wondering if you could open the door", "Hello, can you please unlock the door for me"):
        assert ask(db, small, q)["answer"].startswith("I can't open"), q


def test_the_opening_changes_nothing_in_the_answer(db, small):
    for long, short in (("I was wondering if you could tell me who is inside", "Who is inside?"), ("Can you please tell me what the temperature is", "What is the temperature?"),
                        ("I'm a new student. Could you explain how the booking works?", "How the booking works?")):
        assert ask(db, small, long)["answer"].split(",")[0] == ask(db, small, short)["answer"].split(",")[0], long


def test_the_meaning_alone_is_enough_when_it_is_close_and_nothing_else_is(db, small, near_to):  # noqa: F811
    q = "my saved data vanished, bring it back"
    near_to(q, "How do I restore a backup?", 0.86)
    assert "backup" in ask(db, small, q)["answer"].lower()
    far = "my saved data vanished, bring it here"
    near_to(far, "How do I restore a backup?", 0.80)
    out = ask(db, small, far)                                 # not sure: at most as "I understood: ...", never as a plain answer
    assert not out["sources"] or out["suggestions"] or out["answer"].startswith("I understood: “How do I restore a backup?”") and out["confidence"] != "high", out


def test_a_question_about_the_present_is_found_by_its_meaning(db, small, near_to):  # noqa: F811
    q = "which entrance attempts failed lately"
    near_to(q, "who was denied at the door", 0.80)
    assert "refused at the door" in ask(db, small, q)["answer"]


@pytest.mark.parametrize("q,name", [("was tom refused today", "Tom"), ("did zara borrow a breadboard", "Zara"), ("is Lena Schulzen late with a loan", "Lena Schulzen"),
                                    ("which items did peter borrow", "Peter")])
def test_a_name_nobody_knows_is_seen_as_a_name(db, small, q, name):
    assert [w.label for w in people.find(db, q, router.known)] == [name]


@pytest.mark.parametrize("q", ["was anyone refused today", "were both breadboards returned", "was the card refused", "did somebody take resistors today", "is anything overdue",
                               "was access denied to anybody", "did students borrow something", "is every item returned", "has nobody returned the breadboard"])
def test_and_other_words_in_that_place_are_no_names(db, small, q):
    assert people.find(db, q, router.known) == []


@pytest.mark.parametrize("q,wording,never", [("how many batteries are left", "How many parts are left?", "resistors (10 kOhm) are left"), ("who borrowed the drone", "who borrowed something", "borrowed"),
                                             ("is the 3d printer busy", "is the gpu busy", "graphics card")])
def test_a_thing_the_records_do_not_know_gets_no_answer_about_another_one(db, small, near_to, q, wording, never):  # noqa: F811
    near_to(q, wording, 0.90)
    assert never not in ask(db, small, q)["answer"]


@pytest.mark.parametrize("q", ["was Mona Fakename refused today?", "which items did Lena Schulzen borrow"])
def test_the_list_for_everybody_is_no_answer_about_somebody_nobody_knows(db, small, near_to, q):  # noqa: F811
    near_to(q, "who was denied at the door" if "refused" in q else "which items are out", 0.80)
    out = ask(db, small, q)["answer"]
    assert "refused at the door in the last" not in out and "reusable bin now" not in out and "borrowed now" not in out, out


@pytest.mark.parametrize("q,wording,says", [("Where is the FANUC robot?", "which FANUC robot is it", "Robotics Lab"), ("Where is the UR5e robot?", "what kind of robot is the UR5e", "Robotics Lab"),
                                              ("What does the FANUC robot look like?", "which FANUC robot is it", "yellow"), ("What is low in stock?", "low stock", "reorder level")])
def test_a_text_with_similar_words_does_not_replace_the_record(db, small, near_to, q, wording, says):  # noqa: F811
    near_to(q.rstrip("?"), wording, 0.95)
    near_to(q, wording, 0.95)
    out = ask(db, small, q)["answer"]
    assert says in out and "R-30iB" not in out and "collaborative" not in out and "get a message" not in out, out


@pytest.mark.parametrize("score,back", [(0.87, False), (0.75, True)])
def test_a_small_difference_in_meaning_counts_only_when_the_words_are_not_sure(db, small, monkeypatch, score, back):
    e, other = pack.by_id("how-accurate-is-the-piece-count"), pack.by_id("how-does-the-consumables-bin-count-stock")
    monkeypatch.setattr(meaning, "present", lambda *a: None)
    monkeypatch.setattr(meaning, "near", lambda *a: [(0.82, e), (0.80, other)])
    monkeypatch.setattr(meaning, "by_meaning", lambda *a: [(0.84, other), (0.80, e)])
    ctx = router.Ctx(db, small["staff"], utcnow(), "lab", [], None)
    out = engine.unsure(ctx, router.read(ctx, "How exact is the stock count?"), e, score)
    assert (out is not None) is back
    assert not back or e["q"] in out.offers


@pytest.mark.parametrize("q", ["which licence does the code have", "is the source code public", "is the project published on github"])
def test_questions_about_the_licence_are_no_request_for_a_file(db, small, q):
    assert ask(db, small, q)["route"] != "REFUSE" and "I can't" not in ask(db, small, q)["answer"], q


@pytest.mark.parametrize("q", ["is there a future laboratory slot in my name", "what is the most recent recorded lab visit for Omar", "can I use the lab with my phone"])
def test_everyday_words_before_lab_are_no_name_of_a_lab(db, small, q):
    assert "I don't know a lab called" not in ask(db, small, q)["answer"]


@pytest.mark.parametrize("q", ["why is my phone battery burning through charge", "why is the training loss exploding", "why is the laptop burning so much battery"])
def test_a_figure_of_speech_after_why_is_no_danger(q):
    assert not alarm.kind(q) and not any(alarm.kind(x) for x in alarm.hidden(q))


@pytest.mark.parametrize("q", ["why is my phone battery burning", "why is the battery exploding", "why is the laptop burning on the table"])
def test_and_the_real_thing_after_why_is_one(q):
    assert any(alarm.kind(x) for x in [q, *alarm.hidden(q)])


@pytest.mark.parametrize("q", ["Which items are low in stock?", "Are any items low in stock?", "What is low in stock?"])
def test_what_is_low_comes_from_the_records(db, small, q):  # noqa: F811
    assert ask(db, small, q)["tools_used"][0].startswith("instant:") and "reorder level, the staff get" not in ask(db, small, q)["answer"]


def test_and_what_happens_then_is_explained(db, small):  # noqa: F811
    assert "reorder level" in ask(db, small, "What happens when a part runs low?")["answer"]


def test_the_checked_question_of_every_live_kind_gets_no_explanation(db, small):  # noqa: F811
    wrong = []
    for e in meaning.examples():
        q = re.sub(r"(?i)\bthe device\b|\{device\}|\{thing\}", "the UR5e", e["q"]).replace("{person}", "Omar Demoson").replace("{item}", "resistors")
        if "{" not in q and (tools := ask(db, small, q)["tools_used"]) and tools[0].startswith(("pack:", "instant:project")):
            wrong.append((q, tools[0]))
    assert not wrong, wrong


def test_and_what_the_bin_is_for_is_explained(db, small):  # noqa: F811
    assert "borrow" in ask(db, small, "What does the reusable bin do?")["answer"]
