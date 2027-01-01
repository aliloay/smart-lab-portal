"""
Consumable inventory (Robotics Lab, System 3): weighing bins.

The bin node sends the STABLE mass of each bin. Here that becomes:
  * the current stock: mass, and - only once the bin is calibrated - the
    estimated quantity n = round((m - tare) / unit_mass) with an error band
    of +/- noise / unit_mass when the noise has been measured;
  * transactions: a confirmed (two readings agree) net change larger than
    the bin's threshold is a WITHDRAWAL or a REFILL; while the container is
    lifted off the scale nothing is booked. If exactly one person is inside the lab it is
    linked to them and their booking - a correlation, never an accusation;
  * a low-stock alert below the bin's reorder quantity, cleared on refill.

Nothing is estimated from defaults: an uncalibrated bin reports mass only.
"""
from __future__ import annotations

import math
import time
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (AccessSession, Alert, AlertSeverity, Device, InventoryBin, InventoryBinItem,
                        InventoryMeasurement, InventoryTransaction, Lab)
from app.services.devices import is_fresh

# The node reports at least once a minute; five minutes without = stale.
STALE_AFTER = timedelta(minutes=5)
DEFAULT_MIN_CHANGE_G = 1.0


def _utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None \
        else dt.astimezone(timezone.utc)


def threshold_g(b: InventoryBin) -> float:
    if b.min_change_g:
        return b.min_change_g
    return 3 * b.noise_g if b.noise_g else DEFAULT_MIN_CHANGE_G


def calibrated(b: InventoryBin) -> bool:
    return b.tare_g is not None and bool(b.unit_mass_g)


# 2026-11-17 lab (owner: "the number should change rapidly with the weight and settle when it settles"): a LIVE
# count from every reading, shown on the LCD and the card while the weight moves. Display only - stock is still
# booked from clean, agreeing readings (record()). Memory only, per backend process (one uvicorn process).
LIVE: dict[int, tuple[float, int, float]] = {}            # bin id -> (raw mass, live count, time)
LIVE_FRESH_S = 10.0


# What the display and the page say instead of a count (owner 2026-12-30: "it says 0 resistors" with 30 in the container).


def odd_weight(b: InventoryBin, mass: Optional[float]) -> Optional[str]:
    """CONTAINER_OFF: about nothing on the scale. TOO_LIGHT: something is on it, but less than the empty container weighs,
    so the scale is wrong or it is another container. None: the weight can be a count."""
    if mass is None or not lifted(b, mass):
        return None
    return "CONTAINER_OFF" if mass < 0.5 * b.tare_g else "TOO_LIGHT"


def display(b: InventoryBin, mass: float) -> Optional[tuple[str, str]]:
    """Two lines of 16 characters for the bin's display, or None for its normal weight and count."""
    odd = odd_weight(b, mass)
    if odd == "CONTAINER_OFF":
        return "SCALE IS EMPTY", f"{mass if abs(mass) >= 0.05 else 0.0:.1f} g"
    if odd == "TOO_LIGHT":
        return "WEIGHT TOO LOW", f"{mass:.1f} g CHECK"
    return None


def live_count(b: InventoryBin) -> Optional[dict]:
    v = LIVE.get(b.id)
    if v is None or time.time() - v[2] > LIVE_FRESH_S:
        return None
    booked = qty_estimate(b, b.last_mass_g)
    odd = odd_weight(b, v[0])
    return {"qty_live": v[1], "settled": booked is not None and v[1] == booked, "odd_weight": odd,
            "live_mass_g": round(v[0], 1)}


def qty_estimate(b: InventoryBin, mass: Optional[float]) -> Optional[int]:
    if mass is None or not calibrated(b):
        return None
    n = max(0, round((mass - b.tare_g) / b.unit_mass_g))
    return min(n, b.stock_max) if b.stock_max is not None else n


def qty_error(b: InventoryBin) -> Optional[int]:
    """+/- pieces from the measured noise; None until noise is measured."""
    if not b.noise_g or not b.unit_mass_g:
        return None
    return max(1, math.ceil(b.noise_g / b.unit_mass_g))


