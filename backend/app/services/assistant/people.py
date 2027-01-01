"""
Questions about people: where somebody is, who is inside, bookings, last entries (29 Dec 2026).

What the records can say, and nothing more: a door entry proves that somebody came in, a booking does not prove that
they came, and nothing at the door proves that they left (there is no exit reader). So "not in the lab" is never said:
without a current entry the place "cannot be confirmed". Names from the cameras are not used, they can be wrong.
Staff see other people, everybody else only their own bookings and entries.
"""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (AccessEvent, AccessResult, AccessSession, Asset, Booking, BookingStatus, EventType, Lab, Role, SessionEndReason,
                        User)
from app.services.assistant import base
from app.services.assistant.base import CANNOT, CLARIFY, Part, ago, at, cap, day, hm, join, local, plural, utc

LOAN = timedelta(hours=24)                        # then a loan is overdue
SURE = timedelta(hours=12)                        # an entry without an exit says "inside" for this long, not forever
_LIVE = (BookingStatus.CONFIRMED, BookingStatus.PENDING)
DOOR = "Door records"
BOOKINGS = "Bookings"
NO_EXIT = "The door does not record when somebody leaves."
STAFF_ONLY = "I can only show you your own bookings and entries. Where other people are is not shown to students."


def src(title: str, now: datetime) -> dict:
    return {"title": title, "kind": "live_record", "date": utc(now).isoformat(timespec="seconds")}


# ------------------------------------------------------------------------------------------------- names ---
_TITLES = {"dr", "doctor", "eng", "engineer", "prof", "professor", "mr", "mrs", "ms", "miss", "ta"}
_WORD = re.compile(r"[^\W\d_](?:[^\W\d_]|['’.-](?=[^\W\d_]))*", re.UNICODE)


@dataclass
class Who:
    label: str                                    # the name as it is written in the answer
    users: list                                   # accounts with this name (none: nobody is registered with it)

    @property
    def one(self) -> Optional[User]:
        return self.users[0] if len(self.users) == 1 else None


def _parts(name: str) -> list[str]:
    ws = [w.lower().strip(".'’") for w in _WORD.findall(name or "")]
    return [w for w in ws if w and w not in _TITLES]


def _not_a_name(w: str) -> bool:
    from app.services.agent_simple import _NOT_A_NAME
    return w in _NOT_A_NAME or w in _COMMON or w in EVERYDAY or len(w) < 2


# "Is coffee allowed in the lab?" does not ask for a person called Coffee
EVERYDAY = frozenset("""food foods coffee tea water juice cola drink drinks drinking eat eating lunch dinner breakfast snack snacks sandwich sandwiches pizza gum chewing candy sweets music radio singing dancing alcohol beer wine
cigarette cigarettes smoke smoking vape vaping shisha parking wifi printing sleep sleeping napping studying filming photography filmed photos pictures selfies phones mobile mobiles headphones earphones bag bags backpack backpacks bike bikes
bicycle bicycles scooter scooters luggage coat coats jacket jackets shoes sandals slippers shorts gloves goggles clothes children kids baby babies pet pets dog dogs cat cats animal animals parents family noise talking shouting running
playing games gaming football ball chess cards knife knives weapon weapons candle candles lighter lighters cooking birthday party parties""".split())


# words that stand next to a name in a question
_COMMON = set("""is are was were has have had did does do can could will would the a an my me i you he she they we it in at on of
to for from with by and or not now today yesterday tomorrow right currently still here there inside outside next last latest
recent recently first when where who whom whose what which why how any booking bookings booked book reserve reserved reservation
enter entered entry entries leave left leaving exit come came coming go went gone going record recorded records seen see visit
visited visiting lab labs time times day days week month morning afternoon evening tonight around already yet ever really
exactly please tell show give know knows say says said called named name person people student students staff admin
administrator engineer teacher supervisor professor doctor user account allowed good bad late early absent present attendance
arrive arrived arriving stay stayed staying work working working's current location place position whereabouts one other
another someone somebody anyone anybody everyone everybody nobody face tracker camera cameras said thinks think if or but so
then than that this these those him her his their them its about after before during until since between borrowed borrow has's
took take taken using use used have's giu sign signed log logged get got also just only maybe perhaps hi hello hey thanks thank ok
okay his hers over under up down out off am pm two three four five six several many few both same every each""".split())


def _users(db: Session, only=None) -> list[User]:
    """only: the one account whose name may be known (a student's own, Ctx.only); None: all."""
    q = select(User).where(User.is_active.is_(True))
    return list(db.scalars(q if only is None else q.where(User.id == only)).all())


# common names: never "corrected" to a word of the lab ("tarek" -> "tare"), and no English words although some of them are in that list
GIVEN = frozenset("""sara omar lena mona hana dina lina mina noor nour yara jana heba amir ziad zeyad seif eslam ismail fady john anna anton hans karl paul lisa emma christine tarek tariq khaled khalid hemaly sherif ashraf mostafa youssef yousef yousif shehab hossam waleed walid sameh samir nader nabil kareem hazem hatem hesham
hisham osama marwan tamer mazen moataz moustafa abdullah abdallah abdelrahman abdelfattah adham emad essam fathy gamal magdy medhat mourad ramadan raafat wael
mariam maryam noura salma habiba farida malak yasmin yasmine fatma zeinab amira nadia nadine nourhan rania samar sandra shaimaa sohaila yomna menna mirna
dalia doaa eman esraa ghada heba hagar hanan laila layan leila marwa merna nesma omnia radwa rahma reham sahar shahd shereen somaya
florian matthias niklas tobias sebastian moritz johannes stefanie katharina claudia sabine monika
ahmed mohamed mohammed muhammad mahmoud mustafa hassan hussein hussain yusuf ibrahim karim george peter marina sarah layla hanna
fatima maria julia laura sophie sophia fritz klaus jurgen thomas michael stefan andreas daniel david james robert william richard joseph charles henry
felix lukas jonas oscar oliver alexander matthew andrew steven kevin brian jason smith johnson davis wilson jackson harris lewis robinson scott adams
nelson mitchell roberts phillips campbell evans edwards collins stewart morris rogers murphy richardson howard peterson watson kelly sanders bennett
henderson coleman jenkins patterson hughes bryant russell schmidt schneider fischer weber meyer wagner becker hoffmann bauer richter schwarz trump obama
einstein""".split())


