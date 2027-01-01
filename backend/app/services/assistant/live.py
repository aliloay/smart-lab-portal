"""
Answers from the live records: things, stock, room, repairs, graphics card (29 Dec 2026).

Every function reads and returns one Part: the answer in one to three plain sentences, with the time of the reading and
what the reading cannot tell. Three rules run through all of them:
  * where a thing stands and whether it reports are two facts ("offline" never means "not there");
  * an old value is called old, a number from the scale is called an estimate;
  * what is not in the records is said, never filled in.
"""
from __future__ import annotations

import re
from collections import Counter
from datetime import datetime, timedelta
from typing import Optional

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models import (Alert, AlertSeverity, Asset, AssetTransaction, Device, DeviceType, InventoryBin, InventoryBinItem, InventoryTransaction, Issue, IssueStatus,
                        Lab, User)
from app.services.assistant import base, entities
from app.services.assistant.base import CANNOT, CLARIFY, Part, ago, at, cap, day, grams, hm, join, local, num, plural, utc
from app.services.assistant.entities import Thing
from app.services.assistant.matching import words
from app.services.assistant.people import src

DEVICES, PLACES, STOCK, ROOM = "Live device status", "Laboratory equipment map", "Consumables bin, live", "Environment node, live"
ISSUES, ALERTS, LIST = "Maintenance reports", "Alerts", "Equipment list"
NOT_ABSENT = "Offline only means that no data arrive. It does not say that the thing is gone."


def places(date: Optional[str] = None) -> dict:
    return {"title": PLACES, "kind": "owner_reported", "date": date or "2026-12-29"}


# ------------------------------------------------------------------------------------------------ things ---
_WHY_OFF = {
    "robot": "The robot may be switched off, its network cable may be out, or the reading program on the laptop is not running.",
    "pc": "It may be switched off or without network, or its small reporting program is not running. The engineer's PC must be on too, "
          "because it passes the reports on.",
    "camera": "The camera may have no power or network, or its program on the laptop is not running.",
    "door": "It may have no power or no Wi-Fi, or it cannot reach the laptop.",
    "sensor": "It may have no power or no Wi-Fi, or it cannot reach the laptop.",
    "bin": "It may have no power or no Wi-Fi, or it cannot reach the laptop.",
}


def _group(t: Thing) -> str:
    return "pc" if t.type in ("pc", "PC") or t.id == "relay_pc" else t.type


def _out(d: Device, now: datetime):
    from app.services.devices import device_out
    return device_out(d, now=now)


def _sends(r: dict) -> bool:
    """Is the robot's data from this moment? The reader on the laptop also says itself when it has lost the robot."""
    return r["connection"] == "LIVE" and (r.get("state") or "") not in ("TELEMETRY_STALE", "UNKNOWN", "OFFLINE")


def _moves(r: dict) -> tuple[Optional[bool], int]:
    """(does it move, how many joints) from the robot's own joint data; (None, 0) when it does not say."""
    flags = r.get("joints_moving")
    speeds = [abs(j["vel_deg_s"]) for j in r["joints"] if j["vel_deg_s"] is not None]
    n = sum(1 for m in flags if m) if isinstance(flags, list) and flags else sum(1 for s in speeds if s > 0.5)
    if r.get("state") == "MOVING" or n:                       # one sign of movement is enough
        return True, n
    return (False, 0) if r.get("state") == "STATIONARY" or speeds or flags else (None, 0)


def _motion(moving: bool, n: int) -> str:
    return "standing still" if not moving else "moving" + (f" ({n} of its 6 joints)" if 0 < n < 6 else "")


def _state(d: Device, now: datetime) -> tuple[str, str]:
    """(ONLINE | PARTLY | OFFLINE | NEVER, one clause that says it: 'is online and free')"""
    from app.services.live_target import robot_live
    o, cs = _out(d, now), d.component_state or {}
    seen = f"It last reported {at(d.last_seen_at, now)} ({ago(d.last_seen_at, now)})." if d.last_seen_at else ""
    if o.state == "NO_DATA":
        return "NEVER", "has never reported to the portal, so I can't say whether it works."
    if o.state == "OFFLINE":
        return "OFFLINE", f"is offline. {seen}"
    if o.state == "DEGRADED":
        if d.device_type == DeviceType.SECURITY_CAMERA:
            return "PARTLY", "has no picture at the moment. Only its program on the laptop is running."
        if d.device_type == DeviceType.ROBOT:
            return "PARTLY", "is not connected. Only its reading program on the laptop is running."
        note = (o.state_note or "").rstrip(".")
        return "PARTLY", f"is only partly working{': ' + note[:1].lower() + note[1:] if note else ''}."
    if d.device_type == DeviceType.ROBOT:
        r = robot_live(d, now)
        if not _sends(r):                                     # between "live" (3 s) and "offline" (90 s)
            return "PARTLY", f"sends no data at the moment. The last came {ago(d.last_seen_at, now)}."
        moving, n = _moves(r)
        if moving is None:
            return "ONLINE", f"is online. Its last data came {ago(d.last_seen_at, now)}."
        return "ONLINE", f"is online and {_motion(moving, n)}."
    if d.device_type == DeviceType.PC:
        if not base.STAFF.get():
            return "ONLINE", f"is online. It last reported {ago(d.last_seen_at, now)}."
        return "ONLINE", "is online and in use, somebody is signed in." if cs.get("os_user") else "is online and free."
    if d.device_type == DeviceType.SECURITY_CAMERA:
        n = camera_people(d) if base.STAFF.get() else None
        return "ONLINE", "is online" + (f" and sees {plural(n, 'person', 'people')}." if n is not None else ".")
    return "ONLINE", f"is online. It last reported {ago(d.last_seen_at, now)}."


def status(db: Session, t: Thing, now: datetime, why: bool = False) -> Part:
    """Is it online / working / free, and since when not."""
    devs = entities.devices_of(db, t)
    kw = dict(intent="device_current_status", sources=[src(DEVICES, now)], as_of=now, subject=t.id)
    if not devs:
        if t.type in ("network", "pendant") or t.id == "laptop":
            text = {"laptop": "The laptop is running: it answers you right now.",
                    }.get(t.id, f"{t.the} {t.be('does', 'do')} not report to the portal, so I can't say whether {t.be('it is', 'they are')} on.")
            return Part(text, route=None if t.id == "laptop" else CANNOT, confidence=base.HIGH if t.id == "laptop" else base.LOW,
                        **{**kw, "state": "current" if t.id == "laptop" else "unknown"})
        return Part(f"{t.the} {t.be('is', 'are')} not registered in the portal, so I can't say whether {t.be('it is', 'they are')} on.",
                    route=CANNOT, state="unknown", confidence=base.LOW, **kw)
    if len(devs) > 1 and t.id in ("cameras", "lab_pc", "robots"):
        p = {"cameras": cameras, "lab_pc": pcs, "robots": robots_state}[t.id](db, now)
        if why:
            last = [utc(d.last_seen_at) for d in devs if d.last_seen_at and _state(d, now)[0] == "OFFLINE"]
            p.details = p.details + ([f"The latest report from an offline one came {at(max(last), now)} ({ago(max(last), now)})."] if last else []) \
                + [_WHY_OFF[{"cameras": "camera", "lab_pc": "pc", "robots": "robot"}[t.id]]]
            p.limits = ["The records do not show the real cause."]
        return p
    d = devs[0]
    word, clause = _state(d, now)
    p = Part(f"{t.the} {clause}", **kw)
    if word in ("OFFLINE", "NEVER"):
        p.state, p.as_of = "stale" if word == "OFFLINE" else "unknown", utc(d.last_seen_at) or now
        p.limits = [NOT_ABSENT] if word == "OFFLINE" else []
        if why:
            hint = _WHY_OFF.get(_group(t))
            p.details = [hint] if hint else []
            p.limits = ["The records do not show the real cause."]
            p.sources.append({"title": "Troubleshooting guide", "kind": "documented", "date": "2026-12-29"})
        else:
            p.followup = f"Why is {t.the[:1].lower() + t.the[1:] if t.the.startswith('The') else t.the} offline?"
    elif why:
        p.text = f"{t.the} is not offline: it {clause}" if word == "ONLINE" else p.text
    if d.device_type == DeviceType.MASTER_CONTROLLER and word == "ONLINE" and t.id == "lab_door":
        return door(db, now)
    return p


def still_there(db: Session, things: list, now: datetime) -> Part:
    """'The robot is offline; did someone remove it?' - the network state cannot answer that."""
    ts = [t for t in things if entities.devices_of(db, t)] or [entities.of_device(d) for d in entities.real_devices(db) if d.device_type == DeviceType.ROBOT]
    det = []
    for t in ts[:2]:
        for d in entities.devices_of(db, t)[:2]:
            x = entities.of_device(d)
            det.append(f"{x.the} {_state(d, now)[1]}" + (f" Its usual place: {x.info['place']}." if x.info.get("place") else ""))
    return Part("I can't confirm that from the records. Offline only means that no data arrive; it does not show whether the thing was moved or removed.",
                "device_current_status", route=CANNOT, state="unknown", as_of=now, confidence=base.LOW, details=det[:3], sources=[src(DEVICES, now)],
                subject=ts[0].id if ts else None, tag="still_there")


def last_seen(db: Session, t: Thing, now: datetime) -> Part:
    devs = entities.devices_of(db, t)
    kw = dict(intent="device_last_seen", sources=[src(DEVICES, now)], subject=t.id)
    if not devs or all(d.last_seen_at is None for d in devs):
        return Part(f"No report from {t.the[:1].lower() + t.the[1:] if t.the.startswith('The ') else t.the} is recorded.", state="unknown",
                    as_of=now, route=CANNOT, confidence=base.LOW, **kw)
    d = max((d for d in devs if d.last_seen_at), key=lambda d: utc(d.last_seen_at))
    word, _ = _state(d, now)
    tail = f" {t.be('It is', 'They are')} online." if word == "ONLINE" else f" Since then {t.be('it is', 'they are')} offline." if word == "OFFLINE" else ""
    return Part(f"{t.the} last sent data {at(d.last_seen_at, now)} ({ago(d.last_seen_at, now)}).{tail}", as_of=utc(d.last_seen_at),
                state="current" if word == "ONLINE" else "stale", **kw)


def robot_age(db: Session, t: Thing, now: datetime) -> Part:
    """'How old is the robot data?' - for one robot or for each of them."""
    from app.services import live_target
    rows = []
    for x in [t] if t.id != "robots" else [entities.get(k) for k in ("ur5e", "fanuc")]:
        d = max((d for d in entities.devices_of(db, x) if d.last_seen_at), key=lambda d: utc(d.last_seen_at), default=None)
        if d is not None:
            rows.append((x, d, live_target.robot_live(d, now)))
    kw = dict(intent="robot_monitoring", sources=[src(DEVICES, now)], subject=t.id, link={"label": "Open Robots", "to": "/robots"})
    if not rows:
        return Part("No robot has sent any data yet." if t.id == "robots" else f"{t.the} has not sent any data yet.", route=CANNOT, state="unknown", as_of=now, confidence=base.LOW, **kw)

    def say(x, d, r):
        s = max(0.0, (utc(now) - utc(d.last_seen_at)).total_seconds())
        if _sends(r):
            return f"{x.the}: " + ("less than a second old" if s < 1 else f"{plural(int(round(s)), 'second')} old") + ", so it is live"
        return f"{x.the}: from {at(d.last_seen_at, now).replace('on ', '')} ({ago(d.last_seen_at, now)}), so it is not live"
    lines = [say(*r) for r in rows]
    oldest = min(utc(d.last_seen_at) for _, d, _ in rows)
    kw.update(as_of=oldest, state="current" if all(_sends(r) for *_, r in rows) else "stale")
    if len(lines) == 1:
        x, d, r = rows[0]
        return Part(f"The data of {x.the[:1].lower() + x.the[1:] if x.the.startswith('The ') else x.the} is " + lines[0].split(": ", 1)[1] + ".", **kw)
    n = sum(1 for *_, r in rows if _sends(r))
    return Part("The data of both robots is live." if n == len(rows) else "The robots send no live data at the moment." if not n else "Only one of the robots sends live data.", details=lines, **kw)


def near_windows(db: Session, now: datetime, kind: str = "") -> Part:
    """'What is next to the windows?' - from the places in the device list."""
    ids = {"robot": ("ur5e",), "camera": ("camera_2",)}.get(kind, ("ur5e", "camera_2"))
    ts = [entities.get(k) for k in ids]
    names = [t.the if i == 0 else t.name for i, t in enumerate(ts)]
    if not kind:
        names.append("the TA's desk with PC-16")
    return Part(f"{join(names)} {'is' if len(names) == 1 else 'are'} by the windows in {entities.lab_place(_robotics(db), code=True)}.", "equipment_physical_location",
                sources=[places(ts[0].info.get("date"))])


