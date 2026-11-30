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
    tol = max(TOLERANCE_G, TOLERANCE_FRACTION * grams)       # Gemini AUD-14: the same 15 % as weight_check
    best, best_err = [], None
    for k in range(1, min(len(known), max_k) + 1):
        for combo in combinations(known, k):
            err = abs(sum(a.unit_mass_g for a in combo) - grams)
            # the closest fit wins; a set with more items must be clearly (>1 g) closer to beat a smaller one
            if err <= tol and (best_err is None or err < best_err - (1.0 if k > len(best) else 0.0)):
                best, best_err = list(combo), err
    return best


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
    # Gemini 23 Nov (B-03): the row is locked so two returns cannot both close the same loan.
    # Gemini AUD-12 (30 Nov): since the take is decided by weight, a loan of a DIFFERENT kind with both masses known
    # would already have been recorded as the right item - so only a same-kind loan, or one whose masses could not be
    # compared, may be closed by this item (picked the Arduino, took the breadboard, masses unknown: still a swap).
    for cand in db.scalars(select(Asset).where(
            Asset.lab_id == a.lab_id, Asset.bin_item.is_(True), Asset.id != a.id,
            Asset.status == AssetStatus.CHECKED_OUT).order_by(Asset.checked_out_at).with_for_update()).all():
        # Gemini AUD-11 (30 Nov): an item registered AFTER the loan began cannot be the one that was taken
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
    known = [a for a in inside if a.unit_mass_g is not None]
    expected = round(sum(a.unit_mass_g for a in known), 1)
    _, _, gone = out_by_weight(db, lab_id)
    out = {"out_by_weight": [{"asset_id": a.id, "asset_tag": a.asset_tag, "name": a.name, "mass_g": a.unit_mass_g}
                             for a in gone],
           "weight_g": w, "expected_g": expected, "unknown_mass": [a.asset_tag for a in inside if a.unit_mass_g is None],
           "missing_g": None, "extra_g": None, "candidates": [],
           "online": bool(node and is_fresh(node, datetime.now(timezone.utc)))}
    if not isinstance(w, (int, float)):
        return out
    gap = round(expected - w, 1)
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


class CompleteReport(BaseModel):
    device_uid: str = Field(max_length=64)
    nfc_uid: str = Field(min_length=4, max_length=32)
    lid_opened: bool
    lid_closed: bool
    # Load cell, before the lid opened and after it closed (None = not weighed).
    mass_before_g: Optional[float] = Field(default=None, ge=-10000, le=10000)
    mass_after_g: Optional[float] = Field(default=None, ge=-10000, le=10000)