_ASK = [re.compile(p, re.I) for p in (
    r"\bwhere(?:'?s| is| was| are)\s+(?P<n>.+?)(?:\s+(?:right now|now|today|currently|at the moment|at))?\s*[?.!,;]*$",
    r"\bwhere(?:'?s| is| was)\s+(?P<n>[^?.!,;]+)",
    r"\b(?:is|was)\s+(?P<n>.+?)\s+(?:still |currently |already |now )*(?:here|inside|in (?:the |any |our )?(?:[\w&]+ ){0,3}(?:lab\w*|room|building|university)|"
    r"at (?:the )?lab|present|around|gone|away|absent)\b",
    r"\b(?:does|do|did|has|have|had|will|can)\s+(?P<n>.+?)\s+(?:currently |already |still |ever )*(?:have|has|had|book|booked|reserve|reserved|leave|left|"
    r"enter|entered|come|arrive|arrived|go|gone|visit|visited|got|any|sign|signed|a booking)\b",
    r"\b(?:booking|bookings|reservation|entry|entries|visit|visits|location|attendance|presence)\s+(?:of|for|by)\s+(?P<n>[^?.!,;]+)",
    r"\b(?P<n>[^\W\d_][\w'’. -]+?)(?:'s|’s|s')\s+(?:next |last |current |latest |upcoming |first )*(?:booking|bookings|reservation|entry|entries|visit|location|place|slot)\b",
    r"\bwhen (?:is|was|did|does|will)\s+(?P<n>.+?)\s+(?:last|next|be|come|coming|arrive|enter|entered|leave|book|booked|here|in the|inside|first|seen|recorded|visit)\b",
    r"\b(?:find|locate|look for|looking for|seen|status of|whereabouts of)\s+(?P<n>[^?.!,;]+)",
    r"(?<!how long )\b(?!does\b.*\btake\b)(?:is|was|were|did|does|has|have|had)\s+(?P<n>(?!\w+ing\b)[^\W\d_][\w'’.-]+(?:\s+[^\W\d_][\w'’.-]+)?)\s+(?:get |got |been |ever |already |still |also )*"
    r"(?:refused|denied|rejected|turned away|borrow|borrowed|take|taken|return|returned|bring|(?:late|overdue) with)\b",
    r"\b(?:is|was)\s+(?P<n>[^\W\d_][\w'’.-]+(?:\s+[^\W\d_][\w'’.-]+){0,2}?)\s+(?:already |still |also )*(?:registered|enrolled|signed up|a (?:registered )?(?:student|user|member))\b",
)]


def _clean(raw: str) -> list[str]:
    raw = re.sub(r"(?:'s|’s)\b", "", raw or "")
    ws = [w for w in re.findall(r"[^\s,;:?!]+", raw)]
    while ws and ws[0].lower().strip(".") in _TITLES | {"the", "our", "a"}:
        if ws[0].lower() in ("the", "our", "a"):
            return []                                 # "the X" is a thing, not a person
        ws = ws[1:]
    while ws and ws[-1].lower().strip(".") in _COMMON:
        ws = ws[:-1]
    return [w.strip(".,'’\"") for w in ws]


def find(db: Session, question: str, known_word=None, only=None) -> list[Who]:
    """The people a question names: registered ones first, else the unknown name it asks for. only: see _users.
    known_word(w): True for a word the lab's own texts use ("calibration"), so it is not taken for a name."""
    from app.services.assistant import pack
    users = _users(db, only)
    tokens = [(m.group(0), m.group(0).lower().strip(".'’")) for m in _WORD.finditer(re.sub(r"['’]s\b", "", question or ""))]
    low = [t for _, t in tokens]
    out: list[Who] = []
    taken: set = set()
    whole = [(u, _parts(u.full_name)) for u in users]
    # 1. full names (two or more parts next to each other)
    for u, ps in sorted(whole, key=lambda x: -len(x[1])):
        if len(ps) < 2:
            continue
        for i in range(len(low) - len(ps) + 1):
            if low[i:i + len(ps)] == ps and not taken & set(range(i, i + len(ps))):
                same = [x for x, p in whole if p == ps]
                out.append(Who(same[0].full_name, same))
                taken |= set(range(i, i + len(ps)))
                break
    if out:
        return out
    # 2. the name a question pattern asks for
    asked: list[str] = []
    for rx in _ASK:
        m = rx.search(question or "")
        ws = _clean(m.group("n")) if m else []
        if ws and len(ws) <= 4 and all(_WORD.fullmatch(w) for w in ws):
            if re.search(r"\b(?:dr|eng|prof|professor|mr|mrs|ms|miss)\.?\s+" + re.escape(ws[0]), question, re.I) and ws[0][:1].isupper():
                asked = ws                                    # "Professor X": certainly a person, known or not
                break
            lw = [w.lower() for w in ws]
            is_user_word = [any(w in p for _, p in whole) and not _not_a_name(w) for w in lw]
            if not any(is_user_word) and len(ws) == 1 and lw[0].endswith("ed") and ws[0] == lw[0] and lw[0] in pack.real_words():
                continue                                      # "a board is declared gone"; Ahmed and Khaled are no words of the documents
            if all(is_user_word) or not any(_not_a_name(w) or (known_word and known_word(w)) for w in lw):
                asked = ws
                break
    # 3. a single first or last name anywhere ("Omar's booking", "has omar left")
    if not asked:
        for i, (w, t) in enumerate(tokens):
            if not _not_a_name(t) and len(t) >= 3 and any(t in p for _, p in whole) and not (known_word and known_word(t)
                                                                                              and not w[:1].isupper()):
                asked = [w]
                after = tokens[i + 1] if i + 1 < len(tokens) and re.search(rf"{re.escape(w)} {re.escape(tokens[i + 1][0])}\b", question) else None
                if after and w[:1].isupper() and after[0][:1].isupper() and not _not_a_name(after[1]) and not (known_word and known_word(after[1])):
                    asked = [w, after[0]]                     # another surname: "Karim Mostafa" is not the Karim who is registered
                break
    if not asked:
        return []
    lw = [w.lower().strip(".") for w in asked if w.lower().strip(".") not in _TITLES]
    hits = [u for u, p in whole if set(lw) <= set(p)]
    label = hits[0].full_name if len(hits) == 1 else " ".join(base.cap(w) for w in asked)
    return [Who(label, hits)]


def which(w: Who) -> Part:
    names = sorted({u.full_name for u in w.users})[:5]
    same = len(names) == 1
    text = (f"{plural(len(w.users), 'account')} have the name {names[0]}. Which one do you mean?" if same
            else f"Which {w.label} do you mean: {join(names, 'or')}?")
    return Part(text, "person_current_location", domain="none", route=CLARIFY, state="unknown", confidence=base.LOW)


