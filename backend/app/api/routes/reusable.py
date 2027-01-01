"""
Reusable smart bin (Robotics Lab, System 4): NFC-tagged items.

PN532 answers "which item was scanned"; this module answers "is it allowed".
An NFC UID is an IDENTIFIER of an item, not authentication of a person.

RETURN (scan-driven)
  bin node: POST /reusable/scan {uid}
  -> item CHECKED_OUT: reply OPEN_FOR_RETURN; the node opens the lid,
     waits for it to close, then POST /reusable/complete; the item becomes
     AVAILABLE (transaction source BIN).

CHECKOUT BY WEIGHT (portal-driven, the bin holds one kind of item)
  person picks the item in the portal -> OPEN_LID -> the node weighs before,
  opens, waits for the weight to settle, closes, weighs after, then
  POST /reusable/checkout-complete. A drop of about one item = CHECKED_OUT
  to that person; no drop = nothing was taken (the request fails). The
  person is notified either way, staff are told who took what.

UNEXPLAINED WEIGHT CHANGES
  The node reports a settled weight change while no request is running:
  POST /reusable/weight-change. Staff get an alert with the likely number
  of items (change / the items' learnt mass).

CHECKOUT (portal-driven, selected item + tag confirmation - older nodes)
  person, inside the lab: POST /reusable/checkout {asset_id}
  -> a device command OPEN_LID for the lab's bin node (fetched while idle)
  -> the person takes the item and scans its tag at the bin
  -> /reusable/scan: the tag matches the selected item -> CHECKED_OUT to
     that person; any other tag -> WRONG_ITEM, nothing changes.
This never guesses which item left the bin: only the selected item, and
only when its own tag is scanned.

WEIGHT (third proof, the load cell under the bin)
  The node weighs before the lid opens and after it closes. A return must
  add about the item's mass, a checkout remove about one item's mass; a
  mismatch (nothing went in, two items left) is an alert for staff, never
  a block - the tag and the portal decide, the scale double-checks. The
  item's mass is learnt from its first return or set by staff.

Unknown tags are remembered (last one per node) so staff can assign them
to an item on the Inventory page.
"""
from __future__ import annotations

import logging
import threading
import time
import uuid
from collections import deque
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import device_scope, get_current_user, require_device, require_staff
from app.db.session import get_db
from app.models import (AccessSession, Alert, AlertSeverity, Asset, AssetStatus, Booking, BookingStatus,
                        AssetTransaction, AuditLog, Device, DeviceCommand, DeviceType,
                        EventType, Role, User)
from app.services import commands as cmds
from app.services.access import get_device
from app.services.devices import is_fresh
from app.services.events import log_event
from app.services.notifications import notify, staff_ids

router = APIRouter(prefix="/reusable", tags=["reusable inventory"])

OPEN_LID = "OPEN_LID"
# Last unknown tag per bin node, for assigning it on the Inventory page.
_last_unknown: dict[str, dict] = {}


MIN_ITEM_G = 2.0                     # less than this = nothing went in / came out
TOLERANCE_G = 3.0                    # scale noise + tag/sticker variation...
TOLERANCE_FRACTION = 0.15            # ...or this share of the item's mass, if larger
NAME_TOLERANCE_G = 1.5               # naming items nobody scanned: two or three items were 0.4-0.9 g off (bench 2026-12-29)
ZERO_ERROR_G = 8.0                   # the scale's zero may wander this far (4.8-7.9 g overnight, bench 2026-12-30)


def weight_check(expected_g: Optional[float], observed_g: Optional[float]) -> str:
    """observed_g: mass that went in (return) or came out (checkout), grams."""
    if observed_g is None:
        return "NO_SCALE"
    if expected_g is None:
        return "LEARNED" if observed_g >= MIN_ITEM_G else "MISMATCH"
    tolerance = max(TOLERANCE_G, TOLERANCE_FRACTION * expected_g)
    return "MATCH" if abs(observed_g - expected_g) <= tolerance else "MISMATCH"


def _weight(db: Session, a: Asset, device: Device, tx: AssetTransaction,
            observed_g: Optional[float], what: str, learn: bool = True) -> str:
    """Record the load cell's verdict on a transaction; alert staff on a mismatch."""
    verdict = weight_check(a.unit_mass_g, observed_g)
    tx.mass_delta_g = None if observed_g is None else \
        round(observed_g if what == "RETURN" else -observed_g, 1)
    tx.weight_check = verdict
    if verdict == "LEARNED":
        a.unit_mass_g = round(observed_g, 1)
    elif learn and verdict == "MATCH" and observed_g is not None and a.unit_mass_g is not None:
        # 2026-11-29 (owner): keep learning - each matching weighing pulls the stored mass 30 % towards what the
        # scale saw, so a rough first value (e.g. 32.7 g for a 36 g breadboard) corrects itself in a few uses.
        a.unit_mass_g = round(0.7 * a.unit_mass_g + 0.3 * observed_g, 1)
    elif verdict == "MISMATCH":
        exp = f"{a.unit_mass_g:.0f} g" if a.unit_mass_g else "the item's mass"
        detail = (f"{a.asset_tag} ({a.name}): {'return' if what == 'RETURN' else 'checkout'} - the bin "
                  f"{'gained' if what == 'RETURN' else 'lost'} {observed_g:.1f} g, expected about {exp}. "
                  + ("The item may not be in the bin." if what == "RETURN"
                     else "More (or other) items may have been taken."))
        title = f"Smart bin weight does not match: {a.asset_tag}"
        db.add(Alert(lab_id=a.lab_id, device_id=device.id, severity=AlertSeverity.WARNING,
                     title=title[:128], detail=detail))
        notify(db, staff_ids(db), "SECURITY_EVENT", title[:160], body=detail,
               link="/admin/equipment?tab=reusables", severity="warning")
    return verdict


def norm_uid(uid: str) -> str:
    """'04:A2:..' / '04a2..' -> '04A2..' (hex, no separators)."""
    return "".join(c for c in uid.upper() if c in "0123456789ABCDEF")


def _staff(u: User) -> bool:
    return u.role in (Role.ADMIN, Role.LAB_STAFF)


def bin_node(db: Session, lab_id: int) -> Optional[Device]:
    """The lab's reusable-bin node: it says so in its heartbeat."""
    for d in db.scalars(select(Device).where(Device.lab_id == lab_id,
                                             Device.device_type == DeviceType.SENSOR_NODE)).all():
        if (d.component_state or {}).get("reusable_bin") is True:
            return d
    return None


def _inside(db: Session, user_id: int, lab_id: int) -> Optional[AccessSession]:
    return db.scalar(select(AccessSession).where(
        AccessSession.user_id == user_id, AccessSession.lab_id == lab_id,
        AccessSession.ended_at.is_(None)))


def may_take(db: Session, user: User, lab_id: int) -> tuple[bool, Optional[int]]:
    """(allowed, booking_id): staff always; a person inside the lab; or a person
    in their confirmed booking's window whom the door already let in."""
    session = _inside(db, user.id, lab_id)
    if session is not None:
        return True, session.booking_id
    now = datetime.now(timezone.utc)
    b = db.scalar(select(Booking).where(
        Booking.user_id == user.id, Booking.lab_id == lab_id,
        Booking.status == BookingStatus.CONFIRMED, Booking.start_time <= now,
        Booking.end_time > now, Booking.first_entry_at.is_not(None)))
    if b is not None:
        return True, b.id
    return _staff(user), None


def kind_name(name: str) -> str:
    """'Breadboard 2' -> 'Breadboard': identical items differ only by their number.
    A take-out is 'a breadboard'; which one is known when its tag is scanned back."""
    import re
    return re.sub(r"\s*#?\d+$", "", name).strip() or name


def _never_in_bin(db: Session, a: Asset) -> bool:
    """A new item that has never gone into the bin (owner 2026-11-29): its first tag scan opens the lid to ADD it."""
    if a.status != AssetStatus.AVAILABLE or not a.bin_item or a.unit_mass_g is not None:
        return False
    if db.scalar(select(AssetTransaction.id).where(AssetTransaction.asset_id == a.id,
                                                   AssetTransaction.source == "BIN").limit(1)) is not None:
        return False
    return db.scalar(select(AuditLog.id).where(AuditLog.action == "BIN_ITEM_PLACED", AuditLog.entity_type == "asset",
                                               AuditLog.entity_id == str(a.id)).limit(1)) is None


def _hhmm(dt: datetime) -> str:
    """Lab-local clock time for alert texts (the container runs in UTC)."""
    from zoneinfo import ZoneInfo
    from app.core.config import settings
    return dt.astimezone(ZoneInfo(settings.LOCAL_TIMEZONE)).strftime("%H:%M")


def best_subset(items: list, grams: float, max_k: int = 4) -> list:
    """Fewest items whose learned masses add up to `grams` (within the scale's tolerance); [] if none fits."""
    from itertools import combinations
    known = [a for a in items if a.unit_mass_g is not None]
    tol = max(TOLERANCE_G, TOLERANCE_FRACTION * grams)       # Audit AUD-14: the same 15 % as weight_check
    best, best_err = [], None
    for k in range(1, min(len(known), max_k) + 1):
        for combo in combinations(known, k):
            err = abs(sum(a.unit_mass_g for a in combo) - grams)
            # the closest fit wins; a set with more items must be clearly (>1 g) closer to beat a smaller one
            if err <= tol and (best_err is None or err < best_err - (1.0 if k > len(best) else 0.0)):
                best, best_err = list(combo), err
    return best


def closer_fit(chosen: list, pool: list, grams: float) -> list:
    """Items of ANOTHER kind that explain `grams` clearly better than `chosen` does; [] if there are none.

    Bench 29 Dec 2026, 20:27: the battery (30.4 g) was asked for and 33.2 g came out, a breadboard (33.6 g). The 15 % of
    weight_check covers both. Up to one item more than asked is tried (30 Dec 2026: two of 33.6 g passed for one of 60 g).
    Items of one kind cannot be told apart: when others of the asked kind explain the grams, nothing is wrong."""
    from itertools import combinations
    if not chosen or any(a.unit_mass_g is None for a in chosen):
        return []
    asked = sorted(kind_name(a.name) for a in chosen)
    known = [a for a in pool if a.unit_mass_g is not None]
    same = [c for c in combinations(known, len(chosen)) if sorted(kind_name(a.name) for a in c) == asked]
    err = min(abs(sum(a.unit_mass_g for a in c) - grams) for c in [tuple(chosen), *same])
    if err <= NAME_TOLERANCE_G:
        return []
    best, best_err = [], min(NAME_TOLERANCE_G, err - 1.0)
    for k in range(1, len(chosen) + 2):                             # fewer items win when both fit equally well
        for combo in combinations(known, k):
            e = abs(sum(a.unit_mass_g for a in combo) - grams)
            if e <= best_err and (not best or e < best_err) and sorted(kind_name(a.name) for a in combo) != asked:
                best, best_err = list(combo), e
    return best


def change_g(g: float) -> str:
    """'+33.4 g' / '-134.9 g': what the scale saw, for the display and every message (owner 30 Dec 2026)."""
    return f"{0.0 if abs(g) < 0.05 else g:+.1f} g"


# The last change of each bin's weight, shown on the Reusables page. Memory only: the history is in the transactions.
_last_change: dict[str, dict] = {}


def _changed(device: Device, g: Optional[float], text: str) -> None:
    _last_change[device.device_uid] = {"grams": None if g is None else round(g, 1), "text": text, "at": datetime.now(timezone.utc)}


def _names(items: list) -> str:
    return ", ".join(x.name for x in items)


def names_by_weight(items: list, grams: float, max_k: int = 4) -> str:
    """'ESP32 1, ESP32 2': the items that weigh `grams`, for a message."""
    return _names(items_by_weight(items, grams, max_k))


def items_by_weight(items: list, grams: float, max_k: int = 4) -> list:
    """The items that weigh `grams`; [] when nothing fits or more than one kind of item does. A hint for people only:
    nothing is ever booked from it."""
    from itertools import combinations
    known = [a for a in items if a.unit_mass_g is not None]
    for k in range(1, min(len(known), max_k) + 1):
        fit = sorted((abs(sum(a.unit_mass_g for a in c) - grams), i, c) for i, c in enumerate(combinations(known, k)))
        fit = [c for err, _, c in fit if err <= NAME_TOLERANCE_G]
        if fit:
            same = len({tuple(sorted(kind_name(a.name) for a in c)) for c in fit}) == 1
            return list(fit[0]) if same else []
    return []


def options_by_weight(items: list, grams: float, max_k: int = 4) -> list:
    """Every kind of set (fewest items first) that weighs `grams`, best fit first: for "2 items: A and B, or C and D"."""
    from itertools import combinations
    known = [a for a in items if a.unit_mass_g is not None]
    for k in range(1, min(len(known), max_k) + 1):
        best: dict = {}
        for c in combinations(known, k):
            err, key = abs(sum(a.unit_mass_g for a in c) - grams), tuple(sorted(kind_name(a.name) for a in c))
            if err <= NAME_TOLERANCE_G and (key not in best or err < best[key][0]):
                best[key] = (err, list(c))
        if best:
            return [c for _, c in sorted(best.values(), key=lambda x: x[0])]
    return []


