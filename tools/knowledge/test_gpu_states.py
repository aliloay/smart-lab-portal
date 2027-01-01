"""The camera-first rule as a whole (29 Dec 2026): states, phone scan, unloading, restart, faults.

Invented cameras and an invented model server on this computer; no camera, no graphics card, no real model is touched. The
same steps with a real model and the real card: tools/assistant_eval/gpu_switch_test.py."""
from __future__ import annotations

import json
import os
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

import gpu_gate as G

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assistant_eval"))
from fake_cameras import Camera  # noqa: E402

QUIET = max(G.IDLE_S, G.MIN_GPU_GAP_S) + 10


def cams(*states, engine="directml-gpu0 (28 ms)", free=3300.0):
    return [{"port": 5100 + i, "state": s, "fps": 6.9 if s == "live" else 0.0, "gpu_free_mb": free, "engine": engine} for i, s in enumerate(states)]


def after(states, scans=None, held=0.0, **kw):
    """Device and state right after a quiet period on the graphics card, when the situation changes to `states`."""
    g = G.Gate()
    g.decide(0, cams("idle", "idle"))
    assert g.decide(QUIET, cams("idle", "idle")) == "gpu" and g.state(cams("idle", "idle")) == G.LLM_GPU_ALLOWED
    c = cams(*states, **{k: v for k, v in kw.items() if k in ("engine", "free")})
    d = g.decide(QUIET + 1, c, scans, card=kw.get("card", True))
    return d, g.state(c, held)


@pytest.mark.parametrize("title, states, scans, want", [
    ("both cameras", ("live", "live"), None, G.VISION_GPU_ACTIVE),
    ("camera 1 only", ("live", "idle"), None, G.VISION_GPU_ACTIVE),
    ("camera 2 only", ("idle", "live"), None, G.VISION_GPU_ACTIVE),
    ("phone scan only", ("idle", "idle"), ["phone"], G.VISION_GPU_ACTIVE),
    ("cameras and phone scan", ("live", "live"), ["phone"], G.VISION_GPU_ACTIVE),
    ("a program answers with nonsense", ("unknown", "idle"), None, G.SAFE_CPU_ONLY),
])
def test_live_vision_takes_the_card_at_once(title, states, scans, want):
    assert after(states, scans) == ("cpu", want), title


def test_no_vision_leaves_the_card_to_the_model():
    assert after(("idle", "idle")) == ("gpu", G.LLM_GPU_ALLOWED)
    assert after(("down", "down")) == ("gpu", G.LLM_GPU_ALLOWED)


def test_a_model_still_on_the_card_is_named_as_a_transition():
    assert after(("live", "idle"), held=1400.0) == ("cpu", G.GPU_TRANSITION_TO_VISION)


def test_cameras_on_the_processor_are_not_called_gpu_active():
    assert after(("live", "live"), engine="openvino-cpu") == ("cpu", G.VISION_CPU_FALLBACK)


def test_no_graphics_card_means_processor_and_an_honest_name():
    assert after(("down", "down"), card=False) == ("cpu", G.GPU_UNAVAILABLE)
    assert after(("live", "live"), card=False) == ("cpu", G.GPU_UNAVAILABLE)


def test_a_flapping_camera_does_not_move_the_model_back_and_forth():
    plan = [(400, {"cams": ["idle", "idle"]})] + [(30, {"cams": [s, "idle"]}) for s in ("live", "idle") * 10] + [(600, {"cams": ["idle", "idle"]})]
    rows = G.simulate(plan)
    moves = [a["device"] + ">" + b["device"] for a, b in zip(rows, rows[1:]) if a["device"] != b["device"]]
    assert moves == ["cpu>gpu", "gpu>cpu", "cpu>gpu"]                  # once away at the first blink, once back after the last


def test_every_state_has_a_name_and_is_reached():
    seen = {after(("live", "live"))[1], after(("live", "live"), engine="openvino-cpu")[1], after(("idle", "idle"))[1], after(("live", "idle"), held=900.0)[1],
            after(("idle", "idle"), card=False)[1], after(("unknown", "idle"))[1], G.simulate([(9, {"cams": ["idle", "idle"]})])[0]["state"]}
    assert seen == set(G.STATES)