# ------------------------------------------------------------------------------------------------ records ---
def _lab(db: Session, lab_id: Optional[int]) -> str:
    x = db.get(Lab, lab_id) if lab_id else None
    return f"the {x.name}" if x else "the lab"


def _open(db: Session, u: User, now: datetime) -> tuple[Optional[AccessSession], Optional[AccessSession]]:
    """(current entry, old entry without an exit)"""
    s = db.scalar(select(AccessSession).where(AccessSession.user_id == u.id, AccessSession.ended_at.is_(None))
                  .order_by(AccessSession.started_at.desc()))
    if s is None:
        return None, None
    return (s, None) if now - utc(s.started_at) <= SURE else (None, s)


def _last(db: Session, u: User) -> Optional[AccessSession]:
    return db.scalar(select(AccessSession).where(AccessSession.user_id == u.id).order_by(AccessSession.started_at.desc()))


def _booking_now(db: Session, u: User, now: datetime) -> Optional[Booking]:
    return db.scalar(select(Booking).where(Booking.user_id == u.id, Booking.status.in_(_LIVE), Booking.start_time <= now,
                                           Booking.end_time > now).order_by(Booking.start_time))


def _booking_next(db: Session, u: User, now: datetime, n: int = 1) -> list[Booking]:
    return list(db.scalars(select(Booking).where(Booking.user_id == u.id, Booking.status.in_(_LIVE), Booking.start_time > now)
                           .order_by(Booking.start_time).limit(n)).all())


def _slot(b: Booking, now: datetime) -> str:
    return f"{day(b.start_time, now)}, {hm(b.start_time)} to {hm(b.end_time)}"


def _visit(db: Session, s: AccessSession, now: datetime) -> str:
    """'entered the Robotics Lab yesterday at 10:00 and left at 12:00' - says "left" only for a recorded exit"""
    text = f"entered {_lab(db, s.lab_id)} {at(s.started_at, now)}"
    if s.ended_at is None:
        return text + "; no exit is recorded"
    if s.end_reason == SessionEndReason.EXIT_RECORDED:
        return text + (f" and left at {hm(s.ended_at)}" if local(s.ended_at).date() == local(s.started_at).date()
                       else f" and left {at(s.ended_at, now)}")
    return text + (". The visit was closed when the booking ended; the real exit is not known"
                   if s.end_reason == SessionEndReason.BOOKING_ENDED else "; the exit is not known")


# ------------------------------------------------------------------------------------------- one person ---
def where(db: Session, w: Who, now: datetime, yes_no: bool = False, lab: Optional[Lab] = None) -> Part:
    """Where is X / is X in the lab: only from a current door entry, else the place cannot be confirmed."""
    if len(w.users) > 1:
        return which(w)
    intent, sources = "person_current_location", [src(DOOR, now), src(BOOKINGS, now)]
    nothing = f"I couldn't find an active booking or door-entry record for {w.label}. Their current physical location cannot be confirmed."
    u = w.one
    if u is None:
        return Part(nothing, intent, route=CANNOT, sources=sources, state="unknown", as_of=now, confidence=base.LOW,
                    limits=["Nobody with this name is registered in the portal."])
    s, old = _open(db, u, now)
    if s is not None:
        here = lab is None or s.lab_id == lab.id
        lead = "" if not yes_no else "Yes, by the door records. " if here else f"No entry to the {lab.name} is recorded. "
        return Part(f"{lead}{u.full_name} entered {_lab(db, s.lab_id)} {at(s.started_at, now)}, and no exit is recorded.", intent,
                    sources=[src(DOOR, now)], as_of=now, confidence=base.MEDIUM,
                    limits=["The door does not record when somebody leaves, so they may have left since."],
                    subject=f"user:{u.id}", followup=f"Does {u.full_name} have a booking?")
    b = _booking_now(db, u, now)
    nxt = _booking_next(db, u, now)
    details = [f"Next booking: {_lab(db, nxt[0].lab_id)}, {_slot(nxt[0], now)}."] if nxt else []
    if b is not None:
        return Part(f"{u.full_name} has a booking in {_lab(db, b.lab_id)} now (until {hm(b.end_time)}), but no door entry is recorded. "
                    "Their current physical location cannot be confirmed.", intent, route=CANNOT, sources=sources, state="unknown",
                    as_of=now, confidence=base.LOW, limits=["A booking does not prove that somebody is there."], subject=f"user:{u.id}")
    if old is not None:
        return Part(f"The current location of {u.full_name} cannot be confirmed. The last door entry is from {day(old.started_at, now)} at "
                    f"{hm(old.started_at)} ({ago(old.started_at, now)}, {_lab(db, old.lab_id)}), and no exit was recorded.", intent,
                    route=CANNOT, sources=sources, state="stale", as_of=utc(old.started_at), confidence=base.LOW, details=details,
                    subject=f"user:{u.id}")
    last = _last(db, u)
    if last is not None:
        details.insert(0, f"Last visit: {_visit(db, last, now)}.")
    return Part(nothing, intent, route=CANNOT, sources=sources, state="unknown", as_of=now, confidence=base.LOW, details=details,
                subject=f"user:{u.id}")


def left(db: Session, w: Who, now: datetime) -> Part:
    if len(w.users) > 1:
        return which(w)
    u = w.one
    s = _last(db, u) if u else None
    if s is None:
        return where(db, w, now)
    name = u.full_name
    kw = dict(intent="person_last_recorded_presence", sources=[src(DOOR, now)], as_of=now, subject=f"user:{u.id}")
    if s.ended_at is not None and s.end_reason == SessionEndReason.EXIT_RECORDED:
        return Part(f"Yes. {name} left {_lab(db, s.lab_id)} {at(s.ended_at, now)}.", **kw)
    return Part(f"I can't confirm it: no exit is recorded for {name}. The last entry was {at(s.started_at, now)} ({_lab(db, s.lab_id)}).",
                confidence=base.MEDIUM, limits=["The door has no exit reader, so leaving is not observed directly."], **kw)


