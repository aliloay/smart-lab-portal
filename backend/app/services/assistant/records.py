"""
Questions about a time, not about now: how many bookings last week, the highest temperature today, which lab was used
most, is the lab free tomorrow at 10 (29 Dec 2026).

Counted from the portal's records only. The period that was counted always stands in the answer, and "nothing recorded" is
an answer of its own: it does not mean that nothing happened.
"""
from __future__ import annotations

import re
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (AccessSession, Alert, Booking, BookingStatus, Device, DeviceType, EquipmentSession, InventoryTransaction, Issue, Lab,
                        SecurityEvent, SecurityZone, SensorReading, SessionEndReason, User)
from app.services.assistant import base, entities
from app.services.assistant.base import CANNOT, Part, at, day, hm, join, local, num, on, plural, tz, utc
from app.services.assistant.people import src

_ACTIVE = (BookingStatus.CONFIRMED, BookingStatus.PENDING)
_COUNTS = (*_ACTIVE, BookingStatus.COMPLETED)
REPORT = {"label": "Open Reports", "to": "/report?period=weekly"}


# ------------------------------------------------------------------------------------------------- the period ---
_LAB_IN_TITLE = re.compile(r"\bLAB_\d+\b")


def _is(words: str) -> str:
    """"No booking is recorded today", but "No booking was recorded yesterday"."""
    return "is" if re.search(r"(?i)\b(?:today|tomorrow|next|now|this|on (?:mon|tues|wednes|thurs|fri|satur|sun)day)\b", words) else "was"


def _title(text: str, labs: dict) -> str:
    """An alert's title with the lab's name in the place of its code."""
    codes = {x.code: x.name for x in labs.values()}
    return _LAB_IN_TITLE.sub(lambda m: "the " + codes[m.group(0)] if m.group(0) in codes else m.group(0), re.sub(r"\s*\(physical\)", "", text))


def period(text: str, now: datetime, days: int = 30) -> tuple[datetime, datetime, str]:
    """(start, end, words) of the time a question names; the last `days` days when it names none."""
    from app.services import agent_history
    t = local(now)
    if m := re.search(r"\b(?:last|yesterday) (?:night|evening)\b|\bovernight\b|\b(?:tonight|this (?:morning|afternoon|evening))\b", text.lower()):
        d0 = t.replace(hour=0, minute=0, second=0, microsecond=0)
        k = m.group(0)
        if "last" in k or "yesterday" in k or k == "overnight":
            s, e, w = d0 - timedelta(hours=6), d0 + timedelta(hours=6), "last night (18:00 to 06:00)"
        else:
            h, till = (6, 12) if "morning" in k else (12, 18) if "afternoon" in k else (18, 24)
            s, e, w = d0 + timedelta(hours=h), d0 + timedelta(hours=till), k
        return s.astimezone(timezone.utc), min(e.astimezone(timezone.utc), now) if s <= t else e.astimezone(timezone.utc), w
    if m := re.search(r"\b(?:last|past|previous) (\d{1,3}) hours?\b", text.lower()):
        return now - timedelta(hours=int(m[1])), now, f"in the last {m[1]} hours"
    text = re.sub(r"(?i)\b(?:for|over|in|of|the)(?: the)? (?=\d{1,3} (?:day|week|month)s?\b)", "last ", text)     # "trends for 12 weeks"
    if re.search(r"\bdaily\b", text.lower()):
        text = "today"
    try:
        r = agent_history.parse_range(text, now)
    except ValueError:
        r = None
    if r is None:
        return now - timedelta(days=days), now, f"in the last {days} days"
    start, end, label = r
    end = min(end, now) if start <= now else end
    a, b = local(start).date(), local(end - timedelta(seconds=1)).date()      # in UTC: a day of summer time has 23 hours
    if label.startswith("last "):
        return start, end, f"in the {label}"
    if a == b:
        d = day(start + timedelta(hours=12), now)
        return start, end, d if d in ("today", "yesterday") else f"on {d}"
    return start, end, f"from {a.day} {a:%B} to {b.day} {b:%B}"


_CLOCK = re.compile(r"\bat (\d{1,2})(?:[:. ]([0-5]\d)\b)?\s*(am|pm|o'clock)?\b|\b(\d{1,2})[:.](\d\d)\b|\b(\d{1,2})\s*(am|pm)\b")
_DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]


def moment(text: str, now: datetime) -> tuple[datetime, bool, bool]:
    """The time a booking question means: (when, a day is named, a clock time is named). Days lie ahead, not behind."""
    here = local(now)
    d, named = here.date(), False
    if re.search(r"\bday after tomorrow\b", text):
        d, named = d + timedelta(days=2), True
    elif re.search(r"\btomorrow\b", text):
        d, named = d + timedelta(days=1), True
    elif re.search(r"\btoday\b|\btonight\b|\bthis (?:morning|afternoon|evening)\b", text):
        named = True
    elif m := re.search(rf"\b(?:next |on |this )?({'|'.join(_DAYS)})\b", text):
        d, named = d + timedelta(days=(_DAYS.index(m[1]) - d.weekday()) % 7), True
    c = _CLOCK.search(text)
    if not c:
        return (now if d == here.date() else datetime(d.year, d.month, d.day, 8, 0, tzinfo=tz())), named, False
    h, mi = int(c[1] or c[4] or c[6]), int(c[2] or c[5] or 0)
    half = c[3] or c[7]
    h = h + 12 if half == "pm" and h < 12 else 0 if half == "am" and h == 12 else h + 12 if not half and 1 <= h <= 6 else h
    t = datetime(d.year, d.month, d.day, min(h, 23), min(mi, 59), tzinfo=tz())
    return (t + timedelta(days=1) if not named and t < now - timedelta(minutes=30) else t), named, True


_NUMBER = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve".split())} | {"a": 1, "an": 1}
_AGO = re.compile(r"\b(?:(half) an hour|(\d{1,3}|an?|" + "|".join(k for k in _NUMBER if len(k) > 2) + r") (hours?|minutes?|mins?|h)) ago\b")
_AT_TIME = re.compile(r"\b(?:at|around|about|by|before|after|since)?\s*(\d{1,2})[:.](\d\d)\s*(am|pm|a\.m|p\.m)?\b|\b(\d{1,2})\s*(am|pm|a\.m|p\.m|o'?clock)\b|\b(?:at|around|about) (\d{1,2})\b(?!\s*(?:%|people|persons?|labs?|percent|am\b|pm\b|a\.m|p\.m|o'?clock|[:.]\d))|\b(midnight|noon|midday)\b")


def clock_time(text: str, now: datetime) -> Optional[datetime]:
    """The moment that a question about the past names: "at 3 am", "yesterday at 11", "two hours ago", "last night at 2".
    Without a day it is the last time the clock showed it. None: no clock time is named."""
    q = " " + re.sub(r"\s+", " ", text.lower().replace("\u2019", "'")) + " "
    if m := _AGO.search(q):
        n = 0.5 if m[1] else float(m[2]) if m[2].isdigit() else _NUMBER[m[2]]
        return utc(now) - (timedelta(minutes=n) if m[3] and m[3].startswith("m") else timedelta(hours=n))
    m = _AT_TIME.search(q)
    if not m:
        return None
    here = local(now)
    d, named = here.date(), False
    night = re.search(r"\b(?:last night|at night|in the night|during the night)\b", q) is not None
    late = re.search(r"\b(?:afternoon|evening|tonight)\b", q) is not None
    if re.search(r"\bday before yesterday\b", q):
        d, named = d - timedelta(days=2), True
    elif re.search(r"\byesterday\b", q):
        d, named = d - timedelta(days=1), True
    elif w := re.search(rf"\b({'|'.join(_DAYS)})\b", q):
        d, named = d - timedelta(days=(d.weekday() - _DAYS.index(w[1])) % 7 or 7), True
    elif re.search(r"\btoday\b|\bthis (?:morning|afternoon|evening)\b|\btonight\b", q):
        named = True
    if m[7]:
        h, mi, half = (0 if m[7] == "midnight" else 12), 0, "24"
    else:
        h, mi, half = int(m[1] or m[4] or m[6]), int(m[2] or 0), (m[3] or m[5] or "").replace(".", "")
    if h > 23 or mi > 59:
        return None
    if half == "pm" and h < 12 or (late or night and h >= 6) and half in ("", "o'clock", "oclock") and h < 12:
        h += 12
    elif half == "am" and h == 12:
        h = 0
    elif half in ("", "o'clock", "oclock") and 1 <= h <= 6 and not night and "morning" not in q and not re.search(r"\b0\d[:.]\d\d", q):
        h += 12                                                # "at 3" in a lab is the afternoon; the answer names the time
    t = datetime(d.year, d.month, d.day, h, mi, tzinfo=tz())
    if night and not named and h >= 18:
        t -= timedelta(days=1)
    elif not named and t > now:
        t -= timedelta(days=1)
    return t.astimezone(timezone.utc)


def _called(d: Device) -> str:
    return base.cap(entities.of_device(d).the)


def _robotics(db: Session) -> Optional[Lab]:
    from app.services.assistant import live
    return live._robotics(db)


def _names(db: Session) -> dict:
    return {x.id: x for x in db.scalars(select(Lab)).all()}


def _n(n: int, word: str, many: Optional[str] = None) -> str:
    return f"no {word}" if n == 0 else plural(n, word, many)


def _hours(h: float) -> str:
    return plural(num(h, 1), "hour") if num(h, 1) == "1" else f"{num(h, 1)} hours"


# --------------------------------------------------------------------------------------------- labs and bookings ---
def bookings(db: Session, start: datetime, end: datetime, words: str, now: datetime, lab: Optional[Lab] = None) -> Part:
    rows = [b for b in db.scalars(select(Booking).where(Booking.start_time >= start, Booking.start_time < end)).all() if lab is None or b.lab_id == lab.id]
    kw = dict(intent="person_booking_status", sources=[src("Bookings", now)], as_of=now, link=REPORT)
    good = [b for b in rows if b.status in _COUNTS]
    off = len(rows) - len(good)
    place = f" for the {lab.name}" if lab else ""
    if not rows:
        return Part(f"No booking{place} {_is(words)} recorded {words}.", **kw)
    hours = sum((b.end_time - b.start_time).total_seconds() / 3600 for b in good)
    return Part(f"{base.cap(_n(len(good), 'booking'))}{place} {words}, {_hours(hours)} in total.",
                details=[f"{base.cap(plural(off, 'booking'))} more {'was' if off == 1 else 'were'} cancelled or refused."] if off else [], **kw)