def attribution(db: Session, lab_id: int):
    """(user_id, booking_id, label) for a stock change happening now."""
    inside = db.scalars(select(AccessSession).where(
        AccessSession.lab_id == lab_id, AccessSession.ended_at.is_(None))).all()
    if len(inside) == 1:
        return inside[0].user_id, inside[0].booking_id, "SINGLE_OCCUPANT"
    return None, None, "MULTIPLE_OCCUPANTS" if inside else "NOBODY_INSIDE"


def _low_key(b: InventoryBin) -> str:
    return f"inv:{b.id}:low"


def _check_reorder(db: Session, b: InventoryBin, qty: Optional[int]) -> None:
    open_alert = db.scalar(select(Alert).where(
        Alert.dedupe_key == _low_key(b), Alert.is_resolved.is_(False)))
    low = qty is not None and b.reorder_qty is not None and qty <= b.reorder_qty
    if low and open_alert is None:
        db.add(Alert(lab_id=b.lab_id, device_id=b.device_id, severity=AlertSeverity.WARNING,
                     title=f"Low stock: {b.item_name} ({b.code})",
                     detail=f"About {qty} left (reorder at {b.reorder_qty}).",
                     dedupe_key=_low_key(b)))
    elif not low and open_alert is not None:
        open_alert.is_resolved = True
        open_alert.resolved_at = datetime.now(timezone.utc)


def _notify_change(db: Session, b: InventoryBin, tx: InventoryTransaction,
                   user_id: Optional[int], label: str) -> None:
    """Staff are told every stock change - what, how much, by whom; the person
    inside (when it is one person) is told what they took or put back."""
    from app.models import User
    from app.services.notifications import notify, staff_ids
    took = tx.kind == "WITHDRAWAL"
    grams = abs(tx.delta_mass_g)
    n = abs(tx.delta_qty_est) if tx.delta_qty_est else None
    after = tx.qty_est_after
    pcs = f"{n} pcs" if n else f"{grams:.2f} g"
    left = (f" · {after} left (was {after + n if took else after - n})"
            if n is not None and after is not None else "")
    who = db.get(User, user_id) if user_id else None
    by = (who.full_name if who else
          "nobody signed in at the door" if label == "NOBODY_INSIDE" else "one of several people inside")
    title = f"{b.item_name}: {pcs} {'taken' if took else 'added'}{left}"
    body = (f"{b.item_name} ({b.code}): {'-' if took else '+'}{grams:.2f} g"
            + (f" = {pcs}" if n else "") + f" - {by}.")
    notify(db, staff_ids(db), "CONSUMABLE_" + tx.kind, title, body=body,
           link="/inventory", severity="info" if who else "warning", exclude=user_id)
    if who:
        notify(db, [who.id], "CONSUMABLE_" + tx.kind,
               f"You {'took' if took else 'put back'} {pcs} of {b.item_name}{left}",
               body=f"The consumables bin recorded {'-' if took else '+'}{grams:.2f} g.", link="/inventory")


def lifted(b: InventoryBin, mass: float) -> bool:
    """The container is off the scale (lighter than the empty container): someone
    is taking from it in their hand. Nothing is booked until it is back."""
    return calibrated(b) and b.tare_g > 0 and mass < b.tare_g - threshold_g(b)


# A reading counts as N pieces only when it sits this close to N (in pieces):
# a value half-way between two counts (load-cell drift, a container still
# settling) is never booked. Measured 2026-10-13 (10k resistors, 1 kg cell):
# zero drift up to ~0.4 pc, removed by ZERO_FROM_LIFT; the rest stays < 0.3 pc.
CLEAN_PC = 0.3
# Single pieces differ a little from the mean piece, and the difference adds up: ten screws measured 5.4 g = 10.3 mean
# screws (bench 2026-12-29), 0.3 pieces off for ten. A change of n pieces may therefore sit PIECE_SPREAD further from a
# whole number for each piece after the first - but only when STEADY_N readings in a row agree, so that a container that
# is still settling is not booked. Changes of one or two pieces keep the strict rule.
PIECE_SPREAD = 0.03
STEADY_N = 4
# While the container is lifted the platform is empty: that reading is a fresh
# zero. Used for the next readings when it is this close to 0 (else ignored).
ZERO_MAX_G = 0.5
# Drift is followed at most this much per reading (lab 2026-11-17: following ANY change under CLEAN_PC let slowly
# settling takes and a hand on the glass move the empty-container mass by 0.9 g = 4 resistors in 6 min; the count
# read 27-28 with 30 in the glass). Measured creep today: ~0.01 g per MINUTE (empty 0 -> 1.1 g in ~2 h); 0.002 g per
# 1 s reading (0.12 g/min) follows it with a 10x margin, a real piece (0.2 g) is 100x more and is booked.
DRIFT_STEP_G = 0.002