def _all_back(db: Session, device: Device, grams_now: Optional[float]) -> bool:
    """The bin weighs what the list says is inside: nothing is out by hand any more."""
    known = [a for a in _listed(db, device.lab_id, AssetStatus.AVAILABLE) if a.unit_mass_g is not None]
    return grams_now is not None and bool(known) and abs(sum(a.unit_mass_g for a in known) - grams_now) <= TOLERANCE_G


def _short(items: list) -> str:
    """'ESP32+Breadboard' / '2 x Breadboard' / '3 ITEMS': fits the display's 16 characters."""
    if len(items) == 1:
        return items[0].name[:16]
    kinds = [kind_name(a.name) for a in items]
    text = f"{len(items)} x {kinds[0]}" if len(set(kinds)) == 1 else "+".join(kinds)
    return text if len(text) <= 16 else f"{len(items)} ITEMS"


# Items that left the bin without a request, as the weight named them (owner 30 Dec 2026), so that "ESP32 taken" can be
# followed by "ESP32 put back". Memory only; after a restart the weight itself tells what is missing.
_by_hand: dict[str, dict] = {}          # device_uid -> {"items": [asset ids], "maybe": [asset ids], "alerts": [alert ids]}
_unweighed: dict[str, tuple] = {}       # device_uid -> (monotonic, user_id, [asset ids]): a take the scale could not check yet
UNWEIGHED_S = 120


def _forget_by_hand(device: Device, ids) -> None:
    h = _by_hand.get(device.device_uid)
    if h:
        for k in ("items", "maybe"):
            h[k] = [i for i in h[k] if i not in set(ids)]


# What is really in the bin, item by item: kept up to date by every scan and every change of the weight (owner 30 Dec 2026:
# "due to the weight difference there has to be a fit"). Bench 30 Dec, 19:44: a breadboard went in and came out again, and the
# portal said that -33.4 g fits nothing, because it guessed anew each time which items were out. Memory only: after a restart
# the weight and the list tell it again. Nothing is booked from it.
_held: dict[str, set] = {}              # device_uid -> asset ids
HELD_OFF_G = 6.0                        # further off than this (more than two items exchanged): work it out again


def _bin_things(db: Session, lab_id: int) -> list:
    return [a for a in db.scalars(select(Asset).where(Asset.lab_id == lab_id, Asset.bin_item.is_(True), Asset.unit_mass_g.is_not(None),
                                                      Asset.status.in_([AssetStatus.AVAILABLE, AssetStatus.CHECKED_OUT])).order_by(Asset.id))]


def _sets_near(things: list, grams: float, prior: set, within: float) -> list:
    """(cost, ids) of the sets of items that weigh about `grams`; the fewer differences from `prior`, the better."""
    from itertools import combinations
    base = sum(a.unit_mass_g for a in things if a.id in prior)
    out = []
    for k in range(0, (len(things) if len(things) <= 10 else 4) + 1):
        for c in combinations(things, k):
            off = abs(base + sum(-a.unit_mass_g if a.id in prior else a.unit_mass_g for a in c) - grams)
            if off <= within:
                out.append((off + 1.0 * k, prior ^ {a.id for a in c}))
    return sorted(out, key=lambda x: x[0])


def held_now(db: Session, device: Device, before: Optional[float]) -> tuple[list, set]:
    """All items with a known weight, and the ids of those in the bin while it weighed `before`."""
    things = _bin_things(db, device.lab_id)
    ids = {a.id for a in things}
    held = _held.get(device.device_uid)
    fresh = held is None
    held = ({a.id for a in things if a.status == AssetStatus.AVAILABLE} if fresh else held & ids)
    if before is not None:
        off = abs(sum(a.unit_mass_g for a in things if a.id in held) - before)
        if abs(before) <= TOLERANCE_G:
            held = set()
        elif off > (TOLERANCE_G if fresh else HELD_OFF_G):
            near = _sets_near(things, before, held, off)
            if near:
                held = near[0][1]
    _held[device.device_uid] = held
    return things, set(held)


class Moved:
    """What a change of the weight was: taken / added, or `options` when several answers fit equally well."""
    def __init__(self, taken: list, added: list, off: float, sure: bool, options: list):
        self.taken, self.added, self.off, self.sure, self.options = taken, added, off, sure, options

    @property
    def items(self) -> list:
        return [*self.taken, *self.added]


def _moves(things: list, held: set, delta: float, prefer: frozenset = frozenset()) -> list:
    """(cost, off, taken, added), best first. Few items and one direction are more likely than many and both."""
    from itertools import combinations
    out = []
    for k in range(1, (len(things) if len(things) <= 10 else 4) + 1):
        for c in combinations(things, k):
            taken, added = [a for a in c if a.id in held], [a for a in c if a.id not in held]
            off = abs(sum(a.unit_mass_g for a in added) - sum(a.unit_mass_g for a in taken) - delta)
            cost = (off + 0.4 * (k - 1) + (2.0 if taken and added else 0.0) - (0.5 if prefer & {a.id for a in c} else 0.0)
                    + 0.3 * sum(a.status != AssetStatus.AVAILABLE for a in added))       # taken by hand before out on loan
            out.append((cost, off, taken, added))
    return sorted(out, key=lambda x: x[0])


def what_moved(db: Session, device: Device, delta: float, before: Optional[float], prefer=(), keep: bool = True) -> Optional[Moved]:
    """Which items explain `delta` grams. There is always an answer while the bin has items: the best fit, or the closest one
    (sure = False). keep: remember it as what is in the bin now."""
    known = device.device_uid in _held                    # else the content is only worked out from the weight and the list
    things, held = held_now(db, device, before)
    if not things or abs(delta) < MIN_ITEM_G:
        return None
    tol, like = max(NAME_TOLERANCE_G, 0.02 * abs(delta)), frozenset(prefer)
    if before is not None and abs(before + delta) <= TOLERANCE_G and held and delta < 0:       # the bin is empty now: all of it
        found = [(0.0, 0.0, [a for a in things if a.id in held], [])]
        if abs(sum(a.unit_mass_g for a in found[0][2]) + delta) > max(TOLERANCE_G, 0.05 * abs(delta)):
            found = _moves(things, held, delta, like)
    else:
        found = _moves(things, held, delta, like)
    if before is not None and len(things) <= 10 and (not known or found[0][1] > tol or (found[0][2] and found[0][3])):
        # The memory does not explain it in one direction: another content of the same weight may.
        off = 0.0 if known else 0.5 * abs(sum(a.unit_mass_g for a in things if a.id in held) - before)
        best = (found[0][0] + off if found[0][1] <= tol else 1e9, held, found)
        for cost, other in _sets_near(things, before, held, TOLERANCE_G)[:60]:
            m = [f for f in _moves(things, other, delta, like) if not (f[2] and f[3])]
            if m[0][1] <= tol and m[0][0] + 0.5 * cost < best[0]:
                best = (m[0][0] + 0.5 * cost, other, m)
        held, found = best[1], best[2]
    pure = [f for f in found if bool(f[2]) != bool(f[3]) and bool(f[3]) == (delta > 0)]
    if found[0][1] > tol:                                 # only a closest match: one direction, never a mixture
        if not pure or pure[0][1] > max(5.0, 0.2 * abs(delta)):      # the listed items cannot do this: something else did
            return Moved([], [], abs(delta), False, [])
        found = pure
    cost, off, taken, added = found[0]
    options, seen = [], set()
    if off <= tol:
        for f in found:
            key = (tuple(sorted(kind_name(a.name) for a in f[2])), tuple(sorted(kind_name(a.name) for a in f[3])))
            if f[1] <= tol and f[0] - cost < 1.0 and bool(f[2] and f[3]) == bool(taken and added) and key not in seen:
                seen.add(key)
                options.append([*f[2], *f[3]])
    if keep:
        _held[device.device_uid] = (held - {a.id for a in taken}) | {a.id for a in added}
    return Moved(taken, added, off, off <= tol, options if len(options) > 1 else [])


def _remember(device: Device, added=(), taken=()) -> None:
    """A request booked these: that is certain, whatever the memory said."""
    held = _held.get(device.device_uid)
    if held is not None:
        _held[device.device_uid] = (held | {a.id for a in added}) - {a.id for a in taken}


def _hand_pool(db: Session, device: Device, before: Optional[float]) -> list:
    """Items listed as inside that are really out: taken by hand."""
    things, held = held_now(db, device, before)
    return [a for a in things if a.id not in held and a.status == AssetStatus.AVAILABLE]


def _listed(db: Session, lab_id: int, status_: AssetStatus) -> list:
    return list(db.scalars(select(Asset).where(Asset.lab_id == lab_id, Asset.bin_item.is_(True),
                                               Asset.status == status_).order_by(Asset.id)).all())


def zero_error(inside: list, out: list, grams: Optional[float]) -> Optional[float]:
    """grams - what the listed items weigh, when only the scale's zero can explain it; None when the list may be wrong.

    Bench 30 Dec 2026, 14:13: the zero was 4.8 g too high, so the portal did not trust its own list and would not name three
    taken items. No item weighs 4.8 g. A gap that an item listed on the wrong side, or an exchange of two or three items,
    explains as well is no zero error. inside / out: the items listed as in the bin / as taken."""
    from itertools import combinations
    if grams is None or any(a.unit_mass_g is None for a in inside):
        return None
    total = sum(a.unit_mass_g for a in inside)
    gap = grams - total
    if abs(gap) <= max(TOLERANCE_G, 0.05 * total):
        return gap
    if abs(gap) > ZERO_ERROR_G or any(a.unit_mass_g is None for a in out):
        return None
    ins, outs = [a.unit_mass_g for a in inside], [a.unit_mass_g for a in out]
    if any(abs(m - gap) <= TOLERANCE_G for m in [*outs, *(-m for m in ins)]):
        return None
    ins2, outs2 = [sum(c) for c in combinations(ins, 2)], [sum(c) for c in combinations(outs, 2)]
    exchanges = ((o, i) for a, b in ((outs, ins + ins2), (outs2, ins)) for o in a for i in b)
    return None if any(abs(o - i - gap) <= NAME_TOLERANCE_G for o, i in exchanges) else gap


def explain_scan(scanned: Asset, inside: list, mates: list, net: float,
                 before: Optional[float], out: Optional[list] = None) -> tuple[str, list, list]:
    """What happened while the lid was open after a tag was scanned (bench 29 Dec 2026: a breadboard was scanned, NOTHING
    was put in and two other items were taken; the portal booked a return and three wrong names).

    net = grams after - before. Returns (verdict, taken, also_back):
      "IN"       the scanned item went in (taken: items that came out as well; also_back: items that went in with it)
      "OUT"      it did not go in (taken: items that came out)
      "OTHER"    about the right weight, but another kind of item that is out fits clearly better: name nobody
      "UNCLEAR"  nothing fits, or more than one kind of item fits equally well: name nobody
    The explanation that moves the fewest items wins. Names of taken items are only trusted while the list of what is
    inside agrees with the weight before the lid opened. inside: listed as in the bin; mates: out with the same person;
    out: everything else that is out, whoever has it."""
    from itertools import combinations
    m = scanned.unit_mass_g
    if weight_check(m, net) == "MATCH":
        return ("OTHER" if closer_fit([scanned], out or [], net) else "IN"), [], []
    if abs(net) < MIN_ITEM_G:
        return "OUT", [], []
    known = [a for a in inside if a.unit_mass_g is not None]
    list_ok = zero_error(inside, out or [], before) is not None
    options = []                                                  # (items moved, error in g, verdict, taken, also_back)

    def add(verdict, base, group, sign, limit):
        for k in range(0 if verdict == "IN" else 1, min(len(group), limit) + 1):
            for combo in combinations(group, k):
                err = abs(base + sign * sum(a.unit_mass_g for a in combo) - net)
                if err <= NAME_TOLERANCE_G:
                    n = k + (verdict == "IN")
                    options.append((n, err, verdict, list(combo) if sign < 0 else [], list(combo) if sign > 0 else []))
    if list_ok:
        add("OUT", 0.0, known, -1, 4)
        add("IN", m, known, -1, 3)
    add("IN", m, [a for a in mates if a.unit_mass_g is not None], +1, 3)
    if not options:
        return "UNCLEAR", [], []
    options.sort(key=lambda o: (o[0], o[1]))
    best = options[0]

    def kinds(o):
        return o[2], sorted(kind_name(a.name) for a in o[3]), sorted(kind_name(a.name) for a in o[4])
    if any(o[0] == best[0] and o[1] - best[1] < 1.0 and kinds(o) != kinds(best) for o in options[1:]):
        return "UNCLEAR", [], []
    return best[2], best[3], best[4]


def _set_weight(device: Device, grams: Optional[float]) -> None:
    """The bin's latest settled total, kept for the live reconcile view (owner 2026-11-29: instant updates)."""
    if grams is not None:
        device.component_state = {**(device.component_state or {}), "weight_g": round(grams, 1)}


