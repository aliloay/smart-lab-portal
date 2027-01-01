"""
Seed the database with the real laboratory, the two enrolled users, and the
devices that already exist on the bench.

The auth_subject values (USER1 / USER2) are taken from the
working firmware - they are the join between this database and the embedded
system, so they must match exactly.

Run:  python seed.py
"""
from datetime import datetime, timezone

from sqlalchemy import select

from app.core.security import hash_password
from app.db.schema_check import check_schema, is_alembic_managed
from app.db.session import Base, SessionLocal, engine
from app.models import (Asset, AssetStatus, Device, DeviceType, Lab,
                        RfidCredential, Role, RoleRow, User)

# Seeding a migrated database that is behind the code would write into an
# old schema; stop and say so instead.
if is_alembic_managed(engine):
    check_schema(engine)
else:
    Base.metadata.create_all(engine)
db = SessionLocal()


def get_or_create(model, defaults=None, **kw):
    obj = db.scalar(select(model).filter_by(**kw))
    if obj:
        return obj, False
    obj = model(**{**kw, **(defaults or {})})
    db.add(obj)
    db.flush()
    return obj, True


# --- roles ------------------------------------------------------------------
for r, desc in [("STUDENT", "Books laboratories and opens doors they booked"),
                ("LAB_STAFF", "Manages bookings, assets and alerts"),
                ("ADMIN", "Full administrative control")]:
    get_or_create(RoleRow, {"description": desc}, name=r)

# --- users ------------------------------------------------------------------
# Initial passwords (2026-10-27 security audit): never a password printed in the repository. Taken from
# SEED_ADMIN_PASSWORD / SEED_STAFF_PASSWORD / SEED_STUDENT_PASSWORD when set, else a random one that nobody
# knows - set it with `docker compose exec backend python set_password.py <email>`. Only NEW accounts get one:
# get_or_create never touches an existing account's password.
import os  # noqa: E402
import secrets  # noqa: E402


def initial_password(kind: str) -> str:
    return os.environ.get(f"SEED_{kind}_PASSWORD", "") or secrets.token_urlsafe(18)


def person(subject: str, fallback: str) -> str:
    """Names of real people do not belong in a public file: SEED_USER1_NAME, SEED_USER2_NAME, SEED_USER5_NAME
    or a neutral name. Only for NEW accounts, an existing account keeps its name."""
    return os.environ.get(f"SEED_{subject}_NAME", "") or fallback


# auth_subject MUST match the face-server labels and the firmware's
# authorizedUsers[].name, or step 2 can never be bound to step 1.
admin, _ = get_or_create(
    User, {
        "full_name": "System Administrator",
        "hashed_password": hash_password(initial_password("ADMIN")),
        "role": Role.ADMIN,
        "department": "Robotics & Automation",
    }, email="admin@giu-uni.de")

ali, _ = get_or_create(
    User, {
        "full_name": person("USER1", "Student One"),
        "hashed_password": hash_password(initial_password("STUDENT")),
        "role": Role.STUDENT,
        "auth_subject": "USER1",
        "student_id": "GIU-RAE-2023",
        "department": "Robotics & Automation Engineering",
    }, email="ali@giu-uni.de")

ramy, _ = get_or_create(
    User, {
        "full_name": person("USER2", "Laboratory Supervisor"),
        "hashed_password": hash_password(initial_password("STAFF")),
        "role": Role.LAB_STAFF,
        "auth_subject": "USER2",
        "department": "Robotics & Automation Engineering",
    }, email="ramy@giu-uni.de")

# The lab engineer: lab staff (controls the lab PCs from the portal); his own
# master PC is marked from the Equipment page once its agent reports, and is
# then controlled by an administrator only. Face photos are added later.
get_or_create(
    User, {
        "full_name": person("USER5", "Laboratory Engineer"),
        "hashed_password": hash_password(initial_password("STAFF")),
        "role": Role.LAB_STAFF,
        "auth_subject": "USER5",
        "department": "Lab engineering",
    }, email="hemaly@giu-uni.de")

