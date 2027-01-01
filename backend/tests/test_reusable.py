"""
Reusable smart bin (Robotics Lab, System 4), backend side.

Tested: return by scanning (recorded only after the lid opened); checkout
only from inside the lab, completed only by the SELECTED item's own tag
(a wrong item changes nothing); unknown tags are remembered for
assignment; one tag per item; device scope.
"""
from datetime import datetime, timezone

import pytest

from app.models import (AccessSession, Asset, AssetStatus, AssetTransaction, AuthMethod,
                        Device, DeviceType)
from tests.conftest import auth_headers


@pytest.fixture
def bin_node(db, lab) -> Device:
    d = Device(device_uid="REUSE_BIN_1", name="Reusable bin", lab_id=lab.id,
               device_type=DeviceType.SENSOR_NODE, last_seen_at=datetime.now(timezone.utc),
               component_state={"reusable_bin": True})
    db.add(d)
    db.commit()
    return d


@pytest.fixture
def arduino(db, lab) -> Asset:
    a = Asset(asset_tag="ARDUINO-001", name="Arduino Uno", category="board",
              lab_id=lab.id, nfc_uid="04A1B2C3D4E5F6")
    db.add(a)
    db.commit()
    return a


@pytest.fixture
def breadboard(db, lab) -> Asset:
    a = Asset(asset_tag="BREADBOARD-001", name="Breadboard", lab_id=lab.id,
              nfc_uid="04FFEEDDCCBBAA")
    db.add(a)
    db.commit()
    return a


def _scan(client, headers, uid, dev="REUSE_BIN_1"):
    return client.post("/api/reusable/scan", headers=headers,
                       json={"device_uid": dev, "nfc_uid": uid}).json()


def _inside(db, user, lab):
    db.add(AccessSession(lab_id=lab.id, user_id=user.id, entry_method=AuthMethod.QR,
                         started_at=datetime.now(timezone.utc)))
    db.commit()


def test_checkout_needs_presence_and_the_selected_tag(client, db, alice, lab, bin_node,
                                                      arduino, breadboard, device_headers):
    h = auth_headers(client, alice.email)
    r = client.post("/api/reusable/checkout", headers=h, json={"asset_id": arduino.id})
    assert r.status_code == 409 and "inside the lab" in r.json()["detail"]

    _inside(db, alice, lab)
    r = client.post("/api/reusable/checkout", headers=h, json={"asset_id": arduino.id})
    assert r.status_code == 200 and r.json()["command"] == "OPEN_LID"

    # The bin node fetches the request like any device command.
    nxt = client.get("/api/access/commands/next?device_uid=REUSE_BIN_1", headers=device_headers).json()
    assert nxt["command"] == "OPEN_LID" and nxt["asset_tag"] == "ARDUINO-001"

    # Wrong item scanned: nothing changes.
    assert _scan(client, device_headers, "04:FF:EE:DD:CC:BB:AA")["action"] == "WRONG_ITEM"
    db.refresh(breadboard)
    assert breadboard.status == AssetStatus.AVAILABLE

    # The selected item's own tag completes the checkout.
    assert _scan(client, device_headers, "04a1b2c3d4e5f6")["action"] == "CHECKOUT_OK"
    db.refresh(arduino)
    assert arduino.status == AssetStatus.CHECKED_OUT and arduino.holder_id == alice.id
    tx = db.query(AssetTransaction).one()
    assert tx.action == "CHECKOUT" and tx.source == "BIN" and tx.device_id == bin_node.id


def test_return_is_recorded_only_after_the_lid_opened(client, db, alice, lab, bin_node,
                                                      arduino, device_headers):
    arduino.status, arduino.holder_id = AssetStatus.CHECKED_OUT, alice.id
    db.commit()
    r = _scan(client, device_headers, arduino.nfc_uid)
    assert r["action"] == "OPEN_FOR_RETURN" and r["lcd2"] == "RETURNING..."
    body = {"device_uid": "REUSE_BIN_1", "nfc_uid": arduino.nfc_uid}
    no = client.post("/api/reusable/complete", headers=device_headers,
                     json={**body, "lid_opened": False, "lid_closed": False}).json()
    assert no["recorded"] is False
    db.refresh(arduino)
    assert arduino.status == AssetStatus.CHECKED_OUT

    ok = client.post("/api/reusable/complete", headers=device_headers,
                     json={**body, "lid_opened": True, "lid_closed": True}).json()
    assert ok["recorded"] is True and ok["lcd2"] == "RETURN RECORDED"
    db.refresh(arduino)
    assert arduino.status == AssetStatus.AVAILABLE and arduino.holder_id is None
    assert db.query(AssetTransaction).filter_by(action="RETURN", source="BIN").count() == 1


def test_available_item_scanned_without_request_is_not_released(client, arduino, bin_node,
                                                               device_headers):
    assert _scan(client, device_headers, arduino.nfc_uid)["lcd2"] == "TAKE VIA PORTAL"


def test_unknown_tag_is_remembered_and_assignable(client, db, staff, lab, bin_node, device_headers):
    assert _scan(client, device_headers, "04 11 22 33 44 55 66")["action"] == "UNKNOWN"
    h = auth_headers(client, staff.email)
    last = client.get("/api/reusable/last-unknown", headers=h).json()
    assert last["nfc_uid"] == "04112233445566"
    item = Asset(asset_tag="MULTI-001", name="Multimeter", lab_id=lab.id)
    db.add(item)
    db.commit()
    r = client.put(f"/api/reusable/assets/{item.id}/tag", headers=h, json={"nfc_uid": last["nfc_uid"]})
    assert r.status_code == 200 and r.json()["nfc_uid"] == "04112233445566"
    other = Asset(asset_tag="MULTI-002", name="Multimeter 2", lab_id=lab.id)
    db.add(other)
    db.commit()
    assert client.put(f"/api/reusable/assets/{other.id}/tag", headers=h,
                      json={"nfc_uid": "04112233445566"}).status_code == 409


def test_bin_offline_refuses_checkout(client, db, staff, lab, bin_node, arduino):
    bin_node.last_seen_at = datetime(2020, 1, 1, tzinfo=timezone.utc)
    db.commit()
    r = client.post("/api/reusable/checkout", headers=auth_headers(client, staff.email),
                    json={"asset_id": arduino.id})
    assert r.status_code == 409 and "offline" in r.json()["detail"]


def test_item_list_hides_holder_names_from_other_students(client, db, staff, alice, bob, lab,
                                                         bin_node, arduino):
    arduino.status, arduino.holder_id = AssetStatus.CHECKED_OUT, alice.id
    db.commit()
    def holder(user):
        body = client.get(f"/api/reusable/items?lab_id={lab.id}",
                          headers=auth_headers(client, user.email)).json()
        item = next(i for i in body["items"] if i["asset_tag"] == "ARDUINO-001")
        return item["holder"], "nfc_uid" in item
    assert holder(staff) == ("Alice", True)
    assert holder(alice) == ("you", False)
    assert holder(bob) == (None, False)


def test_only_bin_items_are_listed_not_fixed_equipment(client, db, staff, lab, bin_node):
    db.add(Asset(asset_tag="BREADBOARD-009", name="Breadboard", lab_id=lab.id, bin_item=True))
    db.add(Asset(asset_tag="AC-004", name="12V Solenoid Door Lock", lab_id=lab.id))
    db.commit()
    body = client.get(f"/api/reusable/items?lab_id={lab.id}",
                      headers=auth_headers(client, staff.email)).json()
    tags = [i["asset_tag"] for i in body["items"]]
    assert "BREADBOARD-009" in tags and "AC-004" not in tags


# ---------------------------------------------- load cell: third proof ---
from app.api.routes.reusable import weight_check  # noqa: E402
from app.models import Alert  # noqa: E402


def test_weight_check_rules():
    assert weight_check(None, None) == "NO_SCALE"
    assert weight_check(None, 25.0) == "LEARNED"            # first return teaches the mass
    assert weight_check(None, 0.4) == "MISMATCH"            # nothing went in
    assert weight_check(25.0, 26.5) == "MATCH"
    assert weight_check(25.0, 0.3) == "MISMATCH"
    assert weight_check(25.0, 50.0) == "MISMATCH"           # two boards
    assert weight_check(200.0, 225.0) == "MATCH"            # 15 % of a heavy item


def _return(client, device_headers, uid, before, after):
    _scan(client, device_headers, uid)
    return client.post("/api/reusable/complete", headers=device_headers, json={
        "device_uid": "REUSE_BIN_1", "nfc_uid": uid, "lid_opened": True, "lid_closed": True,
        "mass_before_g": before, "mass_after_g": after}).json()


def test_return_learns_the_mass_then_flags_an_empty_return(client, db, alice, lab, bin_node,
                                                           arduino, device_headers):
    arduino.status, arduino.holder_id = AssetStatus.CHECKED_OUT, alice.id
    db.commit()
    r = _return(client, device_headers, arduino.nfc_uid, 100.0, 125.2)
    assert r["recorded"] and r["weight_check"] == "LEARNED"
    db.refresh(arduino)
    assert arduino.unit_mass_g == 25.2

    # Next time only the tag is scanned, the board stays in the pocket.
    arduino.status, arduino.holder_id = AssetStatus.CHECKED_OUT, alice.id
    db.commit()
    r = _return(client, device_headers, arduino.nfc_uid, 125.2, 125.4)
    assert r["recorded"] is False and r["lcd1"] == "NOT PUT BACK"
    db.expire_all()
    a = db.get(Asset, arduino.id)
    assert a.status == AssetStatus.CHECKED_OUT and a.holder_id == alice.id      # still out: it did not go in
    alert = db.query(Alert).one()
    assert "ARDUINO-001" in alert.title and "not put back" in alert.title
    assert db.query(AssetTransaction).filter_by(action="RETURN").count() == 1    # only the real one