def out_by_weight(db: Session, lab_id: int) -> tuple[Optional[float], float, list[Asset]]:
    """Items the bin's weight says are NOT inside although the records say they are (owner 2026-11-29: taken out by
    hand). Returns (weight now, recorded weight, items). Empty bin = every recorded item is out; otherwise the set of
    items whose masses best add up to the missing grams. Nothing is changed here."""
    node = bin_node(db, lab_id)
    inside = db.scalars(select(Asset).where(Asset.lab_id == lab_id, Asset.bin_item.is_(True),
                                            Asset.status == AssetStatus.AVAILABLE).order_by(Asset.id)).all()
    known = [a for a in inside if a.unit_mass_g is not None]
    expected = round(sum(a.unit_mass_g for a in known), 1)
    w = (node.component_state or {}).get("weight_g") if node else None
    if not isinstance(w, (int, float)) or node is None or not is_fresh(node, datetime.now(timezone.utc)):
        return None, expected, []
    missing = expected - w
    if missing < MIN_ITEM_G + 1:
        return w, expected, []
    if abs(w) <= TOLERANCE_G:                         # empty scale: everything recorded inside is out
        return w, expected, list(inside)
    return w, expected, best_subset(known, missing)   # fewest items that explain the gap


def could_be_out(db: Session, a: Asset) -> bool:
    """True if the bin's weight allows that THIS item is out (owner 2026-11-29: with two ESP32s of 8.8 / 8.9 g either
    tag must be accepted, not only the one the best match happened to pick)."""
    w, expected, gone = out_by_weight(db, a.lab_id)
    if a in gone:
        return True
    if w is None or a.unit_mass_g is None or not gone:
        return False
    missing = expected - w
    rest = missing - a.unit_mass_g
    tol = max(TOLERANCE_G, TOLERANCE_FRACTION * a.unit_mass_g)     # AUD-14: same rule as weight_check
    if abs(rest) <= tol:
        return True
    others = db.scalars(select(Asset).where(Asset.lab_id == a.lab_id, Asset.bin_item.is_(True), Asset.id != a.id,
                                            Asset.status == AssetStatus.AVAILABLE)).all()
    return rest > 0 and bool(best_subset(others, rest))


def _utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _swapped_for(db: Session, a: Asset) -> Optional[Asset]:
    """The bin holds interchangeable items and a checkout is confirmed by weight,
    so the item picked in the portal may not be the one physically taken. A tag
    scanned for return that is recorded as IN the bin, while another bin item
    of this lab is recorded as OUT, stands for that checked-out item (oldest first)."""
    if a.status != AssetStatus.AVAILABLE or not a.bin_item:
        return None
    # Audit 23 Nov (B-03): the row is locked so two returns cannot both close the same loan.
    # Audit AUD-12 (30 Nov): since the take is decided by weight, a loan of a DIFFERENT kind with both masses known
    # would already have been recorded as the right item - so only a same-kind loan, or one whose masses could not be
    # compared, may be closed by this item (picked the Arduino, took the breadboard, masses unknown: still a swap).
    for cand in db.scalars(select(Asset).where(
            Asset.lab_id == a.lab_id, Asset.bin_item.is_(True), Asset.id != a.id,
            Asset.status == AssetStatus.CHECKED_OUT).order_by(Asset.checked_out_at).with_for_update()).all():
        # Audit AUD-11 (30 Nov): an item registered AFTER the loan began cannot be the one that was taken
        if a.created_at and cand.checked_out_at and _utc(a.created_at) > _utc(cand.checked_out_at):
            continue
        if kind_name(cand.name) == kind_name(a.name) or cand.unit_mass_g is None or a.unit_mass_g is None:
            return cand
    return None


def _active_checkout(db: Session, device_id: int) -> Optional[DeviceCommand]:
    cmds.expire_stale(db)
    return db.scalar(select(DeviceCommand).where(
        DeviceCommand.device_id == device_id, DeviceCommand.command == OPEN_LID,
        DeviceCommand.status.in_(cmds.ACTIVE)).order_by(DeviceCommand.created_at))


# ------------------------------------------------------------ person ---
class CheckoutRequest(BaseModel):
    asset_id: int


@router.post("/checkout")
def request_checkout(req: CheckoutRequest, db: Session = Depends(get_db),
                     user: User = Depends(get_current_user)):
    a = db.get(Asset, req.asset_id, with_for_update=True)      # B-03: two clicks cannot both start a checkout
    if a is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Item not found")
    if a.status != AssetStatus.AVAILABLE:
        raise HTTPException(status.HTTP_409_CONFLICT, f"The item is {a.status.value.lower()}.")
    if not a.nfc_uid:
        raise HTTPException(status.HTTP_409_CONFLICT, "This item has no NFC tag - ask lab staff.")
    allowed, booking_id = may_take(db, user, a.lab_id)
    if not allowed:
        raise HTTPException(status.HTTP_409_CONFLICT,
                            "You can take items while you are inside the lab (or in your booking, after the door let you in).")
    node = bin_node(db, a.lab_id)
    if node is None or not is_fresh(node, datetime.now(timezone.utc)):
        raise HTTPException(status.HTTP_409_CONFLICT, "The smart bin is offline.")
    if _active_checkout(db, node.id):
        raise HTTPException(status.HTTP_409_CONFLICT,
                            "The bin is busy with another request - try again in a minute.")
    now = datetime.now(timezone.utc)
    c = DeviceCommand(device_id=node.id, command=OPEN_LID, status="PENDING",
                      args={"intent": "CHECKOUT", "asset_id": a.id, "asset_tag": a.asset_tag,
                            "asset_name": kind_name(a.name),
                            "user_id": user.id,
                            "booking_id": booking_id},
                      target_user_id=user.id, requested_by_id=user.id,
                      created_at=now, expires_at=now + cmds.PICKUP_WINDOW)
    db.add(c)
    db.flush()
    db.add(AuditLog(actor_user_id=user.id, action="BIN_CHECKOUT_REQUESTED",
                    entity_type="asset", entity_id=str(a.id),
                    detail={"command_id": c.id, "device": node.device_uid}))
    cmds.publish_later(db, c)
    db.commit()
    cmds.flush_published(db)
    return {**cmds.out(c), "message": f"The bin opens - take one {kind_name(a.name).lower()}; the bin weighs to confirm."}


# ------------------------------------------------------- staff: zero the scale ---
TARE = "TARE"


class TareRequest(BaseModel):
    lab_id: int


@router.post("/tare")
def request_tare(req: TareRequest, db: Session = Depends(get_db), staff: User = Depends(require_staff)):
    """Staff zero the reusable bin's load cell (owner 2026-11-29). The node refuses unless the reading is
    settled and small (it can never zero a full bin), and reports DONE/FAILED on the command."""
    node = bin_node(db, req.lab_id)
    if node is None or not is_fresh(node, datetime.now(timezone.utc)):
        raise HTTPException(status.HTTP_409_CONFLICT, "The smart bin is offline.")
    cmds.expire_stale(db)
    if cmds.active_for_device(db, node.id):
        raise HTTPException(status.HTTP_409_CONFLICT, "The bin is busy with another request - try again in a minute.")
    now = datetime.now(timezone.utc)
    c = DeviceCommand(device_id=node.id, command=TARE, status="PENDING", args={"intent": "TARE"},
                      requested_by_id=staff.id, created_at=now, expires_at=now + cmds.PICKUP_WINDOW)
    db.add(c)
    db.flush()
    db.add(AuditLog(actor_user_id=staff.id, action="BIN_TARE_REQUESTED", entity_type="device",
                    entity_id=str(node.id), detail={"command_id": c.id, "device": node.device_uid}))
    cmds.publish_later(db, c)
    db.commit()
    cmds.flush_published(db)
    return {**cmds.out(c), "message": "The bin zeroes its scale if it is empty and still."}


# ------------------------------------------------- staff, on someone's behalf ---
class StaffCheckout(BaseModel):
    asset_id: Optional[int] = None
    asset_ids: list[int] = Field(default_factory=list, max_length=20)
    user_id: int


@router.post("/staff-checkout")
def staff_checkout(req: StaffCheckout, db: Session = Depends(get_db),
                   staff: User = Depends(require_staff)):
    """Staff take an item out of the bin FOR a person (e.g. their booking has
    ended). Same bin path: the lid opens and the weight confirms the take."""
    ids = list(dict.fromkeys(req.asset_ids or ([req.asset_id] if req.asset_id else [])))
    person = db.get(User, req.user_id)
    items = [db.get(Asset, i) for i in ids]
    if not ids or person is None or any(x is None for x in items):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Item or person not found")
    for x in items:
        if x.status != AssetStatus.AVAILABLE:
            raise HTTPException(status.HTTP_409_CONFLICT, f"{x.name} is {x.status.value.lower()}.")
    if len({x.lab_id for x in items}) > 1:
        raise HTTPException(status.HTTP_409_CONFLICT, "Pick items from one bin at a time.")
    a = items[0]
    node = bin_node(db, a.lab_id)
    if node is None or not is_fresh(node, datetime.now(timezone.utc)):
        raise HTTPException(status.HTTP_409_CONFLICT, "The smart bin is offline.")
    if _active_checkout(db, node.id):
        raise HTTPException(status.HTTP_409_CONFLICT,
                            "The bin is busy with another request - try again in a minute.")
    now = datetime.now(timezone.utc)
    c = DeviceCommand(device_id=node.id, command=OPEN_LID, status="PENDING",
                      args={"intent": "CHECKOUT", "asset_id": a.id, "asset_ids": ids,
                            "asset_tag": a.asset_tag,
                            "asset_name": (f"{len(ids)} x " if len(ids) > 1 else "") + kind_name(a.name),
                            "user_id": person.id, "booking_id": None, "by_staff": staff.id},
                      target_user_id=person.id, requested_by_id=staff.id,
                      created_at=now, expires_at=now + cmds.PICKUP_WINDOW)
    db.add(c)
    db.flush()
    db.add(AuditLog(actor_user_id=staff.id, action="BIN_CHECKOUT_BY_STAFF",
                    entity_type="asset", entity_id=str(a.id),
                    detail={"command_id": c.id, "for_user": person.id, "items": ids,
                            "device": node.device_uid}))
    cmds.publish_later(db, c)
    db.commit()
    cmds.flush_published(db)
    what = f"{len(ids)} {kind_name(a.name).lower()}s" if len(ids) > 1 else f"one {kind_name(a.name).lower()}"
    return {**cmds.out(c), "message": f"The bin opens - take {what} for {person.full_name}; "
                                      f"the bin weighs to confirm."}


class StaffReturn(BaseModel):
    asset_id: int
    note: str = Field(default="", max_length=255)


@router.post("/staff-return")
def staff_return(req: StaffReturn, db: Session = Depends(get_db),
                 staff: User = Depends(require_staff)):
    """Staff record that a checked-out item is back (it came back without the
    bin - bin fault, booking over). Logged as a STAFF return, never by the bin."""
    a = db.get(Asset, req.asset_id)
    if a is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Item not found")
    if a.status != AssetStatus.CHECKED_OUT:
        raise HTTPException(status.HTTP_409_CONFLICT, "This item is not checked out.")
    holder = a.holder_id
    a.status, a.holder_id, a.checked_out_at = AssetStatus.AVAILABLE, None, None
    if holder:
        db.add(AssetTransaction(asset_id=a.id, user_id=holder, lab_id=a.lab_id, action="RETURN",
                                source="STAFF", note=(req.note or f"Recorded by {staff.full_name}")[:255]))
    db.add(AuditLog(actor_user_id=staff.id, action="BIN_RETURN_BY_STAFF", entity_type="asset",
                    entity_id=str(a.id), detail={"holder": holder, "note": req.note}))
    log_event(db, EventType.ASSET_RETURN, lab_id=a.lab_id, user_id=holder,
              message=f"{a.name} returned (recorded by staff)")
    if holder:
        notify(db, [holder], "BIN_RETURN", f"Returned: {a.name}",
               body=f"{a.name} was recorded as returned by {staff.full_name}.", link=f"/labs/{a.lab_id}")
    db.commit()
    return {"asset_id": a.id, "status": a.status.value}


@router.get("/reconcile")
def reconcile(lab_id: int, db: Session = Depends(get_db), _: User = Depends(require_staff)):
    """What the bin weighs now vs what the records say is inside (owner 2026-11-29): a gap names the likely
    item(s). Advice for staff only - nothing is changed. The scale is zeroed with the empty container."""
    node = bin_node(db, lab_id)
    w = (node.component_state or {}).get("weight_g") if node else None
    inside = db.scalars(select(Asset).where(Asset.lab_id == lab_id, Asset.bin_item.is_(True),
                                            Asset.status == AssetStatus.AVAILABLE)).all()
    away = db.scalars(select(Asset).where(Asset.lab_id == lab_id, Asset.bin_item.is_(True),
                                          Asset.status == AssetStatus.CHECKED_OUT)).all()
    known = [a for a in inside if a.unit_mass_g is not None]
    expected = round(sum(a.unit_mass_g for a in known), 1)
    _, _, gone = out_by_weight(db, lab_id)
    out = {"out_by_weight": [{"asset_id": a.id, "asset_tag": a.asset_tag, "name": a.name, "mass_g": a.unit_mass_g}
                             for a in gone],
           "weight_g": w, "expected_g": expected, "unknown_mass": [a.asset_tag for a in inside if a.unit_mass_g is None],
           "missing_g": None, "extra_g": None, "zero_off_g": None, "candidates": [],
           "online": bool(node and is_fresh(node, datetime.now(timezone.utc)))}
    out["last_change"] = _last_change.get(node.device_uid) if node else None
    out["scale_ok"] = (node.component_state or {}).get("hx711") is not False if node else True
    if not isinstance(w, (int, float)):
        return out
    gap = round(expected - w, 1)
    if abs(gap) >= MIN_ITEM_G + 1 and zero_error(inside, away, w) is not None:
        out["zero_off_g"] = -gap                    # no item weighs this: the scale needs its zero again, nothing was added
    if gap >= MIN_ITEM_G + 1:                       # lighter than recorded: something is out
        out["missing_g"] = gap
        tol = lambda m: max(TOLERANCE_G, TOLERANCE_FRACTION * m)
        out["candidates"] = [{"asset_id": a.id, "asset_tag": a.asset_tag, "name": a.name, "mass_g": a.unit_mass_g}
                             for a in sorted(known, key=lambda a: abs(a.unit_mass_g - gap))
                             if abs(a.unit_mass_g - gap) <= tol(a.unit_mass_g)][:5]
    elif gap <= -(MIN_ITEM_G + 1):
        out["extra_g"] = -gap
    return out