def no_shows(db: Session, start: datetime, end: datetime, words: str, now: datetime) -> Part:
    rows = db.scalars(select(Booking).where(Booking.end_time >= start, Booking.end_time < min(end, now), Booking.status.in_(_COUNTS))).all()
    kw = dict(intent="person_booking_status", sources=[src("Bookings", now), src("Door records", now)], as_of=now, link=REPORT)
    if not rows:
        return Part(f"No booking ended {words}.", **kw)
    miss = [b for b in rows if b.first_entry_at is None]
    return Part(f"{len(miss)} of {plural(len(rows), 'finished booking')} had no door entry {words}.",
                limits=["Somebody who came in with another person is not in the door records."] if miss else [], **kw)


def labs_used(db: Session, start: datetime, end: datetime, words: str, now: datetime) -> Part:
    labs = _names(db)
    use: dict = defaultdict(lambda: [0, 0.0, 0])
    for b in db.scalars(select(Booking).where(Booking.start_time >= start, Booking.start_time < end, Booking.status.in_(_COUNTS))).all():
        use[b.lab_id][0] += 1
        use[b.lab_id][1] += (b.end_time - b.start_time).total_seconds() / 3600
    for s in db.scalars(select(AccessSession).where(AccessSession.started_at >= start, AccessSession.started_at < end)).all():
        use[s.lab_id][2] += 1
    kw = dict(intent="booking_and_access_workflow", sources=[src("Bookings", now), src("Door records", now)], as_of=now, link=REPORT)
    if not use:
        return Part(f"No booking and no door entry {_is(words)} recorded {words}.", **kw)
    rows = sorted(use.items(), key=lambda x: (-x[1][1], -x[1][0], -x[1][2]))

    def line(v):
        return f"{plural(v[0], 'booking')} ({_hours(v[1])})" + (f", {plural(v[2], 'door entry', 'door entries')}" if v[2] else "")
    top = rows[0]
    return Part(f"The {labs[top[0]].name} was used most {words}: {line(top[1])}.", details=[f"{labs[k].name}: {line(v)}" for k, v in rows[1:4]],
                limits=["Only one lab has a door controller, so entries are recorded there only."] if len(rows) > 1 else [], **kw)


def _busy(db: Session, when: datetime, lab: Optional[Lab] = None) -> list:
    q = select(Booking).where(Booking.status.in_(_ACTIVE), Booking.start_time <= when, Booking.end_time > when)
    return db.scalars(q.where(Booking.lab_id == lab.id) if lab else q).all()


def _next(db: Session, lab: Lab, when: datetime) -> Optional[Booking]:
    d = local(when).replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
    return db.scalar(select(Booking).where(Booking.lab_id == lab.id, Booking.status.in_(_ACTIVE), Booking.start_time > when,
                                           Booking.start_time < d.astimezone(timezone.utc)).order_by(Booking.start_time))


def lab_free(db: Session, lab: Lab, when: datetime, now: datetime, timed: bool, ask_when: bool = False) -> Part:
    """One lab: may I book it for that time? Shows times, never who booked."""
    kw = dict(intent="booking_and_access_workflow", sources=[src("Bookings", now)], as_of=now, link={"label": "Book a lab", "to": "/book"})
    whole = not timed and local(when).date() != local(now).date()
    if not lab.is_active:
        return Part(f"No, the {lab.name} is not active, so it can't be booked.", **kw)
    if whole:
        d0 = local(when).replace(hour=0, minute=0, second=0, microsecond=0)
        rows = db.scalars(select(Booking).where(Booking.lab_id == lab.id, Booking.status.in_(_ACTIVE), Booking.end_time > d0.astimezone(timezone.utc),
                                                Booking.start_time < (d0 + timedelta(days=1)).astimezone(timezone.utc)).order_by(Booking.start_time)).all()
        if not rows:
            return Part(f"{'The' if ask_when else 'Yes, the'} {lab.name} has no booking {on(when, now)}.", **kw)
        return Part(f"The {lab.name} is booked {on(when, now)} at these times:", details=[f"{hm(b.start_time)} to {hm(b.end_time)}" for b in rows[:8]], **kw)
    then = "now" if abs((when - now).total_seconds()) < 90 else at(when, now)
    busy = _busy(db, when, lab)
    if busy:
        end = hm(max(b.end_time for b in busy))
        return Part(f"The {lab.name} is booked until {end}." if ask_when else f"No, the {lab.name} is booked {then}, until {end}.", **kw)
    nxt = _next(db, lab, when)
    if ask_when:
        return Part(f"The {lab.name} is free {then}" + (f", until {hm(nxt.start_time)}." if nxt else "; no later booking is recorded for today."), **kw)
    return Part(f"Yes, the {lab.name} is free {then}" + (f", until {hm(nxt.start_time)}." if nxt else "; no later booking is recorded for that day."), **kw)


def labs_free(db: Session, when: datetime, now: datetime, timed: bool = True) -> Part:
    whole = not timed and local(when).date() != local(now).date()
    then = on(when, now) if whole else "now" if abs((when - now).total_seconds()) < 90 else at(when, now)
    if whole:
        d0 = local(when).replace(hour=0, minute=0, second=0, microsecond=0)
        busy = set(db.scalars(select(Booking.lab_id).where(Booking.status.in_(_ACTIVE), Booking.end_time > d0.astimezone(timezone.utc),
                                                           Booking.start_time < (d0 + timedelta(days=1)).astimezone(timezone.utc))).all())
    else:
        busy = {b.lab_id for b in _busy(db, when)}
    rows = [x for x in db.scalars(select(Lab).where(Lab.is_active.is_(True)).order_by(Lab.code)).all()]
    free = [x for x in rows if x.id not in busy]
    kw = dict(intent="booking_and_access_workflow", sources=[src("Bookings", now)], as_of=now, link={"label": "Book a lab", "to": "/book"})
    if not free:
        return Part(f"No lab is free {then}.", **kw)
    if len(free) == len(rows):
        return Part(f"All {len(rows)} active labs are free {then}." if not whole else f"No lab is booked {then}: all {len(rows)} active labs are free.", **kw)
    out = []
    for x in free[:10]:
        n = None if whole else _next(db, x, when)
        out.append(x.name + (f", until {hm(n.start_time)}" if n else ""))
    return Part(f"{len(free)} of {len(rows)} active labs are free {then}{' the whole day' if whole else ''}.", details=out, **kw)


def booked_by(db: Session, lab: Optional[Lab], when: datetime, now: datetime) -> Part:
    """Who booked, on one day (staff only)."""
    d0 = local(when).replace(hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc)
    q = select(Booking).where(Booking.status.in_(_COUNTS), Booking.end_time > d0, Booking.start_time < d0 + timedelta(days=1)).order_by(Booking.start_time)
    rows = db.scalars(q.where(Booking.lab_id == lab.id) if lab else q).all()
    kw = dict(intent="person_booking_status", sources=[src("Bookings", now)], as_of=now, link={"label": "Open Bookings", "to": "/admin/bookings"})
    place, d = f"The {lab.name}" if lab else "No lab", on(when, now)
    if not rows:
        return Part(f"{place} has no booking {d}." if lab else f"No booking {_is(d)} recorded {d}.", **kw)
    labs = _names(db)
    line = [f"{(db.get(User, b.user_id) or User(full_name='?')).full_name}, {hm(b.start_time)} to {hm(b.end_time)}" + ("" if lab else f", {labs[b.lab_id].name}") for b in rows]
    if len(rows) == 1:
        return Part(f"{line[0].replace(', ', ' has a booking ' + d + ', ', 1)}." if not lab else f"{line[0].split(',')[0]} booked the {lab.name} {d}, {line[0].split(', ')[1]}.", **kw)
    return Part(f"{len(rows)} bookings {d}" + (f" in the {lab.name}" if lab else "") + ":", details=line[:8], **kw)


def bookings_ahead(db: Session, now: datetime, lab: Optional[Lab] = None, days: int = 7) -> Part:
    """The bookings of the coming week, day by day (staff only)."""
    q = select(Booking).where(Booking.status.in_(_ACTIVE), Booking.start_time > now, Booking.start_time < now + timedelta(days=days)).order_by(Booking.start_time)
    rows = db.scalars(q.where(Booking.lab_id == lab.id) if lab else q).all()
    kw = dict(intent="person_booking_status", sources=[src("Bookings", now)], as_of=now, link={"label": "Open Bookings", "to": "/admin/bookings"})
    if not rows:
        return Part(f"No booking{' for the ' + lab.name if lab else ''} is recorded for the next {days} days.", **kw)
    labs = _names(db)
    line = [f"{base.cap(on(b.start_time, now).replace('on ', ''))}, {hm(b.start_time)} to {hm(b.end_time)}: "
            f"{(db.get(User, b.user_id) or User(full_name='?')).full_name}" + ("" if lab else f", {labs[b.lab_id].name}") for b in rows]
    return Part(f"{plural(len(rows), 'booking')} in the next {days} days:", details=line[:8] + ([f"And {len(rows) - 8} more."] if len(rows) > 8 else []), **kw)


def capacity(lab: Lab, now: datetime) -> Part:
    return Part(f"The {lab.name} has room for {plural(lab.capacity, 'person', 'people')}.", "booking_and_access_workflow", sources=[src("Laboratory list", now)], as_of=now)


def capacities(db: Session, now: datetime, which: str = "") -> Part:
    """which: "most" | "least" when the biggest or the smallest lab was asked for."""
    rows = db.scalars(select(Lab).where(Lab.is_active.is_(True)).order_by(Lab.id)).all()
    kw = dict(intent="booking_and_access_workflow", sources=[src("Laboratory list", now)], as_of=now)
    if not rows:
        return Part("No active lab is registered.", **kw)
    if len(rows) == 1:
        return capacity(rows[0], now)
    lo, hi = min(x.capacity for x in rows), max(x.capacity for x in rows)
    if which and lo != hi:
        best = [x for x in rows if x.capacity == (hi if which == "most" else lo)]
        names = join([f"the {x.name}" for x in best])
        return Part(f"{names[:1].upper()}{names[1:]} {'has' if len(best) == 1 else 'have'} room for the {'most' if which == 'most' else 'fewest'} people: {hi if which == 'most' else lo}.",
                    details=[f"{x.name}: {plural(x.capacity, 'person', 'people')}" for x in rows], limits=["The size in square metres is not recorded."], **kw)
    return Part(f"There are {len(rows)} active labs, with room for {lo if lo == hi else f'{lo} to {hi}'} people.",
                details=[f"{x.name}: {plural(x.capacity, 'person', 'people')}" for x in rows], **kw)