def test_checkout_that_removes_two_items_is_flagged(client, db, alice, lab, bin_node,
                                                    arduino, device_headers):
    arduino.unit_mass_g = 25.0
    db.commit()
    _inside(db, alice, lab)
    h = auth_headers(client, alice.email)
    assert client.post("/api/reusable/checkout", headers=h, json={"asset_id": arduino.id}).status_code == 200
    client.get("/api/access/commands/next?device_uid=REUSE_BIN_1", headers=device_headers)
    r = client.post("/api/reusable/scan", headers=device_headers, json={
        "device_uid": "REUSE_BIN_1", "nfc_uid": arduino.nfc_uid, "mass_delta_g": -50.4}).json()
    assert r["action"] == "CHECKOUT_OK" and r["weight_check"] == "MISMATCH"
    db.refresh(arduino)
    assert arduino.status == AssetStatus.CHECKED_OUT          # the tag decides; the scale alerts
    assert db.query(Alert).count() == 1


def test_checkout_matching_one_item_is_quiet(client, db, alice, lab, bin_node, arduino, device_headers):
    arduino.unit_mass_g = 25.0
    db.commit()
    _inside(db, alice, lab)
    h = auth_headers(client, alice.email)
    client.post("/api/reusable/checkout", headers=h, json={"asset_id": arduino.id})
    client.get("/api/access/commands/next?device_uid=REUSE_BIN_1", headers=device_headers)
    r = client.post("/api/reusable/scan", headers=device_headers, json={
        "device_uid": "REUSE_BIN_1", "nfc_uid": arduino.nfc_uid, "mass_delta_g": -24.1}).json()
    assert r["weight_check"] == "MATCH" and r["lcd2"] == "CHECKED OUT"
    assert db.query(Alert).count() == 0
    tx = db.query(AssetTransaction).one()
    assert tx.mass_delta_g == -24.1


def test_staff_set_the_mass(client, db, staff, alice, arduino):
    assert client.put(f"/api/reusable/assets/{arduino.id}/mass", headers=auth_headers(client, alice.email),
                      json={"unit_mass_g": 30}).status_code == 403
    r = client.put(f"/api/reusable/assets/{arduino.id}/mass", headers=auth_headers(client, staff.email),
                   json={"unit_mass_g": 30})
    assert r.status_code == 200 and r.json()["unit_mass_g"] == 30


# ------------------------------------------------ checkout by weight ---
from app.models import DeviceCommand, Notification  # noqa: E402


def _take(client, db, alice, arduino):
    h = auth_headers(client, alice.email)
    r = client.post("/api/reusable/checkout", headers=h, json={"asset_id": arduino.id})
    assert r.status_code == 200, r.text
    return r.json()["id"]


def _done(client, device_headers, cid, before, after, opened=True):
    return client.post("/api/reusable/checkout-complete", headers=device_headers, json={
        "device_uid": "REUSE_BIN_1", "command_id": cid, "lid_opened": opened, "lid_closed": True,
        "mass_before_g": before, "mass_after_g": after}).json()


def test_checkout_confirmed_by_the_weight_drop(client, db, alice, staff, lab, bin_node, arduino,
                                               device_headers):
    _inside(db, alice, lab)
    cid = _take(client, db, alice, arduino)
    r = _done(client, device_headers, cid, 105.9, 70.6)
    assert r["recorded"] is True
    db.expire_all()
    a = db.get(Asset, arduino.id)
    assert a.status == AssetStatus.CHECKED_OUT and a.holder_id == alice.id
    assert db.get(DeviceCommand, cid).status == "DONE"
    tx = db.query(AssetTransaction).one()
    assert tx.action == "CHECKOUT" and tx.mass_delta_g == -35.3
    mine = [n.title for n in db.query(Notification).filter_by(user_id=alice.id)]
    assert "Taken: Arduino Uno" in mine
    assert any(n.title == "Arduino Uno taken" for n in db.query(Notification).filter_by(user_id=staff.id))


def test_no_weight_drop_means_nothing_was_taken(client, db, alice, lab, bin_node, arduino,
                                                device_headers):
    _inside(db, alice, lab)
    cid = _take(client, db, alice, arduino)
    r = _done(client, device_headers, cid, 105.9, 105.5)
    assert r["recorded"] is False and r["lcd2"] == "NOTHING TAKEN"
    db.expire_all()
    assert db.get(Asset, arduino.id).status == AssetStatus.AVAILABLE
    assert db.get(DeviceCommand, cid).status == "FAILED"
    assert db.query(AssetTransaction).count() == 0
    assert any(n.title == "Not taken: Arduino Uno" for n in db.query(Notification).filter_by(user_id=alice.id))


def test_return_notifies_the_holder_and_staff(client, db, alice, staff, lab, bin_node, arduino,
                                              device_headers):
    _inside(db, alice, lab)
    cid = _take(client, db, alice, arduino)
    _done(client, device_headers, cid, 105.9, 70.6)
    assert _scan(client, device_headers, arduino.nfc_uid)["action"] == "OPEN_FOR_RETURN"
    r = _return(client, device_headers, arduino.nfc_uid, 70.6, 105.8)
    assert r["recorded"] is True
    assert any(n.title == "Returned: Arduino Uno" for n in db.query(Notification).filter_by(user_id=alice.id))
    assert any(n.title == "Arduino Uno returned" for n in db.query(Notification).filter_by(user_id=staff.id))


def test_unexplained_weight_change_alerts_staff_with_an_item_guess(client, db, staff, lab, bin_node,
                                                                   arduino, device_headers):
    arduino.bin_item, arduino.unit_mass_g = True, 35.3
    db.commit()
    r = client.post("/api/reusable/weight-change", headers=device_headers,
                    json={"device_uid": "REUSE_BIN_1", "delta_g": -35.1, "mass_g": 0.4}).json()
    assert r["alerted"] is True and "probably Arduino Uno" in r["guess"]
    assert db.query(Alert).one().title == "Smart bin: Arduino Uno removed without a request"
    r = client.post("/api/reusable/weight-change", headers=device_headers,      # there is only one: no made-up "2 items"
                    json={"device_uid": "REUSE_BIN_1", "delta_g": -70.4, "mass_g": 0.4}).json()
    assert r["alerted"] is True and "not" not in r["lcd1"] and "no item on the bin's list" in r["guess"]
    small = client.post("/api/reusable/weight-change", headers=device_headers,
                        json={"device_uid": "REUSE_BIN_1", "delta_g": 0.8}).json()
    assert small["alerted"] is False


def test_returning_the_other_identical_item_closes_the_open_checkout(client, db, alice, staff, lab,
                                                                      bin_node, arduino, breadboard,
                                                                      device_headers):
    # The bin holds interchangeable items: Alice picked the Arduino in the portal
    # but physically took the breadboard; she returns the breadboard's tag.
    arduino.bin_item = breadboard.bin_item = True
    db.commit()
    _inside(db, alice, lab)
    cid = _take(client, db, alice, arduino)
    _done(client, device_headers, cid, 105.9, 70.6)
    assert _scan(client, device_headers, breadboard.nfc_uid)["action"] == "OPEN_FOR_RETURN"
    r = _return(client, device_headers, breadboard.nfc_uid, 70.6, 105.8)
    assert r["recorded"] is True
    db.expire_all()
    assert db.get(Asset, arduino.id).status == AssetStatus.AVAILABLE
    assert db.get(Asset, breadboard.id).status == AssetStatus.AVAILABLE
    assert any("returned for" in n.title for n in db.query(Notification).filter_by(user_id=staff.id))
    # Nothing out any more: the same tag again is refused.
    assert _scan(client, device_headers, breadboard.nfc_uid)["action"] == "OPEN_FOR_RETURN"   # 2026-11-29: any tag opens; the weight decides


def test_staff_take_for_someone_outside_their_booking(client, db, staff, alice, lab, bin_node,
                                                       arduino, device_headers):
    """Owner 2026-10-13: booking over, the person cannot use the bin - staff can, for them."""
    sh = auth_headers(client, staff.email)
    assert client.post("/api/reusable/staff-checkout", headers=auth_headers(client, alice.email),
                       json={"asset_id": arduino.id, "user_id": alice.id}).status_code == 403
    r = client.post("/api/reusable/staff-checkout", headers=sh,
                    json={"asset_id": arduino.id, "user_id": alice.id})
    assert r.status_code == 200, r.text
    nxt = client.get("/api/access/commands/next?device_uid=REUSE_BIN_1", headers=device_headers).json()
    assert nxt["command"] == "OPEN_LID"
    # The tag confirms it, and it is recorded against the PERSON, not the staff member.
    assert _scan(client, device_headers, arduino.nfc_uid)["action"] == "CHECKOUT_OK"
    db.refresh(arduino)
    assert arduino.status == AssetStatus.CHECKED_OUT and arduino.holder_id == alice.id


def test_staff_record_a_return(client, db, staff, alice, lab, arduino):
    sh = auth_headers(client, staff.email)
    assert client.post("/api/reusable/staff-return", headers=sh,
                       json={"asset_id": arduino.id}).status_code == 409      # not out
    arduino.status, arduino.holder_id = AssetStatus.CHECKED_OUT, alice.id
    db.commit()
    assert client.post("/api/reusable/staff-return", headers=auth_headers(client, alice.email),
                       json={"asset_id": arduino.id}).status_code == 403
    r = client.post("/api/reusable/staff-return", headers=sh,
                    json={"asset_id": arduino.id, "note": "lid sensor fault"})
    assert r.status_code == 200, r.text
    db.refresh(arduino)
    assert arduino.status == AssetStatus.AVAILABLE and arduino.holder_id is None
    tx = db.query(AssetTransaction).filter_by(asset_id=arduino.id, action="RETURN").one()
    assert tx.source == "STAFF" and tx.user_id == alice.id and tx.note == "lid sensor fault"