# The bare platform is zeroed by itself (owner 2026-12-30: "software fixes based on what we have now"). A loose contact in
# the load cell's supply moves the zero by up to 26 g, and every count after it was wrong until somebody pressed "Zero
# scale". A container weighs far more than AUTO_ZERO_SHARE of itself, so a lighter settled weight is an empty platform.
AUTO_ZERO_N = 5                        # settled readings in a row that agree (about 5 s)
AUTO_ZERO_SHARE = 0.25                 # of the empty container's weight
AUTO_ZERO_MAX_G = 40.0                 # the node itself refuses above 60 g
AUTO_ZERO_CONTAINER_G = 40.0           # lighter containers cannot be told from a few loose parts: by hand only
AUTO_ZERO_EVERY = timedelta(seconds=20)
ZEROED_AT: dict[int, datetime] = {}    # when the node was last asked to zero itself: older zeros are no longer true


def bare_platform(db: Session, b: InventoryBin, now: datetime) -> Optional[float]:
    """The settled weight of an empty platform that is not at zero, else None. (Up to ZERO_MAX_G, _zero_g() is enough.)"""
    if not calibrated(b) or not b.tare_g or b.tare_g < AUTO_ZERO_CONTAINER_G:
        return None
    if (last := ZEROED_AT.get(b.id)) is not None and now - last < AUTO_ZERO_EVERY:
        return None
    db.flush()
    rows = db.execute(select(InventoryMeasurement.mass_g, InventoryMeasurement.recorded_at)
                      .where(InventoryMeasurement.bin_id == b.id)
                      .order_by(InventoryMeasurement.recorded_at.desc(), InventoryMeasurement.id.desc()).limit(AUTO_ZERO_N)).all()
    g = [r[0] for r in rows]
    if len(g) < AUTO_ZERO_N or max(g) - min(g) > max(0.1, threshold_g(b) / 2) or (now - _utc(rows[-1][1])).total_seconds() > 60:
        return None
    return g[0] if ZERO_MAX_G < abs(g[0]) <= AUTO_ZERO_MAX_G and g[0] < AUTO_ZERO_SHARE * b.tare_g else None


STILL_FOR = timedelta(minutes=10)


def still(db: Session, b: InventoryBin, now: datetime) -> Optional[int]:
    """The count one tap can bring back: the stock before the last booked change, or behind a weight that is too low."""
    qty = qty_estimate(b, b.last_mass_g)
    v = LIVE.get(b.id)
    if v is None or time.time() - v[2] > LIVE_FRESH_S or (odd := odd_weight(b, v[0])) == "CONTAINER_OFF":
        return None
    if odd == "TOO_LIGHT":
        return qty
    t = db.scalar(select(InventoryTransaction).where(InventoryTransaction.bin_id == b.id)
                  .order_by(InventoryTransaction.recorded_at.desc(), InventoryTransaction.id.desc()).limit(1))
    if t is None or t.kind == "COUNT" or not t.delta_qty_est or t.qty_est_after != qty or now - _utc(t.recorded_at) > STILL_FOR:
        return None
    return t.qty_est_after - t.delta_qty_est