def details_of(db: Session, t: Thing, now: datetime, ask: str) -> Part:
    """Program version or network address, for staff only (the router checks that)."""
    devs = entities.devices_of(db, t)
    kw = dict(intent="device_current_status", sources=[src(DEVICES, now)], as_of=now, subject=t.id)
    d = devs[0] if devs else None
    if d is None:
        return Part(f"No {'network address' if ask == 'address' else 'program version'} is recorded for {t.the.replace('The ', 'the ')}.", route=CANNOT, **{**kw, "state": "unknown"})
    if ask == "address":
        return Part(f"The address of {t.the.replace('The ', 'the ')} is {d.ip_address}." if d.ip_address
                    else f"No network address is recorded for {t.the.replace('The ', 'the ')}.", **kw)
    if t.type == "robot" and d.firmware_version:
        return Part(f"The portal knows only the version of the program that reads the robot: {d.firmware_version.split(' (')[0]}. The version of {t.the.replace('The ', 'the ')} itself stands on its control panel.",
                    limits=[] if _state(d, now)[0] == "ONLINE" else ["It is offline, so this is the last version it reported."], **kw)
    return Part(f"{t.the} runs version {d.firmware_version}." if d.firmware_version
                else f"No program version is recorded for {t.the.replace('The ', 'the ')}.",
                limits=[] if _state(d, now)[0] == "ONLINE" else ["It is offline, so this is the last version it reported."], **kw)


def where(db: Session, t: Thing, now: datetime, staff: bool, online: bool = False) -> Part:
    """Where a thing stands. Never from its network state."""
    kw = dict(intent="equipment_physical_location", as_of=None, subject=t.id)
    if t.asset is not None:
        return _where_asset(db, t.asset, now, staff)
    devs = entities.devices_of(db, t)
    lab = db.get(Lab, devs[0].lab_id) if devs else _robotics(db)
    place = t.info.get("place")
    if not t.info.get("fixed") or not place:
        note = t.info.get("place_note")
        text = note or (f"{t.the} belongs to the {lab.name if lab else 'lab'} and can be moved. Its exact place is not recorded, "
                        "so please ask the lab team.")
        return Part(text, sources=[places()], state="unknown", route=None if note else CANNOT,
                    confidence=base.MEDIUM if note else base.LOW, **kw)
    text = f"{t.the} {t.be('is', 'are')} in {entities.lab_place(lab, code=True)}, {place}."
    look = t.info.get("look")
    if look:
        text += f" It is {look}."
    return Part(text, sources=[places(t.info.get("date"))], followup=f"Is {t.the.replace('The ', 'the ')} online?"
                if devs and not t.plural else None, **kw)


def _robotics(db: Session) -> Optional[Lab]:
    return db.scalar(select(Lab).where(Lab.name.ilike("%robotics%")).order_by(Lab.code))


def _where_asset(db: Session, a: Asset, now: datetime, staff: bool, lent: bool = False) -> Part:
    """Where a thing of the equipment list is; `lent`: the question was whether somebody has it."""
    t = entities.of_asset(a)
    lab = db.get(Lab, a.lab_id)
    kw = dict(intent="equipment_physical_location", as_of=now, subject=t.id)
    if a.holder_id is not None:
        who = db.get(User, a.holder_id)
        since = f" since {at(a.checked_out_at, now).replace('on ', '')}" if a.checked_out_at else ""
        text = f"{who.full_name} has {t.the.replace('The ', 'the ')}{since}." if staff and who else f"{t.the} is borrowed{since}."
        text = f"No. {text}" if lent else text
        return Part(text, sources=[src("Borrowing records", now)], limits=["It has to be returned at the reusable bin."], **kw)
    if a.bin_item:
        return Part(f"{'Yes. ' if lent else ''}{t.the} is in the reusable bin and can be borrowed.", sources=[src("Borrowing records", now)],
                    limits=["That is what the records say; the bin does not look inside itself."], **kw)
    if lent:
        return Part(f"Nobody has borrowed it, by the records. {t.the} is in {entities.lab_place(lab)}.", sources=[src(LIST, now)],
                    limits=["The records don't show whether somebody is using it there right now."], **kw)
    return Part(f"{t.the} is in {entities.lab_place(lab)}.", sources=[src(LIST, now)],
                limits=["The equipment list names the lab, not the exact place."], **kw)


def where_part(db: Session, question: str, now: datetime, staff: bool) -> Optional[Part]:
    """'Where are the screws?' - parts that the consumables bin weighs."""
    b, it, _ = item_asked(db, question)
    if b is None or it is None:
        return None
    name = _short(it["item_name"])
    p = where(db, entities.get("consumables_bin"), now, staff)
    lead = f"The {name} are in the consumables bin." if it["is_selected"] else f"The {name} belong to the consumables bin, but its scale is set to {_short(b.item_name)} at the moment."
    p.text = f"{lead} The bin is a movable box in the {(_robotics(db) or Lab(name='lab')).name}, so ask the lab team where it stands today."
    p.sources = [src("Saved calibration", now), *p.sources]
    return p


def not_lent(db: Session, what, now: datetime) -> Part:
    """'Can I borrow the UR5e?': a part of the lab's installation. `what`: a thing, or the word of the asker for something unknown."""
    p = reusable_contents(db, now, lead=True)
    if isinstance(what, Thing):
        if what.type in ("robot", "robots"):                   # a robot can't leave the lab, but it can be reserved for a visit
            return Part(f"Not to take away: {what.the[:1].lower() + what.the[1:]} {what.be('belongs', 'belong')} to the lab's own installation. You can reserve a robot for your visit: "
                        "choose it in the step \"Equipment\" when you book the lab.", "booking_and_access_workflow", sources=[{"title": "Booking guide", "kind": "current_code", "date": "2026-12-30"}],
                        link={"label": "Book a lab", "to": "/book"}, subject=what.id)
        p.text = f"No, {what.the[:1].lower() + what.the[1:]} {what.be('belongs', 'belong')} to the lab's own installation. {p.text}"
        p.sources.append(places(what.info.get("date")))
    else:
        p.text = f"I can't find \"{what}\" among the things to borrow. {p.text}"
    p.intent = "inventory_current_estimate"
    return p


def where_item(db: Session, text: str, now: datetime, staff: bool, lent: bool = False, who: bool = False) -> Optional[Part]:
    """'Where is the oscilloscope?' - anything in the equipment list."""
    rows = entities.find_asset(db, text)
    if not rows:
        return None
    if who and (out := [r for r in rows if r.holder_id is not None]):
        rows = out
    elif who and all(r.bin_item for r in rows):
        names = [entities.of_asset(r).the for r in rows[:6]]
        return Part(f"Nobody, by the records. {join([x if i == 0 else x[:1].lower() + x[1:] if x.startswith('The ') else x for i, x in enumerate(names)])} "
                    f"{'is' if len(names) == 1 else 'are'} in the reusable bin.", "equipment_physical_location", sources=[src("Borrowing records", now)], as_of=now,
                    subject="reusable_bin", limits=["That is what the records say; the bin does not look inside itself."])
    if len(rows) > 1 and len({r.name for r in rows}) > 1:
        labs = {x.id: x.name for x in db.scalars(select(Lab)).all()}
        here = [r.name for r in rows if r.bin_item and r.holder_id is None]
        if lent and here:
            return Part(f"Yes. {join(here[:6])} {'is' if len(here) == 1 else 'are'} in the reusable bin now.", "inventory_current_estimate", sources=[src("Borrowing records", now)], as_of=now,
                        subject="reusable_bin", link={"label": "Open Reusables", "to": "/admin/equipment?tab=reusables"} if staff else None)
        return Part(f"{len(rows)} things fit.", "equipment_physical_location", sources=[src(LIST, now)], as_of=now,
                    details=[f"{r.name}: " + ("borrowed" if r.holder_id else "reusable bin" if r.bin_item else labs.get(r.lab_id, "?"))
                             for r in rows[:6]])
    return _where_asset(db, rows[0], now, staff, lent)


def desk(db: Session, whose: str) -> Part:
    lab = entities.lab_place(_robotics(db), code=True)
    text = {"ta": f"The TA's desk is in {lab}, in the corner by the windows. PC-16 stands on it, and the UR5e is next to it.",
            "engineer": f"The lab engineer's desk is in {lab}, across from the door. PC-01 and PC-04 stand on it."}[whose]
    return Part(text, "equipment_physical_location", sources=[places()])


def looks(db: Session, t: Thing) -> Part:
    look = t.info.get("look")
    text = f"{t.the} is {look}." if look else f"How {t.the.replace('The ', 'the ')} looks is not described in the records."
    return Part(text, "equipment_physical_location", sources=[places(t.info.get("date"))], route=None if look else CANNOT, subject=t.id,
                state="current" if look else "unknown", confidence=base.HIGH if look else base.LOW)


# ------------------------------------------------------------------------------------------ many things ---
def _names(things: list[Thing]) -> list[str]:
    """Everyday names; many PCs as one group."""
    pcs_ = sorted((t for t in things if t.number is not None), key=lambda t: t.number)
    rest = [t.the.replace("The ", "the ") for t in things if t.number is None]
    if len(pcs_) > 3:
        return rest + [f"{len(pcs_)} lab PCs"]
    return rest + [t.name for t in pcs_]


def devices(db: Session, now: datetime, want: str = "OFFLINE", lab: Optional[Lab] = None) -> Part:
    """Which devices are offline / online now."""
    rows = [(entities.of_device(d), d, _state(d, now)[0]) for d in entities.real_devices(db)
            if (lab is None or d.lab_id == lab.id) and not d.is_master_pc]
    kw = dict(intent="device_current_status", sources=[src(DEVICES, now)], as_of=now, link={"label": "Open Devices", "to": "/admin/devices"})
    off, partly, never = ([r for r in rows if r[2] == s] for s in ("OFFLINE", "PARTLY", "NEVER"))
    on = [r for r in rows if r[2] == "ONLINE"]
    more = [f"{t.the} {_state(d, now)[1]}" for t, d, _ in partly[:4]]
    if want == "ONLINE":
        if not on:
            return Part("No device is online right now.", details=more, **kw)
        return Part(f"{len(on)} of {len(rows)} devices are online: {join(_names([r[0] for r in on]))}.", details=more, **kw)
    if never:
        more.append(f"Never reported: {join(_names([r[0] for r in never]))}.")
    if not off:
        return Part("No device is offline: every device that ever reported is online." if not partly else
                    "No device is offline, but not everything works.", details=more, **kw)
    pcs_ = sorted(r[0].name for r in off if r[0].number is not None)
    if len(pcs_) > 3:
        more.insert(0, f"Lab PCs: {', '.join(pcs_)}.")
    last = max((utc(r[1].last_seen_at) for r in off if r[1].last_seen_at), default=None)
    more.append(f"The latest report from one of them came {at(last, now)} ({ago(last, now)})." if last else "None of them has ever reported.")
    return Part(f"{plural(len(off), 'device is', 'devices are')} offline: {join(_names([r[0] for r in off]))}.", details=more,
                limits=[NOT_ABSENT], **kw)


def pcs(db: Session, now: datetime, want: Optional[str] = None) -> Part:
    rows = [(entities.of_device(d), d) for d in entities.real_devices(db) if d.device_type == DeviceType.PC and not d.is_master_pc]
    kw = dict(intent="device_current_status", sources=[src(DEVICES, now)], as_of=now, subject="lab_pc",
              link={"label": "Open PCs", "to": "/admin/equipment?tab=pcs"})
    if not rows:
        return Part("No lab PC has reported to the portal yet.", state="unknown", **kw)
    on = [(t, d) for t, d in rows if _state(d, now)[0] == "ONLINE"]
    free = sorted(t.name for t, d in on if not (d.component_state or {}).get("os_user"))
    used = sorted(t.name for t, d in on if (d.component_state or {}).get("os_user"))
    off = sorted(t.name for t, d in rows if (t, d) not in on)
    det = [f"Offline: {', '.join(off)}."] if off else []
    if not on:
        return Part("No lab PC is online right now.", details=det, limits=["If all of them are offline, the engineer's PC may be off: "
                                                                          "it passes their reports on."], **kw)
    if not base.STAFF.get():
        names = join(sorted(t.name for t, _ in on))
        return Part(f"{len(on)} of {len(rows)} lab PCs {'is' if len(on) == 1 else 'are'} online: {names}.", details=det,
                    limits=["Whether somebody is using a PC is shown to staff only."], **kw)
    split = " ".join(x for x in (f"Free: {join(free)}." if free else "None of them is free." if want == "free" else "",
                                 f"In use: {join(used)}." if used else "") if x)
    names = join(sorted(free + used))
    if want == "free":
        return Part(f"{join(free)} {'is' if len(free) == 1 else 'are'} free." if free else "No lab PC is free right now.",
                    details=([f"In use: {join(used)}."] if used else []) + det, **kw)
    return Part(f"{len(on)} of {len(rows)} lab PCs {'is' if len(on) == 1 else 'are'} online: {names}. {split}", details=det, **kw)


def boards(db: Session, now: datetime) -> Part:
    rows = [(entities.of_device(d), d) for d in entities.real_devices(db)
            if d.device_type in (DeviceType.MASTER_CONTROLLER, DeviceType.SENSOR_NODE, DeviceType.CAMERA)]
    kw = dict(intent="device_current_status", sources=[src(DEVICES, now)], as_of=now, link={"label": "Open Devices", "to": "/admin/devices"})
    if not rows:
        return Part("No ESP32 board is registered.", **kw)
    on = [t for t, d in rows if _state(d, now)[0] == "ONLINE"]
    names = join([t.name for t, _ in rows])
    if len(on) == len(rows):
        return Part(f"There are {len(rows)} ESP32 boards, and all of them are online: {names}.", **kw)
    off = [f"{t.the} {_state(d, now)[1]}" for t, d in rows if _state(d, now)[0] != "ONLINE"]
    return Part(f"There are {len(rows)} ESP32 boards ({names}). {len(on) or 'None'} of them {'is' if len(on) == 1 else 'are'} online"
                + (f": {join([t.name for t in on])}." if on else "."), details=off[:5], **kw)