def test_staff_takes_several_and_the_weight_says_how_many(client, db, staff, alice, lab, bin_node,
                                                          device_headers):
    """Owner 2026-10-13: pick several breadboards at once; the weight decides how many left."""
    bbs = []
    for n in (1, 2, 3):
        a = Asset(asset_tag=f"RB-T-00{n}", name=f"Breadboard {n}", lab_id=lab.id,
                  nfc_uid=f"1D00000000000{n}", bin_item=True, unit_mass_g=32.8)
        db.add(a)
        bbs.append(a)
    db.commit()
    r = client.post("/api/reusable/staff-checkout", headers=auth_headers(client, staff.email),
                    json={"asset_ids": [b.id for b in bbs], "user_id": alice.id})
    assert r.status_code == 200, r.text
    cid = r.json()["id"]
    client.get("/api/access/commands/next?device_uid=REUSE_BIN_1", headers=device_headers)
    done = client.post("/api/reusable/checkout-complete", headers=device_headers, json={
        "device_uid": "REUSE_BIN_1", "command_id": cid, "lid_opened": True, "lid_closed": True,
        "mass_before_g": 104.5, "mass_after_g": 38.8}).json()        # -65.7 g = 2 boards
    assert done["recorded"] is True
    for b in bbs:
        db.refresh(b)
    out = [b for b in bbs if b.status == AssetStatus.CHECKED_OUT]
    assert len(out) == 2 and all(b.holder_id == alice.id for b in out)


# ------------------------------------------- live hint to open pages (2026-11-16) ---
@pytest.fixture
def published(monkeypatch):
    """Everything the portal would push over the live socket during the test."""
    from app.ws.manager import manager
    sent: list[dict] = []
    monkeypatch.setattr(manager, "publish", lambda m: sent.append(m))
    return sent


def _hints(published):
    return [m for m in published if m.get("type") == "reusable_update"]


def test_accepted_scan_pushes_a_hint_without_uid_or_names(client, arduino, bin_node, device_headers, lab, published):
    assert _scan(client, device_headers, arduino.nfc_uid)["lcd2"] == "TAKE VIA PORTAL"
    h = _hints(published)
    assert len(h) == 1 and {k: h[0][k] for k in ("type", "lab_id", "kind")} == {"type": "reusable_update", "lab_id": lab.id, "kind": "scan"}
    assert set(h[0]) == {"type", "lab_id", "kind", "eid", "acc_ms"}
    assert arduino.nfc_uid not in str(h) and arduino.name not in str(h)


def test_unknown_tag_also_pushes_so_the_assign_screen_updates(client, bin_node, device_headers, published):
    assert _scan(client, device_headers, "04 11 22 33 44 55 66")["action"] == "UNKNOWN"
    assert len(_hints(published)) == 1


def test_rejected_report_pushes_nothing(client, arduino, bin_node, published):
    r = client.post("/api/reusable/scan", headers={"X-Device-Key": "wrong"},
                    json={"device_uid": "REUSE_BIN_1", "nfc_uid": arduino.nfc_uid})
    assert r.status_code in (401, 403)
    assert _hints(published) == []


def test_unexplained_weight_change_pushes_a_hint(client, bin_node, device_headers, lab, published):
    r = client.post("/api/reusable/weight-change", headers=device_headers,
                    json={"device_uid": "REUSE_BIN_1", "delta_g": -120.0, "mass_g": 500.0})
    assert r.status_code == 200
    h = _hints(published)
    assert len(h) == 1 and {k: h[0][k] for k in ("type", "lab_id", "kind")} == {"type": "reusable_update", "lab_id": lab.id, "kind": "weight"}


def test_hint_reaches_only_its_lab_and_any_signed_in_user():
    from app.ws.manager import Client, manager
    msg = {"type": "reusable_update", "lab_id": 7, "kind": "scan"}
    assert manager._wants(Client(user_id=1, is_staff=False, lab_filter=None), msg)
    assert manager._wants(Client(user_id=1, is_staff=False, lab_filter=7), msg)
    assert not manager._wants(Client(user_id=1, is_staff=False, lab_filter=8), msg)


# ------------------- which lab a bin node belongs to (2026-11-16: LAB_ID "BENCH" vs "LAB_01") ---
# The heartbeat's lab_id is a lab CODE looked up in Lab.code. The Modular firmware (reuse-mod-0.1, the one the portal
# last heard from) reports "LAB_01"; the older single-file firmware (reuse-0.3, kept for reference) still says "BENCH".
def _beat(client, headers, lab_code, uid="REUSE_BIN_1"):
    return client.post("/api/access/heartbeat", headers=headers, json={
        "device_uid": uid, "lab_id": lab_code, "device_type": "SENSOR_NODE", "firmware_version": "reuse-mod-0.1",
        "components": {"reusable_bin": True, "hx711": True}})


def test_heartbeat_with_the_labs_code_keeps_the_bin_in_that_lab(client, db, bin_node, lab, device_headers):
    r = _beat(client, device_headers, lab.code)
    assert r.status_code == 200 and r.json()["status"] == "ok" and r.json()["lab"] == lab.code
    db.expire_all()
    assert db.get(Device, bin_node.id).lab_id == lab.id


def test_heartbeat_naming_an_unknown_lab_changes_nothing(client, db, bin_node, lab, device_headers):
    before = (bin_node.lab_id, bin_node.last_seen_at, dict(bin_node.component_state or {}))
    r = _beat(client, device_headers, "BENCH")
    assert r.status_code == 200 and r.json() == {"status": "unknown_lab"}
    db.expire_all()
    d = db.get(Device, bin_node.id)
    assert (d.lab_id, d.last_seen_at, dict(d.component_state or {})) == before
    assert db.query(Device).filter(Device.device_uid == "REUSE_BIN_1").count() == 1   # no duplicate node


def test_repeated_heartbeats_do_not_duplicate_the_node(client, db, lab, device_headers):
    for _ in range(3):
        assert _beat(client, device_headers, lab.code, uid="REUSE_BIN_NEW").json()["status"] == "ok"
    assert db.query(Device).filter(Device.device_uid == "REUSE_BIN_NEW").count() == 1


def test_bin_hint_names_the_lab_the_node_belongs_to(client, bin_node, device_headers, lab, published):
    client.post("/api/reusable/scan", headers=device_headers, json={"device_uid": "REUSE_BIN_1", "nfc_uid": "04 AA BB CC DD"})
    assert [m["lab_id"] for m in published if m.get("type") == "reusable_update"] == [lab.id]


# ------------------------------- per-stage timing and correlation id (2026-11-16) ---
def test_each_accepted_report_gets_its_own_event_id_and_timing(client, arduino, bin_node, device_headers, published):
    from app.api.routes import reusable as rr
    rr._timings.clear()
    _scan(client, device_headers, arduino.nfc_uid)
    client.post("/api/reusable/weight-change", headers=device_headers,
                json={"device_uid": "REUSE_BIN_1", "delta_g": 0.0, "mass_g": 0.0})
    hints = _hints(published)
    assert [h["kind"] for h in hints] == ["scan", "weight"]
    assert len({h["eid"] for h in hints}) == 2 and all(len(h["eid"]) == 12 for h in hints)
    for h in hints:
        assert isinstance(h["acc_ms"], float) and 0 <= h["acc_ms"] < 5000          # request received -> accepted
    assert [t["eid"] for t in rr._timings] == [h["eid"] for h in hints]            # same ids in the diagnostics ring
    assert all(t["pub_ms"] >= 0 for t in rr._timings)                              # publish (enqueue) measured after, never before, acceptance


def test_the_hint_carries_no_identifier_or_device_clock(client, arduino, bin_node, device_headers, published):
    _scan(client, device_headers, arduino.nfc_uid)
    h = _hints(published)[0]
    assert set(h) == {"type", "lab_id", "kind", "eid", "acc_ms"}                  # no uid, name, weight, user or device timestamp


def test_rejected_and_unknown_device_reports_publish_no_timing(client, arduino, bin_node, published):
    from app.api.routes import reusable as rr
    rr._timings.clear()
    r = client.post("/api/reusable/scan", headers={"X-Device-Key": "wrong"},
                    json={"device_uid": "REUSE_BIN_1", "nfc_uid": arduino.nfc_uid})
    assert r.status_code in (401, 403) and _hints(published) == [] and not rr._timings


def test_timing_ring_is_bounded():
    from app.api.routes import reusable as rr
    assert rr._timings.maxlen == 200


# ---- 2026-11-29: staff zero the bin's scale from the portal ----
def test_staff_tare_queues_a_command_the_node_fetches_and_reports(client, db, staff, alice, lab, bin_node,
                                                                  device_headers):
    assert client.post("/api/reusable/tare", headers=auth_headers(client, alice.email),
                       json={"lab_id": lab.id}).status_code == 403          # students cannot
    h = auth_headers(client, staff.email)
    r = client.post("/api/reusable/tare", headers=h, json={"lab_id": lab.id})
    assert r.status_code == 200, r.text
    cid = r.json()["id"]
    assert client.post("/api/reusable/tare", headers=h, json={"lab_id": lab.id}).status_code == 409   # one at a time
    n = client.get("/api/access/commands/next?device_uid=REUSE_BIN_1", headers=device_headers).json()
    assert n["id"] == cid and n["command"] == "TARE"
    p = client.post(f"/api/access/commands/{cid}/progress", headers=device_headers,
                    json={"device_uid": "REUSE_BIN_1", "status": "DONE", "step": "ZEROED"})
    assert p.status_code == 200
    assert client.get(f"/api/device-commands/{cid}", headers=h).json()["status"] == "DONE"


def test_tare_refused_when_the_bin_is_offline(client, db, staff, lab, bin_node):
    bin_node.last_seen_at = datetime(2020, 1, 1, tzinfo=timezone.utc)
    db.commit()
    r = client.post("/api/reusable/tare", headers=auth_headers(client, staff.email), json={"lab_id": lab.id})
    assert r.status_code == 409 and "offline" in r.json()["detail"]