def _zero_g(db: Session, b: InventoryBin) -> float:
    """The platform's zero seen at the last lift (load-cell drift), else 0.
    Only a SETTLED zero counts: two empty-platform readings in a row that
    agree (a single reading right after the container leaves can be off by
    a whole piece)."""
    q = select(InventoryMeasurement.mass_g).where(InventoryMeasurement.bin_id == b.id)
    if b.id in ZEROED_AT:                                  # the node's own zero has moved since
        q = q.where(InventoryMeasurement.recorded_at > ZEROED_AT[b.id])
    rows = db.scalars(q.order_by(InventoryMeasurement.recorded_at.desc(),
                                 InventoryMeasurement.id.desc()).limit(200)).all()
    for newer, older in zip(rows, rows[1:]):
        if (abs(newer) <= ZERO_MAX_G and abs(older) <= ZERO_MAX_G
                and abs(newer - older) <= threshold_g(b) / 2):
            return newer
    return 0.0


MIN_CONTAINER_G = 10.0                 # lighter than this is an empty platform and no container
READING_FRESH_S = 180.0


def settled_mass(db: Session, b: InventoryBin) -> Optional[float]:
    """What the scale reads now, minus the platform's zero; None while it moves or without a reading of the last minutes."""
    rows = db.execute(select(InventoryMeasurement.mass_g, InventoryMeasurement.recorded_at)
                      .where(InventoryMeasurement.bin_id == b.id)
                      .order_by(InventoryMeasurement.recorded_at.desc(), InventoryMeasurement.id.desc()).limit(3)).all()
    if len(rows) < 2 or (datetime.now(timezone.utc) - rows[0][1]).total_seconds() > READING_FRESH_S \
            or max(r[0] for r in rows[:2]) - min(r[0] for r in rows[:2]) > threshold_g(b) / 2:
        return None
    return round(rows[0][0] - _zero_g(db, b), 3)


def _pieces(b: InventoryBin, mass: float) -> float:
    return (mass - b.tare_g) / b.unit_mass_g


def _clean_count(b: InventoryBin, mass: float) -> Optional[int]:
    x = _pieces(b, mass)
    n = round(x)
    return max(0, n) if abs(x - n) <= CLEAN_PC else None


def _steady(db: Session, b: InventoryBin) -> bool:
    """The last STEADY_N stored readings (the newest included) agree within the scale's noise."""
    db.flush()
    rows = db.scalars(select(InventoryMeasurement.mass_g).where(InventoryMeasurement.bin_id == b.id)
                      .order_by(InventoryMeasurement.recorded_at.desc(), InventoryMeasurement.id.desc())
                      .limit(STEADY_N)).all()
    return len(rows) == STEADY_N and max(rows) - min(rows) <= threshold_g(b)


