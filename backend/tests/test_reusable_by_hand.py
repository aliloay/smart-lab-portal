"""The reusable bin without a request (owner, 30 Dec 2026): a lid opened by hand is an alarm until it is closed, every weight
change is named, taken and put back, and a scan with more in it than the scanned item names all of them."""
from datetime import datetime, timedelta, timezone

import pytest

from app.models import Alert, Asset, AssetStatus, Device, DeviceType, Notification
from tests.conftest import auth_headers
from tests.test_reusable import _done, _inside, _return, _take

MASSES = [("B1", "Breadboard 1", 36.1), ("B2", "Breadboard 2", 33.1), ("B3", "Breadboard 3", 35.2), ("E1", "ESP32 1", 8.8),
          ("E2", "ESP32 2", 8.9), ("MINI", "Mini-Breadboard", 13.9), ("BAT", "Battery", 30.8)]
FULL = round(sum(m for _, _, m in MASSES), 1)


@pytest.fixture(autouse=True)
def fresh_memory():
    from app.api.routes import reusable as rr
    for d in (rr._by_hand, rr._unweighed, rr._last_change, rr._held):
        d.clear()
    yield
    for d in (rr._by_hand, rr._unweighed, rr._last_change, rr._held):
        d.clear()


@pytest.fixture
def bin_node(db, lab) -> Device:
    d = Device(device_uid="REUSE_BIN_1", name="Reusable bin", lab_id=lab.id, device_type=DeviceType.SENSOR_NODE, is_online=True,
               last_seen_at=datetime.now(timezone.utc), component_state={"reusable_bin": True, "hx711": True, "weight_g": FULL})
    db.add(d)
    db.commit()
    return d


@pytest.fixture
def items(db, lab, bin_node):
    out = {}
    for i, (tag, name, mass) in enumerate(MASSES):
        out[tag] = Asset(asset_tag="H-" + tag, name=name, lab_id=lab.id, bin_item=True, unit_mass_g=mass, nfc_uid=f"04CD000000{i:02X}11")
        db.add(out[tag])
    db.commit()
    return out


@pytest.fixture
def sent(monkeypatch):
    from app.ws.manager import manager
    got: list[dict] = []
    monkeypatch.setattr(manager, "publish", lambda m: got.append(m))
    return got


def change(client, h, delta, now, **kw):
    r = client.post("/api/reusable/weight-change", headers=h, json={"device_uid": "REUSE_BIN_1", "delta_g": delta, "mass_g": now, **kw})
    assert r.status_code == 200, r.text
    return r.json()


def lid(client, h, open_, before=FULL, now=FULL):
    r = client.post("/api/reusable/lid", headers=h, json={"device_uid": "REUSE_BIN_1", "open": open_, "mass_before_g": before, "mass_g": now})
    assert r.status_code == 200, r.text
    return r.json()


def alarms(sent):
    return [(m["state"], m["detail"]) for m in sent if m.get("type") == "env_warning" and m["kind"] == "bin_open"]


def beat(client, h, **c):
    r = client.post("/api/access/heartbeat", headers=h, json={"device_uid": "REUSE_BIN_1", "lab_id": "LAB_01", "device_type": "SENSOR_NODE",
                                                              "components": {"reusable_bin": True, "hx711": True, **c}})
    return r


def test_taken_by_hand_and_put_back_are_both_named(client, db, staff, items, device_headers):
    r = change(client, device_headers, -8.8, FULL - 8.8)
    assert r["alerted"] and r["lcd1"].startswith("ESP32") and r["lcd2"] == "-8.8 g TAKEN"
    r = change(client, device_headers, 8.8, FULL)
    assert not r["alerted"] and r["lcd1"].startswith("ESP32") and r["lcd2"] == "+8.8 g IS BACK"
    db.expire_all()
    assert db.query(Alert).filter(Alert.is_resolved.is_(False)).count() == 0           # nothing left to look after
    titles = [n.title for n in db.query(Notification).filter_by(user_id=staff.id).order_by(Notification.id)]
    assert any("removed without a request" in t for t in titles) and any("put back" in t for t in titles)
    assert all(a.status == AssetStatus.AVAILABLE for a in db.query(Asset))              # weight alone books nothing


