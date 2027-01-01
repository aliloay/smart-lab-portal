"""
Security camera vision: detection, tracking, name labels, equipment zones.

Pure functions and small classes with no network or camera access, so each
piece can be tested on its own (test_vision.py). security_vision.py wires
them to the camera, the portal and the HTTP endpoints.

    Detector      YOLOX-S (OpenCV model zoo, ONNX) on the CPU through cv2.dnn
    Appearance    what a person looks like: clothing / hair colours, plus a
                  body re-identification model when its file is present
    Tracker       keeps an id on each person from frame to frame (overlap,
                  motion and appearance)
    Labeler       puts a name on a track only when the door data makes it
                  certain, then LOCKS it to that person's look: names follow
                  the person through crossings and short disappearances;
                  otherwise the track stays "Unknown"
    ZoneWatcher   compares each equipment box with how it normally looks
"""
from __future__ import annotations

import itertools
import math
import threading
import time
from dataclasses import dataclass, field
from typing import Optional

import os

import cv2
import numpy as np

# COCO class ids the security view cares about (the model knows 80).
PERSON = 0
SHOWN = {0: "person", 62: "monitor", 63: "laptop", 66: "keyboard", 64: "mouse"}


# --------------------------------------------------------------- detector ---
# ONE GPU user at a time. The NVIDIA driver (nvwgf2umx.dll) crashed python with an access violation
# when a second DirectML model was created/run while analysis used the GPU (4 crashes at the lab
# 2026-10-14; reproduced: 2 of 2 runs crash without this lock). Every DirectML session creation and
# run below takes it. Re-entrant; never held while taking another lock.
GPU_LOCK = threading.RLock()


def _gpu_run(sess, feeds):
    with GPU_LOCK:
        return sess.run(None, feeds)[0]


@dataclass
class Detection:
    cls: int
    score: float
    box: tuple  # x, y, w, h in pixels of the analysed frame


class Detector:
    """YOLOX-S, 640x640, 80 COCO classes (opencv_zoo object_detection_yolox)."""

    def __init__(self, path: str, conf: float = 0.45, nms: float = 0.45, size: int = 640):
        self.net = cv2.dnn.readNet(path)
        self.conf, self.nms, self.size = conf, nms, size
        grids, strides = [], []
        for s in (8, 16, 32):
            n = size // s
            xv, yv = np.meshgrid(np.arange(n), np.arange(n))
            grids.append(np.stack((xv, yv), 2).reshape(-1, 2))
            strides.append(np.full((n * n, 1), s))
        self.grids = np.concatenate(grids).astype(np.float32)
        self.strides = np.concatenate(strides).astype(np.float32)

    def detect(self, img: np.ndarray) -> list[Detection]:
        h, w = img.shape[:2]
        r = min(self.size / h, self.size / w)
        nw, nh = int(round(w * r)), int(round(h * r))
        pad = np.full((self.size, self.size, 3), 114, np.uint8)
        pad[:nh, :nw] = cv2.resize(img, (nw, nh), interpolation=cv2.INTER_LINEAR)
        blob = pad.transpose(2, 0, 1)[None].astype(np.float32)   # BGR, 0-255, as YOLOX trains
        self.net.setInput(blob)
        out = self.net.forward()[0]
        xy = (out[:, :2] + self.grids) * self.strides
        wh = np.exp(out[:, 2:4]) * self.strides
        scores = out[:, 4:5] * out[:, 5:]
        cls = scores.argmax(1)
        best = scores[np.arange(len(cls)), cls]
        keep = best > self.conf
        if not keep.any():
            return []
        xy, wh, best, cls = xy[keep], wh[keep], best[keep], cls[keep]
        boxes = np.concatenate([xy - wh / 2, wh], 1) / r
        idx = cv2.dnn.NMSBoxesBatched(boxes.tolist(), best.tolist(), cls.tolist(), self.conf, self.nms)
        dets = []
        for i in np.array(idx).flatten():
            x, y, bw, bh = boxes[i]
            x, y = max(0.0, x), max(0.0, y)
            bw, bh = min(bw, w - x), min(bh, h - y)
            dets.append(Detection(int(cls[i]), float(best[i]), (float(x), float(y), float(bw), float(bh))))
        return dets


class Yolo26Detector:
    """Ultralytics YOLO26 (AGPL-3.0), exported to ONNX, run with ONNX Runtime
    (OpenCV's dnn runs it ~8x slower). Same interface as Detector.
    Output (1, 84, N): cx, cy, w, h on the 640 letterbox + 80 COCO class scores.
    Measured on 30 lab frames (2026-10-12, 8 threads, 640 px, conf 0.45):
    2.97 of 3 people at 147 ms - YOLOX-S needed 510 ms for the same.
    Runs on OpenVINO (CPU) when it is installed: measured 2026-10-13 on 23 lab
    frames, 123 ms vs 160 ms per frame with ONNX Runtime and the SAME people
    found in every frame. OpenVINO's GPU path crashes on this laptop's driver,
    so only its CPU device is used; any OpenVINO failure falls back to ONNX
    Runtime. SMARTLAB_DETECTOR=onnxruntime forces the old engine.
    First choice: the graphics card through DirectML (onnxruntime-directml):
    measured 2026-10-13, NVIDIA GTX 1650 30 ms/frame, same people in all 23
    frames (the Intel iGPU 165 ms - so the fastest DirectML device is picked
    by timing at start-up). SMARTLAB_DETECTOR=openvino skips the GPU."""

    def __init__(self, path: str, conf: float = 0.45, nms: float = 0.45, size: int = 640,
                 threads: int = 8):
        self.conf, self.nms, self.size = conf, nms, size
        # The model's own input shape (H, W): a 544x960 export takes the 960x540 analysis frame at full
        # resolution with no square letterbox (measured 2026-10-25 on 363 reviewed lab people: recall
        # 0.898 -> 0.923, seated 0.88 -> 0.91, small 0.84 -> 0.88; two cameras at 10/s p95 66 -> 73 ms).
        self.in_hw = _onnx_input_hw(path) or (size, size)
        self.engine, self._ov, self.sess = "onnxruntime", None, None
        want = os.environ.get("SMARTLAB_DETECTOR", "gpu").lower()
        if want == "gpu":
            self._try_directml(path)
        if self.sess is None and want in ("gpu", "openvino"):
            try:
                import openvino as ov
                cm = ov.Core().compile_model(path, "CPU", {"PERFORMANCE_HINT": "LATENCY",
                                                           "INFERENCE_NUM_THREADS": threads})
                self._ov, self.engine = cm.create_infer_request(), "openvino-cpu"
            except Exception as e:                          # not installed / failed: old engine
                print(f"[detector] OpenVINO unavailable ({e.__class__.__name__}) - using ONNX Runtime")
        if self._ov is None and self.sess is None:
            import onnxruntime as ort
            so = ort.SessionOptions()
            so.intra_op_num_threads = threads
            self.sess = ort.InferenceSession(path, so, providers=["CPUExecutionProvider"])
            self.input = self.sess.get_inputs()[0].name
        print(f"[detector] YOLO26 on {self.engine}")

    def _try_directml(self, path: str) -> None:
        """The fastest DirectML device (graphics card), if it beats the CPU clearly."""
        with GPU_LOCK:
            self._try_directml_locked(path)

    def _try_directml_locked(self, path: str) -> None:
        try:
            import onnxruntime as ort
            if "DmlExecutionProvider" not in ort.get_available_providers():
                return
            x = np.zeros((1, 3, *self.in_hw), np.float32)
            best = None
            for dev in range(int(os.environ.get("SMARTLAB_DML_DEVICES", "2"))):   # this laptop: iGPU 0, GTX 1650 1
                try:
                    so = ort.SessionOptions()           # whole graph on the GPU or not at all (no silent CPU nodes;
                    so.add_session_config_entry("session.disable_cpu_ep_fallback", "1")   # verified 2026-10-14)
                    s = ort.InferenceSession(path, so, providers=[("DmlExecutionProvider", {"device_id": dev})])
                except Exception:
                    break                                   # no more devices
                i = s.get_inputs()[0].name
                s.run(None, {i: x})
                t = time.perf_counter()
                for _ in range(3):
                    s.run(None, {i: x})
                ms = (time.perf_counter() - t) / 3 * 1000
                if best is None or ms < best[0]:
                    best = (ms, dev, s, i)
            # The GPU wakes from its idle power state (P8) slowly: one timing at start-up said
            # >80 ms and the detector ran on the CPU all session (lab 2026-10-14, 23 ms when
            # re-tested). Re-measure the best device a few times before giving up.
            tries = 0
            while best and best[0] >= 80 and tries < 4:
                tries += 1
                time.sleep(1.5)
                xb = np.zeros((1, 3, *self.in_hw), np.float32)
                t = time.perf_counter()
                for _ in range(3):
                    best[2].run(None, {best[3]: xb})
                best = (min(best[0], (time.perf_counter() - t) / 3 * 1000), best[1], best[2], best[3])
            if best and best[0] >= 80:
                print(f"[detector] GPU {best[1]} measured {best[0]:.0f} ms (limit 80) - using the CPU")
            if best and best[0] < 80:                       # a real GPU, not slower than the CPU
                _, dev, self.sess, self.input = best
                self.engine = f"directml-gpu{dev} ({best[0]:.0f} ms)"
        except Exception as e:
            print(f"[detector] DirectML unavailable ({e.__class__.__name__})")

    def _infer(self, blob: np.ndarray) -> np.ndarray:
        if self._ov is not None:
            return self._ov.infer({0: blob})[0]
        with GPU_LOCK:
            return self.sess.run(None, {self.input: blob})[0]

    def detect(self, img: np.ndarray, conf: Optional[float] = None) -> list[Detection]:
        """conf: a lower threshold than the configured one for this call (the tracker's second stage)."""
        h, w = img.shape[:2]
        H, W = self.in_hw
        r = min(H / h, W / w)
        nw, nh = int(round(w * r)), int(round(h * r))
        pad = np.full((H, W, 3), 114, np.uint8)
        pad[:nh, :nw] = cv2.resize(img, (nw, nh), interpolation=cv2.INTER_LINEAR)
        blob = pad[:, :, ::-1].transpose(2, 0, 1)[None].astype(np.float32) / 255.0   # RGB, 0-1
        out = self._infer(blob)[0].T                                                 # N x 84
        scores = out[:, 4:]
        cls = scores.argmax(1)
        best = scores[np.arange(len(cls)), cls]
        thr = self.conf if conf is None else conf
        keep = best > thr
        if not keep.any():
            return []
        b, best, cls = out[keep, :4], best[keep], cls[keep]
        boxes = np.concatenate([b[:, :2] - b[:, 2:4] / 2, b[:, 2:4]], 1) / r
        idx = cv2.dnn.NMSBoxesBatched(boxes.tolist(), best.tolist(), cls.tolist(), thr, self.nms)
        dets = []
        for i in np.array(idx).flatten():
            x, y, bw, bh = boxes[i]
            x, y = max(0.0, x), max(0.0, y)
            bw, bh = min(bw, w - x), min(bh, h - y)
            dets.append(Detection(int(cls[i]), float(best[i]), (float(x), float(y), float(bw), float(bh))))
        return dets


def _onnx_input_hw(path: str) -> Optional[tuple[int, int]]:
    """(H, W) of a static ONNX image input, read from the file (None if dynamic / unreadable)."""
    try:
        import onnxruntime as ort
        shape = ort.InferenceSession(path, providers=["CPUExecutionProvider"]).get_inputs()[0].shape
        h, w = shape[2], shape[3]
        return (int(h), int(w)) if isinstance(h, int) and isinstance(w, int) else None
    except Exception:
        return None


def make_detector(path: str, conf: float = 0.45, size: int = 640, threads: int = 8):
    """YOLO26 for a yolo26*.onnx file, else the YOLOX detector."""
    if "yolo26" in os.path.basename(path).lower():
        return Yolo26Detector(path, conf=conf, size=size, threads=threads)
    return Detector(path, conf=conf, size=size)


# ------------------------------------------------------------- appearance ---
HUE_BINS, VAL_BINS = 12, 4
BODY_PARTS = ((0.0, 0.18), (0.18, 0.55), (0.55, 1.0))    # head/hair, upper body, legs


EQUIPMENT_CLASSES = {62: "Monitor", 63: "Laptop"}


def find_equipment(det: Detector, img: np.ndarray, *, nx: int = 3, ny: int = 2, overlap: float = 0.25,
                   min_score: float = 0.30, contain: float = 0.7, lock=None) -> list[Detection]:
    """Monitors / laptops for "Find equipment" (on demand, so it can be slow):
    the whole picture plus overlapping tiles, so small far-away screens become
    big enough to recognise. Measured on the lab camera (2026-10-07): live
    settings found 3 monitors, this finds 7 real ones.
      * below min_score is dropped (chair backs, keyboards scored 0.22-0.25);
      * a box that mostly contains another (a cabinet around a monitor, a
        monitor's stand under it) keeps only the more confident of the two.
    `lock` is taken per pass, not for the whole search (~0.6 s each, 7
    passes): the live people detection keeps running in between."""
    import contextlib
    held = lock if lock is not None else contextlib.nullcontext()

    def run(part):
        with held:
            return det.detect(part)
    h, w = img.shape[:2]
    tw, th = int(w / (nx - (nx - 1) * overlap)), int(h / (ny - (ny - 1) * overlap))
    found: list[Detection] = list(run(img))
    for j in range(ny):
        for i in range(nx):
            x0, y0 = int(i * tw * (1 - overlap)), int(j * th * (1 - overlap))
            for d in run(img[y0:min(h, y0 + th), x0:min(w, x0 + tw)]):
                bx, by, bw, bh = d.box
                found.append(Detection(d.cls, d.score, (bx + x0, by + y0, bw, bh)))
    found = [d for d in found if d.cls in EQUIPMENT_CLASSES and d.score >= min_score]
    found.sort(key=lambda d: -d.score)
    kept: list[Detection] = []
    for d in found:
        dx, dy, dw, dh = d.box
        clash = False
        for k in kept:
            kx, ky, kw, kh = k.box
            iw = max(0.0, min(dx + dw, kx + kw) - max(dx, kx))
            ih = max(0.0, min(dy + dh, ky + kh) - max(dy, ky))
            inter = iw * ih
            if inter >= contain * min(dw * dh, kw * kh) or iou(d.box, k.box) > 0.4:
                clash = True
                break
        if not clash:
            kept.append(d)
    return kept