def record(db: Session, b: InventoryBin, mass: float,
           now: Optional[datetime] = None) -> Optional[InventoryTransaction]:
    """Store one stable reading; returns the transaction it caused, if any.

    b.last_mass_g is the last CONFIRMED stock. Calibrated bins are booked in
    whole pieces: a new count is booked when two readings in a row both sit
    cleanly on it (see CLEAN_PC), as the NET change from the confirmed count -
    lifting the container out and putting it back with 5 fewer is one
    withdrawal of 5. Nothing is booked while the container is lifted.
    Uncalibrated bins are booked in grams the same way.
    """
    now = now or datetime.now(timezone.utc)
    prev = db.scalar(select(InventoryMeasurement.mass_g)
                     .where(InventoryMeasurement.bin_id == b.id)
                     .order_by(InventoryMeasurement.recorded_at.desc(),
                               InventoryMeasurement.id.desc()).limit(1))
    if calibrated(b) and b.tare_g:
        z_live = _zero_g(db, b)
        LIVE[b.id] = (mass, qty_estimate(b, mass - z_live) if not lifted(b, mass) else 0, time.time())
    if lifted(b, mass):
        db.add(InventoryMeasurement(bin_id=b.id, mass_g=mass, recorded_at=now))
        return None                      # keep the confirmed stock until it is back
    if calibrated(b) and b.tare_g > 0:
        # Raw readings are stored; the stock uses the reading minus the zero
        # seen at the last lift (so slow load-cell drift does not shift counts).
        z = _zero_g(db, b)
        if prev is not None and not lifted(b, prev):
            prev = prev - z
        db.add(InventoryMeasurement(bin_id=b.id, mass_g=mass, recorded_at=now))
        mass = round(mass - z, 3)
    else:
        db.add(InventoryMeasurement(bin_id=b.id, mass_g=mass, recorded_at=now))
    thr = threshold_g(b)
    if b.last_mass_g is None:
        b.last_mass_g, b.last_measured_at = mass, now
        _check_reorder(db, b, qty_estimate(b, mass))
        return None
    if calibrated(b):
        # Counted by CHANGE: a take or a return moves only the pieces' mass, so
        # it is booked from the difference to the confirmed reading, in whole
        # pieces, once it sits cleanly on a whole number. Between changes the
        # container's zero follows slow load-cell drift (creep), so drift never
        # adds up to a wrong count.
        before = qty_estimate(b, b.last_mass_g)
        x = (mass - b.last_mass_g) / b.unit_mass_g
        n = round(x)
        if n == 0:
            if abs(x) <= CLEAN_PC:       # no change: follow the drift - SLOWLY (DRIFT_STEP_G per reading)
                step = max(-DRIFT_STEP_G, min(DRIFT_STEP_G, mass - b.last_mass_g))
                b.tare_g = round(b.tare_g + step, 4)
                b.last_mass_g, b.last_measured_at = round(b.last_mass_g + step, 4), now
            return None
        if abs(x - n) > CLEAN_PC:
            if abs(x - n) > min(0.49, CLEAN_PC + PIECE_SPREAD * (abs(n) - 1)) or not _steady(db, b):
                return None              # between two counts (still settling): wait
        elif prev is None or abs((prev - b.last_mass_g) / b.unit_mass_g - n) > CLEAN_PC:
            return None                  # not confirmed yet: wait for the next reading
        dq = max(n, -before)
        if b.stock_max is not None and before + dq > b.stock_max:
            # More than the lab owns: a rise is fluctuation (air, creep), never
            # pieces. Count at most up to stock_max; a rise beyond it is ignored
            # (not taken into the zero: such a bump usually goes away again).
            dq = b.stock_max - before
            if dq <= 0:
                return None
        # Keep the shown count an exact whole number after the change.
        b.tare_g = round(mass - (before + dq) * b.unit_mass_g, 4)
    else:
        if abs(mass - b.last_mass_g) < thr:
            b.last_mass_g, b.last_measured_at = mass, now
            return None
        if prev is None or abs(mass - prev) >= thr:
            return None
        dq = None
    delta = mass - b.last_mass_g
    user_id, booking_id, label = attribution(db, b.lab_id)
    tx = InventoryTransaction(
        bin_id=b.id, kind="WITHDRAWAL" if delta < 0 else "REFILL",
        delta_mass_g=round(delta, 2), delta_qty_est=dq,
        qty_est_after=qty_estimate(b, mass), user_id=user_id,
        booking_id=booking_id, attribution=label, recorded_at=now)
    db.add(tx)
    _notify_change(db, b, tx, user_id, label)
    b.last_mass_g, b.last_measured_at = mass, now
    _check_reorder(db, b, qty_estimate(b, mass))
    return tx


def bin_out(db: Session, b: InventoryBin, now: Optional[datetime] = None) -> dict:
    now = now or datetime.now(timezone.utc)
    lab = db.get(Lab, b.lab_id)
    dev = db.get(Device, b.device_id) if b.device_id else None
    # Fresh = a reading ARRIVED recently. last_measured_at only moves when a reading confirms the count;
    # a reading resting between two counts (or a rise above stock_max) confirms nothing, so a bin that
    # weighed every second was shown STALE for hours (2026-10-18).
    last_reading = db.scalar(select(func.max(InventoryMeasurement.recorded_at))
                             .where(InventoryMeasurement.bin_id == b.id)) or b.last_measured_at
    if last_reading is None:
        quality = "MISSING"
    elif dev is not None and is_fresh(dev, now) is False:
        quality = "DEVICE_OFFLINE"
    elif now - _utc(last_reading) > STALE_AFTER:
        quality = "STALE"
    else:
        quality = "VALID"
    qty = qty_estimate(b, b.last_mass_g)
    return {"id": b.id, "code": b.code, "item_name": b.item_name, "category": b.category,
            "lab_id": b.lab_id, "lab_code": lab.code if lab else None,
            "device_uid": dev.device_uid if dev else None,
            "mass_g": b.last_mass_g, "measured_at": b.last_measured_at, "quality": quality,
            "last_reading_at": last_reading,
            "calibrated": calibrated(b), "tare_g": b.tare_g, "unit_mass_g": b.unit_mass_g,
            "noise_g": b.noise_g, "calibrated_at": b.calibrated_at,
            "min_change_g": threshold_g(b), "qty_est": qty, "qty_err": qty_error(b),
            **(live_count(b) or {"qty_live": None, "settled": True, "odd_weight": None, "live_mass_g": None}),
            "still": still(db, b, now), "reorder_qty": b.reorder_qty, "stock_max": b.stock_max,
            "low": qty is not None and b.reorder_qty is not None and qty <= b.reorder_qty,
            "notes": b.notes, "is_active": b.is_active, "items": items_out(db, b)}