def test_two_different_items_taken_one_comes_back(client, db, items, device_headers):
    r = change(client, device_headers, -22.7, FULL - 22.7)                              # ESP32 + mini breadboard: only one answer
    assert r["lcd1"] == "2 ITEMS" and "ESP32 1, Mini-Breadboard" in r["guess"]         # the two names are too long for the display
    r = change(client, device_headers, 8.8, FULL - 13.9)
    assert r["lcd1"].startswith("ESP32") and r["lcd2"] == "+8.8 g IS BACK"
    db.expire_all()
    assert db.query(Alert).filter(Alert.is_resolved.is_(False)).count() == 1            # the mini breadboard is still out


def test_two_answers_by_weight_are_both_said(client, db, staff, lab, items, device_headers):
    """44.0 g: breadboard and ESP32, or battery and mini breadboard (44.7 g). The bin must not pick one."""
    r = change(client, device_headers, -44.0, FULL - 44.0)
    assert r["lcd1"] == "2 ITEMS" and r["lcd2"] == "-44.0 g TAKEN"
    assert "Breadboard 3, ESP32 1" in r["guess"] and "Mini-Breadboard, Battery" in r["guess"]
    last = client.get(f"/api/reusable/reconcile?lab_id={lab.id}", headers=auth_headers(client, staff.email)).json()["last_change"]
    assert last["text"].startswith("2 items (") and " or " in last["text"]
    r = change(client, device_headers, 8.8, FULL - 35.2)                                # now it is clear which one came back
    assert r["lcd1"].startswith("ESP32") and r["lcd2"] == "+8.8 g IS BACK"
    r = change(client, device_headers, 35.2, FULL)
    assert r["lcd2"] == "+35.2 g IS BACK"
    db.expire_all()
    assert db.query(Alert).filter(Alert.is_resolved.is_(False)).count() == 0


def test_two_answers_and_everything_comes_back_at_once(client, db, items, device_headers):
    change(client, device_headers, -44.0, FULL - 44.0)
    r = change(client, device_headers, 44.0, FULL)
    assert not r["alerted"] and r["lcd1"] == "ALL BACK"
    db.expire_all()
    assert db.query(Alert).filter(Alert.is_resolved.is_(False)).count() == 0


def test_a_change_near_no_weight_says_the_closest_or_not_on_the_list(client, items, device_headers):
    r = change(client, device_headers, -21.0, FULL - 21.0)
    assert r["alerted"] and r["lcd1"] == "2 ITEMS?" and r["lcd2"] == "-21.0 g TAKEN"      # 22.7 g: only close, so with a "?"
    assert "closest match" in r["guess"] and "1.7 g off" in r["guess"]
    r = change(client, device_headers, 21.0, FULL)
    assert not r["alerted"] and r["lcd1"] == "ALL BACK"                                 # whatever it was, the weight is right again
    r = change(client, device_headers, 21.0, FULL + 21.0)
    assert r["alerted"] and r["lcd1"] == "NOT ON THE LIST" and r["lcd2"] == "+21.0 g PUT IN"      # all seven were inside


def test_the_whole_bin_emptied_at_once_names_all(client, items, device_headers):
    r = change(client, device_headers, -FULL, 0.0)
    assert r["lcd1"] == "7 ITEMS" and "Battery" in r["guess"]


def test_put_back_is_named_after_a_restart_of_the_portal(client, items, device_headers):
    r = change(client, device_headers, 30.8, 30.8)                                      # the bin was empty, nothing remembered
    assert r["lcd1"] == "Battery" and r["lcd2"] == "+30.8 g IS BACK"


def test_lid_by_hand_is_an_alarm_until_it_is_closed(client, db, staff, items, device_headers, sent):
    r = lid(client, device_headers, True)
    assert r == {"alarm": True, "lcd1": "OPENED BY HAND", "lcd2": "CLOSE THE BIN"}
    lid(client, device_headers, True)                                                   # sent twice: one alarm, one notification
    assert [s for s, _ in alarms(sent)] == ["raised"]
    assert db.query(Notification).filter_by(user_id=staff.id, kind="BIN_OPENED").count() == 1
    sh = auth_headers(client, staff.email)
    assert len(client.get("/api/reusable/lid-alarms", headers=sh).json()) == 1          # a page opened now shows it too
    change(client, device_headers, -30.8, FULL - 30.8)
    assert alarms(sent)[-1][0] == "raised" and "Battery taken (-30.8 g)" in alarms(sent)[-1][1]
    r = lid(client, device_headers, False, now=FULL - 30.8)
    assert r["lcd1"] == "BIN CLOSED" and r["lcd2"] == "-30.8 g OUT"
    assert alarms(sent)[-1][0] == "cleared" and client.get("/api/reusable/lid-alarms", headers=sh).json() == []
    n = db.query(Notification).filter_by(user_id=staff.id, kind="BIN_CLOSED").one()
    assert "Battery taken" in n.body