def versions(db: Session, now: datetime) -> Part:
    """'Which firmware is on the boards?' - what each board itself reported."""
    rows = [(entities.of_device(d), d) for d in entities.real_devices(db)
            if d.device_type in (DeviceType.MASTER_CONTROLLER, DeviceType.SENSOR_NODE, DeviceType.CAMERA)]
    kw = dict(intent="device_current_status", sources=[src(DEVICES, now)], as_of=now, link={"label": "Open Devices", "to": "/admin/devices"})
    said = [(t, d) for t, d in rows if d.firmware_version]
    if not said:
        return Part("No board has reported its version yet.", route=CANNOT, state="unknown", confidence=base.LOW, **kw)
    line = [f"{t.the}: {d.firmware_version}" + ("" if _state(d, now)[0] == "ONLINE" else f", reported {ago(d.last_seen_at, now)}" if d.last_seen_at else "") for t, d in said]
    none = [t.name for t, d in rows if not d.firmware_version]
    return Part("The boards report these versions:", details=line[:8] + ([f"No version from {join(none)}."] if none else []), **kw)


def robots(db: Session, now: datetime) -> Part:
    rows = [(entities.of_device(d), d) for d in entities.real_devices(db) if d.device_type == DeviceType.ROBOT]
    kw = dict(intent="robot_monitoring", sources=[places(), src(DEVICES, now)], as_of=now, link={"label": "Open Robots", "to": "/robots"})
    if not rows:
        return Part("No robot is registered in the portal.", state="unknown", **kw)
    names = join([t.the.replace("The ", "the ") + (f" ({t.info['place']})" if t.info.get("place") else "") for t, _ in rows])
    return Part(f"{cap({1: 'one robot', 2: 'two robots'}.get(len(rows), f'{len(rows)} robots'))}: {names}.",
                details=[f"{t.the} {_state(d, now)[1]}" for t, d in rows], **kw)


def robots_state(db: Session, now: datetime, asked: Optional[str] = None) -> Part:
    """asked: "online" | "offline" when the question was which ones."""
    rows = [(entities.of_device(d), d) for d in entities.real_devices(db) if d.device_type == DeviceType.ROBOT]
    off = [(t, d) for t, d in rows if _state(d, now)[0] == "OFFLINE"]
    kw = dict(intent="device_current_status", sources=[src(DEVICES, now)], as_of=now, subject="robots", link={"label": "Open Robots", "to": "/robots"})
    if not rows:
        return Part("No robot is registered in the portal.", **{**kw, "state": "unknown"})
    if len(rows) == 2 and len(off) == 2:
        return Part("Both robots are offline: " + join([t.the.replace("The ", "the ") for t, _ in rows]) + (f". The last data came {ago(max(seen), now)}." if (seen := [utc(d.last_seen_at) for _, d in rows if d.last_seen_at]) else ". Neither has ever sent data."),
                    limits=[NOT_ABSENT], **kw)
    none = asked == "online" and not any(_state(d, now)[0] == "ONLINE" for _, d in rows) or asked == "offline" and not off
    return Part((f"No robot is {asked}. " if none else "") + " ".join(f"{t.the} {_state(d, now)[1]}" for t, d in rows), limits=[NOT_ABSENT] if off else [], **kw)


def robots_moving(db: Session, now: datetime, yes_no: bool = False) -> Optional[Part]:
    """'Which robot is moving?' - each robot by its own speeds."""
    rows = [(t, robot_moving(db, t, now, yes_no=False)) for t in map(entities.get, ("ur5e", "fanuc")) if t is not None]
    rows = [(t, p) for t, p in rows if p is not None]
    if not rows:
        return None
    known = [(t, p) for t, p in rows if p.route != CANNOT]
    p = Part(" ".join(p.text for _, p in known) or "I can't see that now: neither robot sends data.", "robot_monitoring", sources=[src(DEVICES, now)], as_of=now, subject="robots",
             link={"label": "Open Robots", "to": "/robots"}, limits=["Keep out of the robot's reach: it can start at any time."],
             details=[f"{t.the} sends no data at the moment." for t, q in rows if q.route == CANNOT and known])
    if not known:
        p.route, p.state, p.confidence = CANNOT, "stale", base.LOW
    return p


def lid(db: Session, t: Thing, now: datetime) -> Optional[Part]:
    """'Is the reusable bin open?' - what its lid switch last said."""
    d = next(iter(entities.devices_of(db, t)), None)
    shut = (d.component_state or {}).get("lid_closed") if d is not None else None
    if shut is None:
        return None
    kw = dict(intent="device_current_status", sources=[src(DEVICES, now)], subject=t.id, as_of=utc(d.last_seen_at) or now)
    word = "closed" if shut else "open"
    if _state(d, now)[0] != "ONLINE":
        return Part(f"I can't confirm it: the reusable bin is offline. Its last report said that the lid is {word}.", route=CANNOT, state="stale", confidence=base.LOW, **kw)
    return Part(f"The lid of the reusable bin is {word}. The bin reported it {ago(d.last_seen_at, now)}.", **kw)


def pc_used(db: Session, t: Thing, now: datetime) -> Optional[Part]:
    """'Is anybody using PC-08?' - whether somebody is signed in, never who."""
    d = next(iter(entities.devices_of(db, t)), None)
    if d is None or _state(d, now)[0] != "ONLINE":
        return status(db, t, now)
    user = (d.component_state or {}).get("os_user")
    return Part(f"{t.the} is in use: somebody is signed in." if user else f"{t.the} is free: nobody is signed in.", "device_current_status", sources=[src(DEVICES, now)], subject=t.id,
                as_of=utc(d.last_seen_at), limits=["Somebody may sit there without being signed in."] if not user else [])


def bins(db: Session, now: datetime) -> Optional[Part]:
    """'Is the bin online?' - there are two."""
    ts = [t for t in map(entities.get, ("consumables_bin", "reusable_bin")) if t is not None and entities.devices_of(db, t)]
    if not ts:
        return None
    st = [(t, *_state(entities.devices_of(db, t)[0], now)) for t in ts]
    kw = dict(intent="device_current_status", sources=[src(DEVICES, now)], as_of=now, link={"label": "Open Devices", "to": "/admin/devices"})
    if len(st) == 2 and all(w == "ONLINE" for _, w, _ in st):
        return Part(f"Both bins are online: {join([t.the.replace('The ', 'the ') for t, _, _ in st])}.", **kw)
    return Part(" ".join(f"{t.the} {c}" for t, _, c in st), limits=[NOT_ABSENT] if any(w == "OFFLINE" for _, w, _ in st) else [], **kw)


def _with_names(db: Session, title: str) -> str:
    """The title of an alert in everyday words: the lab's name in the place of its code, "UR5e" and not "UR5e (physical)"."""
    title = re.sub(r"\s*\(physical\)", "", title)

    def name(m):
        lab = db.scalar(select(Lab).where(Lab.code == m[2].upper()))
        return f"{m[1]}the {lab.name}" if lab else m[0]
    return re.sub(r"(?i)\b(at |in )?(LAB_\d+)\b", lambda m: name(m).replace("at the ", "in the ", 1) if m[1] else name(re.match(r"()(.*)", m[0])), title)


def advice(db: Session, t: Thing, now: datetime, days: int = 30) -> Optional[Part]:
    """'How can we make the UR5e better?' - only what its own records suggest: state, reports, alerts that come back."""
    from app.services.agent import DEFAULT_PLAN, PLAYBOOK, _norm_title
    devs = entities.devices_of(db, t)
    if not devs:
        return None
    d, todo = devs[0], []
    word, _ = _state(d, now)
    if word in ("OFFLINE", "NEVER"):
        todo.append(f"Get it online again. {_WHY_OFF.get(_group(t)) or 'Check its power and its network.'}")
    for i in db.scalars(select(Issue).where(Issue.device_id == d.id, Issue.status.in_(list(_OPEN))).order_by(Issue.created_at)).all()[:2]:
        todo.append(f"Solve the open report: {i.title}.")
    al = db.scalars(select(Alert).where(Alert.device_id == d.id, Alert.created_at >= now - timedelta(days=days))).all()
    for title, n in Counter(_norm_title(a.title) for a in al).most_common(2):
        if n >= 2:
            plan = next((x for rx, x in PLAYBOOK if re.search(rx, title.lower())), DEFAULT_PLAN)
            name = _with_names(db, next(a.title for a in reversed(al) if _norm_title(a.title) == title))
            todo.append(f"\"{name}\" came {n} times in {days} days. First step: {plan['steps'][0]}")
    the = t.the[:1].lower() + t.the[1:] if t.the.startswith("The ") else t.the
    kw = dict(intent="maintenance_current_issue", sources=[src(DEVICES, now), src(ISSUES, now), src(ALERTS, now)], as_of=now, subject=t.id,
              limits=["This comes only from the records of the portal."])
    if not todo:
        return Part(f"The records show nothing to improve on {the}: it reports normally, and no problem and no repeated alert is recorded.", confidence=base.MEDIUM, **kw)
    return Part(f"For {the} the records suggest {plural(len(todo), 'thing')}{':' if len(todo) > 1 else ' to do:'}", details=todo[:4], **kw) if len(todo) > 1 else Part(todo[0], **kw)


def drops(db: Session, t: Thing, now: datetime, days: int = 30) -> Part:
    """'What should we do about PC-06 going offline so often?' - how often it was, and what to look at first."""
    devs, hint = entities.devices_of(db, t), _WHY_OFF.get(_group(t)) or "Check its power and its network."
    kw = dict(intent="maintenance_current_issue", sources=[src(ALERTS, now), {"title": "Troubleshooting guide", "kind": "documented", "date": "2026-12-29"}], as_of=now, subject=t.id)
    todo = ["First compare the times with when the laptop was off: then nothing is wrong with the device itself.", "Then check its power, its cable or its Wi-Fi.", hint]
    if not devs:
        return Part(f"{t.the} {t.be('is', 'are')} not registered in the portal, so I can't see how often that happens.", details=todo, confidence=base.MEDIUM, **kw)
    n = db.scalar(select(func.sum(Alert.occurrences)).where(Alert.device_id.in_([d.id for d in devs]), Alert.title.ilike("%offline%"), Alert.created_at >= now - timedelta(days=days))) or 0
    the = t.the[:1].lower() + t.the[1:] if t.the.startswith("The ") else t.the
    off = _state(devs[0], now)[0] in ("OFFLINE", "NEVER")
    lead = f"{base.cap(the)} raised {plural(int(n), 'offline alert')} in the last {days} days." if n else \
        f"{status(db, t, now).text} In the last {days} days no new loss of its connection was recorded." if off else f"No loss of connection of {the} is recorded in the last {days} days."
    return Part(lead, details=todo, **kw)


def camera_people(d: Device) -> Optional[int]:
    cs = d.component_state or {}
    n = cs.get("people")
    if isinstance(n, int) and not isinstance(n, bool):
        return n
    return len(cs["activity"]) if isinstance(cs.get("activity"), list) else None


def _cams(db: Session) -> list[tuple[Thing, Device]]:
    return [(entities.of_device(d), d) for d in sorted(entities.real_devices(db), key=lambda d: d.device_uid)
            if d.device_type == DeviceType.SECURITY_CAMERA]


def cameras(db: Session, now: datetime, count: bool = False, only: Optional[set] = None) -> Part:
    rows = [(t, d) for t, d in _cams(db) if not only or t.id in only] or _cams(db)
    kw = dict(intent="person_current_location" if count else "device_current_status", sources=[src("Security cameras, live", now)], as_of=now,
              subject="cameras", link={"label": "Open Security camera", "to": "/admin/security"})
    if not rows:
        return Part("No security camera is registered.", state="unknown", **kw)
    lines = [f"{t.the} {_state(d, now)[1]}" for t, d in rows]
    if count:
        seen = [(t, camera_people(d)) for t, d in rows if _state(d, now)[0] == "ONLINE"]
        known = [(t, n) for t, n in seen if n is not None]
        if not known:
            return Part("The cameras give no number at the moment. " + " ".join(lines), route=CANNOT, state="unknown", confidence=base.LOW, **kw)
        text = " ".join(f"{t.the} sees {plural(n, 'person', 'people')}." for t, n in known)
        rest = [x for (t, d), x in zip(rows, lines) if t.id not in {k.id for k, _ in known}]
        return Part(" ".join([text, *rest]), confidence=base.MEDIUM,
                    limits=["Both cameras look at the same room, so their numbers must not be added up."] if len(known) > 1 else
                    ["The camera counts people in its picture; it does not prove who they are."], **kw)
    return Part(" ".join(lines), **kw)


def camera_door(db: Session, now: datetime) -> Part:
    """Which security camera has the door in its picture? By the areas the staff marked in the camera views."""
    from app.models import SecurityZone
    marked = set(db.scalars(select(SecurityZone.device_id).where(SecurityZone.kind == "DOOR")).all())
    names = [t.the for t, d in _cams(db) if d.id in marked]
    kw = dict(intent="camera_and_identity_limitations", sources=[src("Marked areas of the camera views", now)], as_of=now, subject="cameras")
    if not names:
        return Part("I can't confirm it: no door area is marked in the camera views.", route=CANNOT, state="unknown", confidence=base.LOW, **kw)
    return Part(f"{join(names)} {'shows' if len(names) == 1 else 'show'} the door.", **kw)