def color_signature(frame: np.ndarray, box) -> Optional[np.ndarray]:
    """
    Colour histograms of the head, upper body and lower body, from the
    middle of the box (less background). Coloured pixels count by hue,
    black / grey / white ones by brightness. Each part sums to 1.
    """
    H, W = frame.shape[:2]
    x, y, w, h = box
    x0, x1 = int(max(0, x + 0.2 * w)), int(min(W, x + 0.8 * w))
    parts = []
    for a, b in BODY_PARTS:
        y0, y1 = int(max(0, y + a * h)), int(min(H, y + b * h))
        if x1 - x0 < 4 or y1 - y0 < 4:
            return None
        hsv = cv2.cvtColor(frame[y0:y1, x0:x1], cv2.COLOR_BGR2HSV).reshape(-1, 3).astype(np.int32)
        colored = (hsv[:, 1] > 50) & (hsv[:, 2] > 40)
        # Shift so red (hue ~0 and ~179) falls in one bin.
        hue = np.bincount(((hsv[colored, 0] + 7) % 180) * HUE_BINS // 180, minlength=HUE_BINS)
        val = np.bincount(hsv[~colored, 2] * VAL_BINS // 256, minlength=VAL_BINS)
        f = np.concatenate([hue, val]).astype(np.float32)
        parts.append(f / max(float(f.sum()), 1.0))
    return np.concatenate(parts)


@dataclass
class Look:
    color: Optional[np.ndarray] = None
    deep: Optional[np.ndarray] = None   # L2-normalised re-id embedding
    partial: bool = False               # upper body only (box cut by the bottom of the picture) - PARTIAL_LOOK


# Half-body looks (2026-11-11, measured on two lab recordings: 348 same-person pairs of a full-body view against the
# same person's waist-up view). A waist-up box was handled like a whole person: stretched to the re-id model's
# full-body shape and split into head / upper body / LEGS bands, so the lower shirt was compared with trousers.
# Now a box cut by the bottom of the frame is marked partial: its crop fills only the top of the model input (rest =
# the mean colour, as the model expects for "nothing"), and its colour bands are compared shirt-to-shirt.
# Same-person distance p50 0.282 -> 0.170, p95 0.561 -> 0.453; other people stayed ~0.59-0.66 (only 5 pairs in those
# recordings - confirm with the two-person lab recording). A partial look never goes into a stored identity.
PARTIAL_LOOK = os.environ.get("SMARTLAB_PARTIAL_LOOK", "on").lower() == "on"
FULL_BODY_RATIO = 2.6                   # height / width of a standing person's box in these cameras
EDGE_PX = 3                             # box bottom this close to the frame bottom = cut off


def is_partial(box, frame_h: int) -> bool:
    x, y, w, h = box
    return PARTIAL_LOOK and y + h >= frame_h - EDGE_PX and h < FULL_BODY_RATIO * w


def covered_share(rect, people) -> float:
    """Share of `rect` (x, y, w, h, normalised) covered by the person boxes (overlaps counted once on a grid)."""
    x, y, w, h = rect
    if w <= 0 or h <= 0 or not people:
        return 0.0
    n = 20
    gx = x + (np.arange(n) + 0.5) * w / n
    gy = y + (np.arange(n) + 0.5) * h / n
    X, Y = np.meshgrid(gx, gy)
    hit = np.zeros_like(X, dtype=bool)
    for px, py, pw, ph in people:
        hit |= (X >= px) & (X <= px + pw) & (Y >= py) & (Y <= py + ph)
    return float(hit.mean())


def look_distance(a: Optional[Look], b: Optional[Look]) -> Optional[float]:
    """0 = looks the same, 1 = nothing alike. None when either is unknown."""
    if a is None or b is None:
        return None
    parts = []
    if a.color is not None and b.color is not None:
        if a.partial != b.partial:
            # one whole person, one waist-up view: head with head, and both of the partial view's lower bands
            # (still shirt) with the whole person's upper-body band - never shirt against trousers
            full, half = (b, a) if a.partial else (a, b)
            n = len(full.color) // len(BODY_PARTS)
            band = lambda c, i: c[i * n:(i + 1) * n]
            pairs = ((0, 0), (1, 1), (1, 2))
            bc = sum(float(np.sqrt(band(full.color, i) * band(half.color, j)).sum()) for i, j in pairs) / len(pairs)
        else:
            bc = float(np.sqrt(a.color * b.color).sum()) / len(BODY_PARTS)    # Bhattacharyya, 0-1
        parts.append((0.4, math.sqrt(max(0.0, 1.0 - bc))))
    if a.deep is not None and b.deep is not None:
        parts.append((0.6, float(np.clip((1.0 - float(a.deep @ b.deep)) / 1.2, 0, 1))))
    if not parts:
        return None
    return sum(w * d for w, d in parts) / sum(w for w, _ in parts)


def blend(old: Optional[Look], new: Optional[Look], alpha: float) -> Optional[Look]:
    """Running average of a look (alpha = weight of the new one)."""
    if old is None or new is None:
        return new or old
    color = old.color if new.color is None else new.color if old.color is None \
        else (1 - alpha) * old.color + alpha * new.color
    deep = old.deep if new.deep is None else new.deep if old.deep is None \
        else (1 - alpha) * old.deep + alpha * new.deep
    if deep is not None:
        deep = deep / max(float(np.linalg.norm(deep)), 1e-6)
    return Look(color, deep, partial=bool(old.partial and new.partial))


class Appearance:
    """
    Looks for the detected people of a frame. Colours always; the body
    re-identification model (OpenCV zoo, person_reid_youtu_2021nov.onnx,
    CPU) when its file is present - it tells apart people in similar clothes.
    """
    REID_SIZE = (128, 256)
    MEAN = np.array([0.485, 0.456, 0.406], np.float32)
    STD = np.array([0.229, 0.224, 0.225], np.float32)

    # Re-id engine (2026-10-13 audit, docs/benchmarks/REID_GPU_AUDIT_2026-10-13.md):
    # cv2.dnn (OpenCV 4.10) returns CORRECT embeddings only for the first batch
    # size it ever runs - after the number of people changes they are unrelated
    # vectors (cosine ~ -0.1 vs ONNX Runtime). So every engine here runs ONE crop
    # at a time (fixed batch 1), which is also the fastest on the GTX 1650
    # (9 ms a crop vs 32 ms for a batch of 2). Order: DirectML (graphics card,
    # fastest adapter by timing) -> ONNX Runtime CPU -> cv2.dnn. SMARTLAB_REID=
    # cpu / opencv forces the later ones.
    def __init__(self, reid_path: Optional[str] = None):
        self.net = None                      # callable: (1,3,256,128) float32 -> (1, 768)
        self.engine = "colours only"
        if not reid_path:
            return
        want = os.environ.get("SMARTLAB_REID", "gpu").lower()
        try:
            import onnxruntime as ort
            if want == "gpu" and "DmlExecutionProvider" in ort.get_available_providers():
                with GPU_LOCK:   # released even if a device fails
                    x = np.zeros((1, 3, self.REID_SIZE[1], self.REID_SIZE[0]), np.float32)
                    best = None
                    for dev in range(int(os.environ.get("SMARTLAB_DML_DEVICES", "2"))):
                        try:
                            o = ort.SessionOptions()
                            o.add_session_config_entry("session.disable_cpu_ep_fallback", "1")
                            sess = ort.InferenceSession(reid_path, o, providers=[("DmlExecutionProvider", {"device_id": dev})])
                        except Exception:
                            break
                        for _ in range(3):                 # warm-up (first runs compile)
                            sess.run(None, {"input": x})
                        runs = []
                        for _ in range(7):                 # median: one busy moment does not decide
                            t = time.perf_counter()
                            sess.run(None, {"input": x})
                            runs.append((time.perf_counter() - t) * 1000)
                        ms = float(np.median(runs))
                        if best is None or ms < best[0]:
                            best = (ms, dev, sess)
                    # One timing at start-up is fragile: launch.bat starts Docker, Ollama and this at once,
                    # and a busy moment pushed a 10 ms GPU over the limit -> CPU for the whole session
                    # (seen 2026-10-14). Re-measure the best device a few times before giving up.
                    tries = 0
                    while best and best[0] >= 25 and tries < 4:
                        tries += 1
                        time.sleep(1.5)
                        runs = []
                        for _ in range(7):
                            t = time.perf_counter()
                            best[2].run(None, {"input": x})
                            runs.append((time.perf_counter() - t) * 1000)
                        best = (min(best[0], float(np.median(runs))), best[1], best[2])
                    if best and best[0] >= 25:
                        print(f"[vision] re-id: GPU {best[1]} measured {best[0]:.0f} ms/crop (limit 25) - using the CPU")
                if best and best[0] < 25:            # a real GPU (CPU: ~30 ms a crop)
                    self.net = lambda b, s=best[2]: _gpu_run(s, {"input": b})
                    self.engine = f"directml-gpu{best[1]} ({best[0]:.0f} ms/crop)"
            if self.net is None and want in ("gpu", "cpu"):
                o = ort.SessionOptions()
                o.intra_op_num_threads = 4
                sess = ort.InferenceSession(reid_path, o, providers=["CPUExecutionProvider"])
                self.net = lambda b, s=sess: s.run(None, {"input": b})[0]
                self.engine = "onnxruntime-cpu"
        except Exception as e:
            print(f"[vision] re-id: ONNX Runtime unavailable ({e.__class__.__name__}) - trying OpenCV")
        if self.net is None:
            try:
                net = cv2.dnn.readNet(reid_path)
                def run(b, net=net):
                    net.setInput(b)
                    return net.forward()
                self.net, self.engine = run, "opencv-dnn-cpu"
            except cv2.error as e:     # half-downloaded or damaged file: colours only
                print(f"[vision] re-id model not usable ({e.__class__.__name__}): colours only")
        print(f"[vision] re-id on {self.engine}")

    MIN_DEEP_H = 80                    # px: smaller (far / half-hidden) people get colours only - their
                                       # look is never judged (Labeler.MIN_LOOK_H); 13 people cost 138 ms
    DEEP_EVERY_S = 2.0                 # body model at least this often (~100 ms a person; was 1 s)...
    NEAR_HOLD_S = 2.0                  # ...and every frame while people are close / just apart

    _last_deep = -1e9
    _near_at = -1e9

    def wants_deep(self, boxes: list[tuple], now: float) -> bool:
        if any(_close(a, b) for a, b in itertools.combinations(boxes, 2)):
            self._near_at = now
        return now - self._near_at <= self.NEAR_HOLD_S or now - self._last_deep >= self.DEEP_EVERY_S

    def looks(self, frame: np.ndarray, boxes: list[tuple],
              now: Optional[float] = None) -> list[Optional[Look]]:
        fh = frame.shape[0]
        out = [Look(color_signature(frame, b), partial=is_partial(b, fh)) for b in boxes]
        if now is not None and not self.wants_deep(boxes, now):
            return out
        only = None
        if now is not None:
            # Speed (lab 2026-10-14, 8 people: re-ID for all of them every pass, 63 ms): while people
            # touch, only THEY need the body model every pass; everyone is refreshed every
            # DEEP_EVERY_S, and right after a separation (nobody touching now) all of them.
            close = {k for (i, a), (j, b) in itertools.combinations(enumerate(boxes), 2)
                     if _close(a, b) for k in (i, j)}
            if close and now - self._last_deep < self.DEEP_EVERY_S:
                only = close
            else:
                self._last_deep = now
        if self.net is not None and boxes:
            crops, idx = [], []
            H, W = frame.shape[:2]
            for i, (x, y, w, h) in enumerate(boxes):
                if only is not None and i not in only:
                    continue
                if h < self.MIN_DEEP_H:              # too small to judge anyway (Labeler.MIN_LOOK_H): skip
                    continue
                x0, y0 = int(max(0, x)), int(max(0, y))
                x1, y1 = int(min(W, x + w)), int(min(H, y + h))
                if x1 - x0 < 8 or y1 - y0 < 16:
                    continue
                if out[i].partial:                   # top of the model input only (see PARTIAL_LOOK)
                    rw, rh = self.REID_SIZE
                    frac = min(1.0, max(0.35, (h / max(w, 1)) / FULL_BODY_RATIO))
                    part = cv2.resize(frame[y0:y1, x0:x1], (rw, max(8, int(rh * frac))))[:, :, ::-1].astype(np.float32) / 255.0
                    crop = np.zeros((rh, rw, 3), np.float32)          # zero after normalising = the mean colour
                    crop[:part.shape[0]] = (part - self.MEAN) / self.STD
                    crops.append(crop)
                else:
                    img = cv2.resize(frame[y0:y1, x0:x1], self.REID_SIZE)[:, :, ::-1].astype(np.float32) / 255.0
                    crops.append((img - self.MEAN) / self.STD)
                idx.append(i)
            for i, crop in zip(idx, crops):          # one crop at a time: see __init__
                try:
                    f = np.asarray(self.net(cv2.dnn.blobFromImage(crop))).reshape(-1)
                except Exception as e:               # a failed crop keeps its colours; tracking goes on
                    print(f"[vision] re-id failed on a crop ({e.__class__.__name__})")
                    continue
                out[i].deep = f / max(float(np.linalg.norm(f)), 1e-6)
        return out


# ---------------------------------------------------------------- tracker ---
def iou(a, b) -> float:
    ax2, ay2, bx2, by2 = a[0] + a[2], a[1] + a[3], b[0] + b[2], b[1] + b[3]
    iw = max(0.0, min(ax2, bx2) - max(a[0], b[0]))
    ih = max(0.0, min(ay2, by2) - max(a[1], b[1]))
    inter = iw * ih
    union = a[2] * a[3] + b[2] * b[3] - inter
    return inter / union if union > 0 else 0.0


def assign_max(score: list) -> list[tuple[int, int]]:
    """Best one-to-one matching: the pairs (row, col) with the highest TOTAL score; None = not
    allowed. Hungarian algorithm (O(n^3), no scipy). Replaces best-pair-first matching, which
    let two people side by side lose or swap their tracks (2026-10-15)."""
    n = len(score)
    m = len(score[0]) if n else 0
    if not n or not m:
        return []
    N = max(n, m)
    BIG = 1e6
    c = [[(-score[i][j] if i < n and j < m and score[i][j] is not None else 0.0) for j in range(N)] for i in range(N)]
    u, v, p, way = [0.0] * (N + 1), [0.0] * (N + 1), [0] * (N + 1), [0] * (N + 1)
    for i in range(1, N + 1):
        p[0], j0 = i, 0
        minv, used = [BIG] * (N + 1), [False] * (N + 1)
        while True:
            used[j0] = True
            i0, delta, j1 = p[j0], BIG, 0
            for j in range(1, N + 1):
                if not used[j]:
                    cur = c[i0 - 1][j - 1] - u[i0] - v[j]
                    if cur < minv[j]:
                        minv[j], way[j] = cur, j0
                    if minv[j] < delta:
                        delta, j1 = minv[j], j
            for j in range(N + 1):
                if used[j]:
                    u[p[j]] += delta
                    v[j] -= delta
                else:
                    minv[j] -= delta
            j0 = j1
            if p[j0] == 0:
                break
        while True:
            j1 = way[j0]
            p[j0] = p[j1]
            j0 = j1
            if not j0:
                break
    out = []
    for j in range(1, N + 1):
        i = p[j] - 1
        if 0 <= i < n and j - 1 < m and score[i][j - 1] is not None:
            out.append((i, j - 1))
    return out


def at_desk(b, r) -> bool:
    """A person box b sits at the desk box r (both pixels). Not mere 2D overlap: a person in FRONT overlaps a
    desk further back (lab 2026-10-14: the man at PC-08 took the lab engineer's name). The centre must be at the desk
    (2 desk-widths sideways - the lab engineer sits beside the monitor box, 35 px off its centre, box 33 px wide - and
    1.5 desk-heights up/down) and the person no bigger than someone sitting at that distance."""
    cx, cy = b[0] + b[2] / 2, b[1] + b[3] / 2
    near = abs(cx - (r[0] + r[2] / 2)) <= 2 * r[2] and abs(cy - (r[1] + r[3] / 2)) <= 1.5 * r[3]
    return near and b[2] * b[3] <= 6 * r[2] * r[3]


@dataclass
class Track:
    id: int
    box: tuple
    first_seen: float
    last_seen: float
    hits: int = 1
    label: Optional[str] = None        # door identity, e.g. USER2
    name: Optional[str] = None         # display name
    role: Optional[str] = None
    entered_at_door: bool = False      # first seen in the door area
    source: Optional[str] = None       # where the name came from: "door" or "face"
    entered: bool = False              # named AND inside per the door (else: on hold)
    verified: bool = False             # entered, and the face confirms the name
    mismatch: Optional[str] = None     # the face clearly says someone else (card sharing?)
    hint: Optional[str] = None         # unnamed, seated at a known desk: a GUESS shown only (desk_hints)
    look: Optional[Look] = None        # this frame's look
    vel: tuple = (0.0, 0.0)            # centre speed, px/s
    crowded: bool = False              # touching someone else right now
    crowded_at: float = -1e9           # last time it was
    separated_at: float = -1e9         # when it last came apart from someone
    named_by: Optional[str] = None     # door / face / look / place / elimination (identity.py evidence)
    identity_state: str = "UNKNOWN"    # set by identity.IdentityLedger
    identity_confidence: float = 0.0
    posture_changed_at: float = -1e9   # last joined across a posture change (Tracker._posture_pairs)
    lab_no: Optional[int] = None       # one number per unnamed person in the LAB, shared by both cameras (labmap.py)
    # Audit 24 Nov (bugs 1A / 1C / 4): names this track must not get except by face, door or staff.
    doubted: Optional[str] = None      # a confirmed name that stopped fitting (_doubt_confirmed)
    not_names: frozenset = frozenset() # seen together with the confirmed holder (labmap.not_them)
    quarantine: bool = False           # touched since staff confirmed and not yet re-checked: nothing is learnt from it

    def vetoed(self, name: Optional[str]) -> bool:
        """True = only a face, the door or staff may give this name to this track (one check for every other path)."""
        return name is not None and (name == self.doubted or name in self.not_names)

    def center(self):
        return (self.box[0] + self.box[2] / 2, self.box[1] + self.box[3] / 2)


def _center(b):
    return (b[0] + b[2] / 2, b[1] + b[3] / 2)


def _feet(b):
    """Bottom-centre of a person box: where they stand (stays put through posture changes)."""
    return (b[0] + b[2] / 2, b[1] + b[3])


def cover(a, b) -> float:
    """Intersection over the SMALLER box (1.0 = one box lies inside the other)."""
    iw = max(0.0, min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0]))
    ih = max(0.0, min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1]))
    small = min(a[2] * a[3], b[2] * b[3])
    return iw * ih / small if small > 0 else 0.0


def upright(box) -> bool:
    """Standing or seated (taller than wide). The colour look is built from head / upper body / legs
    bands of an UPRIGHT box: a crouching or lying person's look is not comparable, so it is neither
    learnt into a name nor used to judge one."""
    return box[3] >= 1.2 * box[2]


def _close(a, b) -> bool:
    """Two people boxes touching or nearly: their looks may mix."""
    if iou(a, b) > 0.02:
        return True
    (ax, ay), (bx, by) = _center(a), _center(b)
    return abs(ax - bx) < 0.6 * max(a[2], b[2]) and abs(ay - by) < 0.5 * max(a[3], b[3])