def test_lid_opened_and_closed_with_nothing_missing(client, db, staff, items, device_headers, sent):
    lid(client, device_headers, True)
    change(client, device_headers, -8.8, FULL - 8.8)
    change(client, device_headers, 8.8, FULL)
    assert "put back" in alarms(sent)[-1][1]
    assert lid(client, device_headers, False)["lcd2"] == "NOTHING MISSING"
    lid(client, device_headers, True)                                                   # a second time is a new alarm
    assert alarms(sent)[-1][0] == "raised" and "put back" not in alarms(sent)[-1][1]


def test_closing_without_an_alarm_raises_nothing(client, db, items, device_headers, sent):
    lid(client, device_headers, False)
    assert alarms(sent) == [] and db.query(Notification).count() == 0


def test_the_alarm_is_for_staff_only_and_not_for_an_offline_bin(client, db, alice, staff, bin_node, items, device_headers):
    lid(client, device_headers, True)
    assert client.get("/api/reusable/lid-alarms", headers=auth_headers(client, alice.email)).status_code == 403
    db.refresh(bin_node)
    bin_node.last_seen_at = datetime.now(timezone.utc) - timedelta(hours=1)
    db.commit()
    assert client.get("/api/reusable/lid-alarms", headers=auth_headers(client, staff.email)).json() == []


def test_a_heartbeat_with_the_lid_closed_ends_a_forgotten_alarm(client, db, lab, bin_node, items, device_headers, sent):
    lid(client, device_headers, True)
    lab_code = lab.code
    r = client.post("/api/access/heartbeat", headers=device_headers, json={
        "device_uid": "REUSE_BIN_1", "lab_id": lab_code, "components": {"reusable_bin": True, "hx711": True, "lid_closed": False, "weight_g": FULL}})
    assert r.status_code == 200 and alarms(sent)[-1][0] == "raised"
    client.post("/api/access/heartbeat", headers=device_headers, json={
        "device_uid": "REUSE_BIN_1", "lab_id": lab_code, "components": {"reusable_bin": True, "hx711": True, "lid_closed": True, "weight_g": None}})
    assert alarms(sent)[-1][0] == "cleared"
    db.expire_all()
    assert bin_node.component_state["weight_g"] == FULL                                 # a moment of movement does not wipe the total
    client.post("/api/access/heartbeat", headers=device_headers, json={
        "device_uid": "REUSE_BIN_1", "lab_id": lab_code, "components": {"reusable_bin": True, "hx711": False, "lid_closed": True, "weight_g": None}})
    db.expire_all()
    assert bin_node.component_state["weight_g"] is None                                 # a broken scale does


def test_reconcile_says_when_the_scale_does_not_work(client, db, staff, lab, bin_node, items):
    sh = auth_headers(client, staff.email)
    assert client.get(f"/api/reusable/reconcile?lab_id={lab.id}", headers=sh).json()["scale_ok"] is True
    bin_node.component_state = {"reusable_bin": True, "hx711": False, "weight_g": None}
    db.commit()
    assert client.get(f"/api/reusable/reconcile?lab_id={lab.id}", headers=sh).json()["scale_ok"] is False


def test_scan_one_and_put_two_in_names_both(client, db, staff, items, device_headers):
    """Everything was taken out by hand; the ESP32 is scanned and a breadboard goes in with it."""
    change(client, device_headers, -FULL, 0.0)
    r = _return(client, device_headers, items["E1"].nfc_uid, 0.0, 44.0)
    assert r["recorded"] and r["lcd1"] == "ESP32+Breadboard" and r["lcd2"] == "2 ADDED +44.0 g"
    r = change(client, device_headers, 30.8, 74.8)                                      # the others are still known as out
    assert r["lcd1"] == "Battery"


def test_scan_of_a_loan_with_an_item_taken_by_hand(client, db, alice, staff, lab, items, device_headers):
    _inside(db, alice, lab)
    _done(client, device_headers, _take(client, db, alice, items["E1"]), FULL, FULL - 8.8)
    change(client, device_headers, -30.8, FULL - 39.6)                                  # the battery leaves by hand
    r = _return(client, device_headers, items["E1"].nfc_uid, FULL - 39.6, FULL)
    assert r["recorded"] and r["lcd1"] == "ESP32+Battery" and r["lcd2"] == "2 ADDED +39.6 g"
    db.expire_all()
    assert all(a.status == AssetStatus.AVAILABLE for a in db.query(Asset))