# ------------------------------------------------------------------------------- the running gate, over real sockets ---
class Ollama:
    """An invented model server: /api/ps and the unload request. `holds` is the memory a model has on the card."""

    def __init__(self, holds=1400.0, obeys=True):
        self.holds, self.obeys, self.asked = holds, obeys, []
        me = self

        class H(BaseHTTPRequestHandler):
            def _out(self, obj):
                b = json.dumps(obj).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(b)))
                self.end_headers()
                self.wfile.write(b)

            def do_GET(self):
                mb = 2**20
                self._out({"models": [{"name": "model:1", "size": 1500 * mb, "size_vram": me.holds * mb, "context_length": 4096}, {"name": "embed:1", "size": 300 * mb, "size_vram": 0}]})

            def do_POST(self):
                me.asked.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
                if me.obeys:
                    me.holds = 0.0
                self._out({"done": True, "done_reason": "unload"})

            def log_message(self, *a):
                pass
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}"
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()


@pytest.fixture
def lab(monkeypatch, tmp_path):
    """Two invented cameras, an invented model server and an invented card, with a fast clock for the waiting times."""
    one, two, llm = Camera(5192).start(), Camera(5193).start(), Ollama()
    monkeypatch.setattr(G, "_GATE", G.Gate())
    monkeypatch.setattr(G, "_LAST", {"at": 0.0, "body": None})
    monkeypatch.setattr(G, "_HISTORY", [])
    monkeypatch.setattr(G, "_LEASES", {})
    monkeypatch.setattr(G, "_RELEASE", {"since": None, "asked": -1e9, "mb": 0.0, "busy": False, "last": None})
    monkeypatch.setattr(G, "_SET", {"ollama": llm.url, "ports": (5192, 5193), "log": str(tmp_path / "changes.jsonl"), "release": True})
    monkeypatch.setattr(G, "gpu_info", lambda max_age=10.0: {"name": "invented", "total_mb": 4096.0, "used_mb": 700.0, "free_mb": 3396.0, "load": 5.0, "temp_c": 50.0})
    monkeypatch.setattr(G, "device_key", lambda repo: "k")
    monkeypatch.setattr(G, "RETRY_S", 0.2)
    monkeypatch.setattr(G, "_MOVE", {"asked": -1e9, "busy": False, "wanted": -1e9, "next": -1e9})
    one.llm, one.two, one.log = llm, two, tmp_path / "changes.jsonl"
    yield one
    for c in (one, two):
        c.stop()
    llm.srv.shutdown()


def look(until, limit=5.0):
    t = time.time()
    while time.time() - t < limit:
        b = G.current(".", fresh=True)
        if until(b):
            return b
        time.sleep(0.05)
    raise AssertionError(f"not reached in {limit} s: {b}")


def test_a_camera_that_starts_makes_the_model_leave(lab):
    G._GATE.mode = "gpu"
    assert G.current(".", fresh=True)["device"] == "gpu"
    lab.state = "live"
    assert G.current(".", fresh=True)["state"] == G.GPU_TRANSITION_TO_VISION
    b = look(lambda b: b["state"] == G.VISION_GPU_ACTIVE)
    assert b["device"] == "cpu" and b["ollama_vram_mb"] == 0 and b["cameras"][0]["engine"].startswith("onnxruntime")
    assert lab.llm.asked == [{"model": "model:1", "keep_alive": 0}]              # only the model that was on the card
    assert G.current(".", fresh=True)["released"]["mb"] == 1400.0
    lines = [json.loads(x) for x in lab.log.read_text(encoding="utf-8").splitlines()]
    assert [x.get("to") for x in lines if x.get("to")] == [G.LLM_GPU_ALLOWED, G.GPU_TRANSITION_TO_VISION, G.VISION_GPU_ACTIVE]
    assert any(x.get("event") == "language model left the graphics card" for x in lines)