def _complete_impl(req: CompleteReport, db: Session = Depends(get_db),
                    identity: str = Depends(require_device)):
    """After OPEN_FOR_RETURN: the lid cycle finished. The return is recorded
    only if the lid opened (the item could go in) - it is never assumed."""
    device_scope(identity, req.device_uid)
    device = get_device(db, req.device_uid)
    a = db.scalar(select(Asset).where(Asset.nfc_uid == norm_uid(req.nfc_uid)).with_for_update())   # B-03
    if device is None or a is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown device or item")
    scanned = returned = a
    _set_weight(device, req.mass_after_g)              # Gemini AUD-13: before any early return
    if _swapped_for(db, a) is None and _never_in_bin(db, a):
        if not req.lid_opened:
            return {"recorded": False, "lcd1": "LID DID NOT OPEN", "lcd2": "CALL STAFF"}
        put_in = (req.mass_after_g - req.mass_before_g
                  if req.mass_before_g is not None and req.mass_after_g is not None else None)
        if put_in is not None and put_in >= MIN_ITEM_G:
            a.unit_mass_g = round(put_in, 1)
        a.bin_item = True
        db.add(AuditLog(actor_user_id=None, action="BIN_ITEM_PLACED", entity_type="asset", entity_id=str(a.id),
                        detail={"asset_tag": a.asset_tag, "mass_g": a.unit_mass_g, "device": device.device_uid}))
        log_event(db, EventType.ASSET_RETURN, lab_id=a.lab_id, user_id=None,
                  message=f"{a.name} added to the smart bin"
                          + (f" ({a.unit_mass_g:.1f} g learned)" if a.unit_mass_g else " (not weighed)"))
        db.commit()
        return {"recorded": True, "lcd1": a.asset_tag[:16],
                "lcd2": f"ADDED {a.unit_mass_g:.0f} G"[:16] if a.unit_mass_g else "ADDED TO BIN"}
    if a.status != AssetStatus.CHECKED_OUT:
        a = _swapped_for(db, scanned)
        if a is None:
            put_in = (req.mass_after_g - req.mass_before_g
                      if req.mass_before_g is not None and req.mass_after_g is not None else None)
            back = (req.lid_opened and put_in is not None and put_in >= MIN_ITEM_G
                    and (scanned.unit_mass_g is None or weight_check(scanned.unit_mass_g, put_in) == "MATCH"))
            if not back:
                if req.lid_opened and put_in is not None and put_in <= -MIN_ITEM_G:
                    gone = best_subset(db.scalars(select(Asset).where(
                        Asset.lab_id == scanned.lab_id, Asset.bin_item.is_(True),
                        Asset.status == AssetStatus.AVAILABLE)).all(), -put_in)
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
                    db.commit()
                    return {"recorded": False, "lcd1": "ITEM TAKEN?", "lcd2": "STAFF NOTIFIED"}
                return {"recorded": False, "lcd1": scanned.asset_tag[:16], "lcd2": "ALREADY IN"}
            # It had been taken out by hand (weight said so) and is back: recorded, staff told it was missing.
            db.add(AuditLog(actor_user_id=None, action="BIN_ITEM_RECOVERED", entity_type="asset",
                            entity_id=str(scanned.id), detail={"asset_tag": scanned.asset_tag,
                                                               "put_in_g": round(put_in, 1), "device": device.device_uid}))
            log_event(db, EventType.ASSET_RETURN, lab_id=scanned.lab_id, user_id=None,
                      message=f"{scanned.name} put back in the smart bin (it had been taken out without the portal)")
            notify(db, staff_ids(db), "BIN_RETURN", f"{scanned.name} back in the bin",
                   body=f"{scanned.name} had been taken out without the portal; it is back ({put_in:.1f} g).",
                   link="/admin/equipment?tab=reusables")
            db.commit()
            return {"recorded": True, "lcd1": scanned.asset_tag[:16], "lcd2": "RETURN RECORDED"}
        # ultracode B-05 (2026-11-22): a swap closes SOMEONE ELSE's open loan, so it needs proof that an item
        # actually went in - re-scanning a tag that is already in the bin (equal masses) closed Bob's loan before.
        put_in = (req.mass_after_g - req.mass_before_g
                  if req.mass_before_g is not None and req.mass_after_g is not None else None)
        if put_in is None or put_in < MIN_ITEM_G:
            return {"recorded": False, "lcd1": scanned.asset_tag[:16], "lcd2": "ALREADY IN"}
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
    a.status, a.holder_id, a.checked_out_at = AssetStatus.AVAILABLE, None, None
    verdict = None
    extra_taken: list = []
    if holder:
        tx = _tx(db, a, holder, "RETURN", device, session.booking_id if session else None)
        put_in = (req.mass_after_g - req.mass_before_g
                  if req.mass_before_g is not None and req.mass_after_g is not None else None)
        # 2026-11-29 (owner): one lid opening = one person. Net = what went in - what came out. The returned item's
        # mass is known, so  came_out = mass(returned) - net.  If that fits other item(s) in the bin, the same person
        # took them while the lid was open: record those as checked out to them.
        m = returned.unit_mass_g
        if m is not None and put_in is not None and weight_check(m, put_in) == "MISMATCH" and m - put_in >= MIN_ITEM_G + 1:
            pool = db.scalars(select(Asset).where(Asset.lab_id == a.lab_id, Asset.bin_item.is_(True), Asset.id != a.id,
                                                  Asset.id != returned.id, Asset.status == AssetStatus.AVAILABLE)).all()
            extra_taken = best_subset(pool, m - put_in)
        if extra_taken:
            put_in = put_in + sum(x.unit_mass_g for x in extra_taken)   # the return itself, without the take
        verdict = _weight(db, returned, device, tx, put_in, "RETURN")   # AUD-12: weigh what went in
        if extra_taken:
            now_ = datetime.now(timezone.utc)
            who_ = db.get(User, holder)
            for x in extra_taken:
                x.status, x.holder_id, x.checked_out_at = AssetStatus.CHECKED_OUT, holder, now_
                xt = _tx(db, x, holder, "CHECKOUT", device, session.booking_id if session else None)
                xt.weight_check, xt.mass_delta_g = "MATCH", -x.unit_mass_g
            names = ", ".join(f"{x.name} ({x.unit_mass_g:.0f} g)" for x in extra_taken)
            detail = (f"{who_.full_name if who_ else 'The holder'} returned {returned.name} and, with the lid still open, "
                      f"took {names} at {_hhmm(now_)}. Recorded as checked out to them.")
            db.add(Alert(lab_id=a.lab_id, device_id=device.id, severity=AlertSeverity.INFO,
                         title="Smart bin: item taken during a return", detail=detail))
            db.add(AuditLog(actor_user_id=holder, action="BIN_TAKEN_DURING_RETURN", entity_type="asset",
                            entity_id=str(returned.id), detail={"taken": [x.id for x in extra_taken]}))
            notify(db, staff_ids(db), "BIN_CHECKOUT", "Smart bin: item taken during a return", body=detail,
                   link="/admin/equipment?tab=reusables", exclude=holder)
            notify(db, [holder], "BIN_CHECKOUT", f"Recorded: {names}",
                   body=f"You returned {returned.name} and took {names}. Scan its tag at the bin to return it.",
                   link=f"/labs/{a.lab_id}")
    log_event(db, EventType.ASSET_RETURN, lab_id=a.lab_id, user_id=holder,
              message=f"{returned.name} returned to the smart bin"
                      + ("" if req.lid_closed else " - lid did not close")
                      + (" - weight does not match" if verdict == "MISMATCH" else ""))
    if holder:
        notify(db, [holder], "BIN_RETURN", f"Returned: {returned.name}",
               body=f"{returned.name} is back in the smart bin. Thank you."
                    + ("" if verdict != "MISMATCH" else " The weight did not match - staff will check."),
               link=f"/labs/{a.lab_id}")
    who = db.get(User, holder) if holder else None
    notify(db, staff_ids(db), "BIN_RETURN", f"{returned.name} returned",
           body=f"{who.full_name if who else 'Someone'} returned {returned.name} ({returned.asset_tag})"
                + (f", +{put_in:.1f} g" if holder and put_in is not None else ""),
           link="/admin/equipment?tab=reusables", exclude=holder)
    db.commit()
    return {"recorded": True, "lcd1": a.asset_tag[:16],
            "lcd2": "CLOSE THE LID" if not req.lid_closed
            else "CHECK WEIGHT" if verdict == "MISMATCH" else "RETURN RECORDED",
            "weight_check": verdict}