# ------------------------------------------------------------------------------------------------------ visits ---
def visits(db: Session, start: datetime, end: datetime, words: str, now: datetime, lab: Optional[Lab] = None, entries: bool = False) -> Part:
    rows = [s for s in db.scalars(select(AccessSession).where(AccessSession.started_at >= start, AccessSession.started_at < end)).all() if lab is None or s.lab_id == lab.id]
    kw = dict(intent="person_last_recorded_presence", sources=[src("Door records", now)], as_of=now, link=REPORT)
    if not rows:
        return Part(f"No door entry {_is(words)} recorded {words}.", **kw)
    who = plural(len({s.user_id for s in rows}), 'person', 'people')
    return Part(f"{plural(len(rows), 'door entry', 'door entries')} {words}, by {who}." if entries else f"{who} entered the lab {words}, with {plural(len(rows), 'door entry', 'door entries')}.",
                limits=["Somebody who walks in with another person is not counted."], **kw)


def exits(db: Session, start: datetime, end: datetime, words: str, now: datetime, lab: Optional[Lab] = None) -> Part:
    """'For how many visits was an exit recorded?'"""
    rows = [s for s in db.scalars(select(AccessSession).where(AccessSession.started_at >= start, AccessSession.started_at < end)).all() if lab is None or s.lab_id == lab.id]
    kw = dict(intent="person_last_recorded_presence", sources=[src("Door records", now)], as_of=now, link=REPORT)
    if not rows:
        return Part(f"No exit {_is(words)} recorded {words}, and no door entry either.", **kw)
    done = sum(1 for s in rows if s.end_reason == SessionEndReason.EXIT_RECORDED)
    return Part(f"An exit {_is(words)} recorded for {done or 'none'} of the {plural(len(rows), 'door entry', 'door entries')} {words}." if len(rows) > 1 else
                f"{'An' if done else 'No'} exit {_is(words)} recorded for the one door entry {words}.",
                limits=["The door has no reader on the inside, so most people leave without a record."], **kw)


def visit_length(db: Session, start: datetime, end: datetime, words: str, now: datetime) -> Part:
    rows = db.scalars(select(AccessSession).where(AccessSession.started_at >= start, AccessSession.started_at < end)).all()
    known = [(s.ended_at - s.started_at).total_seconds() / 60 for s in rows if s.ended_at and s.end_reason == SessionEndReason.EXIT_RECORDED]
    kw = dict(intent="person_last_recorded_presence", sources=[src("Door records", now)], as_of=now)
    if not known:
        return Part("I can't say how long visits last: the door does not record when somebody leaves" + (f" ({_n(len(rows), 'entry', 'entries')} {words})." if rows else "."),
                    route=CANNOT, state="unknown", confidence=base.LOW, **kw)
    left = len(rows) - len(known)
    lead = f"The one visit with a recorded end lasted {num(known[0], 0)} minutes ({words})." if len(known) == 1 else \
        f"{num(sum(known) / len(known), 0)} minutes on average {words}, counted from the {len(known)} visits with a recorded end."
    return Part(lead, details=[f"{left} other {'visit has' if left == 1 else 'visits have'} no recorded end."] if left else [], **kw)


# --------------------------------------------------------------------------------------- alerts, issues, devices ---
_HAZARDS = {"smoke or gas": r"\b(?:smoke|gas)\b", "flame": r"\b(?:flames?|fire)\b", "temperature": r"\btemperature\b", "humidity": r"\bhumidity\b"}


def hazard(n: str) -> Optional[str]:
    """The kind of alert a question names: "did the gas alarm go off" -> "smoke or gas"."""
    return next((k for k, rx in _HAZARDS.items() if re.search(rx, n)), None)


def hazards(n: str) -> list[str]:
    """All kinds of alert that a question names: "smoke or flame alerts" -> both."""
    return [k for k, rx in _HAZARDS.items() if re.search(rx, n)]


def alerts(db: Session, start: datetime, end: datetime, words: str, now: datetime, lab: Optional[Lab] = None, kind: Optional[str] = None, closed: bool = False) -> Part:
    rows = [a for a in db.scalars(select(Alert).where(Alert.created_at >= start, Alert.created_at < end)).all() if lab is None or a.lab_id == lab.id]
    kw = dict(intent="environment_alert_status", sources=[src("Alerts", now)], as_of=now, link={"label": "Open Incidents", "to": "/admin/incidents"})
    if kind:
        rows = [a for a in rows if re.search(_HAZARDS[kind], f"{a.title} {a.dedupe_key or ''}".lower().replace("_", " "))]
        kw["limits"] = ["While the environment node is offline, it cannot warn."] if kind != "temperature" else []
    if not rows:
        return Part(f"No {kind + ' ' if kind else ''}alert was raised {words}.", **kw)
    labs = _names(db)
    n = Counter(_title(a.title, labs) for a in rows)
    left = sum(1 for a in rows if not a.is_resolved)
    if len(rows) == 1:
        return Part(f"One alert was raised {words}: {_title(rows[0].title, labs)}. It is {'still open' if left else 'closed'}.", **kw)
    if closed:
        done = len(rows) - left
        if not left:
            return Part(f"{'Both' if done == 2 else f'All {done}'} alerts raised {words} are closed.", **kw)
        return Part(f"{done or 'None'} of the {len(rows)} alerts raised {words} {'is' if done < 2 else 'are'} closed; {left or 'none'} {'is' if left in (0, 1) else 'are'} still open.", **kw)
    return Part(f"{len(rows)} alerts were raised {words}; {left or 'none'} {'is' if left in (0, 1) else 'are'} still open.",
                details=[f"{t}: {plural(c, 'time')}" for t, c in n.most_common(4)], **kw)


def issues(db: Session, start: datetime, end: datetime, words: str, now: datetime, solved: Optional[bool] = None) -> Part:
    n = lambda col: db.scalar(select(func.count()).select_from(Issue).where(col >= start, col < end)) or 0  # noqa: E731
    new, done = n(Issue.created_at), n(Issue.resolved_at)
    kw = dict(intent="maintenance_historical_issue", sources=[src("Maintenance reports", now)], as_of=now, link={"label": "Open Maintenance", "to": "/issues"})
    was = lambda k: "was" if k < 2 else "were"  # noqa: E731
    if solved:
        return Part(f"{base.cap(_n(done, 'problem'))} {was(done)} solved {words}; {_n(new, 'new one')} {was(new)} reported.", **kw)
    return Part(f"{base.cap(_n(new, 'problem'))} {was(new)} reported {words}" + (f", and {done or 'none'} {was(done)} solved." if new or done else "."), **kw)