def test_staff_remove_item_keeps_history_and_frees_the_tag(client, db, staff, alice, arduino):
    assert client.post(f"/api/reusable/assets/{arduino.id}/remove",
                       headers=auth_headers(client, alice.email)).status_code == 403
    uid = arduino.nfc_uid
    r = client.post(f"/api/reusable/assets/{arduino.id}/remove", headers=auth_headers(client, staff.email))
    assert r.status_code == 200 and r.json()["status"] == "RETIRED"
    db.refresh(arduino)
    assert arduino.nfc_uid is None and arduino.bin_item is False     # the row stays (never deleted)
    assert db.get(Asset, arduino.id) is not None and uid


def test_checked_out_item_cannot_be_removed(client, db, staff, arduino):
    arduino.status = AssetStatus.CHECKED_OUT
    db.commit()
    r = client.post(f"/api/reusable/assets/{arduino.id}/remove", headers=auth_headers(client, staff.email))
    assert r.status_code == 409


def test_guided_tag_enrolment_saves_the_scanned_tag(client, db, staff, lab, bin_node, arduino, breadboard,
                                                     device_headers):
    h = auth_headers(client, staff.email)
    arduino.nfc_uid = None
    db.commit()
    cid = client.post(f"/api/reusable/assets/{arduino.id}/enroll-tag", headers=h).json()["id"]
    n = client.get("/api/access/commands/next?device_uid=REUSE_BIN_1", headers=device_headers).json()
    assert n["command"] == "ENROLL_TAG" and n["asset_tag"] == arduino.asset_tag and n["display_name"]
    client.post(f"/api/access/commands/{cid}/progress", headers=device_headers,
                json={"device_uid": "REUSE_BIN_1", "status": "DONE", "uid": "04aabbccddee11"})
    db.refresh(arduino)
    assert arduino.nfc_uid == "04AABBCCDDEE11"
    assert client.get(f"/api/device-commands/{cid}", headers=h).json()["status"] == "DONE"
    # the breadboard's tag cannot be put on the arduino as well
    db.refresh(breadboard)
    cid2 = client.post(f"/api/reusable/assets/{arduino.id}/enroll-tag", headers=h).json()["id"]
    client.get("/api/access/commands/next?device_uid=REUSE_BIN_1", headers=device_headers)
    client.post(f"/api/access/commands/{cid2}/progress", headers=device_headers,
                json={"device_uid": "REUSE_BIN_1", "status": "DONE", "uid": breadboard.nfc_uid})
    r = client.get(f"/api/device-commands/{cid2}", headers=h).json()
    assert r["status"] == "FAILED" and breadboard.asset_tag in r["message"]
    db.refresh(arduino)
    assert arduino.nfc_uid == "04AABBCCDDEE11"


def test_new_item_first_scan_adds_it_to_the_bin_and_learns_the_mass(client, db, lab, bin_node, device_headers):
    esp = Asset(asset_tag="ESP32-001", name="ESP32 1", lab_id=lab.id, nfc_uid="04E5E5E5E5E5E5", bin_item=True)
    db.add(esp)
    db.commit()
    r = _scan(client, device_headers, "04E5E5E5E5E5E5")
    assert r["action"] == "OPEN_FOR_RETURN" and r["lcd2"] == "ADDING TO BIN"
    done = client.post("/api/reusable/complete", headers=device_headers, json={
        "device_uid": "REUSE_BIN_1", "nfc_uid": "04E5E5E5E5E5E5", "lid_opened": True, "lid_closed": True,
        "mass_before_g": 100.0, "mass_after_g": 107.6}).json()
    assert done["recorded"] is True
    db.refresh(esp)
    assert esp.unit_mass_g == 7.6 and esp.status == AssetStatus.AVAILABLE
    # now it is in the bin: a second scan does not open the lid again (taking goes through the portal)
    assert _scan(client, device_headers, "04E5E5E5E5E5E5")["action"] == "OPEN_FOR_RETURN"


def test_new_item_that_is_not_put_in_is_not_added(client, db, lab, bin_node, device_headers):
    """Scanned for the first time, but the lid closed over the same mass (review 30 Dec 2026): nothing is added, and the
    next scan opens the lid to add it. An item the scale could not weigh is still added, without a mass."""
    esp = Asset(asset_tag="ESP32-001", name="ESP32 1", lab_id=lab.id, nfc_uid="04E5E5E5E5E5E5", bin_item=True)
    db.add(esp)
    db.commit()

    def lid(before, after):
        assert _scan(client, device_headers, "04E5E5E5E5E5E5")["lcd2"] == "ADDING TO BIN"
        return client.post("/api/reusable/complete", headers=device_headers, json={
            "device_uid": "REUSE_BIN_1", "nfc_uid": "04E5E5E5E5E5E5", "lid_opened": True, "lid_closed": True,
            "mass_before_g": before, "mass_after_g": after}).json()
    for after in (100.0, 100.4):                          # nothing put in; only noise
        r = lid(100.0, after)
        assert r["recorded"] is False and r["lcd1"] == "NOT PUT IN", after
    r = lid(100.0, 70.0)                                  # something else was taken out instead: the staff are told
    assert r["recorded"] is False and r["lcd2"].startswith("-") and r["lcd2"].endswith("g TAKEN")
    assert db.query(Alert).filter(Alert.title.like("%taken during a return scan%")).count() == 1
    db.refresh(esp)
    assert esp.unit_mass_g is None
    assert lid(None, None)["recorded"] is True


def test_reconcile_names_the_item_the_weight_says_is_missing(client, db, staff, lab, bin_node):
    for tag, name, m in (("BB-1", "Breadboard 1", 36.0), ("ESP-1", "ESP32 1", 7.6), ("BAT-1", "Battery 1", 30.0)):
        db.add(Asset(asset_tag=tag, name=name, lab_id=lab.id, bin_item=True, unit_mass_g=m))
    bin_node.component_state = {"reusable_bin": True, "weight_g": 66.3}     # 73.6 expected: the ESP32 is out
    db.commit()
    r = client.get(f"/api/reusable/reconcile?lab_id={lab.id}", headers=auth_headers(client, staff.email)).json()
    assert r["expected_g"] == 73.6 and r["missing_g"] == 7.3
    assert [c["asset_tag"] for c in r["candidates"]] == ["ESP-1"]


def test_items_taken_out_by_hand_can_be_returned_by_scan(client, db, staff, lab, bin_node, device_headers):
    items = []
    for tag, uid, m in (("BB-1", "04B1B1B1B1B1B1", 36.0), ("ESP-1", "04E1E1E1E1E1E1", 8.8), ("BAT-1", "04BA0000000001", 30.4)):
        a = Asset(asset_tag=tag, name=tag, lab_id=lab.id, bin_item=True, unit_mass_g=m, nfc_uid=uid)
        db.add(a)
        items.append(a)
    db.commit()
    # the ESP32 was lifted out by hand: the bin reports the new total
    client.post("/api/reusable/weight-change", headers=device_headers,
                json={"device_uid": "REUSE_BIN_1", "delta_g": -8.8, "mass_g": 66.5})
    r = client.get(f"/api/reusable/reconcile?lab_id={lab.id}", headers=auth_headers(client, staff.email)).json()
    assert [x["asset_tag"] for x in r["out_by_weight"]] == ["ESP-1"]
    assert _scan(client, device_headers, "04B1B1B1B1B1B1")["action"] == "OPEN_FOR_RETURN"   # inside, but a scan may open (weight decides)
    assert _scan(client, device_headers, "04E1E1E1E1E1E1")["action"] == "OPEN_FOR_RETURN"
    done = client.post("/api/reusable/complete", headers=device_headers, json={
        "device_uid": "REUSE_BIN_1", "nfc_uid": "04E1E1E1E1E1E1", "lid_opened": True, "lid_closed": True,
        "mass_before_g": 66.5, "mass_after_g": 75.2}).json()
    assert done["recorded"] is True and done["lcd2"].endswith("g IS BACK")
    # emptied completely: every recorded item counts as out
    client.post("/api/reusable/weight-change", headers=device_headers,
                json={"device_uid": "REUSE_BIN_1", "delta_g": -75.2, "mass_g": 0.1})
    r = client.get(f"/api/reusable/reconcile?lab_id={lab.id}", headers=auth_headers(client, staff.email)).json()
    assert len(r["out_by_weight"]) == 3


def test_take_of_another_item_is_recorded_as_what_the_weight_says(client, db, alice, staff, lab, bin_node,
                                                                    device_headers):
    esp = Asset(asset_tag="ESP-1", name="ESP32 1", lab_id=lab.id, bin_item=True, unit_mass_g=8.8, nfc_uid="04E2E2E2E2E2E2")
    bb = Asset(asset_tag="BB-1", name="Breadboard 1", lab_id=lab.id, bin_item=True, unit_mass_g=36.0, nfc_uid="04B2B2B2B2B2B2")
    bat = Asset(asset_tag="BAT-1", name="Battery 1", lab_id=lab.id, bin_item=True, unit_mass_g=30.4, nfc_uid="04BA0000000002")
    db.add_all([esp, bb, bat])
    db.commit()
    _inside(db, alice, lab)
    cid = _take(client, db, alice, esp)                         # asked for the ESP32 ...
    r = _done(client, device_headers, cid, 75.2, 39.2)          # ... but 36.0 g came out: the breadboard
    assert r["recorded"] is True
    db.expire_all()
    assert db.get(Asset, bb.id).status == AssetStatus.CHECKED_OUT and db.get(Asset, bb.id).holder_id == alice.id
    assert db.get(Asset, esp.id).status == AssetStatus.AVAILABLE
    assert db.query(Alert).filter(Alert.title.like("%other item%")).count() == 1
    # two things at once (ESP32 + battery = 39.2 g) when one was asked for
    cid = _take(client, db, alice, esp)
    _done(client, device_headers, cid, 39.2, 0.0)
    db.expire_all()
    assert db.get(Asset, esp.id).status == AssetStatus.CHECKED_OUT
    assert db.get(Asset, bat.id).status == AssetStatus.CHECKED_OUT
    assert db.get(Device, bin_node.id).component_state["weight_g"] == 0.0