def last_seen(db: Session, w: Who, now: datetime) -> Part:
    if len(w.users) > 1:
        return which(w)
    u = w.one
    s = _last(db, u) if u else None
    if s is None:
        p = where(db, w, now)
        p.intent = "person_last_recorded_presence"
        p.text = f"No door entry is recorded for {w.label}."
        p.limits = ["Nobody with this name is registered in the portal."] if u is None else []
        return p
    return Part(f"{u.full_name} {_visit(db, s, now)}. That is the last recorded visit.", "person_last_recorded_presence",
                sources=[src(DOOR, now)], as_of=utc(s.started_at), state="historical", subject=f"user:{u.id}")


def on_period(db: Session, w: Who, start: datetime, end: datetime, label: str, now: datetime, yes_no: bool = True) -> Part:
    if len(w.users) > 1:
        return which(w)
    u = w.one
    if u is None:
        return where(db, w, now)
    rows = db.scalars(select(AccessSession).where(AccessSession.user_id == u.id, AccessSession.started_at >= start,
                                                  AccessSession.started_at < end).order_by(AccessSession.started_at)).all()
    kw = dict(intent="person_last_recorded_presence", sources=[src(DOOR, now)], as_of=now, subject=f"user:{u.id}")
    if not rows:
        return Part(f"No door entry is recorded for {u.full_name} {label}.", confidence=base.MEDIUM,
                    limits=["Somebody who came in together with another person has no entry of their own."], **kw)
    return Part(f"{'Yes. ' if yes_no else ''}{u.full_name} {_visit(db, rows[-1], now)}.", state="historical",
                details=[base.cap(_visit(db, s, now)) + "." for s in rows[:-1]][:4], **kw)


def bookings(db: Session, w: Who, now: datetime, today: bool = False) -> Part:
    if len(w.users) > 1:
        return which(w)
    u, sources = w.one, [src(BOOKINGS, now)]
    kw = dict(intent="person_booking_status", sources=sources, as_of=now)
    if u is None:
        return Part(f"I couldn't find a booking for {w.label}. Nobody with this name is registered in the portal.", route=CANNOT,
                    state="unknown", confidence=base.LOW, **kw)
    kw["subject"] = f"user:{u.id}"
    b, nxt = _booking_now(db, u, now), _booking_next(db, u, now, 3)
    later = [f"Next: {_lab(db, x.lab_id)}, {_slot(x, now)}." for x in nxt[:1]]
    if b is not None:
        return Part(f"Yes, {u.full_name} has {_lab(db, b.lab_id)} booked now, from {hm(b.start_time)} to {hm(b.end_time)}.", details=later,
                    limits=["A booking does not prove that somebody is there."], **kw)
    if today:
        d0 = local(now).replace(hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc)
        rows = db.scalars(select(Booking).where(Booking.user_id == u.id, Booking.status.in_((*_LIVE, BookingStatus.COMPLETED)),
                                                Booking.start_time >= d0, Booking.start_time < d0 + timedelta(days=1))
                          .order_by(Booking.start_time)).all()
        if rows:
            return Part(f"Yes, {u.full_name} booked {_lab(db, rows[0].lab_id)} {_slot(rows[0], now)}.", **kw)
        return Part(f"No booking is recorded for {u.full_name} today.", details=later, **kw)
    if nxt:
        return Part(f"{u.full_name}'s next booking is {_lab(db, nxt[0].lab_id)}, {_slot(nxt[0], now)}.",
                    details=[f"After that: {_lab(db, x.lab_id)}, {_slot(x, now)}." for x in nxt[1:]], **kw)
    return Part(f"No current or upcoming booking is recorded for {u.full_name}.", **kw)


# ------------------------------------------------------------------------------------------- everybody ---
def inside(db: Session, now: datetime, lab: Optional[Lab] = None, cameras: Optional[str] = None) -> Part:
    """Who is inside: current entries; an old entry without an exit is named, but not counted."""
    q = select(AccessSession).where(AccessSession.ended_at.is_(None)).order_by(AccessSession.started_at.desc())
    rows = [s for s in db.scalars(q).all() if lab is None or s.lab_id == lab.id]
    cur = [(s, db.get(User, s.user_id)) for s in rows if now - utc(s.started_at) <= SURE]
    old = [(s, db.get(User, s.user_id)) for s in rows if now - utc(s.started_at) > SURE]
    cur = [(s, u) for s, u in cur if u]
    place = f"the {lab.name}" if lab else None
    limits = [NO_EXIT + " So the list can lag behind."]
    limits += [f"Not counted, because the entry is too old: {u.full_name} ({day(s.started_at, now)})." for s, u in old[:3] if u]
    kw = dict(intent="person_current_location", sources=[src(DOOR, now)], as_of=now, confidence=base.MEDIUM, limits=limits,
              details=[cameras] if cameras else [])
    if not cur:
        return Part(f"Nobody is recorded inside {place or 'a lab'} right now.", **kw)
    if len(cur) == 1:
        s, u = cur[0]
        return Part(f"{u.full_name} is recorded inside {_lab(db, s.lab_id)}, since {hm(s.started_at)}.", subject=f"user:{u.id}", **kw)
    kw["details"] = [f"{u.full_name}: {_lab(db, s.lab_id)}, since {hm(s.started_at)}" for s, u in cur[:10]] + kw["details"]
    return Part(f"{len(cur)} people are recorded inside{' ' + place if place else ''}.", **kw)


def _inside_at(db: Session, t: datetime, lab: Optional[Lab] = None) -> list[tuple[AccessSession, User]]:
    """The entries that counted at the time t. A door that was unlocked but never opened is no entry."""
    rows = db.scalars(select(AccessSession).where(AccessSession.started_at <= t, AccessSession.started_at > t - SURE).order_by(AccessSession.started_at)).all()
    out: dict = {}
    for s in rows:
        if (lab is None or s.lab_id == lab.id) and (s.ended_at is None or utc(s.ended_at) > t) and s.end_reason != SessionEndReason.DOOR_NOT_OPENED:
            u = db.get(User, s.user_id)
            if u is not None:
                out[u.id] = (s, u)
    return list(out.values())