class Tracker:
    """
    Matches each person box to a track by overlap with where the track was
    heading (constant speed) and, when looks are given, by appearance - so
    two people crossing keep their own ids. A track survives short misses
    (MAX_MISS_S).
    """
    MAX_MISS_S = 2.0
    MIN_IOU = 0.25
    APPEAR_W = 0.6                     # weight of appearance against overlap
    APPEAR_GATE = 0.35                 # no overlap, but this alike and near: same person
    CONFIRM_HITS = 3                   # seen in this many frames before it counts
    # Seated people behind monitors are missed for seconds at a time; at 2 s their track broke
    # every few seconds and the name had to be handed over each time (live 2026-10-14). A STILL
    # track (slower than STILL_SPEED x its own height per second) survives MAX_MISS_STILL_S, and
    # after a gap a box only rejoins it if the look is not clearly someone else.
    MAX_MISS_STILL_S = 6.0
    STILL_SPEED = 0.3                  # box heights per second
    GAP_S = 0.6                        # unseen longer than this = a gap (also confirmed()'s window)
    REACQ_UNLIKE = 0.65                # this unlike the track's look after a gap = someone else (= Labeler.VETO_AT)

    def __init__(self):
        self.tracks: list[Track] = []
        self._next = 1

    @staticmethod
    def _predicted(t: Track, now: float):
        dt = min(max(now - t.last_seen, 0.0), 1.0)
        return (t.box[0] + t.vel[0] * dt, t.box[1] + t.vel[1] * dt, t.box[2], t.box[3])

    def _score(self, t: Track, b, look, now: float):
        """Association score of track t with box b; None = not allowed."""
        pred = self._predicted(t, now)
        ov = iou(pred, b)
        d = look_distance(t.look, look)
        if now - t.last_seen > self.GAP_S and d is not None and d > self.REACQ_UNLIKE:
            return None                        # back after a gap, but clearly someone else
        near = math.dist(_center(pred), _center(b)) < max(b[3], pred[3])
        if ov < self.MIN_IOU and not (d is not None and d < self.APPEAR_GATE and near):
            return None
        return ov + (self.APPEAR_W * (1 - d) if d is not None else 0.0)

    def _take(self, t: Track, bi: int, boxes, looks, now: float, posture: bool = False, turn: bool = False):
        dt = now - t.last_seen
        if posture:                            # the centre jumps with the shape: no speed from it
            t.vel, t.posture_changed_at = (0.0, 0.0), now
        elif turn:                             # after a sharp turn the old speed is wrong, and a speed
            t.vel = (0.0, 0.0)                 # from the jump overshot into the neighbour next frame
        elif dt > 1e-3:
            (ox, oy), (nx, ny) = t.center(), _center(boxes[bi])
            t.vel = (0.5 * t.vel[0] + 0.5 * (nx - ox) / dt, 0.5 * t.vel[1] + 0.5 * (ny - oy) / dt)
        t.box, t.last_seen, t.hits = boxes[bi], now, t.hits + 1
        # While people touch, the box may hold parts of the other person:
        # the track keeps its last clean look (2026-10-12 root cause #2).
        touching = any(_close(boxes[bi], b2) for j, b2 in enumerate(boxes) if j != bi)
        if looks[bi] is not None and not touching:
            t.look = looks[bi]

    def _match(self, tis, boxes, looks, now, used_t, used_b, veto=None):
        """One optimal assignment (Hungarian) of these tracks to the boxes still free - not best pair
        first: the order of the detections and a slightly better wrong pair cannot break or swap tracks."""
        bis = [bi for bi in range(len(boxes)) if bi not in used_b]
        tis = [ti for ti in tis if ti not in used_t]
        if not tis or not bis:
            return
        score = [[None if veto and veto(ti, bi) else self._score(self.tracks[ti], boxes[bi], looks[bi], now)
                  for bi in bis] for ti in tis]
        for i, j in assign_max(score):
            self._take(self.tracks[tis[i]], bis[j], boxes, looks, now)
            used_t.add(tis[i])
            used_b.add(bis[j])

    # ByteTrack's second stage (2026-10-25): a confirmed track that found no confident box this pass may take a
    # LOW-confidence box that overlaps where it is heading. Seated people behind monitors and people half behind
    # someone score 0.15-0.35 for seconds at a time; dropping those boxes broke their tracks (and names). A low box
    # never starts a track, never changes a look, and only extends a track it clearly overlaps (IoU >= LOW_IOU).
    LOW_IOU = 0.5

    def _low_pairs(self, low: list[tuple], used_t: set, now: float) -> list[tuple[int, int]]:
        tis = [ti for ti, t in enumerate(self.tracks) if ti not in used_t and t.hits >= self.CONFIRM_HITS
               and now - t.last_seen <= (self.MAX_MISS_STILL_S if self._still(t) else self.MAX_MISS_S)]
        if not tis or not low:
            return []
        score = [[(v if (v := iou(self._predicted(self.tracks[ti], now), b)) >= self.LOW_IOU else None)
                  for b in low] for ti in tis]
        return [(tis[i], j) for i, j in assign_max(score)]

    def update(self, boxes: list[tuple], now: float,
               looks: Optional[list[Optional[Look]]] = None, low: Optional[list[tuple]] = None,
               starts: Optional[list[bool]] = None) -> list[Track]:
        """Staged association (2026-10-18, ByteTrack-style order): a track seen a moment ago keeps its
        person before a track that has been missing for a while may take anyone. Found with the
        simulated scenario bench: a runner crossing the spot where someone had just stood (that
        track kept alive for seated people, MAX_MISS_STILL_S) took the old track - and its NAME -
        when the runner's own track missed the box at a sharp turn.
          1. just-seen tracks (within GAP_S), optimal assignment;
          2. posture changes (unique pairs, _posture_pairs);
          3. a just-seen track that missed its box at a sharp turn (unique, close to where it was or
             where it was heading, and a look that positively agrees - _turn_pairs);
          4. tracks back after a gap - never with a box that a just-seen, unmatched track explains
             better (closer, look not clearly different);
          5. confirmed tracks still unmatched may take a LOW-confidence box they overlap (`low`, _low_pairs);
          6. a new track for every confident box left - only where `starts[bi]` is true when given
             (ByteTrack's separate new-track threshold: a doubtful box may extend a person, not create one)."""
        looks = looks if looks is not None else [None] * len(boxes)
        used_t, used_b = set(), set()
        recent = [ti for ti, t in enumerate(self.tracks) if now - t.last_seen <= self.GAP_S]
        gap = [ti for ti, t in enumerate(self.tracks) if now - t.last_seen > self.GAP_S]
        self._match(recent, boxes, looks, now, used_t, used_b)
        for ti, bi in self._posture_pairs(boxes, looks, used_t, used_b, now):
            self._take(self.tracks[ti], bi, boxes, looks, now, posture=True)
            used_t.add(ti)
            used_b.add(bi)
        for ti, bi in self._turn_pairs(boxes, looks, used_t, used_b, now, recent):
            self._take(self.tracks[ti], bi, boxes, looks, now, turn=True)
            used_t.add(ti)
            used_b.add(bi)
        waiting = [ti for ti in recent if ti not in used_t]

        def explained(ti, bi):                 # the box fits a just-seen, unmatched track better
            mine = math.dist(_center(self.tracks[ti].box), _center(boxes[bi]))
            for r in waiting:
                t = self.tracks[r]
                d = look_distance(t.look, looks[bi])
                if d is not None and d > self.REACQ_UNLIKE:
                    continue
                theirs = min(math.dist(_center(t.box), _center(boxes[bi])),
                             math.dist(_center(self._predicted(t, now)), _center(boxes[bi])))
                if theirs < mine and theirs < max(boxes[bi][3], t.box[3]):
                    return True
            return False
        self._match(gap, boxes, looks, now, used_t, used_b, veto=explained)
        if low:                                # 5. low-confidence boxes keep confirmed tracks alive (after
            nolook = [None] * len(low)         #    every track had its chance at a confident box)
            for ti, bi in self._low_pairs(low, used_t, now):
                self._take(self.tracks[ti], bi, low, nolook, now)
                used_t.add(ti)
        for bi, b in enumerate(boxes):
            if bi not in used_b and (starts is None or starts[bi]):
                self.tracks.append(Track(self._next, b, now, now, look=looks[bi]))
                self._next += 1
        self.tracks = [t for t in self.tracks if now - t.last_seen <= self.MAX_MISS_S
                       or (t.hits >= self.CONFIRM_HITS and self._still(t)
                           and now - t.last_seen <= self.MAX_MISS_STILL_S)]
        live = [t for t in self.tracks if t.last_seen == now]
        for t in live:
            was = t.crowded
            t.crowded = any(o is not t and _close(t.box, o.box) for o in live)
            if t.crowded:
                t.crowded_at = now
            elif was:
                t.separated_at = now
        return self.confirmed(now)

    # Posture change (2026-10-18): sitting down, crouching, lying on the floor or standing back up
    # changes the box so much that the overlap with the predicted box can fall under MIN_IOU
    # (standing 100x250 -> lying 250x100 on the same spot: IoU 0.25) and the body-part colours move
    # with it - the person got a NEW track and lost their name. The feet stay put, though. A leftover
    # track (seen within POSTURE_GAP_S) and a leftover box whose bottom-centres are close and that
    # overlap by the smaller box are the same person - only as a UNIQUE pair (no other leftover box
    # for that track, no other leftover track for that box) and unless the look clearly says
    # someone else. Never a choice between two candidates.
    POSTURE_GAP_S = 1.0
    POSTURE_FEET = 0.35                # bottom-centres within this x the old box's longer side
    POSTURE_COVER = 0.3                # intersection / smaller box area

    def _posture_pairs(self, boxes, looks, used_t, used_b, now) -> list[tuple[int, int]]:
        cand: dict[int, list[int]] = {}
        for ti, t in enumerate(self.tracks):
            if ti in used_t or now - t.last_seen > self.POSTURE_GAP_S:
                continue
            (fx, fy), reach = _feet(t.box), self.POSTURE_FEET * max(t.box[2], t.box[3])
            for bi, b in enumerate(boxes):
                if bi not in used_b and math.dist((fx, fy), _feet(b)) <= reach                         and cover(t.box, b) >= self.POSTURE_COVER:
                    cand.setdefault(ti, []).append(bi)
        per_box: dict[int, int] = {}
        for ti, bs in cand.items():
            for bi in bs:
                per_box[bi] = per_box.get(bi, 0) + 1
        pairs = []
        for ti, bs in cand.items():
            # unique by PLACE first (two boxes at one person's feet = ambiguous, whatever they look
            # like), then the look must not clearly say someone else
            if len(bs) != 1 or per_box[bs[0]] != 1:
                continue
            d = look_distance(self.tracks[ti].look, looks[bs[0]])
            if d is None or d <= self.REACQ_UNLIKE:
                pairs.append((ti, bs[0]))
        return pairs

    # Sharp turn at a run: the constant-speed prediction overshoots and the overlap gate fails for
    # one frame. A just-seen track and a leftover box, close to where the track WAS or where it was
    # heading (TURN_REACH x its height), same size class, with a look that positively AGREES
    # (TURN_LOOK_MAX - stricter than "not clearly someone else") - unique pairs only.
    TURN_REACH = 0.5
    TURN_LOOK_MAX = 0.45

    def _turn_pairs(self, boxes, looks, used_t, used_b, now, recent) -> list[tuple[int, int]]:
        cand: dict[int, list[int]] = {}
        for ti in recent:
            if ti in used_t:
                continue
            t = self.tracks[ti]
            pts = (_center(t.box), _center(self._predicted(t, now)))
            for bi, b in enumerate(boxes):
                if bi in used_b or not 0.67 <= (b[3] / max(t.box[3], 1.0)) <= 1.5:
                    continue
                if min(math.dist(p, _center(b)) for p in pts) <= self.TURN_REACH * max(b[3], t.box[3]):
                    cand.setdefault(ti, []).append(bi)
        per_box: dict[int, int] = {}
        for bs in cand.values():
            for bi in bs:
                per_box[bi] = per_box.get(bi, 0) + 1
        pairs = []
        for ti, bs in cand.items():
            if len(bs) != 1 or per_box[bs[0]] != 1:
                continue
            d = look_distance(self.tracks[ti].look, looks[bs[0]])
            if d is not None and d <= self.TURN_LOOK_MAX:
                pairs.append((ti, bs[0]))
        return pairs

    def _still(self, t: Track) -> bool:
        return math.hypot(*t.vel) < self.STILL_SPEED * max(t.box[3], 1.0)

    def confirmed(self, now: float) -> list[Track]:
        return [t for t in self.tracks if t.hits >= self.CONFIRM_HITS and now - t.last_seen < self.GAP_S]


def predicted(tracks: list[Track], now: float) -> list[Track]:
    """Copies of the tracks moved on to `now` at their measured speed - for
    drawing between detections, so boxes keep up with people. At most
    MAX_AHEAD_S ahead: a long gap is not guessed across."""
    from dataclasses import replace
    out = []
    for t in tracks:
        dt = min(max(now - t.last_seen, 0.0), predicted.MAX_AHEAD_S)
        x, y, w, h = t.box
        out.append(replace(t, box=(x + t.vel[0] * dt, y + t.vel[1] * dt, w, h)))
    return out


predicted.MAX_AHEAD_S = 0.5


# ---------------------------------------------------------------- labeler ---
DOOR_GROW_W, DOOR_GROW_H = 1.5, 0.3     # door zone = door box + 1.5 door-widths each side, +30 % height
DOOR_OVERLAP = 0.15                     # this share of the person's box inside the zone = at the door


def zoom_people(det, frame, regions: list[tuple], existing: list[tuple], pad: float = 0.6,
                max_n: int = 2) -> list[tuple]:
    """People the full-frame pass missed. Two people seated close together come out as ONE box
    (lab 2026-10-14: Ali behind Theo - not detected at all, found at 0.76 in a zoomed crop).
    Re-detect in a crop around each region (where a named person was just lost), and return
    the people there that are not already a box (IoU < 0.3 with every existing box)."""
    h, w = frame.shape[:2]
    found: list[tuple] = []
    for (x, y, bw, bh) in regions[:max_n]:
        x0, y0 = max(0, int(x - pad * bw)), max(0, int(y - pad * bh))
        x1, y1 = min(w, int(x + bw * (1 + pad))), min(h, int(y + bh * (1 + pad)))
        if x1 - x0 < 16 or y1 - y0 < 16:
            continue
        for d in det.detect(frame[y0:y1, x0:x1]):
            if d.cls != PERSON:
                continue
            b = (d.box[0] + x0, d.box[1] + y0, d.box[2], d.box[3])
            def inside(a, e):                   # share of a lying inside e
                ix = max(0.0, min(a[0] + a[2], e[0] + e[2]) - max(a[0], e[0]))
                iy = max(0.0, min(a[1] + a[3], e[1] + e[3]) - max(a[1], e[1]))
                return ix * iy / max(a[2] * a[3], 1.0)
            # A sliver of a person already boxed is not a new person (lab frame: a 25 px wide
            # strip inside the next person's box); someone half behind another (Ali, 55 %) is.
            if all(iou(b, e) < 0.3 and inside(b, e) < 0.7 for e in existing + found):
                found.append(b)
    return found


def drop_slivers(boxes: list[tuple], parts: bool = True) -> list[tuple]:
    """One person, two boxes: a thin strip mostly inside a wider box is the same person (live
    2026-10-14: 19 px strip inside one person's 40 px box -> 'two people at the desk', nobody named).
    Someone half behind another (Ali behind Theo, ~55 % inside, similar width) is kept.
    parts (2026-10-25): an UPPER-BODY box of a person already boxed whole - same top edge, similar width,
    >= 85 % inside, smaller - is the same person too. The 960-px detector gives these for seated / bending
    people and each started an extra track (reviewed lab clip: 11 tracks for 5 people). Someone seated
    behind a standing person has a lower top edge and is kept."""
    def inside(a, e):
        ix = max(0.0, min(a[0] + a[2], e[0] + e[2]) - max(a[0], e[0]))
        iy = max(0.0, min(a[1] + a[3], e[1] + e[3]) - max(a[1], e[1]))
        return ix * iy / max(a[2] * a[3], 1.0)

    def part_of(a, e):
        return (inside(a, e) > 0.85 and a[2] * a[3] < e[2] * e[3] and abs(a[1] - e[1]) < 0.15 * e[3]
                and a[2] > 0.6 * e[2])
    return [b for i, b in enumerate(boxes)
            if not any(j != i and ((inside(b, e) > 0.7 and b[2] < 0.6 * e[2]) or (parts and part_of(b, e)))
                       for j, e in enumerate(boxes))]


