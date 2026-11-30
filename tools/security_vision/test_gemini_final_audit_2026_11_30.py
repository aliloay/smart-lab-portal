"""Gemini final audit 30 Nov 2026 (AUD-23..25): three paths that could name the wrong person. Built from Gemini's
proof tests (reports/gemini-final-audit-616b998-2026-11-30/tests), asserting the FIXED behaviour."""
import numpy as np

import crosscam
import vision


class _Floor:
    def feet(self, box, w, h):
        return (2.0, 4.0)


def test_aud23_desk_never_names_a_track_vetoed_for_that_name():
    lab = vision.Labeler()
    occupants = [{"auth_subject": "USER5", "name": "Dr. Hemaly", "role": "LAB_STAFF", "entered_at": 180.0}]
    known = {"USER5": occupants[0]}
    t = vision.Track(id=2, box=(100, 100, 100, 150), first_seen=190.0, last_seen=200.0, hits=10,
                     not_names=frozenset({"USER5"}))                 # seen together with USER5 earlier
    lab.home_desk([t], {"USER5": ["PC-09"]}, {"PC-09": (110, 110, 80, 120)}, occupants, known, now=200.0)
    assert t.label is None


def test_aud24_a_vetoed_name_is_not_brought_back_by_the_other_cameras_copy():
    lab = vision.Labeler()
    base = np.zeros(128, dtype=np.float32); base[0] = 1.0
    other = np.zeros(128, dtype=np.float32); other[0] = -1.0
    lab.identities["USER1"] = vision.Identity(vision.Look(color=None, deep=base), samples=10)
    t = vision.Track(id=1, box=(100, 100, 100, 220), first_seen=10.0, last_seen=12.0, hits=10,
                     look=vision.Look(color=None, deep=other))
    lab._give(t, {"auth_subject": "USER1", "name": "Ali", "role": "STUDENT"}, "door", how="door")
    for _ in range(lab.VETO_CHECKS):
        lab._veto([t])
    assert t.label is None and t.vetoed("USER1")
    cc = crosscam.CrossCam(peer_url=None, key="k", floor=_Floor())
    for step in range(crosscam.STABLE_PASSES):
        now = 13.0 + step * 0.2
        cc.peer = {"t": now, "frame_t": now, "calibrated": True, "tracks": [{
            "id": 9, "floor": (2.05, 4.02), "desk": None, "seat": None, "doubt": None, "label": "USER1",
            "name": "Ali", "role": "STUDENT", "source": "peer", "state": "DOOR_CONFIRMED", "crowded": False,
            "deep": other.tolist()}]}
        cc.share([t], w=1920, h=1080, now=now, labeler=lab)
    assert t.label != "USER1" or t.source in vision.Labeler.GUESS_SOURCES


def test_aud25_elimination_without_a_floor_position_is_only_a_guess():
    lab = vision.Labeler()
    known_track = vision.Track(id=10, box=(100, 100, 100, 220), first_seen=50.0, last_seen=50.0, hits=10)
    lab._give(known_track, {"auth_subject": "USER6", "name": "Omar", "role": "STUDENT"}, "door", how="door")
    a = np.zeros(128, dtype=np.float32); a[0] = 1.0
    b = np.zeros(128, dtype=np.float32); b[0] = 0.5; b[1] = float(np.sqrt(1 - 0.25))
    edge = vision.Track(id=11, box=(400, 880, 100, 200), first_seen=50.0, last_seen=50.0, hits=10,
                        look=vision.Look(color=None, deep=b))       # feet at the frame edge: no floor position
    cc = crosscam.CrossCam(peer_url=None, key="k", floor=_Floor())
    for step in range(crosscam.ELIM_PASSES):
        now = 50.0 + step * 0.2
        cc.peer = {"t": now, "frame_t": now, "calibrated": True, "tracks": [
            {"id": 1, "floor": (2.0, 4.0), "desk": None, "seat": None, "doubt": None, "label": "USER6", "name": "Omar",
             "role": "STUDENT", "source": "door", "state": "DOOR_CONFIRMED", "crowded": False, "deep": None},
            {"id": 2, "floor": None, "desk": None, "seat": None, "doubt": None, "label": "USER1", "name": "Ali",
             "role": "STUDENT", "source": "door", "state": "DOOR_CONFIRMED", "crowded": False, "deep": a.tolist()}]}
        cc.share([known_track, edge], w=1920, h=1080, now=now, labeler=lab)
    assert edge.source != "peer"                                    # never a confirmed name without the floor check
