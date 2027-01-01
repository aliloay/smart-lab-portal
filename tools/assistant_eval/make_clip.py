"""A test clip for the phone scan's fake camera: a real picture with a marker on it (2026-12-30).

    py tools/assistant_eval/make_clip.py --base http://127.0.0.1:8100 --picture <photo.jpg> --code SLAB:D:ENV_LAB01
        --out clip.mjpeg [--seconds 8] [--fps 15] [--move] [--gone-after 4]

Writes clip.mjpeg (for Chrome: --use-file-for-fake-video-capture) and clip.json with the place of the marker in every
picture (0..1), so frontend/e2e/scan_measure.mjs can compare it with the frame the page draws. The clip is made of a
private photo and stays on this computer. The marker is the portal's own marker image, not a photographed print.
"""
from __future__ import annotations

import argparse
import json
import math
import pathlib
import sys

import cv2
import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from ar_pictures import Scan  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", required=True)
    ap.add_argument("--picture", required=True)
    ap.add_argument("--code", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--seconds", type=float, default=8)
    ap.add_argument("--fps", type=int, default=15)
    ap.add_argument("--move", action="store_true", help="the picture moves as in a hand")
    ap.add_argument("--gone-after", type=float, help="no marker after this many seconds")
    a = ap.parse_args()
    W, H = 1280, 720
    img = cv2.imdecode(np.fromfile(a.picture, np.uint8), cv2.IMREAD_COLOR)
    k = max(W * 1.08 / img.shape[1], H * 1.08 / img.shape[0])
    img = cv2.resize(img, None, fx=k, fy=k, interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_LINEAR)
    m = Scan(a.base).marker(a.code)
    side = 240
    m = cv2.copyMakeBorder(cv2.resize(m, (side, side), interpolation=cv2.INTER_AREA), 20, 20, 20, 20, cv2.BORDER_CONSTANT, value=(255, 255, 255))
    places = []
    with open(a.out, "wb") as f:
        for i in range(int(a.seconds * a.fps)):
            t = i / a.fps
            dx, dy = (int(34 * math.sin(2 * math.pi * t / 4)), int(20 * math.sin(2 * math.pi * t / 2.7))) if a.move else (0, 0)
            x0, y0 = (img.shape[1] - W) // 2 + dx, (img.shape[0] - H) // 2 + dy
            pic = img[max(0, y0):max(0, y0) + H, max(0, x0):max(0, x0) + W].copy()
            pic = cv2.resize(pic, (W, H)) if pic.shape[:2] != (H, W) else pic
            place = None
            if a.gone_after is None or t < a.gone_after:
                x, y = 700 - dx, 210 - dy
                pic[y:y + m.shape[0], x:x + m.shape[1]] = m
                place = [(x + 20) / W, (y + 20) / H, (x + 20 + side) / W, (y + 20 + side) / H]
            places.append(place)
            f.write(cv2.imencode(".jpg", pic, [cv2.IMWRITE_JPEG_QUALITY, 88])[1].tobytes())
    pathlib.Path(a.out).with_suffix(".json").write_text(json.dumps({"code": a.code, "fps": a.fps, "seconds": a.seconds, "width": W, "height": H,
                                                                    "gone_after": a.gone_after, "moves": a.move, "marker": places}))
    print(a.out, len(places), "pictures")


if __name__ == "__main__":
    main()