def at_door(box, door_rect) -> bool:
    """A person coming through the door. The drawn door box is narrow and the detector sees a
    person only once most of the body is in view - by then the centre has left the box (lab
    2026-10-14: entry recorded, nobody named). So: the person's box overlaps the widened door zone."""
    if door_rect is None:
        return False
    dx, dy, dw, dh = door_rect
    zx, zy = dx - DOOR_GROW_W * dw, dy - DOOR_GROW_H / 2 * dh
    zw, zh = dw * (1 + 2 * DOOR_GROW_W), dh * (1 + DOOR_GROW_H)
    x, y, w, h = box
    ix = max(0.0, min(x + w, zx + zw) - max(x, zx))
    iy = max(0.0, min(y + h, zy + zh) - max(y, zy))
    return w * h > 0 and ix * iy / (w * h) >= DOOR_OVERLAP


def in_rect(pt, rect) -> bool:
    return rect is not None and rect[0] <= pt[0] <= rect[0] + rect[2] and rect[1] <= pt[1] <= rect[1] + rect[3]


@dataclass
class Identity:
    """A named person's locked look, learnt only while they stand alone."""
    look: Look
    samples: int = 1


class Labeler:
    """
    Names come from the door, never from guessing:

      * a person who appears in the DOOR AREA soon after a door grant gets
        the name of that entry;
      * when exactly one name inside is still unassigned and exactly one
        visible person is unlabelled, that person must be them;
      * everyone else stays "Unknown" - a wrong name is worse than none.

    A face can name a person too (face_vote, from the face server's
    templates): only after FACE_VOTES agreeing matches within FACE_WINDOW_S.
    Such a person keeps the name while in view, but is ON HOLD (entered =
    False) until the door records their entry - the camera says who, only
    the door says they came in properly. A door name is never overridden.

    Once named, the name is LOCKED to the person's look (clothes, hair,
    body), learnt only from frames where they stand clear of everyone:

      * after two or more people touch and come apart, the names go back
        to the looks they belong to (swapped if the tracker mixed them up);
      * someone who vanished for a moment (behind a robot, out of view)
        gets their name back when they reappear - only on a clear match,
        else they stay Unknown until the door or elimination says.

    occupants: [{"auth_subject", "name", "role", "entered_at" (epoch s)}]
    door_rect: the door area in frame pixels (x, y, w, h) or None.
    """
    ENTRY_MATCH_S = 25.0
    LOCK_SAMPLES = 3                   # alone-frames before a look can move a name
    SETTLE_S = 0.6                     # apart this long before names are re-checked
    SWAP_MARGIN = 0.05                 # a swap must fit this much better
    HANDBACK_SMALL_S = 3.0             # a tiny (unjudgeable) box gets a name back by place only this soon
    REACQUIRE_MAX = 0.18               # this alike to get a name back (was 0.30, then 0.25: Theo got Ali's name when Ali was not detected)...
    REACQUIRE_MARGIN = 0.10            # ...and this much more alike than every other person in view (was 0.08)
    LEARN_MAX = 0.45                   # a frame this different is not learnt (likely a mix-up)
    FACE_VOTES = 2                     # agreeing face matches before a face names someone
    FACE_WINDOW_S = 10.0               # ...within this long
    FACE_KEEP_S = 15 * 60.0            # a face-named look is remembered this long out of view
    FACE_REACQUIRE_MAX = 0.22          # stricter than a door name: no door entry backs it up
    MIN_LOOK_H = 80                    # px: a smaller (far / half-hidden) person's look is not judged
    FRESH_S = 1800.0                   # elimination only for names entered / seen within 30 min
    # 2026-10-15 (owner's two-camera brief): never name by elimination or by place alone - a
    # guess can land on the wrong person. Unknown until door, face or a clear look says who.
    ALLOW_ELIMINATION = False
    HANDBACK_BY_PLACE = False
    # LOOK GUESS (owner 2026-11-10 / 11: "after a restart I am Unknown again"; "the name should come back").
    # A person this camera named before (door entry still open, or a face name seen within FACE_KEEP_S - both
    # survive a restart on disk) and who is in view again WITHOUT a name gets it back from their stored look
    # as a MARKED GUESS: source "look", shown "Name ? (look)". It is never a confirmed name: it does not
    # travel to the other camera, is not learnt from, yields to a door entry, is dropped the moment this
    # camera's face matches say someone else, and becomes a real name only when the face agrees. Rules:
    # the look is clear (at most LOOK_GUESS_MAX), clearly better than every other stored person for this
    # track and than every other unnamed person in view for this name (LOOK_GUESS_MARGIN), the person stands
    # alone, upright and big enough to judge, and all of that held LOOK_GUESS_PASSES passes in a row.
    LOOK_GUESS = os.environ.get("SMARTLAB_LOOK_GUESS", "on").lower()      # off / observe (log only) / on
    LOOK_GUESS_MAX = 0.18              # = REACQUIRE_MAX
    LOOK_GUESS_MARGIN = 0.10           # = REACQUIRE_MARGIN
    LOOK_GUESS_PASSES = 14             # ~2 s at 7 analyses a second
    GUESS_SOURCES = ("desk", "look")   # names shown with "?": never evidence for anything else

    def __init__(self):
        from identity import IdentityLedger
        self.identities: dict[str, Identity] = {}
        self.votes: dict[int, list[tuple[str, float]]] = {}
        self.ledger = IdentityLedger()          # evidence, state, confidence per track
        self.events: list = []                  # identity events of the last assign()
        self._review: list = []                 # decisions for staff to check (PERSON_IDENTITY_REVIEW)
        # Named by face (not entered at the door): who, and when last seen -
        # so they get their name back by their look after the track was lost.
        self.face_named: dict[str, tuple[dict, float]] = {}
        # S-3 (24 Nov): people named ONLY as a returning-look guess who are neither checked in nor face-named. Kept apart
        # from face_named (never saved, never read by home_desk / crossings) and gone after LOOK_BACK_KEEP_S.
        self.look_guessed: dict[str, float] = {}

    LOOK_BACK_KEEP_S = 120.0

    def look_back(self, t: Track, who: dict, now: float) -> None:
        """The marked guess "Name ? (look)" for someone who came back (labmap.restore)."""
        label = who["auth_subject"]
        self.look_guessed[label] = now
        if not hasattr(self, "guess_named_at"):
            self.guess_named_at: dict[str, float] = {}
        self.guess_named_at[label] = now               # a later door entry of this person takes the name
        self._give(t, who, "look", how="came back (same look) - guess")

    def save(self, path: str) -> None:
        """Locked looks and face names to disk, so a restart does not forget who is who."""
        arrays, meta = {}, {"identities": {}, "face_named": {}}
        for label, ident in self.identities.items():
            meta["identities"][label] = ident.samples
            if ident.look.color is not None:
                arrays[f"c_{label}"] = ident.look.color
            if ident.look.deep is not None:
                arrays[f"d_{label}"] = ident.look.deep
        for label, (who, seen) in self.face_named.items():
            meta["face_named"][label] = {"who": who, "seen": seen}
        import json
        arrays["meta"] = np.frombuffer(json.dumps(meta).encode(), np.uint8)
        np.savez(path, **arrays)

    def load(self, path: str, now: float) -> int:
        """Back from disk: face names seen within FACE_KEEP_S, and their looks."""
        import json
        d = np.load(path, allow_pickle=False)
        meta = json.loads(bytes(d["meta"]).decode())
        for label, samples in meta["identities"].items():
            look = Look(d[f"c_{label}"] if f"c_{label}" in d.files else None,
                        d[f"d_{label}"] if f"d_{label}" in d.files else None)
            self.identities[label] = Identity(look, samples)
        # 2026-10-12: face names were not restored - after a restart a name by look alone went to the wrong
        # person (3 people, 2 saved names). 2026-11-11: they come back as CANDIDATES only (seen within
        # FACE_KEEP_S): a confirmed name still needs the face again (assign step 2 asks for a face match of
        # that track), the look alone gives at most the marked guess (_look_guess).
        for label, rec in (meta.get("face_named") or {}).items():
            seen = float(rec.get("seen", 0))
            if label in self.identities and 0 <= now - seen <= self.FACE_KEEP_S and isinstance(rec.get("who"), dict):
                self.face_named[label] = (rec["who"], seen)
        return len(self.identities)

    def face_vote(self, track_id: int, label: str, now: float, score: Optional[float] = None):
        """The face server matched this track's face to `label`."""
        self.votes.setdefault(track_id, []).append((label, now))
        self.ledger.face_observation(track_id, label, score, now)

    def assign(self, tracks: list[Track], occupants: list[dict], door_rect, now: float,
               known: Optional[list[dict]] = None, coasting: Optional[list[Track]] = None):
        """coasting: tracks the tracker still keeps but did not see a moment ago (a seated person missed
        behind a monitor for a second or two). Their names stay in use: nobody else gets them and they are
        not reported lost (lab 2026-10-19: each miss logged NAME_LOST, and the desk gave the same name to a
        second person - NAME_ON_TWO_PEOPLE x24)."""
        self.coasting = [t for t in (coasting or []) if t.label]
        inside = {o["auth_subject"]: o for o in occupants}
        # A door name whose person left the lab is dropped from its track (a
        # face name stays: the face, not the door, said who it is).
        for label in list(self.look_guessed):
            if label in inside or now - self.look_guessed[label] > self.LOOK_BACK_KEEP_S:
                del self.look_guessed[label]
        for t in tracks:
            if t.label and t.label not in inside and t.source not in ("face", "peer", "operator") \
                    and not (t.source in ("look", "desk") and t.label in self.face_named) \
                    and not (t.source == "look" and t.label in self.look_guessed):
                t.label = t.name = t.role = t.source = t.mismatch = None
                t.verified = False
        held = self._in_use(tracks)
        for t in tracks:
            if t.label and t.source == "face" and t.label in self.face_named:
                self.face_named[t.label] = (self.face_named[t.label][0], now)
        for label in list(self.face_named):
            if label in inside or now - self.face_named[label][1] > self.FACE_KEEP_S:
                del self.face_named[label]     # entered at the door (named by it now), or long gone
        for label in list(self.identities):
            if label not in inside and label not in held and label not in self.face_named:
                del self.identities[label]
        self._drop_contradicted(tracks)
        self._doubt_confirmed(tracks, now)
        self._face(tracks, inside, {k["auth_subject"]: k for k in (known or [])}, now)

        if not hasattr(self, "label_seen"):
            self.label_seen: dict[str, float] = {}       # name on any track (any source), last time
            self.label_anchor: dict[str, float] = {}     # name on a track by real evidence (not the desk)
        for t in list(tracks) + self.coasting:
            if t.label:
                self.label_seen[t.label] = now
                if t.source not in self.GUESS_SOURCES:
                    self.label_anchor[t.label] = now
        self._fix_after_crossing(tracks, inside, now)
        self._hand_back(tracks, inside, now)

        # A desk name is a guess ("whoever sits there"); a door entry AFTER it is fact: the
        # desk-sitter drops the name and the person walking in gets it (owner, 2026-10-14).
        for o in occupants:
            for t in tracks:
                if t.label == o["auth_subject"] and t.source == "desk"                         and o["entered_at"] > getattr(self, "desk_named_at", {}).get(t.label, float("inf")):
                    self._note("DESK_NAME_YIELDS_TO_DOOR", t.id, t.label,
                               "a new door entry for this person - the one at the desk is someone else")
                    t.label = t.name = t.role = None
                    t.source, t.named_by = None, None
        for o in occupants:                        # a door entry AFTER a look guess: the guess yields too
            for t in tracks:
                if t.label == o["auth_subject"] and t.source == "look" \
                        and o["entered_at"] > getattr(self, "guess_named_at", {}).get(t.label, float("inf")):
                    self._note("LOOK_GUESS_YIELDS_TO_DOOR", t.id, t.label,
                               "a new door entry for this person - the guessed one is someone else")
                    t.label = t.name = t.role = None
                    t.source, t.named_by = None, None
        taken = self._in_use(tracks)
        free = [o for o in occupants if o["auth_subject"] not in taken]

        # 1) A person who CAME IN through the door right after an entry: that entrant.
        self._door_entries(tracks, free, door_rect, now)

        # 2) Someone named before, back in view: by their locked look (door
        #    names, and face names not entered yet - those stay on hold).
        #    A face name (nobody entered: no door to back it up) is given back
        #    only to a person seen big enough to judge their look, who fits it
        #    clearly better than every other unnamed person in view - else it
        #    could land on a small, half-hidden stranger.
        faced = {k: v[0] for k, v in self.face_named.items() if k not in taken}
        for label, who in faced.items():
            # Also needs at least one face match of THIS person to that label: by
            # look alone the name went to someone else after the person left
            # (2026-10-12, the lab engineer's name on the person at the FANUC).
            cands = sorted((d, t.id, t) for t in tracks
                           if not t.label and not t.crowded and t.box[3] >= self.MIN_LOOK_H
                           and any(l == label for l, _ in self.votes.get(t.id, []))
                           and (d := self._distance(t, label)) is not None)
            others = [d for t in tracks if not t.label and t.box[3] < self.MIN_LOOK_H
                      and (d := self._distance(t, label)) is not None]
            if not cands or cands[0][0] > self.FACE_REACQUIRE_MAX:
                continue
            rivals = [c[0] for c in cands[1:]] + others
            if rivals and min(rivals) - cands[0][0] < self.REACQUIRE_MARGIN:
                continue
            self._give(cands[0][2], who, "face", how="look")
        # Each free door name goes to the unnamed person who looks MOST like it,
        # and only if they beat every other unnamed person in view clearly - not
        # to the first one close enough (2026-10-12: Ali's name went to Theo and
        # to another man that way). The body model must be known too (it tells
        # apart people whose colours are alike).
        for o in list(free):
            label = o["auth_subject"]
            cands = sorted((d, t.id, t) for t in tracks
                           if not t.label and not t.crowded and t.box[3] >= self.MIN_LOOK_H
                           and t.look is not None
                           # Owner's rule (2026-10-12): a lost name comes back only to a
                           # person whose OWN face matched it - never by clothes alone.
                           and any(l == label for l, _ in self.votes.get(t.id, []))
                           and (d := self._distance(t, label)) is not None)
            if not cands or cands[0][0] > self.REACQUIRE_MAX:
                continue
            rivals = [c[0] for c in cands[1:]] + [
                d for t in tracks if not t.label and t.box[3] < self.MIN_LOOK_H
                and (d := self._distance(t, label)) is not None]
            if rivals and min(rivals) - cands[0][0] < self.REACQUIRE_MARGIN:
                continue
            self._give(cands[0][2], o, how="look")
            free.remove(o)

        self._look_guess(tracks, inside, now)

        # 3) Elimination: one free name, one unlabelled person - but only a FRESH name: entered
        #    within FRESH_S or seen on someone by this camera within FRESH_S. Nobody records exits
        #    in the test setup, so an entry from hours ago (live 2026-10-14: USER2, 2.2 h, never
        #    seen) would otherwise name a stranger.
        if not hasattr(self, "seen_at"):
            self.seen_at: dict[str, float] = {}
        for t in tracks:
            if t.label:
                self.seen_at[t.label] = now
        fresh = [o for o in free if now - o["entered_at"] <= self.FRESH_S
                 or now - self.seen_at.get(o["auth_subject"], -1e9) <= self.FRESH_S]
        unlabelled = [t for t in tracks if not t.label]
        if self.ALLOW_ELIMINATION and len(free) == 1 and len(fresh) == 1 and len(unlabelled) == 1:
            self._give(unlabelled[0], fresh[0], how="elimination")

        self._one_name_one_person(tracks)
        self._veto(tracks)             # before learning: never learn a wrong look into a name
        self._learn(tracks)
        for t in tracks:
            t.entered = bool(t.label and t.label in inside)
        self._verify(tracks)
        self.events = self.ledger.update(tracks, now, self._distance, self._agreed) + self._review
        self._review = []

    # Door entries (2026-10-18, owner's two-camera brief: never a name for being near the door at the
    # right time). A track is the entrant of an entry only when ALL hold:
    #   * it was AT THE DOOR WHEN FIRST SEEN (came in) - not someone who walked to the door later or
    #     was already standing there;
    #   * it was first seen after the entry (ENTRY_PRE_S slack), within ENTRY_MATCH_S;
    #   * it is ENTRY_SETTLE_S old, so a second person right behind is seen before anyone is named;
    #   * it is the ONLY such person for the ONLY such entry. Two people in together, or two entries
    #     at once, cannot be told apart by timing: nobody is named, a review note is written, and the
    #     face (or staff) decides.
    ENTRY_PRE_S = 3.0
    ENTRY_SETTLE_S = 1.5

    def _door_entries(self, tracks: list[Track], free: list[dict], door_rect, now: float):
        if not hasattr(self, "born_at_door"):
            self.born_at_door: dict[int, bool] = {}
            self.ambiguous_noted: set = set()
        live = {t.id for t in tracks}
        for tid in [k for k in self.born_at_door if k not in live]:
            del self.born_at_door[tid]
        for t in tracks:
            if t.id not in self.born_at_door:            # first sight decides, once
                self.born_at_door[t.id] = bool(at_door(t.box, door_rect))
                if self.born_at_door[t.id]:
                    t.entered_at_door = True
        if not free:
            return

        def fits(t, o):
            return o["entered_at"] - self.ENTRY_PRE_S <= t.first_seen <= o["entered_at"] + self.ENTRY_MATCH_S
        cands = [t for t in tracks if not t.label and self.born_at_door.get(t.id)]
        for t in sorted(cands, key=lambda t: t.first_seen):
            if t.label:
                continue
            mine = [o for o in free if fits(t, o)]
            if not hasattr(t, "_door_noted"):
                t._door_noted = True
                self._note("DOOR_NEW_PERSON", t.id, None, "entries waiting: "
                           + (", ".join(f"{o['auth_subject']} {t.first_seen - o['entered_at']:+.0f} s" for o in free) or "none")
                           + ("" if mine else " - none fits (came in before the entry, or too late): not named"))
            if not mine or now - t.first_seen < self.ENTRY_SETTLE_S:
                continue
            rivals = [u for u in cands if u is not t and not u.label and any(fits(u, o) for o in mine)]
            if len(mine) > 1 or rivals:
                key = (t.id, tuple(sorted(o["auth_subject"] for o in mine)))
                if key not in self.ambiguous_noted:
                    self.ambiguous_noted.add(key)
                    detail = (f"{1 + len(rivals)} people came in for {len(mine)} entr{'y' if len(mine) == 1 else 'ies'} "
                              f"({', '.join(o['auth_subject'] for o in mine)}) - timing cannot tell who is who, "
                              "nobody named by the door; the face or staff decides")
                    self._note("DOOR_ENTRY_AMBIGUOUS", t.id, None, detail)
                    self._flag(t.id, None, detail)
                continue
            self._give(t, mine[0], how="door")
            free.remove(mine[0])

    def _flag(self, track_id, label, detail: str):
        """A decision staff should look at (raised as a PERSON_IDENTITY_REVIEW event by the service)."""
        from identity import IdentityEvent
        if not hasattr(self, "_review"):
            self._review = []
        self._review.append(IdentityEvent("PERSON_IDENTITY_REVIEW", track_id, label, detail))

    def _face(self, tracks: list[Track], inside: dict, known: dict, now: float):
        live = {t.id for t in tracks}
        for tid in list(self.votes):
            recent = [v for v in self.votes[tid] if now - v[1] <= self.FACE_WINDOW_S]
            if tid not in live or not recent:
                del self.votes[tid]
            else:
                self.votes[tid] = recent
        taken = self._in_use(tracks)
        for t in tracks:
            label = self._agreed(t)
            if t.label and t.source == "look" and label == t.label:          # the face confirms the guess
                who = inside.get(label) or known.get(label) or (self.face_named.get(label) or [None])[0]
                if who is not None:
                    self._give(t, who, "door" if label in inside else "face", how="face")
                    self._note("LOOK_GUESS_CONFIRMED", t.id, label, "this camera's face matches agree with the guess")
                    if label not in inside:
                        self.face_named[label] = (who, now)
                continue
            if t.label or label is None:
                continue
            who = inside.get(label) or known.get(label)
            if who is None or label in taken:
                continue
            self._give(t, who, "face", how="face")
            taken.add(label)
            if label not in inside:
                self.face_named[label] = (who, now)

    def _drop_contradicted(self, tracks: list[Track]):
        """A name only CARRIED OVER to this track - from the other camera (peer) or the desk - is dropped when this
        camera's own face matches (FACE_VOTES agreeing) clearly say someone else, while the person touches nobody
        (lab 2026-10-19 19:05: Theo's name, rightly handed to camera 2, stayed on that track through a crossing in
        which it went onto Ali - the face said USER1 and the name stayed). The face then names the person by the
        normal rule (_face). A door name is never dropped this way: its mismatch flag stays (card sharing?)."""
        for t in tracks:
            if not t.label or t.source not in ("peer", "desk", "look") or t.crowded:
                continue
            face = self._agreed(t)
            if face is not None and face != t.label:
                self._note("NAME_DROPPED_FACE_DISAGREES", t.id, t.label,
                           f"name carried over ({t.source}); this camera's face matches say {face}")
                t.label = t.name = t.role = t.source = None
                t.named_by, t.verified, t.entered = None, False, False

    # Lab 24 Nov 2026: a staff-confirmed name stayed on the wrong person after two people met (USER1 -> USER12, 13 min).
    # The re-deal after a crossing skips staff names (owner, 18 Nov) and _veto's 0.65 was above what different people
    # measure. On the 16:36 recording (the tracks seen >= 20 times alone): same track > 5 s apart p95 0.42 / 0.49, p99 0.46 /
    # 0.55; two people at once p5 0.48 / 0.45, median 0.54. So: the look of the confirmed person is kept until somebody
    # touches them; after a touch a clearly different look, DOUBT_CHECKS times in a row, turns the name into the marked
    # guess "Name ? (look)" (gone after LOOK_BACK_KEEP_S unless a face or staff confirms). The name never moves to anyone.
    DOUBT_AT = 0.46                    # replay: 0 of 6 right names doubted, 4 of 8 simulated swaps caught (median 21 s)
    DOUBT_CHECKS = 10                  # looks in a row, alone and big enough (~2 s)
    DOUBT_REF_MIN = 3

    def _doubt_confirmed(self, tracks: list[Track], now: float):
        if not hasattr(self, "confirmed_ref"):
            self.confirmed_ref: dict[int, dict] = {}
        live = {t.id for t in tracks if t.source == "operator" and t.label} | {t.id for t in getattr(self, "coasting", [])}
        self.confirmed_ref = {k: v for k, v in self.confirmed_ref.items() if k in live}
        for t in tracks:
            if t.source != "operator" or not t.label:
                continue
            ref = self.confirmed_ref.get(t.id)
            if ref is None or ref["label"] != t.label or ref["at"] != getattr(t, "confirmed_at", None):
                ref = self.confirmed_ref[t.id] = {"label": t.label, "at": getattr(t, "confirmed_at", None), "looks": {},
                                                  "n": {}, "touched": False, "unlike": 0, "like": 0}
            # quarantine (1C): from a touch until the look has fitted the reference again, nothing is learnt from this track
            if t.crowded:
                # 1B: touched before there was a reference. With some samples they stay the reference (a later look must
                # fit them); with none the reference starts after the touch - and the touch itself cannot be checked.
                if max(ref["n"].values(), default=0) > 0:
                    ref["touched"], ref["like"] = True, 0
                elif not ref.get("early"):
                    ref["early"] = True
                    self._note("CONFIRMED_NAME_TOUCHED_EARLY", t.id, t.label,
                               "touched someone before this camera saw the confirmed person alone - a swap in this moment cannot be checked")
                t.quarantine = True
                continue
            t.quarantine = ref["unlike"] > 0 or (ref["touched"] and ref["like"] < self.DOUBT_REF_MIN) \
                or (bool(ref.get("early")) and max(ref["n"].values(), default=0) < self.DOUBT_REF_MIN)
            if t.look is None or t.look.deep is None or t.box[3] < self.MIN_LOOK_H:
                continue
            kind = bool(t.look.partial)                    # a seated view is compared with seated views, a whole one with whole
            if not ref["touched"]:
                ref["looks"][kind] = blend(ref["looks"].get(kind), t.look, 0.1) if kind in ref["looks"] else t.look
                ref["n"][kind] = ref["n"].get(kind, 0) + 1
                continue
            base = kind if ref["n"].get(kind, 0) >= self.DOUBT_REF_MIN else max(ref["n"], key=lambda k: ref["n"][k])
            d = look_distance(ref["looks"][base], t.look)
            if d is None:
                continue
            if d <= self.DOUBT_AT:
                ref["unlike"] = 0
                ref["like"] += 1
                if ref["n"].get(kind, 0) < self.DOUBT_REF_MIN:      # a thin reference grows only from looks that fit it
                    ref["looks"][kind] = blend(ref["looks"].get(kind), t.look, 0.1) if kind in ref["looks"] else t.look
                    ref["n"][kind] = ref["n"].get(kind, 0) + 1
                t.quarantine = ref["like"] < self.DOUBT_REF_MIN
                continue
            ref["unlike"] += 1
            ref["like"] = 0
            t.quarantine = True
            if ref["unlike"] >= self.DOUBT_CHECKS:
                who = {"auth_subject": t.label, "name": t.name, "role": t.role}
                detail = (f"does not look like the person staff confirmed (distance {d:.2f}, {self.DOUBT_CHECKS} checks) "
                          "since people touched - shown as a guess, please check")
                self._note("CONFIRMED_NAME_DOUBTED", t.id, t.label, detail)
                self._flag(t.id, t.label, detail)
                self.look_back(t, who, now)
                t.doubted, t.quarantine = who["auth_subject"], True      # 1A: only a face, the door or staff bring it back
                self.confirmed_ref.pop(t.id, None)

    def _in_use(self, tracks: list[Track]) -> set:
        """Names on a track in view, or on one the tracker still keeps for a moment (coasting)."""
        return {t.label for t in tracks if t.label} | {t.label for t in getattr(self, "coasting", []) if t.label}

    # 2026-11-11 (owner: "keep my label in a dead zone"): 20 -> 60 s. The hand-back still needs the same place AND
    # a clear look (REACQUIRE_MAX); scenario_bench 07c/07d (25 s behind the pillar, look-alike at the spot): no false name.
    HANDBACK_S = 60.0                  # a lost named track's name waits this long (from when it was last seen)
    HANDBACK_PLACE_S = 20.0            # after this, the place no longer decides alone: also a look margin (below)
    WALK_PREDICT_S = 4.0               # a walking person's lost name is looked for this far along their path

    def _hand_back(self, tracks: list[Track], inside: dict, now: float):
        """Same place, moments later: a person sitting behind monitors keeps
        dropping out of detection and comes back as a NEW track. The name of a
        track lost here goes to the one new unnamed track that appears where
        it was (any size - by place, not by look). Never when two could fit."""
        if not hasattr(self, "lost"):
            self.lost: dict[int, tuple] = {}         # track id -> (box, who, source, lost at)
            self.last_named: dict[int, tuple] = {}
        live = {t.id: t for t in tracks}
        coast = {t.id for t in getattr(self, "coasting", [])}     # not seen a moment ago, but still tracked
        if not hasattr(self, "last_seen_at"):
            self.last_seen_at: dict[int, float] = {}  # track id -> when a named track was last seen
        if not hasattr(self, "lost_vel"):
            self.lost_vel: dict[int, tuple] = {}     # track id -> speed (px/s) when last seen
            self.last_vel: dict[int, tuple] = {}
        if not hasattr(self, "lost_why"):
            self.lost_why: dict[int, str] = {}       # why the name is not handed back yet (log)
        for tid in [k for k in self.lost if k in live]:   # back under its own id (tracker kept it): not lost
            del self.lost[tid]
            self.lost_vel.pop(tid, None)
            self.lost_why.pop(tid, None)
        for tid, rec in list(self.last_named.items()):
            if tid not in live and tid not in coast:          # the tracker let it go: really lost
                self.lost[tid] = (*rec, self.last_seen_at.pop(tid, now))
                self.lost_vel[tid] = self.last_vel.pop(tid, (0.0, 0.0))
                del self.last_named[tid]
                self._note("NAME_LOST", tid, rec[1]["auth_subject"],
                           f"track ended - waiting up to {self.HANDBACK_S:.0f} s to hand the name back")
        for tid in [k for k, v in self.lost.items() if now - v[3] > self.HANDBACK_S]:
            self._note("NAME_NOT_HANDED_BACK", tid, self.lost[tid][1]["auth_subject"],
                       f"{self.lost_why.pop(tid, 'no new person appeared there')} - the face must name them again")
            del self.lost[tid]
            self.lost_vel.pop(tid, None)
        held = self._in_use(tracks)
        claims: dict[int, list] = {}
        for tid, (box, who, source, at) in self.lost.items():
            label = who["auth_subject"]
            if label in held or (source == "door" and label not in inside):
                continue
            vel = self.lost_vel.get(tid, (0.0, 0.0))
            walking = math.hypot(*vel) > Tracker.STILL_SPEED * max(box[3], 1.0)

            def fits(t, box=box, at=at, vel=vel, walking=walking):
                # A walking person lost mid-stride reappears further along their path, not at the
                # spot (lab 2026-10-19: Theo named by the door, track broke 2.4 s later, the new
                # track started a step ahead -> "no new person at that place" -> Unknown). The look
                # must still agree (below) - this only widens WHERE a candidate may start.
                cx, cy = _center(box)
                reach = 0.6 * max(box[2], box[3])
                lo, hi = 0.5, 2.0
                if walking:
                    # anywhere along the path the walk would have taken them by now (they may have
                    # stopped on the way): distance to that segment, not to the spot
                    dt = min(max(now - at, 0.0), self.WALK_PREDICT_S)
                    sx, sy = vel[0] * dt, vel[1] * dt
                    qx, qy = t.center()
                    u = max(0.0, min(1.0, ((qx - cx) * sx + (qy - cy) * sy) / max(sx * sx + sy * sy, 1e-9)))
                    cx, cy = cx + u * sx, cy + u * sy
                    reach += 0.25 * math.hypot(sx, sy)
                    lo, hi = 0.33, 3.0                 # walking towards / away from the camera
                return (math.hypot(t.center()[0] - cx, t.center()[1] - cy) <= reach
                        and lo <= (t.box[2] * t.box[3]) / max(box[2] * box[3], 1.0) <= hi)
            placed = [t for t in tracks if not t.label and not t.vetoed(label) and t.first_seen >= at - 1.0 and fits(t)]
            near = apart = [t for t in placed if not t.crowded]
            # Big enough to judge the look: the look must agree too (someone
            # else walking through that place is not them).
            # The look must always agree - a person sitting in the same place is
            # not them (2026-10-12 root cause #4: small / seated boxes skipped this).
            # Too small to judge (a head behind a monitor): by place only within
            # HANDBACK_SMALL_S; anything bigger needs the look too.
            near = [t for t in near if
                    (self.HANDBACK_BY_PLACE and t.box[3] < self.MIN_LOOK_H and now - at <= self.HANDBACK_SMALL_S) or
                    ((d := self._distance(t, label)) is not None and d <= self.REACQUIRE_MAX)]
            # Sitting side by side touches the neighbour the whole time, so the person never
            # became "apart" and the name expired (lab 2026-10-14: Ali next to Theo). If the ONLY
            # new person at that place touches someone, the look alone (not the place) may still
            # hand it back. The neighbour is no candidate: their track is older than the loss.
            if not apart and len(placed) == 1:
                t1 = placed[0]
                if (d := self._distance(t1, label)) is not None and d <= self.REACQUIRE_MAX:
                    near = [t1]
            # Past the old 20 s window (dead zone, up to HANDBACK_S) the place alone says little: the candidate
            # must also be clearly more alike than every other unnamed person in view (REACQUIRE_MARGIN), as a
            # look re-acquire. test_a_face_name_never_lands_on_a_small_half_hidden_person: two equal looks -> nobody.
            if len(near) == 1 and now - at > self.HANDBACK_PLACE_S:
                d0 = self._distance(near[0], label)
                rivals = [d for o in tracks if not o.label and o is not near[0]
                          and (d := self._distance(o, label)) is not None]
                if d0 is None or any(d - d0 < self.REACQUIRE_MARGIN for d in rivals):
                    self.lost_why[tid] = "after a long gap another person in view looks as alike"
                    near = []
                    continue
            if len(near) == 1:
                claims.setdefault(near[0].id, []).append((tid, who, source))
            else:
                self.lost_why[tid] = ("no new person at that place" if not placed else
                                      "the new person there is still touching someone" if not apart else
                                      "the look did not match" if not near else
                                      f"{len(near)} people fit (too close to tell)")
        for t_id, cl in claims.items():
            if len(cl) != 1:
                continue                            # two lost names fit this one: nobody
            tid, who, source = cl[0]
            if who["auth_subject"] in held:         # V-F10: this name already went to another track this pass
                continue
            self._give(live[t_id], who, source, how="place")
            held.add(who["auth_subject"])
            del self.lost[tid]
            self.lost_vel.pop(tid, None)
        for t in tracks:
            if t.label:
                self.last_vel[t.id] = t.vel
                self.last_seen_at[t.id] = t.last_seen
                self.last_named[t.id] = (t.box, {"auth_subject": t.label, "name": t.name, "role": t.role},
                                         t.source)
            else:
                self.last_named.pop(t.id, None)
                self.last_seen_at.pop(t.id, None)

    DESK_CHAIN_GAP_S = 120.0           # the desk may re-name its owner whose name was on a track this recently...
    DESK_FRESH_S = 600.0               # ...or who entered / was recognised / was named by real evidence this recently

    def home_desk(self, tracks: list[Track], desks: dict, zones_px: dict, occupants: list[dict],
                  known: dict, now: float, standing_ratio: float = 2.2):
        """Owner's rule (2026-10-14): a person's own desk names them - but ONLY when the system
        already knows they are in the lab (door entry, or their face recognised), and only if
        exactly one unnamed, seated person is at that desk. desks: {"USER5": ["PC-09", "PC-10"]};
        zones_px: zone name -> (x, y, w, h) in frame pixels."""
        taken = self._in_use(tracks)
        inside = {o["auth_subject"]: o for o in occupants}
        for label, names in desks.items():
            if label in taken:
                continue
            who = inside.get(label) or (self.face_named.get(label) or (None,))[0]
            if who is None:
                continue                                  # not known to be in the lab: no naming by desk
            # The desk alone never names anyone (lab 2026-10-19: in 4 episodes - 16:14, 16:15, 17:02, 18:36 -
            # whoever sat at PC-09/PC-10 got the lab engineer's name from a door entry hours old, while camera 2's face
            # match said USER1; CROSSCAM_CONFLICT x243, NAME_ON_TWO_PEOPLE x24). It only CONTINUES evidence:
            #  * the name was on a track moments ago (DESK_CHAIN_GAP_S: a seated person's track breaks behind
            #    the monitors and comes back as a new one), or
            #  * the door, the face or another camera placed them in the lab within DESK_FRESH_S.
            last_on = getattr(self, "label_seen", {}).get(label, -1e9)
            anchor = max(float((inside.get(label) or {}).get("entered_at") or 0.0),
                         (self.face_named.get(label) or (None, -1e9))[1],
                         getattr(self, "label_anchor", {}).get(label, -1e9))
            if now - last_on > self.DESK_CHAIN_GAP_S and now - anchor > self.DESK_FRESH_S:
                noted = getattr(self, "_desk_unused_noted", {})
                if now - noted.get(label, -1e9) > 300:
                    self._desk_unused_noted = {**noted, label: now}
                    via = "door" if label in inside else "face"
                    ago = min(now - last_on, now - anchor) / 60
                    self._note("DESK_NOT_USED", None, label,
                               f"in the lab per the {via}, but last seen {ago:.0f} min ago - the desk alone names nobody")
                continue
            rects = [zones_px[n] for n in names if n in zones_px]
            at = [t for t in tracks if not t.label and t.box[2] > 0
                  and not t.vetoed(label)                  # Audit AUD-23 (30 Nov): a vetoed name stays off this track
                  and t.box[3] / t.box[2] <= standing_ratio                      # seated
                  and any(at_desk(t.box, r) for r in rects)]
            # Locked profiles first (owner: "at another person's desk I stay Ali Loay"):
            #  * a named person whose box was just lost AT this desk gets their own name back first
            #    (hand-back, HANDBACK_S) - the desk waits;
            #  * nobody whose look fits ANOTHER locked profile better than the owner's.
            just_lost = [rec for rec in getattr(self, "lost", {}).values()
                         if rec[1]["auth_subject"] != label and any(at_desk(rec[0], r) or iou(rec[0], r) > 0.02 for r in rects)]
            if just_lost:
                continue
            def fits_someone_else(t):
                mine = self._distance(t, label)
                others = [d for other in self.identities if other != label and other not in taken
                          and (d := self._distance(t, other)) is not None]
                # only a CLEAR fit to someone else blocks (an owner without a locked look yet
                # was blocked by any other profile at all - live 2026-10-14, the lab engineer unnamed)
                close_other = [d for d in others if d <= self.REACQUIRE_MAX]
                return bool(close_other) and (mine is None or min(close_other) < mine)
            at = [t for t in at if not fits_someone_else(t)]
            if len(at) == 1:
                self._give(at[0], who, "desk", how="desk")      # weak evidence: a door entry overrides it
                if not hasattr(self, "desk_named_at"):
                    self.desk_named_at: dict[str, float] = {}
                self.desk_named_at[label] = now                  # per name: survives box breaks
                taken.add(label)
                self._note("NAMED_BY_DESK", at[0].id, label, f"seated at {', '.join(names)}; in the lab per "
                           + ("the door" if label in inside else "the face"))

    def desk_hints(self, tracks: list[Track], hints: dict, zones_px: dict, standing_ratio: float = 2.2):
        """Owner 2026-10-21: an UNNAMED person seated at a known desk is shown as a guess - "Eng. Hana?" at
        his desk, "TA?" at the TA's desk - instead of plain "Unknown". hints: {"Eng. Hana?": ["PC-04",
        "PC-01"], "TA?": ["PC-16"]}. Only t.hint is set: no name, no identity state, not counted, not
        shared with the other camera (crosscam reads t.label), and gone as soon as a real name arrives."""
        # 2026-11-17 lab: ONE person per guess. The lab engineer's desks are PC-04 and PC-01; the owner sat at PC-01 in front of
        # that person and BOTH were shown "Eng. Hana?". The guess now goes only to the seated person whose centre is
        # closest to one of those desks (in desk widths) - a guess about one person is never shown on two.
        for t in tracks:
            t.hint = None
        taken: set[int] = set()
        named_now = {(t.name or "").strip().lower() for t in tracks if t.label}
        for text, names in hints.items():
            if text.rstrip("?").strip().lower() in named_now:
                continue                           # that person is already named in view (lab 17 Nov: Ali got "Eng. Hana?")
            rects = [zones_px[n] for n in names if n in zones_px]
            best = None
            for t in tracks:
                if (t.label or t.id in taken or t.box[2] <= 0 or t.box[3] / t.box[2] > standing_ratio
                        or not any(at_desk(t.box, r) for r in rects)):
                    continue
                cx, cy = t.box[0] + t.box[2] / 2, t.box[1] + t.box[3] / 2
                d = min(math.hypot((cx - (r[0] + r[2] / 2)) / max(r[2], 1), (cy - (r[1] + r[3] / 2)) / max(r[3], 1))
                        for r in rects if at_desk(t.box, r))
                if best is None or d < best[0]:
                    best = (d, t)
            if best is not None:
                best[1].hint = text
                taken.add(best[1].id)

    def _note(self, kind: str, track_id, label, detail: str):
        """A decision worth reading later: printed, and kept for /identity (service drains notes)."""
        if not hasattr(self, "notes"):
            self.notes: list[dict] = []
        print(f"[identity] {kind} track {track_id} {label or ''}: {detail}")
        self.notes.append({"kind": kind, "track_id": track_id, "label": label, "detail": detail})

    def _agreed(self, t: Track) -> Optional[str]:
        """The one person FACE_VOTES recent face matches agree on, else None."""
        v = self.votes.get(t.id, [])
        return v[0][0] if len(v) >= self.FACE_VOTES and len({l for l, _ in v}) == 1 else None

    def _verify(self, tracks: list[Track]):
        """Door and face together: VERIFIED when they agree; a door name the face
        clearly contradicts is a MISMATCH (someone used another person's card)."""
        for t in tracks:
            if not t.label:
                continue
            face = self._agreed(t)
            if face == t.label or (t.source == "face" and face is None and t.verified):
                t.mismatch = None
            elif face is not None and t.source != "face":
                t.mismatch, t.verified = face, False
            t.verified = t.entered and t.mismatch is None and (face == t.label or t.source == "face" or t.verified)

    def _distance(self, t: Track, label: str) -> Optional[float]:
        ident = self.identities.get(label)
        if ident is None or ident.samples < self.LOCK_SAMPLES:
            return None
        return look_distance(t.look, ident.look)

    def _fix_after_crossing(self, tracks: list[Track], inside: dict, now: float):
        """People who touched and are now apart: give each name back to the look it belongs to."""
        group = [t for t in tracks if not t.crowded and t.separated_at > -1e9
                 and now - t.separated_at >= self.SETTLE_S]
        for t in group:
            t.separated_at = -1e9      # checked once per separation
        # Door names AND face names: a face-named person (not entered yet) must
        # keep their name through a crossing just the same.
        who = {**{k: v[0] for k, v in self.face_named.items()}, **inside}
        # The face outranks the body look: a track whose current face votes agree on its
        # name keeps it, and nobody takes a name their own face votes contradict.
        # (Lab 2026-10-14: face confirmed Theo on track 22, then the look-only re-deal moved
        # her name to the seated woman beside her - "by crossing", wrong.)
        anchored = {t.id for t in group if t.label and self._agreed(t) == t.label}
        # 2026-11-18 lab: staff confirmed a colleague on a track; 50 s later a look-only re-deal after a crossing moved
        # the lab engineer's name back onto that track. A staff confirmation outranks the body look: that track keeps its name,
        # and no name moves onto it.
        anchored |= {t.id for t in group if t.label and getattr(t, "source", None) == "operator"}
        group = [t for t in group if t.id not in anchored]
        labels = [t.label for t in group if t.label and t.label in who
                  and t.label in self.identities
                  and self.identities[t.label].samples >= self.LOCK_SAMPLES]
        if not labels or len(group) < 2 or len(group) > 6:
            return

        def cost(pairs):
            total = 0.0
            for t, label in pairs:
                said = self._agreed(t)
                if said is not None and said != label:
                    return None                  # their own face says someone else
                if t.vetoed(label) and t.label != label:
                    return None
                if not upright(t.box):
                    return None                  # crouching / lying: the look is not comparable
                d = look_distance(t.look, self.identities[label].look)
                if d is None:
                    return None
                total += d
            return total

        current = cost([(t, t.label) for t in group if t.label in labels])
        if current is None:
            return
        best, best_cost = None, current - self.SWAP_MARGIN
        # 2026-11-18 lab (twice in an hour: a colleague, then the owner at PC-02 got the lab engineer's name): the re-deal may only
        # SWAP names between people who both carried one - never hand a name to someone who had none (look only).
        # A person WITHOUT a name joins only when big enough to judge and clearly alike one of the names (the tracker
        # swapped two boxes while they passed - the look puts the name back), as REACQUIRE_MAX requires elsewhere.
        def clear(t):
            if t.label in labels:
                return True
            if t.box[3] < self.MIN_LOOK_H or not upright(t.box):
                return False
            ds = [look_distance(t.look, self.identities[l].look) for l in labels]
            return any(d is not None and d <= self.REACQUIRE_MAX for d in ds)
        holders = [t for t in group if clear(t)]
        for chosen in itertools.permutations(holders, len(labels)):
            c = cost(list(zip(chosen, labels)))
            if c is not None and c < best_cost:
                best, best_cost = chosen, c
        if best is None:
            return
        before = {t.id: t.label for t in group if t.label in labels}
        for t in group:
            if t.label in labels:
                t.label = t.name = t.role = None
        for t, label in zip(best, labels):
            self._give(t, who[label], source="door" if label in inside else "face", how="crossing")
        moved = any(before.get(t.id) != label for t, label in zip(best, labels))
        detail = ("after people touched, the names went back to the looks they belong to: "
                  + ", ".join(f"{label} -> track {t.id}" for t, label in zip(best, labels) if before.get(t.id) != label))
        if moved:
            self._note("NAMES_SWAPPED_AFTER_CROSSING", best[0].id, None, detail)
            self._flag(best[0].id, None, detail + " (look evidence only - please check)")

    VETO_AT = 0.65                     # this unlike the locked look ...
    VETO_CHECKS = 12                   # ... this many checks in a row (~3 s) = not them: name dropped
    VETO_MIN_H = 160                   # px: only a clear, full-body view can veto (a seated,
                                       # half-hidden person looks different and keeps the name)

    def _one_name_one_person(self, tracks: list[Track]):
        """A name is on ONE person: when two boxes carry it, the one that looks
        most like the locked look keeps it (the older box when the looks cannot
        tell), the others become Unknown."""
        by: dict[str, list[Track]] = {}
        for t in tracks:
            if t.label:
                by.setdefault(t.label, []).append(t)
        for label, ts in by.items():
            if len(ts) < 2:
                continue
            def rank(t):
                d = self._distance(t, label)
                return (d if d is not None else 9.0, t.first_seen)
            keep = min(ts, key=rank)
            for t in ts:
                if t is not keep:
                    detail = (f"{t.name} was on two people at once - kept on track {keep.id} (closer to the "
                              f"locked look / older), track {t.id} is Unknown")
                    self._note("NAME_ON_TWO_PEOPLE", keep.id, label, detail)
                    self._flag(keep.id, label, detail)
                    t.label = t.name = t.role = None

    def _veto(self, tracks: list[Track]):
        """A wrong name is worse than none: a clear, alone view that does not
        look like the person the name is locked to drops the name (Unknown)."""
        if not hasattr(self, "_unlike"):
            self._unlike: dict[int, int] = {}
        if self._unlike:                               # V-F12: drop counters of tracks that are gone
            live = {t.id for t in tracks}
            for tid in [k for k in self._unlike if k not in live]:
                del self._unlike[tid]
        for t in tracks:
            if not t.label or t.crowded or t.look is None or t.box[3] < self.VETO_MIN_H or not upright(t.box):
                continue
            d = self._distance(t, t.label)
            if d is None or d <= self.VETO_AT:
                self._unlike.pop(t.id, None)
                continue
            n = self._unlike.get(t.id, 0) + 1
            self._unlike[t.id] = n
            if n >= self.VETO_CHECKS:
                print(f"[identity] track {t.id}: does not look like {t.name} any more "
                      f"(distance {d:.2f}) - name dropped")
                # Audit AUD-24 (30 Nov): remember WHICH name was dropped (as _doubt_confirmed does): t.vetoed() now
                # refuses it, so the other camera's copy of the old name cannot re-confirm it at once.
                t.doubted, t.quarantine = t.label, True
                t.label = t.name = t.role = None
                self._unlike.pop(t.id, None)

    def _learn(self, tracks: list[Track]):
        for t in tracks:
            if not t.label or t.crowded or t.look is None or t.box[3] < self.MIN_LOOK_H or not upright(t.box):
                continue                   # a tiny / half-hidden / crouching view would blur the locked look
            if t.source in self.GUESS_SOURCES or t.quarantine:
                continue                   # a guess must not teach the look (it would drift); nor a track that may have swapped (1C)
            if t.look.partial:
                continue                   # a waist-up view must not overwrite the whole-person look (PARTIAL_LOOK)
            # Clearly alone (2026-10-12 root cause #7): nobody within a body width,
            # and not touching anyone in the last second.
            if t.last_seen - getattr(t, "crowded_at", -1e9) < 1.0 or any(
                    o is not t and abs(o.center()[0] - t.center()[0]) < 1.5 * max(o.box[2], t.box[2])
                    and abs(o.center()[1] - t.center()[1]) < max(o.box[3], t.box[3]) for o in tracks):
                continue
            ident = self.identities.get(t.label)
            if ident is None:
                self.identities[t.label] = Identity(t.look)
                continue
            d = look_distance(t.look, ident.look)
            if d is not None and d > self.LEARN_MAX and (ident.samples >= self.LOCK_SAMPLES
                                                         or getattr(t, "crowded_at", -1e9) > -1e9):
                continue               # not like them at all: a mix-up, do not learn it
            ident.look = blend(ident.look, t.look, max(0.1, 1.0 / (ident.samples + 1)))
            ident.samples += 1

    def _look_guess(self, tracks: list[Track], inside: dict, now: float) -> None:
        """See LOOK_GUESS. Only ever names an unnamed track, and only as a marked guess."""
        if self.LOOK_GUESS not in ("on", "observe"):
            return
        if not hasattr(self, "_guess_streak"):
            self._guess_streak: dict[tuple[int, str], int] = {}
            self._guess_said: set[tuple[int, str]] = set()
        taken = self._in_use(tracks)
        who_of = {k: v for k, v in inside.items()}
        who_of.update({k: v[0] for k, v in self.face_named.items() if k not in who_of})
        names = [k for k in who_of if k not in taken and k in self.identities]
        free = [t for t in tracks if not t.label]
        keep: dict[tuple[int, str], int] = {}
        for t in free:
            if (not names or t.crowded or t.look is None or t.look.deep is None or t.box[3] < self.MIN_LOOK_H
                    or not upright(t.box) or now - t.separated_at < self.SETTLE_S):
                continue
            d = {k: x for k in names if (x := self._distance(t, k)) is not None}
            if not d:
                continue
            name = min(d, key=d.get)
            a = d[name]
            if t.vetoed(name):
                continue                           # bug 4: seen together with the confirmed person, or a doubted name
            if a > self.LOOK_GUESS_MAX or any(x - a < self.LOOK_GUESS_MARGIN for k, x in d.items() if k != name):
                continue                           # not clear, or another stored person fits about as well
            rivals = [self._distance(o, name) for o in free if o is not t]
            if any(x is not None and x - a < self.LOOK_GUESS_MARGIN for x in rivals):
                continue                           # someone else in view could be that person
            said = self._agreed(t)
            if said is not None and said != name:
                continue                           # this person's own face says someone else
            keep[(t.id, name)] = self._guess_streak.get((t.id, name), 0) + 1
        self._guess_streak = keep
        given: set[str] = set()
        for (tid, name), n in sorted(keep.items(), key=lambda kv: -kv[1]):
            if n < self.LOOK_GUESS_PASSES or name in given:
                continue
            t = next(x for x in free if x.id == tid)
            detail = f"looks like the stored {name} ({self._distance(t, name):.2f}) for {n} passes - shown as a guess"
            if self.LOOK_GUESS != "on":
                if (tid, name) not in self._guess_said:
                    self._guess_said.add((tid, name))
                    self._note("LOOK_GUESS_OBSERVED", tid, name, detail + " (observe mode, nothing changed)")
                continue
            self._give(t, who_of[name], "look", how="look")
            given.add(name)
            if not hasattr(self, "guess_named_at"):
                self.guess_named_at: dict[str, float] = {}
            self.guess_named_at[name] = now
            self._note("LOOK_GUESS", tid, name, detail)

    @staticmethod
    def _give(t: Track, o: dict, source: str = "door", how: Optional[str] = None):
        t.label, t.name, t.role = o["auth_subject"], o.get("name") or o["auth_subject"], o.get("role")
        t.source = source
        t.named_by = how or source
        if source == "operator" or (source in ("face", "door") and (how or source) in ("face", "door")):
            t.doubted, t.quarantine = None, False          # real evidence for this person now
        t.verified, t.mismatch = False, None