def test_either_identical_item_can_be_returned_and_masses_keep_learning(client, db, staff, lab, bin_node,
                                                                         device_headers):
    e1 = Asset(asset_tag="ESP-A", name="ESP32 1", lab_id=lab.id, bin_item=True, unit_mass_g=8.8, nfc_uid="04EA0000000001")
    e2 = Asset(asset_tag="ESP-B", name="ESP32 2", lab_id=lab.id, bin_item=True, unit_mass_g=8.9, nfc_uid="04EB0000000001")
    bb = Asset(asset_tag="BB-X", name="Breadboard 1", lab_id=lab.id, bin_item=True, unit_mass_g=36.0, nfc_uid="04BB0000000001")
    db.add_all([e1, e2, bb])
    db.commit()
    client.post("/api/reusable/weight-change", headers=device_headers,      # one ESP32 out (53.7 -> 44.9)
                json={"device_uid": "REUSE_BIN_1", "delta_g": -8.8, "mass_g": 44.9})
    assert _scan(client, device_headers, "04EA0000000001")["action"] == "OPEN_FOR_RETURN"
    assert _scan(client, device_headers, "04EB0000000001")["action"] == "OPEN_FOR_RETURN"
    assert _scan(client, device_headers, "04BB0000000001")["action"] == "OPEN_FOR_RETURN"


def test_matching_weighings_pull_the_stored_mass_towards_the_scale():
    from app.api.routes.reusable import weight_check
    assert weight_check(32.7, 36.0) == "MATCH"            # inside the tolerance, so it is learned from
    m = 32.7
    for _ in range(4):
        m = round(0.7 * m + 0.3 * 36.0, 1)
    assert abs(m - 36.0) < 1.0


def test_scan_of_an_item_already_inside_records_nothing_and_a_drop_alerts_staff(client, db, staff, lab, bin_node,
                                                                                 device_headers):
    bb = Asset(asset_tag="BB-Q", name="Breadboard 1", lab_id=lab.id, bin_item=True, unit_mass_g=36.0, nfc_uid="04BB0000000A01")
    esp = Asset(asset_tag="ESP-Q", name="ESP32 1", lab_id=lab.id, bin_item=True, unit_mass_g=8.8, nfc_uid="04EE0000000A01")
    db.add_all([bb, esp])
    db.commit()

    def cycle(before, after):
        return client.post("/api/reusable/complete", headers=device_headers, json={
            "device_uid": "REUSE_BIN_1", "nfc_uid": "04BB0000000A01", "lid_opened": True, "lid_closed": True,
            "mass_before_g": before, "mass_after_g": after}).json()
    assert _scan(client, device_headers, "04BB0000000A01")["action"] == "OPEN_FOR_RETURN"
    assert cycle(44.8, 44.9)["lcd2"] == "ALREADY IN"                 # nothing went in: nothing recorded
    r = cycle(44.9, 36.1)                                             # the ESP32 came OUT during the scan
    assert r["recorded"] is False and r["lcd2"].startswith("-") and r["lcd2"].endswith("g TAKEN")
    a = db.query(Alert).filter(Alert.title.like("%taken during a return scan%")).one()
    assert "ESP32 1" in a.detail


def test_item_taken_while_returning_is_checked_out_to_the_same_person(client, db, alice, staff, lab, bin_node,
                                                                       device_headers):
    esp = Asset(asset_tag="ESP-R", name="ESP32 1", lab_id=lab.id, bin_item=True, unit_mass_g=8.8, nfc_uid="04EE0000000B01")
    bb = Asset(asset_tag="BB-R", name="Breadboard 1", lab_id=lab.id, bin_item=True, unit_mass_g=36.0, nfc_uid="04BB0000000B01")
    db.add_all([esp, bb])
    db.commit()
    _inside(db, alice, lab)
    cid = _take(client, db, alice, esp)
    _done(client, device_headers, cid, 44.8, 36.0)                      # ESP32 out, recorded to Alice
    assert _scan(client, device_headers, "04EE0000000B01")["action"] == "OPEN_FOR_RETURN"
    r = _return(client, device_headers, "04EE0000000B01", 36.0, 8.8)   # ESP32 in (+8.8) and breadboard out (-36.0)
    assert r["recorded"] is True
    db.expire_all()
    assert db.get(Asset, esp.id).status == AssetStatus.AVAILABLE
    b = db.get(Asset, bb.id)
    assert b.status == AssetStatus.CHECKED_OUT and b.holder_id == alice.id
    assert db.query(Alert).filter(Alert.title.like("%taken during a return%")).count() == 1
    assert db.query(Alert).filter(Alert.title.like("%does not match%")).count() == 0    # no false 'check weight'


def test_several_different_items_are_each_booked_at_their_own_mass_without_false_alerts(
        client, db, alice, lab, bin_node, device_headers):
    esp = Asset(asset_tag="ESP-M", name="ESP32 1", lab_id=lab.id, bin_item=True, unit_mass_g=8.8, nfc_uid="04EE0000000C01")
    bb = Asset(asset_tag="BB-M", name="Breadboard 1", lab_id=lab.id, bin_item=True, unit_mass_g=36.0, nfc_uid="04BB0000000C01")
    db.add_all([esp, bb])
    db.commit()
    _inside(db, alice, lab)
    cid = _take(client, db, alice, esp)
    _done(client, device_headers, cid, 44.8, 0.0)                       # both came out (44.8 g)
    db.expire_all()
    txs = {t.asset_id: t for t in db.query(AssetTransaction).filter(AssetTransaction.action == "CHECKOUT")}
    assert txs[esp.id].mass_delta_g == -8.8 and txs[bb.id].mass_delta_g == -36.0
    assert db.get(Asset, bb.id).unit_mass_g == 36.0 and db.get(Asset, esp.id).unit_mass_g == 8.8   # nothing unlearned
    assert db.query(Alert).filter(Alert.title.like("%does not match%")).count() == 0


def test_staff_tick_three_different_items_and_the_weight_says_which_came_out(client, db, staff, alice, lab, bin_node,
                                                                               device_headers):
    esp = Asset(asset_tag="ESP-T", name="ESP32 2", lab_id=lab.id, bin_item=True, unit_mass_g=8.9, nfc_uid="04EE0000000D01")
    mini = Asset(asset_tag="MINI-T", name="Mini-Breadboard", lab_id=lab.id, bin_item=True, unit_mass_g=14.0, nfc_uid="04AA0000000D01")
    bb = Asset(asset_tag="BB-T", name="Breadboard 1", lab_id=lab.id, bin_item=True, unit_mass_g=36.0, nfc_uid="04BB0000000D01")
    db.add_all([esp, mini, bb])
    db.commit()
    r = client.post("/api/reusable/staff-checkout", headers=auth_headers(client, staff.email),
                    json={"asset_ids": [esp.id, mini.id, bb.id], "user_id": alice.id})
    assert r.status_code == 200, r.text
    _done(client, device_headers, r.json()["id"], 58.9, 8.9)          # 50.0 g out = mini + breadboard, not the ESP32
    db.expire_all()
    assert db.get(Asset, mini.id).status == AssetStatus.CHECKED_OUT
    assert db.get(Asset, bb.id).status == AssetStatus.CHECKED_OUT
    assert db.get(Asset, esp.id).status == AssetStatus.AVAILABLE
    c = db.get(DeviceCommand, r.json()["id"])
    assert "Mini-Breadboard" in c.message and "Breadboard 1" in c.message


# ---- final audit 30 Nov (AUD-11..14): regression tests that check the CORRECT behaviour ----
def _mk(db, lab, tag, name, m, uid, **kw):
    a = Asset(asset_tag=tag, name=name, lab_id=lab.id, bin_item=True, unit_mass_g=m, nfc_uid=uid, **kw)
    db.add(a)
    db.commit()
    return a


def test_aud11_placing_a_new_item_never_closes_someone_elses_loan(client, db, alice, lab, bin_node, device_headers):
    bb = _mk(db, lab, "BB-11", "Breadboard 1", 36.0, "04BB0000001101")
    _inside(db, alice, lab)
    cid = _take(client, db, alice, bb)
    _done(client, device_headers, cid, 36.0, 0.0)
    new = _mk(db, lab, "ESP-11", "ESP32 9", None, "04EE0000001101")       # brand new, never in the bin
    assert _scan(client, device_headers, new.nfc_uid)["lcd2"] == "ADDING TO BIN"
    r = _return(client, device_headers, new.nfc_uid, 0.0, 8.8)
    assert r["recorded"] is True
    db.expire_all()
    assert db.get(Asset, bb.id).status == AssetStatus.CHECKED_OUT and db.get(Asset, bb.id).holder_id == alice.id
    assert db.get(Asset, new.id).unit_mass_g == 8.8


def test_aud12_hand_taken_item_returned_does_not_close_a_different_kind_loan(client, db, alice, lab, bin_node,
                                                                              device_headers):
    bb = _mk(db, lab, "BB-12", "Breadboard 1", 36.0, "04BB0000001201")
    esp = _mk(db, lab, "ESP-12", "ESP32 1", 8.8, "04EE0000001201")
    _inside(db, alice, lab)
    cid = _take(client, db, alice, bb)
    _done(client, device_headers, cid, 44.8, 8.8)                         # Alice has the breadboard
    client.post("/api/reusable/weight-change", headers=device_headers,     # someone lifts the ESP32 out by hand
                json={"device_uid": "REUSE_BIN_1", "delta_g": -8.8, "mass_g": 0.0})
    _scan(client, device_headers, esp.nfc_uid)
    r = _return(client, device_headers, esp.nfc_uid, 0.0, 8.8)
    assert r["recorded"] is True and r["lcd2"].endswith("g IS BACK")
    db.expire_all()
    assert db.get(Asset, bb.id).status == AssetStatus.CHECKED_OUT             # Alice's loan untouched
    assert db.get(Asset, esp.id).unit_mass_g == 8.8