def test_scan_one_put_one_is_still_one(client, items, device_headers):
    change(client, device_headers, -FULL, 0.0)
    r = _return(client, device_headers, items["E1"].nfc_uid, 0.0, 8.8)
    assert r["recorded"] and r["lcd1"] == "ESP32 1" and r["lcd2"] == "+8.8 g IS BACK"


def test_asked_one_took_three(client, db, alice, lab, items, device_headers):
    """The owner's test of 30 Dec: one breadboard asked for, three items taken."""
    _inside(db, alice, lab)
    r = _done(client, device_headers, _take(client, db, alice, items["B3"]), FULL, round(FULL - 104.4, 1))
    assert r["lcd1"] == "TOOK 3, ASKED 1" and r["lcd2"] == "-104.4 g WRONG"


def test_a_late_scale_still_finds_the_extra_items(client, db, alice, lab, items, device_headers):
    _inside(db, alice, lab)
    r = _done(client, device_headers, _take(client, db, alice, items["B3"]), FULL, None)
    assert r["lcd2"] == "SCALE NOT READY"
    r = change(client, device_headers, -104.4, round(FULL - 104.4, 1))
    assert r["alerted"] and r["lcd1"] == "TOOK 3, ASKED 1" and r["lcd2"] == "-104.4 g WRONG"


def test_a_later_request_ends_the_wait_for_the_scale(client, db, alice, lab, items, device_headers):
    _inside(db, alice, lab)
    _done(client, device_headers, _take(client, db, alice, items["B3"]), FULL, None)
    _return(client, device_headers, items["B3"].nfc_uid, FULL - 35.2, FULL)
    r = change(client, device_headers, -30.8, FULL - 30.8)                              # somebody else's change
    assert r["lcd1"] == "Battery" and "without a request" in db.query(Alert).order_by(Alert.id.desc()).first().title


def test_a_late_scale_confirms_a_correct_take(client, db, alice, lab, items, device_headers):
    _inside(db, alice, lab)
    _done(client, device_headers, _take(client, db, alice, items["B3"]), FULL, None)
    r = change(client, device_headers, -35.2, round(FULL - 35.2, 1))
    assert not r["alerted"] and r["lcd2"] == "-35.2 g ENJOY!"
    assert not db.query(Alert).filter(Alert.title.like("%without a request%")).count()
    r = change(client, device_headers, -30.8, round(FULL - 66.0, 1))                    # only the first change belongs to the take
    assert r["alerted"] and r["lcd1"] == "Battery"


def test_no_weight_before_uses_the_last_total(client, db, alice, lab, items, device_headers):
    _inside(db, alice, lab)
    r = _done(client, device_headers, _take(client, db, alice, items["B3"]), None, round(FULL - 104.4, 1))
    assert r["lcd1"] == "TOOK 3, ASKED 1"


def test_steps_during_a_request_are_shown_without_an_alarm(client, db, staff, lab, items, device_headers):
    r = change(client, device_headers, -8.8, FULL - 8.8, in_request=True)
    assert r == {"alerted": False} and db.query(Alert).count() == 0 and db.query(Notification).count() == 0
    last = client.get(f"/api/reusable/reconcile?lab_id={lab.id}", headers=auth_headers(client, staff.email)).json()["last_change"]
    assert last["grams"] == -8.8 and last["text"].startswith("ESP32")


def test_every_display_text_fits(client, items, device_headers):
    out = [change(client, device_headers, -FULL, 0.0), change(client, device_headers, 44.0, 44.0), change(client, device_headers, 82.8, 126.8),
           lid(client, device_headers, True), lid(client, device_headers, False, now=-999.9)]
    assert all(len(r.get(k, "")) <= 16 for r in out for k in ("lcd1", "lcd2"))