@router.get("/items")
def bin_items(lab_id: int, db: Session = Depends(get_db),
              user: User = Depends(get_current_user)):
    """Tagged items of a lab's smart bin. Who holds an item: staff see the
    name, the holder sees "you", everyone else only that it is out."""
    node = bin_node(db, lab_id)
    items = db.scalars(select(Asset).where(
        Asset.lab_id == lab_id, (Asset.bin_item.is_(True)) | (Asset.nfc_uid.is_not(None)))
        .order_by(Asset.asset_tag)).all()
    out = []
    for a in items:
        holder = None
        if a.holder_id:
            if _staff(user):
                h = db.get(User, a.holder_id)
                holder = h.full_name if h else None
            elif a.holder_id == user.id:
                holder = "you"
        out.append({"id": a.id, "asset_tag": a.asset_tag, "name": a.name,
                    "category": a.category, "status": a.status.value,
                    "holder": holder, "checked_out_at": a.checked_out_at,
                    "unit_mass_g": a.unit_mass_g,
                    **({"nfc_uid": a.nfc_uid} if _staff(user) else {})})
    return {"bin_online": bool(node and is_fresh(node, datetime.now(timezone.utc))),
            "bin_device": node.device_uid if node else None,
            "inside": may_take(db, user, lab_id)[0], "items": out}


# --------------------------------------------------------------- staff ---
@router.get("/last-unknown")
def last_unknown(_: User = Depends(require_staff)):
    """The most recent tag a bin node scanned that no item has."""
    if not _last_unknown:
        return None
    return max(_last_unknown.values(), key=lambda x: x["at"])


class SetMass(BaseModel):
    unit_mass_g: Optional[float] = Field(default=None, gt=0, le=5000)


@router.put("/assets/{asset_id}/mass")
def set_mass(asset_id: int, req: SetMass, db: Session = Depends(get_db),
             staff: User = Depends(require_staff)):
    """The item's mass for the bin's weight check (None = learn it again)."""
    a = db.get(Asset, asset_id)
    if a is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Item not found")
    a.unit_mass_g = req.unit_mass_g
    db.add(AuditLog(actor_user_id=staff.id, action="ASSET_MASS_SET", entity_type="asset",
                    entity_id=str(a.id), detail={"unit_mass_g": req.unit_mass_g}))
    db.commit()
    return {"asset_id": a.id, "unit_mass_g": a.unit_mass_g}


class AssignTag(BaseModel):
    nfc_uid: Optional[str] = Field(default=None, max_length=32)


@router.put("/assets/{asset_id}/tag")
def assign_tag(asset_id: int, req: AssignTag, db: Session = Depends(get_db),
               staff: User = Depends(require_staff)):
    a = db.get(Asset, asset_id)
    if a is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Item not found")
    uid = norm_uid(req.nfc_uid) if req.nfc_uid else None
    if uid and db.scalar(select(Asset).where(Asset.nfc_uid == uid, Asset.id != a.id)):
        raise HTTPException(status.HTTP_409_CONFLICT, "This tag is already on another item.")
    a.nfc_uid = uid
    db.add(AuditLog(actor_user_id=staff.id, action="ASSET_TAG_ASSIGNED",
                    entity_type="asset", entity_id=str(a.id), detail={"nfc_uid": uid}))
    db.commit()
    for k, v in list(_last_unknown.items()):
        if v["nfc_uid"] == uid:
            _last_unknown.pop(k)
    return {"asset_id": a.id, "asset_tag": a.asset_tag, "nfc_uid": a.nfc_uid}


ENROLL_TAG = "ENROLL_TAG"


@router.post("/assets/{asset_id}/enroll-tag")
def enroll_tag(asset_id: int, db: Session = Depends(get_db), staff: User = Depends(require_staff)):
    """Guided tagging (owner 2026-11-29, like the door's card enrolment): the bin's LCD asks for the item's tag,
    reads it and reports the UID; enroll_tag_done() stores it on the item."""
    a = db.get(Asset, asset_id)
    if a is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Item not found")
    node = bin_node(db, a.lab_id)
    if node is None or not is_fresh(node, datetime.now(timezone.utc)):
        raise HTTPException(status.HTTP_409_CONFLICT, "The smart bin is offline.")
    cmds.expire_stale(db)
    if cmds.active_for_device(db, node.id):
        raise HTTPException(status.HTTP_409_CONFLICT, "The bin is busy with another request - try again in a minute.")
    now = datetime.now(timezone.utc)
    c = DeviceCommand(device_id=node.id, command=ENROLL_TAG, status="PENDING",
                      args={"asset_id": a.id, "asset_tag": a.asset_tag, "display_name": a.name[:32]},
                      requested_by_id=staff.id, created_at=now, expires_at=now + cmds.PICKUP_WINDOW)
    db.add(c)
    db.flush()
    cmds.publish_later(db, c)
    db.commit()
    cmds.flush_published(db)
    return {**cmds.out(c), "message": f"Hold the tag for {a.name} at the bin's reader."}


def enroll_tag_done(db: Session, c: DeviceCommand, uid: str, device: Device) -> None:
    """The bin read a tag for an ENROLL_TAG command: put it on the item, unless another item already has it."""
    a = db.get(Asset, (c.args or {}).get("asset_id"))
    if a is None or not uid:
        c.status, c.message = "FAILED", "No item or no tag"
        return
    u = norm_uid(uid)
    other = db.scalar(select(Asset).where(Asset.nfc_uid == u, Asset.id != a.id))
    if other is not None:
        c.status, c.message = "FAILED", f"This tag is already on {other.asset_tag} ({other.name})."
        return
    a.nfc_uid = u
    c.message = f"Tag {u} saved on {a.asset_tag}."
    db.add(AuditLog(actor_user_id=c.requested_by_id, action="ASSET_TAG_ASSIGNED", entity_type="asset",
                    entity_id=str(a.id), detail={"nfc_uid": u, "via": "bin scan", "device": device.device_uid,
                                                 "command_id": c.id}))
    for k, v in list(_last_unknown.items()):
        if v["nfc_uid"] == u:
            _last_unknown.pop(k)


@router.post("/assets/{asset_id}/remove")
def remove_from_bin(asset_id: int, db: Session = Depends(get_db), staff: User = Depends(require_staff)):
    """Take an item out of the smart bin for good (owner 2026-11-29: "delete item"). Never a row delete: the item
    and its whole checkout history stay; it is RETIRED, leaves the bin list, and its NFC tag is freed for reuse."""
    a = db.get(Asset, asset_id, with_for_update=True)
    if a is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Item not found")
    if a.status == AssetStatus.CHECKED_OUT:
        raise HTTPException(status.HTTP_409_CONFLICT, "The item is checked out - record its return first.")
    old_uid = a.nfc_uid
    a.status, a.bin_item, a.nfc_uid = AssetStatus.RETIRED, False, None
    db.add(AuditLog(actor_user_id=staff.id, action="BIN_ITEM_REMOVED", entity_type="asset",
                    entity_id=str(a.id), detail={"asset_tag": a.asset_tag, "freed_nfc_uid": old_uid}))
    db.commit()
    return {"asset_id": a.id, "asset_tag": a.asset_tag, "status": a.status.value}


# ------------------------------------------------------------ bin node ---
class ScanReport(BaseModel):
    device_uid: str = Field(max_length=64)
    nfc_uid: str = Field(min_length=4, max_length=32)
    # Load cell: mass change over the last lid cycle (checkout), if weighed.
    mass_delta_g: Optional[float] = Field(default=None, ge=-10000, le=10000)


def _tx(db: Session, a: Asset, user_id: int, action: str, device: Device,
        booking_id: Optional[int]) -> AssetTransaction:
    tx = AssetTransaction(asset_id=a.id, user_id=user_id, lab_id=a.lab_id, action=action,
                          booking_id=booking_id, device_id=device.id, source="BIN")
    db.add(tx)
    return tx


def _scan_impl(req: ScanReport, db: Session = Depends(get_db),
         identity: str = Depends(require_device)):
    """A tag at the bin. Replies with what the node does and shows."""
    device_scope(identity, req.device_uid)
    device = get_device(db, req.device_uid)
    if device is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown device - send a heartbeat first")
    uid = norm_uid(req.nfc_uid)
    now = datetime.now(timezone.utc)
    device.last_seen_at = now
    a = db.scalar(select(Asset).where(Asset.nfc_uid == uid).with_for_update())   # B-03: a node retry waits
    if a is None:
        _last_unknown[device.device_uid] = {"nfc_uid": uid, "device_uid": device.device_uid,
                                            "at": now}
        db.commit()
        return {"action": "UNKNOWN", "lcd1": "UNKNOWN TAG", "lcd2": uid[-8:]}

    # A checkout in progress at this bin: only the selected item's tag completes it.
    pending = _active_checkout(db, device.id)
    if pending is not None and (pending.args or {}).get("intent") == "CHECKOUT":
        args = pending.args or {}
        if args.get("asset_id") != a.id:
            db.commit()
            return {"action": "WRONG_ITEM", "lcd1": "WRONG ITEM",
                    "lcd2": f"SCAN {args.get('asset_tag', '')}"[:16]}
        if a.status != AssetStatus.AVAILABLE:
            pending.status, pending.completed_at = "FAILED", now
            pending.message = f"The item is {a.status.value.lower()}."
            cmds.publish_later(db, pending)
            db.commit()
            cmds.flush_published(db)
            return {"action": "NOT_ALLOWED", "lcd1": a.asset_tag[:16], "lcd2": "NOT AVAILABLE"}
        a.status, a.holder_id, a.checked_out_at = AssetStatus.CHECKED_OUT, args.get("user_id"), now
        tx = _tx(db, a, args["user_id"], "CHECKOUT", device, args.get("booking_id"))
        verdict = _weight(db, a, device, tx,
                          None if req.mass_delta_g is None else -req.mass_delta_g, "CHECKOUT")
        log_event(db, EventType.ASSET_CHECKOUT, lab_id=a.lab_id, user_id=args["user_id"],
                  message=f"{a.name} taken from the smart bin")
        pending.status, pending.step, pending.completed_at = "DONE", "TAG_CONFIRMED", now
        cmds.publish_later(db, pending)
        db.commit()
        cmds.flush_published(db)
        return {"action": "CHECKOUT_OK", "lcd1": a.asset_tag[:16],
                "lcd2": "CHECK WEIGHT" if verdict == "MISMATCH" else "CHECKED OUT",
                "weight_check": verdict}

    if a.status == AssetStatus.CHECKED_OUT or _swapped_for(db, a) is not None:
        db.commit()
        return {"action": "OPEN_FOR_RETURN", "asset_tag": a.asset_tag, "asset_name": a.name,
                "lcd1": a.asset_tag[:16], "lcd2": "RETURNING..."}
    if _swapped_for(db, a) is None and _never_in_bin(db, a):
        db.commit()
        return {"action": "OPEN_FOR_RETURN", "asset_tag": a.asset_tag, "asset_name": a.name,
                "lcd1": a.asset_tag[:16], "lcd2": "ADDING TO BIN"}
    if a.status == AssetStatus.AVAILABLE and a.bin_item:
        # 2026-11-29 (owner): a scan always opens the lid to put an item back - the weight after closing decides
        # (in = recorded, unchanged = already in, down = taken during a scan -> staff alerted). Taking for a person
        # still goes through the portal, which records who.
        db.commit()
        return {"action": "OPEN_FOR_RETURN", "asset_tag": a.asset_tag, "asset_name": a.name,
                "lcd1": a.asset_tag[:16], "lcd2": "RETURNING..."}
    db.commit()
    return {"action": "NOT_ALLOWED", "lcd1": a.asset_tag[:16],
            "lcd2": "TAKE VIA PORTAL" if a.status == AssetStatus.AVAILABLE
            else a.status.value[:16]}


# 2026-12-30 (exhibition network): the bin repeats a result until it gets an answer. When only the ANSWER was lost, the
# result is already recorded: the repeat gets the first answer again instead of being booked a second time.
_REPEAT_S = 180
_answered: dict[tuple[str, str], tuple[float, dict]] = {}
_answered_lock = threading.Lock()


