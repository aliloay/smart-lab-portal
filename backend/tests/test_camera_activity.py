"""Live activity lines (2026-11-11): camera -> /security/state -> camera list and the assistant's instant answer."""
import json
from datetime import datetime, timezone

from app.models import Device, DeviceType
from tests.conftest import auth_headers

LINES = [{"track_id": 3, "label": "USER1", "who": "Ali ?", "colour": "green", "posture": "standing",
          "near": "UR5e", "named": True, "text": "Ali ? (green top) - standing - most likely at UR5e"},
         {"track_id": 9, "label": None, "who": "Person 9", "colour": "blue", "posture": "bending or crouching",
          "near": None, "named": False, "text": "Person 9 (blue top) - bending or crouching", "extra": "dropped"}]


def _camera(db, lab):
    d = Device(device_uid="SECCAM_T", name="Camera T", lab_id=lab.id, device_type=DeviceType.SECURITY_CAMERA,
               last_seen_at=datetime.now(timezone.utc), component_state={"port": 5100})
    db.add(d)
    db.commit()
    return d


def test_activity_travels_to_the_camera_list_and_the_instant_answer(client, db, lab, staff, device_headers):
    _camera(db, lab)
    r = client.post("/api/security/state", headers=device_headers,
                    json={"device_uid": "SECCAM_T", "fps": 9, "people": 2, "named": [], "unknown": 2,
                          "activity": LINES})
    assert r.status_code == 200, r.text
    h = auth_headers(client, staff.email)
    cam = next(c for c in client.get("/api/security/cameras", headers=h).json() if c["device_uid"] == "SECCAM_T")
    assert [a["text"] for a in cam["activity"]] == [LINES[0]["text"], LINES[1]["text"]]
    assert "extra" not in cam["activity"][1]                         # only the known fields are kept
    ans = client.post("/api/ai/ask", headers=h, json={"question": "what is everyone doing right now?"}).json()
    # 2026-12-29: what the picture shows, without the names the camera guessed ("Ali ?")
    assert ans["instant"] is True and ans["answer"] == "Camera T sees 2 people: one standing near the UR5e and one bending or crouching."
    assert "Ali" not in json.dumps(ans) and "USER1" not in json.dumps(ans) and "do not confirm who somebody is" in ans["limitations"][0]


def test_activity_is_bounded_and_students_cannot_read_the_cameras(client, db, lab, alice, device_headers):
    _camera(db, lab)
    many = [{"track_id": i, "text": "x" * 400} for i in range(21)]
    assert client.post("/api/security/state", headers=device_headers,
                       json={"device_uid": "SECCAM_T", "activity": many}).status_code == 422     # at most 20 lines
    assert client.get("/api/security/cameras", headers=auth_headers(client, alice.email)).status_code == 403


def test_calibration_status_reaches_the_camera_list_and_unknown_values_are_dropped(client, db, lab, staff,
                                                                                  device_headers):
    """2026-11-12: startup box alignment status per camera (settling / calibrating / calibrated / needs_review)."""
    _camera(db, lab)
    cal = {"state": "needs_review", "reason": "the room could not be matched reliably (31 matching points)",
           "connected_s": 320, "state_s": 12, "last_check_s": 2, "last_success_s": None, "boxes_moved": 0,
           "path": "C:/secret/anchor.npz"}
    assert client.post("/api/security/state", headers=device_headers,
                       json={"device_uid": "SECCAM_T", "calibration": cal}).status_code == 200
    h = auth_headers(client, staff.email)
    cam = next(c for c in client.get("/api/security/cameras", headers=h).json() if c["device_uid"] == "SECCAM_T")
    assert cam["calibration"]["state"] == "needs_review" and cam["calibration"]["connected_s"] == 320
    assert "path" not in cam["calibration"]                          # only the known fields, no file paths
    client.post("/api/security/state", headers=device_headers,
                json={"device_uid": "SECCAM_T", "calibration": {"state": "hacked", "reason": "x"}})
    cam = next(c for c in client.get("/api/security/cameras", headers=h).json() if c["device_uid"] == "SECCAM_T")
    assert cam["calibration"] is None                                # an unknown state is not shown


def test_argon_partial_pose_metadata_is_accepted_and_kept_validated(client, db, lab, staff, device_headers):
    """Integration contract 2026-11-18: the camera (activity.py) also sends "partial" and a per-joint
    "pose_visibility" map (box-geometry PREDICTED / OCCLUDED / OUT_OF_FRAME). First contract (release RC, b685a43):
    accepted but dropped. Superseded the same day by 77b0702 (merged 19 Nov): kept, but only when well formed (known
    joints and states, finite 0-1 confidence; extra keys such as "basis" dropped) so Security can show
    "not seen: ankles" - see test_security_visibility.py. Unknown fields are still dropped, never a 422."""
    _camera(db, lab)
    line = {"track_id": 7, "label": "USER6", "who": "Theo", "colour": "black", "posture": "upper body in view",
            "near": None, "named": True, "text": "Theo (black top) - upper body in view", "lab_no": 2, "at": False,
            "size": 0.19, "hint": None, "partial": True,
            "pose_visibility": {"head": {"state": "PREDICTED", "confidence": 0.5, "xy": [470.0, 437.0],
                                         "basis": "box_geometry"},
                                "ankles": {"state": "OUT_OF_FRAME", "confidence": 0.0, "xy": None,
                                           "basis": "box_geometry"}}}
    r = client.post("/api/security/state", headers=device_headers,
                    json={"device_uid": "SECCAM_T", "fps": 9, "people": 1, "named": [], "unknown": 0,
                          "activity": [line]})
    assert r.status_code == 200, r.text
    cam = next(c for c in client.get("/api/security/cameras", headers=auth_headers(client, staff.email)).json()
               if c["device_uid"] == "SECCAM_T")
    kept = cam["activity"][0]
    assert kept["posture"] == "upper body in view" and kept["lab_no"] == 2
    assert kept["partial"] is True
    assert kept["pose_visibility"] == {"head": {"state": "PREDICTED", "confidence": 0.5, "xy": [470.0, 437.0]},
                                       "ankles": {"state": "OUT_OF_FRAME", "confidence": 0.0}}
