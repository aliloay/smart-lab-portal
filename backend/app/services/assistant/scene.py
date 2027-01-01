"""
What the phone is pointed at, as the assistant's subject (29 Dec 2026).

Three levels, never mixed: a marker names the exact thing; the detector only names a kind of thing ("looks like the
consumables bin"); live values always come from the records. A person in the picture stays a person: no name is guessed.
The text of a marker is data. Only the portal's own marker format is read, everything else is an unknown marker.
"""
from __future__ import annotations

import re
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Asset, Device, InventoryBin
from app.services.assistant import base, entities
from app.services.assistant.entities import Thing
from app.services.devices import is_simulated

_MARK = re.compile(r"^SLAB:([DBA]):([A-Za-z0-9_-]{2,60})$")
NOT_KNOWN = "This is not a known Smart Lab marker, so I can't say what it is."


class Unknown(Exception):
    """The marker or the thing in the picture is not registered."""


def of_code(db: Session, code: str) -> Thing:
    m = _MARK.match((code or "").strip())
    if not m:
        raise Unknown(NOT_KNOWN)
    kind, uid = m.groups()
    if kind == "D":
        d = db.scalar(select(Device).where(Device.device_uid == uid))
        if d is None:
            raise Unknown(NOT_KNOWN)
        t = entities.of_simulation(d) if is_simulated(d) else entities.of_device(d)
    elif kind == "B":
        b = db.scalar(select(InventoryBin).where(InventoryBin.code == uid))
        if b is None:
            raise Unknown(NOT_KNOWN)
        t = entities._thing(entities.catalogue()["consumables_bin"])
        t.item = b.item_name
    else:
        a = db.scalar(select(Asset).where(Asset.asset_tag == uid))
        if a is None:
            raise Unknown(NOT_KNOWN)
        t = entities.of_asset(a, "marker")
    t.evidence, t.confidence = "marker", "high"
    return t


def person(known: Optional[str] = None) -> Thing:
    return Thing(id="person", name="person", the="The person", type="person", evidence="appearance", confidence="medium",
                 info={"what": "a person", "name": known})


NAMELESS = "An unidentified person. I don't guess names from a picture."
_ALL = re.compile(r"(?i)^\s*(?:what (?:am i looking at|do you see|can you see|is (?:in the (?:picture|view|image|frame)|here|visible|shown))|who or what is (?:this|that))\b")
_WHO = re.compile(r"(?i)\bwho\b|\b(?:is|was) (?:it|this|that|he|she)\b|\bname\b|\bidentify\b|\brecogni[sz]e\b|\bperson\b")
_WHICH = re.compile(r"(?i)^\s*(?:and |so |ok |but )*(?:exactly )?(?:(?:which|what) (?:one|number|exact one|of them|of the (?:two|three|pcs|bins|devices))\b.*|(?:which|what) (?:pc|computer|robot|bin|box|node|device|switch|door|unit)"
                    r"(?: number)? (?:is|are) (?:it|this|that|here)|what(?:'s| is) (?:its|the) (?:number|name|id)|is (?:it|this|that) (?:the )?(?:same|other) one)(?: exactly| of them)?\s*[?.!]*$")
MORE = re.compile(r"(?i)^\s*(?:please |and |ok |so )*(?:tell me more|(?:some |any )?more(?: details?| info(?:rmation)?)?|details?|go on|what else)(?: please| about (?:it|this|that))?\s*[?.!]*$")
_THIS = re.compile(r"(?i)\b(?:this|that|it|here|these)\b|\bwhat am i looking at\b")


def about_picture(ctx, q: str):
    """Questions about the picture itself: what is in it, who is it. None = a question about the thing (engine)."""
    from app.services.assistant.base import CANNOT, LOW, MEDIUM, SCENE, Part, join
    t = ctx.target
    src = [{"title": "Phone scan", "kind": "live_record", "date": ctx.now.isoformat(timespec="seconds")}]
    if t is None:
        if _ALL.match(q) or MORE.match(q) or re.match(r"(?i)^\s*(?:what|who|where) is (?:this|that|it)\b", q):
            return Part("There is nothing in the picture that I know. Point the camera at a device or at its marker, and go a little closer.", "equipment_physical_location",
                        domain="none", route=CANNOT, state="unknown", confidence=LOW, tag="scan:nothing")
        return None
    someone = t if t.type == "person" else next((x for x in t.others if x.type == "person"), None)
    if someone is not None and someone is not t and re.search(r"(?i)\bwho\b|\bperson\b|\b(?:he|she|him|her)\b", q) and not _ALL.match(q):
        t = someone
        t.others = [x for x in [ctx.target, *ctx.target.others] if x.type != "person"]
    if t.type == "person" and (_WHO.search(q) or _THIS.search(q)):
        more = [f"Also in the picture: {join([x.the.replace('The ', 'the ') for x in t.others])}."] if t.others else []
        lead = "I can't confirm that. " if re.search(r"(?i)^\s*(?:is|are)\b|\?.*\bis (?:it|he|she|this|that)\b|[.] *is (?:it|he|she|this|that)\b", q) else ""
        return Part(lead + NAMELESS, "camera_and_identity_limitations", route=CANNOT, sources=src, state="unknown", confidence=LOW, details=more,
                    limits=["Clothes and looks do not prove who somebody is."] if lead else [], as_of=ctx.now, tag="scan:person")
    if _WHICH.match(q) and t.type != "person":
        if t.evidence == "marker":
            return Part(f"This is {t.the.replace('The ', 'the ')}. Its marker says so.", "equipment_physical_location", sources=src, route=SCENE, as_of=ctx.now, tag="scan:which")
        name = t.the[:1].lower() + t.the[1:]
        return Part(f"I can only see that it looks like {name}, not which one it is. Scan the marker on it.", "equipment_physical_location", sources=src, route=CANNOT,
                    state="unknown", confidence=LOW, as_of=ctx.now, tag="scan:which")
    if t.others and _ALL.match(q):
        rows = [t, *t.others]
        return Part("This looks like " + join([x.the.replace("The ", "the ") for x in rows]) + ".", "equipment_physical_location", sources=src, route=SCENE,
                    details=[f"{x.the}: {x.info['what']}." for x in rows if x.info.get("what") and x.type != "person"][:4], as_of=ctx.now, confidence=MEDIUM,
                    limits=["Recognised by the look only. Scan a marker to be sure which one it is."] if t.evidence == "appearance" else [], tag="scan:all")
    return None


