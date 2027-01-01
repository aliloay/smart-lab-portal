"""
A stand-in for the cameras: the lab's own person detector, on the graphics card, on public pictures (30 Dec 2026).

It analyses pictures at the pace of the real cameras (7 per second and camera) and writes once per second how many it
managed and how long each took. With it, the effect of a language model on the cameras can be measured without a camera,
without a person in the picture and without touching the running camera programs.

    py tools/assistant_eval/vision_load.py --model <yolo26s.onnx> --pictures <folder> --cams 2 --out load.jsonl [--seconds 60]
Ends after --seconds or when its standard input is closed.
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import sys
import threading
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "security_vision"))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--pictures", required=True)
    ap.add_argument("--cams", type=int, default=2)
    ap.add_argument("--fps", type=float, default=7.0)
    ap.add_argument("--out", required=True)
    ap.add_argument("--seconds", type=float, default=3600)
    a = ap.parse_args()
    import cv2
    from vision import Yolo26Detector
    pics = [cv2.imread(p) for p in sorted(glob.glob(os.path.join(a.pictures, "*.jpg")))[:24]]
    pics = [cv2.resize(p, (960, 540)) for p in pics if p is not None]
    det = Yolo26Detector(a.model)
    stop = threading.Event()
    threading.Thread(target=lambda: (sys.stdin.read(), stop.set()), daemon=True).start()
    lock, ms, late = threading.Lock(), [], []

    def camera(n: int) -> None:
        step, due, i = 1.0 / a.fps, time.perf_counter() + n * 0.5 / a.fps, n * 5
        while not stop.is_set():
            now = time.perf_counter()
            if now < due:
                time.sleep(due - now)
            t = time.perf_counter()
            det.detect(pics[i % len(pics)])
            done = time.perf_counter()
            with lock:
                ms.append((done - t) * 1000)
                late.append((done - due) * 1000)               # the age of the picture when its boxes are ready
            i += 1
            due = max(due + step, done - step)                  # a camera skips pictures it has no time for, it does not queue them
    for n in range(a.cams):
        threading.Thread(target=camera, args=(n,), daemon=True).start()
    with open(a.out, "w", encoding="utf-8") as f:
        f.write(json.dumps({"engine": det.engine, "cams": a.cams, "fps_wanted": a.fps}) + "\n")
        f.flush()
        end, tick = time.time() + a.seconds, time.perf_counter()
        while not stop.is_set() and time.time() < end:
            time.sleep(1.0)
            with lock:
                got, old = ms[:], late[:]
                ms.clear()
                late.clear()
            dt, tick = time.perf_counter() - tick, time.perf_counter()
            f.write(json.dumps({"t": time.time(), "per_s_and_camera": round(len(got) / dt / a.cams, 2), "ms": [round(x, 1) for x in got], "age_ms": [round(x, 1) for x in old]}) + "\n")
            f.flush()
    stop.set()


if __name__ == "__main__":
    main()