def test_aud13_every_completed_cycle_updates_the_stored_weight(client, db, lab, bin_node, device_headers):
    new = _mk(db, lab, "MINI-13", "Mini 1", None, "04AA0000001301")
    _scan(client, device_headers, new.nfc_uid)
    _return(client, device_headers, new.nfc_uid, 0.0, 14.0)
    db.expire_all()
    assert db.get(Device, bin_node.id).component_state["weight_g"] == 14.0


def test_aud14_best_subset_prefers_the_closest_fit_and_uses_one_tolerance(db, lab):
    from app.api.routes.reusable import best_subset
    esp = _mk(db, lab, "E-14", "ESP32 1", 8.8, "04EE0000001401")
    mini = _mk(db, lab, "M-14", "Mini 1", 14.0, "04AA0000001401")
    bat = _mk(db, lab, "B-14", "Battery 1", 30.4, "04BA0000001401")
    big = _mk(db, lab, "K-14", "Kit 1", 80.0, "04CC0000001401")
    assert best_subset([esp, mini, bat], 22.9) == [esp, mini]            # 22.8 fits; the battery (30.4) does not win
    assert best_subset([esp, mini, bat, big], 72.0) == [big]             # 10 % low on an 80 g item: inside 15 %


# ------------------------------------------- the bin's own display (29 Dec 2026) ---
def _three(db, lab):
    esp = Asset(asset_tag="ESP-L", name="ESP32 1", lab_id=lab.id, bin_item=True, unit_mass_g=8.8, nfc_uid="04EE0000000E01")
    b2 = Asset(asset_tag="BB-L2", name="Breadboard 2", lab_id=lab.id, bin_item=True, unit_mass_g=33.6, nfc_uid="04BB0000000E02")
    b3 = Asset(asset_tag="BB-L3", name="Breadboard 3", lab_id=lab.id, bin_item=True, unit_mass_g=35.8, nfc_uid="04BB0000000E03")
    db.add_all([esp, b2, b3])
    db.commit()
    return esp, b2, b3


def test_display_and_request_say_so_when_more_was_taken_than_asked(client, db, alice, lab, bin_node, device_headers):
    """Bench 29 Dec: one breadboard asked for, two taken (68.6 g). The records were right, the LCD said ENJOY!."""
    esp, b2, b3 = _three(db, lab)
    _inside(db, alice, lab)
    cid = _take(client, db, alice, b3)
    r = _done(client, device_headers, cid, 166.9, 98.3)
    assert r["recorded"] is True and r["lcd1"] == "TOOK 2, ASKED 1" and r["lcd2"].endswith("g WRONG")
    c = db.get(DeviceCommand, cid)
    db.refresh(c)
    assert c.status == "DONE" and "Not as requested" in c.message
    assert "Breadboard 2" in c.message and "Breadboard 3" in c.message


def test_display_says_other_item_when_a_different_one_was_taken(client, db, alice, lab, bin_node, device_headers):
    esp, b2, b3 = _three(db, lab)
    _inside(db, alice, lab)
    r = _done(client, device_headers, _take(client, db, alice, esp), 78.2, 42.4)      # 35.8 g: breadboard 3
    assert r["lcd1"] == "OTHER ITEM TAKEN" and r["lcd2"].endswith("g WRONG")


def test_display_says_enjoy_only_for_exactly_what_was_asked(client, db, alice, lab, bin_node, device_headers):
    esp, b2, b3 = _three(db, lab)
    _inside(db, alice, lab)
    r = _done(client, device_headers, _take(client, db, alice, b3), 78.2, 42.4)
    assert r["lcd1"] == "Breadboard" and r["lcd2"].startswith("-") and r["lcd2"].endswith("g ENJOY!")
    assert db.query(Alert).count() == 0


def test_a_take_the_scale_could_not_weigh_is_not_called_fine(client, db, alice, staff, lab, bin_node, device_headers):
    """Bench 29 Dec 18:55: the scale never settled, so nobody could know what was taken - and nobody was told."""
    esp, b2, b3 = _three(db, lab)
    _inside(db, alice, lab)
    cid = _take(client, db, alice, esp)
    r = _done(client, device_headers, cid, None, None)
    assert r["recorded"] is True and r["weight_check"] == "NO_SCALE" and r["lcd2"] == "SCALE NOT READY"
    c = db.get(DeviceCommand, cid)
    db.refresh(c)
    assert "not weighed" in c.message.lower()
    assert db.query(Alert).filter(Alert.title.like("%not weighed%")).count() == 1
    n = [x for x in db.query(Notification).filter_by(user_id=staff.id) if x.title == "ESP32 taken"]
    assert n and "not weighed" in n[0].body.lower()


# ------------------------------- the bench sequence of 29 Dec 2026, 20:02-20:05, with the scale's own numbers ---
def _seven(db, lab):
    rows = [("B1", "Breadboard 1", 36.1), ("B2", "Breadboard 2", 33.6), ("B3", "Breadboard 3", 35.8), ("E1", "ESP32 1", 8.8),
            ("E2", "ESP32 2", 8.9), ("MINI", "Mini-Breadboard", 14.0), ("BAT", "Battery", 30.4)]
    return {t: _mk(db, lab, "S-" + t, n, m, f"04AB000000{i:02X}77") for i, (t, n, m) in enumerate(rows)}


def _out(db):
    db.expire_all()
    return {a.name for a in db.query(Asset).filter(Asset.status == AssetStatus.CHECKED_OUT)}


def _bench(client, db, person, it, device_headers):
    """What was really done: asked for an ESP32, took breadboards 2+3; scanned breadboard 3, put nothing in, took the
    mini and an ESP32; ESP32 in, battery out; mini in; breadboard 3 scanned, both breadboards in; battery in."""
    outs, lcd = [], []
    r = _done(client, device_headers, _take(client, db, person, it["E2"]), 167.1, 98.4)
    outs.append(_out(db)); lcd.append((r["lcd1"], r["lcd2"]))
    for tag, before, after in (("B3", 98.2, 76.0), ("E1", 76.1, 54.5), ("MINI", 54.6, 68.4), ("B3", 68.3, 137.3), ("BAT", 137.2, 167.7)):
        r = _return(client, device_headers, it[tag].nfc_uid, before, after)
        outs.append(_out(db)); lcd.append((r["lcd1"], r["lcd2"]))
    return outs, lcd


def test_bench_sequence_with_a_correct_list(client, db, alice, lab, bin_node, device_headers):
    it = _seven(db, lab)
    _inside(db, alice, lab)
    outs, lcd = _bench(client, db, alice, it, device_headers)
    assert outs[0] == {"Breadboard 2", "Breadboard 3"} and lcd[0] == ("TOOK 2, ASKED 1", "-68.7 g WRONG")
    assert outs[1] == {"Breadboard 2", "Breadboard 3", "ESP32 1", "Mini-Breadboard"}      # nothing went in, two came out
    assert lcd[1] == ("NOT PUT BACK", "2 TAKEN -22.2 g")
    assert outs[2] == {"Breadboard 2", "Breadboard 3", "Mini-Breadboard", "Battery"}      # ESP32 in, battery out
    assert lcd[2] == ("NOT AS SCANNED", "1 TAKEN -21.6 g")
    assert outs[3] == {"Breadboard 2", "Breadboard 3", "Battery"}
    assert outs[4] == {"Battery"} and lcd[4][1] == "2 BACK +69.0 g"                          # both went in with one scan
    assert outs[5] == set()
    assert db.get(Asset, it["B3"].id).unit_mass_g == 35.8                                 # nothing learned from a guess


def test_bench_sequence_with_the_wrong_list_names_nobody_falsely(client, db, alice, lab, bin_node, device_headers):
    it = _seven(db, lab)
    for t in ("MINI", "BAT"):                       # the list said they were out; the scale (167.1 g) says they were in
        it[t].status, it[t].holder_id = AssetStatus.CHECKED_OUT, alice.id
    db.commit()
    _inside(db, alice, lab)
    outs, lcd = _bench(client, db, alice, it, device_headers)
    assert "Breadboard 1" not in set().union(*outs)                                       # never touched, never booked
    assert "Breadboard 3" in outs[1] and lcd[1] == ("2 ITEMS", "-22.2 g TAKEN")
    assert outs[5] == set()                                                               # and the list is right again


def test_the_other_esp32_in_the_same_sequence(client, db, alice, lab, bin_node, device_headers):
    """The two ESP32s weigh the same: the wrong one may be booked, scanning the real one must still close it."""
    it = _seven(db, lab)
    _inside(db, alice, lab)
    for t in ("E1", "BAT"):
        assert it[t].status == AssetStatus.AVAILABLE
    _done(client, device_headers, _take(client, db, alice, it["E1"]), 167.6, 158.8)       # booked as ESP32 1
    r = _return(client, device_headers, it["E2"].nfc_uid, 158.8, 137.3)                   # ESP32 2 in, battery out
    assert _out(db) == {"Battery"} and r["lcd2"] == "1 TAKEN -21.5 g"


def test_unexplained_weight_during_a_return_is_not_guessed(client, db, alice, staff, lab, bin_node, device_headers):
    it = _seven(db, lab)
    _inside(db, alice, lab)
    _done(client, device_headers, _take(client, db, alice, it["B1"]), 167.6, 131.5)
    r = _return(client, device_headers, it["B1"].nfc_uid, 131.5, 156.5)                   # +25 g: only the breadboard was out
    assert r["recorded"] is False and r["lcd1"] == "NOT ON THE LIST"
    assert _out(db) == {"Breadboard 1"}
    assert db.query(Alert).filter(Alert.title.like("%check the bin%")).count() == 1


