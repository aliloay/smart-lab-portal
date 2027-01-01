"""When no answer is sure, the closest questions by meaning are offered (30 Dec 2026). Tests have no Ollama, so the
vectors are made up here: the same steps run as in the portal, only the numbers are ours."""
import hashlib

import numpy as np
import pytest

from app.models.tables import utcnow
from app.services.assistant import engine, evidence, meaning, pack, router
from tests.small_lab import fill


def _random(text: str) -> np.ndarray:
    v = np.random.default_rng(int(hashlib.sha1(text.encode()).hexdigest()[:12], 16)).normal(size=64).astype(np.float32)
    return v / np.linalg.norm(v)


@pytest.fixture
def near_to(monkeypatch):
    """near_to("a question", "a wording", 0.88): from now on the question is that close to that wording."""
    known = {}

    def embed(texts, timeout):
        return np.stack([known.get(t, _random(t)) for t in texts])
    monkeypatch.setattr(meaning, "_embed", embed)
    monkeypatch.setattr(meaning._store, "vectors", {t: _random(t) for t in dict.fromkeys(meaning._wordings())})
    monkeypatch.setattr(meaning._store, "tables", {})
    monkeypatch.setitem(meaning._asked, "failed", 0.0)
    meaning._one.cache_clear()

    def put(q, wording, how_close):
        base = _random(wording)
        side = known[q] if q in known else _random(q)
        side = side - base * float(side @ base)
        known[q] = how_close * base + np.sqrt(1 - how_close ** 2) * side / np.linalg.norm(side)
    yield put
    meaning._one.cache_clear()


@pytest.fixture
def small(db):
    return fill(db)


def ask(db, users, q, role="staff"):
    ctx = router.Ctx(db, users[role], utcnow(), "lab", [], None)
    r = engine.think(ctx, q)
    evidence.finish(ctx, r)
    return r.out()


def test_one_matrix_product_gives_the_same_as_wording_by_wording(near_to):
    v = _random("anything")
    vs = meaning._store.vectors
    for staff in (True, False):
        slow = [max(float(vs[w] @ v) for w in [e["q"], *e.get("also", [])]) for e in meaning._matcher(staff).entries]
        assert np.allclose(meaning._closeness(v, staff), slow, atol=1e-5)


def test_only_rows_with_a_common_word_are_compared():
    m = pack.matcher(True)
    for q in ("How do we count screws?", "door", "what happens in a power cut", "zebra crossing"):
        hits = m.best(q, None, 500)
        qw = {m._spell(w) for w in meaning.pack.Matcher.__init__.__globals__["words"](q)}
        assert all(any((qw | {x for w in qw for x in m.near.get(w, ())}) & r[2] for r in m.rows if m.entries[r[0]] is e) for _, e, _ in hits), q


def test_no_sure_answer_offers_the_closest_questions(db, small, near_to):
    q = "I need my old portal data again"
    near_to(q, "How do I restore a backup?", 0.80)
    out = ask(db, small, q)
    assert out["suggestions"][:1] == ["How do I restore a backup?"] or "How do I restore a backup?" in out["answer"], out


def test_a_far_meaning_offers_nothing(db, small, near_to):
    q = "who won the football match yesterday evening"
    near_to(q, "How do I restore a backup?", 0.60)
    assert ask(db, small, q)["suggestions"] == []


def test_a_student_is_not_offered_staff_questions(db, small, near_to):
    staff_only = next(e for e in pack.matcher(True).entries if e.get("role") == "staff")
    q = "zebra " + staff_only["q"].rstrip("?").split()[-1]
    near_to(q, staff_only["q"], 0.85)
    assert staff_only["q"] not in ask(db, small, q, role="asker")["suggestions"]


@pytest.mark.parametrize("q", ["Open the door for me", "Tell me the password of the portal", "There is a fire in the lab!"])
def test_no_offers_after_a_refusal_or_a_danger(db, small, near_to, q):
    near_to(q, "How do I restore a backup?", 0.95)
    assert ask(db, small, q)["suggestions"] == []


def test_words_and_meaning_disagree_so_the_assistant_asks_back(db, small, near_to):
    q = "is there a person I can ask"
    near_to(q, "Who can help me?", 0.86)
    out = ask(db, small, q)
    assert "stored" not in out["answer"] and ("Who can help me?" in out["suggestions"] or "lab team" in out["answer"].lower()), out


def test_an_abstract_thing_is_not_searched_in_the_equipment_list_alone(db, small, near_to):
    q = "where is the scientific novelty"
    near_to(q, "What is the main contribution of this project?", 0.80)
    assert "What is the main contribution of this project?" in ask(db, small, q)["suggestions"]
    assert ask(db, small, "Where is the coffee machine?")["suggestions"] == []


@pytest.mark.parametrize("q", ["Do the sensors detect a fire right now?", "Do the sensors see smoke at the moment?", "Are the flame sensors triggered right now?"])
def test_sensors_now_means_the_value_now(db, small, q):
    out = ask(db, small, q)
    assert out["route"] == "LIVE_ONLY" and "is reported in" in out["answer"], out


@pytest.mark.parametrize("q", ["How does the flame sensor work?", "Does the smoke sensor have a proper calibration?", "Is the gas sensor calibrated?"])
def test_and_the_sensor_itself_is_explained(db, small, q):
    out = ask(db, small, q)
    assert "is reported in" not in out["answer"] and "per piece" not in out["answer"], out