def test_a_phone_scan_does_the_same_and_ends_by_itself(lab):
    G._GATE.mode = "gpu"
    G.current(".", fresh=True)
    G.scan_started("phone scan", 1.0)
    b = G.current(".")                                                # the kept "yes" of a moment ago is not used
    assert b["device"] == "cpu" and b["ar"]["active"]
    look(lambda b: b["state"] == G.VISION_GPU_ACTIVE)
    b = look(lambda b: not b["ar"]["active"])
    assert b["state"] == G.GPU_TRANSITION_TO_LLM and b["device"] == "cpu"


def test_a_model_that_does_not_leave_is_reported_and_never_trusted(lab, monkeypatch):
    monkeypatch.setattr(G, "STUCK_S", 0.5)
    lab.llm.obeys = False
    lab.state = "live"
    b = look(lambda b: b["stuck"])
    assert b["device"] == "cpu" and b["state"] == G.GPU_TRANSITION_TO_VISION
    look(lambda b: len(lab.llm.asked) >= 3)                           # asked again and again, nothing is killed


def test_restart_finds_a_model_on_the_card_and_takes_the_camera_side(lab):
    lab.two.state = "live"                                            # new gate, camera already live, model still loaded
    assert G.current(".", fresh=True)["state"] == G.GPU_TRANSITION_TO_VISION
    assert look(lambda b: b["state"] == G.VISION_GPU_ACTIVE)["device"] == "cpu"


def test_restart_in_a_quiet_lab_starts_on_the_processor(lab):
    b = G.current(".", fresh=True)
    assert b["device"] == "cpu" and b["state"] == G.GPU_TRANSITION_TO_LLM


def test_a_crashed_camera_program_does_not_hand_over_the_card(lab):
    lab.state = "live"
    G.current(".", fresh=True)
    lab.stop()
    b = G.current(".", fresh=True)                                    # Windows needs 2.0 s to refuse a closed port
    assert b["cameras"][0]["state"] == "down" and b["device"] == "cpu" and b["state"] in (G.GPU_TRANSITION_TO_LLM, G.GPU_TRANSITION_TO_VISION)


def test_the_watcher_answers_processor_when_the_check_itself_fails(lab, monkeypatch):
    class Stop(BaseException):
        pass

    def once(_s):
        raise Stop
    monkeypatch.setattr(G, "current", lambda *a, **k: 1 / 0)
    monkeypatch.setattr(G._WAKE, "wait", once)
    G._GATE.mode = "gpu"
    with pytest.raises(Stop):
        G._watch(".")
    assert G._LAST["body"]["device"] == "cpu" and G._LAST["body"]["state"] == G.SAFE_CPU_ONLY


def test_without_the_gate_policy_no_model_is_unloaded(lab):
    G._SET["release"] = False
    lab.state = "live"
    for _ in range(3):
        G.current(".", fresh=True)
    time.sleep(0.2)
    assert lab.llm.asked == []


def test_a_question_never_waits_for_a_slow_camera_program(lab):
    G.current(".", fresh=True)
    lab.state = "slow"                                                # answers after 3 s
    t = threading.Thread(target=lambda: G.current(".", fresh=True), daemon=True)
    t.start()
    time.sleep(0.1)
    G._LAST["at"] -= G.CACHE_S + 1
    t0 = time.time()
    assert G.current(".")["device"] == "cpu"
    assert time.time() - t0 < 0.5
    t.join(5)


def test_the_lease_is_limited():
    now = time.time()
    G.lease("x", 9999, now=now)
    assert G.leased(now + 59) and not G.leased(now + 61)
    G.lease("x", -5, now=now)
    assert not G.leased(now + 2)


