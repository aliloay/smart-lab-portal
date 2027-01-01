"""
Inventory API (Robotics Lab).

Consumables (System 3): bin nodes post stable masses; staff manage bins,
enter the MEASURED calibration and record physical counts (the data for
measuring estimation error). See app/services/inventory.py.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.api.deps import device_scope, require_device, require_staff
from app.db.session import get_db
from app.models import (AuditLog, InventoryBin, InventoryBinItem, InventoryMeasurement,
                        InventoryTransaction, Lab, User)
from app.services import bin_calibration as cal
from app.services import inventory as inv
from app.services.access import get_device

router = APIRouter(prefix="/inventory", tags=["inventory"])


# ----------------------------------------------------------- bin node ---
class BinReading(BaseModel):
    bin_code: str = Field(max_length=32)
    mass_g: float = Field(allow_inf_nan=False, ge=-5000, le=50000)


class MeasurementReport(BaseModel):
    device_uid: str = Field(max_length=64)
    readings: list[BinReading] = Field(min_length=1, max_length=8)


@router.post("/measurements", tags=["devices"])
def post_measurements(req: MeasurementReport, db: Session = Depends(get_db),
                      identity: str = Depends(require_device)):
    """Stable masses from a bin node. Replies with what the LCD shows."""
    device_scope(identity, req.device_uid)
    device = get_device(db, req.device_uid)
    now = datetime.now(timezone.utc)
    out = []
    for r in req.readings:
        b = db.scalar(select(InventoryBin).where(InventoryBin.code == r.bin_code))
        if b is None or not b.is_active:
            out.append({"bin_code": r.bin_code, "known": False})
            continue
        if device is not None:
            if b.device_id is None:
                b.device_id = device.id          # first report binds the bin to its node
            elif b.device_id != device.id:
                raise HTTPException(status.HTTP_403_FORBIDDEN,
                                    f"{r.bin_code} is weighed by another device")
            device.last_seen_at = now
        s = cal.get(b.id)
        if s is not None:
            # Guided calibration running: store the raw reading, book nothing, and tell the LCD the step.
            db.add(InventoryMeasurement(bin_id=b.id, mass_g=round(r.mass_g, 2), recorded_at=now))
            if cal.on_reading(s, r.mass_g):
                _PENDING_TARE[b.code] = now
            l1, l2 = cal.lcd(s)
            item = {"bin_code": b.code, "known": True, "item_name": s.item_name, "qty_est": None,
                    "qty_err": None, "qty_booked": None, "calibrated": inv.calibrated(b),
                    "transaction": None, "calibrating": True, "lcd1": l1, "lcd2": l2}
            asked = _PENDING_TARE.pop(b.code, None)
            if asked is not None and (now - asked).total_seconds() <= ZERO_FRESH_S:
                item["tare"] = True
            out.append(item)
            continue
        tx = inv.record(db, b, round(r.mass_g, 2), now)
        lv = inv.live_count(b)
        item = {"bin_code": b.code, "known": True, "item_name": b.item_name,
                # the LCD shows qty_est: the LIVE count while the weight moves, the booked count once settled
                "qty_est": lv["qty_live"] if lv else inv.qty_estimate(b, b.last_mass_g), "qty_err": inv.qty_error(b),
                "qty_booked": inv.qty_estimate(b, b.last_mass_g),
                "calibrated": inv.calibrated(b),
                "transaction": tx.kind if tx is not None else None}
        asked = _PENDING_TARE.pop(b.code, None)
        if asked is not None and (now - asked).total_seconds() <= ZERO_FRESH_S:
            item["tare"] = True              # bin-0.4: the node zeroes itself (and checks it is empty)
        lines = inv.display(b, r.mass_g)
        if not item.get("tare") and _node_can_tare(db, b) and (g := inv.bare_platform(db, b, now)) is not None:
            item["tare"] = True              # the empty platform is not at zero: the node corrects itself
            inv.ZEROED_AT[b.id] = now
            lines = ("SCALE IS EMPTY", "Zeroing...")
            db.add(AuditLog(actor_user_id=None, action="INVENTORY_BIN_ZEROED", entity_type="inventory_bin", entity_id=str(b.id),
                            detail={"reading_g": g, "offset_total_g": _portal_offset(db, b), "by": "node, by itself"}))
        if lines:
            item["lcd1"], item["lcd2"] = lines[0][:16], lines[1][:16]
        out.append(item)
    db.commit()
    # Open Consumables pages refetch at once instead of waiting for their poll.
    from app.services.environment import publish
    publish([{"type": "inventory_update", "bins": [o["bin_code"] for o in out if o.get("known")]}])
    return {"bins": out}


# --------------------------------------------------------------- staff ---
class BinCreate(BaseModel):
    code: str = Field(pattern=r"^[A-Z0-9][A-Z0-9_-]{1,31}$")
    lab_id: int
    item_name: str = Field(min_length=1, max_length=64)
    category: str = Field(default="component", max_length=32)
    reorder_qty: Optional[int] = Field(default=None, ge=0)
    notes: str = Field(default="", max_length=2000)


class BinUpdate(BaseModel):
    item_name: Optional[str] = Field(default=None, min_length=1, max_length=64)
    category: Optional[str] = Field(default=None, max_length=32)
    # Calibration - enter only measured values.
    tare_g: Optional[float] = Field(default=None, allow_inf_nan=False)
    unit_mass_g: Optional[float] = Field(default=None, gt=0, allow_inf_nan=False)
    noise_g: Optional[float] = Field(default=None, ge=0, allow_inf_nan=False)
    min_change_g: Optional[float] = Field(default=None, gt=0, allow_inf_nan=False)
    reorder_qty: Optional[int] = Field(default=None, ge=0)
    stock_max: Optional[int] = Field(default=None, ge=1)
    notes: Optional[str] = Field(default=None, max_length=2000)
    is_active: Optional[bool] = None


@router.get("/bins")
def list_bins(lab_id: Optional[int] = None, db: Session = Depends(get_db),
              _: User = Depends(require_staff)):
    q = select(InventoryBin).order_by(InventoryBin.code)
    if lab_id is not None:
        q = q.where(InventoryBin.lab_id == lab_id)
    now = datetime.now(timezone.utc)
    return [inv.bin_out(db, b, now) for b in db.scalars(q).all()]


@router.post("/bins", status_code=status.HTTP_201_CREATED)
def create_bin(req: BinCreate, db: Session = Depends(get_db),
               staff: User = Depends(require_staff)):
    if db.get(Lab, req.lab_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Lab not found")
    if db.scalar(select(InventoryBin).where(InventoryBin.code == req.code)):
        raise HTTPException(status.HTTP_409_CONFLICT, "A bin with this code exists")
    b = InventoryBin(**req.model_dump())
    db.add(b)
    db.flush()
    db.add(AuditLog(actor_user_id=staff.id, action="INVENTORY_BIN_CREATED",
                    entity_type="inventory_bin", entity_id=str(b.id),
                    detail={"code": b.code, "item": b.item_name}))
    db.commit()
    return inv.bin_out(db, b)


@router.patch("/bins/{bin_id}")
def update_bin(bin_id: int, req: BinUpdate, db: Session = Depends(get_db),
               staff: User = Depends(require_staff)):
    b = db.get(InventoryBin, bin_id)
    if b is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Bin not found")
    changes = req.model_dump(exclude_unset=True)
    for k, v in changes.items():
        setattr(b, k, v)
    if {"tare_g", "unit_mass_g", "noise_g"} & changes.keys():
        b.calibrated_at = datetime.now(timezone.utc)
    if {"tare_g", "unit_mass_g"} & changes.keys():
        b.last_mass_g = None          # recalibrated: the next reading is the new starting point
    if {"item_name", "category", "tare_g", "unit_mass_g", "noise_g", "reorder_qty", "stock_max"} & changes.keys():
        inv.save_active_item(db, b)   # one scale, several items: the active item follows the edit
    db.add(AuditLog(actor_user_id=staff.id, action="INVENTORY_BIN_UPDATED",
                    entity_type="inventory_bin", entity_id=str(b.id), detail=changes))
    db.commit()
    return inv.bin_out(db, b)


@router.get("/bins/{bin_id}/history")
def bin_history(bin_id: int, hours: int = Query(168, ge=1, le=24 * 365),
                db: Session = Depends(get_db), _: User = Depends(require_staff)):
    b = db.get(InventoryBin, bin_id)
    if b is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Bin not found")
    since = datetime.now(timezone.utc) - timedelta(hours=hours)
    ms = db.scalars(select(InventoryMeasurement).where(
        InventoryMeasurement.bin_id == b.id, InventoryMeasurement.recorded_at >= since)
        .order_by(InventoryMeasurement.recorded_at)).all()
    txs = db.scalars(select(InventoryTransaction).where(
        InventoryTransaction.bin_id == b.id, InventoryTransaction.recorded_at >= since)
        .order_by(desc(InventoryTransaction.recorded_at))).all()

    def tx_out(t: InventoryTransaction) -> dict:
        u = db.get(User, t.user_id) if t.user_id else None
        return {"id": t.id, "kind": t.kind, "delta_mass_g": t.delta_mass_g,
                "delta_qty_est": t.delta_qty_est, "qty_est_after": t.qty_est_after,
                "actual_count": t.actual_count, "attribution": t.attribution,
                "user_name": u.full_name if u else None, "booking_id": t.booking_id,
                "note": t.note, "recorded_at": t.recorded_at}

    return {"bin": inv.bin_out(db, b), "hours": hours,
            "measurements": [{"mass_g": m.mass_g, "at": m.recorded_at} for m in ms],
            "transactions": [tx_out(t) for t in txs]}


class CountRequest(BaseModel):
    actual_count: int = Field(ge=0)
    note: str = Field(default="", max_length=255)
    # Lab day 2026-11-17: "Set as current stock" - the hand count re-anchors the empty-container mass m0 so
    # the CURRENT reading shows exactly this count (the container's mass or the scale's span changed).
    recalibrate: bool = False


@router.post("/bins/{bin_id}/count", status_code=status.HTTP_201_CREATED)
def record_count(bin_id: int, req: CountRequest, db: Session = Depends(get_db),
                 staff: User = Depends(require_staff)):
    """A physical count next to the current estimate: estimation error data."""
    b = db.get(InventoryBin, bin_id)
    if b is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Bin not found")
    est = inv.qty_estimate(b, b.last_mass_g)
    note = req.note
    if req.recalibrate:
        if not inv.calibrated(b):
            raise HTTPException(status.HTTP_409_CONFLICT, "Calibrate the bin first (empty mass and mass per item)")
        # 2026-12-30 (bench): what is on the scale NOW, even when it is lighter than the stored empty container. That
        # stored weight may be the wrong one (set with another container on the scale), and refusing left no way back.
        mass = inv.settled_mass(db, b)
        if mass is None:
            raise HTTPException(status.HTTP_409_CONFLICT, "No settled reading yet - put the container on the scale and wait a few seconds")
        if mass - req.actual_count * b.unit_mass_g < inv.MIN_CONTAINER_G:
            raise HTTPException(status.HTTP_409_CONFLICT, "Put the container (with its contents) on the scale first")
        old = b.tare_g
        b.tare_g = round(mass - req.actual_count * b.unit_mass_g, 4)
        b.last_mass_g, b.last_measured_at = mass, datetime.now(timezone.utc)
        note = (note + " " if note else "") + f"set as stock: m0 {old:.3f} -> {b.tare_g:.3f} g"
        db.add(AuditLog(actor_user_id=staff.id, action="INVENTORY_BIN_RECOUNTED", entity_type="inventory_bin",
                        entity_id=str(b.id), detail={"count": req.actual_count, "estimate": est,
                                                     "tare_g_before": old, "tare_g_after": b.tare_g}))
    t = InventoryTransaction(bin_id=b.id, kind="COUNT", qty_est_after=est,
                             actual_count=req.actual_count, recorded_by_id=staff.id,
                             note=note, attribution="STAFF_COUNT")
    db.add(t)
    db.commit()
    if req.recalibrate:
        from app.services.environment import publish
        publish([{"type": "inventory_update", "bins": [b.code]}])
    return {"bin_code": b.code, "estimate": est, "actual_count": req.actual_count,
            "error": None if est is None else est - req.actual_count,
            "mass_g": b.last_mass_g, "recalibrated": req.recalibrate, "tare_g": b.tare_g}


# Portal "Zero scale" (lab day 2026-11-17): after transport the load cell can read 10-20 g with the
# platform EMPTY, which the node's own boot zero (< 2 g) does not remove and the serial `tare` needs a USB
# cable. The portal absorbs that offset instead: with the container OFF the platform, the latest settled raw
# reading becomes the new zero by moving the empty-container mass m0 by the same amount. Nothing is booked
# (the next reading is the new starting point); the node's LCD keeps showing raw grams. The running total
# of the offset is kept in the audit row, so pressing it again later replaces (never stacks) the offset.
ZERO_FRESH_S = 180
ZERO_MAX_OFFSET_G = 60.0
# bin-0.4+ nodes zero THEMSELVES when the reply to their next report says "tare": true (the LCD then shows
# 0 as well). One backend process (uvicorn, no workers), so a short-lived in-memory request is enough.
_PENDING_TARE: dict[str, datetime] = {}


def _node_can_tare(db: Session, b: InventoryBin) -> bool:
    from app.models import Device
    d = db.get(Device, b.device_id) if b.device_id else None
    fw = (d.firmware_version or "") if d is not None else ""
    if not fw.startswith("bin-"):
        return False
    try:
        major, minor = (int(x) for x in fw[4:].split(".")[:2])
    except ValueError:
        return False
    return (major, minor) >= (0, 4)


def _portal_offset(db: Session, b: InventoryBin) -> float:
    """What the portal itself has added to the zero (nodes before bin-0.4), kept in the newest audit row."""
    prev = db.scalar(select(AuditLog).where(AuditLog.action == "INVENTORY_BIN_ZEROED",
                                            AuditLog.entity_type == "inventory_bin",
                                            AuditLog.entity_id == str(b.id))
                     .order_by(AuditLog.id.desc()).limit(1))
    return float((prev.detail or {}).get("offset_total_g", 0.0)) if prev is not None else 0.0


@router.post("/bins/{bin_id}/zero")
def zero_bin(bin_id: int, db: Session = Depends(get_db), staff: User = Depends(require_staff)):
    b = db.get(InventoryBin, bin_id)
    if b is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Bin not found")
    if not inv.calibrated(b) or not b.tare_g:
        raise HTTPException(status.HTTP_409_CONFLICT, "Calibrate the bin first (empty mass and mass per item)")
    rows = db.execute(select(InventoryMeasurement.mass_g, InventoryMeasurement.recorded_at)
                      .where(InventoryMeasurement.bin_id == b.id)
                      .order_by(InventoryMeasurement.recorded_at.desc(), InventoryMeasurement.id.desc())
                      .limit(3)).all()
    now = datetime.now(timezone.utc)
    if not rows or (now - rows[0][1]).total_seconds() > ZERO_FRESH_S:
        raise HTTPException(status.HTTP_409_CONFLICT,
                            "No reading in the last 3 minutes - is the bin node on and connected?")
    thr = inv.threshold_g(b)
    if len(rows) < 2 or max(r[0] for r in rows) - min(r[0] for r in rows) > thr / 2:
        raise HTTPException(status.HTTP_409_CONFLICT, "The scale is not settled yet - wait a few seconds and try again")
    reading = rows[0][0]
    if not inv.lifted(b, reading):
        raise HTTPException(status.HTTP_409_CONFLICT,
                            f"Take the container off the platform first (the scale reads {reading:.2f} g)")
    prev_total = _portal_offset(db, b)
    total = round(reading - inv._zero_g(db, b), 3)
    if abs(total) > ZERO_MAX_OFFSET_G:
        raise HTTPException(status.HTTP_409_CONFLICT,
                            f"The empty platform reads {reading:.2f} g - too far from zero to correct here; "
                            "use the serial 'tare' on the node")
    old_tare = b.tare_g
    if _node_can_tare(db, b):
        # The node zeroes itself: drop any earlier portal offset, the node's next readings start at 0 g.
        b.tare_g = round(old_tare - prev_total, 4)
        b.last_mass_g = None
        _PENDING_TARE[b.code] = inv.ZEROED_AT[b.id] = now
        db.add(AuditLog(actor_user_id=staff.id, action="INVENTORY_BIN_ZEROED", entity_type="inventory_bin",
                        entity_id=str(b.id), detail={"reading_g": reading, "offset_total_g": 0.0, "by": "node",
                                                     "tare_g_before": old_tare, "tare_g_after": b.tare_g}))
        db.commit()
        return {**inv.bin_out(db, b), "zero_offset_g": 0.0, "zeroed_by": "node"}
    b.tare_g = round(old_tare - prev_total + total, 4)
    b.last_mass_g = None                 # the next reading (container back on) is the new starting point
    db.add(AuditLog(actor_user_id=staff.id, action="INVENTORY_BIN_ZEROED", entity_type="inventory_bin",
                    entity_id=str(b.id), detail={"reading_g": reading, "offset_total_g": total,
                                                 "tare_g_before": old_tare, "tare_g_after": b.tare_g}))
    db.commit()
    return {**inv.bin_out(db, b), "zero_offset_g": total, "zeroed_by": "portal"}


# ---------------------------------------------------- guided calibration ---
# One button in the portal; the node's LCD shows each step with a countdown (app/services/bin_calibration.py).
class CalibrationStart(BaseModel):
    item_name: Optional[str] = Field(default=None, max_length=64)


class CalibrationFinish(BaseModel):
    pieces: int = Field(ge=1, le=100000)


def _bin_or_404(db: Session, bin_id: int) -> InventoryBin:
    b = db.get(InventoryBin, bin_id)
    if b is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Bin not found")
    return b


@router.post("/bins/{bin_id}/calibration")
def calibration_start(bin_id: int, req: CalibrationStart, db: Session = Depends(get_db),
                      staff: User = Depends(require_staff)):
    b = _bin_or_404(db, bin_id)
    s = cal.start(b.id, req.item_name or b.item_name, staff.id)
    db.add(AuditLog(actor_user_id=staff.id, action="INVENTORY_BIN_CALIBRATION_STARTED",
                    entity_type="inventory_bin", entity_id=str(b.id), detail={"item_name": s.item_name}))
    db.commit()
    return cal.status(s)


@router.get("/bins/{bin_id}/calibration")
def calibration_status(bin_id: int, db: Session = Depends(get_db), _: User = Depends(require_staff)):
    _bin_or_404(db, bin_id)
    s = cal.get(bin_id)
    return cal.status(s) if s is not None else {"active": False, "step": None}


@router.post("/bins/{bin_id}/calibration/finish")
def calibration_finish(bin_id: int, req: CalibrationFinish, db: Session = Depends(get_db),
                       staff: User = Depends(require_staff)):
    b = _bin_or_404(db, bin_id)
    s = cal.get(b.id)
    if s is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "No calibration running for this bin - start it first")
    before = {"tare_g": b.tare_g, "unit_mass_g": b.unit_mass_g, "item_name": b.item_name, "stock_max": b.stock_max}
    try:
        res = cal.finish(s, req.pieces)
    except ValueError as e:
        raise HTTPException(status.HTTP_409_CONFLICT, str(e))
    now = datetime.now(timezone.utc)
    inv.save_active_item(db, b)          # the outgoing item keeps its latest values
    b.tare_g, b.unit_mass_g = res["tare_g"], res["unit_mass_g"]
    if res["item_name"]:
        b.item_name = res["item_name"]
    if b.stock_max is not None and b.stock_max < req.pieces:
        b.stock_max = req.pieces         # more pieces than the lab "owns" were just counted in
    b.calibrated_at = now
    b.last_mass_g = None                 # the next reading (parts on the scale) is the new starting point
    item = inv.save_active_item(db, b, new_name=res["item_name"] or b.item_name)
    db.add(AuditLog(actor_user_id=staff.id, action="INVENTORY_BIN_CALIBRATED", entity_type="inventory_bin",
                    entity_id=str(b.id), detail={**res, "before": before, "by": "guided",
                                                 "item_id": item.id if item else None}))
    # The node zeroed itself in this session: any earlier portal zero offset no longer applies.
    db.add(AuditLog(actor_user_id=staff.id, action="INVENTORY_BIN_ZEROED", entity_type="inventory_bin",
                    entity_id=str(b.id), detail={"offset_total_g": 0.0, "by": "guided calibration"}))
    db.commit()
    return {**cal.status(s), "bin": inv.bin_out(db, b)}


@router.delete("/bins/{bin_id}/calibration")
def calibration_cancel(bin_id: int, db: Session = Depends(get_db), staff: User = Depends(require_staff)):
    _bin_or_404(db, bin_id)
    return {"cancelled": cal.cancel(bin_id)}



# ------------------------------------------------- one scale, several items ---
class ItemSelect(BaseModel):
    # Optional: how many pieces are in the container right now. With a fresh steady reading the portal anchors
    # the count to it (the container mass may have drifted since this item was last used).
    count: Optional[int] = Field(default=None, ge=0, le=100000)


def _item_or_404(db: Session, b: InventoryBin, item_id: int) -> InventoryBinItem:
    i = db.get(InventoryBinItem, item_id)
    if i is None or i.bin_id != b.id or not i.is_active:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Item not found on this bin")
    return i


@router.get("/bins/{bin_id}/items")
def list_items(bin_id: int, db: Session = Depends(get_db), _: User = Depends(require_staff)):
    return inv.items_out(db, _bin_or_404(db, bin_id))


@router.post("/bins/{bin_id}/items/{item_id}/select")
def select_item(bin_id: int, item_id: int, req: ItemSelect, db: Session = Depends(get_db),
                staff: User = Depends(require_staff)):
    b = _bin_or_404(db, bin_id)
    if cal.get(b.id) is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "A calibration is running on this bin - finish or cancel it first")
    item = _item_or_404(db, b, item_id)
    before = b.item_name
    own_container = item.tare_g is not None and item.tare_g > 0
    inv.select_item(db, b, item)
    anchored = None
    if req.count is not None and inv.calibrated(b):
        row = db.execute(select(InventoryMeasurement.mass_g, InventoryMeasurement.recorded_at)
                         .where(InventoryMeasurement.bin_id == b.id)
                         .order_by(InventoryMeasurement.recorded_at.desc(), InventoryMeasurement.id.desc())
                         .limit(1)).first()
        now = datetime.now(timezone.utc)
        if row is None or (now - row[1]).total_seconds() > ZERO_FRESH_S:
            raise HTTPException(status.HTTP_409_CONFLICT, "No reading in the last 3 minutes - is the bin node on?")
        tare = round(row[0] - req.count * b.unit_mass_g, 4)
        # An item without a container mass of its own got the previous item's: a lighter container is then no sign that
        # nothing stands on the scale (30 Dec 2026), only a bare platform is.
        off = inv.lifted(b, row[0]) if own_container else row[0] <= inv.ZERO_MAX_G
        if tare > 0 and not off:
            b.tare_g = item.tare_g = tare
            anchored = {"reading_g": row[0], "count": req.count}
        else:
            # Bench 2026-12-29: the container was off the scale, the bare platform (0.02 g) was taken for 60 screws and no
            # change was booked any more. The known container mass is kept; the count starts when the container is back.
            anchored = {"skipped": "container off the scale", "reading_g": row[0], "count": req.count}
    db.add(AuditLog(actor_user_id=staff.id, action="INVENTORY_BIN_ITEM_SELECTED", entity_type="inventory_bin",
                    entity_id=str(b.id), detail={"from": before, "to": item.item_name, "item_id": item.id,
                                                 "anchored": anchored}))
    db.commit()
    return inv.bin_out(db, b)


@router.post("/bins/{bin_id}/items/{item_id}/remove")
def remove_item(bin_id: int, item_id: int, db: Session = Depends(get_db), staff: User = Depends(require_staff)):
    """Hide a saved item (kept in the database - never deleted). The item being counted cannot be removed."""
    b = _bin_or_404(db, bin_id)
    item = _item_or_404(db, b, item_id)
    if item.is_selected:
        raise HTTPException(status.HTTP_409_CONFLICT, "Switch the bin to another item first")
    item.is_active = False
    db.add(AuditLog(actor_user_id=staff.id, action="INVENTORY_BIN_ITEM_REMOVED", entity_type="inventory_bin",
                    entity_id=str(b.id), detail={"item_id": item.id, "item_name": item.item_name}))
    db.commit()
    return inv.items_out(db, b)