# USER1 and USER2 are the two people physically enrolled on the door today:
# fingerprint slots 1 and 2 on the sensor, face labels USER1/USER2 on the
# face server. Record that (only if not recorded yet) so they are not told
# to "finish their lab access setup". Everyone else starts as pending.
from datetime import datetime, timezone  # noqa: E402
for enrolled in (ali, ramy):
    if enrolled.fingerprint_enrolled_at is None:
        enrolled.fingerprint_enrolled_at = datetime.now(timezone.utc)
    if enrolled.face_enrolled_at is None:
        enrolled.face_enrolled_at = datetime.now(timezone.utc)

# --- labs -------------------------------------------------------------------
# The real GIU laboratories.
#
# LABS are the bookable entity, not majors. A booking reserves a physical room
# with a door, and a QR token is bound to one lab_id - so a discipline cannot
# be the unit of reservation. `category` exists purely so students can browse
# by field.
#
# has_controller marks the laboratories that actually have door hardware.
# Exactly one does today. The portal shows "No door hardware" for the rest
# rather than implying a lock that is not there.
LAB_SPECS = [
    # code,     name,                                   category,                 location,               cap, hw
    ("LAB_01", "Robotics & Industrial Automation Laboratory", "Robotics & Automation",
     "UR5e and FANUC industrial arms, conveyor systems and automation cells with "
     "workstation PCs.", "Building C, Level 2", 16, True),

    ("LAB_02", "PLC & Control Systems Laboratory", "Robotics & Automation",
     "Siemens S7-1200 trainer benches for programmable logic control and SCADA.",
     "Building C, Level 1", 20, False),

    ("LAB_03", "Production Engineering Laboratory", "Manufacturing",
     "Drilling, bending and forming machines for conventional manufacturing "
     "processes.", "Building B, Ground Floor", 18, False),

    ("LAB_04", "Materials Testing Laboratory", "Materials",
     "Tensile testing machines, materials characterisation equipment and 3D "
     "printers.", "Building B, Level 1", 14, False),

    ("LAB_05", "Automotive Engineering Laboratory", "Automotive",
     "Two sectioned electric vehicles for powertrain and systems teaching.",
     "Building A, Ground Floor", 12, False),

    ("LAB_06", "Electronics & PCB Laboratory", "Electrical",
     "Soldering stations, PCB assembly and electronics prototyping benches.",
     "Building D, Level 1", 20, False),

    ("LAB_07", "Microcontrollers Laboratory", "Electrical",
     "Microcontroller development kits with Proteus simulation workstations.",
     "Building D, Level 2", 24, False),

    ("LAB_08", "Electrical Power Laboratory", "Power",
     "Electrical machines, motors and power systems test benches.",
     "Building D, Ground Floor", 16, False),

    ("LAB_09", "Design & Fabrication Laboratory", "Design",
     "Jewellery furnace, woodworking, laser and heat cutting equipment.",
     "Building E, Ground Floor", 12, False),

    ("LAB_10", "CAD & Digital Design Laboratory", "Design",
     "Workstations for AutoCAD, Fusion 360 and 3D modelling.",
     "Building E, Level 1", 26, False),

    ("LAB_11", "Fashion & Textiles Laboratory", "Fashion",
     "Sewing and garment construction equipment.",
     "Building E, Level 2", 18, False),
]

labs = {}
for code, name, category, desc, location, cap, hw in LAB_SPECS:
    lab, _ = get_or_create(Lab, {
        "name": name,
        "category": category,
        "description": desc,
        "location": location,
        "capacity": cap,
        "has_controller": hw,
        "exclusive_booking": True,
        # False preserves the existing local RFID + biometric behaviour
        # exactly. Set True to require an active booking for RFID entry.
        "require_booking_for_rfid": False,
    }, code=code)
    labs[code] = lab

robotics = labs["LAB_01"]

# --- RFID credentials --------------------------------------------------------
# Real card UIDs do not belong in a public file. Set SEED_CARD_1_UID / SEED_CARD_2_UID to seed the two
# built-in cards; otherwise enroll cards in the portal.
for env, label, owner in (("SEED_CARD_1_UID", "Blue tag", ali), ("SEED_CARD_2_UID", "White card", ramy)):
    uid = os.environ.get(env, "").upper().replace(":", "").replace(" ", "")
    if uid:
        get_or_create(RfidCredential, {"label": label, "user_id": owner.id}, uid_hex=uid)

