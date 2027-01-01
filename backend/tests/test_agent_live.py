"""
Live one-line answers (2026-11-21, services/agent_live.py). Measured that day with both local models: "how many labs"
came back "1" (11 existed) and "is the consumables bin online" came back "offline" / "no data" while it was online.
These questions now get exact answers from the records, without the model.

2026-12-29: answered by services/assistant in everyday words. Device ids, addresses and firmware numbers appear only
when somebody asks for them, and "the bin" means both bins instead of a question back.
"""
from datetime import datetime, timedelta, timezone

from app.models import Device, DeviceType, Lab
from app.services import agent_live
from tests.conftest import auth_headers


def _dev(db, lab, uid, name, typ, seen_s=5, online=True, ip=None, fw=None, cs=None):
    d = Device(device_uid=uid, name=name, device_type=typ, lab_id=lab.id, is_online=online,
               last_seen_at=datetime.now(timezone.utc) - timedelta(seconds=seen_s) if seen_s is not None else None,
               ip_address=ip, firmware_version=fw, component_state=cs)
    db.add(d)
    return d


def _ask(client, user, q):
    r = client.post("/api/ai/ask", headers=auth_headers(client, user.email), json={"question": q})
    assert r.status_code == 200, r.text
    return r.json()


def _fleet(db, lab):
    _dev(db, lab, "MASTER_LAB01", "Door Controller (Master ESP32)", DeviceType.MASTER_CONTROLLER, ip="192.168.1.151", fw="portal-1.2")
    _dev(db, lab, "ENV_LAB01", "Environment node", DeviceType.SENSOR_NODE, ip="192.168.1.152", fw="env-0.1.1")
    _dev(db, lab, "BIN_NODE_1", "BIN_NODE_1", DeviceType.SENSOR_NODE, ip="192.168.1.153", fw="bin-0.6")
    _dev(db, lab, "REUSE_BIN_1", "REUSE_BIN_1", DeviceType.SENSOR_NODE, seen_s=4000, online=False, fw="reuse-mod-0.5")
    _dev(db, lab, "CAM_LAB01", "Entry Camera (ESP32-CAM)", DeviceType.CAMERA, ip="192.168.1.150")
    _dev(db, lab, "UR5E_01", "UR5e (physical)", DeviceType.ROBOT, seen_s=90000, online=False)
    _dev(db, lab, "UR5E_SIM", "UR5e (simulation)", DeviceType.ROBOT, seen_s=None, online=False, cs={"source": "SIMULATION"})
    _dev(db, lab, "PC_X4", "PC-02", DeviceType.PC, seen_s=200000, online=False, fw="pc-agent-1.0")
    db.commit()


def test_lab_count_lists_every_active_lab(client, db, staff):
    for i in range(3):
        db.add(Lab(code=f"LAB_Z{i}", name=f"Lab {i}", location="Room 1" if i == 0 else None))
    db.add(Lab(code="LAB_OLD", name="Closed lab", is_active=False))
    db.commit()
    out = _ask(client, staff, "How many labs are there?")
    assert out["instant"] and out["answer"] == "There are 3 active labs; 4 are registered."
    assert out["details"] == ["Lab 0 (Room 1)", "Lab 1", "Lab 2", "Not active: Closed lab."]


def test_named_device_by_role_words(client, db, staff, lab):
    _fleet(db, lab)
    a = _ask(client, staff, "Is the consumables bin online?")
    assert a["tools_used"] == ["instant:device_current_status"]
    assert a["answer"].startswith("The consumables bin is online. It last reported") and "BIN_NODE" not in a["answer"]
    a = _ask(client, staff, "is the master door controller online")["answer"]
    assert a.startswith("The door controller is online.") and "192.168" not in a
    assert "The reusable bin is offline." in _ask(client, staff, "Is the reusable bin working?")["answer"]


def test_which_esp32_handles_a_role(client, db, staff, lab):
    _fleet(db, lab)
    a = _ask(client, staff, "Which ESP32 handles environment monitoring?")["answer"]
    assert a.startswith("The environment node.") and "temperature" in a


def test_last_seen_and_firmware_questions(client, db, staff, lab):
    _fleet(db, lab)
    a = _ask(client, staff, "When was PC-02 last seen?")["answer"]
    assert a.startswith("PC-02 last sent data on") and "2 days ago" in a and a.endswith("Since then it is offline.")
    assert "portal-1.2" in _ask(client, staff, "What firmware is the master running?")["answer"]


def test_real_robot_beats_its_simulation(client, db, staff, lab):
    _fleet(db, lab)
    a = _ask(client, staff, "Is the UR5e online?")["answer"]
    assert a.startswith("The UR5e is offline.") and "simul" not in a


def test_the_bin_means_both_bins(client, db, staff, lab):
    _fleet(db, lab)
    a = _ask(client, staff, "Is the bin online?")["answer"]
    assert "The consumables bin is online." in a and "The reusable bin is offline." in a


def test_esp32_boards_together(client, db, staff, lab):
    _fleet(db, lab)
    a = _ask(client, staff, "How many ESP32 boards are online?")
    assert a["tools_used"] == ["instant:device_current_status"]
    assert a["answer"].startswith("There are 5 ESP32 boards") and "4 of them are online" in a["answer"]
    assert any("reusable bin is offline" in x for x in a["details"])


def test_ai_model_answer_names_the_configured_model(client, db, staff, monkeypatch):
    from app.services import ai
    monkeypatch.setattr(ai, "provider", lambda: "ollama")
    monkeypatch.setattr(ai, "writer_model", lambda: "qwen3:1.7b")
    a = _ask(client, staff, "What model is the AI assistant using?")
    assert a["tools_used"] == ["instant:AI_assistant_and_automation"] and a["route"] == "LIVE_ONLY"
    assert "Qwen3 1.7B" in a["answer"] and "runs on the laptop itself" in a["answer"]


def test_health_score_answer(client, db, staff, lab):
    a = _ask(client, staff, "What is the Lab Health Score?")
    assert a["answer"] == "The Test Lab scores 100 of 100 (good)." and "does not certify" in a["limitations"][0]


def test_existing_intents_keep_priority(client, db, staff, lab):
    _fleet(db, lab)
    a = _ask(client, staff, "Is the door open?")                                  # the door, not the state of its controller
    assert a["route"] == "CANNOT_CONFIRM" and "has not reported whether it is open" in a["answer"]
    a = _ask(client, staff, "Which devices are offline right now?")
    assert "3 devices are offline" in a["answer"] and "UR5e" in a["answer"] and "PC-02" in " ".join([a["answer"], *a["details"]])


def test_students_get_no_device_details(client, db, alice, lab):
    _fleet(db, lab)
    assert agent_live.answer(db, "Is the consumables bin online?", False, str, lambda *a, **k: a, lambda r: r) is None
    out = agent_live.answer(db, "How many labs are there?", False, str, lambda t, i, l=None: (t, i), lambda r: "\n".join(r))
    assert out[1] == "lab_count"


def test_find_device_matching_rules(db, lab):
    _fleet(db, lab)
    devs = db.query(Device).all()
    assert agent_live.find_device(devs, "is BIN_NODE_1 up")[0].device_uid == "BIN_NODE_1"
    assert agent_live.find_device(devs, "is pc-02 online")[0].device_uid == "PC_X4"
    assert agent_live.find_device(devs, "is the coffee machine online") == (None, [])
    assert agent_live.find_device(devs, "the esp32-cam status")[0].device_uid == "CAM_LAB01"