def overdue(db: Session, now: datetime, lab: Optional[Lab] = None) -> Part:
    """Open problems that wait longer than the planned time of their severity."""
    from app.services.issues import ACTIVE, is_overdue, sla_hours
    rows = [i for i in db.scalars(select(Issue).where(Issue.status.in_(ACTIVE)).order_by(Issue.created_at)).all() if lab is None or i.lab_id == lab.id]
    late = [i for i in rows if is_overdue(i, now)]
    kw = dict(intent="maintenance_current_issue", sources=[src("Maintenance reports", now)], as_of=now, link={"label": "Open Maintenance", "to": "/issues"})
    if not rows:
        return Part("No problem is open, so none is overdue.", **kw)
    if not late:
        return Part("The one open problem is not overdue." if len(rows) == 1 else f"None of the {len(rows)} open problems is overdue.", **kw)
    plan = lambda h: plural(int(h // 24), "day") if h >= 48 else plural(int(h), "hour")  # noqa: E731
    line = lambda i: f"{i.title} ({i.severity.value.lower()}, open for {_age(i.created_at, now)} instead of {plan(sla_hours()[i.severity.value])})"  # noqa: E731
    whole = {1: "The one open problem is", 2: "Both open problems are"}.get(len(rows), f"All {len(rows)} open problems are")
    lead = f"{whole} overdue" if len(late) == len(rows) else f"{len(late)} of {len(rows)} open problems {'is' if len(late) == 1 else 'are'} overdue"
    return Part(f"{lead}: {line(late[0])}.", **kw) if len(late) == 1 else Part(f"{lead}.", details=[line(i) for i in late[:6]], **kw)


def _age(t: datetime, now: datetime) -> str:
    h = (now - utc(t)).total_seconds() / 3600
    return plural(int(h // 24), "day") if h >= 48 else plural(max(1, int(h)), "hour")


def moved_alone(db: Session, start: datetime, end: datetime, words: str, now: datetime, lab: Optional[Lab] = None) -> Part:
    """'Was there movement at any equipment while nobody was there?' - the camera's own events."""
    rows = db.scalars(select(SecurityEvent).where(SecurityEvent.kind == "EQUIPMENT_MOTION", SecurityEvent.created_at >= start, SecurityEvent.created_at < end)
                      .order_by(SecurityEvent.created_at.desc())).all()
    rows = [e for e in rows if lab is None or e.lab_id == lab.id]
    kw = dict(intent="maintenance_historical_issue", sources=[src("Camera events", now)], as_of=now, link={"label": "Open Security camera", "to": "/admin/security"},
              limits=["The cameras only watch equipment that has a box in their picture."])
    if not rows:
        return Part(f"No movement at equipment {_is(words)} recorded {words} while nobody was there.", **kw)
    zone = lambda e: (db.get(SecurityZone, e.zone_id).name if e.zone_id and db.get(SecurityZone, e.zone_id) else "an item")  # noqa: E731
    det = [f"{base.cap(zone(e))}, {at(e.created_at, now)}" for e in rows[:4]]
    return Part(f"Yes, {'once' if len(rows) == 1 else plural(len(rows), 'time')} {words}: {zone(rows[0])}, {at(rows[0].created_at, now)}." if len(rows) == 1 else
                f"Yes, {plural(len(rows), 'time')} {words}.", details=det if len(rows) > 1 else [], **kw)


_MOVED = ("Equipment moved or missing", "Equipment not seen for a while")


def moved_or_missing(db: Session, now: datetime, lab: Optional[Lab] = None) -> Part:
    """'Is any equipment moved or missing?' - open camera alerts and open reports, nothing else."""
    al = [a for a in db.scalars(select(Alert).where(Alert.is_resolved.is_(False)).order_by(Alert.created_at.desc())).all()
          if (lab is None or a.lab_id == lab.id) and any(a.title.lower().startswith(t.lower()) for t in _MOVED)]
    rep = [i for i in db.scalars(select(Issue).where(Issue.category == "MISSING").order_by(Issue.created_at.desc())).all()
           if (lab is None or i.lab_id == lab.id) and i.status.value not in ("RESOLVED", "CLOSED", "REJECTED")]
    kw = dict(intent="maintenance_current_issue", sources=[src("Alerts", now), src("Maintenance reports", now)], as_of=now, link={"label": "Open Incidents", "to": "/admin/incidents"},
              limits=["The cameras only watch equipment that has a box in their picture."])
    if not al and not rep:
        return Part("Nothing is reported as moved or missing.", **kw)
    labs = _names(db)
    line = [f"{_title(a.title, labs)} ({at(a.created_at, now)})" for a in al] + [f"{i.title} (reported {at(i.created_at, now)})" for i in rep]
    return Part(f"One report is open: {line[0]}.", **kw) if len(line) == 1 else Part(f"{len(line)} reports are open.", details=line[:6], **kw)


_KIND = [(r"\bcameras?\b", DeviceType.SECURITY_CAMERA, "camera"), (r"\bpcs?\b|\bcomputers?\b", DeviceType.PC, "lab PC"), (r"\brobots?\b", DeviceType.ROBOT, "robot")]


def offline_most(db: Session, start: datetime, end: datetime, words: str, now: datetime, text: str = "") -> Part:
    rows = db.execute(select(Alert.device_id, func.sum(Alert.occurrences)).where(Alert.title.ilike("%offline%"), Alert.device_id.is_not(None), Alert.created_at >= start,
                                                                                 Alert.created_at < end).group_by(Alert.device_id)).all()
    kw = dict(intent="maintenance_historical_issue", sources=[src("Alerts", now)], as_of=now, state="historical")
    rows = sorted(((int(n), db.get(Device, d)) for d, n in rows), key=lambda x: -x[0])
    typ, word = next(((t, w) for rx, t, w in _KIND if re.search(rx, text)), (None, "device"))
    rows = [(n, d) for n, d in rows if d is not None and typ in (None, d.device_type)]
    if not rows:
        return Part(f"No {word} raised an offline alert {words}.", **kw)
    return Part(f"{_called(rows[0][1])} went offline most often {words}: {plural(rows[0][0], 'time')}.", details=[f"{_called(d)}: {plural(n, 'time')}" for n, d in rows[1:4]],
                limits=["Counted from the alerts. A short loss of the network that raised no alert is not included."], **kw)


_USED = {"pc": ((DeviceType.PC,), "of the lab PCs"), "robot": ((DeviceType.ROBOT,), "of a robot"), "all": ((DeviceType.PC, DeviceType.ROBOT), "of the equipment")}


def _use(db: Session, devs: dict, start: datetime, end: datetime, now: datetime) -> Counter:
    use: Counter = Counter()
    for s in db.scalars(select(EquipmentSession).where(EquipmentSession.device_id.in_(devs), EquipmentSession.state == "RUNNING", EquipmentSession.started_at < end)).all():
        a, b = max(utc(s.started_at), start), min(utc(s.ended_at) if s.ended_at else now, end)
        if b > a:
            use[s.device_id] += (b - a).total_seconds() / 3600
    return use


def hours_used(db: Session, t, start: datetime, end: datetime, words: str, now: datetime) -> Part:
    """'How many hours did the UR5e run this week?'"""
    devs = {d.id: d for d in entities.devices_of(db, t)}
    robot = t.type == "robot"
    kw = dict(intent="robot_monitoring" if robot else "device_current_status", sources=[src("Equipment use", now)], as_of=now, subject=t.id)
    if not devs:
        return Part(f"{t.the} {t.be('is', 'are')} not registered in the portal, so no hours are recorded for {t.be('it', 'them')}.", route=CANNOT, state="unknown", confidence=base.LOW, **kw)
    h = sum(_use(db, devs, start, end, now).values())
    the = t.the[:1].lower() + t.the[1:] if t.the.startswith("The ") else t.the
    limits = ["Only the time counts in which a joint moved."] if robot else ["Counted from the times somebody was signed in."]
    if not h:
        return Part(f"No {'movement' if robot else 'use'} of {the} {_is(words)} recorded {words}.", limits=limits, **kw)
    return Part(f"{t.the} {'moved' if robot else 'was in use'} for {_hours(h)} {words}.", limits=limits, **kw)


def equipment_used(db: Session, which: str, start: datetime, end: datetime, words: str, now: datetime) -> Part:
    """Hours of use from the sessions of the PCs (somebody signed in) and the robots (at least one joint moving)."""
    kinds, name = _USED[which]
    devs = {d.id: d for d in entities.real_devices(db) if d.device_type in kinds}
    use = _use(db, devs, start, end, now)
    kw = dict(intent="robot_monitoring" if which == "robot" else "device_current_status", sources=[src("Equipment use", now)], as_of=now)
    if not use:
        return Part(f"No {'movement' if which == 'robot' else 'use'} {name} {_is(words)} recorded {words}.", **kw)
    rows = use.most_common(4)
    det = [f"{_called(devs[k])}: {_hours(v)}" for k, v in rows[1:]] + ([f"{_called(d)}: nothing recorded" for k, d in devs.items() if k not in use] if which == "robot" else [])
    return Part(f"{_called(devs[rows[0][0]])} was used most {words}: {_hours(rows[0][1])}.", details=det,
                limits=["For a robot only the time counts in which a joint moved."] if any(devs[k].device_type == DeviceType.ROBOT for k, _ in rows) else [], **kw)


# ---------------------------------------------------------------------------------------------------- readings ---
_UNIT = {"temperature": "°C", "humidity": "%"}


def readings(db: Session, metric: str, how: str, start: datetime, end: datetime, words: str, now: datetime, lab: Optional[Lab] = None) -> Part:
    """how: high | low | mean | all"""
    q = [SensorReading.metric == metric, SensorReading.recorded_at >= start, SensorReading.recorded_at < end] + ([SensorReading.lab_id == lab.id] if lab else [])
    n, mean = db.execute(select(func.count(), func.avg(SensorReading.value)).where(*q)).one()
    words = f"in the {lab.name} {words}" if lab else words
    kw = dict(intent="environment_current_reading", sources=[src("Sensor history", now)], as_of=now, state="historical", link={"label": "Open sensor history", "to": "/admin/sensors"})
    if not n:
        return Part(f"No {metric} {_is(words)} recorded {words}.", route=CANNOT, confidence=base.LOW, **{**kw, "state": "unknown"})
    unit = _UNIT.get(metric, "")
    few = [f"Only {plural(n, 'reading')} {'is' if n == 1 else 'are'} stored for this time."] if n < 20 else []
    val = lambda v: f"{num(v, 1)} {unit}".strip()  # noqa: E731
    if how == "all":
        low, high = db.execute(select(func.min(SensorReading.value), func.max(SensorReading.value)).where(*q)).one()
        if num(low, 1) == num(high, 1):
            return Part(f"The {metric} {words} was {val(mean)}.", limits=few, **kw)
        return Part(f"The {metric} {words} was between {num(low, 1)} and {val(high)}, {val(mean)} on average.", limits=few, **kw)
    if how == "mean":
        return Part(f"The average {metric} {words} was {val(mean)}.", limits=few, **kw)
    col = SensorReading.value.desc() if how == "high" else SensorReading.value.asc()
    r = db.scalar(select(SensorReading).where(*q).order_by(col, SensorReading.recorded_at.desc()))
    return Part(f"The {'highest' if how == 'high' else 'lowest'} {metric} {words} was {val(r.value)}, {at(r.recorded_at, now)}.", limits=few, **kw)


# ------------------------------------------------------------------------------------------------ the whole lab ---
def than_before(db: Session, metric: str, more: bool, was: bool, n: str, now: datetime, lab: Optional[Lab] = None) -> Part:
    """'Was it hotter yesterday?' / 'Is it warmer than yesterday?' - the two averages next to each other."""
    s, e, w = period(n, now, 1)
    today = period("today", now)

    def mean(a, b):
        q = [SensorReading.metric == metric, SensorReading.recorded_at >= a, SensorReading.recorded_at < b] + ([SensorReading.lab_id == lab.id] if lab else [])
        return db.scalar(select(func.avg(SensorReading.value)).where(*q))
    old, new = mean(s, e), mean(today[0], today[1])
    kw = dict(intent="environment_current_reading", sources=[src("Sensor history", now)], as_of=now, link={"label": "Open sensor history", "to": "/admin/sensors"})
    if old is None or new is None:
        return Part(f"I can't compare: no {metric} {_is(w if old is None else 'today')} recorded {w if old is None else 'today'}.", route=CANNOT, state="unknown", confidence=base.LOW, **kw)
    u = _UNIT.get(metric, "")
    diff = old - new if was else new - old
    yes = diff > 0.05 if more else diff < -0.05
    return Part(f"{'Yes' if yes else 'No'}. The average {metric} was {num(old, 1)} {u} {w} and is {num(new, 1)} {u} today so far.", state="historical", **kw)


def summary(db: Session, start: datetime, end: datetime, words: str, now: datetime, lab: Optional[Lab] = None, chart: bool = False) -> Part:
    """What happened in a period, in one sentence; the numbers of the report page."""
    from app.services import agent_history
    from app.services.automation import period_report
    r = period_report(db, start, end)
    b, m, ac = r["bookings"], r["maintenance"], {"granted": r["sessions"]["started"], "denied": r["access"]["denied"]}
    kw = dict(intent="maintenance_historical_issue", sources=[src("Lab report", now)], as_of=now, link=REPORT)
    if not any((b["confirmed"], ac["granted"], ac["denied"], m["opened"], m["resolved"], r["alerts"]["opened"])):
        return Part(f"Nothing {_is(words)} recorded {words}: no booking, no door entry, no alert and no reported problem.", **kw)
    det = [f"Bookings: {b['confirmed']} ({_hours(b['booked_hours'])})" + (f", {b['no_show']} without a door entry" if b["no_show"] else ""),
           f"Door: {_n(ac['granted'], 'entry', 'entries')}, {ac['denied']} refused",
           f"Problems: {m['opened']} reported, {m['resolved']} solved, {m['open_now']} open now", f"Alerts: {r['alerts']['opened']}"]
    top = next((x for x in r["labs"] if x["bookings"]), None)
    if top and len([x for x in r["labs"] if x["bookings"]]) > 1:
        lab_ = db.scalar(select(Lab).where(Lab.code == top["lab_code"]))
        det.append(f"Most booked: {lab_.name if lab_ else top['lab_code']}")
    return Part(f"{base.cap(words)}: {_n(b['confirmed'], 'booking')}, {_n(ac['granted'], 'door entry', 'door entries')} and {_n(m['opened'], 'new problem')}.",
                details=det, charts=agent_history.charts(db, start, end, lab) or None if chart else None, **kw)


_ODD = {"denial_burst": lambda x: f"{x['count']} refused entries within a short time", "repeated_identity_mismatch": lambda x: f"The finger or face did not fit the card or code {x['count']} times",
        "after_hours_access": lambda x: f"{plural(x['count'], 'entry', 'entries')} outside the usual hours", "forced_entry": lambda x: f"The door was opened without permission ({plural(x['count'], 'alarm')})",
        "door_held_open": lambda x: f"The door stayed open too long ({plural(x['count'], 'alarm')})", "device_flapping": lambda x: x["detail"].split(" - ")[0],
        "denials_above_baseline": lambda x: f"More refused entries than usual ({x['count']})"}


def unusual(db: Session, start: datetime, words: str, now: datetime) -> Part:
    """The rules of the operations page: what does not look like a normal day."""
    from app.services.automation import anomalies
    rows = anomalies(db, max(1, round((now - start).total_seconds() / 3600)))["anomalies"]
    kw = dict(intent="maintenance_historical_issue", sources=[src("Door records", now), src("Device log", now)], as_of=now, link={"label": "Open Operations", "to": "/admin/operations"},
              limits=["Checked: refused entries, entries at night, door alarms and devices that keep dropping out."])
    if not rows:
        return Part(f"Nothing unusual was found {words}.", **kw)
    out = [_ODD[x["rule"]](x) if x["rule"] in _ODD else x["detail"] for x in rows]
    if len(out) == 1:
        return Part(f"One thing is unusual {words}: {out[0][:1].lower() + out[0][1:]}.", **kw)
    return Part(f"{len(out)} things are unusual {words}.", details=out[:5], **kw)


def fix_first(db: Session, now: datetime) -> Part:
    from app.services.automation import maintenance_priorities
    rows = maintenance_priorities(db, limit=4)["priorities"]
    kw = dict(intent="maintenance_current_issue", sources=[src("Maintenance reports", now)], as_of=now, link={"label": "Open Maintenance", "to": "/issues"})
    if not rows:
        return Part("No problem is reported as open, so there is nothing to fix first.", limits=["Only reported problems are known here."], **kw)

    def line(r):
        return f"{r['title']} ({r['severity'].lower()}{', late' if r['overdue'] else ''}{'' if r['assigned'] else ', nobody has taken it yet'})"
    return Part(f"First: {line(rows[0])}.", details=[f"Then: {line(r)}" for r in rows[1:3]],
                limits=["The order follows how serious it is, how long it has waited and the next bookings."] if len(rows) > 1 else [], **kw)


def _needs(db: Session, lab: Lab, now: datetime) -> tuple[int, list[str]]:
    """(how much a lab needs somebody, what for)"""
    from app.services import automation
    from app.services.devices import device_out
    r = automation.lab_readiness(db, lab, now)
    off = [d for d in entities.real_devices(db) if d.lab_id == lab.id and device_out(d, now=now).state == "OFFLINE"]
    out = []
    if r["environment_hazards"]:
        out.append("a hazard is reported right now")
    if r["controller"] == "OFFLINE":
        out.append("the door controller is offline")
    if r["environment"] == "OFFLINE":
        out.append("the environment node is offline, so smoke and flame are not watched")
    if r["open_alerts"]:
        out.append(f"{plural(r['open_alerts'], 'open alert')}")
    if r["open_issues"]:
        c = r["critical_issues"]
        out.append(f"{plural(r['open_issues'], 'open problem')}" + (f" ({c} critical)" if c else ""))
    if off:
        out.append(f"{plural(len(off), 'device')} offline")
    return (1000 * len(r["environment_hazards"]) + 200 * r["critical_issues"] + 100 * len(r["warnings"]) + 40 * r["high_issues"] + 20 * r["open_alerts"]
            + 10 * r["open_issues"] + 2 * len(off)), out


def ready(db: Session, lab: Lab, now: datetime) -> Part:
    points, why = _needs(db, lab, now)
    kw = dict(intent="device_current_status", sources=[src("Laboratory status", now)], as_of=now, link={"label": "Open the lab page", "to": f"/labs/{lab.id}"},
              limits=["Only what is reported to the portal is known here."])
    if not why:
        return Part(f"Yes, nothing in the records speaks against using the {lab.name}.", confidence=base.MEDIUM, **kw)
    return Part(f"Not completely: {join(why)} in the {lab.name}." if points >= 100 else f"It can be used. For the {lab.name} the records show {join(why)}.", **kw)


def compare(db: Session, labs: list, now: datetime) -> Part:
    """'Which of these labs needs attention first?' - counted, with the reasons."""
    named = len(labs) > 1
    labs = labs if named else db.scalars(select(Lab).where(Lab.is_active.is_(True)).order_by(Lab.code)).all()
    rows = sorted(((*_needs(db, x, now), x) for x in labs), key=lambda r: -r[0])
    kw = dict(intent="maintenance_current_issue", sources=[src("Laboratory status", now), src("Maintenance reports", now)], as_of=now, link={"label": "Open Laboratories", "to": "/labs"})
    if not rows[0][0]:
        return Part(f"{'None of them' if named else 'No lab'} needs attention: no open alert, no open problem and no device offline.", **kw)
    line = lambda r: f"{r[2].name}: {join(r[1]) if r[1] else 'nothing open'}"  # noqa: E731
    return Part(f"The {rows[0][2].name} needs attention first: {join(rows[0][1])}.", details=[line(r) for r in rows[1:] if named or r[0]][:4], **kw)


def parts_taken(db: Session, start: datetime, end: datetime, words: str, now: datetime, which: bool, kind: str = "") -> Part:
    rows = db.scalars(select(InventoryTransaction).where(InventoryTransaction.kind == "WITHDRAWAL", InventoryTransaction.recorded_at >= start, InventoryTransaction.recorded_at < end)).all()
    n = sum(abs(t.delta_qty_est or 0) for t in rows)
    kw = dict(intent="inventory_current_estimate", sources=[src("Stock changes", now)], as_of=now, link={"label": "Open Consumables", "to": "/admin/equipment?tab=consumables"})
    done = f"About {plural(n, 'piece')} {'was' if n == 1 else 'were'} taken out {words}, in {plural(len(rows), 'withdrawal')}." if rows else f"No withdrawal {_is(words)} recorded {words}."
    if which:
        return Part("I can't rank the parts: a stock change is recorded for the bin, not for the kind of part.", details=[done], route=CANNOT, state="unknown", confidence=base.LOW, **kw)
    if kind and rows:
        return Part(f"{done} The records do not say how many of them were {kind}s.", confidence=base.LOW, limits=["The numbers are estimates from the weight."], **kw)
    return Part(done, confidence=base.MEDIUM, limits=["The numbers are estimates from the weight."] if rows else [], **kw)


def trend(db: Session, metric: str, now: datetime, lab: Optional[Lab] = None, n: str = "") -> Part:
    """'Is it getting warmer?', 'What is the temperature trend?' - today's average next to the days before."""
    s, e, w = period(n, now, 7)
    p = readings(db, metric, "all", s, e, w, now, lab)
    today = period("today", now)

    def mean(a, b):
        q = [SensorReading.metric == metric, SensorReading.recorded_at >= a, SensorReading.recorded_at < b] + ([SensorReading.lab_id == lab.id] if lab else [])
        return db.scalar(select(func.avg(SensorReading.value)).where(*q))
    new, old = mean(today[0], now), mean(s, today[0])
    if p.route is None and new is not None and old is not None:
        d, u = new - old, _UNIT.get(metric, "")
        word = "about the same as" if abs(d) < (0.5 if metric == "temperature" else 3) else f"{num(abs(d), 1)} {u} {'higher' if d > 0 else 'lower'} than"
        p.text += f" Today's average so far is {num(new, 1)} {u}, {word} on the days before."
    return p


def versus(db: Session, n: str, now: datetime) -> Part:
    """'Compare this week with the week before' - the same numbers for both, or the one that is asked for."""
    from app.services.automation import period_report
    if re.search(r"\btoday\b|\byesterday\b", n):
        s = period("today", now)[0]
        spans, names = [(s, now), (s - timedelta(days=1), s)], ("today so far", "yesterday")
    else:
        d = 30 if re.search(r"\bmonth", n) else 7
        end = period("today", now)[0] + timedelta(days=1)
        spans, names = [(end - timedelta(days=d), end), (end - timedelta(days=2 * d), end - timedelta(days=d))], (f"in the last {d} days", f"in the {d} days before")
    a, b = (period_report(db, *x) for x in spans)
    rows = [("booking", "bookings", r"\bbook|\breserv", lambda r: r["bookings"]["confirmed"]),
            ("door entry", "door entries", r"\bdoor\b(?!.*\b(?:refus|denied|reject))|\bentr|\bvisit|\bpeople\b", lambda r: r["sessions"]["started"]),
            ("refused entry", "refused entries", r"\brefus|\bdenied\b|\breject", lambda r: r["access"]["denied"]),
            ("new problem", "new problems", r"\bproblem|\bissue|\bticket|\brepair|\bmaintenance\b|\bfault", lambda r: r["maintenance"]["opened"]),
            ("alert", "alerts", r"\balert|\balarm|\bwarning", lambda r: r["alerts"]["opened"])]
    kw = dict(intent="maintenance_historical_issue", sources=[src("Lab report", now)], as_of=now, state="historical", link=REPORT)
    asked = [r for r in rows if re.search(r[2], n)]
    if len(asked) == 1:
        one_, many, _, f = asked[0]
        x, y = f(a), f(b)
        return Part(f"{base.cap(plural(x, one_, many))} {names[0]}, {y or 'none'} {names[1]}" + (f": {abs(x - y)} {'more' if x > y else 'fewer'}." if x != y and y else "."), **kw)
    what = asked or rows
    diff = [(f(a), f(b), m) for _, m, _, f in what]
    up, down = [m for x, y, m in diff if x > y], [m for x, y, m in diff if x < y]
    lead = " and ".join(t for t in (f"more {join(up, 'and')}" if up else "", f"fewer {join(down, 'and')}" if down else "") if t) or "no difference"
    return Part(f"{base.cap(lead)} {names[0]} than {names[1]}." if up or down else f"No difference between {names[0].replace('in ', '', 1)} and {names[1].replace('in ', '', 1)}.",
                details=[f"{base.cap(m)}: {x}, before {y}" for x, y, m in diff], **kw)


def health(db: Session, now: datetime, lab: Optional[Lab] = None) -> Part:
    from app.services.health_score import score_labs
    rows = [r for r in score_labs(db, now) if r["score"] is not None and (lab is None or r["lab_id"] == lab.id)]
    kw = dict(intent="device_current_status", sources=[src("Lab health score", now)], as_of=now, link={"label": "Open Laboratories", "to": "/labs"})
    if not rows:
        return Part("No health score can be worked out: no lab has data for it.", route=CANNOT, state="unknown", confidence=base.LOW, **kw)
    rows.sort(key=lambda r: r["score"])
    word = {"GOOD": "good", "FAIR": "fair", "POOR": "poor"}
    # the weakest parts in plain words: "9 of 19 devices reporting" - "2 open alerts"
    say = lambda x: re.sub(r"(\d) devices reporting", r"\1 devices report", x.replace(" (0 high/critical)", "").replace("high/critical", "serious").replace("active issue reports", "open problems"))  # noqa: E731
    weak = [say(p["evidence"]) for p in sorted((p for p in rows[0]["parts"].values() if p["value"] is not None and p["value"] < 1), key=lambda p: p["value"])][:3]
    rest_ = rows[1:]
    good = [r for r in rest_ if r["score"] >= 99.5]
    det = ([f"What lowers it: {join(weak)}."] if weak else []) + [f"{r['lab_name']}: {r['score']:.0f}" for r in rest_ if r not in good][:4] \
        + ([f"{'The other' if len(good) == len(rest_) else 'All other'} {len(good)} labs: 100."] if len(good) > 1 else [f"{good[0]['lab_name']}: 100."] if good else [])
    return Part(f"The {rows[0]['lab_name']} scores {rows[0]['score']:.0f} of 100 ({word.get(rows[0]['band'], 'unknown')}).", details=det,
                limits=["The score shows where to look first. It does not certify that a lab is safe."], **kw)


_EVENT = {"ACCESS_GRANTED": "was let in", "ACCESS_DENIED": "was refused at the door"}


def latest(db: Session, now: datetime) -> Part:
    """'What just happened?' - door, alerts and robots of the last 24 hours, newest first."""
    from app.models import AccessEvent, RobotEvent
    since = now - timedelta(hours=24)
    rows = []
    for e in db.scalars(select(AccessEvent).where(AccessEvent.created_at >= since).order_by(AccessEvent.created_at.desc()).limit(8)).all():
        u = db.get(User, e.user_id) if e.user_id else None
        k = e.event_type.value
        rows.append((utc(e.created_at), f"{u.full_name if u else 'Somebody'} {_EVENT[k]}" if k in _EVENT else f"door: {k.replace('_', ' ').lower()}" + (f" ({u.full_name})" if u else "")))
    for x in db.scalars(select(Alert).where(Alert.created_at >= since).order_by(Alert.created_at.desc()).limit(5)).all():
        rows.append((utc(x.created_at), "alert: " + _title(x.title, {b.id: b for b in db.scalars(select(Lab)).all()})))
    for ev in db.scalars(select(RobotEvent).where(RobotEvent.occurred_at >= since).order_by(RobotEvent.occurred_at.desc()).limit(5)).all():
        d = db.get(Device, ev.device_id)
        rows.append((utc(ev.occurred_at), f"{_called(d) if d else 'A robot'}: {ev.kind.replace('_', ' ').lower()}"))
    kw = dict(intent="person_last_recorded_presence", sources=[src("Door records", now), src("Alerts", now)], as_of=now, link={"label": "Open Access monitor", "to": "/admin/access"})
    if not rows:
        return Part("Nothing was recorded in the last 24 hours: no door entry, no alert and no robot event.", **kw)
    rows.sort(key=lambda r: r[0], reverse=True)
    line = lambda r: f"{base.cap(at(r[0], now).replace('on ', ''))}: {r[1]}"  # noqa: E731
    return Part(f"The latest event, {at(rows[0][0], now)}: {rows[0][1]}.", details=[line(r) for r in rows[1:7]], **kw)


def pending(db: Session, now: datetime) -> Part:
    rows = db.scalars(select(Booking).where(Booking.status == BookingStatus.PENDING, Booking.end_time > now).order_by(Booking.start_time)).all()
    kw = dict(intent="person_booking_status", sources=[src("Bookings", now)], as_of=now, link={"label": "Open Bookings", "to": "/admin/bookings"})
    if not rows:
        return Part("No booking is waiting for approval.", **kw)
    labs = _names(db)
    line = [f"{(db.get(User, b.user_id) or User(full_name='?')).full_name}, {labs[b.lab_id].name}, {on(b.start_time, now).replace('on ', '')} {hm(b.start_time)} to {hm(b.end_time)}" for b in rows]
    return Part(f"{plural(len(rows), 'booking')} {'is' if len(rows) == 1 else 'are'} waiting for approval" + (f": {line[0]}." if len(rows) == 1 else "."), details=line[:8] if len(rows) > 1 else [], **kw)


def about_lab(db: Session, lab: Lab, now: datetime, staff: bool) -> Part:
    """'Tell me about the PLC lab': where it is, how many people fit, is it free now - and for staff what is open there."""
    place = (lab.location or "").strip()
    kw = dict(intent="equipment_physical_location", sources=[src("Laboratory list", now), src("Bookings", now)], as_of=now, link={"label": "Open the lab page", "to": f"/labs/{lab.id}"})
    if not lab.is_active:
        return Part(f"The {lab.name} ({lab.code}) is not active at the moment, so it can't be booked.", **kw)
    busy = _busy(db, now, lab)
    text = f"The {lab.name} ({lab.code}) " + (f"is in {place} and " if place else "") + f"has room for {plural(lab.capacity, 'person', 'people')}. It is " + \
        (f"booked now, until {hm(max(b.end_time for b in busy))}." if busy else "free now.")
    det = [] if place else ["No room is recorded for it."]
    if staff:
        why = _needs(db, lab, now)[1]
        det.append(f"Open there: {join(why)}." if why else "No alert and no problem is open there.")
    return Part(text, details=det, **kw)


def no_ranking(now: datetime) -> Part:
    return Part("I don't rank people. The door history shows who came in and when.", "person_last_recorded_presence", domain="none", route=CANNOT, state="unknown",
                link={"label": "Open Access monitor", "to": "/admin/access"}, as_of=now)


def backup(now: datetime) -> Part:
    from app.services.backups import read_status
    s = read_status()
    kw = dict(intent="AI_assistant_and_automation", sources=[src("Backup status", now)], as_of=now)
    ok = s.get("last_success")
    if not ok:
        return Part("I can't see a finished backup: the backup program has not reported one.", route=CANNOT, confidence=base.LOW, state="unknown", **kw)
    t = datetime.fromisoformat(ok)
    late = {"FAILED": " The latest try failed.", "STALE": " That is longer ago than planned."}.get(s["state"], "")
    return Part(f"The last database backup was made {at(t, now)}.{late}", details=[f"One is planned every {num(s['every_hours'], 0)} hours."] if s.get("every_hours") else [], **kw)


# ------------------------------------------------------------------------------------------------ the questions ---
_MOST = r"\b(?:most|busiest|more than|top|favou?rite|popular|highest use)\b"
_PAST = r"\b(?:today|daily|yesterday|the (?:day|week|month)|this (?:week|month|year|morning|afternoon|evening)|(?:last|past|previous) (?:week|month|night|\d+ (?:days?|weeks?|months?|hours?))|since|so far|weekly|monthly|(?:on |last )?(?:mon|tues|wednes|thurs|fri|satur|sun)day|" \
        r"\d{1,2}(?:st|nd|rd|th)? (?:of )?(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)\w*|(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)\w* \d{1,2})\b"
_WHEN_WORDS = ("today yesterday tomorrow after this last past previous week month year day days weeks months hour hours morning afternoon evening night since till until from to between so far now monday tuesday wednesday "
               "thursday friday saturday sunday january february march april may june july august september october november december jan feb mar apr jun jul aug sep sept oct nov dec weekly monthly record recorded "
               "total altogether overall whole during period time")


def answer(ctx, a) -> Optional[Part]:
    """The rule of the router. Every branch names the words it understands; a question with other content is left alone."""
    from app.services.assistant import router
    n, db, now, staff = a.n, ctx.db, ctx.now, ctx.staff

    def only(allowed: str) -> bool:
        return not router.rest(a, _WHEN_WORDS + " " + allowed)
    if not a.who and not [t for t in a.things if t.type != "lab"] and re.search(r"\bhow (?:often|much|well|heavily|regularly) (?:is|are|was|were|do (?:people|students|we|they)|does anybody|did (?:people|students)) (?:the |our |this )?(?:[\w&]+ ){0,2}"
                                                                                           r"(?:lab|room)?\b.*\b(?:used?|visited|booked|come|came|visit)\b|\b(?:usage|use|utili[sz]ation) of the (?:[\w&]+ ){0,2}lab\b", n) \
            and not router._COND.search(n) and only("often much well heavy heavily regular regularly use used usage utilisation utilization visit visited book booked people student come came to be lab room do by average usually normally"):
        if not staff:
            return Part("How much the labs are used is shown to staff only. Whether a lab is free stands under Book a lab.", "security_and_permissions", domain="none", route=CANNOT, state="unknown",
                        link={"label": "Book a lab", "to": "/book"})
        return summary(db, *period(n, now, 7), now, a.lab, False)
    if a.who or a.kind in ("why", "happens", "howoften", "howfast") or router._COND.search(re.sub(r"\bbefore\b|\bafter tomorrow\b|\bduring\b|\bwhile (?=nobody|no one|no-one|noone|the lab)", " ", n)):
        return None
    # -- everybody may ask these: rooms and times, never names
    room = a.lab or (_robotics(db) if re.search(r"\bin (?:the|our) lab\b", n) and not a.labs else None)
    if re.search(r"\b(?:capacity|room for|how many (?:people|persons?|students?) (?:fit|can|may|are allowed)|how (?:big|large)|seats?)\b", n) and room and \
            only("capacity room fit people person student many big large seat lab have space maximum enter work hold size can be allowed inside at once same time"):
        return capacity(room, now)
    if not a.lab and not a.labs and re.search(r"\b(?:labs?|each one|every one|rooms?)\b", n) and re.search(r"\bcapacit\w+\b|\b(?:biggest|largest|smallest|bigger|larger|smaller)\b|\bhow many (?:people|persons?|students?) (?:fit|can)\b|\bhow (?:big|large)\b", n) and \
            (re.search(r"\bwhich labs?\b|\b(?:each|every|all)\b|\b(?:which|what) is the (?:biggest|largest|smallest)\b", n) or re.search(r"(?i)\b(?:labs|laboratories)\b", a.text)) and only("biggest largest smallest bigger larger smaller capacity room fit people person student many big large lab each every all one which exist there have list show and maximum enter hold size can name active registered"):
        return capacities(db, now, "most" if re.search(r"\b(?:biggest|largest|bigger|larger)\b", n) else "least" if re.search(r"\b(?:smallest|smaller)\b", n) else "")
    if re.search(r"\b(?:which|what) labs?\b.*\b(?:can|may|could) (?:i|we|students?|you|be) (?:\w+ )?(?:book|reserve)", n) and only("lab can may could book reserve student which be"):
        from app.services.assistant import live
        p = live.labs(db, now)
        p.link = {"label": "Book a lab", "to": "/book"}
        return p
    if a.lab and re.search(r"\btell me (?:more )?about\b|\b(?:what|how) about\b|\bdescribe\b|\binfo(?:rmation)?\b|^what is\b|\bdetails? (?:of|about|on)\b", n) and not re.search(r"\b(?:happening|going on|new|up)\b", n) and not any(t.type != "lab" for t in a.things) and \
            only("tell more about describe info information detail lab what now room"):
        return about_lab(db, a.lab, now, staff)
    if re.search(r"\b(?:which|what|any)\b.*\blabs?\b", n) and re.search(r"\bready\b|\busable\b|\bcan (?:i|we|you|one) use\b|\bto use\b", n) and not a.lab and not a.things and only("ready usable use lab can may be which any now free right"):
        return labs_free(db, moment(n, now)[0], now)
    if re.search(r"\b(?:next|first|earliest|free|available|open)\b.*\b(?:slot|time|appointment)s?\b", n) and re.search(r"\b(?:free|available|open|possible)\b", n) and a.kind in ("yesno", "what", "none", "where", "when") \
            and not a.things and not a.assets and only("next first early earliest free available open possible slot time appointment lab room book booking have which any show there be o'clock am pm at for"):
        when, _, timed = moment(n, now)                    # "When is the next free slot on Tuesday?"
        lab = a.lab or _robotics(db)
        if lab is not None:
            return lab_free(db, lab, when, now, timed, True)
    the_lab = a.lab or (_robotics(db) if re.search(r"\bis the lab\b|\bthe lab (?:is )?(?:free|available)\b", n) and not a.labs else None)
    if re.search(r"\b(?:free|available|empty|vacant|unbooked)\b", n) and re.search(r"\blabs?\b|\broom\b", n) and a.kind in ("yesno", "what", "none", "where", "when") and not a.assets and \
            not any(t.type != "lab" for t in a.things) and only("free available empty vacant lab room book booking slot next which any list show there o'clock am pm have at be"):
        when, _, timed = moment(n, now)
        if the_lab:
            return lab_free(db, the_lab, when, now, timed, a.kind == "when")
        if not re.search(r"\bempty\b", n) or not staff:
            return labs_free(db, when, now, timed)
        from app.services.assistant import people
        return people.empty(db, now) if not a.labs else None
    if not staff:
        return None
    if a.kind == "who" and re.search(_MOST, n) and only("lab most often use used visit come came enter book booked busiest person student user door"):
        return no_ranking(now)
    if (len(a.labs) > 1 or not a.lab) and re.search(r"\blabs?\b|\blaborator", n) and re.search(r"\b(?:compare|comparison|versus|vs|difference|differ|better|worse|worst|attention|most problems?|most alerts?|first)\b", n) and \
            (len(a.labs) > 1 or re.search(r"\battention\b|\bmost (?:problems?|alerts?|issues?)\b|\bworst\b", n)) and \
            only("compare comparison versus vs difference differ better worse worst attention need first most problem alert issue lab state status condition robotics more look open have right one two these which"):
        return compare(db, a.labs, now)
    if re.search(r"\bhealth\b.*\bscore\b|\bscore\b.*\blab\b|\bhow healthy\b|\bhealth of (?:the |our )?labs?\b", n) and a.kind in ("what", "howmany", "none", "how", "yesno") and only("health healthy score lab system robotics overall current rating"):
        return health(db, now, a.lab)
    if a.kind != "how" and re.search(r"\b(?:just|recent(?:ly)?|latest|last|new)\b.*\b(?:happen\w*|activity|activities|events?|news)\b|\bwhat (?:just )?happened$|\bwhat is new\b", n) and \
            only("just recent recently latest last new happen activity event news show list lab door"):
        return latest(db, now)
    if re.search(r"\bbookings?\b|\breservations?\b|\brequests?\b", n) and re.search(r"\bpending\b|\bwait\w*\b|\bnot (?:yet )?(?:approved|confirmed)\b|\bto approve\b|\bunconfirmed\b", n) and a.kind in ("howmany", "what", "none", "yesno") and \
            only("booking reservation request pending wait approval approve confirm confirmed confirmation approved many show list lab there any open yet unconfirmed still"):
        return pending(db, now)
    if re.search(r"\bcompare\b|\bcomparison\b|\bversus\b|\bvs\b|\b(?:more|fewer|less|better|worse|busier) .*\bthan\b", n) and not a.lab and not a.labs and not [t for t in a.things if t.id != "lab_door"] and \
            (len(re.findall(r"\b(?:today|yesterday|week|month)\b", n)) > 1 or re.search(r"\b(?:week|month|day)s? (?:before|earlier)\b", n)) and not re.search(r"\btemperature\b|\bhumidity\b", n) and \
            only("compare comparison versus vs more fewer less better worse busier than before earlier lab booking book reservation visit door entry entries granted grant let refused refusal denied rejected people alert alarm warning problem "
                 "issue ticket repair fault maintenance number many report how"):
        return versus(db, n, now)
    if a.lab and re.search(r"\bready\b|\bin order\b|\bprepared\b|\bfit for\b", n) and a.kind in ("yesno", "what", "none") and only("ready order prepared fit next session class lesson booking use lab student experiment everything work"):
        return ready(db, a.lab, now)
    if re.search(r"\b(?:what|which) (?:order|sequence)\b.*\b(?:fix|repair|solve|handle|do|work|tackle)\w*\b", n) and not a.things and \
            only("order sequence technician staff team fix repair solve handle do work tackle open maintenance item problem issue report task job lab list top reason give with thing"):
        return fix_first(db, now)
    if re.search(r"\b(?:overdue|late|too long|past (?:the|their) (?:deadline|limit)|behind schedule)\b", n) and re.search(r"\b(?:problems?|issues?|tickets?|repairs?|faults?|reports?|maintenance|tasks?)\b|^how many (?:are|is) (?:overdue|late)$", n) and \
            a.kind in ("howmany", "what", "yesno", "none") and only("overdue late long past deadline limit behind schedule problem issue ticket repair fault report maintenance task open be there any many list show lab wait waiting item"):
        return overdue(db, now, a.lab)
    if re.search(r"\b(?:mov\w+|motion)\b", n) and re.search(r"\b(?:nobody|no one|no-one|noone|unattended|without (?:any(?:one|body)|a person|people|somebody))\b|\bwhile .*\bempty\b", n) and a.kind in ("yesno", "howmany", "what", "none", "when") and \
            only("movement motion move moved moving equipment thing item any there be nobody one unattended without anyone anybody person people somebody empty while when lab happen detected detect seen see record recorded camera robot robots did by itself"):
        return moved_alone(db, *period(n, now), now, a.lab)
    if re.search(r"\b(?:moved|missing|displaced|disappeared|gone)\b", n) and not a.things and a.kind in ("yesno", "what", "none", "howmany") and re.search(r"\b(?:equipment|anything|something|items?|things?|devices?)\b", n) and \
            only("moved missing displaced disappeared gone equipment anything something item thing device any be there or lab from away taken now currently report reported has have which list show"):
        return moved_or_missing(db, now, a.lab)
    if re.search(r"\b(?:fix|repair|solve|do|handle|look at|start with)\b.*\bfirst\b|\b(?:most|more) (?:urgent|important)\b|\bpriorit\w+\b|\bhighest priority\b", n) and a.kind in ("what", "none") and not a.things and \
            only("fix repair solve do handle look start first most urgent important priority priorities maintenance problem issue report task job lab open list show work which high highest top has have be"):
        return fix_first(db, now)
    if re.search(r"\b(?:anomal\w+|unusual|strange|suspicious|abnormal|irregular\w*|odd)\b", n) and a.kind in ("what", "yesno", "none") and \
            only("anomaly anomalies unusual strange suspicious abnormal irregular odd find found door lab happen happened anything something event activity entry access see detect detected show list be any there notice noticed"):
        s, e, w = period(n, now, 7)
        return unusual(db, s, w, now)
    if re.search(r"\b(?:parts?|components?|consumables?|items?|resistors?|screws?|leds?|pieces)\b", n) and re.search(r"\b(?:used?|taken?|took|consumed?|withdrawn|used up|usage|consumption|withdrawals?)\b", n) and \
            (re.search(_MOST, n) or (re.search(_PAST, n) and a.kind in ("howmany", "what"))) and only("part component consumable item resistor screw led piece use used take taken took out lab consume withdraw most many bin popular number be stock usage consumption"):
        return parts_taken(db, *period(n, now), now, bool(re.search(_MOST, n)), m[1] if (m := re.search(r"\b(resistor|screw|led)s?\b", n)) else "")
    if re.search(r"\bbackups?\b", n) and re.search(r"\b(?:last|latest|recent|newest)\b|\bwhen was\b|\bwas there\b|^(?:did|is|was) (?:the |our )?(?:database )?backup (?:work|run|ok|okay|done|made|successful|finished|fail)", n) and only("backup database last latest recent newest made done run create successful portal data finish when there work ok okay fail"):
        return backup(now)
    if a.kind == "who" and re.search(r"\bbook(?:ed|ing|ings|s)?\b|\breserv\w+\b", n) and re.search(r"\b(?:today|tomorrow|tonight|monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b", n) and \
            only("book booking reserve reservation lab who have has robotics slot any person"):
        return booked_by(db, a.lab, moment(n, now)[0], now)
    ahead = re.search(rf"\b(?:tomorrow|tonight|(?:next|this|on|coming) (?:{'|'.join(_DAYS)}|week)|{'|'.join(_DAYS)}|next (?:few |\d+ )?days|upcoming)\b", n)
    if ahead and not re.search(r"\blast\b|\bwere\b|\bwas\b|\bdid\b|\bmy\b", n) and re.search(r"\bbookings?\b|\breservations?\b|\bbooked\b", n) and a.kind in ("howmany", "what", "none", "yesno") and \
            only("booking reservation book booked many number count lab be there any have make made show list confirmed next few day upcoming coming robotics who"):
        if re.search(r"\bweek\b|\bdays\b|\bupcoming\b", n):
            return bookings_ahead(db, now, a.lab)
        return booked_by(db, a.lab, moment(n, now)[0], now)
    past = bool(re.search(_PAST, n))
    if a.kind == "who" and re.search(r"\b(?:opened|unlocked|used|went through|came through|passed)\b.*\bdoor\b", n) and only("open opened unlock unlocked use used go went come came through pass door lab robotics last latest recently entrance who person"):
        from app.services.assistant import people
        return people.came(db, *period(n, now), now, a.lab) if past else people.last_entry(db, now, a.lab)
    if a.kind == "who" and past and not ahead and re.search(r"\b(?:came|come|enter\w*|visit\w*|was|were|been|used)\b", n) and \
            only("came come enter entered visit visited lab be in inside here door there use used go went all been people person student robotics everyone through entrance"):
        from app.services.assistant import people
        return people.came(db, *period(n, now), now, a.lab)
    kind = hazard(n)
    if past and kind and a.kind in ("yesno", "howmany", "none", "what") and re.search(r"\b(?:alarms?|alerts?|warnings?|go off|went off|gone off|trigger\w*|detect\w*|was there|were there|any|been|raised)\b", n) and \
            only("smoke gas flame fire temperature humidity alarm alert warning go went gone off trigger triggered detect detected there any be raised lab sensor many did have happen high") and "how" not in n.split()[:1]:
        return alerts(db, *period(n, now), now, a.lab, kind)
    how_many = a.kind == "howmany" or re.search(r"\b(?:number|count|amount) of\b|\bany\b|\bwere there\b", n)
    if (c := re.search(r"\b(hotter|warmer|colder|cooler|more humid|less humid|drier)\b", n)) and re.search(r"\byesterday\b|\blast week\b", n) and a.kind in ("yesno", "none") and \
            only("hotter warmer colder cooler more less humid drier than be lab room it robotics inside"):
        return than_before(db, "humidity" if re.search(r"humid|drier", c[1]) else "temperature", bool(re.search(r"hotter|warmer|more humid", c[1])), bool(re.search(r"^was|^were", n)), n, now, a.lab)
    if re.search(r"\btemperature\b|\bhumidity\b|\b(?:warmer|hotter|colder|cooler|drier)\b", n) and re.search(r"\btrends?\b|\b(?:rising|falling|increasing|decreasing|dropping|climbing|stable|steady)\b|\bgoing (?:up|down)\b|\bgetting \w+\b|\bdevelop\w*\b|\bchang(?:ed|ing)\b", n) and \
            a.kind in ("what", "yesno", "none", "how") and only("temperature humidity trend rise rising fall falling increase increasing decrease decreasing drop dropping climb climbing stable steady go going up down get getting warmer hotter colder cooler drier humid "
                                                             "develop development change changed changing lab room robotics show how more inside here"):
        return trend(db, "humidity" if re.search(r"humid|drier", n) else "temperature", now, a.lab, n)
    m = re.search(r"\b(?:(?P<high>highest|maximum|max|hottest|warmest|peak|how (?:hot|warm|humid)(?= (?:did|was|has|have)\b))|(?P<low>lowest|minimum|min|coldest|coolest|how (?:cold|cool)(?= (?:did|was|has|have)\b))|"
                  r"(?P<mean>average|mean))\b", n)
    if m and (re.search(r"\b(?:temperature|humidity|humid|hottest|warmest|coldest|coolest|warm|hot|cold|cool)\b", n)) and not re.search(r"\b(?:allowed|limit|range|should|may|can|sensor)\b", n) and \
            only("high highest maximum max hottest warmest peak low lowest minimum min coldest coolest average mean temperature humidity humid lab room be measure measured reach get got it value reading warm hot cold cool how did has have"):
        s, e, w = period(n, now, 7)
        return readings(db, "humidity" if "humid" in n else "temperature", next(k for k, v in m.groupdict().items() if v), s, e, w, now, a.lab)
    if past and re.search(r"\b(?:temperature|humidity)\b", n) and not re.search(r"\btoday\b.*\bnow\b|\bnow\b", n) and a.kind in ("what", "none") and \
            (re.search(r"\bwas\b", n) or "today" not in n) and only("temperature humidity lab room be measure measured value reading history record recorded show"):
        s, e, w = period(n, now, 7)
        return readings(db, "humidity" if "humidity" in n else "temperature", "all", s, e, w, now, a.lab)
    if re.search(_MOST, n) and re.search(r"\blab\b", n) and a.kind in ("what", "where", "none") and only("lab busy busiest most use used usage book booking booked popular top favourite visit visited room which entry people person student user they enter go"):
        return labs_used(db, *period(n, now), now)
    one = [t for t in a.things if t.type in ("robot", "pc", "PC") and t.id not in ("robots", "lab_pc")]
    if len(one) == 1 and re.search(r"\bhow (?:many hours|long|much(?: time)?)\b|\bhours\b|\brunning time\b", n) and re.search(r"\b(?:used?|usage|run|ran|running|moved?|on|active|work(?:ed)?|operat\w+)\b", n) and \
            (past or re.search(r"\bhours\b", n)) and not a.now_word and only("many hour long much time running run ran use used usage move moved active work worked operate operated physical robot pc computer arm on be have did for total"):
        return hours_used(db, one[0], *period(n, now), now)
    if re.search(r"\brobots?\b", n) and re.search(_MOST + r"|\bmore\b|\bhow (?:much|long|often)\b", n) and re.search(r"\b(?:used?|usage|run|running|moved?|busiest|busy|work(?:ed)?)\b", n) and a.kind in ("what", "none", "howmany", "howlong") and \
            not [t for t in a.things if t.type not in ("robot", "robots")] and only("robot most more use used usage run running move moved busiest busy work worked which arm lab long much"):
        return equipment_used(db, "robot", *period(n, now), now)
    if re.search(_MOST, n) and re.search(r"\bpc\b", n) and a.kind in ("what", "none") and only("pc most use used usage busiest which popular lab run"):
        return equipment_used(db, "pc", *period(n, now), now)
    if re.search(r"\b(?:equipment|devices?|machines?)\b", n) and re.search(r"\b(?:used?|usage|run|ran|running|hours)\b", n) and (past or re.search(_MOST, n)) and a.kind in ("what", "none", "howmany") and not a.things and \
            only("equipment device machine use used usage most lab which show list busiest much often run ran running hour long"):
        return equipment_used(db, "all", *period(n, now), now)
    if re.search(r"\b(?:most often|often|most|frequently|repeatedly|keeps?|constantly|always|all the time|again and again)\b", n) and not [t for t in a.things if t.id not in ("lab_pc", "robots", "cameras")] and re.search(r"\b(?:offline|fail\w*|drop\w*|disconnect\w*|lose|loses|down)\b", n) and re.search(r"\b(?:device|node|camera|board|pc|equipment|which)\b", n) and \
            a.kind in ("what", "none") and only("device node camera board pc equipment which most often frequently offline fail failure drop disconnect lose connection down go went goes going unstable network repeatedly be get keep "
                                                 "constantly always all time again how many"):
        return offline_most(db, *period(n, now), now, n)
    if re.search(r"\bno[- ]?shows?\b|\b(?:did not|didn't|not) (?:come|show up|appear|used?)\b.*\bbook|\bbook\w*\b.*\b(?:not used|unused|missed|nobody came)\b", n) and only("show shows booking come came appear use used unused miss missed person many nobody up be there"):
        return no_shows(db, *period(n, now), now)
    if re.search(r"\b(?:how long|average|mean|typical)\b", n) and re.search(r"\b(?:visit|session|stay|stays|people stay)\w*\b", n) and only("long average mean typical visit session stay last lab person take be length duration one usually time") \
            and not a.now_word:
        return visit_length(db, *period(n, now), now)
    if a.kind == "howmany" and a.now_word and re.search(r"\bbookings?\b|\bbooked\b", n) and only("booking booked many lab be there current active person people right running"):
        from app.services.assistant import people
        return people.booked_now(db, now, a.lab)
    if (how_many or past) and re.search(r"\bbookings?\b|\breservations?\b|\bbooked\b", n) and a.kind in ("howmany", "what", "none", "yesno") and (past or how_many) and not re.search(r"\b(?:now|tomorrow|next|my|longest|maximum)\b", n) and \
            only("booking reservation book booked many number count lab be there any have make made show list confirmed"):
        return bookings(db, *period(n, now), now, a.lab)
    if (how_many or past) and re.search(r"\b(?:exits?|left|leave|leaving|checked out)\b", n) and re.search(r"\bexits?\b|\b(?:people|persons?|students?|visits?|sessions?)\b", n) and a.kind in ("howmany", "what", "none", "yesno") and \
            only("exit left leave leaving check checked out people person student visit session record recorded many number count be there any have for lab door with"):
        return exits(db, *period(n, now), now, a.lab)
    if (a.kind == "howmany" or re.search(r"\bnumber of\b", n)) and past and re.search(r"\b(?:people|persons?|students?|users?|visitors?|visits?|entries|entrance|times|sessions?)\b", n) and \
            re.search(r"\b(?:lab|came|come|enter\w*|visit\w*|in|used?|door|entries|inside|sessions?)\b", n) and \
            only("people person student user visitor visit entry enter came come use used lab door open opened many number be there in inside time session start started begin began grant granted accept accepted allow allowed successful let"):
        return visits(db, *period(n, now), now, a.lab, bool(re.search(r"\b(?:entries|sessions?|times)\b", n)))
    if a.kind == "yesno" and past and not a.who and re.search(r"^(?:did|has|have|was|were) (?:anyone|anybody|someone|somebody|there any(?:one|body)|a student|students|people)\b", n) and \
            re.search(r"\b(?:come|came|enter\w*|visit\w*|arrived?|been|in)\b", n) and only("anyone anybody someone somebody student people person there come came enter visit arrive been in inside lab door be"):
        return visits(db, *period(n, now), now, a.lab)
    if a.kind == "howmany" and re.search(r"\b(?:alerts?|alarms?|warnings?|incidents?)\b", n) and re.search(r"\b(?:resolved|closed|solved|cleared|handled)\b", n) and not re.search(r"\bnot\b|\bun(?:re)?solved\b", n) and \
            only("alert alarm warning incident many resolve resolved close closed solve solved clear cleared handle handled be there have already lab"):
        return alerts(db, *period(n, now), now, a.lab, None, True)
    if past and re.search(r"\b(?:alerts?|alarms?|warnings?|incidents?)\b", n) and a.kind in ("howmany", "what", "none", "yesno") and only("alert alarm warning incident many number raised raise be there any list show happen lab which come came get got new"):
        return alerts(db, *period(n, now), now, a.lab)
    if past and re.search(r"\b(?:issues?|problems?|tickets?|repairs?|faults?|reports?)\b", n) and a.kind in ("howmany", "what", "none", "yesno") and \
            only("issue problem ticket repair fault report reported open opened close closed solve solved fix fixed resolve resolved many number be there any new come came lab which happen") and \
            (how_many or re.search(r"\b(?:closed|solved|fixed|resolved|repaired|reported|opened|new)\b", n)):
        return issues(db, *period(n, now), now, bool(re.search(r"\b(?:closed|solved|fixed|resolved|repaired)\b", n)))
    chart = r"\b(?:trends?|charts?|graphs?|statistics?|stats|usage|utili[sz]ation)\b"
    if (past or re.search(chart + r"|^how busy\b", n)) and re.search(chart + r"|\b(?:report|summary|summari[sz]e|overview|what happened|activity|busy|went|did .* go|opinion)\b", n) and \
            a.kind in ("what", "none", "howgood", "how", "yesno") and only("report summary summarise summarize overview usage trend chart graph statistic stat utilisation utilization happen activity busy lab show give be use bookings booking of all short quick door how "
                                                                         "go went opinion written brief overall it"):
        if re.search(r"\bdoor\b", n):
            return None
        return summary(db, *period(n, now, 7 if "busy" in n else 30), now, a.lab, bool(re.search(chart, n)))
    return None