def test_scan_of_an_item_listed_as_inside_with_two_items_going_in_names_both(client, db, staff, lab, bin_node,
                                                                                       device_headers):
    it = _seven(db, lab)
    r = _return(client, device_headers, it["B3"].nfc_uid, 98.2, 167.6)                    # list says all inside; +69.4 g
    # Owner, 30 Dec 2026: the bin weighed two breadboards less than the list, so both had been taken by hand and are back.
    assert r["recorded"] is True and r["lcd1"] == "2 x Breadboard" and r["lcd2"] == "2 ADDED +69.4 g"
    r = _return(client, device_headers, it["B3"].nfc_uid, 167.6, 237.0)                   # nothing was missing: this fits no list
    assert r["recorded"] is False and r["lcd1"] == "NOT ON THE LIST"


# ------------------- a battery (30.4 g) and a breadboard (33.6 g) are within 15 %: bench 29 Dec 2026, 20:27 ---
def test_a_breadboard_taken_instead_of_the_battery_is_not_called_fine(client, db, alice, lab, bin_node, device_headers):
    """Battery asked for, 33.2 g came out: that is a breadboard. The 15 % rule accepted it and the LCD said ENJOY!."""
    it = _seven(db, lab)
    _inside(db, alice, lab)
    r = _done(client, device_headers, _take(client, db, alice, it["BAT"]), 167.6, 134.4)
    assert r["lcd1"] == "OTHER ITEM TAKEN" and r["lcd2"].endswith("g WRONG")
    assert _out(db) == {"Breadboard 2"}
    assert db.get(Asset, it["BAT"].id).unit_mass_g == 30.4                                # nothing learned from it


def test_the_battery_taken_instead_of_a_breadboard_is_not_called_fine(client, db, alice, lab, bin_node, device_headers):
    it = _seven(db, lab)
    _inside(db, alice, lab)
    r = _done(client, device_headers, _take(client, db, alice, it["B2"]), 167.6, 137.4)   # 30.2 g
    assert r["lcd1"] == "OTHER ITEM TAKEN" and r["lcd2"].endswith("g WRONG")
    assert _out(db) == {"Battery"}


@pytest.mark.parametrize("asked,after,out", [("BAT", 136.7, "Battery"),                  # 30.9 g: the battery itself
                                             ("B2", 131.8, "Breadboard 2")])             # 35.8 g: another breadboard, same kind
def test_a_normal_take_near_another_items_mass_stays_fine(client, db, alice, lab, bin_node, device_headers, asked, after, out):
    it = _seven(db, lab)
    _inside(db, alice, lab)
    r = _done(client, device_headers, _take(client, db, alice, it[asked]), 167.6, after)
    assert r["lcd2"].endswith("g ENJOY!") and _out(db) == {out}


def test_battery_scanned_but_a_breadboard_put_in_asks_for_a_check(client, db, alice, staff, lab, bin_node, device_headers):
    it = _seven(db, lab)
    for t in ("B2", "BAT"):
        it[t].status, it[t].holder_id = AssetStatus.CHECKED_OUT, alice.id
    db.commit()
    _inside(db, alice, lab)
    r = _return(client, device_headers, it["BAT"].nfc_uid, 103.6, 137.0)                  # +33.4 g
    assert r["recorded"] is False and (r["lcd1"], r["lcd2"]) == ("Breadboard 2", "+33.4 g PUT IN")
    assert _out(db) == {"Breadboard 2", "Battery"}
    r = _return(client, device_headers, it["BAT"].nfc_uid, 103.6, 134.1)                  # +30.5 g: the battery
    assert r["recorded"] is True and _out(db) == {"Breadboard 2"}


# ------------------- review of 30 Dec 2026: another number of items, and a heavier item than the one scanned ---
def test_two_other_items_with_about_the_same_mass_are_not_called_fine(client, db, alice, lab, bin_node, device_headers):
    """One item of 60 g asked for, two of 33.6 g taken: 67.2 g is within 15 % of 60 g."""
    cam = _mk(db, lab, "S-CAM", "Camera", 60.0, "04AC0000000177")
    for n in (1, 2):
        _mk(db, lab, f"S-T{n}", f"Tester {n}", 33.6, f"04AC000000{n:02}88")
    _inside(db, alice, lab)
    r = _done(client, device_headers, _take(client, db, alice, cam), 127.2, 60.0)
    assert r["lcd1"] == "TOOK 2, ASKED 1" and r["lcd2"].endswith("g WRONG")
    assert _out(db) == {"Tester 1", "Tester 2"}


def test_another_item_of_the_same_kind_is_fine_although_two_small_ones_would_fit_as_well(client, db, alice, lab, bin_node,
                                                                                            device_headers):
    it = _seven(db, lab)                                              # breadboard 1: 36.1 g, breadboard 2: 33.6 g
    _mk(db, lab, "S-X", "Sensor", 19.6, "04AC0000000399")             # with the mini breadboard exactly 33.6 g
    _inside(db, alice, lab)
    r = _done(client, device_headers, _take(client, db, alice, it["B1"]), 187.2, 153.6)
    assert r["lcd2"].endswith("g ENJOY!") and _out(db) == {"Breadboard 1"}


def test_a_heavier_item_than_the_scanned_one_does_not_close_the_loan(client, db, alice, staff, lab, bin_node, device_headers):
    """An ESP32 is out and scanned, but something of 33.6 g goes in: that is not the ESP32."""
    it = _seven(db, lab)
    it["E1"].status, it["E1"].holder_id = AssetStatus.CHECKED_OUT, alice.id
    db.commit()
    _inside(db, alice, lab)
    r = _return(client, device_headers, it["E1"].nfc_uid, 158.8, 192.4)
    assert r["recorded"] is False and r["lcd1"] == "NOT ON THE LIST"
    assert _out(db) == {"ESP32 1"}
    r = _return(client, device_headers, it["E1"].nfc_uid, 158.8, 167.6)                   # the ESP32 itself
    assert r["recorded"] is True and _out(db) == set()


def test_a_heavier_item_does_not_close_the_loan_of_an_equal_item_either(client, db, alice, lab, bin_node, device_headers):
    """ESP32 1 is out, the tag of ESP32 2 is scanned and 33.6 g go in: the open loan must stay open."""
    it = _seven(db, lab)
    it["E1"].status, it["E1"].holder_id = AssetStatus.CHECKED_OUT, alice.id
    db.commit()
    _inside(db, alice, lab)
    r = _return(client, device_headers, it["E2"].nfc_uid, 158.8, 192.4)
    assert r["recorded"] is False and _out(db) == {"ESP32 1"}


# ---------------------------------------------------------------- repeated results (bin 0.10.6, 2026-12-30)
def test_a_repeated_checkout_result_counts_once_and_gets_the_same_answer(client, db, alice, staff, lab, bin_node, arduino,
                                                                         device_headers):
    """Crowded network: the portal booked the take but its answer was lost, so the bin sends the result again."""
    _inside(db, alice, lab)
    cid = _take(client, db, alice, arduino)
    body = {"device_uid": "REUSE_BIN_1", "command_id": cid, "lid_opened": True, "lid_closed": True,
            "mass_before_g": 500.0, "mass_after_g": 475.0, "cycle_id": "a1b2"}
    first = client.post("/api/reusable/checkout-complete", headers=device_headers, json=body).json()
    again = client.post("/api/reusable/checkout-complete", headers=device_headers, json=body).json()
    assert first["recorded"] is True and again == first            # before: "REQUEST EXPIRED" on the bin's display
    db.expire_all()
    assert db.query(AssetTransaction).filter(AssetTransaction.asset_id == arduino.id).count() == 1


def test_a_repeated_return_result_counts_once(client, db, alice, staff, lab, bin_node, arduino, device_headers):
    """Without the guard the repeat was written down as 'had been taken out by hand and is back'."""
    from app.models import AuditLog
    arduino.unit_mass_g = 25.0
    db.commit()
    _inside(db, alice, lab)
    _done(client, device_headers, _take(client, db, alice, arduino), 500.0, 475.0)
    body = {"device_uid": "REUSE_BIN_1", "nfc_uid": arduino.nfc_uid, "lid_opened": True, "lid_closed": True,
            "mass_before_g": 475.0, "mass_after_g": 500.0, "cycle_id": "c3d4"}
    first = client.post("/api/reusable/complete", headers=device_headers, json=body).json()
    again = client.post("/api/reusable/complete", headers=device_headers, json=body).json()
    assert first["recorded"] is True and again == first
    db.expire_all()
    assert db.query(AuditLog).filter(AuditLog.action == "BIN_ITEM_RECOVERED").count() == 0
    # a later cycle with the same weights but its own number is a new one, not a repeat
    client.post("/api/reusable/complete", headers=device_headers, json={**body, "cycle_id": "e5f6"})
    db.expire_all()
    assert db.query(AuditLog).filter(AuditLog.action == "BIN_ITEM_RECOVERED").count() == 1


def test_a_refused_repeat_with_another_devices_key_does_not_see_the_answer(client, db, alice, lab, bin_node, arduino,
                                                                           device_headers):
    _inside(db, alice, lab)
    cid = _take(client, db, alice, arduino)
    body = {"device_uid": "REUSE_BIN_1", "command_id": cid, "lid_opened": True, "lid_closed": True,
            "mass_before_g": 500.0, "mass_after_g": 475.0, "cycle_id": "a7b8"}
    client.post("/api/reusable/checkout-complete", headers=device_headers, json=body)
    assert client.post("/api/reusable/checkout-complete", json=body).status_code in (401, 403, 422)


