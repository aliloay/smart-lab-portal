"""
A small laboratory with invented people, for the tests of the assistant (29 Dec 2026).

All names are invented; the devices, labs and calibration figures have the shape of the real records. The practice and
test questions of tools/assistant_eval are asked to the same laboratory (tools/assistant_eval/fixture.py).

Scenarios
  day      nodes report, one person is inside, one bin with three items (resistors selected, screws saved, LEDs new)
  screws   the same bin with the screws selected and on the scale
  stale    nothing has reported for 20 minutes
  hazard   the flame sensor is triggered now
  empty    no people inside, no bookings, readings or stock records at all
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from functools import lru_cache
from zoneinfo import ZoneInfo

# (key, full name, role, department)
PEOPLE = [
    ("admin", "Admin Fixture", "ADMIN", "Lab administration"),
    ("staff", "Dana Fixture", "LAB_STAFF", "Mechatronics"),
    ("asker", "Sami Sampleton", "STUDENT", "Mechatronics"),
    ("inside", "Omar Demoson", "STUDENT", "Mechatronics"),            # inside LAB_01 now, with a booking
    ("omar2", "Omar Testwell", "STUDENT", "Electronics"),             # same first name, not inside
    ("nobook", "Lina Sampleton", "STUDENT", "Mechatronics"),          # no booking, no entry
    ("booked", "Sara Mockridge", "STUDENT", "Electronics"),           # booking now, never entered
    ("later", "Dr. Karim Placeholder", "LAB_STAFF", "Mechatronics"),  # booking tomorrow
    ("left", "Youssef Samplewood", "STUDENT", "Mechatronics"),        # entered and left yesterday
    ("old", "Hana Oldsession", "STUDENT", "Mechatronics"),            # an entry three days ago without an exit
]
PASSWORD = "Fixture-only-1"
LABS = [("LAB_01", "Robotics Lab", "Building S, Floor 2, Room 224", 16, True), ("LAB_02", "PLC Lab", "", 20, True),
        ("LAB_03", "Production Lab", "", 18, True), ("LAB_04", "Materials Lab", "", 14, True),
        ("LAB_05", "Automotive Lab", "", 12, True), ("LAB_06", "PCB Lab", "", 20, True),
        ("LAB_07", "Microcontrollers Laboratory", "Building D, Level 2", 24, True), ("LAB_08", "Power Lab", "", 16, True),
        ("LAB_09", "Design and Fabrication Lab", "", 12, True),
        ("LAB_10", "CAD & Digital Design Laboratory", "Building E, Level 1", 26, False),
        ("LAB_11", "Fashion Design & Textiles Lab", "", 18, True)]


def email(key: str) -> str:
    return f"{key}@assistant.test"


@lru_cache(maxsize=1)
def _password() -> str:
    from app.core.security import hash_password
    return hash_password(PASSWORD)


def fill(db, scenario: str = "day") -> dict:
    """Put the laboratory into an empty database; {key: User}."""
    from app.models import (AccessAttempt, AccessEvent, AccessResult, AccessSession, Alert, AlertSeverity, Asset, AssetStatus, AssetTransaction,
                            AuthMethod, Booking, BookingStatus, DenialReason, Device, DeviceType, EventType, InventoryBin,
                            InventoryBinItem, InventoryMeasurement, InventoryTransaction, Issue, IssueCategory,
                            IssueSeverity, IssueStatus, Lab, Role, SensorReading, SessionEndReason, User)
    from app.core.config import settings
    now = datetime.now(timezone.utc)
    ago = lambda **k: now - timedelta(**k)  # noqa: E731
    midnight = now.astimezone(ZoneInfo(settings.LOCAL_TIMEZONE)).replace(hour=0, minute=0, second=0, microsecond=0)

    def today(**k):
        """The same, but never before midnight: questions about "today" have an answer at every hour of the night."""
        t = ago(**k)
        return t if t >= midnight else midnight + (now - midnight) / (1 + timedelta(**k) / timedelta(minutes=1))

    users = {}
    for i, (key, name, role, dep) in enumerate(PEOPLE):
        users[key] = User(email=email(key), username=key, full_name=name, hashed_password=_password(), role=Role[role],
                          department=dep, auth_subject=f"USER{i + 40}", fingerprint_enrolled_at=now, face_enrolled_at=now)
        db.add(users[key])
    labs = {}
    for code, name, loc, cap, active in LABS:
        labs[code] = Lab(code=code, name=name, location=loc, capacity=cap, is_active=active, has_controller=code == "LAB_01")
        db.add(labs[code])
    db.flush()
    lab = labs["LAB_01"]

    # ------------------------------------------------------------------------------------------------- devices ---
    fresh = 8 if scenario != "stale" else 1200
    D = DeviceType
    old_day = timedelta(days=35)

    def dev(uid, name, typ, seen, fw=None, cs=None, closed=None, ip=None):
        on = seen is not None and seen < timedelta(seconds=90)
        d = Device(device_uid=uid, name=name, device_type=typ, lab_id=lab.id, is_online=on, firmware_version=fw,
                   last_seen_at=now - seen if seen is not None else None, component_state=cs, door_closed=closed, ip_address=ip)
        db.add(d)
        return d
    s = timedelta(seconds=fresh)
    dev("MASTER_LAB01", "Door Controller (Master ESP32)", D.MASTER_CONTROLLER, s, "portal-1.3",
        {"rfid": True, "camera": True, "fingerprint": True, "relay_locked": True, "emergency_version": 3}, closed=True, ip="10.0.0.11")
    dev("CAM_LAB01", "Entry Camera (ESP32-CAM)", D.CAMERA, s, ip="10.0.0.12")
    dev("FACESRV_01", "Face Recognition Server", D.FACE_SERVER, None)
    env = dev("ENV_LAB01", "Environment node", D.SENSOR_NODE, s, "env-0.1.1",
              {"mq_1": True, "dht22": True, "flame": True, "pir_1": True, "pir_2": True}, ip="10.0.0.13")
    binnode = dev("BIN_NODE_1", "BIN_NODE_1", D.SENSOR_NODE, s, "bin-0.6",
                  {"lcd": True, "hx711": True, "calibrated": True, "uptime_s": 3987}, ip="10.0.0.14")
    reuse = dev("REUSE_BIN_1", "REUSE_BIN_1", D.SENSOR_NODE, s, "reuse-mod-0.10",
                {"lcd": True, "mode": "FULL_SYSTEM_MODE", "fault": "NONE", "hx711": True, "pn532": True, "weight_g": 167,
                 "lid_closed": True, "reusable_bin": True, "scale_calibrated": True, "servo_calibrated": True}, ip="10.0.0.15")
    ur = dev("UR5E_01", "UR5e (physical)", D.ROBOT, old_day, "robot-collector-0.2 (ur)",
             {"q": [-1.9, -2.5, 1.0, -3.1, -1.5, -5.8], "model": "UR5e", "state": "TELEMETRY_STALE", "source": "RTDE",
              "home": "UNKNOWN", "joints_moving": [False] * 6, "extra": {"robot_mode": 3, "program_state": "STOPPED"}})
    dev("FANUC_01", "FANUC ER-4iA (physical)", D.ROBOT, old_day, "robot-collector-0.2 (fanuc)",
        {"q": [0.4, -0.6, -0.6, 0.1, -1.5, -0.3], "model": "FANUC", "state": "TELEMETRY_STALE", "source": "FANUC_WEB",
         "home": "UNKNOWN", "joints_moving": [False] * 6})
    dev("UR5E_SIM", "UR5e (simulation)", D.ROBOT, timedelta(days=80), cs={"source": "SIMULATION"})
    dev("FANUC_SIM", "FANUC (simulation)", D.ROBOT, timedelta(days=80), cs={"source": "SIMULATION"})
    cam = {"fps": 6.9, "port": 5100, "people": 1, "source_ok": True, "zones": [], "named": [], "unknown": 1,
           "metrics": {"analysis_fps": 6.9, "detector_gpu": 1, "input_fps": 14.0, "frame_age_ms_p50": 210.0, "detect_ms_p50": 61.0},
           "activity": [{"text": "Unknown person sitting near PC-06"}]}
    dev("SECCAM_LAB01", "Security camera", D.SECURITY_CAMERA, s, cs=cam)
    dev("SECCAM_LAB02", "Security camera", D.SECURITY_CAMERA, s, cs={**cam, "port": 5101, "people": 0, "fps": 0.0, "source_ok": False,
        "unknown": 0, "activity": [], "metrics": {"analysis_fps": 0.0, "detector_gpu": 1, "input_fps": 0.0}})
    dev("PC_ENG", "LAB OFFICE - ENGINEER PC", D.PC, old_day, "pc-agent-1.0")
    pc6 = dev("PC_GIULAB20-PC8", "PC-06", D.PC, s, "pc-agent-1.1", {"os_user": "student", "user_name": None})
    dev("PC_GIULAB20-PC11", "PC-08", D.PC, s, "pc-agent-1.1", {"os_user": None})
    for uid, name in (("PC_GIULAB20-PC4", "PC-02"), ("PC_GIULAB20-PC12", "PC-09"), ("PC_GIULAB20-PC13", "PC-10"),
                      ("PC_GIULAB20-PC14", "PC-11"), ("PC_GIULAB20-PC17", "PC-13"), ("PC_GIULAB20-PC18", "PC-14"),
                      ("PC_GIULAB20-PC19", "PC-15")):
        dev(uid, name, D.PC, old_day, "pc-agent-1.0")
    db.flush()

    if scenario == "empty":
        db.commit()
        return users

    # ----------------------------------------------------------------------------- bookings, entries, attempts ---
    def book(key, start, end, status="CONFIRMED", where="LAB_01", reason="Project work"):
        b = Booking(user_id=users[key].id, lab_id=labs[where].id, start_time=start, end_time=end, reason=reason,
                    status=BookingStatus[status])
        db.add(b)
        db.flush()
        return b

    def session(key, started, ended=None, booking=None, method="RFID", why=None):
        x = AccessSession(lab_id=lab.id, user_id=users[key].id, booking_id=booking.id if booking else None,
                          entry_method=AuthMethod[method], second_factor=AuthMethod.FINGERPRINT, started_at=started,
                          door_opened_at=started, door_closed_at=started + timedelta(seconds=9), ended_at=ended,
                          end_reason=SessionEndReason[why] if why else None)
        db.add(x)
        db.add(AccessEvent(event_type=EventType.ACCESS_GRANTED, lab_id=lab.id, user_id=users[key].id, booking_id=booking.id if booking else None,
                           method=AuthMethod[method], result=AccessResult.GRANTED, created_at=started))
        return x
    b_in = book("inside", ago(minutes=60), now + timedelta(hours=6))
    b_in.first_entry_at = b_in.last_entry_at = today(minutes=40)
    b_in.entry_count = 1
    session("inside", today(minutes=40), booking=b_in, method="QR")
    book("booked", ago(minutes=30), now + timedelta(hours=6), where="LAB_06", reason="Soldering")
    book("later", now + timedelta(days=1), now + timedelta(days=1, hours=2), reason="Robot demo")
    yesterday = midnight - timedelta(days=1)                                                  # 10:00 to 12:00, whatever the hour is now
    b_left = book("left", yesterday + timedelta(hours=10), yesterday + timedelta(hours=12), status="COMPLETED")
    session("left", yesterday + timedelta(hours=10), ended=yesterday + timedelta(hours=12), booking=b_left, why="EXIT_RECORDED")
    session("old", ago(days=3))
    book("asker", now + timedelta(days=2), now + timedelta(days=2, hours=2), reason="Final project")
    for m, why in ((55, "UNKNOWN_CREDENTIAL"), (54, "UNKNOWN_CREDENTIAL"), (300, "BOOKING_NOT_STARTED")):
        db.add(AccessAttempt(lab_id=lab.id, method=AuthMethod.RFID, result=AccessResult.DENIED, created_at=today(minutes=m),
                             denial_reason=DenialReason[why]))
        db.add(AccessEvent(event_type=EventType.ACCESS_DENIED, lab_id=lab.id, method=AuthMethod.RFID, result=AccessResult.DENIED, reason=why,
                           created_at=today(minutes=m)))

    # ------------------------------------------------------------------------------------------------ sensors ---
    t_env = ago(seconds=fresh)
    flame = 1.0 if scenario == "hazard" else 0.0
    for metric, value, unit in (("temperature", 24.6, "C"), ("humidity", 48.0, "%"), ("smoke", 0.0, "state"),
                                ("flame", flame, "state"), ("motion", 1.0, "state")):
        for k in range(3):
            db.add(SensorReading(lab_id=lab.id, device_id=env.id, metric=metric, value=value if k == 0 or metric in
                                 ("temperature", "humidity") else 0.0, unit=unit, recorded_at=t_env - timedelta(seconds=30 * k)))
    db.add(SensorReading(lab_id=lab.id, device_id=pc6.id, metric="pc_cpu_pct", value=17.0, unit="%", recorded_at=t_env))

    # ----------------------------------------------------------------------------------- the consumables scale ---
    screws = scenario == "screws"
    r_tare, r_unit, s_tare, s_unit = 144.43, 0.199, 145.23, 0.5225
    mass = round(s_tare + 41 * s_unit, 2) if screws else round(r_tare + 26 * r_unit, 2)
    b = InventoryBin(code="BIN-R10K", lab_id=lab.id, device_id=binnode.id, item_name="Screws" if screws else "10 kOhm resistors",
                     category="component", tare_g=s_tare if screws else r_tare, unit_mass_g=s_unit if screws else r_unit,
                     noise_g=0.04, calibrated_at=ago(days=38), reorder_qty=5, stock_max=60 if screws else 30, last_mass_g=mass,
                     last_measured_at=ago(seconds=fresh if scenario != "stale" else 1200))
    db.add(b)
    db.flush()
    for name, tare, unit, noise, cal, sel in (("10 kOhm resistors", r_tare, r_unit, 0.04, ago(days=38), not screws),
                                              ("Screws", s_tare, s_unit, 0.04, ago(days=38), screws),
                                              ("Red LEDs", None, None, None, None, False)):
        db.add(InventoryBinItem(bin_id=b.id, item_name=name, category="component", tare_g=tare, unit_mass_g=unit, noise_g=noise,
                                stock_max=60 if name == "Screws" else 30 if unit else None, calibrated_at=cal, is_selected=sel))
    for k in range(5):
        db.add(InventoryMeasurement(bin_id=b.id, mass_g=mass, recorded_at=ago(seconds=fresh + 60 * k)))
    db.add(InventoryTransaction(bin_id=b.id, kind="WITHDRAWAL", delta_mass_g=-0.8, delta_qty_est=-4, qty_est_after=26,
                                user_id=users["inside"].id, booking_id=b_in.id, attribution="SINGLE_OCCUPANT", recorded_at=today(minutes=25)))
    db.add(InventoryTransaction(bin_id=b.id, kind="REFILL", delta_mass_g=1.99, delta_qty_est=10, qty_est_after=30,
                                attribution="NOBODY_INSIDE", recorded_at=ago(days=2)))

    # ------------------------------------------------------------------------------- equipment and borrowed items ---
    for tag, name, cat, where in (("RB-001", "UR5e Collaborative Arm", "Manipulator", "LAB_01"),
                                  ("RB-002", "FANUC ER-4iA", "Manipulator", "LAB_01"),
                                  ("RB-003", "Belt Conveyor Module", "Automation", "LAB_01"),
                                  ("EL-014", "Rigol DS1054Z Oscilloscope", "Instrument", "LAB_06"),
                                  ("PLC-001", "Siemens S7-1200 Trainer", "PLC", "LAB_02"),
                                  ("MT-002", "Prusa MK4 3D Printer", "Fabrication", "LAB_04")):
        db.add(Asset(asset_tag=tag, name=name, category=cat, lab_id=labs[where].id, status=AssetStatus.AVAILABLE))
    lent = Asset(asset_tag="BATTERY-01", name="Battery", category="Engineering", lab_id=lab.id, status=AssetStatus.CHECKED_OUT,
                 bin_item=True, holder_id=users["inside"].id, checked_out_at=today(minutes=20), unit_mass_g=45.0)
    db.add(lent)
    for tag, name in (("ESP32-01", "ESP32 1"), ("RB-BIN-001", "Breadboard 1"), ("RB-BIN-002", "Breadboard 2")):
        db.add(Asset(asset_tag=tag, name=name, category="Tool", lab_id=lab.id, status=AssetStatus.AVAILABLE, bin_item=True))
    db.flush()
    db.add(AssetTransaction(asset_id=lent.id, user_id=users["inside"].id, lab_id=lab.id, action="CHECKOUT", created_at=today(minutes=20),
                            booking_id=b_in.id, device_id=reuse.id, source="REUSABLE_BIN"))

    # --------------------------------------------------------------------------------------------- faults, alerts ---
    for n, (cat, sev, st, title, days, d) in enumerate((
            ("MALFUNCTION", "HIGH", "OPEN", "UR5e gripper cable is loose", 4, ur),
            ("NETWORK", "MEDIUM", "IN_PROGRESS", "PC-09 does not reach the network", 9, None),
            ("DAMAGED", "MEDIUM", "RESOLVED", "Breadboard 2 has a broken rail", 20, None)), 1):
        db.add(Issue(ticket_number=f"ISS-2026-{n:06d}", reporter_id=users["asker"].id, lab_id=lab.id, category=IssueCategory[cat],
                     severity=IssueSeverity[sev], status=IssueStatus[st], title=title, description=title + ".", created_at=ago(days=days),
                     device_id=d.id if d is not None else None, resolved_at=ago(days=18) if st == "RESOLVED" else None))
    db.add(Alert(lab_id=lab.id, device_id=ur.id, severity=AlertSeverity.WARNING, title="UR5e (physical) is offline",
                 detail="No report from the robot collector.", created_at=now - old_day, dedupe_key=f"offline:{ur.id}", occurrences=1))
    for days, hours in ((7, 0), (7, 1), (6, 3)):
        db.add(Alert(lab_id=lab.id, device_id=env.id, severity=AlertSeverity.CRITICAL, title="Flame indication at LAB_01",
                     detail="The flame sensor triggered.", created_at=ago(days=days, hours=hours), is_resolved=True, state="RESOLVED",
                     resolved_at=ago(days=days, hours=hours - 1 if hours else 0), occurrences=2))
    if scenario == "hazard":
        db.add(Alert(lab_id=lab.id, device_id=env.id, severity=AlertSeverity.CRITICAL, title="Flame indication at LAB_01",
                     detail="The flame sensor triggered. It is supplementary only: check the room and follow the building procedure.",
                     created_at=ago(minutes=1), dedupe_key=f"env:{lab.id}:flame", occurrences=1))
    db.commit()
    return users