# ------------------------------------------------- one scale, several items ---
# (2026-11-20, owner) A bin's scale and container stay; the kind of part changes. Each kind keeps its own
# saved calibration in inventory_bin_items; the bin row always holds the ACTIVE one (counting reads only it).
_ITEM_FIELDS = ("item_name", "category", "tare_g", "unit_mass_g", "noise_g", "reorder_qty", "stock_max",
                "calibrated_at")


def items_out(db: Session, b: InventoryBin) -> list[dict]:
    rows = db.scalars(select(InventoryBinItem).where(InventoryBinItem.bin_id == b.id,
                                                    InventoryBinItem.is_active.is_(True))
                      .order_by(InventoryBinItem.item_name)).all()
    return [{"id": i.id, "item_name": i.item_name, "category": i.category, "unit_mass_g": i.unit_mass_g,
             "tare_g": i.tare_g, "calibrated_at": i.calibrated_at, "is_selected": i.is_selected} for i in rows]


def selected_item(db: Session, b: InventoryBin) -> Optional[InventoryBinItem]:
    return db.scalar(select(InventoryBinItem).where(InventoryBinItem.bin_id == b.id,
                                                    InventoryBinItem.is_selected.is_(True),
                                                    InventoryBinItem.is_active.is_(True)).limit(1))


def save_active_item(db: Session, b: InventoryBin, new_name: Optional[str] = None) -> Optional[InventoryBinItem]:
    """Store the bin's current calibration as its active item. new_name: a guided calibration for a part
    that may be new - reuse the saved item with that name (any case) or create it; otherwise update the
    selected item (a rename stays the same item). Uncalibrated bins are not saved."""
    if not calibrated(b):
        return None
    item = None
    if new_name:
        item = db.scalar(select(InventoryBinItem).where(
            InventoryBinItem.bin_id == b.id, InventoryBinItem.is_active.is_(True),
            func.lower(InventoryBinItem.item_name) == new_name.strip().lower()).limit(1))
    else:
        item = selected_item(db, b)
    if item is None:
        item = InventoryBinItem(bin_id=b.id, item_name=b.item_name)
        db.add(item)
    for f in _ITEM_FIELDS:
        setattr(item, f, getattr(b, f))
    for other in db.scalars(select(InventoryBinItem).where(InventoryBinItem.bin_id == b.id,
                                                           InventoryBinItem.is_selected.is_(True))).all():
        if other is not item:
            other.is_selected = False
    item.is_selected = True
    db.flush()
    return item


def select_item(db: Session, b: InventoryBin, item: InventoryBinItem) -> None:
    """Make a saved item the one the scale counts: its values onto the bin, the next reading is the start."""
    save_active_item(db, b)                       # keep the outgoing item's latest (drift-followed) values
    container = b.tare_g
    for f in _ITEM_FIELDS:
        setattr(b, f, getattr(item, f))
    if (b.tare_g is None or b.tare_g <= 0) and container and container > 0:
        b.tare_g = item.tare_g = container        # a saved container mass below zero is never real (bench 2026-12-29)
    for other in db.scalars(select(InventoryBinItem).where(InventoryBinItem.bin_id == b.id)).all():
        other.is_selected = other.id == item.id
    b.last_mass_g = None
    LIVE.pop(b.id, None)