# --- devices on the bench ---------------------------------------------------
get_or_create(Device, {
    "name": "Door Controller (Master ESP32)",
    "device_type": DeviceType.MASTER_CONTROLLER,
    "lab_id": robotics.id,
}, device_uid="MASTER_LAB01")

get_or_create(Device, {
    "name": "Entry Camera (ESP32-CAM)",
    "device_type": DeviceType.CAMERA,
    "lab_id": robotics.id,
    "ip_address": "192.168.1.150",
}, device_uid="CAM_LAB01")

get_or_create(Device, {
    "name": "Face Recognition Server",
    "device_type": DeviceType.FACE_SERVER,
    "lab_id": robotics.id,
    "ip_address": "192.168.1.200",
}, device_uid="FACESRV_01")

# --- equipment ---------------------------------------------------------------
ASSETS = [
    ("RB-001", "UR5e Collaborative Arm",        "Manipulator",  "LAB_01"),
    ("RB-002", "FANUC ER-4iA",                  "Manipulator",  "LAB_01"),
    ("RB-003", "Belt Conveyor Module",          "Automation",   "LAB_01"),
    ("PLC-001", "Siemens S7-1200 Trainer",      "PLC",          "LAB_02"),
    ("PLC-002", "HMI Panel KTP700",             "PLC",          "LAB_02"),
    ("PR-001", "Pillar Drilling Machine",       "Machine tool", "LAB_03"),
    ("PR-002", "Sheet Metal Bending Brake",     "Machine tool", "LAB_03"),
    ("MT-001", "Universal Tensile Tester",      "Instrument",   "LAB_04"),
    ("MT-002", "Prusa MK4 3D Printer",          "Fabrication",  "LAB_04"),
    ("AU-001", "Sectioned EV Powertrain Rig",   "Vehicle",      "LAB_05"),
    ("EL-014", "Rigol DS1054Z Oscilloscope",    "Instrument",   "LAB_06"),
    ("EL-021", "Hot Air Rework Station",        "Tool",         "LAB_06"),
    ("MC-001", "STM32 Nucleo Development Kit",  "Dev board",    "LAB_07"),
    ("PW-001", "Three-Phase Induction Motor Rig", "Machine",    "LAB_08"),
    ("DS-001", "CO2 Laser Cutter",              "Fabrication",  "LAB_10"),
    ("TX-001", "Industrial Overlock Machine",   "Textile",      "LAB_11"),
    # The door's own hardware, as wired in firmware/SmartLab_Master_Portal.
    # Registered as equipment so a failing reader can be reported against
    # the actual part rather than as a vague "door problem".
    ("AC-001", "PN532 V3 NFC/RFID Reader (HW-147)", "Access control", "LAB_01"),
    ("AC-002", "AS608 Fingerprint Sensor",      "Access control", "LAB_01"),
    ("AC-003", "ESP32-CAM Entry Camera",        "Access control", "LAB_01"),
    ("AC-004", "12V Solenoid Door Lock",        "Access control", "LAB_01"),
    ("AC-005", "MC-38 Door Reed Sensor",        "Access control", "LAB_01"),
    ("AC-006", "Door Relay Module",             "Access control", "LAB_01"),
    ("AC-007", "ESP32 Master Controller",       "Access control", "LAB_01"),
]
for tag, name, cat, lab_code in ASSETS:
    target = labs.get(lab_code)
    if target is None:
        continue
    get_or_create(Asset, {"name": name, "category": cat,
                          "lab_id": target.id,
                          "status": AssetStatus.AVAILABLE}, asset_tag=tag)

db.commit()

print("Seed complete.")
print()
print("  Accounts: admin@giu-uni.de (ADMIN), ali@giu-uni.de (STUDENT, USER1), ramy@giu-uni.de (LAB_STAFF, USER2).")
print("  New accounts use SEED_*_PASSWORD or a random password; set one with:")
print("    docker compose exec backend python set_password.py <email>")
print()
print(f"  Labs: {len(LAB_SPECS)} seeded. LAB_01 is the only one with door hardware.")
db.close()
