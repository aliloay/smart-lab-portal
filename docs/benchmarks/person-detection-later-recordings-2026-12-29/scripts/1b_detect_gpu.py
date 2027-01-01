"""The same detections on the graphics card, as in the live service. Input: the stored 960-pixel pictures."""
import hashlib, json, os, sys, cv2
SV = r'C:\Projects\smart-lab-portal\tools\security_vision'; T = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, SV); import vision
model = SV + r'\models\yolo26s_544x960.onnx'; os.environ['SMARTLAB_DETECTOR'] = 'onnxruntime'; det = vision.make_detector(model, conf=0.35)
import onnxruntime as ort                                  # the service skips a card that is still asleep (> 80 ms); here the speed does not matter
so = ort.SessionOptions(); so.add_session_config_entry('session.disable_cpu_ep_fallback', '1')
det.sess = ort.InferenceSession(model, so, providers=[('DmlExecutionProvider', {'device_id': 1})]); det.input = det.sess.get_inputs()[0].name; det.engine = 'directml, device 1'
a = json.load(open(T + '/results/detections.json')); d = {}
for n in a['detections']:
    img = cv2.imread(f'{T}/frames_960/{n}.png'); d[n] = [[round(x.score, 4), *[round(v, 2) for v in x.box]] for x in det.detect(img) if x.cls == 0]
json.dump({**{k: v for k, v in a.items() if k != 'detections'}, 'engine': det.engine, 'detections': d}, open(T + '/results/detections_gpu.json', 'w'), indent=0)
same = sum(len(d[n]) == len(a['detections'][n]) and all(abs(p - q) < 1.5 for x, y in zip(sorted(d[n], key=lambda b: b[1]), sorted(a['detections'][n], key=lambda b: b[1])) for p, q in zip(x[1:], y[1:])) for n in d)
print(det.engine, '| pictures with the same boxes on processor and graphics card:', same, 'of', len(d))
print('sha256', hashlib.sha256(open(T + '/results/detections_gpu.json', 'rb').read()).hexdigest())