def inside_then(db: Session, t: datetime, now: datetime, lab: Optional[Lab] = None, names: bool = True) -> Part:
    """'Who was in the lab at 3 am?': the entries that counted then. Never the people who are inside now."""
    rows = _inside_at(db, t, lab)
    then, place = at(t, now), f"the {lab.name}" if lab else "a lab"
    kw = dict(intent="person_last_recorded_presence", sources=[src(DOOR, now)], as_of=t, state="historical", confidence=base.MEDIUM, limits=[NO_EXIT + " So the records can miss who had already left."])
    if not rows:
        return Part(f"Nobody was recorded inside {place} {then}.", **{**kw, "limits": ["Somebody who came in together with another person has no entry of their own."]})
    if not names:
        return Part(f"{plural(len(rows), 'person', 'people')} {'was' if len(rows) == 1 else 'were'} recorded inside {place} {then}.", **kw)
    if len(rows) == 1:
        s, u = rows[0]
        return Part(f"{u.full_name} was recorded inside {_lab(db, s.lab_id)} {then}, after an entry at {hm(s.started_at)}.", subject=f"user:{u.id}", **kw)
    return Part(f"{len(rows)} people were recorded inside {place} {then}.", details=[f"{u.full_name}: {_lab(db, s.lab_id)}, entry at {hm(s.started_at)}" for s, u in rows[:10]], **kw)


def there_then(db: Session, w: Who, t: datetime, now: datetime, lab: Optional[Lab] = None, yes_no: bool = True) -> Part:
    """'Was Omar in the lab at 3 am?', 'Where was Omar yesterday at 11?'"""
    if len(w.users) > 1:
        return which(w)
    u = w.one
    if u is None:
        return where(db, w, now)
    s = next((s for s, x in _inside_at(db, t, lab) if x.id == u.id), None)
    then = at(t, now)
    kw = dict(intent="person_last_recorded_presence", sources=[src(DOOR, now)], as_of=t, state="historical", confidence=base.MEDIUM, subject=f"user:{u.id}")
    if s is not None:
        return Part(f"{'Yes, by the door records. ' if yes_no else ''}{u.full_name} was recorded inside {_lab(db, s.lab_id)} {then}, after an entry at {hm(s.started_at)}.",
                    limits=[NO_EXIT + " So they may already have left."], **kw)
    near = db.scalars(select(AccessSession).where(AccessSession.user_id == u.id, AccessSession.started_at > t - timedelta(hours=24),
                                                  AccessSession.started_at < t + timedelta(hours=24)).order_by(AccessSession.started_at)).all()
    near = sorted((x for x in near if x.end_reason != SessionEndReason.DOOR_NOT_OPENED and utc(x.started_at) <= now), key=lambda x: abs((utc(x.started_at) - t).total_seconds()))
    return Part(f"{u.full_name} was not recorded inside {'the ' + lab.name if lab else 'a lab'} {then}." + (f" The nearest entry was {at(near[0].started_at, now)} ({_lab(db, near[0].lab_id)})." if near else ""),
                limits=["Somebody who came in together with another person has no entry of their own."], **kw)


def not_yet(t: datetime, now: datetime) -> Part:
    return Part(f"I can't say who will be inside {at(t, now)}: that time is still ahead. A booking shows only who may come.", "person_current_location", route=CANNOT, state="unknown", as_of=now,
                confidence=base.LOW, sources=[src(DOOR, now)], followup="Who has a booking today?")


def on_camera(db: Session, w: Optional[Who], now: datetime) -> Part:
    """'Is the unknown person on camera 1 Omar?': a door entry says nothing about a face in a picture."""
    kw = dict(intent="person_current_location", route=CANNOT, state="unknown", as_of=now, confidence=base.LOW, sources=[src("Security cameras, live", now)],
              link={"label": "Open Cameras", "to": "/admin/cameras"})
    if w is not None and len(w.users) > 1:
        return Part(f"I can't confirm that it is {w.label}, and more than one person has that name. The cameras do not confirm who somebody is. Please look at the picture.", **kw)
    if w is None or w.one is None:
        return Part("I can't say who that is: the cameras do not confirm who somebody is. Please look at the picture.", **kw)
    door = where(db, w, now)
    return Part(f"I can't confirm that it is {w.one.full_name}: the cameras do not confirm who somebody is. Please look at the picture.",
                details=[f"Door records: {door.text}"] if door.route != CANNOT else [], subject=f"user:{w.one.id}", **kw)


def empty(db: Session, now: datetime) -> Part:
    """'Which lab is empty?' - labs where nobody is recorded inside (staff only)."""
    rows = db.scalars(select(Lab).where(Lab.is_active.is_(True)).order_by(Lab.code)).all()
    here = {}
    for s in db.scalars(select(AccessSession).where(AccessSession.ended_at.is_(None))).all():
        u = db.get(User, s.user_id)
        if u is not None and now - utc(s.started_at) <= SURE:
            here.setdefault(s.lab_id, []).append(u.full_name)
    kw = dict(intent="person_current_location", sources=[src("Door records", now)], as_of=now, link={"label": "Open Access monitor", "to": "/admin/access"},
              limits=["The door does not record when somebody leaves, and only a lab with the door system records entries."])
    used = [x for x in rows if x.id in here]
    if not used:
        return Part(f"Nobody is recorded inside any of the {len(rows)} active labs.", confidence=base.MEDIUM, **kw)
    return Part(f"{len(rows) - len(used)} of {len(rows)} active labs have nobody recorded inside. In use: " + "; ".join(f"the {x.name} ({join(here[x.id])})" for x in used) + ".",
                confidence=base.MEDIUM, details=[x.name for x in rows if x.id not in here][:8], **kw)


def last_entry(db: Session, now: datetime, lab: Optional[Lab] = None) -> Part:
    q = select(AccessSession).order_by(AccessSession.started_at.desc())
    s = db.scalar(q.where(AccessSession.lab_id == lab.id) if lab else q)
    kw = dict(intent="person_last_recorded_presence", sources=[src(DOOR, now)])
    if s is None:
        return Part("No door entry is recorded yet.", state="unknown", as_of=now, **kw)
    u = db.get(User, s.user_id)
    return Part(f"The last recorded entry was {u.full_name if u else 'an unknown account'}, {_lab(db, s.lab_id)}, {at(s.started_at, now)} "
                f"({ago(s.started_at, now)}).", as_of=utc(s.started_at), subject=f"user:{u.id}" if u else None, **kw)


def booked_now(db: Session, now: datetime, lab: Optional[Lab] = None) -> Part:
    q = select(Booking).where(Booking.status.in_(_LIVE), Booking.start_time <= now, Booking.end_time > now).order_by(Booking.start_time)
    rows = db.scalars(q.where(Booking.lab_id == lab.id) if lab else q).all()
    kw = dict(intent="person_booking_status", sources=[src(BOOKINGS, now)], as_of=now)
    if not rows:
        return Part(f"Nobody has a booking{' in the ' + lab.name if lab else ''} right now.", **kw)
    names = [f"{(db.get(User, b.user_id) or User(full_name='?')).full_name}: {_lab(db, b.lab_id)}, until {hm(b.end_time)}" for b in rows]
    limits = ["A booking does not prove that somebody is there."]
    if len(rows) == 1:
        return Part(f"{names[0].replace(':', ' has', 1).replace(', until', ' booked until')}.", limits=limits, **kw)
    return Part(f"{len(rows)} people have a booking right now.", details=names[:10], limits=limits, **kw)