def _once(req, work) -> dict:
    if not req.cycle_id:                                   # older firmware sends no number
        return work()
    with _answered_lock:                                   # a repeat that overtakes the first one waits here
        now = time.monotonic()
        for k in [k for k, (t, _) in _answered.items() if now - t > _REPEAT_S]:
            del _answered[k]
        key = (req.device_uid, req.cycle_id)
        if key in _answered:
            return _answered[key][1]
        out = work()                                       # an error is not kept: the repeat tries again
        _answered[key] = (now, out)
        return out


class CompleteReport(BaseModel):
    device_uid: str = Field(max_length=64)
    nfc_uid: str = Field(min_length=4, max_length=32)
    lid_opened: bool
    lid_closed: bool
    # Load cell, before the lid opened and after it closed (None = not weighed).
    mass_before_g: Optional[float] = Field(default=None, ge=-10000, le=10000)
    mass_after_g: Optional[float] = Field(default=None, ge=-10000, le=10000)
    cycle_id: Optional[str] = Field(default=None, max_length=32)     # bin 0.10.6: one number per lid cycle


def _complete_impl(req: CompleteReport, db: Session, identity: str) -> dict:
    """A return; items that had been taken by hand and went in together with the scanned one are named as well
    (owner 30 Dec 2026: "if I scan an ESP and I put more, it says 2 added and which ones")."""
    device_scope(identity, req.device_uid)
    device = get_device(db, req.device_uid)
    a = db.scalar(select(Asset).where(Asset.nfc_uid == norm_uid(req.nfc_uid)))
    more: list = []
    _unweighed.pop(req.device_uid, None)                 # a new request: an unchecked take before it can no longer be told apart
    if device is not None and a is not None:
        if req.mass_before_g is None and req.mass_after_g is not None:      # not settled before the lid opened: the last known total
            last = (device.component_state or {}).get("weight_g")
            if isinstance(last, (int, float)):
                req = req.model_copy(update={"mass_before_g": float(last)})
        if req.lid_opened and a.unit_mass_g and req.mass_before_g is not None and req.mass_after_g is not None:
            net = req.mass_after_g - req.mass_before_g
            if net - a.unit_mass_g >= MIN_ITEM_G and weight_check(a.unit_mass_g, net) != "MATCH" \
                    and not (a.status == AssetStatus.CHECKED_OUT and _explain(db, a, a, req)[0] == "IN"):
                pool = [x for x in _hand_pool(db, device, req.mass_before_g) if x.id != a.id]
                more = items_by_weight(pool, net - a.unit_mass_g)
    if not more:
        out = _complete_one(req, db, identity)
        if device is not None and a is not None:
            net = None if req.mass_before_g is None or req.mass_after_g is None else req.mass_after_g - req.mass_before_g
            if out.get("recorded"):
                _forget_by_hand(device, [a.id])
                held = _held.get(device.device_uid)
                if held is not None:
                    held.discard(a.id)                # it was scanned in front of the bin: it was not inside
                rest = None if net is None or a.unit_mass_g is None else net - a.unit_mass_g
                if rest is not None and abs(rest) > max(TOLERANCE_G, TOLERANCE_FRACTION * a.unit_mass_g):
                    what_moved(db, device, rest, req.mass_before_g)
                _remember(device, added=[a])
            elif net is not None and not out.get("moved"):
                what_moved(db, device, net, req.mass_before_g, prefer=[a.id])
            out.pop("moved", None)
        return out
    extra = sum(x.unit_mass_g for x in more)
    out = _complete_one(req.model_copy(update={"mass_after_g": round(req.mass_after_g - extra, 1)}), db, identity)
    _set_weight(device, req.mass_after_g)
    if not out.get("recorded"):
        db.commit()
        out.pop("moved", None)
        return out
    both, net = [a, *more], req.mass_after_g - req.mass_before_g
    _remember(device, added=both)
    _forget_by_hand(device, [x.id for x in both])
    for x in more:
        db.add(AuditLog(actor_user_id=None, action="BIN_ITEM_RECOVERED", entity_type="asset", entity_id=str(x.id),
                        detail={"asset_tag": x.asset_tag, "with": a.asset_tag, "device": device.device_uid}))
    notify(db, staff_ids(db), "BIN_RETURN", f"{len(both)} items added: {_names(both)}",
           body=f"{a.name} was scanned; by weight {_names(more)} went in as well, {change_g(net)} in all.",
           link="/admin/equipment?tab=reusables")
    _changed(device, net, f"{len(both)} items added: {_names(both)}")
    db.commit()
    return {**out, "lcd1": _short(both), "lcd2": f"{len(both)} ADDED {change_g(net)}"[:16]}


def _complete_one(req: CompleteReport, db: Session, identity: str) -> dict:
    """After OPEN_FOR_RETURN: the lid cycle finished. The return is recorded
    only if the lid opened (the item could go in) - it is never assumed."""
    device_scope(identity, req.device_uid)
    device = get_device(db, req.device_uid)
    a = db.scalar(select(Asset).where(Asset.nfc_uid == norm_uid(req.nfc_uid)).with_for_update())   # B-03
    if device is None or a is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown device or item")
    scanned = returned = a
    _set_weight(device, req.mass_after_g)              # Audit AUD-13: before any early return
    first_in = (req.mass_after_g - req.mass_before_g
                if req.mass_before_g is not None and req.mass_after_g is not None else None)
    # Something was taken out instead of put in (30 Dec 2026): not added; the part below tells the staff.
    if (_swapped_for(db, a) is None and _never_in_bin(db, a)
            and not (req.lid_opened and first_in is not None and first_in <= -MIN_ITEM_G)):
        if not req.lid_opened:
            return {"recorded": False, "lcd1": "LID DID NOT OPEN", "lcd2": "CALL STAFF"}
        if first_in is not None and first_in < MIN_ITEM_G:              # the lid closed over nothing new
            _changed(device, first_in, f"{a.name} was not put in")
            db.commit()
            return {"recorded": False, "lcd1": "NOT PUT IN", "lcd2": "SCAN IT AGAIN"}
        if first_in is not None:
            a.unit_mass_g = round(first_in, 1)
        a.bin_item = True
        db.add(AuditLog(actor_user_id=None, action="BIN_ITEM_PLACED", entity_type="asset", entity_id=str(a.id),
                        detail={"asset_tag": a.asset_tag, "mass_g": a.unit_mass_g, "device": device.device_uid}))
        log_event(db, EventType.ASSET_RETURN, lab_id=a.lab_id, user_id=None,
                  message=f"{a.name} added to the smart bin"
                          + (f" ({a.unit_mass_g:.1f} g learned)" if a.unit_mass_g else " (not weighed)"))
        _changed(device, first_in, f"{a.name} added")
        db.commit()
        return {"recorded": True, "lcd1": a.name[:16],
                "lcd2": f"{change_g(a.unit_mass_g)} ADDED"[:16] if a.unit_mass_g else "ADDED TO BIN"}
    if a.status != AssetStatus.CHECKED_OUT:
        a = _swapped_for(db, scanned)
        if a is None:
            put_in = (req.mass_after_g - req.mass_before_g
                      if req.mass_before_g is not None and req.mass_after_g is not None else None)
            back = (req.lid_opened and put_in is not None and put_in >= MIN_ITEM_G
                    and (scanned.unit_mass_g is None or weight_check(scanned.unit_mass_g, put_in) == "MATCH"))
            if not back:
                if req.lid_opened and put_in is not None and put_in <= -MIN_ITEM_G:
                    m = what_moved(db, device, put_in, req.mass_before_g, keep=False)
                    gone = m.taken if m and m.sure and not m.added else best_subset(_listed(db, scanned.lab_id, AssetStatus.AVAILABLE), -put_in)
                    what = ", ".join(f"{x.name} ({x.unit_mass_g:.0f} g)" for x in gone) or "unknown item(s)"
                    detail = (f"During a return scan of {scanned.name} the bin LOST {-put_in:.1f} g "
                              f"(probably {what}) at {_hhmm(datetime.now(timezone.utc))}. "
                              "A tag names no person: check who was at the bin.")
                    db.add(Alert(lab_id=scanned.lab_id, device_id=device.id, severity=AlertSeverity.WARNING,
                                 title="Smart bin: item taken during a return scan", detail=detail))
                    db.add(AuditLog(actor_user_id=None, action="BIN_TAKEN_DURING_SCAN", entity_type="asset",
                                    entity_id=str(scanned.id), detail={"lost_g": round(-put_in, 1),
                                                                       "probably": [x.id for x in gone]}))
                    notify(db, staff_ids(db), "SECURITY_EVENT", "Smart bin: item taken during a return scan",
                           body=detail, link="/admin/equipment?tab=reusables", severity="warning")
                    _changed(device, put_in, f"probably {_names(gone)} taken" if gone else "something was taken")
                    db.commit()
                    return {"recorded": False, "lcd1": _short(gone) if gone else "ITEM TAKEN?", "lcd2": f"{change_g(put_in)} TAKEN"[:16]}
                if req.lid_opened and put_in is not None and put_in >= MIN_ITEM_G:
                    return _check_the_bin(db, device, scanned, put_in, None)
                return {"recorded": False, "lcd1": scanned.name[:16], "lcd2": "ALREADY IN"}
            # It had been taken out by hand (weight said so) and is back: recorded, staff told it was missing.
            db.add(AuditLog(actor_user_id=None, action="BIN_ITEM_RECOVERED", entity_type="asset",
                            entity_id=str(scanned.id), detail={"asset_tag": scanned.asset_tag,
                                                               "put_in_g": round(put_in, 1), "device": device.device_uid}))
            log_event(db, EventType.ASSET_RETURN, lab_id=scanned.lab_id, user_id=None,
                      message=f"{scanned.name} put back in the smart bin (it had been taken out without the portal)")
            notify(db, staff_ids(db), "BIN_RETURN", f"{scanned.name} back in the bin",
                   body=f"{scanned.name} had been taken out without the portal; it is back, {change_g(put_in)}.",
                   link="/admin/equipment?tab=reusables")
            _changed(device, put_in, f"{scanned.name} is back")
            db.commit()
            return {"recorded": True, "lcd1": scanned.name[:16], "lcd2": f"{change_g(put_in)} IS BACK"[:16]}
        # Review B-05 (2026-11-22): a swap closes SOMEONE ELSE's open loan, so it needs proof that an item
        # actually went in - re-scanning a tag that is already in the bin (equal masses) closed Bob's loan before.
        put_in = (req.mass_after_g - req.mass_before_g
                  if req.mass_before_g is not None and req.mass_after_g is not None else None)
        what = _explain(db, a, scanned, req)
        if put_in is None or (abs(put_in) < MIN_ITEM_G and what[0] != "IN"):
            return {"recorded": False, "lcd1": scanned.name[:16], "lcd2": "ALREADY IN"}
        if what[0] != "IN":
            return _not_as_scanned(db, device, a, scanned, put_in, what)     # before the swap below is written down
        if scanned.unit_mass_g is None:      # it went in: learn its own mass (also: no longer a "new" item)
            scanned.unit_mass_g = round(put_in, 1)
        # The person had the scanned one; the record said the other: the open
        # checkout is closed by this return, and staff are told about the swap.
        note = (f"{scanned.name} was returned while {a.name} was recorded as taken - "
                f"the item taken was {scanned.name}. {a.name}'s checkout is closed by this return.")
        db.add(AuditLog(actor_user_id=None, action="BIN_ITEM_SWAPPED", entity_type="asset",
                        entity_id=str(a.id), detail={"recorded": a.id, "returned": scanned.id}))
        notify(db, staff_ids(db), "BIN_RETURN", f"Smart bin: {scanned.name} returned for {a.name}",
               body=note, link="/admin/equipment?tab=reusables")
    returned = scanned
    _set_weight(device, req.mass_after_g)
    if not req.lid_opened:
        return {"recorded": False, "lcd1": "LID DID NOT OPEN", "lcd2": "CALL STAFF"}
    holder = a.holder_id
    session = _inside(db, holder, a.lab_id) if holder else None
    # 2026-12-29 (owner): it is only fine when what was scanned is what went in. The weight decides, before anything is
    # booked. Without a weighing or a known mass the scan is trusted, as before.
    what, extra_taken, also_back = _explain(db, a, scanned, req)
    net = (req.mass_after_g - req.mass_before_g
           if req.mass_before_g is not None and req.mass_after_g is not None else None)
    if what != "IN":                                   # also something heavier than the scanned item (30 Dec 2026)
        return _not_as_scanned(db, device, a, scanned, net, (what, extra_taken, also_back))
    a.status, a.holder_id, a.checked_out_at = AssetStatus.AVAILABLE, None, None
    verdict = None
    if holder:
        tx = _tx(db, a, holder, "RETURN", device, session.booking_id if session else None)
        put_in = (req.mass_after_g - req.mass_before_g
                  if req.mass_before_g is not None and req.mass_after_g is not None else None)
        # One lid opening = one person (owner 2026-11-29): what else went in or came out is booked to the same person.
        if put_in is not None:                          # the return itself, without the other items
            put_in = put_in + sum(x.unit_mass_g for x in extra_taken) - sum(x.unit_mass_g for x in also_back)
        # AUD-12: weigh what went in. Only a return with nothing else in it teaches the stored mass.
        verdict = _weight(db, returned, device, tx, put_in, "RETURN", learn=not (extra_taken or also_back))
        for x in also_back:
            x.status, x.holder_id, x.checked_out_at = AssetStatus.AVAILABLE, None, None
            xt = _tx(db, x, holder, "RETURN", device, session.booking_id if session else None)
            xt.weight_check, xt.mass_delta_g = "MATCH", x.unit_mass_g
            log_event(db, EventType.ASSET_RETURN, lab_id=x.lab_id, user_id=holder,
                      message=f"{x.name} returned to the smart bin together with {returned.name}")
            notify(db, [holder], "BIN_RETURN", f"Returned: {x.name}",
                   body=f"{x.name} went in together with {returned.name}. Thank you.", link=f"/labs/{a.lab_id}")
            notify(db, staff_ids(db), "BIN_RETURN", f"{x.name} returned",
                   body=f"{x.name} ({x.asset_tag}) went in together with {returned.name}, +{x.unit_mass_g:.1f} g",
                   link="/admin/equipment?tab=reusables", exclude=holder)
        if extra_taken:
            _book_taken(db, device, a.lab_id, holder, extra_taken, session, f"returned {returned.name}")
    log_event(db, EventType.ASSET_RETURN, lab_id=a.lab_id, user_id=holder,
              message=f"{returned.name} returned to the smart bin"
                      + ("" if req.lid_closed else " - lid did not close")
                      + (" - weight does not match" if verdict == "MISMATCH" else ""))
    if holder:
        notify(db, [holder], "BIN_RETURN", f"Returned: {returned.name}",
               body=f"{returned.name} is back in the smart bin" + (f", {change_g(put_in)}" if put_in is not None else "") + ". Thank you."
                    + ("" if verdict != "MISMATCH" else " The weight did not match - staff will check."),
               link=f"/labs/{a.lab_id}")
    who = db.get(User, holder) if holder else None
    notify(db, staff_ids(db), "BIN_RETURN", f"{returned.name} returned",
           body=f"{who.full_name if who else 'Someone'} returned {returned.name} ({returned.asset_tag})"
                + (f", {change_g(put_in)}" if holder and put_in is not None else ""),
           link="/admin/equipment?tab=reusables", exclude=holder)
    _changed(device, net, f"{_names([returned, *also_back])} returned" + (f", {_names(extra_taken)} taken" if extra_taken else ""))
    db.commit()
    if extra_taken and req.lid_closed:
        return {"recorded": True, "lcd1": "NOT AS SCANNED", "lcd2": f"{len(extra_taken)} TAKEN {change_g(net)}"[:16], "weight_check": verdict}
    return {"recorded": True, "lcd1": _short([returned, *also_back]),
            "lcd2": "CLOSE THE LID" if not req.lid_closed
            else "RETURN RECORDED" if net is None
            else f"{change_g(net)} CHECK"[:16] if verdict == "MISMATCH"
            else f"{1 + len(also_back)} BACK {change_g(net)}"[:16] if also_back else f"{change_g(net)} IS BACK"[:16],
            "weight_check": verdict}


