"""Short, direct answers to everyday questions (owner, 29 Dec 2026: "simpler and straighter to the point").

  * where is <robot / PC / camera / box / borrowed item>   -> its place in the room and what it looks like
  * where is <person>, is <person> in the lab              -> in which lab, or simply "not in the labs"
  * how do we count the screws                             -> by weight, with the bin's own last figures
  * "what about fanuc?" after "send the ur5e state"         -> the same question for the other thing

Read only. The places come from the lab's floor plan (frontend/src/components/LabFloor.tsx, numbering and desks given by
the owner on 27 Oct 2026) and the looks from the lab's own photos; both change only when the room changes. Everything
else is read from the records. Where a person is, is told to staff only.
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AccessSession, Asset, Booking, BookingStatus, Device, DeviceType, InventoryBin, Lab, User

# --------------------------------------------------------------------------------------------- places in the room ---
# (names people use, name in the answer, device uid prefix, place, what to look for)
_ROBOTS = [
    (r"ur ?5e?|universal robots?", "UR5e", "UR5E",
     "on the window side, across from the door, near the TA's desk",
     "the silver and light-blue arm hanging from a metal frame"),
    (r"fanuc(?: er-?4ia)?", "FANUC", "FANUC",
     "on the door side, opposite the UR5e",
     "the yellow arm behind clear panels"),
]
_CAMERAS = {1: "in the corner on the door side, at the far end from the door",
            2: "in the corner by the windows, diagonally opposite camera 1"}
_BOXES = r"(reusables? bin|consumables? bin|environment node|door (?:controller|station))"


def _pc_place(n: int) -> Optional[str]:
    if n in (1, 4):
        return "on the lab engineer's desk, across from the door"
    if n in (2, 3):
        return "on the desk in front of the lab engineer's desk"
    if 5 <= n <= 15:
        return "on the central table"
    return "on the TA's desk, in the window-side corner" if n == 16 else None


# ------------------------------------------------------------------------------------------------------- wording ---
_TAIL = r"(?:\s+(?:right now|now|today|at the moment|currently|please|really|exactly))*\s*[?.!]*\s*$"
WHERE = re.compile(r"^\s*(?:do you know |tell me |can you tell me )?where(?:'?s| is| are| can (?:i|we) find)\s+(?P<n>.+?)" + _TAIL, re.I)
IS_IN = re.compile(r"^\s*is\s+(?P<n>.+?)\s+(?:still\s+)?(?:here|inside|in (?:the |any )?(?:[\w&]+ ){0,3}lab(?:s|oratory)?|"
                   r"inside (?:the |any )?(?:[\w&]+ ){0,3}lab(?:s|oratory)?)" + _TAIL, re.I)
HOW_COUNT = re.compile(
    r"^(?!\s*how (?:many|much|long|often|fast)\b)(?!.*\b(?:calibrat\w*|people|persons?|humans?|faces?|students?|reusables?|labs?|alerts?)\b)"
    r"(?=.*\bhow\b).*\b(?:count(?:s|ed|ing)?|know|calculate[ds]?|estimate[ds]?|works? out)\b"
    r"(?:.*\b(?:screws?|nuts?|bolts?|leds?|resistors?|parts?|pieces?|stock|items?|consumables?)\b)?", re.I)
_COUNTED = re.compile(r"\b(screws?|nuts?|bolts?|leds?|resistors?|parts?|pieces?|stock|consumables?)\b", re.I)

_TITLES = {"dr", "doctor", "eng", "engineer", "prof", "professor", "mr", "mrs", "ms", "miss"}
# Words that show the question is not about a person. A name nobody in the portal has is still answered ("not in the
# labs"), so this list decides only what is left to the other answers.
_NOT_A_NAME = set((
    "the a an my our your his her their its this that these those it he she they we you i me us there all any "
    "anyone anybody someone somebody nobody everyone everybody people person persons students student staff users user team "
    "who what which when how why of in on at for to and or with from by not free open closed ready busy online offline "
    "door doors lab labs laboratory room rooms building floor window windows desk desks table tables wall toilet bathroom exit "
    "entrance file files folder folders code script program app config configuration setting settings database data backup "
    "backups log logs report reports page pages button menu documentation document documents documented docs thesis paper "
    "article source sources address ip port pin gpio wifi router switch network server laptop computer computers pc pcs "
    "robot robots arm camera cameras sensor sensors node nodes bin bins box boxes scale screen lcd tablet phone qr card "
    "cards rfid nfc tag fingerprint face key keys password passwords token booking bookings issue issues alert alerts alarm "
    "temperature humidity smoke gas flame fire extinguisher kit printer conveyor gripper pendant relay lock magnet battery "
    "breadboard breadboards esp esp32 arduino resistor resistors screw screws led leds motor servo cable cables tool tools "
    "obsidian docker nginx n8n ollama yolo opencv model models firmware backend frontend portal website link rules guide "
    "manual history stock inventory equipment device devices controller master knowledge workflow workflows").split())
_WORD = re.compile(r"[^\W\d_][^\W\d_'’.-]*$")
SESSION_SURE = timedelta(hours=12)


def _utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _g(v: float) -> str:
    return f"{v:.1f}".rstrip("0").rstrip(".") if abs(v) >= 10 else f"{v:.2f}".rstrip("0").rstrip(".")


# ---------------------------------------------------------------------------------------------------- follow-ups ---
_ABOUT = re.compile(r"^\s*(?:(?:and\s+)?(?:what|how) about|and)\s+(?:the\s+)?(?P<x>.{2,40}?)\s*[?.!]*\s*$", re.I)
_THING = re.compile(r"\b(ur ?5e?|fanuc|pc[- ]?\d{1,2}|camera ?\d|lab_\d+|reusables? bin|consumables? bin|environment node|"
                    r"door controller|(?:robotics|plc|production|materials|automotive|pcb|microcontrollers?|power|cad) lab)\b", re.I)


def follow_up(question: str, history: Optional[list[dict]] = None) -> str:
    """The full question behind "what about X?": the last question asked, with X in the place of its subject."""
    m = _ABOUT.match(question or "")
    if not m:
        return question
    x = m.group("x")
    asked = [i for i, h in enumerate(history or []) if h.get("role") == "user" and (h.get("content") or "").strip()]
    if asked:
        before = follow_up(history[asked[-1]]["content"].strip(), history[:asked[-1]])
        t = _THING.search(before)
        if t:
            return before[:t.start()] + x + before[t.end():]
        who = WHERE.match(before) or IS_IN.match(before)
        if who and not _THING.search(x):
            return (before[:who.start("n")] + x + before[who.end("n"):]).rstrip(" ?.!")
    t = _THING.search(x)
    return f"status of {x}" if t and "lab" not in x.lower() else question


# ------------------------------------------------------------------------------------------------------- answers ---
def _in_lab(lab: Optional[Lab]) -> str:
    if lab is None:
        return "in the lab"
    where = (lab.location or "").strip()
    return f"in the {lab.name}**" + (f" ({where})" if where else "")


def _lab_of(db: Session, prefix: str) -> Optional[Lab]:
    d = db.scalar(select(Device).where(Device.device_uid.ilike(f"{prefix}%")).order_by(Device.device_uid))
    return db.get(Lab, d.lab_id) if d else None


def _where_device(db: Session, name: str, staff: bool) -> Optional[str]:
    n = re.sub(r"^(the|our|a)\s+", "", name.strip().lower())
    n = re.sub(r"\s+(robot|arm|robot arm)$", "", n)
    for rx, label, prefix, place, look in _ROBOTS:
        if re.fullmatch(rx, n):
            lab = _lab_of(db, prefix)
            return None if lab is None else f"**The {label} is {_in_lab(lab)}, {place}. Look for {look}."
    m = re.fullmatch(r"(?:pc|computer)[- _]?0?(\d{1,2})", n)
    if m and _pc_place(int(m.group(1))):
        lab = _lab_of(db, "PC_") or _lab_of(db, "UR5E")
        return None if lab is None else f"**PC-{int(m.group(1)):02d} is {_in_lab(lab)}, {_pc_place(int(m.group(1)))}."
    m = re.fullmatch(r"(?:security )?camera ?([12])", n)
    if m:
        lab = _lab_of(db, "SECCAM") or _lab_of(db, "UR5E")
        return None if lab is None else f"**Camera {m.group(1)} is {_in_lab(lab)}, {_CAMERAS[int(m.group(1))]}."
    m = re.fullmatch(_BOXES, n)
    if m:
        return f"**The {m.group(1)} has no fixed place.** It is a movable box, so ask the lab team where it stands today."
    a = db.scalar(select(Asset).where(Asset.name.ilike(n.replace("%", ""))).limit(1)) if len(n) >= 3 else None
    if a is not None and a.bin_item:
        if a.holder_id is None:
            return f"**{a.name} is in the reusable bin.**"
        who = db.get(User, a.holder_id)
        from app.services.agent import _when
        since = f" since {_when(a.checked_out_at)}" if a.checked_out_at else ""
        return f"**{who.full_name} has {a.name}**{since}." if staff and who else f"**{a.name} is borrowed**{since}."
    return None


def _people(db: Session, name: str) -> tuple[Optional[str], list[User]]:
    """(name for the answer, matching users). (None, []) when the words are not a person's name."""
    words = [w for w in re.split(r"\s+", name.strip()) if w]
    while words and words[0].lower().strip(".") in _TITLES:
        words = words[1:]
    low = [w.lower().strip(".") for w in words]
    if not 1 <= len(low) <= 4 or not all(_WORD.match(w) for w in low) or any(w in _NOT_A_NAME for w in low):
        return None, []
    users = [u for u in db.scalars(select(User)).all()
             if set(low) <= {p.strip(".") for p in (u.full_name or "").lower().split()}]
    exact = [u for u in users if (u.full_name or "").lower().split() == low]
    users = exact or users
    return (users[0].full_name if len(users) == 1 else " ".join(w[:1].upper() + w[1:] for w in words)), users