REASON = {"UNKNOWN_CREDENTIAL": "the card is not registered", "TOKEN_UNKNOWN": "the QR code is not known", "TOKEN_REVOKED": "the QR code was replaced",
          "BOOKING_NOT_CONFIRMED": "the booking is not confirmed", "BOOKING_CANCELLED": "the booking was cancelled",
          "BOOKING_NOT_STARTED": "the booking had not started yet", "BOOKING_EXPIRED": "the booking was over",
          "WRONG_LAB": "the booking is for another lab", "USER_INACTIVE": "the account is not active",
          "NO_ACTIVE_BOOKING": "there was no active booking", "IDENTITY_MISMATCH": "the finger or face did not belong to the card or code",
          "BIOMETRIC_TIMEOUT": "the second step came too late", "BIOMETRIC_FAILED": "the finger or face was not recognised",
          "DEVICE_UNKNOWN": "the door controller is not registered", "BACKEND_UNAVAILABLE": "the portal could not be reached",
          # the door controller's own words (SmartLab_Master_Portal, goAccessDenied)
          "WRONG FINGER": "the finger did not belong to the card or code", "FACE MISMATCH": "the face did not belong to the card or code",
          "FINGER TIMEOUT": "the second step came too late", "UNKNOWN CARD": "the card is not registered",
          "UNKNOWN QR": "the QR code was not accepted", "NOT ENROLLED": "no finger or face is registered at the door for this person"}


def refused(db: Session, start: datetime, end: datetime, label: str, now: datetime, w: Optional[Who] = None) -> Part:
    """One refusal is one ACCESS_DENIED, as in the reports (agent_history.py). The door controller reports events only, and a
    wrong finger as IDENTITY_MISMATCH too; the table of attempts holds just what the portal itself decided."""
    q = select(AccessEvent).where(AccessEvent.event_type == EventType.ACCESS_DENIED, AccessEvent.created_at >= start, AccessEvent.created_at < end)
    if w is not None and w.one is not None:
        q = q.where(AccessEvent.user_id == w.one.id)
    kw = dict(intent="door_authentication", sources=[src(DOOR, now)], as_of=now, link={"label": "Open Access monitor", "to": "/admin/access"})
    if w is not None and w.one is None:                       # never the attempts of everybody under one name
        return which(w) if len(w.users) > 1 else Part(f"I can't say: nobody named {w.label} is registered in the portal.", route=CANNOT, state="unknown", confidence=base.LOW, **kw)
    rows = db.scalars(q.order_by(AccessEvent.created_at.desc())).all()
    if not rows:
        return Part((f"{w.label} was not" if w is not None and w.one is not None else "Nobody was") + f" refused at the door {label}.", **kw)
    n = Counter(REASON.get(e.reason or "", "no reason was recorded") for e in rows)
    why = [f"{k} ({'once' if c == 1 else f'{c} times'})" for k, c in n.most_common(5)]
    lead = f"{plural(len(rows), 'attempt was', 'attempts were')} refused at the door {label}"
    if len(why) == 1 and "no reason" not in why[0]:
        return Part(f"{lead}, because {why[0]}. The latest was {at(rows[0].created_at, now)}.", **kw)
    return Part(f"{lead}. The latest was {at(rows[0].created_at, now)}.", details=[base.cap(x) for x in why], **kw)


def forced(db: Session, start: datetime, end: datetime, label: str, now: datetime) -> Part:
    """'Was the door forced open?' - the door's own alarm: its contact opened although nobody had unlocked it."""
    rows = db.scalars(select(AccessEvent).where(AccessEvent.event_type == EventType.ALARM, AccessEvent.reason == "FORCED_ENTRY", AccessEvent.created_at >= start,
                                                AccessEvent.created_at < end).order_by(AccessEvent.created_at.desc())).all()
    kw = dict(intent="door_authentication", sources=[src(DOOR, now)], as_of=now, link={"label": "Open Access monitor", "to": "/admin/access"})
    if not rows:
        return Part(f"The door reported no forced opening {label}.", **kw)
    return Part(f"The door reported {plural(len(rows), 'forced opening')} {label}. The latest was {at(rows[0].created_at, now)}.",
                limits=["The door reports this when it opens without being unlocked. A test at the door counts too."], **kw)


# ------------------------------------------------------------------------------------------ the asker ---
def mine(db: Session, u: User, now: datetime, several: bool = False) -> Part:
    b, nxt = _booking_now(db, u, now), _booking_next(db, u, now, 5 if several else 2)
    kw = dict(intent="person_booking_status", sources=[src("Your bookings", now)], as_of=now)
    link = {"label": "My bookings", "to": "/bookings"}
    first = b or (nxt[0] if nxt else None)
    if first is None:
        return Part("You have no upcoming booking.", link={"label": "Book a lab", "to": "/book"}, **kw)
    text = (f"You have {_lab(db, b.lab_id)} booked now, until {hm(b.end_time)}." if b is not None
            else f"Your next booking is {_lab(db, first.lab_id)}, {_slot(first, now)}.")
    if first.status == BookingStatus.PENDING:
        text += " It is waiting for approval."
    rest = nxt if b is not None else nxt[1:]
    return Part(text, details=[f"{base.cap(_lab(db, x.lab_id))}: {_slot(x, now)}" for x in rest[:4]] if several or b is not None else [],
                link={"label": "Show my QR code", "to": f"/bookings/{first.id}/qr"} if not several else link, **kw)