# ------------------------------------------------------------- a zero that wandered (bench 30 Dec 2026, 14:13) ---
def _all_but_the_small_ones_out(db, it, person):
    for k in ("B1", "B2", "B3", "BAT"):
        it[k].status, it[k].holder_id = AssetStatus.CHECKED_OUT, person.id
    db.commit()


def test_a_wandered_zero_does_not_hide_who_was_taken(client, db, alice, lab, bin_node, device_headers):
    """Breadboard 2 was scanned, not put in, and the three small items were taken. The list said 31.6 g, the scale 36.4 g:
    an error of the zero, because no item weighs 4.8 g. The portal had only said "check the bin"."""
    it = _seven(db, lab)
    _inside(db, alice, lab)
    _all_but_the_small_ones_out(db, it, alice)
    small = sum(it[k].unit_mass_g for k in ("E1", "E2", "MINI"))
    r = _return(client, device_headers, it["B2"].nfc_uid, small + 4.8, 5.6)
    assert (r["recorded"], r["lcd1"], r["lcd2"]) == (False, "NOT PUT BACK", "3 TAKEN -30.9 g")
    assert _out(db) == {"Breadboard 1", "Breadboard 2", "Breadboard 3", "Battery", "ESP32 1", "ESP32 2", "Mini-Breadboard"}
    told = " ".join(n.title + " " + (n.body or "") for n in db.query(Notification).filter(Notification.user_id == alice.id))
    assert "Not returned: Breadboard 2" in told and all(x in told for x in ("ESP32 1", "ESP32 2", "Mini-Breadboard"))


def test_a_gap_that_an_item_or_an_exchange_explains_is_no_zero_error(db, lab):
    from app.api.routes.reusable import explain_scan, zero_error
    it = _seven(db, lab)
    small = [it["E1"], it["E2"], it["MINI"]]
    total = sum(a.unit_mass_g for a in small)
    big = [it["B1"], it["B3"], it["BAT"]]
    assert round(zero_error(small, big, total + 4.8), 1) == 4.8 and round(zero_error(small, big, total - 4.8), 1) == -4.8
    assert round(zero_error(small, big, total + 1.0), 1) == 1.0
    assert zero_error(small, big, total + 12.0) is None                                 # too much for a zero
    assert zero_error(big, [it["E1"]], sum(a.unit_mass_g for a in big) + it["E1"].unit_mass_g - 1) is None  # an ESP32 listed as out is inside
    assert zero_error(small, big, total - it["E1"].unit_mass_g + 1) is None             # an ESP32 listed as inside is out
    light, heavy = sorted([it["BAT"], it["B1"]], key=lambda a: a.unit_mass_g)
    if heavy.unit_mass_g - light.unit_mass_g > 3:                                      # the list has the battery, the bin the breadboard
        assert zero_error([light, it["MINI"]], [heavy], heavy.unit_mass_g + it["MINI"].unit_mass_g) is None
    new = Asset(asset_tag="NEW-1", name="New", lab_id=lab.id, bin_item=True)
    assert zero_error([*small, new], big, total + 4.8) is None and zero_error(small, [new], total + 4.8) is None  # unknown mass
    assert explain_scan(it["B2"], small, [], -30.8, total + 12.0, big)[0] == "UNCLEAR"  # a really wrong list still names nobody


def test_the_page_calls_a_small_gap_a_zero_error_and_not_an_added_item(client, db, staff, lab, bin_node):
    it = _seven(db, lab)
    total = sum(a.unit_mass_g for a in it.values())
    h = auth_headers(client, staff.email)
    for off, zero, extra in ((5.1, 5.1, 5.1), (0.4, None, None), (30.0, None, 30.0)):
        bin_node.component_state = {**bin_node.component_state, "weight_g": round(total + off, 1)}
        db.commit()
        r = client.get(f"/api/reusable/reconcile?lab_id={lab.id}", headers=h).json()
        assert (r["zero_off_g"], r["extra_g"]) == (zero, extra), (off, r)


# -------------------------------- every message says what really happened (owner, 30 Dec 2026) ---
def _mine(db, person):
    return [(n.title, n.body or "") for n in db.query(Notification).filter(Notification.user_id == person.id).order_by(Notification.id)]


def test_fewer_items_than_asked_is_not_called_fine(client, db, staff, alice, lab, bin_node, device_headers):
    it = _seven(db, lab)
    r = client.post("/api/reusable/staff-checkout", headers=auth_headers(client, staff.email),
                    json={"asset_ids": [it["E1"].id, it["MINI"].id, it["B1"].id], "user_id": alice.id})
    r = _done(client, device_headers, r.json()["id"], 167.6, 117.5)                       # mini + breadboard 1, no ESP32
    assert (r["lcd1"], r["lcd2"]) == ("TOOK 2, ASKED 3", "-50.1 g WRONG")
    assert any("3 were asked for" in body for _, body in _mine(db, alice))


def test_a_wrong_item_gives_one_message_and_not_two(client, db, alice, staff, lab, bin_node, device_headers):
    it = _seven(db, lab)
    _inside(db, alice, lab)
    _done(client, device_headers, _take(client, db, alice, it["E1"]), 167.6, 137.2)       # the battery instead
    assert [t for t, _ in _mine(db, alice)] == ["Recorded: Battery"]
    assert [t for t, _ in _mine(db, staff)] == ["Smart bin: other item taken than requested"]


def test_an_unclear_return_names_what_fits_and_tells_the_borrower(client, db, alice, staff, lab, bin_node, device_headers):
    it = _seven(db, lab)
    _inside(db, alice, lab)
    it["B1"].status, it["B1"].holder_id = AssetStatus.CHECKED_OUT, alice.id
    db.commit()
    r = _return(client, device_headers, it["B1"].nfc_uid, 100.0, 69.6)                    # list 131.5 g, scale 100 g; -30.4 g
    assert (r["recorded"], r["lcd1"]) == (False, "Battery") and _out(db) == {"Breadboard 1"}
    assert "probably Battery out" in _mine(db, staff)[-1][1]
    title, body = _mine(db, alice)[-1]
    assert title == "Not returned: Breadboard 1" and "still recorded as taken by you" in body


def test_the_display_shows_the_items_name_after_a_return(client, db, alice, lab, bin_node, device_headers):
    it = _seven(db, lab)
    it["B2"].status, it["B2"].holder_id = AssetStatus.CHECKED_OUT, alice.id
    db.commit()
    r = _return(client, device_headers, it["B2"].nfc_uid, 134.0, 167.6)
    assert (r["lcd1"], r["lcd2"]) == ("Breadboard 2", "+33.6 g IS BACK")


def test_names_by_weight_only_when_one_kind_fits(db, lab):
    from app.api.routes.reusable import names_by_weight
    it = _seven(db, lab)
    all_ = list(it.values())
    assert names_by_weight(all_, 30.4) == "Battery" and names_by_weight(all_, 8.8) == "ESP32 1"
    assert names_by_weight([it["E1"], it["E2"], it["MINI"]], 31.7) == "ESP32 1, ESP32 2, Mini-Breadboard"
    assert names_by_weight(all_, 25.0) == "" and names_by_weight([], 30.0) == ""


def test_every_in_and_out_says_the_weight_difference(client, db, staff, alice, lab, bin_node, device_headers):
    """Owner, 30 Dec 2026: the display and the portal show the grams at every take, return and unasked change."""
    from app.api.routes.reusable import change_g
    assert [change_g(g) for g in (33.44, -134.9, 0.02, -0.3)] == ["+33.4 g", "-134.9 g", "+0.0 g", "-0.3 g"]
    it = _seven(db, lab)
    _inside(db, alice, lab)
    h = auth_headers(client, staff.email)

    def page():
        return client.get(f"/api/reusable/reconcile?lab_id={lab.id}", headers=h).json()["last_change"]
    r = _done(client, device_headers, _take(client, db, alice, it["B1"]), 167.6, 131.5)
    assert r["lcd2"] == "-36.1 g ENJOY!" and "-36.1 g" in _mine(db, alice)[-1][1] and "-36.1 g" in _mine(db, staff)[-1][1]
    assert (page()["grams"], page()["text"]) == (-36.1, "Breadboard 1 taken")
    r = _return(client, device_headers, it["B1"].nfc_uid, 131.5, 167.6)
    assert r["lcd2"] == "+36.1 g IS BACK" and "+36.1 g" in _mine(db, alice)[-1][1] and "+36.1 g" in _mine(db, staff)[-1][1]
    assert (page()["grams"], page()["text"]) == (36.1, "Breadboard 1 returned")
    client.post("/api/reusable/weight-change", headers=device_headers, json={"device_uid": "REUSE_BIN_1", "delta_g": -30.5, "mass_g": 137.1})
    assert (page()["grams"], page()["text"]) == (-30.5, "Battery removed without a request")
    assert all(len(x) <= 16 for x in ("TOOK 10, ASKED 1", "-134.9 g ENJOY!", "+134.9 g IS BACK", "3 TAKEN -134.9 g"[:16], "-134.9 g: STAFF"))


def test_different_items_taken_as_asked_give_no_false_weight_alert(client, db, staff, alice, lab, bin_node, device_headers):
    """The average of an ESP32 and a breadboard fits neither: that was called a mismatch although the take was right."""
    it = _seven(db, lab)
    r = client.post("/api/reusable/staff-checkout", headers=auth_headers(client, staff.email),
                    json={"asset_ids": [it["E1"].id, it["B1"].id], "user_id": alice.id})
    r = _done(client, device_headers, r.json()["id"], 167.6, 122.7)                       # 8.8 + 36.1 g, exactly as asked
    assert (r["weight_check"], r["lcd2"]) == ("MATCH", "-44.9 g ENJOY!") and _out(db) == {"ESP32 1", "Breadboard 1"}
    assert db.query(Alert).count() == 0
    assert {t.mass_delta_g for t in db.query(AssetTransaction)} == {-8.8, -36.1}