def camera_line(db: Session, now: datetime, lab: Optional[Lab] = None) -> Optional[str]:
    """'Camera 1 sees 1 person now.' - next to the door records, as a second sign without names."""
    seen = [(t, camera_people(d)) for t, d in _cams(db) if (lab is None or d.lab_id == lab.id) and _state(d, now)[0] == "ONLINE"]
    seen = [(t, n) for t, n in seen if n is not None]
    return " ".join(f"{t.the} sees {plural(n, 'person', 'people')} now." for t, n in seen) or None


def camera_doing(db: Session, now: datetime, lab: Optional[Lab] = None, only: Optional[set] = None) -> list[str]:
    """'Camera 1 sees 2 people: one standing near the UR5e and one bending or crouching.' Never a name: a camera track is
    a guess about who somebody is."""
    out = []
    for t, d in _cams(db):
        rows = [a for a in ((d.component_state or {}).get("activity") or []) if isinstance(a, dict) and a.get("posture")]
        if only and t.id not in only or not rows or lab is not None and d.lab_id != lab.id or _state(d, now)[0] != "ONLINE":
            continue
        one = []
        for a in rows[:6]:
            near = entities.find(str(a.get("near") or ""))
            one.append(f"one {str(a['posture']).strip()}" + (f" near {near[0].the.replace('The ', 'the ')}" if near else ""))
        n = max(len(rows), camera_people(d) or 0)
        out.append(f"{t.the} sees " + (f"one person: {one[0][4:]}." if n == 1 else f"{n} people: {join(one)}."))
    return out


def camera_list(db: Session, now: datetime) -> Part:
    n = len(_cams(db))
    return Part(f"{cap({1: 'one security camera', 2: 'two security cameras'}.get(n, f'{n} security cameras'))} in the room, and one small camera "
                "at the door system for QR codes and faces.", "camera_and_identity_limitations", sources=[src(DEVICES, now), places()],
                details=[f"{t.the}: {t.info.get('place', 'place not recorded')}." for t, _ in _cams(db)], as_of=now, subject="cameras")


def door(db: Session, now: datetime, lock: bool = False) -> Part:
    """Is the door open, or (`lock`) is it locked? Both as the door controller reports it."""
    rows = [d for d in entities.real_devices(db) if d.device_type == DeviceType.MASTER_CONTROLLER]
    kw = dict(intent="device_current_status", sources=[src("Door controller, live", now)], subject="lab_door")
    rows = [d for d in rows if d.door_closed is not None]
    if not rows:
        return Part("I can't confirm it: the door has not reported whether it is open.", route=CANNOT, state="unknown", confidence=base.LOW,
                    as_of=now, **kw)
    d = rows[0]
    word = "closed" if d.door_closed else "open"
    if _state(d, now)[0] != "ONLINE":
        return Part(f"I can't confirm it: the door controller is offline. Its last report, {at(d.last_seen_at, now)}, said {word}.",
                    route=CANNOT, state="stale", confidence=base.LOW, as_of=utc(d.last_seen_at), **kw)
    bolt = (d.component_state or {}).get("relay_locked")
    if lock and bolt is not None:
        return Part(f"The door is {'locked' if bolt else 'unlocked'} and {word}. The door controller reported it {ago(d.last_seen_at, now)}.", as_of=utc(d.last_seen_at), **kw)
    return Part(f"The door is {word}. The door controller reported it {ago(d.last_seen_at, now)}.",
                limits=["This is the door itself, not its lock."], as_of=utc(d.last_seen_at), **kw)


def face_check(db: Session, now: datetime) -> Part:
    d = next((d for d in entities.real_devices(db) if d.device_type == DeviceType.FACE_SERVER), None)
    kw = dict(intent="device_current_status", sources=[src(DEVICES, now)], as_of=now, subject="face_check")
    word, clause = _state(d, now) if d is not None else ("NEVER", "")
    if word == "ONLINE":
        return Part("The face check is running.", **kw)
    if word == "OFFLINE":
        return Part(f"The face check is not running. {clause.split('. ', 1)[-1]}", state="stale", **kw)
    return Part("I can't confirm that the face check works now: its program has not reported to the portal.", route=CANNOT, state="unknown",
                confidence=base.LOW, **kw)


def labs(db: Session, now: datetime) -> Part:
    rows = db.scalars(select(Lab).order_by(Lab.code)).all()
    active, rest = [x for x in rows if x.is_active], [x for x in rows if not x.is_active]
    return Part(f"There are {len(active)} active labs" + (f"; {len(rows)} are registered." if rest else "."), "equipment_physical_location",
                details=[x.name + (f" ({x.location})" if (x.location or "").strip() else "") for x in active]
                + ([f"Not active: {join([x.name for x in rest])}."] if rest else []), sources=[src("Laboratory list", now)], as_of=now,
                link={"label": "Open Laboratories", "to": "/labs"})


def lab_where(db: Session, lab: Lab, now: datetime) -> Part:
    where_ = (lab.location or "").strip()
    text = f"The {lab.name} ({lab.code}) is in {where_}." if where_ else f"{lab.code} is the {lab.name}. No room is recorded for it."
    return Part(text, "equipment_physical_location", sources=[src("Laboratory list", now)], as_of=now, route=None if where_ else CANNOT,
                state="current" if where_ else "unknown")


def robot_data(db: Session, t: Thing, question: str, now: datetime) -> Optional[Part]:
    """Joint angles, tool position, robot mode: from the robot's own last data."""
    from app.services import live_target
    d = next(iter(entities.devices_of(db, t)), None)
    it = live_target.intent_of(question)
    every = re.search(r"(?i)\bjoints?\b", question) is not None and not re.search(
        r"(?i)\bj ?[1-6]\b|\bjoint \d\b|\b(?:first|second|third|fourth|fifth|sixth) joint\b|\b(?:base|shoulder|elbow|wrist)\b", question)
    if d is None or not every and (it is None or it[0] not in ("joint", "tcp")):
        return None
    r = live_target.robot_live(d, now)
    if not _sends(r):
        p = status(db, t, now)
        p.text = f"There are no current joint values. {p.text}"
        return p
    if every:
        return Part(f"The {plural(len(r['joints']), 'joint')} of {t.the[:1].lower() + t.the[1:]} now: " + join([f"{j['name'].lower()} {j['deg']:.1f}°" for j in r["joints"]]) + ".",
                    "robot_monitoring", sources=[src(DEVICES, now)], as_of=utc(d.last_seen_at), subject=t.id) if r["joints"] else None
    kw = dict(intent="robot_monitoring", sources=[src(DEVICES, now)], as_of=utc(d.last_seen_at), subject=t.id)
    if it[0] == "tcp":
        x = r.get("tcp")
        return Part(f"The tool of {t.the[:1].lower() + t.the[1:]} is at x {num(x['x_mm'])} mm, y {num(x['y_mm'])} mm and z {num(x['z_mm'])} mm, measured from the robot's base."
                    if x else f"{t.the} does not report the position of its tool.", **kw)
    j = _joint(r, it[1])
    if j is None:
        return Part(f"{t.the} reports no value for that joint.", route=CANNOT, **{**kw, "state": "unknown"})
    v, name = j["vel_deg_s"], "" if j["name"].startswith("J") else f" ({j['name'].lower()})"
    turn = "" if v is None else " and does not move" if abs(v) < 0.3 else f" and turns with {abs(v):.1f}° per second"
    return Part(f"Joint {j['index']}{name} is at {j['deg']:.1f}°{turn}.", **kw)


def _joint(r: dict, m) -> Optional[dict]:
    """The joint a question names: "joint 3", "J3", "the elbow", "wrist 3"."""
    if m.group(1) or m.group(2):
        return next((j for j in r["joints"] if j["index"] == int(m.group(1) or m.group(2))), None)
    name = re.sub(r"\s*(\d)", r" \1", (m.group(3) or "").strip().lower())
    return next((j for j in r["joints"] if j["name"].lower() == name), None)


def robot_moving(db: Session, t: Thing, now: datetime, yes_no: bool = True) -> Optional[Part]:
    """'Is the UR5e moving?', 'What is it doing?' - from its own joint speeds, never from the motion sensor of the room."""
    from app.services import live_target
    d = next(iter(entities.devices_of(db, t)), None)
    if d is None:
        return None
    r = live_target.robot_live(d, now)
    kw = dict(intent="robot_monitoring", sources=[src(DEVICES, now)], subject=t.id, link={"label": "Open Robots", "to": "/robots"})
    the = t.the[:1].lower() + t.the[1:]
    if not _sends(r):
        return Part(f"I can't see that now: {the} sends no data. It last reported {at(d.last_seen_at, now)} ({ago(d.last_seen_at, now)})." if d.last_seen_at else
                    f"I can't see that now: {the} has not sent any data yet.", route=CANNOT, state="stale", as_of=utc(d.last_seen_at) or now, confidence=base.LOW,
                    limits=["Keep out of the robot's reach: without data nobody can see from here whether it moves."], **kw)
    moving, n = _moves(r)
    if moving is None:
        return Part(f"{t.the} is online, but it sends no speeds, so I can't say whether it moves.", route=CANNOT, state="unknown", as_of=utc(d.last_seen_at), confidence=base.LOW, **kw)
    lead = ("Yes. " if moving else "No. ") if yes_no else ""
    return Part(f"{lead}{t.the} is {_motion(moving, n)} right now.", as_of=utc(d.last_seen_at),
                limits=[] if moving else ["It can start at any time, so keep out of its reach."], **kw)


# -------------------------------------------------------------------------------------------------- stock ---
_ANY_PART = {"part", "piece", "item", "stock", "component", "thing", "unit"}


def _bins(db: Session) -> list[InventoryBin]:
    return list(db.scalars(select(InventoryBin).where(InventoryBin.is_active.is_(True)).order_by(InventoryBin.code)).all())


_VALUE = re.compile(r"^(\d[\d.,/]* ?(?:[kKMmµun]?(?:Ohm|Ω|ohm|F|V|W|A|m|H))?)\s+([^\d\W].*)$")


def _short(name: str) -> str:
    """As words in a sentence: 'Screws' -> 'screws', '10 kOhm resistors' -> 'resistors (10 kOhm)' ("about 26 10 kOhm resistors" reads badly)."""
    m = _VALUE.match(name)
    if m:
        return f"{m[2]} ({m[1]})"
    first = name.split(" ")[0]
    return name if any(c.isupper() for c in first[1:]) or any(c.isdigit() for c in first) else name[:1].lower() + name[1:]


def _one(name: str) -> str:
    """'Screws' -> 'screw'"""
    word, _, value = _short(name).partition(" (")
    return (word[:-1] if word.endswith("s") and not word.endswith("ss") else word) + (f" ({value}" if value else "")


def item_asked(db: Session, question: str) -> tuple[Optional[InventoryBin], Optional[dict], Optional[str]]:
    """(bin, saved item, None) for an item of a bin, (bin, None, word) for a part no bin knows, (bin, None, None) for 'parts'."""
    from app.services.inventory import items_out
    qw, bins = words(question), _bins(db)
    for b in bins:
        items = items_out(db, b) or [{"item_name": b.item_name, "tare_g": b.tare_g, "unit_mass_g": b.unit_mass_g,
                                      "calibrated_at": b.calibrated_at, "is_selected": True}]
        for it in sorted(items, key=lambda i: not i["is_selected"]):
            if {w for w in words(it["item_name"]) if not w.isdigit() and w not in ("kohm", "ohm", "red")} & qw:
                return b, it, None
    known = {"screw", "resistor", "capacitor", "led", "nut", "washer", "diode", "transistor", "jumper", "pin", "nail", "spring", "bearing"}
    other = sorted(qw & {next(iter(words(w)), w) for w in known})
    return (bins[0] if bins else None), None, (other[0] if other else None)


def item_words(db: Session) -> str:
    """The words of the saved items: "red LEDs" is an item, not a question about something red."""
    from app.services.inventory import items_out
    return " ".join(i["item_name"] for b in _bins(db) for i in items_out(db, b)) + " red green blue yellow white orange small big large long short"


_PLURALS = {"led": "LEDs", "screw": "screws", "resistor": "resistors"}