def mine_on(db: Session, u: User, start: datetime, end: datetime, words: str, now: datetime) -> Part:
    """'Do I have a booking today?' - that day, and the next one when there is none."""
    rows = db.scalars(select(Booking).where(Booking.user_id == u.id, Booking.status.in_(_LIVE), Booking.start_time < end, Booking.end_time > start)
                      .order_by(Booking.start_time)).all()
    kw = dict(intent="person_booking_status", sources=[src("Your bookings", now)], as_of=now)
    if not rows:
        nxt = _booking_next(db, u, now)
        more = f" Your next booking is {_lab(db, nxt[0].lab_id)}, {_slot(nxt[0], now)}." if nxt else ""
        return Part(f"No, you have no booking {words}.{more}", link={"label": "Book a lab", "to": "/book"}, **kw)
    b = rows[0]
    text = f"Yes. You have {_lab(db, b.lab_id)} booked {words}, {hm(b.start_time)} to {hm(b.end_time)}."
    if b.status == BookingStatus.PENDING:
        text += " It is waiting for approval."
    return Part(text, details=[f"{base.cap(_lab(db, x.lab_id))}: {_slot(x, now)}" for x in rows[1:5]], link={"label": "Show my QR code", "to": f"/bookings/{b.id}/qr"}, **kw)


def may_enter(db: Session, u: User, now: datetime, lab: Optional[Lab]) -> Part:
    """'Can I go to the lab now?' - the asker's own booking and the rule of that lab."""
    b, nxt = _booking_now(db, u, now), next(iter(_booking_next(db, u, now, 1)), None)
    kw = dict(intent="booking_and_access_workflow", sources=[src("Your bookings", now)], as_of=now)
    if b is not None:
        return Part(f"Yes. You have {_lab(db, b.lab_id)} booked now, until {hm(b.end_time)}. Show your QR code or card at the door, then your finger or face.",
                    link={"label": "Show my QR code", "to": f"/bookings/{b.id}/qr"}, **kw)
    then = [f"Your next booking: {_lab(db, nxt.lab_id)}, {_slot(nxt, now)}."] if nxt is not None else []
    kw["link"] = {"label": "Book a lab", "to": "/book"}
    if lab is not None and lab.require_booking_for_rfid:
        return Part(f"Not at the moment. The {lab.name} needs a booking, and you have none now.", details=then, **kw)
    return Part("You have no booking now, so a booking QR code does not work. With a registered card or your personal door QR you can still open the door; "
                "your finger or face is always needed.", details=then, **kw)


def came(db: Session, start: datetime, end: datetime, words: str, now: datetime, lab: Optional[Lab] = None) -> Part:
    """Who entered in that time, by the door records (staff only)."""
    rows = [s for s in db.scalars(select(AccessSession).where(AccessSession.started_at >= start, AccessSession.started_at < end)
                                  .order_by(AccessSession.started_at)).all() if lab is None or s.lab_id == lab.id]
    kw = dict(intent="person_last_recorded_presence", sources=[src(DOOR, now)], as_of=now, link={"label": "Open Access monitor", "to": "/admin/access"},
              limits=["Somebody who walks in with another person is not recorded."])
    if not rows:
        return Part(f"Nobody is recorded entering {words}.", **kw)
    one_day = local(start).date() == (local(min(end, now))).date() or (end - start) <= timedelta(days=1)
    by: dict = {}
    for s in rows:
        by.setdefault(s.user_id, []).append(hm(s.started_at) if one_day else at(s.started_at, now).replace("on ", ""))
    line = lambda uid: f"{(db.get(User, uid) or User(full_name='an unknown account')).full_name}: {join(by[uid][:4])}"  # noqa: E731
    if len(by) == 1:
        name, _, t = line(next(iter(by))).partition(": ")
        return Part(f"One person entered {words}: {name} ({t}).", **kw)
    return Part(f"{len(by)} people entered {words}.", details=[line(x) for x in list(by)[:10]] + ([f"And {len(by) - 10} more."] if len(by) > 10 else []), **kw)


def my_registration(u: User, n: str, now: datetime) -> Part:
    """'Is my fingerprint registered?' - the asker's own account, and only whether it is done."""
    kw = dict(intent="security_and_permissions", sources=[src("Your account", now)], as_of=now)
    if re.search(r"\bcards?\b", n):
        ok = any(getattr(c, "is_active", True) for c in u.rfid_credentials)
        return Part("Yes, a card is registered for you." if ok else "No, no card is registered for you. The lab staff can add one.", **kw)
    face = bool(re.search(r"\bface\b", n))
    word, when = ("face", u.face_enrolled_at) if face else ("fingerprint", u.fingerprint_enrolled_at)
    if when is None:
        return Part(f"No, the records show no registered {word} for you. The lab staff can add it.", **kw)
    return Part(f"Yes, your {word} has been registered since {day(when, now)}.", limits=["The records show that it was registered, not how well the door recognises it."], **kw)


def my_loans(db: Session, u: User, now: datetime, late: bool = False) -> Part:
    """'What have I borrowed?', 'Is my loan overdue?' - the asker's own loans only."""
    rows = db.scalars(select(Asset).where(Asset.holder_id == u.id).order_by(Asset.checked_out_at)).all()
    kw = dict(intent="equipment_physical_location", sources=[src("Borrowing records", now)], as_of=now, subject="reusable_bin")
    if not rows:
        return Part("You have borrowed nothing, by the records.", **kw)
    old = [a for a in rows if a.checked_out_at is not None and now - utc(a.checked_out_at) > LOAN]
    say = [f"{a.name} (since {at(a.checked_out_at, now).replace('on ', '')})" if a.checked_out_at else a.name for a in rows]
    limits = ["An item counts as overdue after 24 hours."]
    if late:
        return Part(f"Yes. Please bring back {join([a.name for a in old])}: borrowed more than 24 hours ago." if old else f"No. You have {join(say)}.", limits=limits, **kw)
    return Part(f"You have {join(say)}." + (" Please bring it back: it is overdue." if len(old) == len(rows) == 1 else f" Overdue: {join([a.name for a in old])}." if old else ""), limits=limits, **kw)


_NO = (EventType.ACCESS_DENIED, EventType.QR_REJECTED, EventType.RFID_REJECTED)