# ------------------------------------------------------------------------------------------ a matched face ---
_ROLE = {"STUDENT": "a student", "LAB_STAFF": "a member of the lab staff", "ADMIN": "an administrator"}
_THEM = re.compile(r"(?i)\b(?:he|she|they|him|(?:this|that) (?:person|student|man|woman|guy|user))\b")
_THEIRS = re.compile(r"(?i)\b(?:his|their|her)\b(?= \w)")


def about_person(q: str, p: dict) -> str:
    """"Does he have a booking?" about the person whose face the server matched: the question with the name in it."""
    return _THEM.sub(p["name"], _THEIRS.sub(p["name"] + "'s", q))


def matched(p: dict, q: str, now):
    """"Who is this?" when the face server made a clear match a moment ago: only people who agreed to it and are
    enrolled. A match is still no proof, and the answer says so. None = a question about something else."""
    from app.services.assistant.base import MEDIUM, Part
    if not (_ALL.match(q) or MORE.match(q) or _WHO.search(q) and not re.search(r"(?i)\b(?:book\w*|inside|enter\w*|lab|door)\b", q)):
        return None
    who = _ROLE.get(p["role"], "a registered person") + (f" ({p['department']})" if p.get("department") else "")
    return Part(f"This looks like {p['name']}, {who}.", "camera_and_identity_limitations", as_of=now, confidence=MEDIUM, tag="scan:face",
                details=["A door entry of today is still open for them." if p["inside_by_door"] else "No door entry is open for them right now."]
                + ([f"The cameras show them as {p['auth_subject']}."] if p.get("auth_subject") else []),
                sources=[{"title": "Face check", "kind": "live_record", "date": p.get("verified_at")}], limits=["The face matched. That is a hint, not a proof."])


def of_seen(seen: list) -> tuple[Optional[Thing], list[Thing]]:
    """(main thing, the others) of what the detector shows; the surest known thing first, people last: somebody who
    walks through the picture must not turn a question about a machine into one about a person."""
    things, people = [], []
    for s in sorted(seen or [], key=lambda x: -float(x.get("confidence") or 0)):
        name = str(s.get("class") or "")[:40]
        if name == "person":
            people.append(person())
            continue
        t = entities.of_class(name, float(s.get("confidence") or 0))
        if t is not None and t.id not in {x.id for x in things}:
            things.append(t)
    out = things + people[:1]
    return (out[0] if out else None), out[1:]


# ------------------------------------------------------------------------------------- the card on the picture ---
def guide(t: Thing, place: Optional[str] = None) -> dict:
    """What a thing is, does and how to use it, from the device guide: nothing in it is a live value."""
    i = t.info
    return {"class": i.get("detector"), "name": base.cap(t.name), "what": base.cap(i.get("what") or ""), "does": i.get("does"),
            "use": i.get("use"), "safety": i.get("safety"), "place": place}


def guides() -> list[dict]:
    """One guide for every kind of thing the phone's detector knows. No place and no state: a kind has neither."""
    return [guide(entities._thing(e)) for e in entities.catalogue().values() if e.get("detector")]


def guide_of(db: Session, code: str, now) -> Optional[dict]:
    """The guide of the exact thing behind a marker, with its place. None: only its record is known."""
    from app.services.assistant import live
    try:
        t = of_code(db, code)
    except Unknown:
        return None
    return guide(t, live.where(db, t, now, True).text) if t.info.get("what") else None


def target(db: Session, given: dict, _user=None) -> Optional[Thing]:
    if given.get("code"):
        return of_code(db, given["code"])
    if given.get("seen"):
        t, others = of_seen(given["seen"])
        if t is None:
            raise Unknown("I can't tell what this is. Scan the marker on it, if it has one.")
        t.others = others
        return t
    return None