# ------------------------------------------------------------------ zones ---
@dataclass
class ZoneState:
    id: int
    name: str
    status: str = "LEARNING"           # LEARNING / OK / IN_USE / CHANGED / MOTION
    score: float = 0.0                 # 0 = as normal, 1 = completely different
    since: float = field(default_factory=time.time)
    reported: bool = False
    new_pose: bool = False             # a robot stopped in a new pose (logged, not an alert)
    home: str = "NOT_SET"              # robots: AT_HOME / AWAY / NOT_SET / RESAVE (box moved since)
    home_score: float = 0.0            # 0 = exactly the HOME look, 1 = completely different


MIN_PATCH = 8                          # px: the smallest area a box's look is compared over


class ZoneWatcher:
    """
    One box per fixed item (PC, robot...). The first clear view (nobody in
    the box) becomes its reference. Then, while nobody is in the box:

      CHANGED  the box no longer looks like the reference for HOLD_S
               (moved, removed, covered) - normalised correlation, so a light
               switched on or off does not count;
      MOTION   part of the box changes frame to frame (something moving there
               with no person detected, e.g. a robot running): shown after two
               moving frames, kept until the box has been still MOTION_LINGER_S
               - an arm that pauses between moves stays "moving".

    A robot (a box with alert_on_motion off - it runs programs on its own) that
    stops in a new pose is not "changed": once still for SETTLE_S the new pose
    becomes its normal look. A PC that looks different stays CHANGED.

    A person overlapping the box makes it IN_USE and pauses the comparison.
    """
    CHANGE_AT = 0.45
    MOTION_AT = 12.0                   # mean abs pixel change (0-255) between frames, or
    PIXEL_AT = 25                      # a pixel changing by this much ...
    MOVING_SHARE = 0.03                # ... in this share of the box (an arm in a big box)
    HOLD_S = 3.0
    MOTION_LINGER_S = 4.0
    SETTLE_S = 5.0
    POSE_AT = 0.15                     # a robot this different from its last pose moved (logged)

    HOME_AT = 0.15                     # closer than this to the HOME look = at HOME (VERIFY)
    MOTION_GAP_S = 0.4                 # frame-to-frame motion is measured over this gap
    MIN_MOVING_PX = 40                 # tiny boxes: at least this many changed pixels (compression noise)
    GLOBAL_SHARE = 0.4                 # this share of the empty boxes "moving" at once = the whole
                                       # picture changed (light, compression), not an item
    PC_RUN = 3                         # PCs: moving checks in a row before MOTION (screens flicker)
    IN_USE_AFTER_S = 5.0               # a person must stay at a box this long to be USING it
                                       # (walking past in front of it is not use)
    NEAR_MARGIN = 0.3                  # a person this close (share of their size) hides / shakes the box
    NEAR_GRACE_S = 1.5                 # ... and for this long after they left (the detector lags)
    OCCUPIED_GRACE_S = 3.0             # a detector miss shorter than this does not restart the IN_USE warm-up
    ROBOT_HOLD_S = 20.0                # a robot stays IN_USE this long after its operator was last seen
    ROBOT_WORK_AREA = 1.0              # robots: a person within the box grown by this (each side, share
                                       # of the box) is working at the robot - the arm box sits high, people below
    ROBOT_RUN = 2                      # robots: faster

    def __init__(self):
        # HOME looks of robot boxes (saved by staff with the robot at HOME):
        # zone id -> (patch, rect it was taken in). Kept across restarts.
        self.home: dict[int, tuple[np.ndarray, tuple]] = {}
        self.refs: dict[int, np.ndarray] = {}
        self.prev: dict[int, np.ndarray] = {}
        self._prev_at: dict[int, float] = {}
        self._occupied_since: dict[int, float] = {}
        self._last_occupied_at: dict[int, float] = {}
        self._near_at: dict[int, float] = {}
        self._seated_near_at: dict[int, float] = {}   # last time a SEATED person was near (keeps IN_USE)
        self.states: dict[int, ZoneState] = {}
        self._pending: dict[int, tuple[str, float]] = {}
        self._moving: dict[int, tuple[int, float]] = {}    # consecutive moving frames, last moving time

    def reset(self, zone_id: Optional[int] = None):
        for d in (self.refs, self.prev, self._prev_at, self.states, self._pending, self._moving,
                  self._occupied_since, self._near_at):
            if zone_id is None:
                d.clear()
            else:
                d.pop(zone_id, None)

    @staticmethod
    def _patch(gray, rect):
        h, w = gray.shape[:2]
        x, y = int(rect[0] * w), int(rect[1] * h)
        x2, y2 = int((rect[0] + rect[2]) * w), int((rect[1] + rect[3]) * h)
        # A box smaller than MIN_PATCH px (the portal allows 0.5 % of the picture since 2026-10-21, ~5 px:
        # far monitors, a camera on the wall) is compared over a MIN_PATCH area around its centre -
        # before, it stayed "learning" for ever.
        for a, b, size in ((x, x2, w), (y, y2, h)):
            if b - a < MIN_PATCH and size < MIN_PATCH:
                return None
        if x2 - x < MIN_PATCH:
            cx = (x + x2) // 2
            x = min(max(0, cx - MIN_PATCH // 2), w - MIN_PATCH); x2 = x + MIN_PATCH
        if y2 - y < MIN_PATCH:
            cy = (y + y2) // 2
            y = min(max(0, cy - MIN_PATCH // 2), h - MIN_PATCH); y2 = y + MIN_PATCH
        return cv2.GaussianBlur(gray[y:y2, x:x2], (5, 5), 0)

    @staticmethod
    def _difference(a, b) -> float:
        a, b = a.astype(np.float32), b.astype(np.float32)
        a, b = a - a.mean(), b - b.mean()
        den = float(np.sqrt((a * a).sum() * (b * b).sum()))
        if den < 1e-3:                 # flat patch (e.g. lights off): compare brightness
            return min(1.0, abs(float(a.mean() - b.mean())) / 64)
        return float(np.clip(1 - (a * b).sum() / den, 0, 1))

    SEAT_MATCH = 0.3                   # person box vs a PC's recorded seat box (IoU): sitting in that seat
    ROBOT_SPOT_FEET = 0.08             # feet this close (0-1 of the picture) to a robot's recorded operator spot
    SEAT_COVER = 0.6                   # ...or most of a small recorded seat inside the person box (2026-11-18:
    SEAT_SHARE = 0.15                  # far desks were recorded as a head above the monitors, 0.02 x 0.03)

    @classmethod
    def in_seat(cls, seat, p) -> bool:
        if iou(seat, p) >= cls.SEAT_MATCH:
            return True
        ix = max(0.0, min(seat[0] + seat[2], p[0] + p[2]) - max(seat[0], p[0]))
        iy = max(0.0, min(seat[1] + seat[3], p[1] + p[3]) - max(seat[1], p[1]))
        inter, sa, pa = ix * iy, seat[2] * seat[3], p[2] * p[3]
        return sa > 0 and pa > 0 and inter / sa >= cls.SEAT_COVER and inter / pa >= cls.SEAT_SHARE

    def pc_occupancy(self, zones: list[dict], person_rects_norm: list[tuple], fw: int, fh: int) -> dict:
        """Which PC boxes a SEATED person is at (zone id -> bool). Standing in front of a PC (talking, passing,
        waiting) overlaps its box too, but is not use (2026-10-14 lab: a man standing at PC-11 made it "in use").
        2026-10-21 lab: sitting at PC-07 showed PC-08 on BOTH cameras - the body covers the next monitor box. So:
          * a PC with a recorded seat ("seat": person box 0-1, seat_capture.py) is in use only by someone
            sitting in that seat - its monitor box is not used;
          * otherwise the monitor boxes the body covers; and with the PCs' power (portal "pc_on": True on,
            False off, None unknown): if the body covers PCs that are on and PCs that are off, it is at the ones
            that are on; if every covered PC is off and exactly one PC that is on sits right beside the person
            (at_desk), it is at that one. Unknown power changes nothing."""
        occ = {z["id"]: False for z in zones if z.get("alert_on_motion", True) is not False}
        pcs = [z for z in zones if z.get("alert_on_motion", True) is not False and not z.get("defer")]
        seated = [p for p in person_rects_norm if not self._standing(p, fw, fh)]
        seat_of = {z["id"]: tuple(z["seat"]) for z in pcs if z.get("seat")}
        # deferred PCs (judged by the other camera) still take part in "which seat fits best" - else a person at
        # PC-13 (deferred) was put at the neighbour PC-14 on camera 1 (lab 2026-11-18)
        deferred = {z["id"]: tuple(z["seat"]) for z in zones if z.get("defer") and z.get("seat")}
        # 2026-11-18 lab: camera 1 sees PC-13/14/15 far away, their recorded seats overlap - one person made all
        # three "in use". Each seated person is at ONE recorded seat: the one that fits best.
        for p in seated:
            fits = [(iou(s, p), zid) for zid, s in {**seat_of, **deferred}.items() if self.in_seat(s, p)]
            if fits and max(fits)[1] in seat_of:
                occ[max(fits)[1]] = True
        free = [z for z in pcs if z["id"] not in seat_of]
        px = lambda r: (r[0] * fw, r[1] * fh, r[2] * fw, r[3] * fh)
        for p in seated:
            if any(self.in_seat(s, p) for s in [*seat_of.values(), *deferred.values()]):
                continue                                    # in a recorded seat: decided above
            cands = [z for z in free if iou((z["x"], z["y"], z["w"], z["h"]), p) > 0.02]
            if not cands:
                continue
            power = [z.get("pc_on") for z in cands]
            if True in power and False in power:
                cands = [z for z in cands if z.get("pc_on") is True]
            elif all(v is False for v in power):
                beside = [z for z in free if z.get("pc_on") is True and z not in cands
                          and at_desk(px(p), px((z["x"], z["y"], z["w"], z["h"])))]
                if len(beside) == 1:
                    cands = beside
            for z in cands:
                occ[z["id"]] = True
        return occ

    @classmethod
    def _near(cls, rect, person_rects_norm) -> bool:
        m = cls.NEAR_MARGIN
        return any(iou(rect, (p[0] - m * p[2], p[1] - m * p[3], p[2] * (1 + 2 * m), p[3] * (1 + 2 * m))) > 0
                   for p in person_rects_norm)

    def _moving_now(self, zones, gray, person_rects_norm) -> dict:
        """Which empty boxes see motion in this check (before the whole-picture test)."""
        out = {}
        for z in zones:
            zid, rect = z["id"], (z["x"], z["y"], z["w"], z["h"])
            patch = self._patch(gray, rect)
            prev = self.prev.get(zid)
            if patch is None or prev is None or prev.shape != patch.shape:
                continue
            if self._near(rect, person_rects_norm):
                continue                       # a person at / passing the box: not the item moving
            # Brightness evened out first: a light switched on/off is not movement.
            gain = float(patch.mean()) / max(float(prev.mean()), 1.0)
            d = np.abs(prev.astype(np.float32) * gain - patch.astype(np.float32))
            big = d > self.PIXEL_AT
            out[zid] = bool((float(d.mean()) > self.MOTION_AT or float(big.mean()) >= self.MOVING_SHARE)
                            and int(big.sum()) >= self.MIN_MOVING_PX)
        return out

    STANDING_RATIO = 2.2               # person box height / width above this = standing (lab 2026-10-14:
                                       # seated 1.7-1.8, standing 2.4-2.9) - PCs only; VERIFY on more people

    def _standing(self, p: tuple, fw: int, fh: int) -> bool:
        """p = (x, y, w, h) normalised; ratio measured in pixels."""
        return p[2] > 0 and (p[3] * fh) / (p[2] * fw) > self.STANDING_RATIO

    def update(self, zones: list[dict], gray: np.ndarray, person_rects_norm: list[tuple],
               now: float) -> list[ZoneState]:
        """zones: [{"id", "name", "x", "y", "w", "h"}] normalised 0-1."""
        out = []
        pc_occ = self.pc_occupancy(zones, person_rects_norm, gray.shape[1], gray.shape[0])
        moving_now = self._moving_now(zones, gray, person_rects_norm)
        # Many empty boxes moving at the same instant = the whole picture changed.
        whole_picture = len(moving_now) >= 3 and \
            sum(moving_now.values()) >= max(3, self.GLOBAL_SHARE * len(moving_now))
        for z in zones:
            zid, rect = z["id"], (z["x"], z["y"], z["w"], z["h"])
            st = self.states.setdefault(zid, ZoneState(zid, z["name"]))
            st.name = z["name"]
            patch = self._patch(gray, rect)
            if patch is None:
                continue
            if z.get("alert_on_motion", True) is False:
                st.home, st.home_score = self.home_state(z, patch, covered_share(rect, person_rects_norm))
            if z.get("alert_on_motion", True) is False:   # a robot: its working area around it
                g = self.ROBOT_WORK_AREA
                area = (rect[0] - g * rect[2], rect[1] - g * rect[3], rect[2] * (1 + 2 * g), rect[3] * (1 + 2 * g))
                spots = z.get("spots") or ([z["seat"]] if z.get("seat") else [])
                if spots:
                    # 2026-11-18 lab: a person right in front of camera 2 (laptop desk) overlapped the UR5e area in
                    # the picture -> "UR5e in use". With recorded operator spots (seat_capture.py), only someone at
                    # one of them (box fits, or feet within ROBOT_SPOT_FEET of the spot's feet) works the robot.
                    occupied = any(self.in_seat(s, p) or math.hypot(p[0] + p[2] / 2 - (s[0] + s[2] / 2),
                                                                     p[1] + p[3] - (s[1] + s[3])) <= self.ROBOT_SPOT_FEET
                                   for s in spots for p in person_rects_norm)
                else:
                    occupied = any(iou(area, p) > 0.02 for p in person_rects_norm)
            else:
                # A PC is used by someone SITTING at it - see pc_occupancy (seat areas, PC power).
                occupied = pc_occ.get(zid, False)
            # Motion compares with the picture from MOTION_GAP_S ago (the thresholds
            # were set for that gap), however often update() is called.
            prev = self.prev.get(zid)
            if prev is None or now - self._prev_at.get(zid, -1e9) >= self.MOTION_GAP_S:
                self.prev[zid], self._prev_at[zid] = patch, now
            # In use = a person STAYS at the box (sitting at the PC, working at
            # the robot); someone walking past only pauses the checks.
            # 2026-11-03 lab (audit ACT-05, verified): the UR5e "in use" flickered - one missed detection (~0.16 s)
            # wiped the 5 s warm-up, and "near" looked at the high arm box instead of its working area. A miss
            # shorter than OCCUPIED_GRACE_S no longer resets the warm-up; a robot keeps IN_USE ROBOT_HOLD_S after
            # the person was last seen in its working area.
            robot = z.get("alert_on_motion", True) is False
            if occupied:
                self._occupied_since.setdefault(zid, now)
                self._last_occupied_at[zid] = now
            elif not robot or now - self._last_occupied_at.get(zid, -1e9) > self.OCCUPIED_GRACE_S:
                self._occupied_since.pop(zid, None)            # PCs: standing up ends "in use" at once (2026-10-21)
            if robot and st.status == "IN_USE" and now - self._last_occupied_at.get(zid, -1e9) < self.ROBOT_HOLD_S:
                self._set(st, "IN_USE", now)
                self._pending.pop(zid, None)
                out.append(st)
                continue
            occupied = occupied or (robot and zid in self._occupied_since)    # robot, inside the grace: warming up
            near = self._near(area if robot else rect, person_rects_norm)
            if near:
                self._near_at[zid] = now
            # Owner 2026-10-21: PC-16 (behind the UR5e) stayed "in use" while he STOOD next to it - the
            # hold below kept IN_USE for anyone near. Only a seated person near keeps a PC in use.
            fh, fw = gray.shape[:2]
            if z.get("alert_on_motion", True) is False or self._near(
                    rect, [p for p in person_rects_norm if not self._standing(p, fw, fh)]):
                self._seated_near_at[zid] = now
            if occupied and now - self._occupied_since[zid] >= self.IN_USE_AFTER_S:
                self._set(st, "IN_USE", now)
                self._pending.pop(zid, None)
                out.append(st)
                continue
            if near or now - self._near_at.get(zid, -1e9) < self.NEAR_GRACE_S:
                # Passing by: no motion / change judged; a box already IN_USE stays so
                # until the person has really gone (or only people standing are left), anything else shows OK.
                held = st.status == "IN_USE" and now - self._seated_near_at.get(zid, -1e9) < self.NEAR_GRACE_S
                if st.status != "OK" and not held:
                    self._set(st, "OK", now)
                self._pending.pop(zid, None)
                self._moving[zid] = (0, self._moving.get(zid, (0, -1e9))[1])
                out.append(st)
                continue
            ref = self.refs.get(zid)
            if ref is None or ref.shape != patch.shape:
                self.refs[zid] = patch     # first clear view = how it normally looks
                self._set(st, "OK", now)
                out.append(st)
                continue
            st.score = round(self._difference(ref, patch), 3)
            moving = moving_now.get(zid, False) and not whole_picture
            run, last = self._moving.get(zid, (0, -1e9))
            run, last = (run + 1, now) if moving else (0, last)
            self._moving[zid] = (run, last)
            need = self.ROBOT_RUN if z.get("alert_on_motion", True) is False else self.PC_RUN
            if run >= need or (st.status == "MOTION" and now - last < self.MOTION_LINGER_S):
                self._pending.pop(zid, None)
                self._set(st, "MOTION", now)
                out.append(st)
                continue
            if moving:                         # a single moving frame: wait for the next one
                out.append(st)
                continue
            if z.get("alert_on_motion", True) is False and st.score > self.POSE_AT \
                    and now - last >= self.SETTLE_S:
                self.refs[zid] = patch         # a robot parked in a new pose: that is normal now
                st.score = 0.0
                st.new_pose = True
            want = "CHANGED" if st.score > self.CHANGE_AT else "OK"
            if want == "OK":
                self._pending.pop(zid, None)
                self._set(st, "OK", now)
            else:
                first = self._pending.setdefault(zid, (want, now))
                if first[0] != want:
                    self._pending[zid] = (want, now)
                elif now - first[1] >= self.HOLD_S:
                    self._set(st, want, now)
            out.append(st)
        return out

    def save_home(self, zones: list[dict], gray: np.ndarray, only: Optional[str] = None) -> list[str]:
        """The robot boxes' look NOW becomes their HOME look (robots at HOME). `only`: just the robot
        box with that name (any case) - the others keep their saved HOME."""
        saved = []
        for z in zones:
            if z.get("alert_on_motion", True) is not False:
                continue                       # PCs have no HOME
            if only and z["name"].lower() != only.lower():
                continue
            rect = (z["x"], z["y"], z["w"], z["h"])
            patch = self._patch(gray, rect)
            if patch is not None:
                self.home[z["id"]] = (patch, tuple(round(v, 4) for v in rect))
                saved.append(z["name"])
        return saved

    HOME_HIDDEN_SHARE = 0.15           # people cover this much of a robot box: the HOME look cannot be judged

    def home_state(self, z: dict, patch, covered: float = 0.0) -> tuple[str, float]:
        got = self.home.get(z["id"])
        if got is None:
            return "NOT_SET", 0.0
        ref, rect = got
        now_rect = tuple(round(v, 4) for v in (z["x"], z["y"], z["w"], z["h"]))
        if now_rect != rect or patch is None or ref.shape != patch.shape:
            return "RESAVE", 0.0               # the box moved or was redrawn: HOME must be saved again
        score = round(self._difference(ref, patch), 3)
        # A person in front of the robot changes the box too (lab 2026-10-19: the owner standing behind the
        # FANUC cell made camera 1 say "away from home"). Covered enough: neither AT_HOME nor AWAY is proven.
        if covered >= self.HOME_HIDDEN_SHARE:
            return "HIDDEN", score
        return ("AT_HOME" if score <= self.HOME_AT else "AWAY"), score

    def accept(self, zone_id: int):
        """Staff confirm the new look is fine (e.g. a PC deliberately moved)."""
        if zone_id in self.prev:
            self.refs[zone_id] = self.prev[zone_id]
        st = self.states.get(zone_id)
        if st:
            self._set(st, "OK", time.time())

    @staticmethod
    def _set(st: ZoneState, status: str, now: float):
        if st.status != status:
            st.status, st.since, st.reported = status, now, False


def head_crop(frame: np.ndarray, box) -> Optional[np.ndarray]:
    """The head and shoulders of a person box, for face identification
    (YuNet then finds the face inside it). Small crops are enlarged."""
    H, W = frame.shape[:2]
    x, y, w, h = box
    x0, x1 = int(max(0, x - 0.1 * w)), int(min(W, x + 1.1 * w))
    y0, y1 = int(max(0, y - 0.05 * h)), int(min(H, y + 0.5 * h))
    if x1 - x0 < 24 or y1 - y0 < 24:
        return None
    crop = frame[y0:y1, x0:x1]
    if crop.shape[1] < 240:
        f = 240 / crop.shape[1]
        crop = cv2.resize(crop, None, fx=f, fy=f, interpolation=cv2.INTER_CUBIC)
    return crop


FACE_CROP_MAX_W = 480


def face_crop(frame: np.ndarray, full: Optional[np.ndarray], box) -> Optional[np.ndarray]:
    """The head crop for the face server, cut from the camera's full-resolution picture when there is one (audit OPT-09,
    P2-A): frames are downscaled to 960 px for analysis, which halved a distant face on camera 1.
    `box` is in analysis-frame pixels. A near person's crop stays small enough to send quickly."""
    if full is None:
        return head_crop(frame, box)
    k = full.shape[1] / frame.shape[1]
    crop = head_crop(full, tuple(v * k for v in box))
    if crop is not None and crop.shape[1] > FACE_CROP_MAX_W:
        f = FACE_CROP_MAX_W / crop.shape[1]
        crop = cv2.resize(crop, None, fx=f, fy=f, interpolation=cv2.INTER_AREA)
    return crop


# --------------------------------------------------------------- drawing ---
COLORS = {"ADMIN": (246, 92, 139), "LAB_STAFF": (250, 165, 96), "STUDENT": (129, 199, 52),
          None: (36, 191, 251)}                          # BGR: violet / blue / green / amber
ROLE_NAMES = {"ADMIN": "Admin", "LAB_STAFF": "Staff", "STUDENT": "Student"}
ON_HOLD = (0, 140, 255)                                  # BGR orange: named by face, not entered yet
MISMATCH = (60, 60, 240)                                 # BGR red: the face contradicts the door's name
HINT = (250, 165, 96)                                    # BGR blue (as staff): a desk GUESS, not a name
ZONE_COLORS = {"OK": (160, 160, 160), "IN_USE": (250, 165, 96), "CHANGED": (60, 60, 240),
               "MOTION": (0, 165, 255), "LEARNING": (160, 160, 160)}
ZONE_WORDS = {"MOTION": "moving", "IN_USE": "in use"}


def red_share(frame: np.ndarray, rect_norm) -> Optional[float]:
    """Share of strongly red pixels in a box (0-1): the lab's red door leaf is
    seen only while the door is open."""
    h, w = frame.shape[:2]
    x0, y0 = int(rect_norm[0] * w), int(rect_norm[1] * h)
    x1, y1 = int((rect_norm[0] + rect_norm[2]) * w), int((rect_norm[1] + rect_norm[3]) * h)
    if x1 - x0 < 4 or y1 - y0 < 4:
        return None
    hsv = cv2.cvtColor(frame[y0:y1, x0:x1], cv2.COLOR_BGR2HSV)
    red = ((hsv[..., 0] < 10) | (hsv[..., 0] > 170)) & (hsv[..., 1] > 110) & (hsv[..., 2] > 60)
    return float(red.mean())


class DoorWatcher:
    """Open / closed from the red door leaf in the door box. The share of red
    when open is learnt (the reddest clear look); open above 60 % of it,
    closed below 25 % of it - in between keeps the last state (no flicker).
    A person in the doorway hides the red: that never counts as closed."""
    MIN_OPEN = 0.15                    # less red than this is never taken as "open"

    def __init__(self):
        self.open_share: Optional[float] = None
        self.is_open: Optional[bool] = None

    def update(self, share: Optional[float], occupied: bool = False) -> Optional[bool]:
        if share is None:
            return self.is_open
        if share >= self.MIN_OPEN and not occupied:
            self.open_share = max(self.open_share or 0.0, share)
        full = self.open_share
        if full is None:                               # never seen open yet
            if share < 0.05 and not occupied:
                self.is_open = False
            return self.is_open
        if share >= 0.6 * full:
            self.is_open = True
        elif share <= 0.25 * full and not occupied:
            self.is_open = False
        return self.is_open


def zone_tags(zones: list[dict], states: dict, w: int, h: int, placed: list) -> list[dict]:
    """Where each equipment box's label goes (lab 2026-10-19: eleven PC boxes side by side drew "PC-PC-10 ok").

    A label sits just under its own box; when that spot is taken (another label, or a name tag already in
    `placed`) it goes to the nearest free spot below, else above the box, inside the picture, and is marked
    `moved` so a thin line can join it to its box. Problems (changed, in use, moving) are placed first, so
    they keep the spot right under their box; a box that is simply OK shows only its name (the grey colour
    says OK). Extends `placed`."""
    order = {"OK": 2, "LEARNING": 1}
    items = []
    for z in zones:
        st = states.get(z["id"])
        status = st.status if st else "LEARNING"
        text = z["name"] if status == "OK" else f'{z["name"]} {ZONE_WORDS.get(status, status.lower())}'
        home = getattr(st, "home", None)
        if home in ("AT_HOME", "AWAY", "HIDDEN") and status in ("OK", "MOTION"):
            text += {"AT_HOME": " - home", "AWAY": " - away from home", "HIDDEN": " - home hidden by a person"}[home]
        if z.get("robot_state") == "MOVING" and status != "IN_USE":
            text, status = f'{z["name"]} moving (robot data)', "MOTION"   # the controller says so (portal config)
        items.append((order.get(status, 0), z["x"], z, status, text))
    out = []
    for _, _, z, status, text in sorted(items, key=lambda it: (it[0], it[1])):
        (tw, th), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
        rw, rh = tw + 8, th + 6
        bx, top, bottom = int(z["x"] * w), int(z["y"] * h), int((z["y"] + z["h"]) * h)
        x = max(0, min(bx, w - rw))
        free = lambda y0: y0 - rh >= 0 and y0 <= h and not any(
            x < px + pw and px < x + rw and y0 - rh < py and py - ph < y0 for px, py, pw, ph in placed)
        home_y = min(h, bottom + rh)
        below = range(home_y, h + 1, rh + 2)
        above = range(top - 2, rh - 1, -(rh + 2))
        y0 = next((y for y in (*below, *above) if free(y)), home_y)
        placed.append((x, y0, rw, rh))
        out.append({"zone": z["id"], "text": text, "x": x, "y": y0, "w": rw, "h": rh,
                    "color": ZONE_COLORS.get(status, (160, 160, 160)), "moved": y0 != home_y or x != bx,
                    "anchor": (int((z["x"] + z["w"] / 2) * w), bottom if y0 > bottom else top)})
    return out


def draw(frame, tracks: list[Track], zones: list[dict], states: dict, door_rect_norm=None,
         door_open: Optional[bool] = None):
    h, w = frame.shape[:2]
    for z in zones:
        st = states.get(z["id"])
        c = ZONE_COLORS.get(st.status if st else "LEARNING", (160, 160, 160))
        cv2.rectangle(frame, (int(z["x"] * w), int(z["y"] * h)),
                      (int((z["x"] + z["w"]) * w), int((z["y"] + z["h"]) * h)), c, 2)
    if door_rect_norm:
        x, y = int(door_rect_norm[0] * w), int(door_rect_norm[1] * h)
        cv2.rectangle(frame, (x, y), (int((door_rect_norm[0] + door_rect_norm[2]) * w),
                                      int((door_rect_norm[1] + door_rect_norm[3]) * h)), (200, 200, 200), 1)
    # No tag covers another (lab 2026-10-14: a neighbour's "Unknown" over a name; 2026-10-19: PC labels over
    # each other). People's name tags are placed first and drawn last (on top); the door and the equipment
    # labels then take the free spots around them.
    placed: list[tuple] = []
    people = []
    for t in sorted(tracks, key=lambda t: bool(t.label)):
        c = MISMATCH if t.mismatch else ON_HOLD if t.label and not t.entered \
            else HINT if not t.label and getattr(t, "hint", None) else COLORS.get(t.role if t.label else None, COLORS[None])
        x, y, bw, bh = (int(v) for v in t.box)
        label = _person_label(t)
        people.append((t, c, label, _place_clear(w, h, label, x, y, y + bh, placed)))
    if door_rect_norm:
        x, y = int(door_rect_norm[0] * w), int(door_rect_norm[1] * h)
        word = {True: "door OPEN", False: "door closed"}.get(door_open, "door")
        dx, dy = _place_clear(w, h, word, x, y, y + int(door_rect_norm[3] * h), placed)
        _tag(frame, word, dx, dy, (0, 165, 255) if door_open else (200, 200, 200))
    for tag in zone_tags(zones, states, w, h, placed):
        if tag["moved"]:
            cv2.line(frame, tag["anchor"], (tag["x"] + 4, tag["y"] - (tag["h"] if tag["y"] > tag["anchor"][1] else 0)),
                     tag["color"], 1, cv2.LINE_AA)
        _tag(frame, tag["text"], tag["x"], tag["y"], tag["color"])
    for t, c, label, (tx, ty) in people:
        x, y, bw, bh = (int(v) for v in t.box)
        cv2.rectangle(frame, (x, y), (x + bw, y + bh), c, 2)
        _tag(frame, label, tx, ty, MISMATCH if t.identity_state == "IDENTITY_CONFLICT" else c)
    return frame


def _person_label(t) -> str:
    if not t.label:
        return f"{t.hint} ({getattr(t, 'hint_kind', None) or 'desk'})" if getattr(t, "hint", None) else "Unknown"
    role = ROLE_NAMES.get(t.role, "")
    label = f"{t.name or t.label}{f' ({role})' if role else ''} {t.label}"
    if t.source == "desk":
        # Owner 2026-10-14: a desk alone never confirms a name - shown as a guess until the
        # face or a door entry confirms it.
        label += " ? (desk)"
    elif t.source == "look":
        label += " ? (look)"               # 2026-11-11: back by the stored look only - a guess until the face agrees
    elif t.mismatch:
        label += f" - face says {t.mismatch}"
    elif not t.entered:
        label += " - not entered"
    elif t.verified:
        label += " - verified"
    # How sure (identity.py): shown, never hidden for a cleaner picture.
    st = t.identity_state
    if st == "IDENTITY_CONFLICT":
        label += " - IDENTITY CONFLICT"
    elif st == "IDENTITY_UNCERTAIN":
        label += f" ? {t.identity_confidence:.0%}"
    elif t.identity_confidence:
        label += f" {t.identity_confidence:.0%}"
    return label


def _tag_clear(frame, text, x, y_top, y_bottom, color, placed: list) -> tuple:
    """A person's tag above the box, kept inside the picture and off the tags in `placed`."""
    x, y0 = _place_clear(frame.shape[1], frame.shape[0], text, x, y_top, y_bottom, placed)
    _tag(frame, text, x, y0, color)
    return x, y0


def _place_clear(w, h, text, x, y_top, y_bottom, placed: list) -> tuple:
    """Where `_tag_clear` puts a tag (nothing drawn): above the box, moved up over the tags already in
    `placed`, else under the box. Extends `placed`."""
    (tw, th), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
    rw, rh = tw + 8, th + 6
    x = max(0, min(x, w - rw))                                     # long names stay in the picture
    hit = lambda y0: any(x < px + pw and px < x + rw and y0 - rh < py and py - ph < y0 for px, py, pw, ph in placed)
    y0 = max(rh, y_top)
    while hit(y0) and y0 - rh > 0:                                 # move up over the tags below
        y0 -= rh + 2
    if hit(y0) or y0 - rh < 0:                                     # no room above: under the box
        y0 = min(h, y_bottom + rh)
        while hit(y0) and y0 < h:
            y0 += rh + 2
    placed.append((x, y0, rw, rh))
    return x, y0


def _tag(frame, text, x, y, color):
    (tw, th), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
    y0 = max(th + 6, y)
    cv2.rectangle(frame, (x, y0 - th - 6), (x + tw + 8, y0), color, -1)
    cv2.putText(frame, text, (x + 4, y0 - 4), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 1, cv2.LINE_AA)