def my_attempts(db: Session, u: User, n: str, now: datetime, span: Optional[tuple] = None) -> Part:
    """'Why was I denied?', 'Show my last door attempts' - the asker's own attempts, with the reason in plain words.
    Never anybody else's: an unknown card or code is recorded without a name, so it can't be shown to anybody here."""
    start, end, label = span or (now - timedelta(days=14), now, "in the last 14 days")
    q = select(AccessEvent).where(AccessEvent.user_id == u.id, AccessEvent.event_type.in_([EventType.ACCESS_GRANTED, *_NO]), AccessEvent.created_at >= start, AccessEvent.created_at < end)
    rows = db.scalars(q.order_by(AccessEvent.created_at.desc())).all()
    # The portal refuses a code, then the door reports the same attempt: one refusal, with the portal's reason, which is the better one.
    twice = {id(d if REASON.get(r.reason or "") else r) for r in rows if r.event_type != EventType.ACCESS_DENIED and r.event_type in _NO
             for d in rows if d.event_type == EventType.ACCESS_DENIED and timedelta(0) <= d.created_at - r.created_at <= timedelta(seconds=15)}
    rows = [e for e in rows if id(e) not in twice]
    bad = [e for e in rows if e.result == AccessResult.DENIED]
    kw = dict(intent="door_authentication", sources=[src("Your door attempts", now)], as_of=now)
    unknown = "A card or code that the door does not know is recorded without a name, so it is missing here."
    why = lambda e: REASON.get(e.reason or "", "no reason was recorded")  # noqa: E731

    def line(e):
        what = {AccessResult.GRANTED: "accepted", AccessResult.PENDING: "first step accepted"}.get(e.result) or ("refused; " if e.reason not in REASON else "refused, because ") + why(e)
        return f"{cap(at(e.created_at, now).replace('on ', ''))}: {what}"
    if re.search(r"\battempts?\b", n) and not re.search(r"\b(?:refused|denied|rejected|failed|why)\b", n):
        if not rows:
            return Part(f"No attempt at the door is recorded for you {label}.", limits=[unknown], **kw)
        return Part(f"{cap(plural(len(rows), 'attempt'))} at the door {'is' if len(rows) == 1 else 'are'} recorded for you {label}.", details=[line(e) for e in rows[:6]], limits=[unknown], **kw)
    if not bad:
        return Part(f"No refused attempt is recorded for you {label}.", limits=[unknown], state="unknown" if re.match(r"(?:and |so |but )?(?:why|what)\b", n) else "current", **kw)
    e = bad[0]
    later = next((x for x in reversed(rows) if x.result == AccessResult.GRANTED and x.created_at > e.created_at), None)
    text = f"The door refused you {at(e.created_at, now)}" + (f", because {why(e)}." if e.reason in REASON else ". No reason was recorded.")
    if later is not None:
        text += f" At {hm(later.created_at)} you were accepted." if local(later.created_at).date() == local(e.created_at).date() else f" You were accepted {at(later.created_at, now)}."
    tip = HELPS.get(e.reason or "")
    return Part(text, details=([tip] if tip else []) + ([f"Earlier: {line(x)}" for x in bad[1:4]]), link={"label": "My bookings", "to": "/bookings"}, **kw)


HELPS = {"BOOKING_NOT_STARTED": "Come again when your booking has started.", "BOOKING_EXPIRED": "Book a new time to enter again.",
         "BOOKING_CANCELLED": "Book a new time to enter again.", "NO_ACTIVE_BOOKING": "Book the lab for the time when you want to enter.",
         "WRONG_LAB": "Check on My bookings which lab you booked.", "BOOKING_NOT_CONFIRMED": "Wait until the lab staff approve the booking.",
         "TOKEN_REVOKED": "Open the booking again and show the new QR code.", "BIOMETRIC_FAILED": "Clean the finger and try again slowly. If it happens again, ask the lab staff.",
         "IDENTITY_MISMATCH": "Use your own card or code together with your own finger or face.", "BIOMETRIC_TIMEOUT": "Show your finger or face right after the card or code.",
         "USER_INACTIVE": "Ask the lab staff to activate your account."}
HELPS |= {"WRONG FINGER": HELPS["IDENTITY_MISMATCH"], "FACE MISMATCH": HELPS["IDENTITY_MISMATCH"], "FINGER TIMEOUT": HELPS["BIOMETRIC_TIMEOUT"],
          "UNKNOWN QR": "Open the booking again and show the new QR code.", "UNKNOWN CARD": "Ask the lab staff to register the card.",
          "NOT ENROLLED": "Ask the lab staff to register your finger or face."}


def my_visit(db: Session, u: User, now: datetime) -> Part:
    s = _last(db, u)
    kw = dict(intent="person_last_recorded_presence", sources=[src("Your door entries", now)], as_of=now)
    if s is None:
        return Part("No door entry is recorded for you.", **kw)
    return Part("You " + _visit(db, s, now) + ".", **kw)


def count_inside(db: Session, now: datetime, lab: Optional[Lab] = None) -> int:
    return sum(1 for s in db.scalars(select(AccessSession).where(AccessSession.ended_at.is_(None))).all()
               if (lab is None or s.lab_id == lab.id) and now - utc(s.started_at) <= SURE)


def next_steps(db: Session, u: User, now: datetime) -> Part:
    """'What are my next steps?' - of the person who asks: the booking, then the door."""
    b, nxt = _booking_now(db, u, now), next(iter(_booking_next(db, u, now, 1)), None)
    kw = dict(intent="booking_and_access_workflow", sources=[src("Your bookings", now)], as_of=now)
    door = "At the door, show your QR code or card, then your finger or face."
    if b is not None:
        return Part(f"You have {_lab(db, b.lab_id)} booked now, until {hm(b.end_time)}. {door}", link={"label": "Show my QR code", "to": f"/bookings/{b.id}/qr"}, **kw)
    if nxt is None:
        return Part("Book a lab first: choose the lab and a time under Book a lab. You have no upcoming booking.", link={"label": "Book a lab", "to": "/book"}, **kw)
    wait = nxt.status == BookingStatus.PENDING
    return Part(f"Your next booking is {_lab(db, nxt.lab_id)}, {_slot(nxt, now)}. " + ("It is still waiting for approval, so there is nothing to do until then." if wait else door),
                link={"label": "My bookings", "to": "/bookings"} if wait else {"label": "Show my QR code", "to": f"/bookings/{nxt.id}/qr"}, **kw)


def inside_count(db: Session, now: datetime, lab: Optional[Lab] = None) -> Part:
    """For students: how many people the door records say are inside, as on the page of the lab. Never who."""
    n, place = count_inside(db, now, lab), f"the {lab.name}" if lab else "the labs"
    text = f"Nobody is recorded inside {place} right now." if not n else f"{plural(n, 'person is', 'people are')} recorded inside {place} right now."
    return Part(text, "person_current_location", sources=[src(DOOR, now)], as_of=now, confidence=base.MEDIUM, limits=[NO_EXIT, "Names are shown to staff only."])


def not_allowed() -> Part:
    return Part(STAFF_ONLY, "security_and_permissions", domain="none", route=CANNOT, state="unknown", confidence=base.HIGH)


def is_staff(u: User) -> bool:
    return u.role in (Role.ADMIN, Role.LAB_STAFF)