def stock(db: Session, question: str, now: datetime, reliable: bool = False, how: bool = False) -> Part:
    """How many pieces are left: only for the item the scale is set to, and only with its own calibration."""
    from app.services.inventory import bin_out
    b, it, unknown = item_asked(db, question)
    kw = dict(intent="inventory_current_estimate", sources=[src(STOCK, now)], subject="consumables_bin",
              link={"label": "Open Consumables", "to": "/admin/equipment?tab=consumables"})
    if b is None:
        return Part("No consumables bin is set up yet, so there is no count.", route=CANNOT, state="unknown", as_of=now, confidence=base.LOW, **kw)
    o = bin_out(db, b, now)
    if unknown:
        w = _PLURALS.get(unknown, unknown + "s")
        return Part(f"No bin counts {w}. The consumables bin is set to {_short(b.item_name)}.", route=CANNOT, state="unknown", as_of=now,
                    confidence=base.LOW, **kw)
    if it is not None and not it["is_selected"]:
        name = _short(it["item_name"])
        saved = it["unit_mass_g"] is not None and it["tare_g"] is not None
        return Part(f"I can't say how many {name} are left now: the scale is set to {_short(b.item_name)}."
                    + ("" if saved else f" The {name} have no saved calibration either."), route=CANNOT, state="unknown", as_of=now,
                    confidence=base.LOW, details=[f"A calibration for {name} is saved. Put their container on the scale and select "
                                                  f"{it['item_name']} on the Consumables page to get a count."] if saved else
                    [f"To count them, calibrate {name} on the Consumables page."], **kw)
    name = _short(b.item_name)
    if o["qty_est"] is None:
        why = "their calibration is not saved yet" if not o["calibrated"] else "the scale has not sent a weight yet"
        return Part(f"There is no count for the {name}: {why}.", route=CANNOT, state="unknown", as_of=now, confidence=base.LOW, **kw)
    seen = utc(o["last_reading_at"]) or now
    err = o["qty_err"]
    if o["quality"] != "VALID":
        return Part(f"The last known number is {o['qty_est']} {name}, from {at(seen, now).replace('on ', '')}. The bin has not reported since then "
                    f"({ago(seen, now)}), so this is not a current count.", state="stale", as_of=seen, confidence=base.LOW,
                    limits=["An offline scale does not mean that nothing is left."], **kw)
    if not o["settled"]:
        when = utc(o["measured_at"]) or seen
        return Part(f"The scale is moving or its container is off, so there is no current count. The last booked number is {o['qty_est']} {name}, from {at(when, now).replace('on ', '')}.",
                    state="stale", as_of=when, confidence=base.LOW, limits=["Ask again when the container is back and the number on the bin's display stands still."], **kw)
    text = f"About {o['qty_est']} {name} are left, estimated from the weight {ago(seen, now)}."
    if o["low"]:
        text += f" That is at or below the reorder level ({o['reorder_qty']})."
    det = []
    if how or reliable:
        det.append(f"({grams(o['mass_g'])} − {grams(o['tare_g'])}) ÷ {grams(o['unit_mass_g'])} ≈ {o['qty_est']}")
    spread = f", give or take {plural(err, 'piece')}" if err else ""
    limits = [f"It is an estimate{spread}. Only counting by hand is exact."] if reliable or how else \
        ["It is an estimate from the weight, not a count by hand."]
    return Part(text, as_of=seen, details=det, limits=limits, confidence=base.MEDIUM, followup=f"How are the {name.split(' (')[0].split()[-1]} counted?", **kw)


def all_stock(db: Session, now: datetime, uid: Optional[str] = None) -> Part:
    """'How much is left?' - everything that is counted now; uid: only the scale whose marker is in view."""
    bins = _bins(db)
    if uid:
        ids = set(db.scalars(select(Device.id).where(Device.device_uid == uid)))
        bins = [b for b in bins if b.device_id in ids] or bins
    if len(bins) == 1:
        return stock(db, bins[0].item_name, now)
    from app.services.inventory import bin_out
    outs = [bin_out(db, b, now) for b in bins]
    good = [o for o in outs if o["qty_est"] is not None and o["quality"] == "VALID" and o["settled"] and not o["odd_weight"]]
    moving = [o for o in outs if o["qty_est"] is not None and o["quality"] == "VALID" and o not in good]
    old = [o for o in outs if o["qty_est"] is not None and o["quality"] != "VALID"]
    none = [_short(o["item_name"]) for o in outs if o["qty_est"] is None]
    say = [f"{o['qty_est']} {_short(o['item_name'])}" for o in good]
    low = [_short(o["item_name"]) for o in good if o["low"]]
    kw = dict(intent="inventory_current_estimate", sources=[src(STOCK, now)], subject="consumables_bin", confidence=base.MEDIUM,
              link={"label": "Open Consumables", "to": "/admin/equipment?tab=consumables"})
    det = ([f"At or below the reorder level: {join(low)}."] if low else []) \
        + [f"{cap(_short(o['item_name']))}: {o['qty_est']} at the last report, {ago(o['last_reading_at'], now)}." for o in old[:4]] \
        + [f"{cap(_short(o['item_name']))}: the scale is moving or its container is off. The last booked number is {o['qty_est']}." for o in moving[:4]] \
        + ([f"No count for the {join(none)}: no saved calibration or no weight yet."] if none else [])
    if not good:
        return Part("There is no current count: no scale has sent a weight that can be counted.", details=det, route=CANNOT, state="unknown", as_of=now, **{**kw, "confidence": base.LOW})
    if len(good) > 3:
        return Part(f"{len(good)} items are counted now.", details=[f"{cap(_short(o['item_name']))}: about {o['qty_est']}" for o in good[:8]] + det, as_of=now,
                    limits=["Counted by weight, so every number is an estimate."], **kw)
    return Part(f"About {join(say)} are left.", details=det, as_of=min(utc(o["last_reading_at"]) or now for o in good),
                limits=["Counted by weight, so every number is an estimate."], **kw)


def exactly(db: Session, question: str, now: datetime) -> Part:
    """'Are there exactly 26?' - the scale can only say about."""
    p = stock(db, question, now, reliable=True)
    if p.state == "current" and p.route is None:
        p.text = "Not proven to the piece. " + p.text
    return p


def low_stock(db: Session, now: datetime) -> Part:
    from app.services.inventory import bin_out
    outs = [bin_out(db, b, now) for b in _bins(db)]
    kw = dict(intent="inventory_current_estimate", sources=[src(STOCK, now)], as_of=now, confidence=base.MEDIUM,
              link={"label": "Open Consumables", "to": "/admin/equipment?tab=consumables"})
    if not outs:
        return Part("No consumables bin is set up yet.", **{**kw, "state": "unknown"})
    low = [o for o in outs if o["low"]]
    rest = [f"{cap(o['item_name'])}: about {o['qty_est']}" + (f", reorder at {o['reorder_qty']}" if o["reorder_qty"] is not None else "")
            for o in outs if o["qty_est"] is not None and not o["low"]]
    none = [f"No count: {_short(o['item_name'])}" for o in outs if o["qty_est"] is None]
    if low:
        return Part(f"{join([cap(o['item_name']) for o in low])} should be reordered: about {join([str(o['qty_est']) for o in low])} left.",
                    details=rest + none, **kw)
    return Part("Nothing is below its reorder level.", details=rest + none, limits=["Only the item on the scale is counted."], **kw)


def calibration(db: Session, question: str, now: datetime) -> Optional[Part]:
    """The saved calibration of one item: weight of one piece, empty container, in use or not."""
    from app.services.inventory import bin_out
    b, it, unknown = item_asked(db, question)
    if b is None:
        return None
    q = question.lower()
    kw = dict(intent="inventory_calibration", sources=[src("Saved calibration", now)], subject="consumables_bin",
              link={"label": "Open Consumables", "to": "/admin/equipment?tab=consumables"})
    if unknown:
        return Part(f"No calibration is saved for {_PLURALS.get(unknown, unknown + 's')}.", state="unknown", route=CANNOT, as_of=now, **kw)
    if it is None:
        it = {"item_name": b.item_name, "tare_g": b.tare_g, "unit_mass_g": b.unit_mass_g, "calibrated_at": b.calibrated_at, "is_selected": True}
    name, one, when = _short(it["item_name"]), _one(it["item_name"]), utc(it.get("calibrated_at"))
    if it["unit_mass_g"] is None or it["tare_g"] is None:
        return Part(f"No calibration is saved for the {name}, so the portal shows no count for them. "
                    f"The scale is set to {_short(b.item_name)}." if not it["is_selected"] else
                    f"No calibration is saved for the {name}, so the portal shows no count for them.", state="unknown", as_of=now, **kw)
    since = f" (calibrated {day(when, now)})" if when else ""
    if re.search(r"\b(tare|container|empty|box)\b", q) and not re.search(r"\b(valid|correct|current|ok|good|one|single|piece)\b", q):
        return Part(f"The empty container of the {name} weighs {grams(it['tare_g'])}{since}.", as_of=when or now, **kw)
    if re.search(r"\b(one|single|each|per|unit|average|a)\b.*\b(piece|screw|resistor|led|part|weigh\w*|mass)\b|\bhow heavy\b|\bweight of\b", q) \
            and not re.search(r"\b(valid|calibrat\w*)\b", q):
        return Part(f"One {one} weighs {grams(it['unit_mass_g'])} on average{since}.", as_of=when or now,
                    limits=["Learned from a known number of pieces, not weighed one by one."], **kw)
    numbers = f"{grams(it['unit_mass_g'])} per piece, empty container {grams(it['tare_g'])}"
    if not it["is_selected"]:
        return Part(f"A calibration for {name} is saved ({numbers}), but it is not in use: the scale is set to {_short(b.item_name)}.",
                    as_of=when or now, limits=["Before counting, select the item and put its own container on the scale."], **kw)
    o = bin_out(db, b, now)
    text = f"Yes, a calibration for {name} is saved and in use: {numbers}{since}."
    if o["quality"] != "VALID":
        text += " But the bin is not reporting at the moment."
    return Part(text, as_of=when or now, limits=["The scale cannot see whether the right container is on it."], **kw)


def count_numbers(db: Session, question: str, now: datetime) -> Optional[Part]:
    """The item's own numbers next to the explanation of the method."""
    from app.services.inventory import bin_out
    b, it, _ = item_asked(db, question)
    if b is None:
        return None
    kw = dict(intent="inventory_count_method", sources=[src("Saved calibration", now)], as_of=now, subject="consumables_bin")
    if it is not None and not it["is_selected"]:
        if it["unit_mass_g"] is None or it["tare_g"] is None:
            return Part(f"The {_short(it['item_name'])} have no saved calibration yet.", state="unknown", **kw)
        return Part(f"Saved for {_short(it['item_name'])}: {grams(it['unit_mass_g'])} per piece, empty container {grams(it['tare_g'])}. "
                    f"At the moment the scale is set to {_short(b.item_name)}.", **kw)
    o = bin_out(db, b, now)
    asked = {w.rstrip("s") for w in re.findall(r"\b(?:screw|resistor|led|capacitor|nut|bolt|washer|diode|transistor|spacer)s?\b", question.lower())}
    if o["qty_est"] is None or o["mass_g"] is None or asked and not any(w in b.item_name.lower() for w in asked):
        return None
    return Part(f"Latest weighing of {_short(b.item_name)}: ({grams(o['mass_g'])} − {grams(o['tare_g'])}) ÷ {grams(o['unit_mass_g'])} ≈ {o['qty_est']}.",
                state="current" if o["quality"] == "VALID" else "stale", **{**kw, "as_of": utc(o["last_reading_at"])})


def loans(db: Session, now: datetime, staff: bool, span: Optional[tuple] = None, back: bool = False, assets: Optional[list] = None, user: Optional[User] = None, me: bool = False,
          asked_who: bool = False) -> Part:
    """What was borrowed or returned in a time; without a time only the last one. Names of other people are for the staff."""
    q = select(AssetTransaction).where(AssetTransaction.action == ("RETURN" if back else "CHECKOUT")).order_by(AssetTransaction.created_at.desc())
    if assets:
        q = q.where(AssetTransaction.asset_id.in_([a.id for a in assets]))
    if user is not None:
        q = q.where(AssetTransaction.user_id == user.id)
    if span:
        q = q.where(AssetTransaction.created_at >= span[0], AssetTransaction.created_at < span[1])
    rows, word = db.scalars(q if span else q.limit(1)).all(), "returned" if back else "borrowed"
    kw = dict(intent="equipment_physical_location", sources=[src("Borrowing records", now)], as_of=now, subject="reusable_bin",
              link={"label": "Open Reusables", "to": "/admin/equipment?tab=reusables"} if staff else None)
    who = "You" if me else user.full_name if user is not None else ""
    when = span[2] if span else ""
    of = f" of {entities.of_asset(assets[0]).the.replace('The ', 'the ')}" if assets and len(assets) == 1 else " of these items" if assets else ""
    if not rows:
        if who:
            return Part(f"{who} {word} nothing{' ' + when if when else ''}, by the records.", **kw)
        if of or not span:
            return Part(f"No {'return' if back else 'loan'}{of} is recorded{' ' + when if when else ''}.", **kw)
        return Part(f"Nothing was {word} {when}, by the records.", **kw)
    names = {a.id: a.name for a in db.scalars(select(Asset).where(Asset.id.in_({r.asset_id for r in rows}))).all()}
    people = {u.id: u.full_name for u in db.scalars(select(User).where(User.id.in_({r.user_id for r in rows}))).all()} if staff and not who else {}
    by = f", by {join(sorted(people.values()))}" if 0 < len(people) <= 4 else f", by {len(people)} people" if people else ""
    if not span:
        return Part(f"The last {'return' if back else 'loan'}: {names[rows[0].asset_id]}, {at(rows[0].created_at, now).replace('on ', '')}{by}.", **kw)
    n = Counter(names[r.asset_id] for r in rows)
    if len(n) == 1:
        if asked_who and people:
            by = f", by {join(sorted(people.values()))}"
        name, times = next(iter(n)), "" if len(rows) == 1 else f", {len(rows)} times"
        text = f"You {word} {name} {when}{times}." if me else f"{who} {word} {name} {when}{times}." if who else f"{name} was {word} {when}{times}{by}."
        return Part(f"{text} The last time was {at(rows[0].created_at, now)}." if len(rows) > 1 else text, **kw)
    text = f"{who} {word} {len(n)} items {when}" if who else f"{len(n)} items were {word} {when}"
    last, one_day = {}, when in ("today", "yesterday") or when.startswith("on ")
    for r in rows:
        last.setdefault(names[r.asset_id], r.created_at)
    said = lambda t: f"at {hm(t)}" if one_day else at(t, now).replace("on ", "")  # noqa: E731
    if asked_who and people:
        per = Counter(people[r.user_id] for r in rows)
        return Part(f"{text}{f', {len(rows)} times in total' if len(rows) > len(n) else ''}, by {join([k for k, _ in per.most_common(8)])}{' and others' if len(per) > 8 else ''}.",
                    details=[f"{k}: {plural(c, 'time') if c > 1 else 'once'}" for k, c in per.most_common(8)] if 1 < len(per) < len(rows) else [], **kw)
    return Part(f"{text}{f', {len(rows)} times in total' if len(rows) > len(n) else ''}{by}.",
                details=[f"{k}: {plural(c, 'time') if c > 1 else 'once'}, last {said(last[k])}" for k, c in n.most_common(8)], **kw)