def test_a_model_on_the_processor_is_taken_out_when_the_card_becomes_free(lab, monkeypatch):
    """Ollama keeps answering with the copy it has loaded: without this the model stayed on the processor for hours after
    the cameras went off, although the gate said "graphics card" (30 Dec 2026)."""
    monkeypatch.setattr(G, "IDLE_S", 0)
    monkeypatch.setattr(G, "MIN_GPU_GAP_S", 0)
    monkeypatch.setattr(G, "SETTLE_S", 1.0)
    lab.llm.holds = 0.0
    assert G.current(".", fresh=True)["state"] == G.LLM_GPU_ALLOWED
    look(lambda b: len(lab.llm.asked) > 1)
    assert lab.llm.asked[0] == {"model": "model:1", "keep_alive": 0}
    assert lab.llm.asked[1] == {"model": "model:1", "keep_alive": G.KEEP, "options": {"num_ctx": 4096}}      # loaded again as it was, without a question
    assert all(x["model"] == "model:1" for x in lab.llm.asked)                     # the embedding model stays on the processor
    time.sleep(1.1)
    G.current(".", fresh=True)
    time.sleep(0.3)
    n = len(lab.llm.asked)
    for _ in range(3):
        G.current(".", fresh=True)
        time.sleep(0.25)
    assert len(lab.llm.asked) == n                                                # only in the first seconds, not again and again


def test_a_camera_that_starts_while_the_model_is_loading_gets_the_card(lab, monkeypatch):
    monkeypatch.setattr(G, "IDLE_S", 0)
    monkeypatch.setattr(G, "MIN_GPU_GAP_S", 0)
    lab.llm.holds = 0.0
    loading, go = threading.Event(), threading.Event()
    monkeypatch.setattr(G, "load", lambda *a: (loading.set(), go.wait(5), True)[-1])
    G.current(".", fresh=True)
    assert loading.wait(3)
    lab.state = "live"
    b = G.current(".", fresh=True)
    assert b["device"] == "cpu" and b["state"] == G.GPU_TRANSITION_TO_VISION           # honest: a model is on its way to the card
    n = len(lab.llm.asked)
    go.set()
    assert look(lambda b: b["state"] == G.VISION_GPU_ACTIVE)
    assert lab.llm.asked[n:] and lab.llm.asked[n]["keep_alive"] == 0                   # taken off again


def test_a_model_on_the_card_is_left_alone_when_the_card_is_free(lab, monkeypatch):
    monkeypatch.setattr(G, "IDLE_S", 0)
    monkeypatch.setattr(G, "MIN_GPU_GAP_S", 0)
    assert G.current(".", fresh=True)["state"] == G.LLM_GPU_ALLOWED
    time.sleep(0.4)
    assert lab.llm.asked == []


def test_a_model_left_on_the_processor_is_moved_later_but_only_when_somebody_asks(lab, monkeypatch):
    """One slow second of the laptop sent a model to the processor in the middle of a quiet evening, and it stayed there
    although the card was free (30 Dec 2026)."""
    monkeypatch.setattr(G, "SETTLE_S", 0.0)                                            # the first seconds are long over
    monkeypatch.setattr(G, "LOOK_AGAIN_S", 0.2)
    G._GATE.mode, G._GATE.changed_at = "gpu", time.time() - 600
    lab.llm.holds = 0.0
    for _ in range(3):
        assert G.current(".", fresh=True)["device"] == "gpu"
        time.sleep(0.25)
    assert lab.llm.asked == []                                                         # nobody uses the assistant: nothing is loaded
    G.wanted()
    look(lambda b: len(lab.llm.asked) > 1)
    assert [x["keep_alive"] for x in lab.llm.asked[:2]] == [0, G.KEEP]
    time.sleep(0.3)
    for _ in range(4):
        G.wanted()
        G.current(".", fresh=True)
        time.sleep(0.25)
    assert len(lab.llm.asked) == 2                                                     # no room on the card: not again and again


def test_partly_on_the_card_is_seen(lab):
    lab.llm.holds = 600.0
    m = G.ollama_models(lab.llm.url)
    assert [x["place"] for x in m] == ["partly", "cpu"]


def test_the_invented_cameras_never_use_the_real_ports():
    with pytest.raises(SystemExit):
        Camera(5100)