# ----------------------------------------------- every change has an answer (owner's test, 30 Dec 2026, 19:44-19:47) ---
@pytest.fixture
def real(db, lab, bin_node):
    """The seven items with their weights of that evening; the mini breadboard was still listed as taken."""
    out = {}
    for i, (tag, name, mass) in enumerate((("B1", "Breadboard 1", 36.1), ("B2", "Breadboard 2", 33.1), ("B3", "Breadboard 3", 35.2),
                                           ("E1", "ESP32 1", 8.8), ("E2", "ESP32 2", 8.9), ("MB", "Mini-Breadboard", 13.9), ("BA", "Battery", 30.8))):
        out[tag] = Asset(asset_tag="R-" + tag, name=name, lab_id=lab.id, bin_item=True, unit_mass_g=mass, nfc_uid=f"04EF000000{i:02X}11",
                         status=AssetStatus.CHECKED_OUT if tag == "MB" else AssetStatus.AVAILABLE)
        db.add(out[tag])
    bin_node.component_state = {"reusable_bin": True, "hx711": True, "weight_g": 0.0}
    db.commit()
    return out


def test_one_item_in_and_out_again_with_all_others_outside(client, db, real, device_headers):
    r = change(client, device_headers, 33.4, 33.4)
    assert not r["alerted"] and r["lcd1"] == "Breadboard 2"
    r = change(client, device_headers, -33.4, 0.0)
    assert r["lcd1"] == "Breadboard 2" and r["lcd2"] == "-33.4 g TAKEN" and "Breadboard 2" in r["guess"]


def test_the_same_after_a_restart_of_the_portal(client, real, device_headers):
    from app.api.routes import reusable as rr
    change(client, device_headers, 33.4, 33.4)
    rr._held.clear()
    rr._by_hand.clear()
    assert change(client, device_headers, -33.4, 0.0)["lcd1"] == "Breadboard 2"


def test_the_whole_evening_is_explained(client, db, real, device_headers):
    from app.api.routes import reusable as rr
    def inside():
        return {k for k, a in real.items() if a.id in rr._held["REUSE_BIN_1"]}
    uid = {k: a.nfc_uid for k, a in real.items()}
    change(client, device_headers, 33.4, 33.4)
    change(client, device_headers, -33.4, 0.0)
    r = _return(client, device_headers, uid["B2"], 0.0, 69.3)
    assert r["recorded"] and r["lcd1"] == "2 x Breadboard" and len(inside()) == 2
    r = _return(client, device_headers, uid["E2"], 69.3, 113.7)
    assert r["recorded"] and r["lcd1"] == "ESP32+Breadboard" and inside() == {"B1", "B2", "B3", "E2"}
    r = _return(client, device_headers, uid["MB"], 113.4, 69.4)                          # scanned, but two others came out
    assert not r["recorded"] and r["lcd1"] == "ESP32+Breadboard" or r["lcd1"] == "Breadboard+ESP32"
    assert r["lcd2"] == "-44.0 g TAKEN" and len(inside()) == 2 and "E2" not in inside()
    assert _return(client, device_headers, uid["E2"], 69.5, 78.3)["recorded"]
    r = _return(client, device_headers, uid["E1"], 78.2, 127.6)                          # the other two went in, the ESP32 did not
    assert not r["recorded"] and r["lcd2"] == "+49.4 g PUT IN" and r["lcd1"] == "2 ITEMS"
    assert inside() == {"B1", "B2", "B3", "E2", "MB"}
    assert "Mini-Breadboard" in db.query(Alert).order_by(Alert.id.desc()).first().detail
    assert _return(client, device_headers, uid["BA"], 127.4, 158.1)["recorded"]
    r = change(client, device_headers, 8.4, 166.5)
    assert not r["alerted"] and r["lcd1"] == "ESP32 1" and r["lcd2"] == "+8.4 g IS BACK" and len(inside()) == 7


def test_an_exchange_is_named(client, items, device_headers):
    change(client, device_headers, -8.8, FULL - 8.8)
    r = change(client, device_headers, -26.4, round(FULL - 35.2, 1))                     # a breadboard out, the ESP32 in, at once
    assert r["alerted"] and "Breadboard 3 out and ESP32" in r["guess"]


def test_every_change_gets_an_answer(client, items, device_headers):
    """Any one, two or three items out and in again: always named, never "fits nothing"."""
    from itertools import combinations
    for k in (1, 2, 3):
        for c in combinations(items.values(), k):
            g = round(sum(a.unit_mass_g for a in c), 1)
            r = change(client, device_headers, -g, round(FULL - g, 1))
            assert r["lcd1"] != "NO REQUEST" and "?" not in r["lcd1"] and "closest" not in r["guess"], (g, r)
            r = change(client, device_headers, g, FULL)
            assert not r["alerted"], (g, r)