def parts_by(db: Session, span: tuple, now: datetime) -> Part:
    """'Who took screws yesterday?' - the scale knows no people; a name is who was alone inside at that moment."""
    from app.services.assistant.records import parts_taken
    p = parts_taken(db, *span, now, False)
    rows = db.scalars(select(InventoryTransaction).where(InventoryTransaction.kind == "WITHDRAWAL", InventoryTransaction.recorded_at >= span[0], InventoryTransaction.recorded_at < span[1])).all()
    if not rows:
        return p
    n = Counter()
    for t in rows:
        n[t.user_id] += abs(t.delta_qty_est or 0)
    people = {u.id: u.full_name for u in db.scalars(select(User).where(User.id.in_([k for k in n if k]))).all()}
    p.details = [f"{people[k]} was the only person recorded inside: about {plural(c, 'piece')}" for k, c in n.most_common(5) if k in people]
    if rest := sum(c for k, c in n.items() if k not in people):
        p.details.append(f"Nobody or several people were recorded inside: about {plural(rest, 'piece')}")
    p.limits = ["The bin does not recognise people or the kind of part. The names come from the door records, the numbers from the weight."]
    p.subject = "consumables_bin"
    return p


def taken(db: Session, question: str, now: datetime, staff: bool, kind: str = "WITHDRAWAL", span: Optional[tuple] = None) -> Part:
    """The last recorded withdrawal or refill. The name is a guess from the door records, and says so."""
    b, it, _ = item_asked(db, question)
    q = select(InventoryTransaction).where(InventoryTransaction.kind == kind).order_by(InventoryTransaction.recorded_at.desc())
    if span:
        q = q.where(InventoryTransaction.recorded_at >= span[0], InventoryTransaction.recorded_at < span[1])
    t = db.scalar(q.where(InventoryTransaction.bin_id == b.id) if b else q)
    word = {"WITHDRAWAL": "taken out", "REFILL": "added"}[kind]
    kw = dict(intent="inventory_current_estimate", sources=[src("Stock changes", now)], subject="consumables_bin")
    if t is None:
        return Part(f"No parts are recorded as {word} {span[2] if span else 'yet'}.", state="unknown", as_of=now, **kw)
    n = abs(t.delta_qty_est) if t.delta_qty_est is not None else None
    many = f"{n} {'piece was' if n == 1 else 'pieces were'}" if n is not None else "Parts were"
    who = db.get(User, t.user_id) if t.user_id else None
    if not staff:
        who = None
    text = f"{many} {word} {at(t.recorded_at, now)}" + (f", when {who.full_name} was the only person recorded inside." if who else ".")
    return Part(text, as_of=utc(t.recorded_at), state="historical", confidence=base.MEDIUM,
                limits=["The bin does not recognise people. The name comes from the door records of that moment."] if who else
                ["Nobody is named: the bin does not recognise people."], **kw)


def counted(db: Session, question: str, now: datetime, staff: bool) -> Part:
    """The last count by hand (kind COUNT) of the asked part."""
    b, it, _ = item_asked(db, question)
    q = select(InventoryTransaction).where(InventoryTransaction.kind == "COUNT").order_by(InventoryTransaction.recorded_at.desc())
    kw = dict(intent="inventory_current_estimate", sources=[src("Stock changes", now)], subject="consumables_bin", limits=["The scale itself weighs all the time; this is about counts by hand."])
    t = db.scalar(q.where(InventoryTransaction.bin_id == b.id) if b else q)
    if t is None:
        return Part("No count by hand is recorded yet.", state="unknown", as_of=now, **kw)
    who = db.get(User, t.recorded_by_id) if staff and t.recorded_by_id else None
    many = f": {plural(t.actual_count, 'piece')}" if t.actual_count is not None else ""
    return Part(f"The last count by hand was {at(t.recorded_at, now)}{', by ' + who.full_name if who else ''}{many}.", as_of=utc(t.recorded_at), state="historical", **kw)


def how_many(db: Session, rows: list, now: datetime) -> Part:
    """'How many breadboards do we have?' - by the equipment list."""
    names = [r.name for r in rows]
    here, out = [r for r in rows if r.bin_item and r.holder_id is None], [r for r in rows if r.holder_id is not None]
    det = ([f"In the reusable bin now: {join([r.name for r in here[:8]])}."] if here else []) + ([f"Borrowed at the moment: {len(out)}."] if out else [])
    return Part(f"{'One is' if len(rows) == 1 else f'{len(rows)} are'} in the equipment list: {join(names[:8])}{' and more' if len(names) > 8 else ''}.", "inventory_current_estimate",
                details=det, sources=[src(LIST, now)], as_of=now)


def clock(now: datetime) -> Part:
    t = local(now)
    return Part(f"It is {hm(now)} on {t:%A}, {t.day} {t:%B %Y}.", "unknown_or_ambiguous", sources=[src("Clock of the portal", now)], as_of=now)


def borrowed(db: Session, now: datetime, staff: bool, late: bool = False) -> Part:
    rows = db.scalars(select(Asset).where(Asset.holder_id.is_not(None)).order_by(Asset.checked_out_at)).all()
    kw = dict(intent="equipment_physical_location", sources=[src("Borrowing records", now)], as_of=now, subject="reusable_bin",
              link={"label": "Open Reusables", "to": "/admin/equipment?tab=reusables"})
    if not rows:
        return Part("Nothing is borrowed at the moment.", **kw)
    if late:
        from app.services.assistant.people import LOAN
        rows = [a for a in rows if a.checked_out_at is not None and now - utc(a.checked_out_at) > LOAN]
        kw["limits"] = ["An item counts as late after 24 hours."]
        if not rows:
            return Part("No borrowed item is late.", **kw)

    def line(a):
        who = db.get(User, a.holder_id) if staff else None
        return a.name + (f": {who.full_name}" if who else "") + (f", since {at(a.checked_out_at, now).replace('on ', '')}" if a.checked_out_at else "")
    if len(rows) == 1:
        return Part(f"One item is {'late' if late else 'borrowed'}: {line(rows[0])}.", **kw)
    return Part(f"{len(rows)} items are {'late' if late else 'borrowed'}.", details=[line(a) for a in rows[:10]], **kw)


def reusable_contents(db: Session, now: datetime, lead: bool = False) -> Part:
    """What lies in the reusable bin; `lead`: the question was what one can borrow."""
    rows = db.scalars(select(Asset).where(Asset.bin_item.is_(True), Asset.status != "RETIRED").order_by(Asset.name)).all()
    inside = [a.name for a in rows if a.holder_id is None]
    who = {u.id: u.full_name for u in db.scalars(select(User).where(User.id.in_([a.holder_id for a in rows if a.holder_id]))).all()} if base.STAFF.get() else {}
    out = [a.name + (f" (by {who[a.holder_id]})" if a.holder_id in who else "") for a in rows if a.holder_id is not None]
    kw = dict(intent="inventory_current_estimate", sources=[src("Borrowing records", now)], as_of=now, subject="reusable_bin",
              link={"label": "Open Reusables", "to": "/admin/equipment?tab=reusables"})
    if not rows:
        return Part("No item of the reusable bin is registered.", state="unknown", **kw)
    if lead:
        return Part(f"You can borrow {join(inside)} from the reusable bin now." if inside else "Nothing at the moment: everything from the reusable bin is borrowed.",
                    details=[f"Borrowed at the moment: {join(out)}."] if out and inside else [], **kw)
    return Part(f"In the reusable bin now: {join(inside)}." if inside else "The reusable bin is empty by the records.",
                details=[f"Borrowed: {join(out)}."] if out else [], limits=["That is what the records say; the bin does not look inside itself."], **kw)


# --------------------------------------------------------------------------------------------------- room ---
_M = {"temperature": r"temperature|warm|hot|cold|cool|degrees|heat|celsius", "humidity": r"humid\w*|moisture", "smoke": r"smoke|gas(?:es)?|air quality",
      "flame": r"flames?|fire|burning", "motion": r"motion|moving|moves|movement"}


def metrics_asked(q: str) -> list[str]:
    return [m for m, rx in _M.items() if re.search(rf"\b(?:{rx})\b", q)]


def room(db: Session, question: str, now: datetime, lab: Optional[Lab] = None, asked: Optional[list] = None, hazard_first: bool = True) -> Part:
    """The newest values of the environment node. An old value is never given as the value now."""
    from app.services import environment
    labs_ = [lab] if lab is not None else [x for x in db.scalars(select(Lab).order_by(Lab.code)).all()]
    views = [(x, environment.latest(db, x, now)) for x in labs_]
    kw = dict(sources=[src(ROOM, now)], subject="environment_node", link={"label": "Open Lab Equipment", "to": "/admin/equipment?tab=environment"})
    views = [(x, v) for x, v in views if v["node"] is not None and any((v["metrics"].get(m) or {}).get("value") is not None for m in _M)]
    asked = metrics_asked(question.lower()) if asked is None else asked
    danger = bool(set(asked) & {"smoke", "flame"})
    intent = "environment_alert_status" if danger else "environment_current_reading"
    if not views:
        return Part(f"There is no sensor box in {'the ' + lab.name if lab else 'a lab'} that has reported, so I can't say.", intent, route=CANNOT,
                    state="unknown", as_of=now, confidence=base.LOW, **kw)
    x, v = views[0]
    seen = utc(v["node"].get("last_seen_at") if isinstance(v["node"], dict) else v["node"].last_seen_at)
    fresh = seen is not None and (now - seen).total_seconds() <= 300
    m = v["metrics"]

    old = {k: utc(m[k]["at"]) for k in _M if fresh and (m.get(k) or {}).get("quality") in ("STALE", "OUT_OF_RANGE")}

    def val(k):
        return None if k in old else (m.get(k) or {}).get("value")
    t, h = val("temperature"), val("humidity")
    say = {"temperature": None if t is None else f"{t:.1f} °C", "humidity": None if h is None else f"{h:.0f} % humidity",
           "smoke": None if val("smoke") is None else ("smoke or gas" if val("smoke") >= 0.5 else "no smoke or gas"),
           "flame": None if val("flame") is None else ("a flame" if val("flame") >= 0.5 else "no flame"),
           "motion": None if val("motion") is None else ("motion" if val("motion") >= 0.5 else "no motion")}
    if not fresh:
        last = [s for k, s in say.items() if s and (k in asked or not asked) and k != "motion"]
        return Part(("There is no current reading: the environment node has never reported." if seen is None else
                     f"There is no current reading: the environment node last reported {at(seen, now)} ({ago(seen, now)}).")
                    + (f" The last {'value was' if len(last) == 1 else 'values were'} {join(last)}." if last else ""), intent, state="stale", as_of=seen,
                    confidence=base.LOW, limits=["While the node is offline, it cannot warn of smoke or a flame."] if danger or not asked else [], **kw)
    hot = [k for k in ("flame", "smoke") if (val(k) or 0) >= 0.5]
    if hot and (danger or not asked):
        what = join([{"flame": "flame sensor", "smoke": "gas and smoke sensor"}[k] for k in hot])
        return Part(f"The {what} {'is' if len(hot) == 1 else 'are'} triggered right now in the {x.name}. Check the room at once; if there is a fire, "
                    "leave and follow the building's fire procedure.", "environment_alert_status", as_of=seen,
                    limits=["Sunlight or a lamp can also trigger the flame sensor. It is not a certified fire alarm."] if "flame" in hot else
                    ["The sensor is not a certified gas alarm."], **kw)
    word = {"smoke": "smoke and gas"}
    if (gone := [k for k in asked if k in old]) and len(gone) == len(asked):
        k = gone[0]
        return Part(f"I can't say: the last {word.get(k, k)} value is old, from {at(old[k], now).replace('on ', '')} ({ago(old[k], now)}). The environment node itself still reports.",
                    intent, route=CANNOT, state="stale", as_of=old[k], confidence=base.LOW, limits=["Until the sensor reports again, it cannot warn. Look at the room itself."] if danger else [], **kw)
    if hot and hazard_first:                                   # "How warm is it?" while the flame sensor is triggered: that comes first
        first = room(db, question, now, lab, asked=hot)
        first.text += f" {room(db, question, now, lab, asked=asked, hazard_first=False).text}"
        return first
    if len(asked) == 1:
        k = asked[0]
        if say[k] is None:
            return Part(f"That is not measured in the {x.name}.", intent, route=CANNOT, state="unknown", as_of=now, confidence=base.LOW, **kw)
        text = {"temperature": f"It is {say['temperature']} in the {x.name}, measured {ago(seen, now)}.",
                "humidity": f"The humidity in the {x.name} is {h:.0f} %, measured {ago(seen, now)}." if h is not None else "",
                "smoke": f"No smoke or gas is reported in the {x.name} ({ago(seen, now)}).",
                "flame": f"No flame is reported in the {x.name} ({ago(seen, now)}).",
                "motion": f"The motion sensor reports {say['motion']} in the {x.name} right now." if say["motion"] == "motion" else
                          f"The motion sensor reports no motion in the {x.name} at the moment."}[k]
        limits = {"smoke": ["The node is not a certified gas or fire alarm."], "flame": ["The node is not a certified fire alarm."],
                  "motion": ["The sensor notices movement, not who it is."]}.get(k, [])
        return Part(text, intent, as_of=seen, limits=limits, **kw)
    show = [say[k] for k in (asked or _M) if say[k]]
    text = f"{x.name}: {join(show)}, measured {ago(seen, now)}."
    for k in (k for k in ("smoke", "flame") if k in asked and k in old):      # said in the answer itself, not only below it
        text += f" I can't say anything about {'smoke or gas' if k == 'smoke' else 'a flame'} now: that value is old, from {at(old[k], now).replace('on ', '')}."
    return Part(text, intent, as_of=seen,
                limits=([f"The {join([word.get(k, k) for k in old if k in asked or not asked])} value is old, so it says nothing about now."] if any(k in asked or not asked for k in old) else [])
                + (["The node is not a certified fire or gas alarm."] if danger or not asked else []), **kw)