def _count(items: list, what: str) -> str:
    """'1 ITEM TAKEN' / '2 ITEMS BACK' - fits the display's 16 characters."""
    return f"{len(items)} ITEM{'S' if len(items) != 1 else ''} {what}"[:16]


def _explain(db: Session, loan: Asset, scanned: Asset, req: CompleteReport) -> tuple[str, list, list]:
    """explain_scan with the bin's list. loan: the open loan this scan would close (another, equal item after a swap:
    then that one is really inside and the scanned one is not)."""
    if scanned.unit_mass_g is None or req.mass_before_g is None or req.mass_after_g is None:
        return "IN", [], []
    items = db.scalars(select(Asset).where(Asset.lab_id == loan.lab_id, Asset.bin_item.is_(True),
                                           Asset.id != scanned.id).order_by(Asset.id)).all()
    inside = [x for x in items if x.status == AssetStatus.AVAILABLE or x.id == loan.id]
    out = [x for x in items if x.status == AssetStatus.CHECKED_OUT and x.id != loan.id]
    mates = [x for x in out if loan.holder_id is not None and x.holder_id == loan.holder_id]
    return explain_scan(scanned, inside, mates, req.mass_after_g - req.mass_before_g, req.mass_before_g, out)


def _book_taken(db: Session, device: Device, lab_id: int, holder: int, items: list, session, did: str) -> None:
    """Items that came out while someone was at the bin for something else: checked out to that person, staff told."""
    now = datetime.now(timezone.utc)
    who = db.get(User, holder)
    for x in items:
        x.status, x.holder_id, x.checked_out_at = AssetStatus.CHECKED_OUT, holder, now
        xt = _tx(db, x, holder, "CHECKOUT", device, session.booking_id if session else None)
        xt.weight_check, xt.mass_delta_g = "MATCH", -x.unit_mass_g
    names = ", ".join(f"{x.name} ({x.unit_mass_g:.0f} g)" for x in items)
    detail = (f"{who.full_name if who else 'The holder'} {did} and, with the lid still open, took {names} at "
              f"{_hhmm(now)}. Recorded as checked out to them.")
    db.add(Alert(lab_id=lab_id, device_id=device.id, severity=AlertSeverity.WARNING,
                 title="Smart bin: item taken during a return", detail=detail))
    db.add(AuditLog(actor_user_id=holder, action="BIN_TAKEN_DURING_RETURN", entity_type="device",
                    entity_id=str(device.id), detail={"taken": [x.id for x in items]}))
    notify(db, staff_ids(db), "BIN_CHECKOUT", "Smart bin: item taken during a return", body=detail,
           link="/admin/equipment?tab=reusables", exclude=holder, severity="warning")
    notify(db, [holder], "BIN_CHECKOUT", f"Recorded: {names}",
           body=f"You {did} and took {names}. Scan its tag at the bin to return it.",
           link=f"/labs/{lab_id}", severity="warning")


def _check_the_bin(db: Session, device: Device, scanned: Asset, net: float, holder: Optional[int]) -> dict:
    """The weight changed in a way that names no item for sure: book nothing, ask staff to look."""
    last = (device.component_state or {}).get("weight_g")               # _set_weight has stored the total after it
    m = what_moved(db, device, net, last - net if isinstance(last, (int, float)) else None, prefer=[scanned.id])
    fits = _names(m.items) if m and m.sure and not m.options else ""
    if m and m.options:
        fits = ", or ".join(_names(o) for o in m.options[:2])
    near = "" if m is None or m.sure else f"The closest match is {_names(m.items)} ({m.off:.1f} g off). " if m.items else f"{NOT_LISTED[0].upper()}{NOT_LISTED[1:]}. "
    detail = (f"{scanned.name} was scanned, but the bin's weight changed by {net:+.1f} g, which does not fit it. "
              + (f"By weight it was probably {_move_text(m) if not m.options else fits}. " if fits else near)
              + "Nothing was booked. Look inside the bin and compare it with the list.")
    db.add(Alert(lab_id=scanned.lab_id, device_id=device.id, severity=AlertSeverity.WARNING,
                 title=f"Smart bin: check the bin ({scanned.asset_tag})"[:128], detail=detail))
    db.add(AuditLog(actor_user_id=None, action="BIN_UNCLEAR", entity_type="asset", entity_id=str(scanned.id),
                    detail={"net_g": round(net, 1), "holder": holder}))
    notify(db, staff_ids(db), "SECURITY_EVENT", "Smart bin: check the bin", body=detail,
           link="/admin/equipment?tab=reusables", severity="warning", exclude=holder)
    if holder:
        notify(db, [holder], "BIN_RETURN", f"Not returned: {scanned.name}",
               body=detail + f" {scanned.name} is still recorded as taken by you: scan it again and put only it in.",
               link=f"/labs/{scanned.lab_id}", severity="warning")
    _changed(device, net, f"{scanned.name} scanned, but by weight {_move_text(m)}" if fits and not m.options
             else f"{scanned.name} scanned, but the weight does not fit it" + (f"; probably {fits}" if fits else ""))
    db.commit()
    return {"recorded": False, "lcd1": _move_lcd(m) if m else "CHECK THE BIN", "moved": True, "weight_check": "MISMATCH",
            "lcd2": f"{change_g(net)} {'TAKEN' if net < 0 else 'PUT IN'}"[:16]}


def _not_as_scanned(db: Session, device: Device, loan: Asset, scanned: Asset, net: float,
                    what: tuple[str, list, list]) -> dict:
    """The scanned item did not go in (or nobody can tell): its loan stays open."""
    verdict, taken, _ = what
    holder = loan.holder_id
    if verdict in ("OTHER", "UNCLEAR") or (taken and not holder):
        return _check_the_bin(db, device, scanned, net, holder)
    detail = f"{scanned.name} was scanned for return, but it did not go into the bin. It is still out. The bin's weight changed by {change_g(net)}."
    db.add(Alert(lab_id=loan.lab_id, device_id=device.id, severity=AlertSeverity.WARNING,
                 title=f"Smart bin: {scanned.asset_tag} scanned but not put back"[:128], detail=detail))
    db.add(AuditLog(actor_user_id=None, action="BIN_NOT_PUT_BACK", entity_type="asset", entity_id=str(scanned.id),
                    detail={"net_g": round(net, 1), "loan": loan.id, "holder": holder}))
    if holder:
        notify(db, [holder], "BIN_RETURN", f"Not returned: {scanned.name}",
               body=detail + " Scan it again and put it in.", link=f"/labs/{loan.lab_id}", severity="warning")
    notify(db, staff_ids(db), "BIN_RETURN", f"{scanned.name} scanned but not put back", body=detail,
           link="/admin/equipment?tab=reusables", severity="warning", exclude=holder)
    if taken:
        _book_taken(db, device, loan.lab_id, holder, taken, _inside(db, holder, loan.lab_id),
                    f"scanned {scanned.name} without putting it in")
    _changed(device, net, f"{scanned.name} not returned" + (f", {_names(taken)} taken" if taken else ""))
    db.commit()
    return {"recorded": False, "lcd1": "NOT PUT BACK", "lcd2": f"{len(taken)} TAKEN {change_g(net)}"[:16] if taken else "SCAN IT AGAIN",
            "weight_check": "MISMATCH"}


# ----------------------------------------------- checkout by weight ---
class CheckoutCompleteReport(BaseModel):
    device_uid: str = Field(max_length=64)
    command_id: int
    lid_opened: bool
    lid_closed: bool
    mass_before_g: Optional[float] = Field(default=None, ge=-10000, le=10000)
    mass_after_g: Optional[float] = Field(default=None, ge=-10000, le=10000)
    cycle_id: Optional[str] = Field(default=None, max_length=32)