def _seen_by_camera(db: Session, u: User, now: datetime) -> Optional[tuple[Lab, str]]:
    from app.services.devices import is_fresh
    first = (u.full_name or "").split()[0] if u.full_name else ""
    for d in db.scalars(select(Device).where(Device.device_type == DeviceType.SECURITY_CAMERA)).all():
        if not first or not is_fresh(d, now):
            continue
        for a in (d.component_state or {}).get("activity") or []:
            text = a.get("text") if isinstance(a, dict) else None
            if text and re.search(rf"\b{re.escape(first)}\b(?!\?)", text, re.I):
                return db.get(Lab, d.lab_id), text
    return None


def _where_person(db: Session, name: str, now: datetime) -> Optional[str]:
    from app.services.agent import _hm, _when
    label, users = _people(db, name)
    if label is None:
        return None
    lines, old = [], []
    for u in users:
        s = db.scalar(select(AccessSession).where(AccessSession.user_id == u.id, AccessSession.ended_at.is_(None))
                      .order_by(AccessSession.started_at.desc()))
        cam = _seen_by_camera(db, u, now)
        lab = db.get(Lab, s.lab_id) if s else cam[0] if cam else None
        if s and now - _utc(s.started_at) <= SESSION_SURE:
            lines.append(f"**{u.full_name} is in the {lab.name}.** Entered at {_hm(s.started_at)}.")
        elif cam:
            lines.append(f"**{u.full_name} is in the {cam[0].name if cam[0] else 'lab'}.** Camera: {cam[1]}.")
        elif s:
            old.append(f"**{u.full_name} is probably not in the labs.** They entered the {lab.name} on {_when(s.started_at)} "
                       "and no exit was recorded.")
    if lines or old:
        return "\n".join(lines or old)
    text = f"**{label} is not in the labs.**"
    if len(users) == 1:
        b = db.scalar(select(Booking).where(Booking.user_id == users[0].id, Booking.end_time > now,
                                            Booking.start_time < now + timedelta(hours=18),
                                            Booking.status.in_((BookingStatus.CONFIRMED, BookingStatus.PENDING)))
                      .order_by(Booking.start_time))
        if b:
            lab = db.get(Lab, b.lab_id)
            text += f" Next booking: {_when(b.start_time)}, {lab.name if lab else 'lab'}."
    return text


