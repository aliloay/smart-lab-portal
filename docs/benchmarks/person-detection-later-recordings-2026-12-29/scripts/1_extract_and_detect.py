"""Takes the pictures out of the recordings and stores the detections (see PROTOCOL.md). Reads the recordings only."""
import csv, glob, hashlib, json, os, random, sys
import cv2
SV = r'C:\Projects\smart-lab-portal\tools\security_vision'; T = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, SV); import vision
sha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
vids = sorted(glob.glob(SV + r'\recordings\SECCAM_LAB0?_2026-11-17_*.mp4') + glob.glob(SV + r'\recordings\SECCAM_LAB0?_2026-11-24_*.mp4'))
model = SV + r'\models\yolo26s_544x960.onnx'; det = vision.make_detector(model, conf=0.35)
frames, dets = [], {}
for v in vids:
    cap = cv2.VideoCapture(v); fps = cap.get(cv2.CAP_PROP_FPS); n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)); base = os.path.basename(v)[:-4]
    want = {int(round(t * fps)): t for t in range(15, int(n / fps) + 1, 30)}; i = 0
    while want and i <= max(want):                          # read in order: exact pictures, no jumping to key frames
        ok = cap.grab()
        if not ok: break
        if i in want:
            ok, img = cap.retrieve(); t = want[i]; name = f'{base}_{t:04d}s'
            cv2.imwrite(f'{T}/frames/{name}.png', img)
            h, w = img.shape[:2]; small = cv2.resize(img, (960, int(h * 960 / w))); cv2.imwrite(f'{T}/frames_960/{name}.png', small)
            dets[name] = [[round(d.score, 4), *[round(x, 2) for x in d.box]] for d in det.detect(small) if d.cls == 0] if hasattr(vision.Detection, '__dataclass_fields__') and 'cls' in vision.Detection.__dataclass_fields__ else None
            frames.append([name, base[:12], base[13:23], t, w, h, small.shape[1], small.shape[0], sha(f'{T}/frames_960/{name}.png')])
        i += 1
    print(base, round(n / fps), 's', sum(f[0].startswith(base) for f in frames), 'pictures', flush=True)
order = [f[0] for f in frames]; random.Random(20261229).shuffle(order)
json.dump(order, open(f'{T}/order.json', 'w'), indent=0)
json.dump({'engine': getattr(det, 'engine', ''), 'model_sha256': sha(model), 'conf': 0.35, 'nms': det.nms, 'boxes': 'score, x, y, w, h in the 960-pixel picture', 'detections': dets}, open(f'{T}/results/detections.json', 'w'), indent=0)
with open(f'{T}/frames.csv', 'w', newline='') as f: w_ = csv.writer(f); w_.writerow('name camera day second width height small_width small_height sha256_small'.split()); w_.writerows(frames)
print(len(frames), 'pictures; detections stored:', all(v is not None for v in dets.values()))
print('sha256 of detections.json', sha(f'{T}/results/detections.json'))