def comfort(db: Session, question: str, now: datetime, lab: Optional[Lab] = None) -> Part:
    """"Is it too warm?" - the value now against the portal's own warning limit."""
    from app.core.config import settings
    q = question.lower()
    k = "humidity" if re.search(r"\bhumid|\bdry\b", q) else "temperature"
    p = room(db, question, now, lab, asked=[k])
    if p.route == CANNOT or p.state != "current" or " triggered right now" in p.text:
        return p
    m = re.search(r"(-?\d+(?:\.\d+)?) (?:°C|%)", p.text)
    if m is None:
        return p
    v = float(m[1])
    top, unit = (settings.ENV_HUMIDITY_HIGH, " %") if k == "humidity" else (settings.ENV_TEMP_HIGH_C, " °C")
    if re.search(r"\b(?:cold|cool|dry|low)\b", q):
        p.limits = [f"The portal has no limit for {'dry air' if k == 'humidity' else 'cold'}, only for more than {num(top, 0)}{unit}.", *p.limits]
        return p
    over, bad = v > top, re.search(r"\btoo\b|\bhigh\b", q) is not None
    p.text = f"{'Yes' if over == bad else 'No'}. {p.text}"
    p.limits = [f"The portal warns above {num(top, 0)}{unit}.", *p.limits]
    return p


# ------------------------------------------------------------------------------------ alerts and repairs ---
_OPEN = {IssueStatus.OPEN: "open", IssueStatus.ACKNOWLEDGED: "acknowledged", IssueStatus.IN_PROGRESS: "being worked on",
         IssueStatus.WAITING_FOR_PARTS: "waiting for parts"}
_DONE = {IssueStatus.RESOLVED: "resolved", IssueStatus.CLOSED: "closed", IssueStatus.REJECTED: "rejected"}


def issue(db: Session, i: Issue, now: datetime, asked_done: bool = False) -> Part:
    kw = dict(sources=[src(ISSUES, now)], as_of=now, subject=f"issue:{i.ticket_number or i.id}", link={"label": "Open Maintenance", "to": "/issues"})
    since = f"reported {at(i.created_at, now)} ({ago(i.created_at, now)})"
    name = f"{i.ticket_number}: {i.title}" if i.ticket_number else i.title
    if i.status in _DONE:
        end = utc(i.resolved_at or i.closed_at or i.updated_at)
        note = (i.resolution_notes or "").strip()
        return Part(("Yes. " if asked_done and i.status != IssueStatus.REJECTED else "") + f"\"{i.title}\" was {_DONE[i.status]}"
                    + (f" {at(end, now)}" if end else "") + ".", "maintenance_historical_issue", state="historical",
                    details=[f"What was done: {note[:200]}"] if note else [], **kw)
    return Part(("Not yet. " if asked_done else "") + f"{name}. It is {_OPEN.get(i.status, i.status.value.lower())}, with "
                f"{i.severity.value.lower()} severity, {since}.", "maintenance_current_issue", **kw)


def reported_by(db: Session, ticket: str, user: User) -> bool:
    return db.scalar(select(Issue.id).where(Issue.ticket_number.ilike(ticket), Issue.reporter_id == user.id)) is not None


def issue_by_ticket(db: Session, ticket: str, now: datetime) -> Part:
    i = db.scalar(select(Issue).where(Issue.ticket_number.ilike(ticket)))
    if i is None:
        return Part(f"There is no report with the number {ticket.upper()}.", "maintenance_current_issue", route=CANNOT, state="unknown",
                    sources=[src(ISSUES, now)], as_of=now, confidence=base.LOW)
    return issue(db, i, now)


def issues_about(db: Session, t: Optional[Thing], question: str, now: datetime, done: bool = False) -> Optional[Part]:
    """Reports about one thing: by its record, or by its name in the title."""
    rows = db.scalars(select(Issue).order_by(Issue.created_at.desc())).all()
    keep = []
    ids = {d.id for d in entities.devices_of(db, t)} if t is not None else set()
    key = words(t.name) if t is not None else words(question)
    for i in rows:
        if (i.device_id and i.device_id in ids) or (t is not None and t.asset is not None and i.asset_id == t.asset.id) \
                or (key and key <= words(f"{i.title} {i.description}")):
            keep.append(i)
    if not keep:
        return None
    open_ = [i for i in keep if i.status in _OPEN]
    if done or len(keep) == 1:
        return issue(db, (open_ or keep)[0], now, asked_done=done)
    if not open_:
        p = issue(db, keep[0], now)
        p.text = "No report about it is open. The latest one: " + p.text
        return p
    if len(open_) == 1:
        return issue(db, open_[0], now)
    return Part(f"{len(open_)} reports about it are open.", "maintenance_current_issue", sources=[src(ISSUES, now)], as_of=now,
                details=[_issue_line(i, now) for i in open_[:5]])


def findings(db: Session, t: Thing, now: datetime) -> list[str]:
    """What the records themselves show about one thing: its state, open alerts, old values, low stock. No guessed cause."""
    from app.services.live_target import robot_live
    devs = entities.devices_of(db, t)
    the, out = t.the[:1].lower() + t.the[1:] if t.the.startswith("The ") else t.the, []
    if not devs:
        return []
    d = devs[0]
    word, clause = _state(d, now)
    if word in ("OFFLINE", "PARTLY", "NEVER"):
        out.append(f"{t.the} {clause}")
    if d.device_type == DeviceType.ROBOT and (mode := robot_live(d, now)["safety_mode"]) not in (None, "NORMAL", "REDUCED"):
        out.append(f"The safety mode of {the} is {str(mode).replace('_', ' ').lower()}.")
    al = db.scalars(select(Alert).where(Alert.device_id.in_([x.id for x in devs]), Alert.is_resolved.is_(False)).order_by(Alert.created_at.desc())).all()
    al = [a for a in al if not (word == "OFFLINE" and "offline" in a.title.lower())]        # already said
    out += [f"An alert is open for {the}: {_with_names(db, a.title)} ({a.severity.value.lower()}, since {at(a.created_at, now).replace('on ', '')})." for a in al[:3]]
    if t.id == "environment_node" and word == "ONLINE":
        from app.services import environment
        lab = db.get(Lab, d.lab_id)
        for k, v in (environment.latest(db, lab, now)["metrics"] if lab else {}).items():
            if k in _M and v.get("quality") == "STALE" and v.get("at"):
                out.append(f"The {k} value is old: it came {ago(utc(v['at']), now)}.")
    if t.id == "consumables_bin" and base.STAFF.get():
        from app.services.inventory import bin_out
        for o in (bin_out(db, b, now) for b in _bins(db)):
            if o["low"] and o["qty_est"] is not None:
                out.append(f"Only about {o['qty_est']} {_short(o['item_name'])} are left; the reorder level is {o['reorder_qty']}.")
    return out


def wrong_with(db: Session, t: Thing, now: datetime, p: Optional[Part] = None) -> Optional[Part]:
    """'Is anything wrong with it?' - open reports (p) first, then what its own records show."""
    found = findings(db, t, now) if t.asset is None else []
    if p is not None and p.state != "historical":
        p.details += [x for x in found if x not in p.details]
        return p
    if not found:
        return p
    kw = dict(intent="maintenance_current_issue", sources=[src(DEVICES, now), src(ALERTS, now)], as_of=now, subject=t.id, limits=["The records do not show the cause."])
    if len(found) == 1:
        return Part(found[0], **kw)
    return Part(f"{len(found)} things about {t.the[:1].lower() + t.the[1:] if t.the.startswith('The ') else t.the} need a look.", details=found, **kw)


def _issue_line(i: Issue, now: datetime) -> str:
    return f"{i.title} ({i.severity.value.lower()}, {_OPEN.get(i.status, i.status.value.lower())}, reported {ago(i.created_at, now)})"


def who_repairs(db: Session, now: datetime, lab: Optional[Lab] = None) -> Part:
    """'Who works on the open problems?' (staff only)"""
    rows = [i for i in db.scalars(select(Issue).where(Issue.status.in_(list(_OPEN))).order_by(Issue.created_at)).all() if lab is None or i.lab_id == lab.id]
    kw = dict(intent="maintenance_current_issue", sources=[src(ISSUES, now)], as_of=now, link={"label": "Open Maintenance", "to": "/issues"})
    if not rows:
        return Part("No repair or problem is reported as open.", limits=["Only reported problems are known here."], **kw)

    def who(i):
        u = db.get(User, i.assigned_to_id) if i.assigned_to_id else None
        return u.full_name if u else "nobody is assigned"
    line = [f"{i.title}: {who(i)}" for i in rows]
    if len(rows) == 1:
        return Part(f"One problem is open. {line[0]}.", **kw)
    return Part(f"{len(rows)} problems are open.", details=line[:6] + ([f"and {len(rows) - 6} more"] if len(rows) > 6 else []), **kw)


def together(a: Part, b: Part) -> Part:
    """One answer to a question about two lists ("open alerts and unresolved faults")."""
    a.details = [*a.details[:4], b.text, *[x for x in b.details[:4] if x not in a.details]]
    a.sources = a.sources + [s for s in b.sources if s["title"] not in {x["title"] for x in a.sources}]
    a.limits = [*a.limits, *[x for x in b.limits if x not in a.limits]]
    return a


def open_issues(db: Session, now: datetime, lab: Optional[Lab] = None, critical: bool = False) -> Part:
    order = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}
    rows = [i for i in db.scalars(select(Issue).where(Issue.status.in_(list(_OPEN))).order_by(Issue.created_at)).all()
            if lab is None or i.lab_id == lab.id]
    rows.sort(key=lambda i: order.get(i.severity.value, 9))
    kw = dict(intent="maintenance_current_issue", sources=[src(ISSUES, now)], as_of=now, link={"label": "Open Maintenance", "to": "/issues"})
    lead = ""
    if critical:
        c = [i for i in rows if i.severity.value == "CRITICAL"]
        lead = f"{plural(len(c), 'critical problem is', 'critical problems are')} open. " if c else "No critical problem is open. "
    if not rows:
        return Part("No repair or problem is reported as open.", limits=["Only reported problems are known here."], **kw)
    if len(rows) == 1:
        return Part(f"{lead}One problem is open: {_issue_line(rows[0], now)}.", **kw)
    return Part(f"{lead}{len(rows)} problems are open.", details=[_issue_line(i, now) for i in rows[:6]]
                + ([f"and {len(rows) - 6} more"] if len(rows) > 6 else []), **kw)


def repeating(db: Session, now: datetime, days: int = 30) -> Part:
    from app.services import agent
    found = agent.insights(db, now - timedelta(days=days), now)
    kw = dict(intent="maintenance_historical_issue", sources=[src(ALERTS, now)], as_of=now, state="historical",
              link={"label": "Open the full plan (monthly report)", "to": "/report?period=monthly"})
    if not found:
        return Part(f"Nothing keeps coming back: no problem was recorded twice in the last {days} days.", **kw)
    rows = []
    for i in found[:3]:
        last = f", last {at(i['last'], now)}" if i.get("last") else ""
        rows.append((i["title"], i.get("count"), last, (i.get("steps") or [""])[0]))

    def line(r):
        return _with_names(db, r[0]) + (f" ({r[1]} times{r[2]})" if r[1] else "")
    step = f"First step: {rows[0][3]}" if rows[0][3] else None
    if len(rows) == 1:
        return Part(f"One problem keeps coming back: {line(rows[0])}.", details=[step] if step else [],
                    limits=[f"Counted from the alerts and reports of the last {days} days."], **kw)
    return Part(f"{len(found)} problems keep coming back.", details=[line(r) for r in rows] + ([step] if step else []),
                limits=[f"Counted from the alerts and reports of the last {days} days."], **kw)