# ----------------------------------------------- checkout by weight ---
class CheckoutCompleteReport(BaseModel):
    device_uid: str = Field(max_length=64)
    command_id: int
    lid_opened: bool
    lid_closed: bool
    mass_before_g: Optional[float] = Field(default=None, ge=-10000, le=10000)
    mass_after_g: Optional[float] = Field(default=None, ge=-10000, le=10000)


def _checkout_complete_impl(req: CheckoutCompleteReport, db: Session = Depends(get_db),
                      identity: str = Depends(require_device)):
    """After OPEN_LID for a checkout: the bin weighed before and after.
    About one item less = the selected item is CHECKED_OUT to the person."""
    device_scope(identity, req.device_uid)
    device = get_device(db, req.device_uid)
    c = db.get(DeviceCommand, req.command_id, with_for_update=True)   # Gemini AUD-16: a retry waits, then sees DONE
    if device is None or c is None or c.device_id != device.id or c.command != OPEN_LID:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown device or request")
    args = c.args or {}
    a = db.get(Asset, args.get("asset_id"))
    user_id = args.get("user_id")
    if a is None or user_id is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown item")
    now = datetime.now(timezone.utc)
    taken = (req.mass_before_g - req.mass_after_g
             if req.mass_before_g is not None and req.mass_after_g is not None else None)

    def fail(msg: str, lcd2: str):
        c.status, c.completed_at, c.message = "FAILED", now, msg
        cmds.publish_later(db, c)
        notify(db, [user_id], "BIN_CHECKOUT", f"Not taken: {a.name}", body=msg,
               link=f"/labs/{a.lab_id}", severity="warning")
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
    swapped_note = ""
    if taken is not None and taken >= MIN_ITEM_G:
        fits_chosen = all(x.unit_mass_g is None for x in chosen[:k]) or \
            weight_check(sum(x.unit_mass_g or 0 for x in chosen[:k]), taken) == "MATCH"
        if not fits_chosen:
            pool = db.scalars(select(Asset).where(Asset.lab_id == a.lab_id, Asset.bin_item.is_(True),
                                                  Asset.status == AssetStatus.AVAILABLE)).all()
            actual = best_subset(pool, taken)
            if actual:
                asked = ", ".join(x.name for x in chosen[:k])
                got = ", ".join(f"{x.name} ({x.unit_mass_g:.0f} g)" for x in actual)
                swapped_note = f"Asked for {asked}, but {taken:.1f} g came out = {got}."
                chosen, k = actual, len(actual)
    picked = len(args.get("asset_ids") or [a.id])
    verdict = "NO_SCALE"
    for x in chosen[:k]:
        x.status, x.holder_id, x.checked_out_at = AssetStatus.CHECKED_OUT, user_id, now
        tx = _tx(db, x, user_id, "CHECKOUT", device, args.get("booking_id"))
        if swapped_note:              # 2026-11-30: the weight already named these items - book each at its own mass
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
    c.message += f" (-{taken:.1f} g)" if taken is not None else ""
    cmds.publish_later(db, c)
    many = kind if mixed_taken else (f"{k} {kind.lower()}s" if k > 1 else f"a {kind.lower()}")
    notify(db, [user_id], "BIN_CHECKOUT", f"Taken: {kind}" if mixed_taken or k == 1 else f"Taken: {k} x {kind}",
           body=f"You took {many} from the smart bin. Scan each tag at the bin to return it.",
           link=f"/labs/{a.lab_id}")
    notify(db, staff_ids(db), "BIN_CHECKOUT", f"{kind} taken",
           body=f"{who.full_name if who else 'Someone'} took {many} from the smart bin"
                + (f", -{taken:.1f} g" if taken is not None else ""),
           link="/admin/equipment?tab=reusables", exclude=user_id)
    db.commit()
    cmds.flush_published(db)
    return {"recorded": True, "lcd1": kind[:16],
            "lcd2": "CHECK WEIGHT" if verdict == "MISMATCH" else "ENJOY!",
            "weight_check": verdict}