def _how_counted(db: Session, question: str) -> str:
    rows = [b for b in db.scalars(select(InventoryBin).where(InventoryBin.is_active.is_(True))
                                  .order_by(InventoryBin.code)).all()
            if b.unit_mass_g and b.tare_g is not None and b.last_mass_g is not None and b.last_mass_g > b.tare_g]
    q = question.lower()
    rows.sort(key=lambda b: not any(w.rstrip("s") in q for w in (b.item_name or "").lower().split() if len(w) > 3))
    text = ("**By weight.** The parts sit in a container on a scale:\n"
            "pieces = (weight now − empty container) ÷ weight of one piece")
    if rows:
        b = rows[0]
        raw = (b.last_mass_g - b.tare_g) / b.unit_mass_g
        text += (f"\nLast weighing of {b.item_name}: ({_g(b.last_mass_g)} g − {_g(b.tare_g)} g) ÷ {_g(b.unit_mass_g)} g "
                 f"{'=' if abs(raw - round(raw)) < 0.05 else '≈'} {round(raw)}")
    return text + "\nThe weight of one piece is learned once, by putting in a known number of pieces."


def answer(db: Session, question: str, staff: bool, now: Optional[datetime] = None) -> Optional[dict]:
    """A direct answer, or None to let the other answers handle the question."""
    from app.services.agent import _answer
    now = now or datetime.now(timezone.utc)
    q = (question or "").replace("’", "'").strip()
    if HOW_COUNT.match(q) and _COUNTED.search(q):
        return _answer(_how_counted(db, q), "how_counted", {"label": "Open Consumables", "to": "/admin/equipment?tab=consumables"}
                       if staff else None)
    m = WHERE.match(q)
    if m:
        text = _where_device(db, m.group("n"), staff)
        if text:
            return _answer(text, "where_device")
    if staff and (m := m or IS_IN.match(q)):
        text = _where_person(db, m.group("n"), now)
        if text:
            return _answer(text, "where_person")
    return None
