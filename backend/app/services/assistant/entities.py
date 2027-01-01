"""
One register for every thing in the lab: the UR5e is the same UR5e whether somebody types "ur5", asks for "the white
robot", scans its marker or points the camera at it (A6 of the assignment, 29 Dec 2026).

What a thing is, does and where it stands: assistant_data/entities.json (texts from the owner and the project's own
documents). Whether it is online, what it measures, who has it: always read from the records, never from that file.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Asset, AssetStatus, Device, DeviceType, Lab, User
from app.services.assistant.matching import normalise

DATA = Path(__file__).resolve().parents[2] / "assistant_data"


@lru_cache(maxsize=1)
def catalogue() -> dict:
    """{id: entity} from entities.json, with the compiled names."""
    raw = json.loads((DATA / "entities.json").read_text(encoding="utf-8"))
    out = {}
    for e in raw["entities"]:
        out[e["id"]] = {**e, "date": raw.get("date"),
                        "rx": [re.compile(rf"(?<![a-z0-9]){a}(?![a-z0-9])") for a in e.get("aliases", [])]}
    return out


@dataclass
class Thing:
    """What a question, a marker or a detection is about."""
    id: str                                    # canonical id: "ur5e", "pc:08", "asset:EL-014"
    name: str                                  # "UR5e", "PC-08", "Rigol DS1054Z"
    the: str                                   # start of a sentence: "The UR5e", "PC-08"
    type: str                                  # robot | door | sensor | bin | camera | pc | network | item | ...
    info: dict = field(default_factory=dict)   # the entry of entities.json (empty for an item of the equipment list)
    number: Optional[int] = None               # PC number
    uid: Optional[str] = None                  # exact device id, when a marker named it
    asset: Optional[Asset] = None
    evidence: str = "name"                     # name | marker | appearance
    confidence: str = "high"
    start: int = 0                             # where in the (normalised) question it stands
    end: int = 0
    others: list = field(default_factory=list)     # the phone scan: what else is in the picture
    item: Optional[str] = None                 # the marker of one item of the consumables bin

    @property
    def about(self) -> set:
        return set(self.info.get("about") or ())

    @property
    def plural(self) -> bool:
        return bool(self.info.get("plural"))

    def be(self, one: str, many: str) -> str:
        return many if self.plural else one


def _thing(e: dict, **kw) -> Thing:
    return Thing(id=e["id"], name=e["name"], the=e["the"], type=e["type"], info=e, **kw)


def get(id_: str) -> Optional[Thing]:
    """One thing of the list by its id."""
    e = catalogue().get(id_)
    return _thing(e) if e else None


def pc(n: int, **kw) -> Thing:
    e = catalogue()["lab_pc"]
    return Thing(id=f"pc:{n:02d}", name=f"PC-{n:02d}", the=f"PC-{n:02d}", type="pc", number=n,
                 info={**e, "plural": False, "what": "one of the lab PCs", "place": pc_place(n)}, **kw)


def pc_place(n: int) -> Optional[str]:
    """Desks as numbered by the owner (floor plan of the portal, 27 Oct 2026)."""
    if n in (1, 4):
        return "on the lab engineer's desk, across from the door"
    if n in (2, 3):
        return "on the desk in front of the lab engineer's desk"
    if 5 <= n <= 15:
        return "on the central table"
    return "on the TA's desk, in the window-side corner" if n == 16 else None


_PC = re.compile(r"\b(?:lab )?pc[- _]?(?:number |no\.? ?)?0?(\d{1,2})\b")
_VAGUE = {"lab_pc", "cameras", "lab_door", "laptop", "robots"}     # general words: a more exact name in the question wins
_KINDS = {"robots": ("robot", "pendant"), "cameras": ("camera",), "lab_pc": ("pc",)}


_PART_OF = re.compile(r"(?:load cell|scale|platform|display|screen|lcd|sensor|lid|motor|servo|tag|cable|battery|power supply|reader|speaker|buzzer|qr code|marker)s?")
_OF = re.compile(r"\s+(?:of|in|on|at|from|inside|under) (?:the |our |a )?\s*")            # "the scale of the reusable bin" is about the reusable bin


def find(question: str) -> list[Thing]:
    """The things named in a question, in the order they are named. The longest name wins ("ur5e pendant" is not the
    robot, "door controller" is not the door)."""
    q = normalise(question)
    hits = [pc(int(m.group(1)), start=m.start(), end=m.end()) for m in _PC.finditer(q) if 1 <= int(m.group(1)) <= 40]
    for e in catalogue().values():
        for rx in e["rx"]:
            hits += [_thing(e, start=m.start(), end=m.end()) for m in rx.finditer(q)]
    hits.sort(key=lambda t: (-(t.end - t.start), t.id in _VAGUE))
    out: list[Thing] = []
    for h in hits:
        if any(h.start < o.end and o.start < h.end for o in out) or any(h.id == o.id for o in out):
            continue
        out.append(h)
    out.sort(key=lambda t: t.start)
    out = [t for i, t in enumerate(out) if not (i + 1 < len(out) and _PART_OF.fullmatch(q[t.start:t.end]) and _OF.fullmatch(q[t.end:out[i + 1].start]))]
    exact = {t.type for t in out if t.id not in _VAGUE}
    out = [t for t in out if not (t.id in _KINDS and exact & set(_KINDS[t.id]))]      # "the UR5e robot" is one thing
    return sorted(out, key=lambda t: t.start)


# --------------------------------------------------------------------------------------- records of a thing ---
def real_devices(db: Session) -> list[Device]:
    """Every device that stands for itself: no simulation, no retired double (their history stays in the records)."""
    from app.services.devices import is_retired, is_simulated, refresh_liveness
    return [d for d in refresh_liveness(db) if not is_retired(d) and not is_simulated(d)
            and not d.device_uid.upper().endswith("_SIM")]


def devices_of(db: Session, t: Thing, devs: Optional[list[Device]] = None) -> list[Device]:
    devs = real_devices(db) if devs is None else devs
    if t.uid:                                                  # a marker may also stand on a simulated or retired record
        return [d for d in devs if d.device_uid == t.uid] or list(db.scalars(select(Device).where(Device.device_uid == t.uid)))
    if t.number is not None:
        rx = re.compile(rf"\bpc[- _]?0?{t.number}\b", re.I)
        return [d for d in devs if d.device_type == DeviceType.PC and rx.search(d.name or "")]
    if t.id == "lab_pc":
        return [d for d in devs if d.device_type == DeviceType.PC and not d.is_master_pc]
    if t.id == "robots":
        return [d for d in devs if d.device_type == DeviceType.ROBOT]
    prefix = t.info.get("device")
    return [d for d in devs if d.device_uid.upper().startswith(prefix)] if prefix else []


def by_id(db: Session, question: str) -> list[Thing]:
    """A device called by its id in the portal ("is BIN_NODE_1 up?")."""
    if "_" not in question:
        return []
    out, n = [], normalise(question)
    for d in real_devices(db):
        if re.search(rf"(?i)(?<![\w-]){re.escape(d.device_uid)}(?![\w-])", question):
            t, uid = of_device(d), normalise(d.device_uid)
            t.start = max(0, n.find(uid))
            t.end = t.start + (len(uid) if uid in n else 0)
            out.append(t)
    return out[:3]


def of_device(d: Device) -> Thing:
    """The thing a device record stands for, with its everyday name ("the consumables bin", not BIN_NODE_1)."""
    uid = d.device_uid.upper()
    if d.device_type == DeviceType.PC:
        m = re.search(r"\bPC[- _]?(\d{1,2})\b", d.name or "", re.I)
        if m:
            t = pc(int(m.group(1)))
            t.uid = d.device_uid
            return t
    best = None
    for e in catalogue().values():
        p = e.get("device")
        if p and uid.startswith(p) and e["id"] not in ("lab_door", "lab_pc", "cameras", "robots") \
                and (best is None or len(p) > len(best["device"])):
            best = e
    if best:
        return _thing(best, uid=d.device_uid)
    if d.device_type == DeviceType.FACE_SERVER:
        return Thing(id="face_check", name="face check", the="The face check", type="door", uid=d.device_uid,
                     info={"about": ["face_check"], "what": "the program that compares faces for the door"})
    name = d.name or d.device_uid
    if d.device_type in (DeviceType.SENSOR_NODE, DeviceType.ROBOT, DeviceType.MASTER_CONTROLLER):      # a node that got a new id keeps its everyday name
        same = [t for t in find(name) if t.id not in _VAGUE and t.info.get("device")]
        if (d.component_state or {}).get("reusable_bin") or len(same) == 1:
            return _thing(catalogue()["reusable_bin" if (d.component_state or {}).get("reusable_bin") else same[0].id], uid=d.device_uid)
    return Thing(id=f"device:{d.device_uid}", name=name, the=name, type=d.device_type.value.lower(), uid=d.device_uid)


def of_simulation(d: Device) -> Thing:
    """A practice record. Its answers always say so; the real machine keeps its own name."""
    name = of_device(d).name
    return Thing(id=f"device:{d.device_uid}", name=f"simulated {name}", the=f"The simulated {name}", type="robot", uid=d.device_uid,
                 info={"what": "a simulation on the computer, not the real robot"})


_CLASS = {"reusable_items_dock": "reusable_bin"}      # the name used by the reference photos


def of_class(name: str, confidence: float) -> Optional[Thing]:
    """What the phone's detector recognised. A class is a kind of thing, never one exact thing: only a marker says
    which PC this is (levels 1 and 2 of the assignment)."""
    name = _CLASS.get(name, name)
    e = next((e for e in catalogue().values() if e.get("detector") == name), None)
    if e is None:
        return None
    # one of several ("a lab PC"): the list describes them all together
    return _thing({**e, **(e.get("seen") or {})}, evidence="appearance", confidence="medium" if confidence >= 0.6 else "low")


# ------------------------------------------------------------------------------------------ equipment list ---
_LOOSE = set("lab the a an our my your one that this there which what where is are has have of in with and or to do we "
             "you kind type any some new old big small table desk room rooms number name item items thing equipment tool "
             "tools machine rig module kit robot arm camera door pc".split())


def find_asset(db: Session, text: str) -> list[Asset]:
    """Items of the equipment list named in the text ("the oscilloscope", "breadboard 1"), best match first."""
    q = set(re.findall(r"[a-z0-9]+", normalise(text)))
    q |= {w[:-1] for w in q if len(w) > 4 and w.endswith("s")}
    rows = []
    for a in db.scalars(select(Asset).where(Asset.status != AssetStatus.RETIRED).order_by(Asset.asset_tag)).all():
        name = [w for w in re.findall(r"[a-z0-9]+", (a.name or "").lower())]
        kind = [w for w in re.findall(r"[a-z0-9]+", (a.category or "").lower())]
        tag = (a.asset_tag or "").lower()
        if tag and tag in (text or "").lower():
            rows.append((9.0, a))
            continue
        got = [w for w in name if w in q]
        strong = [w for w in got if w not in _LOOSE and (len(w) > 2 or w == "3d")]
        if not strong and not [w for w in kind if w in q and w not in _LOOSE and len(w) > 3]:
            continue
        numbers = [w for w in name if w.isdigit()]
        asked = [w for w in q if w.isdigit() and len(w) <= 2]
        if asked and numbers and not set(asked) & set(numbers):
            continue                                          # "breadboard 1" is not breadboard 2
        rows.append((len(strong) + 0.5 * bool(set(asked) & set(numbers)) + len(got) / (10 * max(1, len(name)))
                     + (0.4 if [w for w in kind if w in q and w not in _LOOSE] else 0), a))
    if not rows:
        return []
    top = max(s for s, _ in rows)
    return [a for s, a in sorted(rows, key=lambda x: -x[0]) if s >= top - 0.15]


def of_asset(a: Asset, evidence: str = "name") -> Thing:
    name = re.sub(r"\s*\(.*?\)\s*", " ", a.name or a.asset_tag).strip()
    return Thing(id=f"asset:{a.asset_tag}", name=name, the=name if re.search(r"\d", name) else f"The {name}", type="item",
                 asset=a, evidence=evidence, info={"about": ["reusable_bin"] if a.bin_item else []})


# ------------------------------------------------------------------------------------------------------ labs ---
_LAB_CODE = re.compile(r"\blab[ _-]?0?(\d{1,2})\b", re.I)


def find_lab(db: Session, question: str) -> tuple[Optional[Lab], list[Lab]]:
    """(lab, []) when one lab is named, (None, several) when the words fit more than one, (None, []) otherwise."""
    labs = db.scalars(select(Lab).order_by(Lab.code)).all()
    for x in labs:                                                # its code exactly as registered
        if re.search(rf"(?i)(?<![\w-]){re.escape(x.code)}(?![\w-])", question):
            return x, []
    m = _LAB_CODE.search(question)
    if m:
        hit = [x for x in labs if re.search(rf"_0*{int(m.group(1))}$", x.code)]
        return (hit[0], []) if hit else (None, [])
    q = " " + normalise(question) + " "
    if not re.search(r"\blab\b", q):
        return None, []
    rows = []
    for x in labs:
        ws = [w for w in re.findall(r"[a-z0-9]+", normalise(x.name)) if w not in ("lab", "and", "the", "design") and len(w) > 2]
        n = sum(1 for w in ws if re.search(rf"\b{re.escape(w.rstrip('s'))}s?\b", q))
        if n:
            rows.append((n, x))
    if not rows:
        return None, []
    top = max(n for n, _ in rows)
    best = [x for n, x in rows if n == top]
    return (best[0], []) if len(best) == 1 else (None, best)


# words before "lab" that name no lab: "in the whole lab", "in our research lab"
_NO_LAB_NAME = frozenset("""the a an our my your his her their this that these those whole entire same other another next any every each all both which what whose first
    second last empty free main smart iot intelligent research university uni giu new old open only real right big small nearest wrong test current active closed correct it there
    here now in at inside of into to for from about near is are was were be been booked available locked anybody anyone somebody someone nobody people person persons student students
    who how many no not still really currently and or with alone happening going using use computer science project one two physical actual
    on with via by over through phone laptop wifi wi-fi
    normal typical average usual ordinary regular general standard certain specific particular entire complete full busy quiet noisy modern real-world working operating""".split())
_ER_NAMES = frozenset("computer power laser water router paper fiber polymer transformer container amber summer winter forest".split())      # "the smallest lab" is no name, "the laser lab" is one
_NAMED_LAB = re.compile(r"\b(?:in|at|inside|into|to|of|for|from|about|near|is|are|was|does|has|book|reserve|enter|open)\s+((?:[a-z0-9&-]+\s+){1,4}?)lab\b"
                        r"(?!\s+(?:staff|pc|pcs|computers?|doors?|team|equipment|assistants?|managers?|engineers?|rules?|coats?|network|router|environment|system|portal|lights?|temperature|data|map|days?|hours?|"
                        r"slots?|visits?|sessions?|entry|entries|access|rooms?|schedule|occupancy|records?|members?|spaces?|bench|benches|items?|node|nodes|key|keys|report|reports|reservation|bookings?|test|tests|status|alerts?|cameras?|robots?|user|users|admin|guide|number|code|name)\b)")


def unknown_lab(db: Session, question: str, only=None) -> Optional[str]:
    """The name of a lab that the question asks about and that is not registered ("the networks lab"), or None."""
    lab, several = find_lab(db, question)
    if lab is not None or several:
        return None
    m = _LAB_CODE.search(question)
    if m:
        return f"number {int(m.group(1))}"
    q = re.sub(r"[^a-z0-9& -]+", " ", question.lower().replace("laboratory", "lab"))
    names = select(User.full_name)
    people = {w for n in db.scalars(names if only is None else names.where(User.id == only)).all() for w in re.findall(r"[a-z]+", n.lower())}
    for m in _NAMED_LAB.finditer(q):
        ws = m.group(1).split()
        while ws and (ws[0] in _NO_LAB_NAME or ws[0] in people or ws[0].rstrip("s") in people):
            ws.pop(0)
        if ws and not any(w in _NO_LAB_NAME or w in people or re.fullmatch(r"\w{3,}(?:est|er)", w) and w not in _ER_NAMES for w in ws):
            return " ".join(ws)
    return None


def lab_place(lab: Optional[Lab], code: bool = False) -> str:
    """'the Robotics Lab (Building S, Floor 2, Room 224)'"""
    if lab is None:
        return "the lab"
    where = (lab.location or "").strip()
    inside = ", ".join(x for x in (lab.code if code else "", where) if x)
    return f"the {lab.name}" + (f" ({inside})" if inside else "")