class WeightChangeReport(BaseModel):
    device_uid: str = Field(max_length=64)
    delta_g: float = Field(ge=-10000, le=10000)
    mass_g: Optional[float] = Field(default=None, ge=-10000, le=10000)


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
    masses = [m for m in db.scalars(select(Asset.unit_mass_g).where(
        Asset.lab_id == device.lab_id, Asset.bin_item.is_(True), Asset.unit_mass_g.is_not(None))).all()]
    guess = ""
    if masses:
        unit = sum(masses) / len(masses)
        n = round(abs(req.delta_g) / unit)
        if n >= 1:
            guess = f" - about {n} item{'s' if n > 1 else ''} ({unit:.0f} g each)"
    what = "removed" if req.delta_g < 0 else "added"
    title = f"Smart bin: {abs(req.delta_g):.1f} g {what} without a request"
    detail = f"The bin's weight changed by {req.delta_g:+.1f} g with no checkout or return{guess}."
    db.add(Alert(lab_id=device.lab_id, device_id=device.id, severity=AlertSeverity.WARNING,
                 title=title[:128], detail=detail))
    notify(db, staff_ids(db), "SECURITY_EVENT", title[:160], body=detail,
           link="/admin/equipment?tab=reusables", severity="warning")
    db.commit()
    return {"alerted": True, "guess": guess.strip(" -")}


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
    out = _complete_impl(req, db, identity)
    _bin_hint(db, req.device_uid, "complete", t0)
    return out


@router.post("/checkout-complete", tags=["devices"])
def checkout_complete(req: CheckoutCompleteReport, db: Session = Depends(get_db),
                      identity: str = Depends(require_device)):
    """After OPEN_LID for a checkout: the bin weighed before and after."""
    t0 = time.perf_counter_ns()
    out = _checkout_complete_impl(req, db, identity)
    _bin_hint(db, req.device_uid, "checkout", t0)
    return out


@router.post("/weight-change", tags=["devices"])
def weight_change(req: WeightChangeReport, db: Session = Depends(get_db), identity: str = Depends(require_device)):
    """A settled weight change with no request running: nobody explained it."""
    t0 = time.perf_counter_ns()
    out = _weight_change_impl(req, db, identity)
    _bin_hint(db, req.device_uid, "weight", t0)
    return out