def _checkout_complete_impl(req: CheckoutCompleteReport, db: Session = Depends(get_db),
                      identity: str = Depends(require_device)):
    """After OPEN_LID for a checkout: the bin weighed before and after.
    About one item less = the selected item is CHECKED_OUT to the person."""
    device_scope(identity, req.device_uid)
    device = get_device(db, req.device_uid)
    c = db.get(DeviceCommand, req.command_id, with_for_update=True)   # Audit AUD-16: a retry waits, then sees DONE
    if device is None or c is None or c.device_id != device.id or c.command != OPEN_LID:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown device or request")
    args = c.args or {}
    a = db.get(Asset, args.get("asset_id"))
    user_id = args.get("user_id")
    if a is None or user_id is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown item")
    now = datetime.now(timezone.utc)
    if req.mass_before_g is None and req.mass_after_g is not None:          # not settled before the lid opened: the last known total
        last = (device.component_state or {}).get("weight_g")
        if isinstance(last, (int, float)):
            req = req.model_copy(update={"mass_before_g": float(last)})
    _unweighed.pop(req.device_uid, None)
    taken = (req.mass_before_g - req.mass_after_g
             if req.mass_before_g is not None and req.mass_after_g is not None else None)

    def fail(msg: str, lcd2: str):
        c.status, c.completed_at, c.message = "FAILED", now, msg
        cmds.publish_later(db, c)
        notify(db, [user_id], "BIN_CHECKOUT", f"Not taken: {a.name}", body=msg,
               link=f"/labs/{a.lab_id}", severity="warning")
        _changed(device, None if taken is None else -taken, f"{a.name} not taken")
        db.commit()
        cmds.flush_published(db)
        return {"recorded": False, "lcd1": a.name[:16], "lcd2": lcd2}

    if c.status not in cmds.ACTIVE:
        return {"recorded": False, "lcd1": a.name[:16], "lcd2": "REQUEST EXPIRED"}
    if not req.lid_opened:
        return fail("The bin lid did not open.", "LID DID NOT OPEN")
    if a.status != AssetStatus.AVAILABLE:
        return fail(f"{a.name} is {a.status.value.lower()}.", "NOT AVAILABLE")
    if taken is not None and taken < MIN_ITEM_G:
        return fail("The bin's weight did not drop - nothing was taken.", "NOTHING TAKEN")

    # Several items picked (staff, one lid opening): how many came out is read
    # from the weight; only that many are recorded (identical items).
    chosen = [x for x in (db.get(Asset, i) for i in (args.get("asset_ids") or [a.id]))
              if x is not None and x.status == AssetStatus.AVAILABLE]
    k = len(chosen)
    mixed = len({kind_name(x.name) for x in chosen}) > 1
    if k > 1 and taken is not None and not mixed and a.unit_mass_g:
        k = max(1, min(k, round(taken / a.unit_mass_g)))     # identical items: how many came out
    elif k > 1 and taken is not None and mixed:
        # 2026-11-30 (owner ticked ESP32 + mini breadboard + breadboard): different items - which of the TICKED
        # ones came out is the subset whose masses add up to the drop; if none fits, the bin-wide search below runs.
        sub = best_subset(chosen, taken, max_k=len(chosen))
        if sub:
            chosen, k = sub, len(sub)
    _set_weight(device, req.mass_after_g)
    # 2026-11-29 (owner): asked for one thing, took another (or several)? If the grams that came out do not fit the
    # chosen item(s) but fit other item(s) in the bin, record what the WEIGHT says was taken, against this person.
    swapped_note, fits_chosen = "", False
    if taken is not None and taken >= MIN_ITEM_G:
        fits_chosen = all(x.unit_mass_g is None for x in chosen[:k]) or \
            weight_check(sum(x.unit_mass_g or 0 for x in chosen[:k]), taken) == "MATCH"
        pool = db.scalars(select(Asset).where(Asset.lab_id == a.lab_id, Asset.bin_item.is_(True),
                                              Asset.status == AssetStatus.AVAILABLE).order_by(Asset.id)).all()
        closer = closer_fit(chosen[:k], pool, taken) if fits_chosen else []
        if not fits_chosen or closer:
            held = held_now(db, device, req.mass_before_g)[1]
            actual = closer or best_subset([x for x in pool if x.id in held], taken) or best_subset(pool, taken)
            if actual:
                asked = ", ".join(x.name for x in chosen[:k])
                got = ", ".join(f"{x.name} ({x.unit_mass_g:.0f} g)" for x in actual)
                swapped_note = f"Asked for {asked}, but {taken:.1f} g came out = {got}."
                chosen, k = actual, len(actual)
    picked = len(args.get("asset_ids") or [a.id])
    # 2026-12-30: different items taken together, and their masses add up to the drop: each is booked at its own mass.
    # The average of an ESP32 and a breadboard fits neither, which gave a false "weight does not match" alert.
    own_mass = (not swapped_note and taken is not None and k > 1 and fits_chosen
                and len({kind_name(x.name) for x in chosen[:k]}) > 1 and all(x.unit_mass_g is not None for x in chosen[:k]))
    verdict = "NO_SCALE"
    for x in chosen[:k]:
        x.status, x.holder_id, x.checked_out_at = AssetStatus.CHECKED_OUT, user_id, now
        tx = _tx(db, x, user_id, "CHECKOUT", device, args.get("booking_id"))
        if swapped_note or own_mass:  # 2026-11-30: the weight already named these items - book each at its own mass
            tx.weight_check, tx.mass_delta_g = "MATCH", (-x.unit_mass_g if x.unit_mass_g is not None else None)
            verdict = "MATCH"
            continue
        # several identical items share the drop evenly; only a one-item weighing teaches the stored mass
        v = _weight(db, x, device, tx, None if taken is None else taken / k, "CHECKOUT", learn=(k == 1))
        verdict = "MISMATCH" if v == "MISMATCH" else v
    who = db.get(User, user_id)
    if swapped_note:
        taken_names = ", ".join(x.name for x in chosen[:k])
        detail = (f"{swapped_note} Recorded: {who.full_name if who else 'user ' + str(user_id)} took {taken_names} "
                  f"at {_hhmm(now)}.")
        db.add(Alert(lab_id=a.lab_id, device_id=device.id, severity=AlertSeverity.WARNING,
                     title=f"Smart bin: other item taken than requested"[:128], detail=detail))
        db.add(AuditLog(actor_user_id=user_id, action="BIN_TAKE_OTHER_ITEM", entity_type="device",
                        entity_id=str(device.id), detail={"command_id": c.id, "taken_g": round(taken, 1),
                                                          "asked": args.get("asset_ids") or [a.id],
                                                          "recorded": [x.id for x in chosen[:k]]}))
        notify(db, staff_ids(db), "SECURITY_EVENT", "Smart bin: other item taken than requested", body=detail,
               link="/admin/equipment?tab=reusables", severity="warning")
        notify(db, [user_id], "BIN_CHECKOUT", f"Recorded: {taken_names}",
               body=f"{swapped_note} It is recorded as taken by you. Scan its tag at the bin to return it.",
               link=f"/labs/{a.lab_id}", severity="warning")
        a = chosen[0]
        verdict = "MATCH"
    log_event(db, EventType.ASSET_CHECKOUT, lab_id=a.lab_id, user_id=user_id,
              message=f"{a.name} taken from the smart bin"
                      + (" - weight does not match" if verdict == "MISMATCH" else "")
                      + (f" ({swapped_note})" if swapped_note else ""))
    c.status, c.step, c.completed_at = "DONE", "WEIGHT_CONFIRMED", now
    kind = kind_name(a.name)
    mixed_taken = len({kind_name(x.name) for x in chosen[:k]}) > 1
    if mixed_taken:                                                # different things: name them
        kind = ", ".join(x.name for x in chosen[:k])
        c.message = f"{k} of {picked} taken: {kind}"
    else:
        c.message = f"{k} of {picked} {kind.lower()}s taken" if picked > 1 else f"{kind} taken"
    if swapped_note:                                               # 2026-12-29 (owner): never call this take fine
        c.message = (f"Not as requested: asked for {asked}, took {', '.join(x.name for x in chosen[:k])}")[:220]
    c.message += f" (-{taken:.1f} g)" if taken is not None else " - not weighed, check what was taken"
    c.message = c.message[:255]                                    # the column holds 255 characters
    if taken is None:
        # 2026-12-29 bench: the scale did not settle in time, the asked item was booked and nobody was told that the
        # weight had not been checked - extra items could leave unseen.
        db.add(Alert(lab_id=a.lab_id, device_id=device.id, severity=AlertSeverity.WARNING,
                     title="Smart bin: take not weighed",
                     detail=(f"{who.full_name if who else 'Someone'} asked for {', '.join(x.name for x in chosen[:k])} at "
                             f"{_hhmm(now)}. The scale did not settle, so what was taken is not checked. "
                             "Compare the bin's contents with the list.")))
        _unweighed[device.device_uid] = (time.monotonic(), user_id, [x.id for x in chosen[:k]])      # checked as soon as the scale is still
    cmds.publish_later(db, c)
    many = kind if mixed_taken else (f"{k} {kind.lower()}s" if k > 1 else f"a {kind.lower()}")
    fewer = f" {picked} were asked for." if k < picked else ""
    if not swapped_note:                                           # that case has told everybody above already
        notify(db, [user_id], "BIN_CHECKOUT", f"Taken: {kind}" if mixed_taken or k == 1 else f"Taken: {k} x {kind}",
               body=f"You took {many} from the smart bin" + (f", {change_g(-taken)}." if taken is not None else ".")
                    + f"{fewer} Scan each tag at the bin to return it.",
               link=f"/labs/{a.lab_id}")
        notify(db, staff_ids(db), "BIN_CHECKOUT", f"{kind} taken" if mixed_taken or k == 1 else f"{k} x {kind} taken",
               body=f"{who.full_name if who else 'Someone'} took {many} from the smart bin"
                    + (f", {change_g(-taken)}." if taken is not None else ". It was not weighed: check what was taken.") + fewer,
               link="/admin/equipment?tab=reusables", exclude=user_id)
    db.commit()
    cmds.flush_published(db)
    # The bin's display (16 characters a line): ENJOY! only when exactly the requested item(s) came out.
    if swapped_note:
        lcd1, lcd2 = f"TOOK {k}, ASKED {picked}" if k > picked else "OTHER ITEM TAKEN", f"{change_g(-taken)} WRONG"
    elif k < picked and taken is not None and verdict != "MISMATCH":
        lcd1, lcd2 = f"TOOK {k}, ASKED {picked}", f"{change_g(-taken)} WRONG"
    else:
        lcd1 = kind[:16]
        lcd2 = "SCALE NOT READY" if taken is None else f"{change_g(-taken)} " + ("CHECK" if verdict == "MISMATCH" else "ENJOY!")
    _forget_by_hand(device, [x.id for x in chosen[:k]])
    if taken is not None:
        _remember(device, taken=chosen[:k])
    _changed(device, None if taken is None else -taken, f"{_names(chosen[:k])} taken" + (" (not as requested)" if swapped_note or k < picked else ""))
    return {"recorded": True, "lcd1": lcd1, "lcd2": lcd2[:16], "weight_check": verdict}


class WeightChangeReport(BaseModel):
    device_uid: str = Field(max_length=64)
    delta_g: float = Field(ge=-10000, le=10000)
    mass_g: Optional[float] = Field(default=None, ge=-10000, le=10000)
    in_request: bool = False             # bin 0.13: a step while the lid is open for a request (shown only)


def _late_check(db: Session, device: Device, grams: float) -> Optional[dict]:
    """The scale came to rest only after a take was booked: compare now. None = there is no such take."""
    p = _unweighed.pop(device.device_uid, None)
    if p is None or time.monotonic() - p[0] > UNWEIGHED_S or grams >= 0:
        return None
    asked = [x for x in (db.get(Asset, i) for i in p[2]) if x is not None]
    if not asked or any(x.unit_mass_g is None for x in asked):
        return None
    pool = _listed(db, device.lab_id, AssetStatus.AVAILABLE)
    want, took = sum(x.unit_mass_g for x in asked), -grams
    if weight_check(want, took) == "MATCH" and not closer_fit(asked, [*asked, *pool], took):
        _changed(device, grams, f"{_names(asked)} taken, weight checked")
        db.commit()
        return {"alerted": False, "lcd1": _short(asked), "lcd2": f"{change_g(grams)} ENJOY!"[:16]}
    more = items_by_weight(pool, took - want) if took > want else []
    real = [*asked, *more] if more else items_by_weight([*asked, *pool], took)
    who = db.get(User, p[1])
    detail = (f"{who.full_name if who else 'Someone'} asked for {_names(asked)}; the scale settled late and shows {change_g(grams)}"
              + (f", by weight {_names(real)}." if real else ", which does not fit.") + " Only the requested item is booked: check the bin.")
    db.add(Alert(lab_id=device.lab_id, device_id=device.id, severity=AlertSeverity.WARNING,
                 title="Smart bin: other item taken than requested", detail=detail))
    notify(db, staff_ids(db), "SECURITY_EVENT", "Smart bin: other item taken than requested", body=detail,
           link="/admin/equipment?tab=reusables", severity="warning")
    _changed(device, grams, f"{_names(real) or 'something else'} taken (not as requested)")
    db.commit()
    return {"alerted": True, "lcd1": f"TOOK {len(real)}, ASKED {len(asked)}" if real and len(real) != len(asked) else "NOT AS ASKED",
            "lcd2": f"{change_g(grams)} WRONG"[:16]}


def _weight_change_impl(req: WeightChangeReport, db: Session = Depends(get_db),
                  identity: str = Depends(require_device)):
    """A settled weight change with no request running: nobody explained it."""
    device_scope(identity, req.device_uid)
    device = get_device(db, req.device_uid)
    if device is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown device")
    if req.mass_g is not None:                        # keep the latest total (reconcile / out by weight)
        device.component_state = {**(device.component_state or {}), "weight_g": round(req.mass_g, 1)}
        device.last_seen_at = datetime.now(timezone.utc)
        db.commit()
    if abs(req.delta_g) < MIN_ITEM_G:
        return {"alerted": False}
    before = None if req.mass_g is None else req.mass_g - req.delta_g
    if req.in_request:                                # somebody is at the bin with a request: show the step, no alarm
        m = what_moved(db, device, req.delta_g, before, keep=False)
        _changed(device, req.delta_g, f"{_move_text(m) if m else 'something ' + ('out' if req.delta_g < 0 else 'in')}, the bin is still open")
        return {"alerted": False}
    pending = _unweighed.get(device.device_uid)
    m = what_moved(db, device, req.delta_g, before, prefer=pending[2] if pending else ())
    late = _late_check(db, device, req.delta_g)
    if late is not None:
        return late
    h = _by_hand.get(device.device_uid)
    if m is not None and req.delta_g > 0:
        everything = h is not None and _all_back(db, device, req.mass_g)
        if everything:                                # the total is right again: every listed item is inside
            _remember(device, added=_listed(db, device.lab_id, AssetStatus.AVAILABLE))
        named = m.sure and not m.options and not m.taken and not (h or {}).get("maybe")
        clear = m.sure and not m.options and not m.taken and all(x.status == AssetStatus.AVAILABLE for x in m.added)
        if everything or clear:                       # what had been taken by hand is in the bin again
            return _put_back(db, device, m.added if clear and (named or not everything) else [], req.delta_g, everything)
    opts = m.options if m else []
    if opts:                                          # several answers: say how many and which ones it can be
        n = len(opts[0])
        fits = f"{n} item{'s' if n > 1 else ''}"
        guess = " - by weight probably " + ", or ".join(_names(o) for o in opts[:3])
    elif m and not m.items:
        fits, guess = "", f" - {NOT_LISTED}"
    elif m:
        fits = _names(m.items) if m.sure else f"{_names(m.items)}?"
        guess = f" - by weight probably {_move_text(m)}" if m.sure else \
            f" - the closest match is {_names(m.items)} ({sum(x.unit_mass_g for x in m.items):.1f} g, {m.off:.1f} g off)"
    else:
        fits, guess = "", " - no item of the bin has a known weight"
    what = "exchanged" if m and m.taken and m.added else "removed" if req.delta_g < 0 else "added"
    title = f"Smart bin: {fits or f'{abs(req.delta_g):.1f} g'} {what} without a request"
    detail = f"The bin's weight changed by {req.delta_g:+.1f} g with no checkout or return{guess}."
    loans = [x for x in (m.added if m and m.sure and not opts else []) if x.status == AssetStatus.CHECKED_OUT]
    if loans:                                         # weight alone books nothing on a person
        detail += f" {_names(loans)} {'is' if len(loans) == 1 else 'are'} still listed as taken: scan the tag to book the return."
    alert = Alert(lab_id=device.lab_id, device_id=device.id, severity=AlertSeverity.WARNING,
                  title=title[:128], detail=detail)
    db.add(alert)
    notify(db, staff_ids(db), "SECURITY_EVENT", title[:160], body=detail,
           link="/admin/equipment?tab=reusables", severity="warning")
    db.flush()
    if req.delta_g < 0:
        h = _by_hand.setdefault(device.device_uid, {"items": [], "maybe": [], "alerts": []})
        h["items"] += [x.id for x in (m.taken if m and not opts else [])]
        h["maybe"] += [x.id for o in opts for x in o]
        h["alerts"].append(alert.id)
    if opts:                                          # the page and the alarm name the possibilities
        fits = f"{fits} ({' or '.join(_names(o) for o in opts[:2])})"
    _changed(device, req.delta_g, f"{fits or 'something'} {what} without a request")
    lid = _lid_note(db, device, f"{fits or 'Something'} {'exchanged' if what == 'exchanged' else 'taken' if req.delta_g < 0 else 'put in'} ({change_g(req.delta_g)})")
    db.commit()
    _tell(lid)
    return {"alerted": True, "guess": guess.strip(" -"), "lcd1": _move_lcd(m),
            "lcd2": f"{change_g(req.delta_g)} {'TAKEN' if req.delta_g < 0 else 'PUT IN'}"[:16]}