_ALERT_WORDS = {"flame": "%flame%", "smoke": "%smoke%", "gas": "%gas%", "fire": "%flame%", "offline": "%offline%", "door": "%door%",
                "temperature": "%temperature%", "motion": "%motion%", "stock": "%stock%", "camera": "%camera%"}


def last_alert(db: Session, question: str, now: datetime) -> Part:
    q = question.lower()
    hit = next(((k, v) for k, v in _ALERT_WORDS.items() if re.search(rf"\b{k}s?\b", q)), None)
    sel = select(Alert).order_by(Alert.created_at.desc())
    a = db.scalar(sel.where(or_(Alert.title.ilike(hit[1]), Alert.dedupe_key.ilike(hit[1]))) if hit else sel)
    word = f"{hit[0]} alert" if hit else "alert"
    kw = dict(intent="maintenance_historical_issue", sources=[src(ALERTS, now)], link={"label": "Open Incidents", "to": "/admin/incidents"})
    if a is None:
        return Part(f"No {word} is recorded.", state="unknown", as_of=now, **kw)
    return Part(f"The last {word} was {at(a.created_at, now)} ({ago(a.created_at, now)}): {_with_names(db, a.title)}. It is "
                f"{'resolved' if a.is_resolved else 'still open'}.", state="historical" if a.is_resolved else "current", as_of=utc(a.created_at), **kw)


def open_alerts(db: Session, now: datetime, lab: Optional[Lab] = None, critical: bool = False) -> Part:
    rows = [a for a in db.scalars(select(Alert).where(Alert.is_resolved.is_(False)).order_by(Alert.created_at.desc())).all()
            if (lab is None or a.lab_id == lab.id) and (not critical or a.severity == AlertSeverity.CRITICAL)]
    kw = dict(intent="environment_alert_status", sources=[src(ALERTS, now)], as_of=now, link={"label": "Open Incidents", "to": "/admin/incidents"})
    if not rows:
        return Part(f"No {'critical ' if critical else ''}alert is open.", **kw)

    def line(a):
        return f"{_with_names(db, a.title)} ({a.severity.value.lower()}, since {at(a.created_at, now).replace('on ', '')})"
    if len(rows) == 1:
        return Part(f"One {'critical ' if critical else ''}alert is open: {line(rows[0])}.", **kw)
    if critical:
        return Part(f"{len(rows)} critical alerts are open.", details=[line(a) for a in rows[:5]], **kw)
    n = Counter(a.severity.value.lower() for a in rows)
    kinds = [f"{c} {k if k == 'critical' else ('notice' if k == 'info' else k) + ('s' if c > 1 else '')}" for k, c in n.most_common()]
    return Part(f"{len(rows)} alerts are open ({join(kinds)}).", details=[line(a) for a in rows[:5]], **kw)


def hazard_now(db: Session, question: str, now: datetime, lab: Optional[Lab], kinds: list[str], staff: bool) -> Part:
    """'Any smoke or flame alerts right now?': the sensor as it is now, and for the staff the alerts of that kind that are still open."""
    from app.services.assistant.records import _HAZARDS
    p = room(db, question, now, lab, asked=[{"smoke or gas": "smoke", "flame": "flame"}[k] for k in kinds])
    if not staff:
        return p
    rx = "|".join(_HAZARDS[k] for k in kinds)
    rows = [a for a in db.scalars(select(Alert).where(Alert.is_resolved.is_(False)).order_by(Alert.created_at.desc())).all()
            if (lab is None or a.lab_id == lab.id) and re.search(rx, f"{a.title} {a.dedupe_key or ''}".lower().replace("_", " ")) and "offline" not in a.title.lower()]
    word = join(list(dict.fromkeys(w for k in kinds for w in k.split(" or ")))).replace(" and ", " or ")
    if rows:
        line = "; ".join(f"{_with_names(db, a.title)}, since {at(a.created_at, now).replace('on ', '')}" for a in rows[:3])
        p.text = f"Yes: {plural(len(rows), word + ' alert')} {'is' if len(rows) == 1 else 'are'} open ({line}). {p.text}"
    else:
        p.text = f"No {word} alert is open. {p.text}"
    p.sources = [src(ALERTS, now), *p.sources]
    p.link = {"label": "Open Incidents", "to": "/admin/incidents"}
    return p


def overview(db: Session, now: datetime, lab: Optional[Lab] = None, ok: bool = True) -> Part:
    """'Is everything OK?' - what needs a look, from the records. ok=False: the question was what needs attention."""
    dev = devices(db, now, "OFFLINE", lab)                    # first: it opens and closes the "no picture" alerts, which are counted next
    al, iss = open_alerts(db, now, lab), open_issues(db, now, lab)
    fire = room(db, "", now, lab, asked=["flame", "smoke"])
    if " triggered right now " in fire.text:                    # a triggered sensor comes before everything else
        fire.details, fire.sources = [p.text for p in (al, iss, dev) if not p.text.startswith("No ")], fire.sources + al.sources + iss.sources + dev.sources
        return fire
    half = dev.text.startswith("No ") and "not everything works" in dev.text
    good = [p for p in (al, iss, dev) if p.text.startswith("No ") and not (half and p is dev)]
    if len(good) == 3:
        return Part(f"{'Yes, nothing' if ok else 'Nothing'} needs attention: no open alert, no open problem, and no device is offline.", "device_current_status",
                    sources=al.sources + iss.sources + dev.sources, as_of=now, confidence=base.MEDIUM)
    lines = [p.text for p in (al, iss, dev) if p not in good and not (half and p is dev)] + (dev.details if half else [])
    return Part(("Not everything. " if ok else "") + lines[0], "device_current_status", details=lines[1:], sources=al.sources + iss.sources + dev.sources, as_of=now)


def summary_now(db: Session, now: datetime, lab: Optional[Lab] = None) -> Part:
    """'Give me a short summary of the lab right now': people, the air, the robots, and what needs a look."""
    from app.services.assistant import people
    lab = lab or _robotics(db)
    look = overview(db, now, lab, ok=False)
    bits, n = [], people.count_inside(db, now, lab)
    bits.append("nobody recorded inside" if not n else f"{plural(n, 'person', 'people')} recorded inside")
    air = room(db, "", now, lab, asked=["temperature", "humidity"])
    if air.state == "current" and air.route != CANNOT and ": " in air.text:
        bits += air.text.split(": ", 1)[1].split(", measured")[0].split(" and ")
    robots_ = [(entities.of_device(d), d) for d in entities.real_devices(db) if d.device_type == DeviceType.ROBOT and (lab is None or d.lab_id == lab.id)]
    bits += [f"{t.the[:1].lower() + t.the[1:]} {_state(d, now)[1].rstrip('.')}" for t, d in robots_ if _state(d, now)[0] == "ONLINE"][:2]
    return Part(f"{'The ' + lab.name if lab else 'The lab'} now: {join(bits)}. {look.text}", "device_current_status", details=look.details,
                sources=look.sources[:3] + [s for s in air.sources if air.state == "current" and air.route != CANNOT][:1], as_of=now, confidence=base.MEDIUM,
                limits=["The door does not record when somebody leaves."] if n else [])


# ------------------------------------------------------------------------------------------- the language model ---
def model_label(name: str) -> str:
    """'qwen2.5:1.5b' -> 'Qwen2.5 1.5B'"""
    first, _, size = (name or "").partition(":")
    return " ".join(x for x in (first[:1].upper() + first[1:], size.upper() if size[:1].isdigit() else size) if x and x != "latest")


def model(now: datetime) -> Part:
    """Which language model writes, as set on this laptop now (never from a document: it can be changed any day)."""
    from app.services import ai
    kw = dict(intent="AI_assistant_and_automation", sources=[{"title": "Assistant settings", "kind": "current_config", "date": now.isoformat(timespec="seconds")}], as_of=now, subject="assistant")
    name = ai.writer_model() if ai.provider() == "ollama" else ai.model_name()
    if not name:
        small = ai.model_name() if ai.provider() == "ollama" else None
        return Part("No language model writes the answers: they come directly from the lab's records or from checked answers."
                    + (f" A small model on the laptop ({model_label(small)}) only writes the summaries of open issues and of the week." if small else ""), **kw)
    where_ = "a small language model that runs on the laptop itself" if ai.provider() == "ollama" else "a language model outside the laptop"
    return Part(f"The assistant uses {model_label(name)}, {where_}. Most answers need no model, because they come directly from the records or from checked answers.", **kw)


# ------------------------------------------------------------------------------------------ graphics card ---
def _gate() -> dict:
    from app.services import ai
    return ai.gpu_gate().get("body") or {}


def gpu(db: Session, question: str, now: datetime) -> Part:
    """Who uses the graphics card, measured by the camera programs and the model server (one gate for both assistants)."""
    from app.services import ai
    g = _gate()
    q = question.lower()
    kw = dict(intent="AI_assistant_and_automation", sources=[src("Graphics card monitor, live", now)], as_of=now, subject="gpu")
    if not g:
        return Part("I can't see the state of the graphics card right now, so the assistant works on the processor to be safe.",
                    route=CANNOT, state="unknown", confidence=base.LOW, **kw)
    cams = g.get("cameras") or []
    by = {k: [c for c in cams if (c.get("state") if c.get("state") in ("live", "idle", "down") else "unknown") == k] for k in ("live", "idle", "down", "unknown")}
    live, name = by["live"], lambda c: str(c.get("camera") or cams.index(c) + 1)  # noqa: E731
    lines = []
    for c in cams:
        fps = c.get("fps")
        lines.append({"live": f"Camera {name(c)} is analysing on the graphics card" + (f", {num(fps)} pictures per second." if fps else "."),
                      "idle": f"Camera {name(c)} has no picture at the moment.", "down": f"The program of camera {name(c)} is not running."}
                     .get(c.get("state"), f"The program of camera {name(c)} does not answer."))
    if len(by["unknown"]) == len(cams) > 1:
        lines = ["The camera programs do not answer."]
    scan = "The phone scan is using it too." if (g.get("ar") or {}).get("active") else None
    unsure = bool(by["unknown"]) and not live and not scan
    silent = join([f"camera {name(c)}" for c in by["unknown"]])
    on_gpu = g.get("device") == "gpu" and not ai.cpu_now()
    if re.search(r"\b(free|memory|vram|mb|gb|full|left)\b", q):
        m = g.get("memory") or {}
        if m.get("free_mb") is None:
            return Part("How much memory of the graphics card is free cannot be measured at the moment.", route=CANNOT, state="unknown",
                        confidence=base.LOW, **kw)
        return Part(f"{num(m['free_mb'] / 1024)} of {num(m['total_mb'] / 1024)} GB of the graphics card's memory are free.", details=lines, **kw)
    if re.search(r"\b(phone|scan|ar)\b", q):
        active = bool((g.get("ar") or {}).get("active"))
        return Part("Yes, a phone scan is using the graphics card now." if active else "No phone scan is running now, so it does not use the graphics card.",
                    details=["A running phone scan counts like a camera: the language model leaves the graphics card."], **kw)
    if re.search(r"\b(slow|lag\w*|delay\w*|fps|frames?|fast|speed|rate|pictures? per second)\b", q):
        if not live:
            return Part(f"{' '.join(lines) or 'No camera program is running.'} So no analysis speed can be measured now.", route=CANNOT, state="unknown", confidence=base.LOW, **kw)
        return Part(" ".join(lines), details=["More people in the picture or a busy laptop lower the rate."], **kw)
    asks_model = re.search(r"\b(assistant|model|llm|you|ai|chat\w*|answers?|ollama)\b", q)
    if asks_model:
        if on_gpu:
            return Part("The assistant may use the graphics card now, because no camera and no phone scan is analysing.", details=lines, **kw)
        why = join([f"camera {name(c)}" for c in live])
        lead = "The assistant works on the processor now"
        text = (f"{lead}, because {why} {'is' if len(live) == 1 else 'are'} analysing on the graphics card." if live
                else f"{lead}, because the phone scan is using the graphics card." if scan
                else f"{lead}. The program{'s' if len(by['unknown']) > 1 else ''} of {silent} {'do' if len(by['unknown']) > 1 else 'does'} not answer, so the graphics card stays reserved for the cameras." if unsure
                else f"{lead}, because no graphics card was found." if g.get("why") == "none"
                else f"{lead}. No camera is analysing, but too little memory of the graphics card is free." if g.get("why") == "memory"
                else f"{lead}. The graphics card is offered to it only after two quiet minutes without a camera.")
        return Part(text, details=[x for x in lines if "analysing" not in x and "do not answer" not in x] + ([scan] if scan and live else []), **kw)
    if unsure:
        return Part(f"I can't confirm who uses the graphics card now. {' '.join(lines)} Until then it stays reserved for the cameras.", route=None, state="unknown", confidence=base.LOW, **kw)
    if not live and not scan:
        lines.append("So the graphics card is free of camera work.")
    lead = "Yes. " if live and re.match(r"\s*(is|are|does|do)\b", q) else "No. " if not live and re.match(r"\s*(is|are|does|do)\b", q) else ""
    return Part(lead + " ".join(lines + ([scan] if scan else [])), **kw)