NOT_LISTED = "no item on the bin's list explains it: it is something else, or an item's stored weight is wrong"


def _move_text(m: Moved) -> str:
    """'Breadboard 1 out' / 'Breadboard 1 out and ESP32 2 in' / 'about ...'."""
    if not m.items:
        return "something that is not on the list"
    parts = [f"{_names(x)} {w}" for x, w in ((m.taken, "out"), (m.added, "in")) if x]
    return ("" if m.sure else "about ") + " and ".join(parts)


def _move_lcd(m: Optional[Moved]) -> str:
    if m is None:
        return "NO REQUEST"
    if m.options:
        n = len(m.options[0])
        return f"{n} ITEM{'S' if n > 1 else ''}"
    if not m.items:
        return "NOT ON THE LIST"
    text = _short(m.items)
    return text if m.sure else f"{text[:15]}?"        # the closest match only


def _put_back(db: Session, device: Device, items: list, grams: float, everything: bool = False) -> dict:
    """Items taken by hand are in the bin again: say so and close their alerts once all of them are back."""
    _forget_by_hand(device, [x.id for x in items])
    h = _by_hand.get(device.device_uid)
    if h and (everything or not _hand_pool(db, device, None)):
        now = datetime.now(timezone.utc)
        for i in h["alerts"]:
            al = db.get(Alert, i)
            if al is not None and not al.is_resolved:
                al.is_resolved, al.resolved_at = True, now
        del _by_hand[device.device_uid]
    names = _names(items) or "everything"
    detail = f"By weight {names} {'is' if len(items) < 2 else 'are'} back in the bin ({change_g(grams)}), without a scan."
    notify(db, staff_ids(db), "BIN_RETURN", f"Smart bin: {names} put back", body=detail, link="/admin/equipment?tab=reusables")
    log_event(db, EventType.ASSET_RETURN, lab_id=device.lab_id, user_id=None, message=f"{names} put back in the smart bin by hand")
    _changed(device, grams, f"{names} put back")
    lid = _lid_note(db, device, f"{names} put back ({change_g(grams)})")
    db.commit()
    _tell(lid)
    return {"alerted": False, "back": names, "lcd1": _short(items) if items else "ALL BACK", "lcd2": f"{change_g(grams)} IS BACK"[:16]}


# ----------------------------------------------- lid opened by hand ---
# Owner, 30 Dec 2026: the bin is closed between requests. A lid opened by hand is an alarm, like the temperature warning,
# until it is closed again.
LID_TITLE = "Smart bin opened by hand"


class LidReport(BaseModel):
    device_uid: str = Field(max_length=64)
    open: bool
    mass_before_g: Optional[float] = Field(default=None, ge=-10000, le=10000)
    mass_g: Optional[float] = Field(default=None, ge=-10000, le=10000)


def _lid_alert(db: Session, device: Device) -> Optional[Alert]:
    return db.scalar(select(Alert).where(Alert.device_id == device.id, Alert.fingerprint == f"bin-lid:{device.id}",
                                         Alert.is_resolved.is_(False)).order_by(Alert.id.desc()).limit(1))


def _lid_message(device: Device, a: Alert, state: str) -> dict:
    return {"type": "env_warning", "state": state, "kind": "bin_open", "lab_id": device.lab_id,
            "lab_code": device.lab.code if device.lab else "", "title": LID_TITLE, "detail": a.detail or "", "value": None,
            "alert_id": a.id, "at": (a.last_seen_at or a.created_at or datetime.now(timezone.utc)).isoformat()}


def _tell(message: Optional[dict]) -> None:
    if message:
        from app.services.environment import publish
        publish([message])


def _lid_note(db: Session, device: Device, text: str) -> Optional[dict]:
    """While the lid is open by hand: write the weight change into the alarm on the screens."""
    a = _lid_alert(db, device)
    if a is None:
        return None
    a.detail = f"{(a.detail or '').strip()} {text}."[-900:]
    return _lid_message(device, a, "raised")


def _lid_impl(req: LidReport, db: Session, identity: str) -> dict:
    from app.services.alert_grouping import raise_or_group
    device_scope(identity, req.device_uid)
    device = get_device(db, req.device_uid)
    if device is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown device")
    now = datetime.now(timezone.utc)
    device.last_seen_at = now
    a = _lid_alert(db, device)
    if req.open:
        if a is None:                                     # a repeat of the same report changes nothing
            detail = f"No request, opened at {_hhmm(now)}. Close the bin."
            a, _ = raise_or_group(db, lab_id=device.lab_id, device_id=device.id, severity=AlertSeverity.WARNING,
                                  title=LID_TITLE, detail=detail, fp=f"bin-lid:{device.id}", now=now)
            a.detail = detail
            db.flush()
            notify(db, staff_ids(db), "BIN_OPENED", LID_TITLE, body=detail, link="/admin/equipment?tab=reusables", severity="warning")
            db.commit()
            _tell(_lid_message(device, a, "raised"))
        return {"alarm": True, "lcd1": "OPENED BY HAND", "lcd2": "CLOSE THE BIN"}
    _set_weight(device, req.mass_g)
    net = req.mass_g - req.mass_before_g if req.mass_g is not None and req.mass_before_g is not None else None
    if net is None:
        text, lcd2 = "closed again", ""
    elif abs(net) < MIN_ITEM_G:
        text, lcd2 = "closed again, nothing is missing", "NOTHING MISSING"
    else:
        gone = _hand_pool(db, device, None) if net < 0 else []
        text = f"closed again, {_names(gone) + ' taken' if gone else 'weight changed'} ({change_g(net)})"
        lcd2 = f"{change_g(net)} {'OUT' if net < 0 else 'IN'}"[:16]
    message = None
    if a is not None:
        a.is_resolved, a.resolved_at = True, now
        message = _lid_message(device, a, "cleared")
        notify(db, staff_ids(db), "BIN_CLOSED", "Smart bin closed", body=f"The bin is {text}.",
               link="/admin/equipment?tab=reusables")
    db.commit()
    _tell(message)
    return {"alarm": False, "lcd1": "BIN CLOSED", "lcd2": lcd2}


def after_heartbeat(db: Session, device: Device, before: dict) -> None:
    """Called after a bin's heartbeat: open pages follow every settled weight, and an alarm whose 'closed' got lost ends."""
    now_ = device.component_state or {}
    w0, w1 = before.get("weight_g"), now_.get("weight_g")
    if w1 is None and w0 is not None and now_.get("hx711") is True:      # only not settled at this moment: keep the last total
        device.component_state = {**now_, "weight_g": w0}
        db.commit()
        w1 = w0
    a = _lid_alert(db, device) if now_.get("lid_closed") is True else None
    if a is not None:
        a.is_resolved, a.resolved_at = True, datetime.now(timezone.utc)
        db.commit()
        _tell(_lid_message(device, a, "cleared"))
    if w1 != w0 or before.get("lid_closed") != now_.get("lid_closed") or before.get("hx711") != now_.get("hx711"):
        _bin_hint(db, device.device_uid, "weight")


# ----------------------------------------------- live hint to open pages ---
log = logging.getLogger("smartlab.bin")
_timings: deque = deque(maxlen=200)   # last bin-event timings of this process (diagnostics/tests); no identifiers

def _bin_hint(db: Session, device_uid: str, kind: str, t_recv_ns: Optional[int] = None) -> None:
    """2026-11-16: after a bin node's report was accepted, tell open pages to refetch (no UID, names or
    weights in the message - GET /reusable/items stays the only source of truth). Best effort.

    Timing (monotonic clock of THIS process only): `acc_ms` = request received -> report accepted (validation, processing
    and the DB commit when the route writes; the weight-change route returns early and writes nothing for a tiny delta),
    measured around the route body; `pub_ms` = time to hand the message to the live socket (enqueue, not delivery).
    `eid` ties the push to the browser's own receive/render marks. No device clock is involved."""
    try:
        device = get_device(db, device_uid)
        if device is not None and device.lab_id is not None:
            from app.services.environment import publish
            t_acc = time.perf_counter_ns()
            eid = uuid.uuid4().hex[:12]
            msg = {"type": "reusable_update", "lab_id": device.lab_id, "kind": kind, "eid": eid}
            if t_recv_ns is not None:
                msg["acc_ms"] = round((t_acc - t_recv_ns) / 1e6, 3)
            publish([msg])
            pub_ms = round((time.perf_counter_ns() - t_acc) / 1e6, 3)
            _timings.append({"eid": eid, "kind": kind, "acc_ms": msg.get("acc_ms"), "pub_ms": pub_ms})
            log.info("bin_event eid=%s kind=%s acc_ms=%s pub_ms=%s", eid, kind, msg.get("acc_ms"), pub_ms)
    except Exception:
        pass


@router.post("/scan", tags=["devices"])
def scan(req: ScanReport, db: Session = Depends(get_db), identity: str = Depends(require_device)):
    """A tag at the bin. Replies with what the node does and shows."""
    t0 = time.perf_counter_ns()
    out = _scan_impl(req, db, identity)
    _bin_hint(db, req.device_uid, "scan", t0)
    return out


@router.post("/complete", tags=["devices"])
def complete_return(req: CompleteReport, db: Session = Depends(get_db), identity: str = Depends(require_device)):
    """After OPEN_FOR_RETURN: the lid cycle finished. The return is recorded only when the lid really opened."""
    t0 = time.perf_counter_ns()
    device_scope(identity, req.device_uid)
    out = _once(req, lambda: _complete_impl(req, db, identity))
    _bin_hint(db, req.device_uid, "complete", t0)
    return out


@router.post("/checkout-complete", tags=["devices"])
def checkout_complete(req: CheckoutCompleteReport, db: Session = Depends(get_db),
                      identity: str = Depends(require_device)):
    """After OPEN_LID for a checkout: the bin weighed before and after."""
    t0 = time.perf_counter_ns()
    device_scope(identity, req.device_uid)
    out = _once(req, lambda: _checkout_complete_impl(req, db, identity))
    _bin_hint(db, req.device_uid, "checkout", t0)
    return out


@router.get("/lid-alarms")
def lid_alarms(db: Session = Depends(get_db), _: User = Depends(require_staff)):
    """Bins that are open by hand right now (a page opened later shows the alarm too)."""
    now = datetime.now(timezone.utc)
    rows = db.scalars(select(Alert).where(Alert.fingerprint.like("bin-lid:%"), Alert.is_resolved.is_(False))).all()
    pairs = [(db.get(Device, a.device_id), a) for a in rows if a.device_id is not None]
    return [_lid_message(d, a, "raised") for d, a in pairs if d is not None and is_fresh(d, now)]


@router.post("/lid", tags=["devices"])
def lid_by_hand(req: LidReport, db: Session = Depends(get_db), identity: str = Depends(require_device)):
    """The bin's lid was opened, or closed again, without a request."""
    out = _lid_impl(req, db, identity)
    _bin_hint(db, req.device_uid, "weight")
    return out


@router.post("/weight-change", tags=["devices"])
def weight_change(req: WeightChangeReport, db: Session = Depends(get_db), identity: str = Depends(require_device)):
    """A settled weight change with no request running: nobody explained it."""
    t0 = time.perf_counter_ns()
    out = _weight_change_impl(req, db, identity)
    _bin_hint(db, req.device_uid, "weight", t0)
    return out
